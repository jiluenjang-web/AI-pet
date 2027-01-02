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
function notice(text, error = false) { $('#notice').textContent = text; $('#notice').className = `notice${error ? ' error' : ''}`; }
async function api(path, options) {
  const r = await fetch(path, options);
  let data; try { data = await r.json(); } catch { throw new Error('服務回應無法解析。'); }
  if (!r.ok) { const error = new Error(`${data.error?.message || '暫時無法處理。'}${data.error?.request_id ? `（${data.error.request_id.slice(0, 8)}）` : ''}`); error.status = r.status; error.code = data.error?.code; throw error; }
  return data;
}
function asJson(x) { return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(x) }; }
// 照片區在手機上離頁面最上方很遠，錯誤要寫在辨識按鈕旁邊才看得到。
function photoProblem(body, text = '') { const box = $(`#${body}-error`); box.textContent = text; box.hidden = !text; }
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
const viewNames = { left: '左眼', right: '右眼' };
// 眼睛要左右各一張。只補一側時，另一側用已保存的照片。
function eyeHint() {
  const picked = slots.filter(s => s.body === 'eye' && s.file && s.ready);
  if (!picked.length) return '';
  if (picked.some(s => !s.view.value)) return '請先選擇照片是寵物的左眼還是右眼。';
  const chosen = picked.map(s => s.view.value);
  if (new Set(chosen).size !== chosen.length) return `兩張都標成${viewNames[chosen[0]]}了，請把其中一張改成另一側。`;
  const have = new Set([...chosen, ...(session?.photos ?? []).filter(p => p.body_part === 'eye').map(p => p.view)]);
  const missing = Object.keys(viewNames).find(view => !have.has(view));
  return missing ? `還缺${viewNames[missing]}的照片。左眼和右眼各要一張，兩張都選好才能辨識。` : '';
}
function updateEyeHint() { const text = eyeHint(); $('#eye-hint').hidden = !text; if ($('#eye-hint').textContent !== text) $('#eye-hint').textContent = text; }
function updatePhotoControls() {
  const photos = currentPhotos();
  updateEyeHint();
  for (const slot of slots) {
    const running = photos.some(p => p.is_analyzing && p.body_part === slot.body && (p.image_id === slot.id || slot.body === 'tongue' || p.view === slot.view?.value));
    slot.input.disabled = running; slot.choose.disabled = running; slot.keep.disabled = running; slot.scenario.disabled = running;
    if (slot.view) slot.view.disabled = running;
  }
  for (const body of ['eye', 'tongue']) $('#analyze-' + body).disabled = photos.some(p => p.is_analyzing && p.body_part === body);
  $('#new-session').disabled = photos.some(p => p.is_analyzing) || adviceUI.active();
  adviceUI.sync();
  if(session?.layout)intake.visibility();
  else $('#general-demo').hidden = !session || adviceUI.visible();
  if (config) { $('#mode option[value=live]').disabled = !config.live_available; $('#mode option[value=groq]').disabled = !config.groq_available; }
  document.querySelectorAll('[data-retry-image]').forEach(button => { button.disabled = photos.some(p => p.image_id === button.dataset.retryImage && p.is_analyzing); });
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
  if (refreshed && outcomes.every(x => x.status === 'fulfilled') && !currentPhotos().some(p => p.is_analyzing)) notice(operationErrors[0]?.message || '照片辨識結果已保存，可查看結果或繼續填答。', operationErrors.length > 0);
  if (unregistered) { renderResults(); for (const body of new Set(waiting.filter(p => !registeredIds.has(p.image_id)).map(p => p.body_part))) photoProblem(body, '未確認照片上傳成功，請重新送出照片；原有資料已保留。'); notice('未確認照片上傳成功，請重新送出照片；原有資料已保留。', true); }
  photoPolling = false; updatePhotoControls(); schedulePhotoPoll();
}
async function photoWork(photos, request) {
  const sessionId = session.session_id;
  for (const photo of photos) {
    if (currentPhotos().some(p => p.is_analyzing && p.body_part === photo.body_part && (photo.body_part === 'tongue' || p.view === photo.view))) throw new Error('這張照片正在辨識，請稍候。');
  }
  const submitted = new Map(photos.map(photo => [photo.image_id, { ...photo, session_id: sessionId, awaitingHttp: true }]));
  for (const [id, job] of submitted) localPhotoJobs.set(id, job);
  photoProblem(photos[0].body_part); renderResults(); updatePhotoControls(); schedulePhotoPoll();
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
  if (uncertain) notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
  else if (failed) {
    const cancelled = failed.code === 'image_analysis_cancelled';
    notice(failed.message, !cancelled);
    if (!cancelled) photoProblem(photos[0].body_part, failed.message);
  }
  else notice(session.photos?.some(p => photos.some(x => x.image_id === p.image_id) && p.last_error?.code === 'image_analysis_cancelled') ? '照片辨識已取消，原圖與既有結果已保留。' : '照片辨識結果已保存，可查看結果或繼續填答。');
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
function makeSlot(parent, body, i) {
  const root = node('div'); root.append(node('p', body === 'eye' ? `照片 ${i + 1}` : '舌部照片', 'slot-title'));
  const preview = node('button', '尚未選擇照片', 'preview'); preview.type = 'button'; preview.setAttribute('aria-label', '選取照片後可點擊放大預覽'); preview.setAttribute('aria-haspopup', 'dialog'); root.append(preview);
  const input = node('input'); input.type = 'file'; input.accept = 'image/jpeg,image/png,image/webp'; input.hidden = true;
  const inputLabel = body === 'eye' ? `眼睛照片 ${i + 1}` : '舌像照片';
  input.setAttribute('aria-label', inputLabel);
  const choose = node('button', '選擇照片', 'secondary'); choose.type = 'button'; choose.setAttribute('aria-label', `選擇${inputLabel}`);
  choose.addEventListener('click', () => input.click());
  const selectionStatus = node('p', '尚未選擇照片', 'muted'); selectionStatus.setAttribute('role', 'status');
  const problemText = node('p', undefined, 'photo-error'); problemText.setAttribute('role', 'alert'); problemText.hidden = true;
  const keep = node('button', '沿用原本的照片', 'secondary keep-photo'); keep.type = 'button'; keep.hidden = true; keep.setAttribute('aria-label', `${inputLabel}沿用原本的照片`);
  root.append(input, choose, selectionStatus, problemText, keep);
  let view;
  if (body === 'eye') { const label = node('label', '這張是寵物的'); view = node('select'); view.setAttribute('aria-label', `照片 ${i + 1} 的左右眼`); for (const [value, text] of [['', '請選左眼或右眼'], ['left', '左眼'], ['right', '右眼']]) { const o = node('option', text); o.value = value; view.append(o); } label.append(view); root.append(label); }
  const demoLabel = node('label', '示範情境', 'demo-control'); const scenario = node('select'); scenario.setAttribute('aria-label', `${body === 'eye' ? `眼睛照片 ${i + 1}` : '舌像'}示範情境`);
  for (const [value, text] of [['success', '示範：可用觀察'], ['retake', '示範：需要重拍'], ['unknown', '示範：全部無法判讀'], ['failure', '示範：分析逾時']]) { const o = node('option', text); o.value = value; scenario.append(o); } demoLabel.append(scenario); root.append(demoLabel);
  const slot = { body, input, choose, keep, selectionStatus, view, scenario, demoLabel, preview, file: null, id: null, url: null, ready: false, problem: '' }; slots.push(slot);
  preview.addEventListener('click', () => { const title = body === 'eye' ? (slot.view.value === 'left' ? '寵物左眼照片' : slot.view.value === 'right' ? '寵物右眼照片' : '眼睛照片') : '舌像照片'; if (slot.ready && slot.file) openPhoto({ title, file: slot.file }); else if (slot.savedImageId && !slot.problem) openPhoto({ title, url: originalPhotoUrl(session.session_id, slot.savedImageId) }); });
  const clearProblem = () => { slot.problem = ''; problemText.hidden = true; problemText.textContent = ''; keep.hidden = true; };
  // 選檔失敗後先擋住辨識，直到選到可用的照片，或飼主明確說要沿用舊的。
  const fail = reason => {
    input.value = '';
    const saved = Boolean(savedPhotoFor(slot));
    slot.problem = `「${inputLabel}」沒有換成功，所以沒有辨識。請重新選一張${saved ? '，或按「沿用原本的照片」' : ''}。`;
    selectionStatus.textContent = '這張照片沒有選用。';
    problemText.textContent = reason; problemText.hidden = false; keep.hidden = !saved;
  };
  const useSaved = () => { clearProblem(); photoProblem(body); slot.savedImageId = null; restoreSavedPreviews(); updateEyeHint(); };
  keep.addEventListener('click', () => { useSaved(); choose.focus(); });
  input.addEventListener('change', async () => {
    clearProblem(); photoProblem(body);
    if (slot.url) URL.revokeObjectURL(slot.url); slot.url = null; slot.file = null; slot.id = null; slot.ready = false; selectionStatus.textContent = '尚未選擇照片'; preview.replaceChildren(node('span', '尚未選擇照片'));
    updateEyeHint();
    const f = input.files[0]; if (!f) { useSaved(); return; }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) { fail(`「${f.name}」的格式不能用，請選 JPG、PNG 或 WebP 照片。`); return; }
    if (f.size > 10 * 1024 * 1024) { fail(`「${f.name}」超過 10 MB，請選小一點的照片。`); return; }
    slot.problem = `「${inputLabel}」還在讀取，請稍候再按一次。`;
    const url = URL.createObjectURL(f); slot.url = url; const img = node('img'); img.alt = '待送出的照片預覽'; img.src = url;
    try { await img.decode(); if (slot.url !== url) return; clearProblem(); slot.file = f; slot.id = crypto.randomUUID(); slot.ready = true; choose.textContent = '更換照片'; selectionStatus.textContent = `已選擇：${f.name}（尚未儲存至伺服器）`; preview.replaceChildren(img); preview.title = '點擊放大檢視'; notice('照片已預覽。眼睛照片請選擇寵物自己的左右眼。'); updateEyeHint(); } catch { if (slot.url === url) { URL.revokeObjectURL(url); slot.url = null; fail(`「${f.name}」無法開啟，檔案可能壞了，請換一張。`); } }
  });
  if (view) view.addEventListener('change', updatePhotoControls);
  parent.append(root);
}
makeSlot($('#eye-slots'), 'eye', 0); makeSlot($('#eye-slots'), 'eye', 1); makeSlot($('#tongue-slot'), 'tongue', 0);
function savedPhotoFor(slot) {
  const view = slot.body === 'eye' ? (slot.view.value || (slots.filter(x => x.body === 'eye').indexOf(slot) === 0 ? 'left' : 'right')) : null;
  return (session?.photos ?? []).find(x => x.body_part === slot.body && (slot.body === 'tongue' || x.view === view));
}
function restoreSavedPreviews() {
  const photos = session?.photos ?? [];
  for (const slot of slots) {
    const completed = photos.find(p => p.image_id === slot.id && !p.is_analyzing && p.result);
    if (slot.file && completed) { if (slot.url) URL.revokeObjectURL(slot.url); slot.url = null; slot.file = null; slot.ready = false; slot.input.value = ''; slot.savedImageId = null; }
    if (slot.file || slot.problem) continue;
    const photo = savedPhotoFor(slot);
    if (!photo) continue;
    slot.choose.textContent = '更換照片';
    slot.selectionStatus.textContent = photo.is_analyzing ? '照片已上傳，正在辨識。' : '照片已保存，可點擊預覽；要更換請選擇新照片。';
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
  $('#mode-hint').textContent = mode !== 'mock' ? `真實分析：按下分析後，照片會傳送到 ${provider}。` : '示範模式不判讀你的照片；觀察是固定測試資料，用來驗證流程。';
  for (const s of slots) s.demoLabel.hidden = mode !== 'mock';
}
$('#mode').addEventListener('change', () => { modeSelectedByUser = true; modeHint(); if (session) renderResults(); updatePhotoControls(); });

async function upload(body) {
  const blocked = slots.find(s => s.body === body && s.problem);
  if (blocked) throw new Error(blocked.problem);
  const selected = slots.filter(s => s.body === body && s.file && s.ready);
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
    const hint = eyeHint();
    if (hint) throw new Error(hint);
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
for (const body of ['eye', 'tongue']) $('#analyze-' + body).addEventListener('click', () => action(async () => {
  photoProblem(body);
  // 缺左右眼的說明已經在按鈕上方，不再重複一次。
  try { await upload(body); } catch (error) { if (error.message !== eyeHint()) { photoProblem(body, error.message); $(`#${body}-error`).scrollIntoView({ block: 'nearest' }); } throw error; }
}));
let resultsDrawn = '', resultsNeedCare = null;
function renderResults() {
  const photos = currentPhotos();
  // Saving an answer also lands here. Rebuilding unchanged results reloads the
  // thumbnails and makes the questions below them jump while someone is typing.
  const shown = JSON.stringify([session.session_id, photos, session.photos, session.package.image_results, [...cancellingPhotos], modeSelectedByUser, $('#mode').value, slots.map(s => [s.id, s.url])]);
  if (shown === resultsDrawn) return;
  resultsDrawn = shown;
  const target = $('#results'), box = $('#results-box'); target.replaceChildren();
  // Folded once every photo is readable. Progress, retakes and failures open it.
  const needCare = photos.some(p => p.is_analyzing || p.last_error || p.result?.status !== 'ok');
  box.hidden = !photos.length; if (needCare !== resultsNeedCare) box.open = resultsNeedCare = needCare;
  if (!photos.length) { target.append(node('p', '尚未分析照片。', 'muted')); return; }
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
      const hint = node('p', '可更換照片，或切換分析方式後按上方辨識，使用已保存原圖再試。', 'muted'); card.append(hint);
    }
    if (photo.result && !photo.is_analyzing) {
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
  $('#general').hidden = true; $('#session-summary').hidden = false; $('#new-session').hidden = false; $('#workflow').hidden = adviceUI.visible();
  $('#session-label').textContent = `已確認：${session.species === 'dog' ? '狗' : '貓'}。本次資料會配對到同一個檢查 ID。`;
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
  for(const selector of ['#intake-back','#intake-progress','#photo-back','#start-general','#summary-back'])$(selector).hidden=true;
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
const adviceUI = createHealthAdviceUI({ beforeSubmit:()=>intake.ready(), api, notice, getSession:()=>session, getPhotoBusy:()=>currentPhotos().some(p=>p.is_analyzing), refreshSession, showPhotos:()=>intake.openStep(2,'#photo-panel'), showUnanswered:()=>intake.openStep(4,'#follow-panel'), onChange:updatePhotoControls, getLabel:()=>config?.health_advice_label || '健康建議服務' });
const intake=intakeUI({get:()=>session,api,apply:applySession,notice,photos:currentPhotos,advising:()=>adviceUI.visible()});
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
    if(saved&&!session&&e.code==='session_not_found'){
      localStorage.removeItem('ai-pet-session');
      intake.picker(saved);
      notice('這筆檢查無法在這裡繼續，請按「同一隻 · 新檢查」，或在下方選物種重新開始。');
      return;
    }
    notice('未能恢復檢查，已保留本機紀錄。'+e.message,true);
  }
}
await boot();
