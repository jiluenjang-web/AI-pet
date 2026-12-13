import { test } from 'node:test';
import assert from 'node:assert/strict';
import { analyzeImage } from '../src/vision/analyze.mjs';
import { callGemini, modelSchema } from '../src/vision/gemini.mjs';
import { tongueFields } from '../src/vision/tongue.mjs';
import { validate } from '../src/validation.mjs';
import { photo } from './helpers.mjs';
test('live normalization forces unclear to unknown and never produces safety',async()=>{const observations=Object.fromEntries(Object.keys(tongueFields).map(k=>[k,{detail:'unclear',finding:'observed',regions:['body']}]));observations.red_tongue={detail:'clear',finding:'observed',regions:['tip']};const result=await analyzeImage(photo(),{body:'tongue',species:'dog',descriptor:{image_id:'live'},mode:'live',apiKey:'test',model:'test-model',analyzer:async()=>({subject:'dog',target_visible:true,issues:['glare'],retake_required:false,visible_regions:['tip','body'],observations})});assert.equal(result.status,'ok');assert.equal(result.observations.fissures.finding,'unknown');assert.equal('safety'in result,false);validate('image-analysis-result',{pet_id:'pet',session_id:'session',body_part:'tongue',images:[result]});});
test('Gemini transport makes one call, carries species and rejects incomplete output',async()=>{
  let attempts=0,sent;
  const options={body:'eye',species:'cat',view:'left',apiKey:'test',model:'test',fetchImpl:async(_u,init)=>{sent=JSON.parse(init.body);attempts++;return Response.json({candidates:[{finishReason:'STOP',content:{parts:[{text:'{"ok":true}'}]}}]});}};
  assert.deepEqual(await callGemini(photo(),options),{ok:true});assert.equal(attempts,1);
  assert.ok(sent.systemInstruction.parts[0].text.includes('貓'));assert.deepEqual(sent.generationConfig.responseJsonSchema,modelSchema('eye'));
  await assert.rejects(callGemini(photo(),{...options,fetchImpl:async()=>Response.json({candidates:[{finishReason:'MAX_TOKENS'}]})}),{code:'vision_incomplete'});
  for(const status of [429,503]) {let calls=0;await assert.rejects(callGemini(photo(),{...options,fetchImpl:async()=>{calls++;return new Response('',{status});}}));assert.equal(calls,1);}
  let calls=0;await assert.rejects(callGemini(photo(),{...options,fetchImpl:async()=>{calls++;throw Error('network');}}),{code:'vision_network'});assert.equal(calls,1);
});

test('Gemini transport passes abort signal and reports timeout without retry',async()=>{
  let calls=0;
  const keepAlive=setTimeout(()=>{},1000);
  try { await assert.rejects(callGemini(photo(),{body:'tongue',species:'dog',apiKey:'test',model:'test',timeoutMs:10,fetchImpl:async(_url,{signal})=>{calls++;return new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason),{once:true}));}}),{code:'vision_timeout'});assert.equal(calls,1); }
  finally{clearTimeout(keepAlive);}
});
