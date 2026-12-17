import {test} from 'node:test';
import assert from 'node:assert/strict';
import {callGroq,defaultGroqModel} from '../src/vision/groq.mjs';
import {modelSchema} from '../src/vision/model-contract.mjs';
import {analyzeImage} from '../src/vision/analyze.mjs';
import {fields} from '../src/vision/features.mjs';
import {validate} from '../src/validation.mjs';
import {photo} from './helpers.mjs';
const raw=body=>({subject:'dog',target_visible:true,issues:[],retake_required:false,visible_regions:body==='tongue'?['tip','body']:[],observations:Object.fromEntries(Object.keys(fields(body)).map(k=>[k,{detail:'clear',finding:'not_observed',...(body==='tongue'?{regions:[]}:{})}]))});
const options={body:'tongue',species:'dog',apiKey:'test-groq-key',model:defaultGroqModel};
test('Groq sends one authenticated image request with the shared schema and species instructions',async()=>{
 let sent,url,init,calls=0;
 const result=await callGroq(photo(),{...options,fetchImpl:async(u,i)=>{url=u;init=i;sent=JSON.parse(i.body);calls++;return Response.json({choices:[{finish_reason:'stop',message:{content:JSON.stringify(raw('tongue'))}}]});}});
 assert.equal(calls,1);assert.equal(url,'https://api.groq.com/openai/v1/chat/completions');assert.equal(init.headers.Authorization,'Bearer test-groq-key');assert.equal(sent.model,defaultGroqModel);
 assert.equal(sent.response_format.json_schema.strict,true);assert.deepEqual(sent.response_format.json_schema.schema,modelSchema('tongue'));assert.match(sent.messages[0].content,/狗/);assert.match(sent.messages[1].content[1].image_url.url,/^data:image\/png;base64,/);assert.equal(result.subject,'dog');
});
test('Groq quota, authorization, missing model, busy and network errors never retry or fall back',async()=>{
 for(const [status,code]of[[429,'vision_quota'],[401,'vision_access_denied'],[403,'vision_access_denied'],[404,'vision_model_unavailable'],[503,'vision_upstream']]){
  let calls=0;await assert.rejects(callGroq(photo(),{...options,fetchImpl:async()=>{calls++;return new Response('',{status});}}),{code});assert.equal(calls,1);
 }
 await assert.rejects(callGroq(photo(),{...options,fetchImpl:async()=>{throw Error('network');}}),{code:'vision_network'});
});
test('Groq rejects truncated, refused and malformed output rather than producing successful observations',async()=>{
 for(const payload of[{choices:[{finish_reason:'length',message:{content:'{}'}}]},{choices:[{finish_reason:'stop',message:{refusal:'blocked'}}]},{choices:[{finish_reason:'stop',message:{content:'not JSON'}}]}]){
  await assert.rejects(callGroq(photo(),{...options,fetchImpl:async()=>Response.json(payload)}));
 }
 const result=await analyzeImage(photo(),{...options,mode:'groq',body:'tongue',descriptor:{image_id:'groq'},analyzer:async()=>({})});assert.equal(result.status,'processing_failed');assert.equal(result.meta.source,'groq');
});
test('Groq receives abort and honors the shared single-call deadline',async()=>{
 const keep=setTimeout(()=>{},1000);let calls=0;
 try{await assert.rejects(callGroq(photo(),{...options,timeoutMs:5,fetchImpl:async(u,{signal})=>{calls++;return new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(signal.reason),{once:true}));}}),{code:'vision_timeout'});assert.equal(calls,1);}finally{clearTimeout(keep);}
});
test('Groq eye and tongue results use the existing observations contract and require a model name',async()=>{
 for(const body of ['eye','tongue']){
  const result=await analyzeImage(photo(),{...options,mode:'groq',body,descriptor:{image_id:'groq',...(body==='eye'?{view:'left'}:{})},analyzer:async()=>raw(body)});
  validate('image-reanalysis-response',{session_version:1,result:{pet_id:'pet',session_id:'session',body_part:body,images:[result]}});assert.equal(result.status,'ok');assert.equal(result.meta.source,'groq');assert.equal(result.meta.model,defaultGroqModel);assert.equal('safety' in result,false);
 }
 const example=await import('../contracts/examples/groq-result.json',{with:{type:'json'}});const bad=structuredClone(example.default);bad.images[0].meta.model=null;assert.throws(()=>validate('image-analysis-result',bad));
});


test('Groq 429 shows retry guidance and remains a processing failure rather than a photo retake',async()=>{
 const result=await analyzeImage(photo(),{...options,body:'tongue',descriptor:{image_id:'limited'},mode:'groq',analyzer:(p,o)=>callGroq(p,{...o,fetchImpl:async()=>new Response('',{status:429,headers:{'retry-after':'12'}})})});
 assert.equal(result.status,'processing_failed');assert.equal(result.error.code,'vision_quota');assert.match(result.error.message,/12 秒/);assert.match(result.error.message,/不代表照片不合格/);assert.deepEqual(result.retake_instructions,[]);
});
