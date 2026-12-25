import {checkedResult} from '../../integration/intake/eye-vision.mjs';
import { randomUUID } from 'node:crypto';
import { fields } from './features.mjs';
import { readImageInfo, MIN_SHORT_SIDE, tips } from './image-quality.mjs';
import { callGemini } from './gemini.mjs';
import { callGroq } from './groq.mjs';
import { checked, VisionError } from './model-contract.mjs';
function mock(body, scenario) {
  const observations = Object.fromEntries(Object.keys(fields(body)).map(k => [k, { detail: 'clear', finding: 'not_observed', ...(body === 'tongue' ? { regions: [] } : {}) }]));
  const raw = { subject: 'dog', target_visible: true, issues: [], retake_required: false, visible_regions: body === 'tongue' ? ['tip', 'body'] : [], observations };
  const feature = body === 'eye' ? 'redness' : 'dark_pigmentation';
  raw.observations[feature] = { detail: 'clear', finding: 'observed', ...(body === 'tongue' ? { regions: ['body'] } : {}) };
  if (scenario === 'retake') { raw.issues = ['blur']; raw.retake_required = true; }
  if (scenario === 'unknown') for (const value of Object.values(observations)) { value.detail = 'unclear'; value.finding = 'unknown'; if (body === 'tongue') value.regions = []; }
  return raw;
}
export async function analyzeImage(photo, options) {
  const { body, descriptor, mode = 'mock', scenario = 'success', apiKey, model, analyzer = mode === 'groq' ? callGroq : callGemini } = options;
  const result = { image_id: descriptor.image_id, ...(body === 'eye' ? { view: descriptor.view } : {}), meta: { request_id: randomUUID(), analyzed_at: new Date().toISOString(), source: mode === 'groq' ? 'groq' : mode === 'live' ? 'gemini' : 'mock', model: mode !== 'mock' ? model || null : null }, status: 'processing_failed', image_quality: null, observations: null, retake_instructions: [], error: null };
  try {
    const bytes = new Uint8Array(await photo.arrayBuffer()); const info = readImageInfo(bytes);
    if (!info || info.type !== photo.type) throw new VisionError('invalid_image', '檔案內容不是支援的圖片格式。');
    const low = !info.width || !info.height || Math.min(info.width, info.height) < MIN_SHORT_SIDE;
    if (low) { result.status = 'retake_required'; result.image_quality = { overall: 'poor', issues: ['low_resolution'], ...(body === 'tongue' ? { visible_regions: [] } : {}) }; result.retake_instructions = [tips.low_resolution]; return result; }
    if (mode !== 'mock' && (!apiKey || !model)) throw new VisionError('vision_not_configured', `尚未設定 ${mode === 'groq' ? 'Groq' : 'Gemini'} 金鑰及模型名稱。`);
    if (mode === 'mock' && scenario === 'failure') throw new VisionError('vision_timeout', '示範：這張照片分析逾時，可只重試這張。');
    const raw = mode !== 'mock' ? await analyzer(photo, { ...options, view: descriptor.view }) : mock(body, scenario);
    checked(raw, body);
    if (mode !== 'mock' && ['dog', 'cat'].includes(raw.subject) && raw.subject !== options.species) throw new VisionError('species_mismatch', '模型判讀物種與已確認資料不同，請確認照片與物種後重新分析。');
    const bad = [...new Set([...raw.issues, ...(raw.subject === 'other' ? ['not_pet'] : []), ...(!raw.target_visible ? [`no_${body}_visible`] : [])])];
    // Use the existing provider response to avoid sending the same photo twice.
    if(body==='eye' && raw.subject!=='other'){
      const eye=checkedResult({
        eyes_visible:raw.target_visible?'one':'none',
        clear:!raw.retake_required && !(raw.issues.length>0 && Object.values(raw.observations).every(x=>x.detail==='unclear')),
        unusable_issues:raw.retake_required?bad.filter(x=>!['low_resolution','not_pet'].includes(x)):[]
      });
      if(eye.status==='retake_required' && bad.length){
        result.status=eye.status;
        result.image_quality={overall:'poor',issues:bad};
        result.retake_instructions=bad.map(x=>tips[x]);
        return result;
      }
    }
    const retake = raw.retake_required || raw.subject === 'other' || !raw.target_visible;
    if (retake && bad.length === 0) throw new VisionError('vision_bad_output', '模型要求重拍卻未提供品質原因。');
    const observations = Object.fromEntries(Object.keys(fields(body)).map(k => {
      const entry = raw.observations[k]; let finding = entry.detail === 'clear' ? entry.finding : 'unknown';
      if (body === 'tongue' && finding === 'observed' && (entry.regions ?? []).some(r => r !== 'unknown' && !raw.visible_regions.includes(r)) && !raw.visible_regions.includes('unknown')) finding = 'unknown';
      const rs = [...new Set(entry.regions ?? [])];
      return [k, body === 'eye' ? finding : { finding, regions: finding === 'observed' ? (rs.filter(x => x !== 'unknown').length ? rs.filter(x => x !== 'unknown') : ['unknown']) : [] }];
    }));
    const usable = Object.values(observations).some(x => (body === 'eye' ? x : x.finding) !== 'unknown');
    result.status = retake ? 'retake_required' : usable ? 'ok' : 'unable_to_assess';
    const vr = [...new Set(raw.visible_regions)];
    result.image_quality = { overall: retake ? 'poor' : 'good', issues: bad, ...(body === 'tongue' ? { visible_regions: vr.filter(r => r !== 'unknown').length ? vr.filter(r => r !== 'unknown') : vr } : {}) };
    result.observations = result.status === 'ok' ? observations : null;
    result.retake_instructions = retake ? bad.map(x => tips[x]) : [];
  } catch (e) { result.error = { code: e.code || 'vision_failed', message: e.code ? e.message : '暫時無法分析，請重試。' }; }
  return result;
}
