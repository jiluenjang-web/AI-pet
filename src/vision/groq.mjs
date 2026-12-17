import { modelHttpError } from './http-error.mjs';
import { instructions, modelSchema, VisionError } from './model-contract.mjs';
export const defaultGroqModel = 'qwen/qwen3.8-27b';
export async function callGroq(photo, { body, species, view, apiKey, model = defaultGroqModel, fetchImpl = fetch, timeoutMs = 60000, signal }) {
  const requestSignal = signal ? AbortSignal.any([signal, AbortSignal.timeout(timeoutMs)]) : AbortSignal.timeout(timeoutMs);
  const request = {
    model, temperature: 0, max_completion_tokens: 4096,
    messages: [
      { role: 'system', content: instructions(body, species) },
      { role: 'user', content: [
        { type: 'text', text: `請記錄${body === 'eye' ? (view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像'}，只回指定 JSON。` },
        { type: 'image_url', image_url: { url: `data:${photo.type};base64,${Buffer.from(await photo.arrayBuffer()).toString('base64')}` } },
      ] },
    ],
    response_format: { type: 'json_schema', json_schema: { name: 'pet_visual_observations', strict: true, schema: modelSchema(body) } },
  };
  try {
    const response = await fetchImpl('https://api.groq.com/openai/v1/chat/completions', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${apiKey}` }, signal: requestSignal, body: JSON.stringify(request), redirect: 'error' });
    if (!response.ok) throw modelHttpError('Groq', response);
    let payload;
    try { payload = await response.json(); } catch (error) { if (requestSignal.aborted) throw error; throw new VisionError('vision_bad_output', 'Groq 模型服務回覆不是 JSON。'); }
    const choice = payload.choices?.[0];
    if (!choice || choice.finish_reason !== 'stop') throw new VisionError('vision_incomplete', 'Groq 模型未完成分析，請重試。');
    if (choice.message?.refusal || typeof choice.message?.content !== 'string') throw new VisionError('vision_bad_output', 'Groq 模型未提供可用觀察。');
    try { return JSON.parse(choice.message.content); } catch { throw new VisionError('vision_bad_output', 'Groq 模型回覆無法解析。'); }
  } catch (error) {
    if (requestSignal.aborted) throw new VisionError('vision_timeout', '照片辨識逾時，請重試。');
    if (error instanceof VisionError) throw error;
    throw new VisionError('vision_network', 'Groq 模型連線失敗，請重試。');
  }
}
