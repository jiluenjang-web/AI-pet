import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { createAppServer } from '../src/server.mjs';
import { validate } from '../src/validation.mjs';
import { png } from './helpers.mjs';

const json=value=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
async function until(fn) { const end=Date.now()+3000;while(Date.now()<end){const value=await fn();if(value)return value;await new Promise(r=>setTimeout(r,5));}throw Error('Test condition not reached'); }
async function fixture(t, options={}) {
  const directory=await mkdtemp(join(tmpdir(),'ai-pet-handoff-'));
  const calls={start:[],cancel:[]};let notify=options.notify,cancel=options.cancel;
  const downstream=createServer(async(req,res)=>{
    const chunks=[];for await(const chunk of req)chunks.push(chunk);const text=Buffer.concat(chunks).toString();
    const id=req.url.endsWith('/cancel')?decodeURIComponent(req.url.split('/')[3]):JSON.parse(text).health_advice_request_id;
    const entry={id,body:text?JSON.parse(text):null};const cancelling=req.url.endsWith('/cancel');calls[cancelling?'cancel':'start'].push(entry);
    const handler=cancelling?cancel:notify;
    const reply=handler?await handler(entry,res):{status:cancelling?200:202,data:cancelling?{health_advice_request_id:id,status:'cancelled'}:{health_advice_request_id:id}};
    if(reply&&!res.destroyed){res.writeHead(reply.status,{'Content-Type':'application/json'});res.end(JSON.stringify(reply.data));}
  });
  await new Promise(r=>downstream.listen(0,'127.0.0.1',r));
  let app,base;
  const start=async()=>{app=createAppServer({dataDir:directory,logger:{error(){}},healthAdviceBaseUrl:`http://127.0.0.1:${downstream.address().port}`,healthAdviceOptions:{timeoutMs:200,retryDelays:[5,10],...options.delivery},...(options.analyze?{analyze:options.analyze}:{})});await app.ready;await new Promise(r=>app.listen(0,'127.0.0.1',r));base=`http://127.0.0.1:${app.address().port}`;};
  await start();const db=new DatabaseSync(join(directory,'ai-pet.sqlite'));
  t.after(async()=>{await new Promise(r=>app.close(r));await app.storageClosed;downstream.closeAllConnections();await new Promise(r=>downstream.close(r));db.close();await rm(directory,{recursive:true,force:true});});
  const s=await(await fetch(base+'/api/sessions',json({pet_id:'pet-test',species:'dog'}))).json();
  return {directory,db,s,calls,get base(){return base;},setNotify:fn=>{notify=fn;},setCancel:fn=>{cancel=fn;},row:id=>db.prepare('SELECT * FROM health_advice_requests WHERE health_advice_request_id=?').get(id),
    async restart(){await new Promise(r=>app.close(r));await app.storageClosed;await start();},
    create:payload=>fetch(base+'/api/health-advice-requests',json(payload)),
    data:id=>fetch(`${base}/api/health-advice-requests/${encodeURIComponent(id)}`),
    status:async id=>await(await fetch(`${base}/api/health-advice-requests/${encodeURIComponent(id)}/status`)).json(),
    notify:(id,value)=>fetch(`${base}/api/health-advice-requests/${encodeURIComponent(id)}/status`,json(value)),
    cancel:id=>fetch(`${base}/api/health-advice-requests/${encodeURIComponent(id)}/cancel`,{method:'POST'}),
    dispatch:id=>fetch(`${base}/api/health-advice-requests/${encodeURIComponent(id)}/dispatch`,{method:'POST'}),
    session:async()=>await(await fetch(`${base}/api/sessions/${s.session_id}`)).json()};
}
async function seed(f) {
  const form=new FormData();form.set('mode','mock');form.set('metadata',JSON.stringify({pet_id:f.s.pet_id,session_id:f.s.session_id,species:f.s.species,body_part:'tongue',images:[{image_id:'tongue'}]}));form.set('image:tongue',new File([png()],'photo.png',{type:'image/png'}));
  const response=await fetch(`${f.base}/api/sessions/${f.s.session_id}/images`,{method:'POST',body:form});assert.equal(response.status,200);return response.json();
}
const current=(s,id)=>({health_advice_request_id:id,source:{use_previous_snapshot:false,session_id:s.session_id,session_version:s.session_version}});
async function answer(f) {const s=await f.session();const q=s.pending.questions[0];return fetch(`${f.base}/api/sessions/${s.session_id}/answers`,json({pet_id:s.pet_id,session_id:s.session_id,questionnaire_id:'followup',questionnaire_version:s.pending.questionnaire_version,answers:[{question_id:q.question_id,question_instance_id:q.question_instance_id,answer_state:'unknown',value:null}]}));}


test('create persists immutable snapshot and source atomically; replay wins over later session changes',async t=>{
  const f=await fixture(t);const s=await seed(f);const payload=current(s,'request-1');const response=await f.create(payload);assert.equal(response.status,201);assert.deepEqual(await response.json(),{health_advice_request_id:'request-1'});
  await until(()=>f.row('request-1').request_status==='delivered');assert.deepEqual(f.calls.start[0].body,{health_advice_request_id:'request-1'});
  const snapshot=await(await f.data('request-1')).json();validate('health-advice-request-data',snapshot);assert.deepEqual(snapshot.session_package,s.package);
  assert.equal((await f.session()).session_version,s.session_version);assert.equal((await f.session()).health_advice_request_id,'request-1');
  assert.equal((await answer(f)).status,200);assert.equal((await f.create(payload)).status,200);assert.equal(f.calls.start.length,1);
  assert.deepEqual(await(await f.data('request-1')).json(),snapshot);
  const conflict=await f.create(current(await f.session(),'request-1'));assert.equal(conflict.status,409);assert.equal((await conflict.json()).error.code,'health_advice_request_id_conflict');
  await f.restart();assert.equal((await f.create(payload)).status,200);assert.equal(f.calls.start.length,1);assert.deepEqual(await(await f.data('request-1')).json(),snapshot);
});

test('creation rejects malformed, missing, stale, unusable and active sources in the approved order',async t=>{
  const f=await fixture(t);
  for(const [payload,status,code] of [[{},400,'invalid_request'],[current({...f.s,session_id:'missing'},'missing'),404,'session_not_found'],[{health_advice_request_id:'previous',source:{use_previous_snapshot:true,health_advice_request_id:'none'}},404,'health_advice_request_not_found'],[current(f.s,'empty'),422,'usable_image_required']]){
    const response=await f.create(payload);assert.equal(response.status,status);assert.equal((await response.json()).error.code,code);
  }
  const s=await seed(f);const stale=await f.create(current(f.s,'stale'));assert.equal(stale.status,409);assert.equal((await stale.json()).error.code,'session_version_conflict');
  assert.equal((await f.create(current(s,'active'))).status,201);
  const busy=await f.create(current(s,'second'));assert.equal(busy.status,409);assert.equal((await busy.json()).error.code,'health_advice_request_in_progress');
  const repeatInvalid=await f.create({health_advice_request_id:'active'});assert.equal(repeatInvalid.status,400);
  const previous=await f.create({health_advice_request_id:'retry',source:{use_previous_snapshot:true,health_advice_request_id:'active'}});assert.equal(previous.status,409);assert.equal((await previous.json()).error.code,'source_request_not_failed');
});

test('concurrent creates deduplicate same ID and enforce one active request per session',async t=>{
  const f=await fixture(t);const s=await seed(f);const payload=current(s,'same');
  const pair=await Promise.all([f.create(payload),f.create(payload)]);assert.deepEqual(pair.map(x=>x.status).sort(),[200,201]);
  const other=await f.create(current(s,'other'));assert.equal(other.status,409);await until(()=>f.calls.start.length===1);assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM health_advice_requests').get().n,1);
});

test('failed analysis retry creates a new ID with the original snapshot, not the changed session',async t=>{
  const f=await fixture(t);const s=await seed(f);await f.create(current(s,'old'));const original=f.row('old').snapshot_json;
  const failed={health_advice_request_id:'old',status:'failed',error:{code:'analysis_failed',message:'健康建議分析失敗，請稍後再試。'}};assert.equal((await f.notify('old',failed)).status,200);
  await answer(f);const response=await f.create({health_advice_request_id:'new',source:{use_previous_snapshot:true,health_advice_request_id:'old'}});assert.equal(response.status,201);assert.equal(f.row('new').snapshot_json,original);assert.equal(f.row('old').status,'failed');assert.equal((await f.status('old')).error.code,'analysis_failed');
});

test('database insert failure rolls back source metadata and never notifies downstream',async t=>{
  const f=await fixture(t);const s=await seed(f);f.db.exec("CREATE TRIGGER reject_request BEFORE INSERT ON health_advice_requests BEGIN SELECT RAISE(ABORT,'test save failure'); END;");
  const response=await f.create(current(s,'cannot-save'));assert.equal(response.status,500);assert.equal(f.row('cannot-save'),undefined);assert.equal(f.calls.start.length,0);const after=await f.session();assert.equal(after.session_version,s.session_version);assert.equal(after.health_advice_request_id,null);
});

test('delivery retries at most three times and manual resend is one attempt using the same ID',async t=>{
  const f=await fixture(t,{notify:()=>({status:503,data:{}})});const s=await seed(f);await f.create(current(s,'delivery'));
  await until(()=>f.row('delivery').request_status==='failed');assert.equal(f.calls.start.length,3);assert.equal(f.row('delivery').request_attempts,3);assert.equal(f.row('delivery').status,'processing');assert.equal(f.row('delivery').error_json,null);
  f.setNotify(({id})=>({status:202,data:{health_advice_request_id:id}}));assert.equal((await f.dispatch('delivery')).status,200);await until(()=>f.row('delivery').request_status==='delivered');assert.equal(f.calls.start.length,4);assert.equal(f.row('delivery').request_attempts,4);assert.equal(f.row('delivery').last_request_error,null);
  await f.dispatch('delivery');assert.equal(f.calls.start.length,4);assert.equal((await f.session()).session_version,s.session_version);
});

test('wrong receipt ID is not delivered or automatically retried',async t=>{
  const f=await fixture(t,{notify:()=>({status:202,data:{health_advice_request_id:'wrong'}})});await f.create(current(await seed(f),'protocol'));
  await until(()=>f.row('protocol').request_status==='failed');assert.equal(f.row('protocol').request_attempts,1);assert.equal(f.calls.start.length,1);assert.match(f.row('protocol').last_request_error,/ID/);
});

test('callback ID and error rules are checked; terminal states cannot be overwritten',async t=>{
  const f=await fixture(t);await f.create(current(await seed(f),'terminal'));
  assert.equal((await f.notify('terminal',{health_advice_request_id:'wrong',status:'completed'})).status,400);
  assert.equal((await f.notify('terminal',{health_advice_request_id:'terminal',status:'failed'})).status,400);
  const completed={health_advice_request_id:'terminal',status:'completed'};assert.equal((await f.notify('terminal',completed)).status,200);assert.equal((await f.notify('terminal',completed)).status,200);
  const conflict=await f.notify('terminal',{health_advice_request_id:'terminal',status:'cancelled'});assert.equal(conflict.status,409);assert.equal((await f.status('terminal')).status,'completed');
  const cancel=await f.cancel('terminal');assert.equal(cancel.status,200);assert.equal((await cancel.json()).status,'completed');assert.equal(f.calls.cancel.length,0);
});

test('cancel stops future delivery retries, preserves data, and waits for confirmed cancellation',async t=>{
  const f=await fixture(t,{notify:()=>({status:503,data:{}}),cancel:({id})=>({status:202,data:{health_advice_request_id:id,status:'cancelling'}}),delivery:{retryDelays:[1000,1000]}});const s=await seed(f);await f.create(current(s,'cancel'));
  await until(()=>f.row('cancel').request_attempts===1);const response=await f.cancel('cancel');assert.equal(response.status,202);assert.equal((await response.json()).status,'cancelling');assert.equal(f.calls.cancel[0].body,null);
  assert.equal(f.row('cancel').status,'cancelling');const count=f.calls.start.length;await new Promise(r=>setTimeout(r,25));assert.equal(f.calls.start.length,count);
  assert.equal((await f.notify('cancel',{health_advice_request_id:'cancel',status:'cancelled'})).status,200);assert.equal((await f.cancel('cancel')).status,200);assert.equal(f.calls.cancel.length,1);assert.deepEqual((await f.session()).package,s.package);assert.equal((await f.session()).session_version,s.session_version);
});

test('cancel timeout remains cancelling; retry can confirm, and completion wins if already reported',async t=>{
  const f=await fixture(t,{cancel:()=>null,delivery:{timeoutMs:30}});await f.create(current(await seed(f),'unconfirmed'));
  const response=await f.cancel('unconfirmed');assert.equal(response.status,202);assert.equal((await response.json()).status,'cancelling');
  f.setCancel(async({id})=>{await f.notify(id,{health_advice_request_id:id,status:'completed'});return {status:200,data:{health_advice_request_id:id,status:'cancelled'}};});
  const second=await f.cancel('unconfirmed');assert.equal(second.status,200);assert.equal((await second.json()).status,'completed');
});

test('SSE sends current status immediately and delivers persisted changes; terminal reconnect is immediate',async t=>{
  const f=await fixture(t);await f.create(current(await seed(f),'events'));
  const response=await fetch(`${f.base}/api/health-advice-requests/events/events`);assert.match(response.headers.get('content-type'),/text\/event-stream/);
  const reader=response.body.getReader();const decoder=new TextDecoder();let text='';
  async function receive(pattern){await until(async()=>{if(pattern.test(text))return true;const chunk=await reader.read();text+=decoder.decode(chunk.value??new Uint8Array());return pattern.test(text);});}
  await receive(/event: status\ndata:.*"status":"processing"/);assert.match(text,/event: delivery/);
  await f.notify('events',{health_advice_request_id:'events',status:'completed'});await receive(/"status":"completed"/);await reader.cancel();
  const reconnect=await fetch(`${f.base}/api/health-advice-requests/events/events`);const next=reconnect.body.getReader();const first=decoder.decode((await next.read()).value);assert.match(first,/"status":"completed"/);await next.cancel();
});


test('session metadata write failure rolls back the inserted request as well as the snapshot',async t=>{
  const f=await fixture(t);const s=await seed(f);
  f.db.exec("CREATE TRIGGER reject_source BEFORE UPDATE OF data_json ON sessions WHEN json_extract(NEW.data_json,'$.health_advice_requests') IS NOT NULL BEGIN SELECT RAISE(ABORT,'test source metadata failure'); END;");
  const response=await f.create(current(s,'atomic-failure'));assert.equal(response.status,500);assert.equal(f.row('atomic-failure'),undefined);assert.equal(f.calls.start.length,0);assert.equal((await f.session()).health_advice_request_id,null);assert.equal((await f.session()).session_version,s.session_version);
});

test('callback is acknowledged only after persistence and SSE does not claim a failed save completed',async t=>{
  const f=await fixture(t);await f.create(current(await seed(f),'save-status'));
  f.db.exec("CREATE TRIGGER reject_terminal BEFORE UPDATE OF status ON health_advice_requests WHEN NEW.status='completed' BEGIN SELECT RAISE(ABORT,'test status save failure'); END;");
  const response=await f.notify('save-status',{health_advice_request_id:'save-status',status:'completed'});assert.equal(response.status,500);assert.equal((await f.status('save-status')).status,'processing');
  f.db.exec('DROP TRIGGER reject_terminal');assert.equal((await f.notify('save-status',{health_advice_request_id:'save-status',status:'completed'})).status,200);
});

test('request creation waits for photo operations and does not send while the model is running',async t=>{
  let release;const gate=new Promise(r=>{release=r;});const f=await fixture(t,{analyze:async(photo,options)=>{await gate;const {analyzeImage}=await import('../src/vision/analyze.mjs');return analyzeImage(photo,options);}});t.after(()=>release());
  const pending=seed(f);await until(async()=> (await f.session()).photos.some(x=>x.is_analyzing));
  const during=await f.session();const response=await f.create(current(during,'too-early'));assert.equal(response.status,409);assert.equal((await response.json()).error.code,'photo_analysis_in_progress');assert.equal(f.calls.start.length,0);release();await pending;
});


test('restart resumes a pending delivery with its saved attempt budget and original source',async t=>{
  const f=await fixture(t,{notify:()=>({status:503,data:{}}),delivery:{retryDelays:[500,500]}});const s=await seed(f);const payload=current(s,'resume');await f.create(payload);
  await until(()=>f.row('resume').request_attempts===1&&f.row('resume').last_request_error);f.setNotify(({id})=>({status:202,data:{health_advice_request_id:id}}));
  await f.restart();await until(()=>f.row('resume').request_status==='delivered');assert.equal(f.row('resume').request_attempts,2);assert.equal((await f.create(payload)).status,200);assert.equal(f.calls.start.length,2);
});

test('restart continues a saved cancellation without resending a start request',async t=>{
  const f=await fixture(t,{cancel:({id})=>({status:202,data:{health_advice_request_id:id,status:'cancelling'}})});await f.create(current(await seed(f),'resume-cancel'));await until(()=>f.calls.start.length===1);
  assert.equal((await f.cancel('resume-cancel')).status,202);const starts=f.calls.start.length;
  f.setCancel(({id})=>({status:200,data:{health_advice_request_id:id,status:'cancelled'}}));await f.restart();await until(()=>f.row('resume-cancel').status==='cancelled');assert.equal(f.calls.start.length,starts);assert.equal(f.calls.cancel.length,2);
});

test('intake requires every reply, freezes each version and persists the matching report through restart',async t=>{
  const f=await fixture(t);
  const s=await (await fetch(f.base+'/api/sessions',json({pet_id:'dog',species:'dog',intake_version:'general-intake-v1'}))).json();
  f.s=s;
  let state=await seed(f);
  const path='/api/sessions/'+s.session_id;
  assert.equal((await f.create(current(state,'missing'))).status,422);
  const edit=async answers=>{
    const r=await fetch(f.base+path+'/answers',json({...s.package.questionnaire_responses[0],answers}));
    assert.equal(r.status,200);return r.json();
  };
  const answer=(id,value,time)=>{
    const q=s.general_questions.questions.find(q=>q.question_id===id);
    return {question_id:id,question_instance_id:q.question_instance_id,value,answer_state:value===null?'unknown':'answered',edited_at:time};
  };
  const required=s.layout.filter(x=>x.required&&x.id!=='species').map(f=>answer(f.id,null,100));
  state=await edit([...required,answer('weight_kg',5,100)]);
  for(const id of ['first','second']){
    if(id==='second') state=await edit([answer('weight_kg',7,200)]);
    assert.equal((await f.create(current(state,id))).status,201);
    assert.equal((await f.notify(id,{health_advice_request_id:id,status:'completed',report:'report-'+id})).status,200);
  }
  assert.equal((await f.create(current(state,'duplicate'))).status,409);
  await f.restart();
  const history=await (await fetch(f.base+path+'/history')).json();
  assert.deepEqual(history.map(row=>[row.report,row.package.questionnaire_responses[0].answers.find(a=>a.question_id==='weight_kg').value]),[['report-second',7],['report-first',5]]);
  assert.equal((await f.status('first')).report,'report-first');
});
