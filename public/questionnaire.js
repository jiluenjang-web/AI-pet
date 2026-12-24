const node = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
export function createQuestionForm({ question: q, answer: existing = null, onSave, onSavingChange = () => {}, onError = () => {} }) {
  const form = node('form', undefined, 'question'), fieldset = node('fieldset'); fieldset.append(node('legend', q.text));
  const group = q.question_instance_id; form.dataset.questionInstance = group;
  for (const event of ['input','change']) form.addEventListener(event,()=>{form.dataset.dirty='true';});
  if (q.answer_type.endsWith('choice')) for (const option of q.options) { const label = node('label', undefined, 'option'); const input = node('input'); input.type = q.answer_type === 'single_choice' ? 'radio' : 'checkbox'; input.name = group; input.value = option.value; input.checked = existing?.answer_state === 'answered' && (Array.isArray(existing.value) ? existing.value.includes(option.value) : existing.value === option.value); label.append(input, node('span', option.label)); fieldset.append(label); }
  else { const input = node(q.answer_type === 'text' ? 'textarea' : 'input'); input.name = group; if (q.answer_type !== 'text') input.type = q.answer_type; if (existing?.answer_state === 'answered') input.value = existing.value; input.setAttribute('aria-label', q.text); if (q.answer_type === 'number') input.step = 'any'; fieldset.append(input); if (q.constraints) {
      for (const [key, attr] of Object.entries({ minimum: 'min', maximum: 'max', minLength: 'minLength', maxLength: 'maxLength' })) if (q.constraints[key] !== undefined) input[attr] = q.constraints[key];
    }
    if (q.unit) fieldset.append(node('span', q.unit)); }
  const error = node('p', '', 'question-error'); error.setAttribute('role', 'alert'); const actions = node('div', undefined, 'question-actions');
  async function send(state) {
    let value = null;
    if (state === 'answered') {
      if (q.answer_type === 'single_choice') value = form.querySelector('input:checked')?.value ?? null;
      else if (q.answer_type === 'multiple_choice') value = [...form.querySelectorAll('input:checked')].map(x => x.value);
      else { const raw = form.elements.namedItem(group).value; value = q.answer_type === 'number' ? (raw.trim() ? Number(raw) : null) : raw; }
    }
    await onSave({ question: q, answer_state: state, value });
  }
  for (const [state, label] of [['answered', existing ? '儲存修改' : '儲存回答'], ['unknown', '不確定'], ['skipped', '跳過']]) { const b = node('button', label, state === 'answered' ? '' : 'secondary'); b.type = 'button'; b.addEventListener('click', async () => {
      if (form.dataset.saving) return;
      form.dataset.saving = 'true'; error.textContent = ''; actions.querySelectorAll('button').forEach(x => x.disabled = true); onSavingChange(true);
      try { await send(state); }
      catch (e) { error.textContent = e.message; onError(e); }
      finally { delete form.dataset.saving; actions.querySelectorAll('button').forEach(x => x.disabled = false); onSavingChange(false); }
    }); actions.append(b); }
  form.addEventListener('submit', e => e.preventDefault()); form.append(fieldset, error, actions); return form;
}
