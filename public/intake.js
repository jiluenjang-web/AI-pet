// One browser holds several independent sessions. Only acknowledged snapshots
// may seed a new session. Drafts are scoped to one session and question instance.
const $ = (selector) => document.querySelector(selector);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const button = (text, click) => {
  const b = el('button', text, 'secondary');
  b.type = 'button';
  b.onclick = click;
  return b;
};
const prefix = 'pets.v1.';
const keys = (stem) => Object.keys(localStorage).filter((k) => k.startsWith(prefix + stem));
const read = (k) => JSON.parse(localStorage.getItem(k) || 'null');
const write = (k, data) => localStorage.setItem(k, JSON.stringify(data));
const general = (s) =>
  s.package.questionnaire_responses.find((r) => r.questionnaire_id === 'general').answers;
const agePattern = /^(\d+)y(\d+)m:(exact|estimated)$/;
function format(q, a) {
  if (!a || a.answer_state === 'cleared') return '';
  if (a.invalid) return '資料尚未填完整';
  if (a.answer_state !== 'answered') return a.answer_state === 'unknown' ? '不確定' : '跳過';
  if (q.question_id === 'age')
    return a.value.replace(
      agePattern,
      (_, y, m, p) => (p === 'estimated' ? '約 ' : '') + y + ' 歲 ' + m + ' 個月',
    );
  return (
    [a.value]
      .flat()
      .map((v) => q.options?.find((o) => o.value === v)?.label ?? v)
      .join('、') + (q.unit ? ' ' + q.unit : '')
  );
}
// 樣本：先只有「活動、行為與身體狀況」這一頁用新的排法，確認方向後再套到其他頁。
const tidyPage = 4;
export function intakeUI({ get, api, apply, notice, photos }) {
  let id,
    page = 0,
    atPhotos = false,
    timer,
    inFlight,
    problem = '',
    drawn = '',
    prior = {},
    versionKey = '',
    blocked = false;
  const unsaved = new Map();
  const opened = new Set();
  const root = $('#general-demo-questions');
  const key = (kind) => prefix + kind + '.' + id;
  const pending = () =>
    [...new Map([...keys('edit.' + id + '.').map((k) => [k, read(k)]), ...unsaved]).values()].filter(Boolean);
  const editKey = (q) => key('edit') + '.' + q.question_instance_id;
  const questions = (s) => [
    ...s.general_questions.questions,
    ...s.pending.questions,
    ...s.answered.map((x) => x.question).filter(Boolean),
  ];
  function answers(s) {
    const map = new Map(
      s.package.questionnaire_responses.flatMap((r) => r.answers).map((a) => [a.question_instance_id, a]),
    );
    for (const a of pending()) map.set(a.question_instance_id, a);
    return map;
  }
  function status() {
    const count = pending().length;
    $('#save-state').textContent =
      problem ||
      (inFlight
        ? '正在儲存…'
        : count
          ? '本機暫存 · ' + count + ' 題待同步'
          : navigator.onLine
            ? '已儲存'
            : '離線 · 已保留資料');
    $('#retry-save').hidden = !count;
  }
  function enqueue(q, answer_state, value, invalid = false) {
    const k = editKey(q);
    const edited_at = Math.max(
      Date.now(),
      (read(k)?.edited_at || 0) + 1,
      (get().edits[q.question_instance_id] || 0) + 1,
    );
    try {
      unsaved.set(k, {
        question_id: q.question_id,
        question_instance_id: q.question_instance_id,
        answer_state,
        value,
        edited_at,
        invalid,
      });
      write(k, unsaved.get(k));
      unsaved.delete(k);
      problem = '';
      blocked = unsaved.size > 0;
    } catch {
      problem = '本機空間不足，修改未保存。請勿關閉分頁。';
      blocked = true;
      status();
      return;
    }
    clearTimeout(timer);
    timer = setTimeout(flush, q.answer_type === 'single_choice' ? 0 : 950);
    status();
    updateSummary();
  }
  async function send() {
    const s = get();
    if (!s?.layout) return;
    const catalog = questions(s);
    const edits = pending();
    for (const a of edits) {
      if (!catalog.some((q) => q.question_instance_id === a.question_instance_id)) {
        // A different tab may already have uploaded a newer photo. Check
        // the authoritative list before dropping a retired follow-up.
        const latest = await api('/api/sessions/' + s.session_id);
        apply(latest);
        if (questions(latest).some((q) => q.question_instance_id === a.question_instance_id)) continue;
        if (read(editKey(a))?.edited_at === a.edited_at) localStorage.removeItem(editKey(a));
        notice('照片已更換，已移除不再適用的舊追問。');
      }
    }
    for (const type of ['general', 'followup']) {
      const group = type === 'general' ? s.general_questions : s.pending;
      const batch = pending().filter((a) => !a.invalid && a.question_instance_id.startsWith(type + '-'));
      if (!batch.length) continue;
      const body = {
        pet_id: s.pet_id,
        session_id: s.session_id,
        questionnaire_id: type,
        questionnaire_version: group.questionnaire_version,
        answers: batch.map(({ invalid, ...a }) => a),
      };
      const next = await api('/api/sessions/' + s.session_id + '/answers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(10000),
      });
      if (get()?.session_id !== s.session_id) return;
      for (const a of batch) {
        const k = editKey(a);
        if (read(k)?.edited_at === a.edited_at) localStorage.removeItem(k);
      }
      drawn = '';
      apply(next);
    }
    problem = pending().some((a) => a.invalid) ? '請檢查未填完整的年齡或無效數值。' : '';
  }
  async function flush() {
    if (inFlight) return inFlight;
    if (unsaved.size) {
      for (const [k, a] of unsaved) {
        try {
          write(k, a);
          unsaved.delete(k);
        } catch {
          return;
        }
      }
      blocked = false;
    }
    if (!get()?.layout || !pending().length || !navigator.onLine) return;
    clearTimeout(timer);
    inFlight = send()
      .catch((e) => {
        problem = e.status ? e.message : '連線中斷，答案已暫存。恢復連線後自動重試。';
        if (!e.status || e.status >= 500) timer = setTimeout(flush, 5000);
        if (e.status === 400)
          api('/api/sessions/' + id)
            .then((s) => {
              if (s.session_id === get()?.session_id) {
                apply(s);
                if (
                  pending().some(
                    (a) => !questions(s).some((q) => q.question_instance_id === a.question_instance_id),
                  )
                )
                  flush();
              }
            })
            .catch(() => {});
      })
      .finally(() => {
        inFlight = null;
        status();
        if (!problem && pending().some((a) => !a.invalid)) timer = setTimeout(flush, 300);
      });
    status();
    return inFlight;
  }
  function view(s) {
    const map = answers(s);
    return s.layout.map((f, i) => {
      const q = s.general_questions.questions[i];
      return { ...f, q, a: map.get(q.question_instance_id) };
    });
  }
  function updateSummary() {
    const s = get();
    if (!s?.layout) return;
    const fields = view(s);
    const required = fields.filter((f) => f.required);
    const missing = required.filter(
      (f) => !f.a || f.a.invalid || !['answered', 'unknown'].includes(f.a.answer_state),
    );
    $('#general-demo-progress').textContent =
      '第 ' +
      (page + 1) +
      ' / 6 頁 · 已回應 ' +
      (required.length - missing.length) +
      ' / ' +
      required.length +
      ' 題必答';
    $('#intake-progress').value = page + 1;
    const list = $('#missing-fields');
    list.replaceChildren();
    if (missing.length) list.append(el('p', '還有 ' + missing.length + ' 題必須回應，點選可返回該題。'));
    for (const f of missing) list.append(button(f.q.text, () => go(f.page, f.id)));
    const answered = fields.filter((f) => f.a && !f.a.invalid && f.a.answer_state === 'answered').length;
    const count = (t) => fields.filter((f) => f.a?.answer_state === t).length;
    $('#totals').textContent =
      '一般問卷 · 已回答 ' +
      answered +
      ' 題／不確定 ' +
      count('unknown') +
      ' 題／跳過 ' +
      count('skipped') +
      ' 題';
    for (const f of fields.filter((f) => f.parent)) {
      const value = fields.find((x) => x.id === f.parent).a?.value;
      const box = document.getElementById('field-' + f.id);
      if (box)
        box.hidden = !(f.parent_value
          ? value === f.parent_value
          : value === 'yes' ||
            value > 0 ||
            (Array.isArray(value) && !value.includes('none') && value.length));
    }
  }
  function card(q, f, a) {
    const box = el('fieldset', undefined, 'intake-card');
    box.id = 'field-' + f.id;
    box.tabIndex = -1;
    box.append(el('legend', q.text.replace(/（必答.*?）/, '') + (f.required ? ' · 必回應' : ' · 選填')));
    const old = prior[f.id];
    if (f.prefill === 'confirm' && old && !a && old.answer_state === 'answered') {
      const hint = el('div', undefined, 'previous');
      hint.append(
        el('span', '上次（' + prior.date + '） ' + format(q, old)),
        button('確認沿用', () => {
          enqueue(q, 'answered', old.value);
          draw();
        }),
      );
      box.append(hint);
    }
    if (f.hint) box.append(el('small', f.hint));
    const controls = el('div', undefined, 'controls');
    const summary = el('small', format(q, a), 'recorded');
    const save = (value, invalid = false) => {
      const empty = value === null || value === '' || (Array.isArray(value) && !value.length);
      enqueue(q, empty ? 'cleared' : 'answered', empty ? null : value, invalid);
      box.querySelector('.previous')?.remove();
      summary.textContent = invalid ? '請填完整並確認範圍' : empty ? '尚未填寫' : '已填寫';
      for (const child of get().layout.filter((x) => x.parent === f.id)) {
        const field = get().general_questions.questions.find((x) => x.question_id === child.id);
        const target = document.getElementById('field-' + child.id);
        if (target?.hidden) {
          enqueue(field, 'cleared', null);
          target.replaceWith(card(field, child, null));
          updateSummary();
        }
      }
    };
    const value = a?.value;
    if (f.id === 'age') {
      const parts = agePattern.exec(value) || a?.value?.parts || [];
      const input = (label, max, v) => {
        const wrapper = el('label', label),
          n = el('input');
        Object.assign(n, { type: 'number', min: 0, max, step: 1, value: v ?? '', placeholder: '0' });
        wrapper.append(n);
        controls.append(wrapper);
        return n;
      };
      const years = input('歲', 99, parts[1]),
        months = input('個月', 11, parts[2]);
      const precision = el('select');
      precision.setAttribute('aria-label', '年齡來源');
      precision.add(new Option('確定', 'exact'));
      precision.add(new Option('估計', 'estimated'));
      precision.value = parts[3] || 'exact';
      controls.append(precision);
      controls.oninput = () => {
        if (years.value === '' && months.value === '') return save(null);
        const valid = [years, months].every((n) => n.value !== '' && n.validity.valid);
        save(
          valid
            ? Number(years.value) + 'y' + Number(months.value) + 'm:' + precision.value
            : { parts: [null, years.value, months.value, precision.value] },
          !valid,
        );
      };
      box.append(el('small', '未滿一歲請填 0 歲，月數請填 0 至 11。'));
    } else if (q.options) {
      const multi = q.answer_type === 'multiple_choice';
      for (const o of q.options.filter((o) => o.value !== 'unknown')) {
        const label = el('label'),
          n = el('input');
        Object.assign(n, {
          name: q.question_instance_id,
          type: multi ? 'checkbox' : 'radio',
          value: o.value,
          checked: [value].flat().includes(o.value),
        });
        n.onchange = () => {
          if (!multi) return save(n.value);
          const exclusive = (x) => ['none', 'unseen'].includes(x.value);
          if (n.checked)
            for (const other of controls.querySelectorAll('input'))
              if (other !== n && (exclusive(n) || exclusive(other))) other.checked = false;
          save([...controls.querySelectorAll(':checked')].map((x) => x.value));
        };
        label.append(n, el('span', o.label));
        controls.append(label);
      }
    } else {
      const numeric = q.answer_type === 'number',
        n = el(numeric ? 'input' : 'textarea');
      const stepper = numeric && q.constraints.type === 'integer';
      if (stepper)
        Object.assign(n, {
          type: 'number',
          inputMode: 'numeric',
          min: q.constraints.minimum,
          max: q.constraints.maximum,
          step: 1,
        });
      else if (numeric) Object.assign(n, { type: 'number', min: 0.001, step: 'any', placeholder: '公斤' });
      else n.maxLength = 500;
      n.setAttribute('aria-label', q.text);
      n.value = value ?? '';
      n.oninput = () => save(!n.value.trim() ? null : numeric ? Number(n.value) : n.value, !n.validity.valid);
      if (stepper) {
        controls.classList.add('stepper');
        // The first press on an empty box gives 0, so "none" also takes one press.
        const move = (text, label, delta) => {
          const b = button(text, () => {
            const next = n.value === '' ? 0 : Math.round(Number(n.value)) + delta;
            n.value = Math.min(Math.max(next, n.min), n.max);
            n.oninput();
          });
          b.setAttribute('aria-label', label);
          return b;
        };
        controls.append(move('−', '減少', -1), n, move('＋', '增加', 1), el('span', q.unit));
      } else controls.append(n);
    }
    box.append(controls);
    const actions = el('div', undefined, 'intake-actions');
    const choose = (state) => {
      enqueue(q, state, null);
      for (const child of get().layout.filter((x) => x.parent === f.id)) {
        const field = get().general_questions.questions.find((x) => x.question_id === child.id);
        enqueue(field, 'cleared', null);
      }
      draw();
    };
    actions.append(button('不確定', () => choose('unknown')));
    if (!f.required) actions.append(button('跳過', () => choose('skipped')));
    actions.append(
      button('清除', () => choose('cleared')),
      summary,
    );
    box.append(actions);
    return box;
  }
  // 選填題收成一行，只顯示題目和目前的答案；點開才看到選項。
  function row(q, f, a) {
    const line = el('details', undefined, 'intake-row');
    const answered = a && !['cleared', undefined].includes(a.answer_state);
    const head = el('summary');
    head.append(el('span', q.text, 'row-title'), el('span', answered ? format(q, a) : '填寫', answered ? 'row-answer' : 'row-empty'));
    line.open = opened.has(f.id);
    line.ontoggle = () => opened[line.open ? 'add' : 'delete'](f.id);
    line.append(head, choices(q, f, a, (text) => {
      head.lastChild.textContent = text || '填寫';
      head.lastChild.className = text ? 'row-answer' : 'row-empty';
    }));
    return line;
  }
  // 選項排成等寬格線，「不確定」就是其中一個選項；不想答的選填題留空即可，不需要「跳過」。
  function choices(q, f, a, changed = () => {}) {
    const box = el('fieldset', undefined, 'intake-card tidy' + (f.required ? '' : ' in-row'));
    box.id = 'field-' + f.id;
    box.tabIndex = -1;
    box.append(el('legend', q.text));
    if (f.hint) box.append(el('small', f.hint));
    const old = prior[f.id];
    const save = (state, value = null) => {
      enqueue(q, state, value);
      changed(format(q, { answer_state: state, value }));
    };
    if (f.prefill === 'confirm' && old && !a && old.answer_state === 'answered') {
      const hint = el('div', undefined, 'previous');
      hint.append(
        el('span', '上次（' + prior.date + '） ' + format(q, old)),
        button('和上次一樣', () => {
          save('answered', old.value);
          draw();
        }),
      );
      box.append(hint);
    }
    const controls = el('div', undefined, 'controls');
    box.append(controls);
    if (!q.options) {
      const n = el('textarea');
      n.maxLength = 500;
      n.setAttribute('aria-label', q.text);
      n.value = a?.answer_state === 'answered' ? a.value : '';
      n.oninput = () => (n.value.trim() ? save('answered', n.value) : save('cleared'));
      controls.append(n);
      return box;
    }
    const multi = q.answer_type === 'multiple_choice';
    const alone = (n) => ['none', 'unseen', 'unknown'].includes(n.value);
    for (const o of [...q.options.filter((x) => x.value !== 'unknown'), { value: 'unknown', label: '不確定' }]) {
      const label = el('label'),
        n = el('input');
      Object.assign(n, {
        name: q.question_instance_id,
        type: multi ? 'checkbox' : 'radio',
        value: o.value,
        checked: o.value === 'unknown' ? a?.answer_state === 'unknown' : [a?.value].flat().includes(o.value),
      });
      n.onchange = () => {
        if (!multi) return n.value === 'unknown' ? save('unknown') : save('answered', n.value);
        if (n.checked)
          for (const other of controls.querySelectorAll('input'))
            if (other !== n && (alone(n) || alone(other))) other.checked = false;
        const picked = [...controls.querySelectorAll(':checked')].map((x) => x.value);
        if (!picked.length) save('cleared');
        else if (picked[0] === 'unknown') save('unknown');
        else save('answered', picked);
      };
      label.append(n, el('span', o.label));
      controls.append(label);
    }
    if (!f.required && !multi && a && a.answer_state !== 'cleared') {
      const clear = button('清除答案', () => {
        save('cleared');
        draw();
      });
      clear.className = 'link';
      box.append(clear);
    }
    return box;
  }
  function drawTidy(fields) {
    const must = fields.filter((f) => f.required),
      more = fields.filter((f) => !f.required);
    root.append(el('h3', '必答（' + must.length + ' 題）', 'group-title'), ...must.map((f) => choices(f.q, f, f.a)));
    root.append(el('h3', '選填，有注意到再填（' + more.length + ' 題）', 'group-title'), ...more.map((f) => row(f.q, f, f.a)));
  }
  function draw() {
    const s = get();
    if (!s?.layout) return;
    const fields = view(s).filter((f) => f.page === page);
    $('#general-demo-title').textContent = fields[0].title;
    $('#intake-back').hidden = page === 0;
    $('#general-continue').textContent = page === 0 ? '前往拍照' : page === 5 ? '查看補充問卷' : '下一頁';
    root.replaceChildren();
    if (page === tidyPage) drawTidy(fields);
    else for (const f of fields) {
      if (f.id === 'species')
        root.append(el('p', '物種 · ' + (s.species === 'dog' ? '狗' : '貓') + '（建立檢查時已確認）'));
      else root.append(card(f.q, f, f.a));
    }
    const map = answers(s);
    const follow = $('#followup');
    follow.replaceChildren();
    $('#answer-history').hidden = true;
    const followups = [...s.answered.map((a) => a.question), ...s.pending.questions]
      .filter(Boolean)
      .sort((a, b) => a.question_instance_id.localeCompare(b.question_instance_id));
    for (const q of followups)
      follow.append(card(q, { id: q.question_instance_id }, map.get(q.question_instance_id)));
    if (!followups.length) follow.append(el('p', '目前沒有補充題目，影像結果更新後會自動調整。'));
    drawn = JSON.stringify([s.session_version, s.edits]);
    updateSummary();
    status();
  }
  function setPhotos(shown) {
    atPhotos = shown;
    write(key('at-photos'), shown);
  }
  function openPhotos() {
    setPhotos(true);
    visibility();
    $('#general-demo').hidden = true;
    $('#photo-panel').scrollIntoView({ block: 'start' });
    flush();
  }
  function go(n, target) {
    page = n;
    setPhotos(false);
    write(key('page'), page);
    draw();
    visibility();
    const focus = target ? document.getElementById('field-' + target) : $('#general-demo');
    focus.scrollIntoView({ block: 'start' });
    if (target) focus.focus({ preventScroll: true });
    flush();
  }
  function visibility() {
    const s = get();
    if (!s?.layout) return;
    $('#new-session').disabled ||= blocked;
    const busy = photos().some((p) => p.is_analyzing);
    const all = photos(),
      bad = all.filter((p) => !p.is_analyzing && p.result && p.result.status !== 'ok').length;
    const form = $('#general-demo');
    if (form.parentNode !== $('#workflow')) $('#workflow').prepend(form);
    $('#photo-panel').hidden = !atPhotos;
    if (atPhotos) form.hidden = true;
    else if ($('#health-advice-view').hidden) form.hidden = false;
    $('#photo-back').hidden = page > 0;
    $('#start-general').textContent = page > 0 ? '回到問卷' : all.length ? '下一頁' : '先填問卷';
    const link = $('#photo-link');
    link.hidden = page === 0;
    link.textContent = busy ? '照片辨識中' : bad ? '有 ' + bad + ' 張照片要處理' : all.length ? '查看照片（' + all.length + ' 張）' : '去拍照';
    $('#follow-panel').hidden = page !== 5 || busy || atPhotos;
    $('#submit-panel').hidden = page !== 5 || atPhotos;
    document.body.classList.toggle('tidy-page', (atPhotos || page === tidyPage) && $('#health-advice-view').hidden);
  }
  $('#intake-back').onclick = () => {
    if (page > 1) return go(page - 1);
    page = 0;
    write(key('page'), page);
    draw();
    openPhotos();
  };
  $('#photo-back').onclick = () => go(0);
  $('#photo-link').onclick = openPhotos;
  $('#general-continue').onclick = () => {
    if (!get()?.layout) return;
    if (page === 0) openPhotos();
    else if (page < 5) go(page + 1);
    else {
      flush();
      $('#submit-panel').previousElementSibling.hidden
        ? $('#submit-panel').scrollIntoView()
        : $('#follow-panel').scrollIntoView();
    }
  };
  $('#start-general').onclick = () => go(Math.max(1, page));
  $('#retry-save').onclick = flush;
  function sessionView(s) {
    if (!s.layout) return;
    if (s.session_id !== id) {
      id = s.session_id;
      page = read(key('page')) || 0;
      atPhotos = Boolean(read(key('at-photos')));
      opened.clear();
      prior = read(key('prior')) || {};
      drawn = '';
      problem = '';
      write(key('record'), { id, pet: s.pet_id, species: s.species, created: s.created_at });
      if (!read(key('initialized'))) {
        for (const f of view(s))
          if (!f.a && f.prefill === 'auto' && prior[f.id]?.answer_state === 'answered')
            enqueue(f.q, 'answered', prior[f.id].value);
        write(key('initialized'), true);
      }
      if (pending().length) setTimeout(flush, 50);
    }
    if ($('#versions-toggle').open && versionKey !== s.health_advice_request_id) {
      versionKey = s.health_advice_request_id;
      history(s).catch((e) => notice(e.message, true));
    }
    const name = general(s).find((x) => x.question_id === 'pet_name')?.value;
    if (read(key('record'))?.name !== name) write(key('record'), { ...read(key('record')), name });
    if (JSON.stringify([s.session_version, s.edits]) !== drawn) {
      const active = document.activeElement;
      const field = active?.closest('.intake-card');
      const index = field ? [...field.querySelectorAll('input,textarea,select,button')].indexOf(active) : -1;
      const selection = active?.selectionStart;
      draw();
      if (field && index >= 0) {
        const n = document.getElementById(field.id)?.querySelectorAll('input,textarea,select,button')[index];
        n?.focus({ preventScroll: true });
        if (n && selection != null && n.setSelectionRange) n.setSelectionRange(selection, selection);
      }
    }
    visibility();
  }
  function records() {
    return keys('record.')
      .map(read)
      .filter(Boolean)
      .sort((a, b) => b.created.localeCompare(a.created));
  }
  function picker() {
    const pets = $('#pets');
    pets.replaceChildren();
    const seen = new Set();
    for (const record of records()) {
      const name = (record.name || record.pet) + ' · ' + (record.species === 'dog' ? '狗' : '貓');
      const row = el('div', undefined, 'pet-row');
      row.append(
        el('strong', name),
        el('small', new Date(record.created).toLocaleString()),
        button('繼續檢查', () => {
          localStorage.setItem('ai-pet-session', record.id);
          location.reload();
        }),
      );
      if (!seen.has(record.pet)) {
        seen.add(record.pet);
        row.append(
          button('同一隻 · 新檢查', () => {
            $('#pet-id').value = record.pet;
            $('#species').value = record.species;
            $('#general').requestSubmit();
          }),
        );
      }
      pets.append(row);
    }
    $('#clear-browser').hidden = !seen.size;
  }
  $('#clear-browser').onclick = () => {
    if (keys('edit.').length) return notice('還有未同步的修改，請先回到原檢查同步。', true);
    if (!confirm('清除此瀏覽器中的寵物、草稿與歷史連結？伺服器紀錄會保留。')) return;
    for (const k of [...keys(''), 'ai-pet-session', 'ai-pet-health-advice-intent'])
      localStorage.removeItem(k);
    location.reload();
  };
  async function history(s) {
    const rows = await api('/api/sessions/' + s.session_id + '/history');
    const target = $('#versions');
    target.replaceChildren();
    if (!rows.length) target.append(el('p', '這次檢查尚未正式送出。'));
    for (const [i, row] of rows.entries()) {
      const d = el('details'),
        data = row.package.questionnaire_responses[0];
      const status = {
        completed: '完成',
        failed: '失敗',
        processing: '處理中',
        cancelled: '已取消',
        cancelling: '取消中',
      };
      d.append(
        el(
          'summary',
          '第 ' +
            (rows.length - i) +
            ' 版 · ' +
            new Date(row.created_at).toLocaleString() +
            ' · ' +
            status[row.status],
        ),
        el(
          'p',
          row.report || (row.status === 'completed' ? '下游只回報完成，未附文字報告。' : '此版本尚無報告。'),
        ),
      );
      if (row.status === 'completed') {
        const link = el('a', '查看體質調養報告', 'button');
        link.href = '/report.html?id=' + encodeURIComponent(row.health_advice_request_id);
        link.target = '_blank';
        link.rel = 'noopener';
        d.querySelector('summary').after(link);
      }
      for (const a of data.answers) {
        const q = [...s.general_questions.questions, ...s.retired_questions].find(
          (x) => x.question_id === a.question_id,
        );
        if (q) d.append(el('p', q.text + ' · ' + format(q, a)));
      }
      d.append(el('pre', JSON.stringify(row.package, null, 2)));
      target.append(d);
    }
    return rows;
  }
  $('#versions-toggle').ontoggle = () => {
    if ($('#versions-toggle').open && get()) history(get()).catch((e) => notice(e.message, true));
  };
  async function prepare(pet, species) {
    const previous = records().filter((r) => r.pet === pet);
    if (previous.some((r) => r.species !== species)) throw Error('此寵物的物種不同，請更換寵物 ID。');
    let latest = null;
    for (const r of previous) {
      const rows = await api('/api/sessions/' + r.id + '/history').catch((e) => {
        if (e.status === 404) return [];
        throw e;
      });
      if (rows.length && (!latest || rows[0].created_at > latest.created_at)) latest = rows[0];
    }
    const s = await api('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pet_id: pet, species, intake_version: 'general-intake-v1' }),
    });
    if (latest && latest.package.pet_id === pet) {
      const allowed = new Set(s.layout.filter((f) => f.prefill !== 'none').map((f) => f.id));
      const answers = latest.package.questionnaire_responses[0].answers.filter(
        (a) => allowed.has(a.question_id) && a.answer_state === 'answered',
      );
      write(prefix + 'prior.' + s.session_id, {
        date: new Date(latest.created_at).toLocaleDateString(),
        ...Object.fromEntries(answers.map((a) => [a.question_id, a])),
      });
    }
    return s;
  }
  async function ready() {
    if (!get()?.layout) return true;
    if (!navigator.onLine) {
      notice('請恢復連線後再正式送出。', true);
      return false;
    }
    await flush();
    if (blocked || pending().length) {
      const invalid = pending().find((a) => a.invalid);
      if (invalid) {
        const field = get().layout.find((f) => f.id === invalid.question_id);
        if (field) go(field.page, field.id);
      }
      notice(problem || '尚有待同步的答案，請稍後重試。', true);
      return false;
    }
    if (get().missing.length) {
      $('#missing-fields').scrollIntoView();
      notice('請先完成必回應題目。', true);
      return false;
    }
    return true;
  }
  window.addEventListener('online', () => {
    if (get()) {
      status();
      flush();
    } else if (localStorage.getItem('ai-pet-session')) location.reload();
  });
  window.addEventListener('offline', status);
  window.addEventListener('beforeunload', (e) => {
    if (unsaved.size) {
      e.preventDefault();
      e.returnValue = true;
    }
  });
  window.addEventListener('storage', (e) => {
    if (e.key === key('record') && !e.newValue) {
      location.reload();
      return;
    }
    if (id && e.key?.startsWith(key('edit') + '.') && !e.newValue)
      api('/api/sessions/' + id)
        .then((s) => {
          if (s.session_id === get()?.session_id) apply(s);
        })
        .catch(() => {});
  });
  picker();
  return { atPhotos: () => atPhotos, sessionView, visibility, ready, prepare, flush, history };
}
