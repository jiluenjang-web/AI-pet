import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAppServer} from '../src/server.mjs';
import {analyzeImage} from '../src/vision/analyze.mjs';
import {validate} from '../src/validation.mjs';
import {png} from './helpers.mjs';
const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
async function fixture(t,options={}){
 const directory=await mkdtemp(join(tmpdir(),'ai-pet-general-'));let server,base;
 async function open(){server=createAppServer({dataDir:directory,logger:{error(){}},...options});await server.ready;await new Promise(r=>server.listen(0,'127.0.0.1',r));base=`http://127.0.0.1:${server.address().port}`;}
 async function close(){await new Promise(r=>server.close(r));await server.storageClosed;}
 await open();const session=await(await fetch(base+'/api/sessions',post({pet_id:'pet',species:'dog'}))).json();const path=()=>`${base}/api/sessions/${session.session_id}`;
 t.after(async()=>{await close();await rm(directory,{recursive:true,force:true});});
 return {session,path,get:async()=>await(await fetch(path())).json(),save:payload=>fetch(path()+'/answers',post(payload)),async restart(){await close();await open();}};
}
function payload(s,index,value,answer_state='answered'){
 const q=s.general_questions.questions[index];return{pet_id:s.pet_id,session_id:s.session_id,questionnaire_id:'general',questionnaire_version:s.general_questions.questionnaire_version,answers:[{question_id:q.question_id,question_instance_id:q.question_instance_id,answer_state,value}]};
}
const general=s=>s.package.questionnaire_responses.find(x=>x.questionnaire_id==='general');

test('general questionnaire serves the v0.1 fixed question set and persists, restores and edits answers in the general package',async t=>{
 const f=await fixture(t),s=f.session;validate('question-set',s.general_questions);assert.equal(s.general_questions.questions.length,11);assert.equal(new Set(s.general_questions.questions.map(q=>q.answer_type)).size,5);
 const combined=payload(s,0,'Mochi');combined.answers=[...['Mochi',5.2,'indoor',['walk','play'],'2026-12-17'].map((value,i)=>payload(s,i,value).answers[0])];
 assert.equal((await f.save(combined)).status,200);let saved=await f.get();assert.equal(general(saved).answers.length,6);assert.equal(saved.session_version,s.session_version+1);assert.equal(general(saved).answers[0].value,'dog');validate('session-package',saved.package);
 await f.restart();const restored=await f.get();assert.deepEqual(general(restored),general(saved));assert.deepEqual(restored.general_questions,s.general_questions);
 assert.equal((await f.save(payload(restored,0,'Mochi updated'))).status,200);saved=await f.get();assert.equal(general(saved).answers.length,6);assert.equal(general(saved).answers.find(a=>a.question_id==='pet_name').value,'Mochi updated');
});

test('general demo rejects forged species, wrong version/options/date/number and never changes confirmed species',async t=>{
 const f=await fixture(t),s=f.session;
 const invalid=[payload(s,1,-1),payload(s,2,'unlisted'),payload(s,3,['none','play']),payload(s,4,'2026-99-99'),payload(s,0,null,'not_asked'),{...payload(s,0,'Mochi'),questionnaire_version:'wrong'}];
 invalid.push({...payload(s,0,'cat'),answers:[{question_id:'species',question_instance_id:`general-${s.session_id}`,answer_state:'answered',value:'cat'}]});
 for(const p of invalid)assert.equal((await f.save(p)).status,400);
 const after=await f.get();assert.equal(after.species,'dog');assert.equal(after.session_version,s.session_version);assert.deepEqual(after.package,s.package);
});

test('unknown and skipped general answers are explicit, upsert without duplicates, and no-op saves do not change version',async t=>{
 const f=await fixture(t);assert.equal((await f.save(payload(f.session,0,null,'unknown'))).status,200);let s=await f.get();const version=s.session_version;
 await f.save(payload(s,0,null,'unknown'));assert.equal((await f.get()).session_version,version);
 await f.save(payload(s,0,null,'skipped'));s=await f.get();assert.equal(general(s).answers.length,2);assert.equal(general(s).answers[1].answer_state,'skipped');assert.equal(general(s).answers[1].value,null);assert.equal(s.answered.length,0);
});

test('general answers saved during photo analysis survive the later photo result',async t=>{
 let release,started=false;const gate=new Promise(r=>release=r);
 const f=await fixture(t,{analyze:async(p,o)=>{started=true;await gate;return analyzeImage(p,o);}});t.after(()=>release());
 const form=new FormData();form.set('metadata',JSON.stringify({pet_id:'pet',session_id:f.session.session_id,species:'dog',body_part:'tongue',images:[{image_id:'general-photo'}]}));form.set('image:general-photo',new File([png()],'synthetic.png',{type:'image/png'}));
 const pending=fetch(f.path()+'/images',{method:'POST',body:form});while(!started)await new Promise(r=>setTimeout(r,5));
 assert.equal((await f.save(payload(f.session,0,'saved while waiting'))).status,200);release();assert.equal((await pending).status,200);
 const s=await f.get();assert.equal(general(s).answers[1].value,'saved while waiting');assert.equal(s.photos[0].result.status,'ok');
});
