import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {createAppServer} from '../src/server.mjs';
import {analyzeImage} from '../src/vision/analyze.mjs';
import {fields} from '../src/vision/features.mjs';
import {validate} from '../src/validation.mjs';
import {png} from './helpers.mjs';
const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
async function fixture(t,options={}){
 const directory=await mkdtemp(join(tmpdir(),'ai-pet-manual-'));let server,base;
 async function open(){server=createAppServer({dataDir:directory,logger:{error(){}},...options});await server.ready;await new Promise(r=>server.listen(0,'127.0.0.1',r));base=`http://127.0.0.1:${server.address().port}`;}
 async function close(){await new Promise(r=>server.close(r));await server.storageClosed;}
 await open();const session=await(await fetch(base+'/api/sessions',post({pet_id:'pet',species:'dog'}))).json();
 t.after(async()=>{await close();await rm(directory,{recursive:true,force:true});});
 const path=()=>`${base}/api/sessions/${session.session_id}`;
 return {directory,session,path,get:async()=>await(await fetch(path())).json(),async restart(){await close();await open();},
  async seed(body='tongue',scenario='success'){
   const form=new FormData();const images=body==='eye'?[{image_id:'left',view:'left'},{image_id:'right',view:'right'}]:[{image_id:'tongue'}];
   form.set('metadata',JSON.stringify({pet_id:'pet',session_id:session.session_id,species:'dog',body_part:body,images}));
   for(const image of images){form.set('image:'+image.image_id,new File([png()],'synthetic.png',{type:'image/png'}));form.set('scenario:'+image.image_id,scenario);}
   return fetch(path()+'/images',{method:'POST',body:form});
  },edit:(id,payload)=>fetch(path()+`/images/${id}/test-result`,post(payload)),restore:(id,version)=>fetch(path()+`/images/${id}/test-result/restore`,post({session_version:version})),
 };
}
function payload(s,body='tongue',status='ok'){
 return {session_version:s.session_version,status,observations:status==='ok'?Object.fromEntries(Object.keys(fields(body)).map(k=>[k,body==='eye'?'not_observed':{finding:'not_observed',regions:[]}])):null,...(body==='tongue'?{visible_regions:['tip','body']}:{})};
}

test('manual edits update followups, preserve original model result across repeated edits and restart, and restore exactly',async t=>{
 const f=await fixture(t);await f.seed();const original=await f.get();assert.equal(original.pending.questions.length,1);
 assert.equal((await f.edit('tongue',payload(original))).status,200);let s=await f.get();assert.equal(s.pending.questions.length,0);assert.equal(s.photos[0].is_test_edited,true);assert.equal(s.photos[0].result.meta.source,'manual_test');assert.equal(s.session_version,original.session_version+1);validate('session-package',s.package);
 const change=payload(s);change.observations.dark_pigmentation={finding:'observed',regions:['body']};assert.equal((await f.edit('tongue',change)).status,200);s=await f.get();assert.equal(s.pending.questions.length,1);
 await f.restart();s=await f.get();assert.equal(s.photos[0].is_test_edited,true);
 assert.equal((await f.restore('tongue',s.session_version)).status,200);s=await f.get();assert.deepEqual(s.photos[0].result,original.photos[0].result);assert.notEqual(s.photos[0].is_test_edited,true);
});

test('manual test can replace failed or retake results and keeps every simulated status schema-valid',async t=>{
 const f=await fixture(t);await f.seed('tongue','failure');const original=await f.get();
 for(const status of ['ok','retake_required','unable_to_assess','processing_failed']){
  const s=await f.get();assert.equal((await f.edit('tongue',payload(s,'tongue',status))).status,200);const updated=await f.get();validate('session-package',updated.package);assert.equal(updated.photos[0].result.status,status);assert.equal(updated.photos[0].result.meta.model,null);
 }
 assert.equal((await f.restore('tongue',(await f.get()).session_version)).status,200);assert.deepEqual((await f.get()).photos[0].result,original.photos[0].result);
});

test('test editing one eye keeps the other eye unchanged and normal reanalysis exits test mode',async t=>{
 const f=await fixture(t);await f.seed('eye');const before=await f.get();const change=payload(before,'eye');change.observations.redness='observed';
 assert.equal((await f.edit('left',change)).status,200);let s=await f.get();assert.deepEqual(s.photos.find(p=>p.image_id==='right').result,before.photos.find(p=>p.image_id==='right').result);
 assert.equal((await fetch(f.path()+'/images/left/analyze',{method:'POST'})).status,200);s=await f.get();assert.equal(s.photos.find(p=>p.image_id==='left').result.meta.source,'mock');assert.notEqual(s.photos.find(p=>p.image_id==='left').is_test_edited,true);
});

test('stale edits, invalid feature/region combinations and forged provenance are rejected without changing saved results',async t=>{
 const f=await fixture(t);await f.seed();const before=await f.get();
 const invalid=payload(before);invalid.observations.dark_pigmentation={finding:'observed',regions:['root']};assert.equal((await f.edit('tongue',invalid)).status,400);
 const forged={...payload(before),meta:{source:'gemini'}};assert.equal((await f.edit('tongue',forged)).status,400);
 const incomplete=payload(before);delete incomplete.observations.fissures;assert.equal((await f.edit('tongue',incomplete)).status,400);
 assert.equal((await f.edit('tongue',{...payload(before),session_version:before.session_version+1})).status,409);
 assert.deepEqual((await f.get()).package,before.package);assert.equal((await f.get()).session_version,before.session_version);
});

test('manual edit is blocked while the body part is analyzing and failed saves preserve original data',async t=>{
 let release,started;const gate=new Promise(r=>release=r);let slow=false;
 const f=await fixture(t,{analyze:async(p,o)=>{if(slow){started=true;await gate;}return analyzeImage(p,o);}});t.after(()=>release());await f.seed();const before=await f.get();
 slow=true;const retry=fetch(f.path()+'/images/tongue/analyze',{method:'POST'});while(!started)await new Promise(r=>setTimeout(r,5));
 assert.equal((await f.edit('tongue',payload(before))).status,409);release();await retry;
 const current=await f.get();const db=new DatabaseSync(join(f.directory,'ai-pet.sqlite'));
 db.exec("CREATE TRIGGER reject_test_edit BEFORE UPDATE OF data_json ON sessions WHEN json_array_length(json_extract(NEW.data_json,'$.test_result_edits'))>0 BEGIN SELECT RAISE(ABORT,'test failure'); END;");
 assert.equal((await f.edit('tongue',payload(current))).status,500);db.close();assert.deepEqual((await f.get()).package,current.package);assert.equal((await f.get()).session_version,current.session_version);
});
