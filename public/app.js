const $ = s => document.querySelector(s);
const node = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
let session, config, busy = false;
const slots = [];
const findingLabels = { observed: '有觀察到', not_observed: '可判讀範圍未見', unknown: '無法判讀' };
const regionLabels = { tip: '舌尖', body: '舌體中段', root: '舌根', unknown: '位置不確定' };
const statuses = { ok: '可判讀', retake_required: '需要重拍', unable_to_assess: '無法判讀', processing_failed: '處理失敗' };
function notice(text, error = false) { $('#notice').textContent = text; $('#notice').className = `notice${error ? ' error' : ''}`; }
async function api(path, options) { const r = await fetch(path, options); let d; try { d = await r.json(); } catch { throw new Error('服務回應無法解析。'); } if (!r.ok) throw new Error(`${d.error?.message || '暫時無法處理。'}${d.error?.request_id ? `（${d.error.request_id.slice(0, 8)}）` : ''}`); return d; }
function asJson(x) { return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(x) }; }
async function action(fn) { if (busy) return; busy = true; document.querySelectorAll('button,input,select,textarea').forEach(x => x.disabled = true); try { await fn(); } catch (e) { notice(e.message, true); } finally { busy = false; document.querySelectorAll('button,input,select,textarea').forEach(x => x.disabled = false); if (!config?.live_available) $('#mode option[value=live]').disabled = true; } }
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
  preview.addEventListener('click', () => { if (slot.ready && slot.file) openPhoto({ title: body === 'eye' ? (slot.view.value === 'left' ? '待上傳的寵物左眼照片' : slot.view.value === 'right' ? '待上傳的寵物右眼照片' : '待上傳的眼睛照片') : '待上傳的舌像照片', file: slot.file }); });
  input.addEventListener('change', async () => {
    if (slot.url) URL.revokeObjectURL(slot.url); slot.file = null; slot.id = null; slot.ready = false; preview.replaceChildren(node('span', '尚未選擇照片'));
    const f = input.files[0]; if (!f) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type) || f.size > 10 * 1024 * 1024) { input.value = ''; notice('請選擇 10 MB 內的 JPG、PNG 或 WebP。', true); return; }
    const url = URL.createObjectURL(f); slot.url = url; const img = node('img'); img.alt = '待送出的照片預覽'; img.src = url;
    try { await img.decode(); if (slot.url !== url) return; slot.file = f; slot.id = crypto.randomUUID(); slot.ready = true; preview.replaceChildren(img); preview.title = '點擊放大檢視'; notice('照片已預覽。眼睛照片請選擇寵物自己的左右眼。'); } catch { if (slot.url === url) { notice('照片無法開啟，請換一張。', true); input.value = ''; } }
  });
  parent.append(root);
}
makeSlot($('#eye-slots'), 'eye', 0); makeSlot($('#eye-slots'), 'eye', 1); makeSlot($('#tongue-slot'), 'tongue', 0);
function modeHint() { const live = $('#mode').value === 'live'; $('#mode-hint').textContent = live ? '真實分析：按下分析後，照片會傳送到 Google Gemini。' : '示範模式不判讀你的照片；觀察是固定測試資料，用來驗證流程。'; for (const s of slots) s.demoLabel.hidden = live; }
$('#mode').addEventListener('change', modeHint);
async function upload(body, one = null) {
  const selected = one ? [one] : slots.filter(s => s.body === body);
  if (selected.some(s => !s.ready)) throw new Error('請先選擇並預覽照片。');
  if (body === 'eye') {
    if (selected.some(s => !s.view.value)) throw new Error('請選擇照片屬於寵物左眼或右眼。');
    if (!one && new Set(selected.map(s => s.view.value)).size !== 2) throw new Error('兩張照片必須分別標記左眼與右眼。');
  }
  const metadata = { pet_id: session.pet_id, session_id: session.session_id, species: session.species, body_part: body, images: selected.map(s => ({ image_id: s.id, ...(body === 'eye' ? { view: s.view.value } : {}) })) };
  const form = new FormData(); form.set('metadata', JSON.stringify(metadata)); form.set('mode', $('#mode').value);
  for (const s of selected) { form.set(`image:${s.id}`, s.file); form.set(`scenario:${s.id}`, s.scenario.value); }
  notice($('#mode').value === 'live' ? '正在分析照片，可能需要一至兩分鐘…' : '正在產生示範結果…');
  session = await api(`/api/sessions/${session.session_id}/images`, { method: 'POST', body: form }); render(); notice('結果已保存；可補充回答，或只重新處理有問題的照片。');
}
$('#analyze-eye').addEventListener('click', () => action(() => upload('eye'))); $('#analyze-tongue').addEventListener('click', () => action(() => upload('tongue')));
function renderResults() {
  const target = $('#results'); target.replaceChildren(); if (!session.package.image_results.length) { target.append(node('p', '尚未分析照片。', 'muted')); return; }
  target.append(node('h3', '目前已保存的分析結果'));
  for (const block of session.package.image_results) for (const image of block.images) {
    const card = node('article', undefined, 'result-card'); const head = node('div', undefined, 'result-head');
    head.append(node('strong', block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像'), node('span', statuses[image.status], `badge${image.status === 'ok' ? '' : ' problem'}`), node('span', image.meta.source === 'mock' ? '固定示範資料' : 'Gemini 分析', `badge${image.meta.source === 'mock' ? ' mock' : ''}`)); card.append(head);
    const photoTitle = block.body_part === 'eye' ? (image.view === 'left' ? '寵物左眼' : '寵物右眼') : '舌像';
    card.append(savedPhotoPreview(session.session_id, image, photoTitle));
    if (image.error) card.append(node('p', image.error.message));
    for (const tip of image.retake_instructions) card.append(node('p', tip));
    if (image.image_quality?.visible_regions) card.append(node('p', `入鏡範圍：${image.image_quality.visible_regions.map(r => regionLabels[r]).join('、') || '無法確認'}`, 'muted'));
    if (image.observations) {
      const wrap = node('div', undefined, 'table-wrap'), table = node('table'), tr = node('tr'); tr.append(node('th', '外觀'), node('th', '觀察'), node('th', '位置')); const thead = node('thead'); thead.append(tr); table.append(thead); const tbody = node('tbody');
      for (const [key, value] of Object.entries(image.observations)) { const finding = typeof value === 'string' ? value : value.finding; const row = node('tr'); row.append(node('td', config.labels[block.body_part][key] || key), node('td', findingLabels[finding], `finding-${finding}`), node('td', typeof value === 'string' ? '—' : value.regions.map(r => regionLabels[r]).join('、') || '—')); tbody.append(row); } table.append(tbody); wrap.append(table); card.append(wrap);
    }
    if (image.status !== 'ok') { const retry = node('button', image.status === 'processing_failed' ? '只重新分析這張' : '只更新這一張', 'secondary'); retry.type = 'button'; retry.addEventListener('click', () => action(async () => { const candidates = slots.filter(s => s.body === block.body_part && (block.body_part === 'tongue' || s.view.value === image.view)); if (candidates.length !== 1 || !candidates[0].ready) throw new Error('請先在上方選取這一側的照片並確認標記，再重試。'); await upload(block.body_part, candidates[0]); })); card.append(retry); }
    target.append(card);
  }
}
function renderQuestion(q, existing = null) {
  const form = node('form', undefined, 'question'), fieldset = node('fieldset'); fieldset.append(node('legend', q.text));
  const group = q.question_instance_id;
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
    session = await api(`/api/sessions/${session.session_id}/answers`, asJson(payload)); render(); notice('回答已保存。');
  }
  for (const [state, label] of [['answered', existing ? '儲存修改' : '儲存回答'], ['unknown', '不確定'], ['skipped', '跳過']]) { const b = node('button', label, state === 'answered' ? '' : 'secondary'); b.type = 'button'; b.addEventListener('click', () => action(async () => { try { await send(state); } catch (e) { error.textContent = e.message; throw e; } })); actions.append(b); }
  form.addEventListener('submit', e => e.preventDefault()); form.append(fieldset, error, actions); return form;
}
function render() {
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
}
$('#general').addEventListener('submit', e => { e.preventDefault(); action(async () => { session = await api('/api/sessions', asJson({ pet_id: $('#pet-id').value.trim(), species: $('#species').value })); render(); notice('已建立本次檢查，可以選取照片。'); }); });
$('#new-session').addEventListener('click', () => { localStorage.removeItem('ai-pet-session'); session = null; $('#workflow').hidden = true; $('#session-summary').hidden = true; $('#general').hidden = false; for (const s of slots) { if (s.url) URL.revokeObjectURL(s.url); s.file = null; s.ready = false; s.id = null; s.url = null; s.input.value = ''; s.preview.replaceChildren(node('span', '尚未選擇照片')); if (s.view) s.view.value = ''; } notice('請確認物種後建立另一次檢查。'); });
$('#research-button').addEventListener('click', () => action(async () => { const data = await api('/api/research-index'); $('#research').textContent = data.content; $('#research').hidden = false; }));
$('#pet-id').value = `pet-${crypto.randomUUID().slice(0, 8)}`;
try { config = await api('/api/config'); if (!config.live_available) $('#mode option[value=live]').disabled = true; modeHint(); const saved = localStorage.getItem('ai-pet-session'); if (saved) { try { session = await api(`/api/sessions/${encodeURIComponent(saved)}`); render(); notice('已恢復本次檢查。可繼續填答或選取照片更新辨識。'); } catch { localStorage.removeItem('ai-pet-session'); notice('先確認物種，即可開始示範流程。'); } } else notice('先確認物種，即可開始示範流程。'); } catch (e) { notice(e.message, true); }
