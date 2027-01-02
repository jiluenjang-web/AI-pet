import { randomUUID } from 'node:crypto';
import { assert, InputError, validate } from '../validation.mjs';
import { photoInputs, resultFor } from '../session/photos.mjs';
import { refreshQuestions } from '../questionnaire/selection.mjs';

const inProgress = () => new InputError('這張照片正在辨識，請稍候。', 'image_analysis_in_progress', 409);
const operationError = (code, message) => new InputError(message, code, 500);
function sameSlot(a, b) { return a.body_part === b.body_part && (a.body_part === 'tongue' || a.view === b.view); }
function reserve(s, input) {
  s.image_analysis_operations ??= [];
  if (s.image_analysis_operations.some(op => op.is_analyzing && (op.image_id === input.image_id || sameSlot(op, input)))) throw inProgress();
  const op = { ...input, token: randomUUID(), is_analyzing: true, last_error: null };
  s.image_analysis_operations = [...s.image_analysis_operations.filter(x => x.image_id !== input.image_id), op];
  return op;
}
function failedResult(job, code, message, now) {
  return { image_id: job.image_id, ...(job.body_part === 'eye' ? { view: job.view } : {}), meta: { request_id: randomUUID(), analyzed_at: now().toISOString(), source: job.mode === 'groq' ? 'groq' : job.mode === 'live' ? 'gemini' : 'mock', model: job.mode !== 'mock' ? job.model : null }, status: 'processing_failed', image_quality: null, observations: null, retake_instructions: [], error: { code, message } };
}
export function adopt(s, body) {
  const inputs = photoInputs(s).filter(x => x.body_part === body);
  const results = inputs.map(x => resultFor(s, x.image_id));
  if (results.some(x => !x) || !inputs.length) return;
  const block = validate('image-analysis-result', { pet_id: s.pet_id, session_id: s.session_id, body_part: body, images: results.sort((a, b) => (a.view ?? '').localeCompare(b.view ?? '')) });
  s.image_results = [...s.image_results.filter(x => x.body_part !== body), block];
  refreshQuestions(s);
}

export function createPhotoJobs({ store, originals, analyze, apiKey, model, groqApiKey, groqModel, now = () => new Date(), timeoutMs = 60000, logger = console }) {
  const running = new Set(), controls = new Map();
  const cancelled = () => new InputError('照片辨識已取消，原圖與既有結果已保留。', 'image_analysis_cancelled', 409);
  function settings(mode) { return mode === 'groq' ? { apiKey: groqApiKey, model: groqModel } : { apiKey, model }; }
  function configured(mode) {
    assert(['mock', 'live', 'groq'].includes(mode), '分析模式不合法。');
    if (mode === 'mock') return;
    const selected = settings(mode);
    assert(selected.apiKey && selected.model, mode === 'groq' ? '請先設定 .env 的 GROQ_API_KEY 與 config.yaml 的 vision.groq_model。' : '請先設定 .env 的 GEMINI_API_KEY 與 config.yaml 的 vision.gemini_model，或使用示範模式。', 'vision_not_configured', 503);
  }
  function owns(s, job) {
    return s.image_analysis_operations?.some(x => x.image_id === job.image_id && x.token === job.token && x.is_analyzing) && photoInputs(s).some(x => x.image_id === job.image_id && sameSlot(x, job));
  }
  async function recordOperationError(job, error) {
    try {
      await store.run(job.session_id, s => {
        const op = s.image_analysis_operations?.find(x => x.image_id === job.image_id && x.token === job.token);
        if (op?.is_analyzing) { op.is_analyzing = false; op.last_error = { code: error.code, message: error.message }; }
      });
    } catch (saveError) { logger.error?.(`照片操作錯誤無法保存 ${job.image_id}: ${saveError.code || 'storage_error'}`); }
  }
  async function execute(job, control) {
    let original;
    try { original = await originals.read(job.session_id, job.image_id); }
    catch (error) { await recordOperationError(job, error); throw error; }
    const controller = control.controller;
    const current = await store.run(job.session_id);
    if (!owns(current, job)) throw cancelled();
    let timer;
    const descriptor = { image_id: job.image_id, ...(job.body_part === 'eye' ? { view: job.view } : {}) };
    let result;
    try {
      const timeout = new Promise(resolve => {
        timer = setTimeout(() => {
          controller.abort();
          resolve(failedResult(job, 'vision_timeout', '照片辨識逾時，請重試。', now));
        }, timeoutMs);
      });
      const analysis = Promise.resolve().then(() => analyze(new File([original.buffer], job.image_id, { type: original.mime }), { body: job.body_part, descriptor, species: job.species, mode: job.mode, scenario: job.scenario, apiKey: settings(job.mode).apiKey, model: job.model, signal: controller.signal, timeoutMs })).catch(error => failedResult(job, error.code || 'vision_failed', error.code ? error.message : '暫時無法分析，請重試。', now));
      result = await Promise.race([timeout, analysis, control.cancelled]);
      if (result === null) throw cancelled();
      validate('image-reanalysis-response', { session_version: 1, result: { pet_id: job.pet_id, session_id: job.session_id, body_part: job.body_part, images: [result] } });
    } catch (error) {
      if (error.code === 'image_analysis_cancelled') throw error;
      result = failedResult(job, 'vision_bad_output', '模型輸出格式不正確，請重試。', now);
    } finally { clearTimeout(timer); }
    // A timed-out analysis promise has no side effects here; a late value is never committed.
    try {
      const saved = await store.run(job.session_id, s => {
        assert(owns(s, job), '這次辨識操作已失效，請重新載入。', 'image_analysis_superseded', 409);
        s.photo_results = [...(s.photo_results ?? []).filter(x => x.image_id !== job.image_id), { image_id: job.image_id, result }];
        const op = s.image_analysis_operations.find(x => x.image_id === job.image_id);
        op.is_analyzing = false; op.last_error = null;
        s.test_result_edits = (s.test_result_edits ?? []).filter(x => x.image_id !== job.image_id);
        adopt(s, job.body_part);
      });
      return validate('image-reanalysis-response', { session_version: saved.session_version, result: { pet_id: saved.pet_id, session_id: saved.session_id, body_part: job.body_part, images: [result] } });
    } catch (error) {
      if (error.code === 'image_analysis_superseded') {
        const state = await store.run(job.session_id);
        if (state.image_analysis_operations?.some(x => x.image_id === job.image_id && x.token === job.token && x.last_error?.code === 'image_analysis_cancelled')) throw cancelled();
        throw error;
      }
      const failure = operationError('image_result_save_failed', '辨識結果保存失敗，請稍後再試。');
      await recordOperationError(job, failure);
      logger.error?.(`照片結果保存失敗 ${job.image_id}: ${error.code || 'storage_error'}`);
      throw failure;
    }
  }
  function track(job) {
    let stop;
    const control = { controller: new AbortController(), cancelled: new Promise(resolve => { stop = () => resolve(null); }) };
    control.stop = () => { stop(); control.controller.abort(); };
    controls.set(job.token, control);
    const task = execute(job, control); running.add(task);
    const cleanup = () => { running.delete(task); controls.delete(job.token); };
    task.then(cleanup, cleanup);
    return task;
  }
  return {
    async upload(sessionId, metadata, photos, mode, scenarios) {
      configured(mode);
      const jobs = [];
      try {
        await store.run(sessionId, async s => {
          assert(metadata.pet_id === s.pet_id && metadata.session_id === s.session_id, '照片不屬於這次檢查。');
          assert(metadata.species === s.species, '照片物種與 general 問卷不一致。');
          const body = metadata.body_part;
          const current = photoInputs(s);
          const incoming = metadata.images.map(d => ({ ...d, body_part: body, mode }));
          const retained = current.filter(x => x.body_part === body && !incoming.some(d => sameSlot(x, d)));
          const views = new Set([...retained, ...metadata.images].map(x => x.view));
          assert(body !== 'eye' || (views.has('left') && views.has('right')), '眼睛照片需要左眼和右眼各一張，請補上另一側再辨識。');
          validate('photo-input-metadata', { ...metadata, images: [...retained.map(x => ({ image_id: x.image_id, ...(body === 'eye' ? { view: x.view } : {}) })), ...metadata.images] });
          for (const input of incoming) {
            const previous = [...current, ...(s.image_analysis_operations ?? [])].find(x => x.image_id === input.image_id);
            assert(!previous || sameSlot(previous, input), '照片 ID 已屬於另一個拍攝位置。');
            const original = photos.get(input.image_id);
            assert(!Object.hasOwn(s.image_hashes ?? {}, input.image_id) || s.image_hashes[input.image_id] === original.digest, '照片內容已改變，請使用新的 image_id。', 'image_id_conflict', 409);
            const op = reserve(s, input);
            jobs.push({ ...op, pet_id: s.pet_id, session_id: s.session_id, species: s.species, scenario: scenarios.get(input.image_id), model: settings(mode).model });
          }
          for (const input of incoming) {
            const original = photos.get(input.image_id);
            await originals.save(s, input.image_id, original);
            s.image_hashes ??= {};
            Object.defineProperty(s.image_hashes, input.image_id, { value: original.digest, enumerable: true, configurable: true, writable: true });
          }
          s.image_inputs = [...current.filter(x => !incoming.some(d => sameSlot(x, d))), ...incoming];
        });
      } catch (error) {
        if (error instanceof InputError) throw error;
        throw operationError('image_analysis_state_save_failed', '無法保存辨識狀態，請稍後再試。');
      }
      const outcomes = await Promise.allSettled(jobs.map(track));
      const failed = outcomes.find(x => x.status === 'rejected' && x.reason.code !== 'image_analysis_cancelled');
      if (failed) throw failed.reason;
      return store.run(sessionId);
    },
    async retry(sessionId, imageId, mode = null) {
      let job;
      try {
        await store.run(sessionId, s => {
          const input = photoInputs(s).find(x => x.image_id === imageId);
          assert(input, '找不到目前採用的照片，請重新載入。', 'image_not_found', 404);
          const selectedMode = mode ?? input.mode;
          configured(selectedMode);
          const op = reserve(s, { ...input, mode: selectedMode });
          s.image_inputs = photoInputs(s).map(x => x.image_id === imageId ? { ...x, mode: selectedMode } : x);
          job = { ...op, pet_id: s.pet_id, session_id: sessionId, species: s.species, scenario: 'success', model: settings(op.mode).model };
        });
      } catch (error) {
        if (error instanceof InputError) throw error;
        throw operationError('image_analysis_state_save_failed', '無法保存辨識狀態，請稍後再試。');
      }
      return track(job);
    },
    async cancel(sessionId, imageId) {
      let token;
      try {
        await store.run(sessionId, s => {
          assert(photoInputs(s).some(x => x.image_id === imageId), '找不到目前採用的照片，請重新載入。', 'image_not_found', 404);
          const op = s.image_analysis_operations?.find(x => x.image_id === imageId);
          if (!op?.is_analyzing) return;
          token = op.token;
          op.is_analyzing = false;
          op.last_error = { code: 'image_analysis_cancelled', message: '照片辨識已取消，原圖與既有結果已保留。' };
        });
      } catch (error) {
        if (error instanceof InputError) throw error;
        throw operationError('image_analysis_cancel_save_failed', '無法保存取消狀態，請重試取消辨識。');
      }
      // Only abort after durable invalidation; failed saves must not claim cancellation.
      if (token) controls.get(token)?.stop();
      return this.status(sessionId, imageId);
    },
    async status(sessionId, imageId) {
      const s = await store.run(sessionId);
      const exists = store.db.prepare('SELECT 1 FROM images WHERE session_id=? AND image_id=?').get(sessionId, imageId);
      assert(exists, '找不到指定的照片。', 'image_not_found', 404);
      const op = s.image_analysis_operations?.find(x => x.image_id === imageId);
      return validate('image-analysis-status-response', { session_id: sessionId, image_id: imageId, is_analyzing: op?.is_analyzing ?? false, last_error: op?.last_error ?? null });
    },
    async drain() { await Promise.allSettled([...running]); },
  };
}
