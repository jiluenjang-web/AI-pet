import {test} from 'node:test';
import assert from 'node:assert/strict';
import {callGemini} from '../src/vision/gemini.mjs';
import {callGroq} from '../src/vision/groq.mjs';
import {analyzeImage} from '../src/vision/analyze.mjs';
import {validate} from '../src/validation.mjs';
import {photo} from './helpers.mjs';

test('both providers persist actionable HTTP explanations in the photo failure shown by the UI',async()=>{
 for(const [provider,mode,transport]of[['Gemini','live',callGemini],['Groq','groq',callGroq]])for(const [status,code,reason,action]of[
  [401,'vision_access_denied',/金鑰或權限/,/確認 API 金鑰/],
  [403,'vision_access_denied',/金鑰或權限/,/有權限/],
  [404,'vision_model_unavailable',/模型名稱或資源不存在/,/確認模型名稱/],
  [429,'vision_quota',/請求頻率、token 用量或配額超限/,/15 秒/],
  [503,'vision_upstream',/服務端暫時無法接單/,/稍後重試/],
 ]){
  let calls=0;
  const result=await analyzeImage(photo(),{mode,apiKey:'test',model:'test-model',body:'eye',species:'dog',descriptor:{image_id:'error',view:'left'},analyzer:(p,o)=>transport(p,{...o,fetchImpl:async()=>{calls++;return new Response('',{status,headers:{'retry-after':'15'}});}})});
  assert.equal(result.status,'processing_failed');assert.equal(result.error.code,code);assert.match(result.error.message,new RegExp(provider));assert.match(result.error.message,new RegExp(`HTTP ${status}`));assert.match(result.error.message,reason);assert.match(result.error.message,action);assert.equal(calls,1);
  validate('image-reanalysis-response',{session_version:1,result:{pet_id:'pet',session_id:'session',body_part:'eye',images:[result]}});
 }
});
