import { requireComplete } from '../questionnaire/intake.mjs';
import { isDeepStrictEqual } from 'node:util';
import { assert, InputError, validate } from '../validation.mjs';
import { packageOf } from '../session/aggregate.mjs';

const terminal = status => ['completed', 'failed', 'cancelled'].includes(status);
const notFound = () => new InputError('找不到指定的健康建議請求。', 'health_advice_request_not_found', 404);
function fault(code, message, retryable = false) { return Object.assign(new Error(message), { code, retryable }); }
export function createAdviceService({ store, demo=false, baseUrl = 'http://127.0.0.1:8767', fetchImpl = fetch, timeoutMs = 10000, retryDelays = [10000, 30000], now = () => new Date(), logger = console }) {
  const db = store.db;
  const get = db.prepare('SELECT * FROM health_advice_requests WHERE health_advice_request_id=?');
  const dispatches = new Map(), subscribers = new Map(), pending = new Set(), cancellations = new Map();
  let stopped = false;
  const root = new URL(baseUrl);
  assert(root.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(root.hostname) && root.pathname === '/' && !root.search && !root.hash && !root.username && !root.password, '健康建議服務必須使用本機 HTTP 位址。', 'health_advice_config_invalid', 500);
  function row(id) { const result = get.get(id); if (!result) throw notFound(); return result; }
  function statusOf(value) {
    return validate('health-advice-status-response', { health_advice_request_id: value.health_advice_request_id, status: value.status, ...(value.report?{report:value.report}:{}), ...(value.status === 'failed' ? { error: JSON.parse(value.error_json) } : {}) });
  }
  function deliveryOf(value) {
    return validate('health-advice-delivery-response', { health_advice_request_id: value.health_advice_request_id, request_status: value.request_status, request_attempts: value.request_attempts, last_request_error: value.last_request_error });
  }
  function emit(id, event) {
    const value = row(id);
    const data = event === 'status' ? statusOf(value) : deliveryOf(value);
    for (const send of subscribers.get(id) ?? []) send(event, data);
  }
  function track(promise) { pending.add(promise); promise.then(() => pending.delete(promise), () => pending.delete(promise)); return promise; }
  async function downstream(path, body, controller) {
    let response;
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(timeoutMs)]);
    try {
      response = await fetchImpl(new URL(path, root), { method: 'POST', ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}), signal, redirect: 'error' });
    } catch (error) {
      throw fault('downstream_unavailable', error.name === 'TimeoutError' ? '健康建議服務收件確認逾時。' : '無法連接健康建議服務，請確認服務已啟動。', true);
    }
    if (!response.ok) throw fault('downstream_http_error', `健康建議服務回覆 HTTP ${response.status}。`, [408, 429, 500, 502, 503, 504].includes(response.status));
    let data;
    try { data = await response.json(); }
    catch { if (signal.aborted) throw fault('downstream_unavailable', '健康建議服務收件確認逾時。', true); throw fault('downstream_invalid_response', '健康建議服務回覆格式不正確，請檢查服務。'); }
    return { status: response.status, data };
  }
  function stopDispatch(id) {
    const work = dispatches.get(id);
    if (!work) return;
    clearTimeout(work.timer); work.controller?.abort(); dispatches.delete(id);
  }
  function queueDispatch(id, { manual = false, delay = 0 } = {}) {
    if (stopped || dispatches.has(id)) return;
    const value = row(id);
    if (value.status !== 'processing' || value.request_status === 'delivered' || (!manual && value.request_attempts >= 3)) return;
    if (demo) {
      assert(!manual,'請切回原服務重送既有請求。','demo_dispatch_disabled',409);
      const data=JSON.parse(value.snapshot_json);
      const count=data.questionnaire_responses.flatMap(q=>q.answers).filter(a=>a.answer_state==='answered').length;
      const photos=data.image_results.flatMap(g=>g.images).filter(i=>i.status==='ok').length;
      saveTerminal(id,{status:'completed',report:'【展示用資料摘要，非醫療建議】本次有 '+photos+' 張可用照片、'+count+' 項明確回答。請核對紀錄，並保留原照以便後續比較。'});
      return;
    }
    const work = { manual, timer: null, controller: null };
    dispatches.set(id, work);
    if (delay) { work.timer = setTimeout(() => track(attempt(id, work)).catch(error => logger.error?.(`健康建議通知失敗: ${error.code || error.message}`)), delay); work.timer.unref(); }
    else queueMicrotask(() => { if (dispatches.get(id) === work && !stopped) track(attempt(id, work)).catch(error => logger.error?.(`健康建議通知失敗: ${error.code || error.message}`)); });
  }
  async function attempt(id, work) {
    let value = row(id);
    if (stopped || dispatches.get(id) !== work || value.status !== 'processing' || value.request_status === 'delivered') return;
    work.controller = new AbortController();
    db.prepare("UPDATE health_advice_requests SET request_status='pending',request_attempts=request_attempts+1,last_request_at=? WHERE health_advice_request_id=?").run(now().toISOString(), id);
    emit(id, 'delivery');
    let failure = null;
    try {
      const reply = await downstream('/api/health-advice-requests', { health_advice_request_id: id }, work.controller);
      if (reply.status !== 202) throw fault('downstream_invalid_response', '健康建議服務必須回覆 HTTP 202 收件確認。');
      try { validate('health-advice-notification-ack', reply.data); }
      catch { throw fault('downstream_invalid_response', '健康建議服務收件確認格式不正確。'); }
      if (reply.data.health_advice_request_id !== id) throw fault('downstream_id_mismatch', '健康建議服務回覆的請求 ID 不符。');
      if (!stopped) db.prepare("UPDATE health_advice_requests SET request_status='delivered',last_request_error=NULL WHERE health_advice_request_id=?").run(id);
    } catch (error) { failure = error; }
    if (stopped) return;
    value = row(id);
    if (value.status === 'cancelling' || value.status === 'cancelled') { if (dispatches.get(id) === work) dispatches.delete(id); return; }
    const again = Boolean(failure?.retryable && !work.manual && value.request_attempts < 3 && value.status === 'processing');
    if (failure) db.prepare('UPDATE health_advice_requests SET request_status=?,last_request_error=? WHERE health_advice_request_id=?').run(again ? 'pending' : 'failed', failure.message || '尚未取得下游收件確認。', id);
    emit(id, 'delivery');
    if (dispatches.get(id) === work) dispatches.delete(id);
    if (again) queueDispatch(id, { delay: retryDelays[value.request_attempts - 1] ?? 30000 });
  }
  function saveTerminal(id, incoming) {
    const value = row(id);
    if (terminal(value.status)) {
      assert(value.status === incoming.status, '請求已結束，收到的狀態與既有結果不一致。', 'health_advice_status_conflict', 409);
      return statusOf(value);
    }
    db.prepare('UPDATE health_advice_requests SET status=?,report=?,error_json=? WHERE health_advice_request_id=?').run(incoming.status, incoming.report??null, incoming.status === 'failed' ? JSON.stringify(incoming.error) : null, id);
    stopDispatch(id); emit(id, 'status');
    return statusOf(row(id));
  }
  async function cancelInternal(id) {
    let value = row(id);
    if (terminal(value.status)) return statusOf(value);
    stopDispatch(id);
    if (value.status !== 'cancelling') {
      db.prepare("UPDATE health_advice_requests SET status='cancelling' WHERE health_advice_request_id=?").run(id);
      emit(id, 'status');
    }
    const controller = new AbortController();
    cancellations.set(id, controller);
    try {
      const reply = await downstream(`/api/health-advice-requests/${encodeURIComponent(id)}/cancel`, null, controller);
      validate('health-advice-cancellation-response', reply.data);
      assert(reply.data.health_advice_request_id === id, '取消回覆 ID 不符。');
      assert(reply.status === (reply.data.status === 'cancelling' ? 202 : 200), '取消回覆 HTTP 狀態不符。');
      value = row(id);
      if (!terminal(value.status) && reply.data.status !== 'cancelling') saveTerminal(id, reply.data);
    } catch (error) { if (!stopped) logger.error?.(`尚未確認取消 ${id}: ${error.code || error.message}`); }
    finally { if (cancellations.get(id) === controller) cancellations.delete(id); }
    return statusOf(row(id));
  }
  return {
    async create(payload) {
      validate('health-advice-create-request', payload);
      const id = payload.health_advice_request_id;
      const existing = get.get(id);
      const previous = payload.source.use_previous_snapshot ? get.get(payload.source.health_advice_request_id) : null;
      const sessionId = existing?.session_id ?? previous?.session_id ?? payload.source.session_id;
      if (!existing && payload.source.use_previous_snapshot && !previous) throw notFound();
      assert(db.prepare('SELECT 1 FROM sessions WHERE session_id=?').get(sessionId), '找不到本次檢查資料。', 'session_not_found', 404);
      let created = false;
      await store.run(sessionId, s => {
        const duplicate = get.get(id);
        if (duplicate) {
          const metadata = s.health_advice_requests?.find(x => x.health_advice_request_id === id);
          assert(metadata && isDeepStrictEqual(metadata.source, payload.source), '送出內容與原請求不一致，請確認後再試。', 'health_advice_request_id_conflict', 409);
          return;
        }
        let snapshot;
        if (payload.source.use_previous_snapshot) {
          const source = get.get(payload.source.health_advice_request_id);
          if (!source) throw notFound();
          assert(source.status === 'failed', '此請求不是分析失敗狀態，無法使用失敗重試。', 'source_request_not_failed', 409);
          snapshot = source.snapshot_json;
        } else {
          assert(s.session_version === payload.source.session_version, '資料已更新，請確認最新內容後重新送出。', 'session_version_conflict', 409);
          requireComplete(s);
          snapshot = JSON.stringify(packageOf(s));
        }
        assert(!db.prepare("SELECT 1 FROM health_advice_requests WHERE session_id=? AND status IN ('processing','cancelling')").get(sessionId), '本次檢查已有分析進行中。', 'health_advice_request_in_progress', 409);
        assert(!s.image_analysis_operations?.some(x => x.is_analyzing), '照片仍在辨識或保存，請稍候再送出。', 'photo_analysis_in_progress', 409);
        if(s.intake&&!payload.source.use_previous_snapshot){
          const last=db.prepare('SELECT status,snapshot_json FROM health_advice_requests WHERE session_id=? ORDER BY rowid DESC LIMIT 1').get(sessionId);
          assert(last?.status!=='completed'||last.snapshot_json!==snapshot,'本次資料已送出，請查看歷史版本。','unchanged_submission',409);
        }
        const data = validate('session-package', JSON.parse(snapshot));
        assert(data.image_results.some(block => block.images.some(x => x.status === 'ok')), '請先完成至少一張可判讀的照片辨識。', 'usable_image_required', 422);
        db.prepare('INSERT INTO health_advice_requests(health_advice_request_id,session_id,snapshot_json,created_at) VALUES (?,?,?,?)').run(id, sessionId, snapshot, now().toISOString());
        s.health_advice_requests ??= [];
        s.health_advice_requests.push({ health_advice_request_id: id, source: structuredClone(payload.source) });
        created = true;
      }, { atomic: true });
      if (created) queueDispatch(id);
      return { created, data: validate('health-advice-create-response', { health_advice_request_id: id }) };
    },
    history(sessionId) {
      return db.prepare('SELECT health_advice_request_id,created_at,status,report,snapshot_json FROM health_advice_requests WHERE session_id=? ORDER BY rowid DESC').all(sessionId).map(({snapshot_json,...meta})=>({...meta,package:JSON.parse(snapshot_json)}));
    },
    snapshot(id) { const value = row(id); return validate('health-advice-request-data', { health_advice_request_id: id, session_package: JSON.parse(value.snapshot_json) }); },
    status(id) { return statusOf(row(id)); },
    delivery(id) { return deliveryOf(row(id)); },
    notify(id, incoming) {
      validate('health-advice-status-notification', incoming);
      assert(incoming.health_advice_request_id === id, '路徑與回報的請求 ID 不符。', 'health_advice_request_id_mismatch', 400);
      saveTerminal(id, incoming);
      return validate('health-advice-status-ack', { health_advice_request_id: id });
    },
    dispatch(id) {
      const value = row(id);
      assert(value.status === 'processing' || terminal(value.status), '正在中斷分析，不能重新發送開始請求。', 'health_advice_request_cancelling', 409);
      assert(!demo || terminal(value.status),'請切回原服務重送既有請求。','demo_dispatch_disabled',409);
      if (value.status === 'processing' && value.request_status !== 'delivered' && !dispatches.has(id)) {
        db.prepare("UPDATE health_advice_requests SET request_status='pending' WHERE health_advice_request_id=?").run(id);
        emit(id, 'delivery'); queueDispatch(id, { manual: true });
      }
      return deliveryOf(row(id));
    },
    cancel(id) { return track(cancelInternal(id)); },
    events(id, req, res) {
      row(id);
      res.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-store', Connection: 'keep-alive', 'X-Content-Type-Options': 'nosniff' });
      res.flushHeaders();
      const send = (event, data) => { if (res.destroyed || res.writableLength > 65536) { res.end(); return; } res.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`); };
      const set = subscribers.get(id) ?? new Set(); subscribers.set(id, set); set.add(send);
      // Subscription and initial reads are synchronous: an older initial value cannot follow a newer event.
      send('status', statusOf(row(id))); send('delivery', deliveryOf(row(id)));
      const heartbeat = setInterval(() => { if (!res.destroyed) res.write(': keep-alive\n\n'); }, 15000); heartbeat.unref();
      const close = () => { clearInterval(heartbeat); set.delete(send); if (!set.size) subscribers.delete(id); };
      res.on('close', close);
      send.close = () => { close(); res.end(); };
    },
    recover() {
      if(demo)return; // Never complete pre-existing live requests with demo data.
      for (const value of db.prepare("SELECT * FROM health_advice_requests WHERE status IN ('processing','cancelling')").all()) {
        if (value.status === 'cancelling') track(cancelInternal(value.health_advice_request_id)).catch(error => logger.error?.(error.message));
        else if (value.request_status === 'pending') {
          if (value.request_attempts >= 3) db.prepare("UPDATE health_advice_requests SET request_status='failed',last_request_error=? WHERE health_advice_request_id=?").run('服務重啟前尚未取得送達確認，可再通知一次。', value.health_advice_request_id);
          else queueDispatch(value.health_advice_request_id, { delay: value.request_attempts ? retryDelays[value.request_attempts - 1] : 0 });
        }
      }
    },
    stop() {
      stopped = true;
      for (const id of dispatches.keys()) stopDispatch(id);
      for (const controller of cancellations.values()) controller.abort();
      for (const set of subscribers.values()) for (const send of [...set]) send.close();
    },
    async drain() { await Promise.allSettled([...pending]); },
  };
}
