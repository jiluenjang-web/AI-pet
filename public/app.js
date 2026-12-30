import { intakeUI } from './intake.js';
import { createTestResultEditor } from './test-results.js';
import { createQuestionForm } from './questionnaire.js';
import { createHealthAdviceUI } from './health-advice.js';
const $ = s => document.querySelector(s);
const node = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
let session, config;
let modeSelectedByUser = false;
const localPhotoJobs = new Map(), cancellingPhotos = new Set();
let photoPollTimer = null, photoPolling = false;
const slots = [];
const findingLabels = { observed: '有觀察到', not_observed: '可判讀範圍未見', unknown: '無法判讀' };
const regionLabels = { tip: '舌尖', body: '舌體中段', root: '舌根', unknown: '位置不確定' };
const statuses = { ok: '可判讀', retake_required: '需要重拍', unable_to_assess: '無法判讀', processing_failed: '處理失敗' };
function notice(text, error = false) { $('#notice').textContent = text; $('#notice').className = `notice${error ? ' error' : ''}`; showToast(text, error); }
// 頁面很長，上方的訊息常常不在畫面裡；看不到時在畫面底部再顯示一次。錯誤會留到飼主做下一個動作或有新訊息。
let toastTimer = null;
function showToast(text, error) {
  const toast = $('#toast'), box = $('#notice').getBoundingClientRect();
  clearTimeout(toastTimer);
  toast.hidden = box.top >= 0 && box.bottom <= innerHeight;
  if (toast.hidden) return;
  $('#toast-text').textContent = text; toast.className = `toast${error ? ' error' : ''}`;
  if (!error) toastTimer = setTimeout(() => { toast.hidden = true; }, 6000);
}
const photoName = photo => photo.body_part === 'tongue' ? '舌頭' : photo.view === 'left' ? '左眼' : '右眼';
// 照片辨識完但不能用時要告訴飼主的話；可用或仍在辨識時回傳空字串。
function photoProblem(photo) {
  const status = photo.is_analyzing ? null : photo.result?.status, name = photoName(photo);
  if (status === 'retake_required') return `${name}照片需要重拍。${photo.result.retake_instructions?.[0] ?? ''}`;
  if (status === 'unable_to_assess') return `${name}照片看不清楚，無法判讀，請換一張。`;
  if (status === 'processing_failed') return `${name}照片辨識失敗。照片已保留，請按「再試一次」。`;
  return '';
}
function photoOutcome(photos) {
  const problems = (session.photos ?? []).filter(p => photos.some(x => x.image_id === p.image_id)).map(photoProblem).filter(Boolean);
  return problems.length ? [problems.join(' '), true] : ['照片辨識結果已保存，可查看結果或繼續填答。', false];
}
async function api(path, options) {
  const r = await fetch(path, options);
  let data; try { data = await r.json(); } catch { throw new Error('服務回應無法解析。'); }
  if (!r.ok) { const error = new Error(`${data.error?.message || '暫時無法處理。'}${data.error?.request_id ? `（${data.error.request_id.slice(0, 8)}）` : ''}`); error.status = r.status; error.code = data.error?.code; throw error; }
  return data;
}
function asJson(x) { return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(x) }; }
async function action(fn) { try { await fn(); } catch (e) { notice(e.message, true); } finally { updatePhotoControls(); } }
function currentPhotos() {
  if (!session) return [];
  const photos = (session.photos ?? session.package.image_results.flatMap(block => block.images.map(result => ({ image_id: result.image_id, body_part: block.body_part, view: result.view, result, is_analyzing: false, last_error: null })))).map(x => ({ ...x }));
  for (const job of localPhotoJobs.values()) if (job.session_id === session.session_id) {
    const match = photos.find(x => x.image_id === job.image_id);
    if (match) match.is_analyzing = true;
    else {
      const previous = photos.findIndex(x => x.body_part === job.body_part && (job.body_part === 'tongue' || x.view === job.view));
      if (previous >= 0) photos.splice(previous, 1);
      photos.push({ ...job, result: null, is_analyzing: true, last_error: null });
    }
  }
  return photos;
}
function updatePhotoControls() {
  const photos = currentPhotos();
  for (const slot of slots) {
    const running = photos.some(p => p.is_analyzing && p.body_part === slot.body && (slot.body === 'tongue' || p.view === slot.view.value));
    slot.input.disabled = running; slot.choose.hidden = running; slot.scenario.disabled = running;
    const photo = slotPhoto(slot), waiting = Boolean(slot.file && slot.ready);
    slot.retry.hidden = running || waiting || !photo || Boolean(photo.result && photo.result.status !== 'processing_failed' && !photo.last_error);
    slot.cancel.hidden = !running || !session.photos?.some(p => p.image_id === photo?.image_id && p.is_analyzing);
    slot.cancel.disabled = cancellingPhotos.has(photo?.image_id);
    if (running) { slot.selectionStatus.textContent = '辨識中…'; slot.selectionStatus.className = 'muted'; }
    else if (waiting) { slot.selectionStatus.textContent = missingEye(slot) ? `已選好，等${missingEye(slot)}一起辨識。` : '已選好，還沒辨識。'; slot.selectionStatus.className = 'muted'; }
  }
  // 一次只有一個主要按鈕：有新照片時是「辨識照片」，其他時候是往下一步。
  const analyzing = photos.some(p => p.is_analyzing), fresh = freshBodies().length > 0, alone = slots.find(s => s.file && s.ready && missingEye(s));
  for (const slot of slots) slot.choose.className = !slot.file && !slotPhoto(slot) && !fresh && (alone ? slot.body === 'eye' : !photos.length) ? '' : 'secondary';
  $('#identify').hidden = !fresh;
  $('#start-general').className = fresh || alone || !photos.length ? 'secondary' : '';
  $('#reanalyze').hidden = !session?.photos?.length || fresh; $('#reanalyze').disabled = analyzing;
  $('#photo-details').hidden = !photos.length;
  $('#new-session').disabled = photos.some(p => p.is_analyzing) || adviceUI.active();
  adviceUI.sync();
  if(session?.layout)intake.visibility();
  $('#general-demo').hidden = !session || adviceUI.visible() || Boolean(session.layout && intake.atPhotos());
  if (config) { $('#mode option[value=live]').disabled = !config.live_available; $('#mode option[value=groq]').disabled = !config.groq_available; }
  document.querySelectorAll('[data-retry-image]').forEach(button => { button.disabled = photos.some(p => p.image_id === button.dataset.retryImage && p.is_analyzing); });
}
// 第一次要兩眼一起送；這一眼選好了、另一眼還沒有照片時，回傳缺的那一眼。
function missingEye(slot) {
  if (slot.body !== 'eye') return '';
  const other = slots.find(s => s.body === 'eye' && s !== slot);
  return other && !(other.file && other.ready) && !slotPhoto(other) ? (other.view.value === 'left' ? '左眼' : '右眼') : '';
}
function freshBodies() {
  const photos = currentPhotos();
  return ['eye', 'tongue'].filter(body => !photos.some(p => p.is_analyzing && p.body_part === body) && slots.some(s => s.body === body && s.file && s.ready && !missingEye(s)));
}
function applySession(next, discardDraftFor = null) {
  if (session && next.session_id === session.session_id && next.session_version < session.session_version) return;
  session = next; render(discardDraftFor);
}
async function refreshSession(sessionId) {
  const next = await api(`/api/sessions/${sessionId}`);
  if (session?.session_id === sessionId) applySession(next);
}
function schedulePhotoPoll() {
  if (photoPollTimer || photoPolling || !currentPhotos().some(p => p.is_analyzing)) return;
  photoPollTimer = setTimeout(pollPhotos, 2000);
}
async function pollPhotos() {
  photoPollTimer = null;
  const sessionId = session?.session_id;
  if (!sessionId) return;
  photoPolling = true;
  const waiting = currentPhotos().filter(p => p.is_analyzing);
  // A client-side UUID is not proof the multipart upload has been registered.
  let registered;
  try {
    registered = await api(`/api/sessions/${sessionId}`);
    if (session?.session_id !== sessionId) { photoPolling = false; schedulePhotoPoll(); return; }
    applySession(registered);
  } catch {
    notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
    photoPolling = false; schedulePhotoPoll(); return;
  }
  const registeredIds = new Set((registered.photos ?? []).map(p => p.image_id));
  let unregistered = false;
  let refresh = false;
  const operationErrors = [];
  const outcomes = await Promise.allSettled(waiting.map(async photo => {
    if (!registeredIds.has(photo.image_id)) {
      const local = localPhotoJobs.get(photo.image_id);
      if (local && !local.awaitingHttp) {
        localPhotoJobs.delete(photo.image_id); unregistered = true;
      }
      return;
    }
    const status = await api(`/api/sessions/${sessionId}/images/${photo.image_id}/analysis-status`);
    if (status.session_id !== sessionId || status.image_id !== photo.image_id) throw new Error('照片狀態不符，請重新整理。');
    if (!status.is_analyzing) {
      if (status.last_error) operationErrors.push(status.last_error);
      const local = localPhotoJobs.get(photo.image_id);
      if (local && !local.awaitingHttp) localPhotoJobs.delete(photo.image_id);
      refresh = true;
    } else if (!session.photos?.some(p => p.image_id === photo.image_id && p.is_analyzing)) refresh = true;
  }));
  if (session?.session_id !== sessionId) { photoPolling = false; schedulePhotoPoll(); return; }
  if (outcomes.some(x => x.status === 'rejected')) notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
  let refreshed = false;
  try { if (refresh) { await refreshSession(sessionId); refreshed = true; } }
  catch { notice('連線中斷，尚未確認辨識結果；正在重新確認。', true); }
  if (refreshed && outcomes.every(x => x.status === 'fulfilled') && !currentPhotos().some(p => p.is_analyzing)) notice(...(operationErrors.length ? [operationErrors[0].message, true] : photoOutcome(waiting)));
  if (unregistered) { renderResults(); notice('未確認照片上傳成功，請重新送出照片；原有資料已保留。', true); }
  photoPolling = false; updatePhotoControls(); schedulePhotoPoll();
}
let photoFailure = '';
async function photoWork(photos, request) {
  const sessionId = session.session_id;
  for (const photo of photos) {
    if (currentPhotos().some(p => p.is_analyzing && p.body_part === photo.body_part && (photo.body_part === 'tongue' || p.view === photo.view))) throw new Error('這張照片正在辨識，請稍候。');
  }
  photoFailure = '';
  const submitted = new Map(photos.map(photo => [photo.image_id, { ...photo, session_id: sessionId, awaitingHttp: true }]));
  for (const [id, job] of submitted) localPhotoJobs.set(id, job);
  renderResults(); updatePhotoControls(); schedulePhotoPoll();
  notice('正在辨識照片，最多等待 60 秒；期間仍可填答問卷。');
  let failed = null, uncertain = false;
  try { await request(); }
  catch (error) { failed = error; uncertain = !error.status; }
  finally {
    for (const photo of photos) {
      if (localPhotoJobs.get(photo.image_id) !== submitted.get(photo.image_id)) continue;
      if (uncertain) { const pending = localPhotoJobs.get(photo.image_id); if (pending) pending.awaitingHttp = false; }
      else localPhotoJobs.delete(photo.image_id);
    }
    try { await refreshSession(sessionId); } catch { uncertain = true; for (const photo of photos) localPhotoJobs.set(photo.image_id, { ...photo, session_id: sessionId, awaitingHttp: false }); }
    updatePhotoControls(); schedulePhotoPoll();
  }
  if (session?.session_id !== sessionId) return;
  if (failed && failed.code !== 'image_analysis_cancelled') photoFailure = failed.message;
  if (uncertain) notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
  else if (failed) notice(failed.message, failed.code !== 'image_analysis_cancelled');
  else if (session.photos?.some(p => photos.some(x => x.image_id === p.image_id) && p.last_error?.code === 'image_analysis_cancelled')) notice('照片辨識已取消，原圖與既有結果已保留。');
  else notice(...photoOutcome(photos));
  return !failed && !uncertain;
}
async function cancelPhoto(photo) {
  const sessionId = session.session_id;
  if (cancellingPhotos.has(photo.image_id)) return;
  cancellingPhotos.add(photo.image_id); renderResults();
  try {
    const result = await api(`/api/sessions/${sessionId}/images/${photo.image_id}/cancel`, { method: 'POST' });
    if (result.session_id !== sessionId || result.image_id !== photo.image_id || result.is_analyzing) throw new Error('尚未確認取消，請重試取消辨識。');
    localPhotoJobs.delete(photo.image_id);
    await refreshSession(sessionId);
    notice(result.last_error?.code === 'image_analysis_cancelled' ? result.last_error.message : '這張照片已結束辨識，可查看保存結果。');
  } catch (error) { notice(`尚未確認取消辨識：${error.message}`, true); schedulePhotoPoll(); }
  finally { cancellingPhotos.delete(photo.image_id); renderResults(); updatePhotoControls(); }
}
async function retryPhoto(photo) {
  await photoWork([photo], () => api(`/api/sessions/${session.session_id}/images/${photo.image_id}/analyze`, modeSelectedByUser ? asJson({ mode: $('#mode').value }) : { method: 'POST' }));
}
const photoViewer = $('#photo-viewer');
const viewerImage = $('#photo-viewer-image');
const viewerStatus = $('#photo-viewer-status');
let viewerRequest = null, viewerUrl = null, viewerRevision = 0;
function releaseViewerPhoto() {
  viewerRevision++;
  viewerRequest?.abort(); viewerRequest = null;
  viewerImage.hidden = true; viewerImage.removeAttribute('src');
  if (viewerUrl) URL.revokeObjectURL(viewerUrl);
  viewerUrl = null;
}
async function openPhoto({ title, file, url }) {
  releaseViewerPhoto();
  const revision = viewerRevision;
  $('#photo-viewer-title').textContent = title;
  viewerImage.alt = title;
  viewerStatus.textContent = '正在載入照片…';
  viewerStatus.className = '';
  if (!photoViewer.open) photoViewer.showModal();
  document.body.classList.add('viewing-photo');
  try {
    let blob = file;
    if (!blob) {
      viewerRequest = new AbortController();
      const response = await fetch(url, { signal: viewerRequest.signal, cache: 'no-store' });
      if (!response.ok) {
        let error; try { error = await response.json(); } catch {}
        throw new Error(error?.error?.message || '照片暫時無法讀取，請稍後再試。');
      }
      blob = await response.blob();
    }
    if (revision !== viewerRevision) return;
    viewerUrl = URL.createObjectURL(blob);
    viewerImage.src = viewerUrl;
    await viewerImage.decode();
    if (revision !== viewerRevision) return;
    viewerImage.hidden = false;
    viewerStatus.textContent = '按 Esc、關閉按鈕或點擊背景可返回。';
  } catch (error) {
    if (revision !== viewerRevision || error.name === 'AbortError') return;
    viewerImage.hidden = true;
    viewerStatus.className = 'photo-error';
    viewerStatus.textContent = error.message || '照片無法開啟，請稍後再試。';
  }
}
$('#photo-viewer-close').addEventListener('click', () => photoViewer.close());
photoViewer.addEventListener('close', () => { releaseViewerPhoto(); document.body.classList.remove('viewing-photo'); });
photoViewer.addEventListener('click', event => {
  if (event.target !== photoViewer) return;
  const rect = photoViewer.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) photoViewer.close();
});
function originalPhotoUrl(sessionId, imageId) { return `/api/sessions/${encodeURIComponent(sessionId)}/images/${encodeURIComponent(imageId)}`; }
function pendingPhotoPreview(photo, title) {
  const slot = slots.find(s => s.id === photo.image_id && s.file && s.url);
  if (!slot) return node('p', '正在上傳照片，保存後可檢視原圖。', 'muted');
  const button = node('button', undefined, 'saved-photo'); button.type = 'button';
  button.setAttribute('aria-label', `開啟${title}本機預覽`); button.setAttribute('aria-haspopup', 'dialog');
  const image = node('img'); image.alt = `${title}待上傳照片`; image.src = slot.url;
  button.append(image, node('span', '本機預覽・照片上傳中'));
  const file = slot.file;
  button.addEventListener('click', () => openPhoto({ title: `${title}本機預覽`, file }));
  return button;
}
function savedPhotoPreview(sessionId, image, title) {
  const button = node('button', undefined, 'saved-photo'); button.type = 'button';
  button.setAttribute('aria-label', `開啟${title}原圖`); button.setAttribute('aria-haspopup', 'dialog');
  const thumbnail = node('img'); thumbnail.alt = `${title}照片`; thumbnail.loading = 'lazy'; thumbnail.src = originalPhotoUrl(sessionId, image.image_id);
  const caption = node('span', '點擊檢視原圖');
  thumbnail.addEventListener('error', () => { thumbnail.remove(); caption.textContent = '原圖無法預覽，點擊查看原因'; });
  button.append(thumbnail, caption);
  button.addEventListener('click', () => openPhoto({ title: `${title}原圖`, url: originalPhotoUrl(sessionId, image.image_id) }));
  return button;
}
// 每張照片一格，位置固定，飼主不用再指定左右眼。
const shots = [
  { body: 'eye', side: 'left', name: '左眼', hint: '牠自己的左邊，面對牠時在你的右手邊。' },
  { body: 'eye', side: 'right', name: '右眼', hint: '牠自己的右邊，面對牠時在你的左手邊。' },
  { body: 'tongue', side: null, name: '舌頭', hint: '自然露出來就好，不用拍到舌根。' },
];
function makeSlot(parent, { body, side, name, hint }) {
  const root = node('article', undefined, 'shot');
  const preview = node('button', '還沒有照片', 'preview'); preview.type = 'button'; preview.setAttribute('aria-label', `${name}照片`);
  const input = node('input'); input.type = 'file'; input.accept = 'image/jpeg,image/png,image/webp'; input.hidden = true; input.setAttribute('aria-label', `${name}照片檔案`);
  const act = (text, label) => { const b = node('button', text, 'secondary'); b.type = 'button'; b.setAttribute('aria-label', label); return b; };
  const choose = act('選照片', `選${name}照片`); choose.className = '';
  choose.addEventListener('click', () => input.click());
  const retry = act('再試一次', `重新辨識${name}照片`), cancel = act('取消', `取消辨識${name}照片`); retry.hidden = true; cancel.hidden = true;
  const selectionStatus = node('p', hint, 'muted'); selectionStatus.setAttribute('role', 'status');
  const actions = node('div', undefined, 'shot-actions'); actions.append(input, choose, retry, cancel);
  root.append(preview, node('h3', name), selectionStatus, actions);
  const view = body === 'eye' ? { value: side } : undefined;
  const demoLabel = node('label', `${name}的示範情境`, 'demo-control'); const scenario = node('select'); scenario.setAttribute('aria-label', `${name}示範情境`);
  for (const [value, text] of [['success', '可用觀察'], ['retake', '需要重拍'], ['unknown', '全部無法判讀'], ['failure', '分析逾時']]) { const o = node('option', text); o.value = value; scenario.append(o); } demoLabel.append(scenario); $('#demo-controls').append(demoLabel);
  const slot = { body, input, choose, retry, cancel, hint, selectionStatus, view, scenario, demoLabel, preview, file: null, id: null, url: null, ready: false }; slots.push(slot);
  preview.addEventListener('click', () => { const title = `${name}照片`; if (slot.ready && slot.file) openPhoto({ title, file: slot.file }); else if (slot.savedImageId) openPhoto({ title, url: originalPhotoUrl(session.session_id, slot.savedImageId) }); else input.click(); });
  input.addEventListener('change', async () => {
    if (slot.url) URL.revokeObjectURL(slot.url); slot.file = null; slot.id = null; slot.ready = false; selectionStatus.textContent = hint; selectionStatus.className = 'muted'; choose.textContent = '選照片'; choose.className = ''; preview.replaceChildren(node('span', '還沒有照片'));
    const f = input.files[0]; if (!f) { slot.savedImageId = null; restoreSavedPreviews(); return; }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type) || f.size > 10 * 1024 * 1024) { input.value = ''; notice('請選擇 10 MB 內的 JPG、PNG 或 WebP。', true); return; }
    const url = URL.createObjectURL(f); slot.url = url; const img = node('img'); img.alt = '待送出的照片預覽'; img.src = url;
    try { await img.decode(); if (slot.url !== url) return; slot.file = f; slot.id = crypto.randomUUID(); slot.ready = true; choose.textContent = '換一張'; choose.className = 'secondary'; selectionStatus.textContent = '已選好，還沒辨識。'; preview.replaceChildren(img); preview.title = '點擊放大檢視'; updatePhotoControls(); } catch { if (slot.url === url) { notice('照片無法開啟，請換一張。', true); input.value = ''; } }
  });
  retry.addEventListener('click', () => action(() => retryPhoto(slotPhoto(slot))));
  cancel.addEventListener('click', () => cancelPhoto(slotPhoto(slot)));
  parent.append(root);
}
for (const shot of shots) makeSlot($('#shots'), shot);
function slotPhoto(slot) { return currentPhotos().find(p => p.body_part === slot.body && (slot.body === 'tongue' || p.view === slot.view.value)); }
function restoreSavedPreviews() {
  const photos = session?.photos ?? [];
  const eyeSlots = slots.filter(x => x.body === 'eye');
  for (const slot of slots) {
    const completed = photos.find(p => p.image_id === slot.id && !p.is_analyzing && p.result);
    if (slot.file && completed) { if (slot.url) URL.revokeObjectURL(slot.url); slot.url = null; slot.file = null; slot.ready = false; slot.input.value = ''; slot.savedImageId = null; }
    if (slot.file) continue;
    const expectedView = slot.body === 'eye' ? (slot.view.value || (eyeSlots.indexOf(slot) === 0 ? 'left' : 'right')) : null;
    const photo = photos.find(x => x.body_part === slot.body && (slot.body === 'tongue' || x.view === expectedView));
    if (!photo) continue;
    slot.choose.textContent = '換一張'; slot.choose.className = 'secondary';
    const problem = photoProblem(photo) || (!photo.is_analyzing && photo.last_error?.message) || '';
    slot.selectionStatus.textContent = photo.is_analyzing ? '辨識中…' : problem || (photo.result ? '辨識完成。' : '照片已保存，還沒辨識。');
    slot.selectionStatus.className = problem ? 'photo-error' : 'muted';
    if (slot.savedImageId === photo.image_id) continue;
    slot.savedImageId = photo.image_id; slot.id = photo.image_id;
    if (slot.view) slot.view.value = photo.view;
    const thumbnail = node('img'); thumbnail.alt = slot.body === 'eye' ? '已保存的眼睛照片' : '已保存的舌像照片'; thumbnail.src = originalPhotoUrl(session.session_id, photo.image_id);
    thumbnail.addEventListener('error', () => { if (!slot.file && slot.savedImageId === photo.image_id) slot.preview.replaceChildren(node('span', '原圖無法預覽，點擊查看原因')); });
    slot.preview.replaceChildren(thumbnail); slot.preview.title = '點擊檢視保存原圖';
  }
}
function modeHint() {
  const mode = $('#mode').value;
  const provider = mode === 'groq' ? 'Groq' : 'Google Gemini';
  $('#mode-hint').textContent = mode !== 'mock' ? `按「辨識照片」後，照片會傳送到 ${provider}。` : '目前是示範模式：不會真的看照片，結果是固定範例。';
  for (const s of slots) s.demoLabel.hidden = mode !== 'mock';
}
$('#mode').addEventListener('change', () => { modeSelectedByUser = true; modeHint(); if (session) renderResults(); updatePhotoControls(); });

async function upload(body, one = null) {
  const selected = one ? [one] : slots.filter(s => s.body === body && s.file && s.ready);
  if (!selected.length) {
    const saved = (session.photos ?? []).filter(p => p.body_part === body);
    if (!saved.length) throw new Error('請先選擇並預覽要辨識的照片。');
    if (currentPhotos().some(p => p.body_part === body && p.is_analyzing)) throw new Error('這個部位的照片正在辨識，請稍候。');
    const mode = $('#mode').value;
    // No new file is needed to compare providers. Keep every request bound to
    // the mode selected when the button was pressed, even if the menu changes.
    const sessionId = session.session_id;
    await photoWork(saved, async () => {
      const failures = [];
      for (const photo of saved) {
        try { await api(`/api/sessions/${sessionId}/images/${photo.image_id}/analyze`, asJson({ mode })); }
        catch (error) { failures.push(error); }
      }
      const failed = failures.find(error => error.code !== 'image_analysis_cancelled');
      if (failed) throw failed;
    });
    return;
  }
  if (selected.some(s => !s.ready || !s.file)) throw new Error('請先選擇並預覽要更新的照片。');
  if (body === 'eye') {
    if (selected.some(s => !s.view.value)) throw new Error('請選擇照片屬於寵物左眼或右眼。');
    if (new Set(selected.map(s => s.view.value)).size !== selected.length) throw new Error('左右眼標記不可重複。');
    // 第一次要兩眼一起送；之後可以只更新一眼。
    const eyes = new Set([...(session.photos ?? []).filter(p => p.body_part === 'eye').map(p => p.view), ...selected.map(s => s.view.value)]);
    if (eyes.size < 2) throw new Error(`眼睛要左右一起辨識，還缺${eyes.has('left') ? '右眼' : '左眼'}照片。`);
  }
  const metadata = { pet_id: session.pet_id, session_id: session.session_id, species: session.species, body_part: body, images: selected.map(s => ({ image_id: s.id, ...(body === 'eye' ? { view: s.view.value } : {}) })) };
  const form = new FormData(); form.set('metadata', JSON.stringify(metadata)); form.set('mode', $('#mode').value);
  for (const slot of selected) { form.set(`image:${slot.id}`, slot.file); form.set(`scenario:${slot.id}`, slot.scenario.value); }
  const saved = await photoWork(metadata.images.map(x => ({ ...x, body_part: body })), () => api(`/api/sessions/${metadata.session_id}/images`, { method: 'POST', body: form }));
  if (saved) {
    for (const slot of selected) { if (slot.url) URL.revokeObjectURL(slot.url); slot.url = null; slot.file = null; slot.ready = false; slot.input.value = ''; slot.savedImageId = null; }
    restoreSavedPreviews(); updatePhotoControls();
  }
}
// 眼睛和舌頭一起送；其中一邊有問題時，另一邊照樣辨識，最後只說還沒完成的事。
async function identify(bodies) {
  const results = await Promise.allSettled(bodies.map(body => upload(body)));
  const refused = results.find(r => r.status === 'rejected');
  if (refused) throw refused.reason;
  if (photoFailure) notice(photoFailure, true);
  else if (bodies.length > 1 && !currentPhotos().some(p => p.is_analyzing)) notice(...photoOutcome(currentPhotos()));
}
$('#identify').addEventListener('click', () => action(() => identify(freshBodies())));
$('#reanalyze').addEventListener('click', () => action(() => identify(['eye', 'tongue'].filter(body => session.photos?.some(p => p.body_part === body)))));
function renderResults() {
  const target = $('#results'); target.replaceChildren(); const photos = currentPhotos(); if (!photos.length) { target.append(node('p', '尚未分析照片。', 'muted')); return; }
  target.append(node('h3', '目前已保存的分析結果'));
  for (const photo of photos) {
    const block = { body_part: photo.body_part };
    const previous = session.package.image_results.find(x => x.body_part === photo.body_part)?.images.find(x => photo.body_part === 'tongue' || x.view === photo.view);
    const image = photo.result || previous || { image_id: photo.image_id, view: photo.view, meta: { source: photo.mode === 'groq' ? 'groq' : photo.mode === 'live' ? 'gemini' : 'mock' }, status: null, retake_instructions: [], observations: null };
    const card = node('article', undefined, 'result-card'); const head = node('div', undefined, 'result-head');
    head.append(node('strong', block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像'), node('span', photo.is_analyzing ? '正在辨識…' : statuses[image.status] || '尚未完成辨識', `badge${image.status === 'ok' ? '' : ' problem'}`), node('span', image.meta.source === 'manual_test' ? '人工測試結果' : image.meta.source === 'mock' ? '固定示範資料' : image.meta.source === 'groq' ? 'Groq 分析' : 'Gemini 分析', `badge${image.meta.source === 'mock' ? ' mock' : ''}`)); card.append(head);
    const photoTitle = block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像';
    const registeredPhoto = session.photos?.some(p => p.image_id === photo.image_id);
    card.append(registeredPhoto ? savedPhotoPreview(session.session_id, photo, photoTitle) : pendingPhotoPreview(photo, photoTitle));
    if (photo.is_analyzing) {
      const cancel = node('button', cancellingPhotos.has(photo.image_id) ? '正在取消辨識…' : '取消辨識', 'secondary');
      cancel.type = 'button'; cancel.dataset.cancelImage = photo.image_id;
      // Uploading photos cannot be cancelled until the server has registered the job.
      cancel.disabled = cancellingPhotos.has(photo.image_id) || !session.photos?.some(p => p.image_id === photo.image_id && p.is_analyzing);
      cancel.setAttribute('aria-label', `取消${photoTitle}辨識`);
      cancel.addEventListener('click', () => cancelPhoto(photo)); card.append(cancel);
    }
    if (!photo.result && previous) card.append(node('p', '以下保留前一次辨識結果，新照片尚未完成辨識。', 'muted'));
    if (photo.last_error) card.append(node('p', photo.last_error.message, 'photo-error'));
    if (image.error) card.append(node('p', image.error.message));
    for (const tip of image.retake_instructions) card.append(node('p', tip));
    if (image.image_quality?.visible_regions) card.append(node('p', `入鏡範圍：${image.image_quality.visible_regions.map(r => regionLabels[r]).join('、') || '無法確認'}`, 'muted'));
    if (image.observations) {
      const wrap = node('div', undefined, 'table-wrap'), table = node('table'), tr = node('tr'); tr.append(node('th', '外觀'), node('th', '觀察'), node('th', '位置')); const thead = node('thead'); thead.append(tr); table.append(thead); const tbody = node('tbody');
      for (const [key, value] of Object.entries(image.observations)) { const finding = typeof value === 'string' ? value : value.finding; const row = node('tr'); row.append(node('td', config.labels[block.body_part][key] || key), node('td', findingLabels[finding], `finding-${finding}`), node('td', typeof value === 'string' ? '—' : value.regions.map(r => regionLabels[r]).join('、') || '—')); tbody.append(row); } table.append(tbody); wrap.append(table); card.append(wrap);
    }
    if (!photo.result || image.status === 'processing_failed' || photo.last_error) {
      const retryMode = modeSelectedByUser ? $('#mode').value : photo.mode;
      const retryLabel = retryMode === 'groq' ? 'Groq' : retryMode === 'live' ? 'Gemini' : '示範模式';
      const retry = node('button', photo.is_analyzing ? '正在辨識…' : `重試照片辨識（${retryLabel}）`, 'secondary'); retry.type = 'button'; retry.dataset.retryImage = photo.image_id; retry.disabled = photo.is_analyzing;
      retry.addEventListener('click', () => action(() => retryPhoto(photo))); card.append(retry);
    } else if (image.status !== 'ok') {
      const hint = node('p', '可以換一張照片，或在進階設定換分析方式後重新辨識。', 'muted'); card.append(hint);
    }
    // 手動改判讀是開發測試用，只在示範模式出現；已經改過的照片仍可還原。
    if (photo.result && !photo.is_analyzing && ($('#mode').value === 'mock' || photo.is_test_edited)) {
      const edit = node('button', '測試：手動修改判讀', 'secondary'); edit.type = 'button';
      edit.addEventListener('click', () => testEditor.open(photo, session.session_version));card.append(edit);
      if (photo.is_test_edited) card.append(node('p', '目前採用人工測試結果；原模型結果已保留，可在編輯器還原。', 'callout'));
    }
    target.append(card);
  }
}
function renderQuestion(q, existing = null, questionnaireId = 'followup') {
  // The shared component knows only a question and an answer, not sessions or HTTP.
  const sessionId = session.session_id;
  const questionnaireVersion = questionnaireId === 'general' ? session.general_questions.questionnaire_version : session.pending.questionnaire_version;
  return createQuestionForm({ question: q, answer: existing,
    onSavingChange: updatePhotoControls,
    onError: error => notice(error.message, true),
    async onSave({ answer_state, value }) {
      const payload = { pet_id: session.pet_id, session_id: sessionId, questionnaire_id: questionnaireId, questionnaire_version: questionnaireVersion, answers: [{ question_id: q.question_id, question_instance_id: q.question_instance_id, answer_state, value }] };
      const next = await api(`/api/sessions/${sessionId}/answers`, asJson(payload));
      if (session?.session_id === sessionId) { applySession(next, q.question_instance_id); notice('回答已保存。'); }
    },
  });
}
function render(discardDraftFor = null) {
  const drafts = new Map([...document.querySelectorAll('form[data-question-instance]')].filter(form => form.dataset.questionInstance !== discardDraftFor).map(form => [form.dataset.questionInstance, { dirty:form.dataset.dirty==='true', fields:[...form.elements].filter(x => x.name).map(x => ({ name: x.name, type: x.type, value: x.value, checked: x.checked })) }]));
  $('#general').hidden = true; $('#session-summary').hidden = false; $('#workflow').hidden = adviceUI.visible();
  $('#session-label').textContent = `這次檢查：${session.species === 'dog' ? '狗' : '貓'}`;
  $('#session-ids').textContent = `pet_id: ${session.pet_id}\nsession_id: ${session.session_id}`;
  localStorage.setItem('ai-pet-session', session.session_id); renderResults();
  $('#picker').hidden=true;
  if(session.layout){
    if(navigator.onLine){
      try{localStorage.setItem('pets.v1.offline.'+session.session_id,JSON.stringify({
        config:{labels:config.labels,health_advice_label:config.health_advice_label},
        session:{...session,photos:[],package:{...session.package,image_results:[]}}
      }));}catch{notice('本機空間不足，請勿離線關閉頁面。',true);}
    }
    intake.sessionView(session);
  }
  else {
  for(const selector of ['#intake-back','#intake-progress','.save-row','#start-general','#photo-back'])$(selector).hidden=true;
  const general = $('#general-demo-questions'); general.replaceChildren();
  const generalAnswers = session.package.questionnaire_responses.find(x=>x.questionnaire_id==='general')?.answers ?? [];
  const generalQuestions = session.general_questions?.questions ?? [];
  for (const question of generalQuestions) {
    const answer = generalAnswers.find(a=>a.question_instance_id===question.question_instance_id);
    if (answer) general.append(node('p', answer.answer_state==='unknown'?'已記錄：不確定':answer.answer_state==='skipped'?'已記錄：跳過':'回答已儲存，可修改。', 'muted'));
    general.append(renderQuestion(question, answer, 'general'));
  }
  const generalCount = generalQuestions.filter(q=>generalAnswers.some(a=>a.question_instance_id===q.question_instance_id)).length;
  $('#general-demo-progress').textContent = `已記錄 ${generalCount}／${generalQuestions.length} 題（包含不確定與跳過）；各題可個別儲存及修改。`;
  const followup = $('#followup'); followup.replaceChildren();
  if (!session.pending.questions.length) followup.append(node('p', '根據目前資料，暫時沒有待追加的問題；不代表資料完整或健康正常。', 'muted'));
  for (const q of session.pending.questions) followup.append(renderQuestion(q));
  const history = $('#history'); history.replaceChildren(); for (const { question, answer } of session.answered) if (question) { history.append(node('p', `已記錄：${answer.answer_state === 'answered' ? (Array.isArray(answer.value) ? answer.value.join('、') : question.options?.find(o => o.value === answer.value)?.label || answer.value) : answer.answer_state === 'unknown' ? '不確定' : '跳過'}`, 'muted'), renderQuestion(question, answer)); }
  if (!session.answered.length) history.append(node('p', '尚無追問回答。', 'muted'));
  }
  const images = session.package.image_results.flatMap(x => x.images); const missing = ['eye', 'tongue'].filter(body => !session.package.image_results.some(x => x.body_part === body));
  $('#package-status').textContent = `已保存 ${images.length} 張照片的分析紀錄、${session.answered.length} 筆追問回答。${missing.length ? `尚未提供：${missing.map(x => x === 'eye' ? '眼睛' : '舌像').join('、')}。` : ''}原始照片不寫入資料包。`;
  $('#download').href = `/api/sessions/${session.session_id}/package`; $('#package-json').textContent = JSON.stringify(session.package, null, 2);
  for (const form of document.querySelectorAll('form[data-question-instance]')) { const draft = drafts.get(form.dataset.questionInstance); if (!draft) continue; if (draft.dirty) form.dataset.dirty='true'; for (const input of [...form.elements].filter(x => x.name)) { const previous = draft.fields.find(x => x.name === input.name && x.type === input.type && (!['radio','checkbox'].includes(input.type) || x.value === input.value)); if (previous) { if (['radio','checkbox'].includes(input.type)) input.checked = previous.checked; else input.value = previous.value; } } }
  restoreSavedPreviews(); updatePhotoControls(); schedulePhotoPoll();
}
const adviceUI = createHealthAdviceUI({ beforeSubmit:()=>intake.ready(), api, notice, getSession:()=>session, getPhotoBusy:()=>currentPhotos().some(p=>p.is_analyzing), refreshSession, onChange:updatePhotoControls, getLabel:()=>config?.health_advice_label || '健康建議服務' });
const intake=intakeUI({get:()=>session,api,apply:applySession,notice,photos:currentPhotos});
const testEditor = createTestResultEditor({
  getLabels: body => config.labels[body],
  onSave: (photo,payload) => saveTestResult(photo,payload,false),
  onRestore: (photo,payload) => saveTestResult(photo,payload,true),
});
async function saveTestResult(photo,payload,restore) {
  const sessionId=session.session_id;
  const next=await api(`/api/sessions/${sessionId}/images/${photo.image_id}/test-result${restore?'/restore':''}`,asJson(payload));
  if(session?.session_id===sessionId){applySession(next);notice(restore?'已還原原始模型結果，補充問題已更新。':'已套用人工測試結果，補充問題已更新。');}
}

$('#general').addEventListener('submit',e=>{
  e.preventDefault();
  const b=$('#general button');if(b.disabled)return;
  b.disabled=true;
  action(async()=>{
    try{
      session=await intake.prepare($('#pet-id').value.trim(),$('#species').value);
      render();notice('已建立檢查，先確認基本資料。');
    }finally{b.disabled=false;}
  });
});
$('#new-session').addEventListener('click',async()=>{
  await intake.flush();
  localStorage.removeItem('ai-pet-session');
  location.reload();
});
$('#general-continue').addEventListener('click',()=>{if(!session?.layout)$('#workflow').scrollIntoView();});
// 任何下一次點擊（含「關閉」）都表示已看到訊息；先收起，按鈕本身的新訊息會接著顯示。
document.addEventListener('click', () => { $('#toast').hidden = true; }, true);
$('#research-button').addEventListener('click', () => action(async () => { const data = await api('/api/research-index'); $('#research').textContent = data.content; $('#research').hidden = false; }));
$('#pet-id').value = `pet-${crypto.randomUUID().slice(0, 8)}`;
if('serviceWorker' in navigator)navigator.serviceWorker.register('/offline.js').catch(()=>notice('無法啟用離線重開，請保持此分頁開啟。',true));
async function boot(){
  const saved=localStorage.getItem('ai-pet-session');
  try{
    config=await api('/api/config');
    $('#mode option[value=live]').disabled=!config.live_available;
    $('#health-submit').textContent=config.demo?'確認送出並產生展示摘要':'完成並送出健康建議分析';
    $('#mode option[value=groq]').disabled=!config.groq_available;
    // 設好金鑰就預設真實分析，避免飼主沒切換而拿到固定範例；npm run demo 維持示範。
    if(!config.demo)$('#mode').value=config.live_available?'live':config.groq_available?'groq':'mock';
    modeHint();
    if(!saved){notice('先確認物種，即可開始。');return;}
    session=await api('/api/sessions/'+encodeURIComponent(saved));
    render();
    notice(currentPhotos().some(p=>p.is_analyzing)?'已恢復本次檢查，照片仍在辨識中。':'已恢復本次檢查，可繼續填答。');
    await adviceUI.restore();
  }catch(e){
    if(!e.status&&!session&&saved){
      const cached=JSON.parse(localStorage.getItem('pets.v1.offline.'+saved)||'null');
      if(cached?.session?.session_id===saved){
        config={...cached.config,live_available:false,groq_available:false};
        session=cached.session;render();
        notice('離線續填中，連線後會重新取得照片與同步答案。');
        if(navigator.onLine){
          const check=setInterval(async()=>{
            try{await api('/api/config');clearInterval(check);location.reload();}catch{}
          },5000);
        }else window.addEventListener('online',()=>location.reload(),{once:true});
        return;
      }
    }
    notice('未能恢復檢查，已保留本機紀錄。'+e.message,true);
  }
}
await boot();
