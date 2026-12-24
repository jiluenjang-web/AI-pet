import { modelHttpError } from './http-error.mjs';
import { instructions, modelSchema, VisionError } from './model-contract.mjs';
export { checked, modelSchema, VisionError } from './model-contract.mjs';
export async function callGemini(photo, { body, species, view, apiKey, model, fetchImpl = fetch, timeoutMs = 60000, signal }) {
  const request = { systemInstruction: { parts: [{ text: instructions(body, species) }] }, contents: [{ role: 'user', parts: [{ text: `請記錄${body === 'eye' ? (view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像'}，只回指定 JSON。` }, { inlineData: { mimeType: photo.type, data: Buffer.from(await photo.arrayBuffer()).toString('base64') } }] }], generationConfig: { temperature: 0, responseMimeType: 'application/json', responseJsonSchema: modelSchema(body) } };
  const requestSignal = signal ? AbortSignal.any([signal, AbortSignal.timeout(timeoutMs)]) : AbortSignal.timeout(timeoutMs);
  try {
    const response = await fetchImpl(`https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-goog-api-key': apiKey }, signal: requestSignal, body: JSON.stringify(request) });
    if (!response.ok) throw modelHttpError('Gemini', response);
    let payload; try { payload = await response.json(); } catch (error) { if (requestSignal.aborted) throw error; throw new VisionError('vision_bad_output', '模型服務回覆不是 JSON。'); }
    const candidate = payload.candidates?.[0];
    if (!candidate || candidate.finishReason !== 'STOP') throw new VisionError('vision_incomplete', '模型未完成分析，請重試。');
    try { return JSON.parse((candidate.content?.parts ?? []).filter(p => !p.thought).map(p => p.text ?? '').join('')); } catch { throw new VisionError('vision_bad_output', '模型回覆無法解析。'); }
  } catch (error) {
    if (requestSignal.aborted) throw new VisionError('vision_timeout', '照片辨識逾時，請重試。');
    if (error instanceof VisionError) throw error;
    throw new VisionError('vision_network', '模型連線失敗，請重試。');
  }
}
