const $ = s => document.querySelector(s);
const node = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
let session, config;
const localPhotoJobs = new Map();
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
    const running = photos.some(p => p.is_analyzing && p.body_part === slot.body && (p.image_id === slot.id || slot.body === 'tongue' || p.view === slot.view?.value));
    slot.input.disabled = running; slot.scenario.disabled = running;
    if (slot.view) slot.view.disabled = running;
  }
  for (const body of ['eye', 'tongue']) $('#analyze-' + body).disabled = photos.some(p => p.is_analyzing && p.body_part === body);
  $('#new-session').disabled = photos.some(p => p.is_analyzing);
  if (config) $('#mode option[value=live]').disabled = !config.live_available;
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
  let refresh = false;
  const operationErrors = [];
  const outcomes = await Promise.allSettled(waiting.map(async photo => {
    const status = await api(`/api/sessions/${sessionId}/images/${photo.image_id}/analysis-status`);
    if (status.session_id !== sessionId || status.image_id !== photo.image_id) throw new Error('照片狀態不符，請重新整理。');
    if (!status.is_analyzing) {
      if (status.last_error) operationErrors.push(status.last_error);
      const local = localPhotoJobs.get(photo.image_id);
      if (local && !local.awaitingHttp) localPhotoJobs.delete(photo.image_id);
      refresh = true;
    } else if (!session.photos?.some(p => p.image_id === photo.image_id)) refresh = true;
  }));
  if (session?.session_id !== sessionId) { photoPolling = false; schedulePhotoPoll(); return; }
  if (outcomes.some(x => x.status === 'rejected')) notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
  let refreshed = false;
  try { if (refresh) { await refreshSession(sessionId); refreshed = true; } }
  catch { notice('連線中斷，尚未確認辨識結果；正在重新確認。', true); }
  if (refreshed && outcomes.every(x => x.status === 'fulfilled') && !currentPhotos().some(p => p.is_analyzing)) notice(operationErrors[0]?.message || '照片辨識結果已保存，可查看結果或繼續填答。', operationErrors.length > 0);
  photoPolling = false; updatePhotoControls(); schedulePhotoPoll();
}
async function photoWork(photos, request) {
  const sessionId = session.session_id;
  for (const photo of photos) {
    if (currentPhotos().some(p => p.is_analyzing && p.body_part === photo.body_part && (photo.body_part === 'tongue' || p.view === photo.view))) throw new Error('這張照片正在辨識，請稍候。');
  }
  for (const photo of photos) localPhotoJobs.set(photo.image_id, { ...photo, session_id: sessionId, awaitingHttp: true });
  renderResults(); updatePhotoControls(); schedulePhotoPoll();
  notice('正在辨識照片，最多等待 60 秒；期間仍可填答問卷。');
  let failed = null, uncertain = false;
  try { await request(); }
  catch (error) { failed = error; uncertain = !error.status; }
  finally {
    for (const photo of photos) {
      if (uncertain) { const pending = localPhotoJobs.get(photo.image_id); if (pending) pending.awaitingHttp = false; }
      else localPhotoJobs.delete(photo.image_id);
    }
    try { await refreshSession(sessionId); } catch { uncertain = true; for (const photo of photos) localPhotoJobs.set(photo.image_id, { ...photo, session_id: sessionId, awaitingHttp: false }); }
    updatePhotoControls(); schedulePhotoPoll();
  }
  if (session?.session_id !== sessionId) return;
  if (uncertain) notice('連線中斷，尚未確認辨識結果；正在重新確認。', true);
  else if (failed) notice(failed.message, true);
  else notice('照片辨識結果已保存，可查看結果或繼續填答。');
  return !failed && !uncertain;
}
async function retryPhoto(photo) {
  await photoWork([photo], () => api(`/api/sessions/${session.session_id}/images/${photo.image_id}/analyze`, { method: 'POST' }));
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
  const input = node('input'); input.type = 'file'; input.accept = 'image/jpeg,image/png,image/webp'; input.setAttribute('aria-label', body === 'eye' ? `眼睛照片 ${i + 1}` : '舌像照片'); root.append(input);
  let view;
  if (body === 'eye') { const label = node('label', '這張是寵物的'); view = node('select'); view.setAttribute('aria-label', `照片 ${i + 1} 的左右眼`); for (const [value, text] of [['', '請選左眼或右眼'], ['left', '左眼'], ['right', '右眼']]) { const o = node('option', text); o.value = value; view.append(o); } label.append(view); root.append(label); }
  const demoLabel = node('label', '示範情境', 'demo-control'); const scenario = node('select'); scenario.setAttribute('aria-label', `${body === 'eye' ? `眼睛照片 ${i + 1}` : '舌像'}示範情境`);
  for (const [value, text] of [['success', '示範：可用觀察'], ['retake', '示範：需要重拍'], ['unknown', '示範：全部無法判讀'], ['failure', '示範：分析逾時']]) { const o = node('option', text); o.value = value; scenario.append(o); } demoLabel.append(scenario); root.append(demoLabel);
  const slot = { body, input, view, scenario, demoLabel, preview, file: null, id: null, url: null, ready: false }; slots.push(slot);
  preview.addEventListener('click', () => { const title = body === 'eye' ? (slot.view.value === 'left' ? '寵物左眼照片' : slot.view.value === 'right' ? '寵物右眼照片' : '眼睛照片') : '舌像照片'; if (slot.ready && slot.file) openPhoto({ title, file: slot.file }); else if (slot.savedImageId) openPhoto({ title, url: originalPhotoUrl(session.session_id, slot.savedImageId) }); });
  input.addEventListener('change', async () => {
    if (slot.url) URL.revokeObjectURL(slot.url); slot.file = null; slot.id = null; slot.ready = false; preview.replaceChildren(node('span', '尚未選擇照片'));
    const f = input.files[0]; if (!f) { slot.savedImageId = null; restoreSavedPreviews(); return; }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type) || f.size > 10 * 1024 * 1024) { input.value = ''; notice('請選擇 10 MB 內的 JPG、PNG 或 WebP。', true); return; }
    const url = URL.createObjectURL(f); slot.url = url; const img = node('img'); img.alt = '待送出的照片預覽'; img.src = url;
    try { await img.decode(); if (slot.url !== url) return; slot.file = f; slot.id = crypto.randomUUID(); slot.ready = true; preview.replaceChildren(img); preview.title = '點擊放大檢視'; notice('照片已預覽。眼睛照片請選擇寵物自己的左右眼。'); } catch { if (slot.url === url) { notice('照片無法開啟，請換一張。', true); input.value = ''; } }
  });
  if (view) view.addEventListener('change', updatePhotoControls);
  parent.append(root);
}
makeSlot($('#eye-slots'), 'eye', 0); makeSlot($('#eye-slots'), 'eye', 1); makeSlot($('#tongue-slot'), 'tongue', 0);
function restoreSavedPreviews() {
  const photos = session?.photos ?? [];
  const eyeSlots = slots.filter(x => x.body === 'eye');
  for (const slot of slots) {
    const completed = photos.find(p => p.image_id === slot.id && !p.is_analyzing && p.result);
    if (slot.file && completed) { if (slot.url) URL.revokeObjectURL(slot.url); slot.url = null; slot.file = null; slot.ready = false; slot.input.value = ''; slot.savedImageId = null; }
    if (slot.file) continue;
    const expectedView = slot.body === 'eye' ? (slot.view.value || (eyeSlots.indexOf(slot) === 0 ? 'left' : 'right')) : null;
    const photo = photos.find(x => x.body_part === slot.body && (slot.body === 'tongue' || x.view === expectedView));
    if (!photo || slot.savedImageId === photo.image_id) continue;
    slot.savedImageId = photo.image_id; slot.id = photo.image_id;
    if (slot.view) slot.view.value = photo.view;
    const thumbnail = node('img'); thumbnail.alt = slot.body === 'eye' ? '已保存的眼睛照片' : '已保存的舌像照片'; thumbnail.src = originalPhotoUrl(session.session_id, photo.image_id);
    thumbnail.addEventListener('error', () => { if (!slot.file && slot.savedImageId === photo.image_id) slot.preview.replaceChildren(node('span', '原圖無法預覽，點擊查看原因')); });
    slot.preview.replaceChildren(thumbnail); slot.preview.title = '點擊檢視保存原圖';
  }
}
function modeHint() { const live = $('#mode').value === 'live'; $('#mode-hint').textContent = live ? '真實分析：按下分析後，照片會傳送到 Google Gemini。' : '示範模式不判讀你的照片；觀察是固定測試資料，用來驗證流程。'; for (const s of slots) s.demoLabel.hidden = live; }
$('#mode').addEventListener('change', modeHint);
async function upload(body, one = null) {
  const selected = one ? [one] : slots.filter(s => s.body === body && s.file && s.ready);
  if (!selected.length || selected.some(s => !s.ready || !s.file)) throw new Error('請先選擇並預覽要更新的照片。');
  if (body === 'eye') {
    if (selected.some(s => !s.view.value)) throw new Error('請選擇照片屬於寵物左眼或右眼。');
    if (new Set(selected.map(s => s.view.value)).size !== selected.length) throw new Error('左右眼標記不可重複。');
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
$('#analyze-eye').addEventListener('click', () => action(() => upload('eye'))); $('#analyze-tongue').addEventListener('click', () => action(() => upload('tongue')));
function renderResults() {
  const target = $('#results'); target.replaceChildren(); const photos = currentPhotos(); if (!photos.length) { target.append(node('p', '尚未分析照片。', 'muted')); return; }
  target.append(node('h3', '目前已保存的分析結果'));
  for (const photo of photos) {
    const block = { body_part: photo.body_part };
    const previous = session.package.image_results.find(x => x.body_part === photo.body_part)?.images.find(x => photo.body_part === 'tongue' || x.view === photo.view);
    const image = photo.result || previous || { image_id: photo.image_id, view: photo.view, meta: { source: photo.mode === 'live' ? 'gemini' : 'mock' }, status: null, retake_instructions: [], observations: null };
    const card = node('article', undefined, 'result-card'); const head = node('div', undefined, 'result-head');
    head.append(node('strong', block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像'), node('span', photo.is_analyzing ? '正在辨識…' : statuses[image.status] || '尚未完成辨識', `badge${image.status === 'ok' ? '' : ' problem'}`), node('span', image.meta.source === 'mock' ? '固定示範資料' : 'Gemini 分析', `badge${image.meta.source === 'mock' ? ' mock' : ''}`)); card.append(head);
    const photoTitle = block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像';
    card.append(savedPhotoPreview(session.session_id, photo, photoTitle));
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
      const retry = node('button', photo.is_analyzing ? '正在辨識…' : '重試照片辨識', 'secondary'); retry.type = 'button'; retry.dataset.retryImage = photo.image_id; retry.disabled = photo.is_analyzing;
      retry.addEventListener('click', () => action(() => retryPhoto(photo))); card.append(retry);
    } else if (image.status !== 'ok') {
      const hint = node('p', '請在上方選擇新照片後更新；已保存的另一張照片會保留。', 'muted'); card.append(hint);
    }
    target.append(card);
  }
}
function renderQuestion(q, existing = null) {
  const form = node('form', undefined, 'question'), fieldset = node('fieldset'); fieldset.append(node('legend', q.text));
  const group = q.question_instance_id; form.dataset.questionInstance = group;
  if (q.answer_type.endsWith('choice')) for (const option of q.options) { const label = node('label', undefined, 'option'); const input = node('input'); input.type = q.answer_type === 'single_choice' ? 'radio' : 'checkbox'; input.name = group; input.value = option.value; input.checked = existing?.answer_state === 'answered' && (Array.isArray(existing.value) ? existing.value.includes(option.value) : existing.value === option.value); label.append(input, node('span', option.label)); fieldset.append(label); }
  else { const input = node(q.answer_type === 'text' ? 'textarea' : 'input'); input.name = group; if (q.answer_type !== 'text') input.type = q.answer_type; if (existing?.answer_state === 'answered') input.value = existing.value; input.setAttribute('aria-label', q.text); if (q.answer_type === 'number') input.step = 'any'; fieldset.append(input); if (q.unit) fieldset.append(node('span', q.unit)); }
  const error = node('p', '', 'question-error'); error.setAttribute('role', 'alert'); const actions = node('div', undefined, 'question-actions');
  async function send(state) {
    let value = null;
    if (state === 'answered') {
      if (q.answer_type === 'single_choice') value = form.querySelector('input:checked')?.value ?? null;
      else if (q.answer_type === 'multiple_choice') value = [...form.querySelectorAll('input:checked')].map(x => x.value);
      else { const raw = form.elements.namedItem(group).value; value = q.answer_type === 'number' ? (raw.trim() ? Number(raw) : null) : raw; }
    }
    const payload = { pet_id: session.pet_id, session_id: session.session_id, questionnaire_id: 'followup', questionnaire_version: session.pending.questionnaire_version, answers: [{ question_id: q.question_id, question_instance_id: q.question_instance_id, answer_state: state, value }] };
    const sessionId = session.session_id; const next = await api(`/api/sessions/${sessionId}/answers`, asJson(payload)); if (session?.session_id === sessionId) applySession(next, group); notice('回答已保存。');
  }
  for (const [state, label] of [['answered', existing ? '儲存修改' : '儲存回答'], ['unknown', '不確定'], ['skipped', '跳過']]) { const b = node('button', label, state === 'answered' ? '' : 'secondary'); b.type = 'button'; b.addEventListener('click', () => action(async () => { if (form.dataset.saving) return; form.dataset.saving = 'true'; actions.querySelectorAll('button').forEach(x => x.disabled = true); try { await send(state); } catch (e) { error.textContent = e.message; throw e; } finally { delete form.dataset.saving; actions.querySelectorAll('button').forEach(x => x.disabled = false); } })); actions.append(b); }
  form.addEventListener('submit', e => e.preventDefault()); form.append(fieldset, error, actions); return form;
}
function render(discardDraftFor = null) {
  const drafts = new Map([...document.querySelectorAll('form[data-question-instance]')].filter(form => form.dataset.questionInstance !== discardDraftFor).map(form => [form.dataset.questionInstance, [...form.elements].filter(x => x.name).map(x => ({ name: x.name, type: x.type, value: x.value, checked: x.checked }))]));
  $('#general').hidden = true; $('#session-summary').hidden = false; $('#workflow').hidden = false;
  $('#session-label').textContent = `已確認：${session.species === 'dog' ? '狗' : '貓'}。本次資料會配對到同一個檢查 ID。`;
  $('#session-ids').textContent = `pet_id: ${session.pet_id}\nsession_id: ${session.session_id}`;
  localStorage.setItem('ai-pet-session', session.session_id); renderResults();
  const followup = $('#followup'); followup.replaceChildren();
  if (!session.pending.questions.length) followup.append(node('p', '根據目前資料，暫時沒有待追加的問題；不代表資料完整或健康正常。', 'muted'));
  for (const q of session.pending.questions) followup.append(renderQuestion(q));
  const history = $('#history'); history.replaceChildren(); for (const { question, answer } of session.answered) if (question) { history.append(node('p', `已記錄：${answer.answer_state === 'answered' ? (Array.isArray(answer.value) ? answer.value.join('、') : question.options?.find(o => o.value === answer.value)?.label || answer.value) : answer.answer_state === 'unknown' ? '不確定' : '跳過'}`, 'muted'), renderQuestion(question, answer)); }
  if (!session.answered.length) history.append(node('p', '尚無追問回答。', 'muted'));
  const images = session.package.image_results.flatMap(x => x.images); const missing = ['eye', 'tongue'].filter(body => !session.package.image_results.some(x => x.body_part === body));
  $('#package-status').textContent = `已保存 ${images.length} 張照片的分析紀錄、${session.answered.length} 筆追問回答。${missing.length ? `尚未提供：${missing.map(x => x === 'eye' ? '眼睛' : '舌像').join('、')}。` : ''}原始照片不寫入資料包。`;
  $('#download').href = `/api/sessions/${session.session_id}/package`; $('#package-json').textContent = JSON.stringify(session.package, null, 2);
  for (const form of document.querySelectorAll('form[data-question-instance]')) { const draft = drafts.get(form.dataset.questionInstance); if (!draft) continue; for (const input of [...form.elements].filter(x => x.name)) { const previous = draft.find(x => x.name === input.name && x.type === input.type && (!['radio','checkbox'].includes(input.type) || x.value === input.value)); if (previous) { if (['radio','checkbox'].includes(input.type)) input.checked = previous.checked; else input.value = previous.value; } } }
  restoreSavedPreviews(); updatePhotoControls(); schedulePhotoPoll();
}
$('#general').addEventListener('submit', e => { e.preventDefault(); const button = $('#general button'); if (button.disabled) return; button.disabled = true; action(async () => { try { session = await api('/api/sessions', asJson({ pet_id: $('#pet-id').value.trim(), species: $('#species').value })); render(); notice('已建立本次檢查，可以選取照片。'); } finally { button.disabled = false; } }); });
$('#new-session').addEventListener('click', () => { localStorage.removeItem('ai-pet-session'); clearTimeout(photoPollTimer); photoPollTimer = null; localPhotoJobs.clear(); session = null; $('#workflow').hidden = true; $('#session-summary').hidden = true; $('#general').hidden = false; for (const s of slots) { if (s.url) URL.revokeObjectURL(s.url); s.file = null; s.ready = false; s.id = null; s.savedImageId = null; s.url = null; s.input.value = ''; s.preview.replaceChildren(node('span', '尚未選擇照片')); if (s.view) s.view.value = ''; } notice('請確認物種後建立另一次檢查。'); });
$('#research-button').addEventListener('click', () => action(async () => { const data = await api('/api/research-index'); $('#research').textContent = data.content; $('#research').hidden = false; }));
$('#pet-id').value = `pet-${crypto.randomUUID().slice(0, 8)}`;
try { config = await api('/api/config'); if (!config.live_available) $('#mode option[value=live]').disabled = true; modeHint(); const saved = localStorage.getItem('ai-pet-session'); if (saved) { try { session = await api(`/api/sessions/${encodeURIComponent(saved)}`); render(); notice(currentPhotos().some(p => p.is_analyzing) ? '已恢復本次檢查，照片仍在辨識中。' : '已恢復本次檢查。可檢視原圖、重試辨識或繼續填答。'); } catch { localStorage.removeItem('ai-pet-session'); notice('先確認物種，即可開始示範流程。'); } } else notice('先確認物種，即可開始示範流程。'); } catch (e) { notice(e.message, true); }
