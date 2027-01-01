import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { createAppServer } from '../src/server.mjs';
import { analyzeImage } from '../src/vision/analyze.mjs';
import { validate } from '../src/validation.mjs';
import { png } from './helpers.mjs';

const post=value=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
const gate=()=>{let release;return {promise:new Promise(r=>{release=r;}),release:()=>release()};};
async function fixture(t, options={}) {
  const directory=await mkdtemp(join(tmpdir(),'ai-pet-jobs-'));
  const server=createAppServer({dataDir:directory,logger:{error(){}},...options});await server.ready;await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const base=`http://127.0.0.1:${server.address().port}`;
  const db=new DatabaseSync(join(directory,'ai-pet.sqlite'));
  t.after(async()=>{await new Promise(r=>server.close(r));await server.storageClosed;db.close();await rm(directory,{recursive:true,force:true});});
  const s=await(await fetch(base+'/api/sessions',post({pet_id:'pet',species:'dog'}))).json();
  const path=`${base}/api/sessions/${s.session_id}`;
  return {directory,server,base,db,s,path,get:async()=>await(await fetch(path)).json(),status:async id=>await(await fetch(`${path}/images/${id}/analysis-status`)).json(),retry:id=>fetch(`${path}/images/${id}/analyze`,{method:'POST'})};
}
async function upload(f,body='eye',entries=[{id:'left',view:'left'},{id:'right',view:'right'}],mode='mock') {
  const form=new FormData();form.set('mode',mode);form.set('metadata',JSON.stringify({pet_id:f.s.pet_id,session_id:f.s.session_id,species:f.s.species,body_part:body,images:entries.map(x=>({image_id:x.id,...(body==='eye'?{view:x.view}:{})}))}));
  for(const x of entries){form.set(`image:${x.id}`,new File([png()],'photo.png',{type:'image/png'}));form.set(`scenario:${x.id}`,x.scenario||'success');}
  return fetch(f.path+'/images',{method:'POST',body:form});
}
async function until(fn) {const deadline=Date.now()+2000;while(Date.now()<deadline){const result=await fn();if(result)return result;await new Promise(r=>setTimeout(r,5));}throw Error('Timed out waiting for test state');}

test('saved single-eye retry needs no file, preserves the other eye and returns the agreed contract',async t=>{
  const f=await fixture(t);assert.equal((await upload(f,'eye',[{id:'left',view:'left'},{id:'right',view:'right',scenario:'failure'}])).status,200);
  const before=await f.get();const original=f.db.prepare('SELECT * FROM images WHERE image_id=?').get('right');
  const response=await f.retry('right');assert.equal(response.status,200);const result=await response.json();validate('image-reanalysis-response',result);
  assert.equal(result.result.images.length,1);assert.equal(result.result.images[0].view,'right');assert.equal(result.result.images[0].status,'ok');
  const after=await f.get();assert.deepEqual(after.package.image_results[0].images[0],before.package.image_results[0].images[0]);assert.equal(after.session_version,before.session_version+1);
  assert.equal(f.db.prepare('SELECT uploaded_at FROM images WHERE image_id=?').get('right').uploaded_at,original.uploaded_at);
  assert.deepEqual(await f.status('right'),{session_id:f.s.session_id,image_id:'right',is_analyzing:false,last_error:null});
  assert.equal('image_analysis_operations' in after.package,false);
});

test('long-running photo does not block status, answers or another eye, and rejects same-slot replacement',async t=>{
  const waiting=gate();let block=false;
  const f=await fixture(t,{analyze:async(photo,options)=>{if(block&&options.descriptor.image_id==='right')await waiting.promise;return analyzeImage(photo,options);}});
  t.after(()=>waiting.release());
  await upload(f);const before=await f.get();block=true;
  const pending=f.retry('right');await until(async()=> (await f.status('right')).is_analyzing);
  const during=await f.get();assert.equal(during.session_version,before.session_version);assert.deepEqual(during.package,before.package);
  const duplicate=await f.retry('right');assert.equal(duplicate.status,409);assert.equal((await duplicate.json()).error.code,'image_analysis_in_progress');
  const replacement=await upload(f,'eye',[{id:'new-right',view:'right'}]);assert.equal(replacement.status,409);assert.equal((await replacement.json()).error.code,'image_analysis_in_progress');
  const q=before.pending.questions.find(q=>q.related_image_ids.includes('left'));
  const answers={pet_id:f.s.pet_id,session_id:f.s.session_id,questionnaire_id:'followup',questionnaire_version:before.pending.questionnaire_version,answers:[{question_id:q.question_id,question_instance_id:q.question_instance_id,answer_state:'unknown',value:null}]};
  assert.equal((await fetch(f.path+'/answers',post(answers))).status,200);
  const left=await f.retry('left');assert.equal(left.status,200);
  const leftResult=(await f.get()).package.image_results[0].images[0];
  waiting.release();assert.equal((await pending).status,200);
  const after=await f.get();assert.deepEqual(after.package.image_results[0].images[0],leftResult);assert.equal(after.answered[0].answer.answer_state,'unknown');
});

test('initial pair publishes persisted photo progress while preserving the two-eye downstream schema',async t=>{
  const waiting=gate();
  const f=await fixture(t,{analyze:async(photo,options)=>{if(options.descriptor.image_id==='right')await waiting.promise;return analyzeImage(photo,options);}});t.after(()=>waiting.release());
  const pending=upload(f);
  await until(async()=> (await f.get()).photos?.some(p=>p.image_id==='left'&&!p.is_analyzing));
  const during=await f.get();assert.equal(during.photos.length,2);assert.equal(during.photos.find(x=>x.image_id==='right').is_analyzing,true);
  assert.equal(during.photos.find(x=>x.image_id==='left').result.status,'ok');assert.deepEqual(during.package.image_results,[]);validate('session-package',during.package);
  const state=JSON.parse(f.db.prepare('SELECT data_json FROM sessions').get().data_json);assert.equal(state.image_analysis_operations.find(x=>x.image_id==='right').is_analyzing,true);
  waiting.release();assert.equal((await pending).status,200);const after=await f.get();validate('image-analysis-result',after.package.image_results[0]);
});

test('deadline persists timeout once, aborts the model, and discards a late result after manual retry',async t=>{
  const waiting=gate();let slow=false,calls=0,signal;
  const f=await fixture(t,{analysisTimeoutMs:30,analyze:async(photo,options)=>{calls++;if(slow){signal=options.signal;await waiting.promise;}return analyzeImage(photo,options);}});t.after(()=>waiting.release());
  await upload(f,'tongue',[{id:'tongue'}]);slow=true;const before=calls;
  const response=await f.retry('tongue');assert.equal(response.status,200);const timed=await response.json();assert.equal(timed.result.images[0].error.code,'vision_timeout');assert.equal(calls,before+1);assert.equal(signal.aborted,true);
  assert.equal((await f.status('tongue')).is_analyzing,false);assert.equal((await f.status('tongue')).last_error,null);
  slow=false;assert.equal((await f.retry('tongue')).status,200);const after=await f.get();waiting.release();await new Promise(r=>setTimeout(r,20));assert.deepEqual((await f.get()).package,after.package);assert.equal((await f.get()).session_version,after.session_version);
});

test('result-save failure keeps old result and version while exposing the operation error',async t=>{
  const f=await fixture(t);await upload(f,'tongue',[{id:'tongue'}]);const before=await f.get();
  f.db.exec(`CREATE TRIGGER reject_new_result BEFORE UPDATE OF data_json ON sessions WHEN json_extract(NEW.data_json,'$.photo_results[0].result.meta.request_id') IS NOT json_extract(OLD.data_json,'$.photo_results[0].result.meta.request_id') BEGIN SELECT RAISE(ABORT,'test save failure'); END;`);
  const response=await f.retry('tongue');assert.equal(response.status,500);assert.equal((await response.json()).error.code,'image_result_save_failed');
  const after=await f.get();assert.deepEqual(after.package,before.package);assert.equal(after.session_version,before.session_version);
  const status=await f.status('tongue');assert.equal(status.is_analyzing,false);assert.equal(status.last_error.code,'image_result_save_failed');validate('image-analysis-status-response',status);
});

test('state-save failure never calls AI and retry rejects expired, missing or nonempty requests',async t=>{
  let calls=0;const f=await fixture(t,{analyze:async(...args)=>{calls++;return analyzeImage(...args);}});await upload(f,'tongue',[{id:'tongue'}]);const before=calls;
  const invalid=await fetch(f.path+'/images/tongue/analyze',post({}));assert.equal(invalid.status,400);assert.equal(calls,before);
  f.db.exec(`CREATE TRIGGER reject_start BEFORE UPDATE OF data_json ON sessions WHEN json_extract(NEW.data_json,'$.image_analysis_operations[0].is_analyzing')=1 BEGIN SELECT RAISE(ABORT,'test start failure'); END;`);
  const rejected=await f.retry('tongue');assert.equal(rejected.status,500);assert.equal((await rejected.json()).error.code,'image_analysis_state_save_failed');assert.equal(calls,before);
  f.db.exec('DROP TRIGGER reject_start');
  f.db.prepare('UPDATE images SET expires_at=?').run('2020-01-01T00:00:00.000Z');const expired=await f.retry('tongue');assert.equal(expired.status,410);assert.equal(calls,before);assert.equal((await f.status('tongue')).is_analyzing,false);
  assert.equal((await f.retry('unknown')).status,404);
});

test('client disconnect does not cancel the Node operation',async t=>{
  const waiting=gate();let block=false;
  const f=await fixture(t,{analyze:async(photo,options)=>{if(block)await waiting.promise;return analyzeImage(photo,options);}});t.after(()=>waiting.release());await upload(f,'tongue',[{id:'tongue'}]);block=true;
  const controller=new AbortController();const request=fetch(f.path+'/images/tongue/analyze',{method:'POST',signal:controller.signal}).catch(error=>error);
  await until(async()=> (await f.status('tongue')).is_analyzing);controller.abort();await request;
  assert.equal((await f.status('tongue')).is_analyzing,true);waiting.release();await until(async()=>!(await f.status('tongue')).is_analyzing);assert.equal((await f.get()).photos[0].result.status,'ok');
});


test('restart marks persisted running work interrupted, preserves results and never starts AI automatically',async t=>{
  const directory=await mkdtemp(join(tmpdir(),'ai-pet-jobs-restart-'));let server;let calls=0;
  const start=async()=>{server=createAppServer({dataDir:directory,logger:{error(){}},analyze:async(...args)=>{calls++;return analyzeImage(...args);}});await server.ready;await new Promise(r=>server.listen(0,'127.0.0.1',r));return `http://127.0.0.1:${server.address().port}`;};
  t.after(async()=>{if(server){await new Promise(r=>server.close(r));await server.storageClosed;}await rm(directory,{recursive:true,force:true});});
  const base=await start();const session=await(await fetch(base+'/api/sessions',post({pet_id:'pet',species:'dog'}))).json();
  const f={s:session,path:`${base}/api/sessions/${session.session_id}`};await upload(f,'tongue',[{id:'tongue'}]);const saved=await(await fetch(f.path)).json();
  await new Promise(r=>server.close(r));await server.storageClosed;server=null;
  const db=new DatabaseSync(join(directory,'ai-pet.sqlite'));const row=db.prepare('SELECT data_json FROM sessions').get();const state=JSON.parse(row.data_json);state.image_analysis_operations[0].is_analyzing=true;db.prepare('UPDATE sessions SET data_json=?').run(JSON.stringify(state));db.close();
  const count=calls;const restoredBase=await start();assert.equal(calls,count);
  const status=await(await fetch(`${restoredBase}/api/sessions/${session.session_id}/images/tongue/analysis-status`)).json();assert.equal(status.is_analyzing,false);assert.equal(status.last_error.code,'image_analysis_interrupted');
  const restored=await(await fetch(`${restoredBase}/api/sessions/${session.session_id}`)).json();assert.equal(restored.session_version,saved.session_version);assert.deepEqual(restored.package,saved.package);assert.equal(restored.photos[0].mode,'mock');
  const response=await fetch(`${restoredBase}/api/sessions/${session.session_id}/images/tongue/analyze`,{method:'POST'});assert.equal(response.status,200);assert.equal(calls,count+1);
});


test('upload validation rejects unknown descriptor fields before saving or calling AI',async t=>{
  let calls=0;const f=await fixture(t,{analyze:async(...args)=>{calls++;return analyzeImage(...args);}});
  const form=new FormData();form.set('mode','mock');form.set('metadata',JSON.stringify({pet_id:f.s.pet_id,session_id:f.s.session_id,species:f.s.species,body_part:'tongue',images:[{image_id:'invalid',unexpected:'value'}]}));form.set('image:invalid',new File([png()],'photo.png',{type:'image/png'}));
  const response=await fetch(f.path+'/images',{method:'POST',body:form});assert.equal(response.status,400);assert.equal(calls,0);assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM images').get().n,0);assert.equal((await f.get()).session_version,1);
});


test('cancel preserves previous result, version and answers, aborts waiting and discards a late model value', async t => {
  const waiting=gate(); let slow=false, signal;
  const f=await fixture(t,{analyze:async(photo,options)=>{if(slow){signal=options.signal;await waiting.promise;}return analyzeImage(photo,options);}});
  t.after(()=>waiting.release()); await upload(f,'tongue',[{id:'tongue'}]);
  const before=await f.get(); slow=true; const pending=f.retry('tongue');
  await until(()=>signal);
  const response=await fetch(f.path+'/images/tongue/cancel',{method:'POST'});assert.equal(response.status,200);
  const status=await response.json();validate('image-analysis-status-response',status);
  assert.equal(status.is_analyzing,false);assert.equal(status.last_error.code,'image_analysis_cancelled');assert.equal(signal.aborted,true);
  assert.equal((await pending).status,409);
  const after=await f.get();assert.deepEqual(after.package,before.package);assert.equal(after.session_version,before.session_version);
  assert.equal((await fetch(f.path+'/images/tongue/cancel',{method:'POST'})).status,200);
  slow=false;assert.equal((await f.retry('tongue')).status,200);const retried=await f.get();
  waiting.release();await new Promise(r=>setTimeout(r,20));assert.deepEqual((await f.get()).package,retried.package);
});

test('cancel one initial eye keeps the other result; cancelled original survives restart and can be retried',async t=>{
  const waiting=gate();let slow=true,started=false;
  const f=await fixture(t,{analyze:async(photo,options)=>{if(slow&&options.descriptor.image_id==='right'){started=true;await waiting.promise;}return analyzeImage(photo,options);}});t.after(()=>waiting.release());
  const pending=upload(f);await until(()=>started);
  await until(async()=> (await f.get()).photos.find(p=>p.image_id==='left')?.result);
  const before=await f.get();assert.equal((await fetch(f.path+'/images/right/cancel',{method:'POST'})).status,200);
  assert.equal((await pending).status,200);const after=await f.get();assert.deepEqual(after.photos.find(p=>p.image_id==='left').result,before.photos.find(p=>p.image_id==='left').result);
  assert.equal(after.photos.find(p=>p.image_id==='right').result,null);assert.deepEqual(after.package.image_results,[]);
  assert.equal((await fetch(f.path+'/images/right')).status,200);
  const reader=createAppServer({dataDir:f.directory,logger:{error(){}}});await reader.ready;await new Promise(r=>reader.listen(0,'127.0.0.1',r));
  const saved=await(await fetch(`http://127.0.0.1:${reader.address().port}/api/sessions/${f.s.session_id}`)).json();
  assert.equal(saved.photos.find(p=>p.image_id==='right').last_error.code,'image_analysis_cancelled');
  await new Promise(r=>reader.close(r));await reader.storageClosed;
  slow=false;assert.equal((await f.retry('right')).status,200);validate('image-analysis-result',(await f.get()).package.image_results[0]);waiting.release();
});

test('cancel failure does not abort or claim cancellation; finished and unknown photos are handled explicitly',async t=>{
  const waiting=gate();let slow=false,signal;
  const f=await fixture(t,{analyze:async(photo,options)=>{if(slow){signal=options.signal;await waiting.promise;}return analyzeImage(photo,options);}});t.after(()=>waiting.release());
  await upload(f,'tongue',[{id:'tongue'}]);
  const completed=await(await fetch(f.path+'/images/tongue/cancel',{method:'POST'})).json();assert.equal(completed.last_error,null);
  assert.equal((await fetch(f.path+'/images/missing/cancel',{method:'POST'})).status,404);
  assert.equal((await fetch(f.path+'/images/tongue/cancel',post({}))).status,400);
  slow=true;const pending=f.retry('tongue');await until(()=>signal);
  f.db.exec("CREATE TRIGGER reject_cancel BEFORE UPDATE OF data_json ON sessions WHEN json_extract(NEW.data_json,'$.image_analysis_operations[0].last_error.code')='image_analysis_cancelled' BEGIN SELECT RAISE(ABORT,'test cancel save failure'); END;");
  const rejected=await fetch(f.path+'/images/tongue/cancel',{method:'POST'});assert.equal(rejected.status,500);assert.equal((await rejected.json()).error.code,'image_analysis_cancel_save_failed');
  assert.equal(signal.aborted,false);assert.equal((await f.status('tongue')).is_analyzing,true);
  f.db.exec('DROP TRIGGER reject_cancel');waiting.release();assert.equal((await pending).status,200);
});


test('manual Groq selection uses only Groq credentials, persists source and reuses originals when switching providers',async t=>{
 const calls=[];
 const f=await fixture(t,{apiKey:'gemini-test',model:'gemini-model',groqApiKey:'groq-test',groqModel:'groq-model',analyze:async(p,o)=>{
  calls.push({mode:o.mode,key:o.apiKey,model:o.model});
  if(o.mode==='mock')return analyzeImage(p,o);
  const demo=await analyzeImage(p,{...o,mode:'mock'});
  const observations=Object.fromEntries(Object.entries(demo.observations).map(([k,v])=>[k,{detail:'clear',finding:typeof v==='string'?v:v.finding,...(o.body==='tongue'?{regions:v.regions}:{})}]));
  return analyzeImage(p,{...o,analyzer:async()=>({subject:'dog',target_visible:true,issues:[],retake_required:false,visible_regions:o.body==='tongue'?['tip','body']:[],observations})});
 }});
 const config=await(await fetch(f.base+'/api/config')).json();assert.equal(config.groq_available,true);assert.equal(config.live_available,true);assert.equal(JSON.stringify(config).includes('groq-test'),false);
 await upload(f);const before=await f.get();
 const response=await fetch(f.path+'/images/right/analyze',post({mode:'groq'}));assert.equal(response.status,200);const data=await response.json();assert.equal(data.result.images[0].meta.source,'groq');assert.deepEqual(calls.at(-1),{mode:'groq',key:'groq-test',model:'groq-model'});
 const after=await f.get();assert.equal(after.photos.find(p=>p.image_id==='right').mode,'groq');assert.deepEqual(after.package.image_results[0].images[0],before.package.image_results[0].images[0]);
 assert.equal((await f.retry('right')).status,200);assert.equal(calls.at(-1).mode,'groq');
 assert.equal((await upload(f,'tongue',[{id:'groq-tongue'}],'groq')).status,200);assert.equal(calls.at(-1).mode,'groq');
 assert.equal((await fetch(f.path+'/images/right/analyze',post({mode:'live'}))).status,200);assert.deepEqual(calls.at(-1),{mode:'live',key:'gemini-test',model:'gemini-model'});
 assert.equal((await fetch(f.path+'/images/right/analyze',post({mode:'other'}))).status,400);
});

test('unconfigured Groq is disabled and rejected before upload or retry without changing saved mode',async t=>{
 const f=await fixture(t,{groqApiKey:'',groqModel:'groq-model'});assert.equal((await(await fetch(f.base+'/api/config')).json()).groq_available,false);
 assert.equal((await upload(f,'tongue',[{id:'groq'}],'groq')).status,503);assert.equal((await f.get()).photos.length,0);
 await upload(f,'tongue',[{id:'tongue'}]);const before=await f.get();assert.equal((await fetch(f.path+'/images/tongue/analyze',post({mode:'groq'}))).status,503);assert.deepEqual((await f.get()).photos,before.photos);
});

test('a first upload with only one eye says in plain words that both are needed',async t=>{
  const f=await fixture(t);const response=await upload(f,'eye',[{id:'left',view:'left'}]);
  assert.equal(response.status,400);assert.match((await response.json()).error.message,/左眼和右眼各一張/);
});
