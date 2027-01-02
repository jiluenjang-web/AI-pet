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
  if (a.invalid) return '';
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
export const shortLabel = (q) => q.text.replace(/（必答.*?）/, '');
// Also catches answers and drafts saved before the question had this limit.
export const outOfRange = (q, a) =>
  q?.answer_type === 'number' &&
  a?.answer_state === 'answered' &&
  typeof a.value === 'number' &&
  (a.value < q.constraints?.minimum || a.value > q.constraints?.maximum);
// What is wrong with a draft that cannot be sent yet, in words that say how to fix it.
export function invalidReason(q, a) {
  if (q.question_id === 'age') {
    const [, years, months] = a.value?.parts ?? [];
    const whole = (v, max) => /^\d+$/.test(v) && Number(v) <= max;
    if (years && !whole(years, 99)) return '歲數請填 0 至 99 的整數。';
    if (months && !whole(months, 11)) return '月數請填 0 至 11 的整數。';
    if (years && !months) return '還缺月數，剛好滿歲請填 0。';
    if (months && !years) return '還缺歲數，未滿一歲請填 0。';
    return '歲數和月數都要填數字。';
  }
  if (q.answer_type === 'date') return '請填完整的年、月、日，範圍是 1990 年到今天。';
  const c = q.constraints;
  if (q.question_id === 'weight_kg' && a.value > c.maximum)
    return (
      '體重 ' + a.value + ' 公斤超過上限，這裡最多可填 ' + c.maximum +
      ' 公斤。請確認單位是公斤，例如 4500 公克要填 4.5。'
    );
  return c?.type === 'integer'
    ? '請填 ' + c.minimum + ' 至 ' + c.maximum + ' 的整數。'
    : '請填大於 0 的數字。';
}
// What a card shows. A card whose face is unchanged keeps its DOM node on redraw.
const face = (q, f, a) =>
  JSON.stringify([q, f, a ? [a.answer_state, a.value ?? null, Boolean(a.invalid)] : null]);
// Replacing one of these while it has focus ends IME composition, closes an
// open menu and loses the caret.
const editing = (n) =>
  Boolean(n?.matches('textarea, select, input:not([type=radio]):not([type=checkbox])'));
// Put nodes in order without moving the ones already in place: moving a node blurs it.
function arrange(parent, nodes) {
  for (const n of [...parent.children]) if (!nodes.includes(n)) n.remove();
  nodes.forEach((n, i) => {
    if (parent.children[i] !== n) parent.insertBefore(n, parent.children[i] ?? null);
  });
}
export function intakeUI({ get, api, apply, notice, photos, advising }) {
  let id,
    step = 1, // 1 basics, 2 photos, 3 questionnaire, 4 extra answers, 5 summary
    page = 0, // last questionnaire page opened; kept while looking at the photos
    wasAdvising = false,
    timer,
    inFlight,
    problem = '',
    drawn = '',
    stale = false,
    prior = {},
    versionKey = '',
    blocked = false;
  const unsaved = new Map();
  const late = new Set(); // photo questions listed on step 4 during this visit
  const opened = new Set(); // menus left open, so that a redrawn card does not fold them
  const root = $('#general-demo-questions');
  const lastPage = 5;
  const shownPage = () => (step === 1 ? 0 : Math.max(1, page));
  const unanswered = (a) => !a || a.answer_state === 'cleared';
  const key = (kind) => prefix + kind + '.' + id;
  const checked = (q, a) => (outOfRange(q, a) ? { ...a, invalid: true } : a);
  const pending = () => {
    const s = get();
    const catalog = s?.layout ? questions(s) : [];
    return [...new Map([...keys('edit.' + id + '.').map((k) => [k, read(k)]), ...unsaved]).values()]
      .filter(Boolean)
      .map((a) => checked(catalog.find((q) => q.question_instance_id === a.question_instance_id), a));
  };
  const invalids = () => {
    const s = get();
    if (!s?.layout) return [];
    const drafts = [...answers(s).values()].filter((a) => a.invalid);
    return questions(s).flatMap((q) => {
      const a = drafts.find((x) => x.question_instance_id === q.question_instance_id);
      if (!a) return [];
      const f = s.layout.find((x) => x.id === q.question_id);
      return [
        {
          q,
          label: shortLabel(q),
          reason: invalidReason(q, a),
          page: f?.page ?? 5,
          target: f?.id ?? q.question_instance_id,
        },
      ];
    });
  };
  const invalidText = (list) =>
    list.length +
    ' 題需要修正：' +
    list
      .slice(0, 2)
      .map((x) => x.label)
      .join('、') +
    (list.length > 2 ? ' 等' : '');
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
    for (const q of questions(s)) {
      const a = map.get(q.question_instance_id);
      if (a) map.set(q.question_instance_id, checked(q, a));
    }
    for (const a of pending()) map.set(a.question_instance_id, a);
    return map;
  }
  function status() {
    const invalid = invalids();
    const count = pending().length;
    $('#save-state').textContent =
      problem ||
      (inFlight
        ? '正在儲存…'
        : invalid.length
          ? invalidText(invalid)
          : count
            ? '本機暫存 · ' + count + ' 題待同步'
            : navigator.onLine
              ? '已儲存'
              : '離線 · 已保留資料');
    $('#save-state').classList.toggle('problem', !problem && !inFlight && invalid.length > 0);
    $('#retry-save').hidden = !pending().some((a) => !a.invalid);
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
    problem = '';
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
      (step === 1 ? '' : '第 ' + shownPage() + ' / ' + lastPage + ' 頁 · ') +
      '已回應 ' +
      (required.length - missing.length) +
      ' / ' +
      required.length +
      ' 題必答';
    $('#intake-progress').hidden = step === 1;
    $('#intake-progress').value = shownPage();
    const list = $('#missing-fields');
    list.replaceChildren();
    const invalid = invalids();
    const unanswered = missing.filter((f) => !invalid.some((x) => x.target === f.id));
    if (unanswered.length)
      list.append(el('p', '還有 ' + unanswered.length + ' 題必須回應，點選可返回該題。'));
    for (const f of unanswered) list.append(button(shortLabel(f.q), () => go(f.page, f.id)));
    const fixes = $('#invalid-fields');
    fixes.replaceChildren();
    fixes.hidden = !invalid.length;
    if (invalid.length) fixes.append(el('p', '有 ' + invalid.length + ' 題需要修正，點選可返回該題。'));
    for (const x of invalid) {
      const b = button('', () => go(x.page, x.target));
      b.append(el('strong', x.label), el('span', x.reason));
      fixes.append(b);
    }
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
    updateFollowups();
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
    box.face = face(q, f, a);
    box.append(el('legend', shortLabel(q) + (f.required ? ' · 必回應' : ' · 選填')));
    const old = prior[f.id];
    if (f.prefill === 'confirm' && old && !a && old.answer_state === 'answered' && !outOfRange(q, old)) {
      const hint = el('div', undefined, 'previous');
      hint.append(
        el('span', '上次（' + prior.date + '） ' + format(q, old)),
        button('確認沿用', () => {
          enqueue(q, 'answered', old.value);
          box.face = null;
          draw();
        }),
      );
      box.append(hint);
    }
    if (f.hint) box.append(el('small', f.hint));
    const controls = el('div', undefined, 'controls');
    const summary = el('small', f.menu ? '' : format(q, a), 'recorded');
    let value = a?.value;
    const error = el('p', undefined, 'field-error');
    const chosen = el('span');
    const showChosen = (v, state) => {
      const labels = [v ?? []].flat().map((x) => q.options.find((o) => o.value === x)?.label ?? x);
      chosen.textContent = labels.length
        ? '已選：' + labels.join('；')
        : state === 'unknown'
          ? '已選：不確定'
          : '請點開選擇（可複選）';
    };
    const flag = (invalid) => {
      error.textContent = invalid ? invalidReason(q, { value }) : '';
      error.hidden = !invalid;
      box.classList.toggle('invalid', invalid);
    };
    const save = (next, invalid = false) => {
      value = next;
      const empty = !invalid && (value === null || value === '' || (Array.isArray(value) && !value.length));
      const answer = { answer_state: empty ? 'cleared' : 'answered', value: empty ? null : value, invalid };
      enqueue(q, answer.answer_state, answer.value, invalid);
      box.face = face(q, f, answer);
      box.querySelector('.previous')?.remove();
      if (f.menu) showChosen(answer.value, answer.answer_state);
      summary.textContent = invalid || f.menu ? '' : empty ? '尚未填寫' : '已填寫';
      flag(invalid);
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
    if (f.id === 'age') {
      const parts = agePattern.exec(value) || a?.value?.parts || [];
      const input = (label, max, v) => {
        const wrapper = el('label', label),
          n = el('input');
        Object.assign(n, { type: 'number', min: 0, max, step: 1, value: v ?? '' });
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
        const fields = [years, months];
        if (fields.every((n) => n.value === '' && !n.validity.badInput)) return save(null);
        const valid = fields.every((n) => n.value !== '' && n.validity.valid);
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
        date = q.answer_type === 'date',
        n = el(numeric || date ? 'input' : 'textarea');
      const stepper = numeric && q.constraints.type === 'integer';
      if (stepper)
        Object.assign(n, {
          type: 'number',
          inputMode: 'numeric',
          min: q.constraints.minimum,
          max: q.constraints.maximum,
          step: 1,
        });
      else if (numeric)
        Object.assign(n, {
          type: 'number',
          min: q.constraints.minimum,
          max: q.constraints.maximum,
          step: 'any',
          placeholder: '公斤',
        });
      else if (date) {
        const now = new Date();
        const today = [now.getFullYear(), now.getMonth() + 1, now.getDate()]
          .map((x) => String(x).padStart(2, '0'))
          .join('-');
        Object.assign(n, { type: 'date', min: q.constraints.formatMinimum, max: today });
      } else n.maxLength = 500;
      n.setAttribute('aria-label', q.text);
      n.value = value ?? '';
      n.oninput = (e) => {
        // Half-composed 注音 or 拼音 is not an answer yet.
        if (e?.isComposing) return;
        save(!n.value.trim() ? null : numeric ? Number(n.value) : n.value, !n.validity.valid);
      };
      n.addEventListener('compositionend', () => n.oninput());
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
    flag(Boolean(a?.invalid));
    if (f.menu) {
      const menu = el('details', undefined, 'menu'),
        head = el('summary');
      head.append(chosen);
      menu.open = opened.has(box.id);
      menu.ontoggle = () => menu.isConnected && opened[menu.open ? 'add' : 'delete'](box.id);
      showChosen(value, a?.answer_state);
      menu.append(head, controls);
      box.append(menu, error);
    } else box.append(controls, error);
    const actions = el('div', undefined, 'intake-actions');
    const choose = (state) => {
      enqueue(q, state, null);
      for (const child of get().layout.filter((x) => x.parent === f.id)) {
        const field = get().general_questions.questions.find((x) => x.question_id === child.id);
        enqueue(field, 'cleared', null);
      }
      box.face = null;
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
  // The card already on screen when it still shows the right thing. One being
  // typed in also stays, and is brought up to date once it loses focus.
  function place(q, f, a) {
    const old = document.getElementById('field-' + f.id);
    if (!old?.face) return card(q, f, a);
    if (old.face !== face(q, f, a)) {
      const active = document.activeElement;
      if (!old.contains(active) || !editing(active)) return card(q, f, a);
      stale = true;
      return old;
    }
    if (!a?.invalid && !f.menu) old.querySelector('.recorded').textContent = format(q, a);
    return old;
  }
  function draw() {
    const s = get();
    if (!s?.layout) return;
    stale = false;
    // The free notes belong to step 4, not to the medical history page.
    const all = view(s);
    const fields = all.filter((f) => f.page === shownPage() && f.id !== 'notes');
    $('#general-demo-title').textContent = fields[0].title;
    $('#intake-back').hidden = step === 1;
    $('#general-continue').textContent = '下一頁';
    arrange(
      root,
      fields.map(({ q, a, ...f }) =>
        f.id === 'species'
          ? el('p', '物種 · ' + (s.species === 'dog' ? '狗' : '貓') + '（建立檢查時已確認）')
          : place(q, f, a),
      ),
    );
    const map = answers(s);
    $('#answer-history').hidden = true;
    const asked = followups(s).map((q) => ({ id: q.question_instance_id, q }));
    // Answering one on step 4 must not make it vanish, so the list only grows.
    if (step === 4) for (const { id } of asked) if (unanswered(map.get(id))) late.add(id);
    const cards = asked.map(({ id, q }) => ({ id, node: place(q, { id }, map.get(id)) }));
    const notes = all.find((f) => f.id === 'notes');
    const extra = cards.filter((x) => step === 4 && late.has(x.id)).map((x) => x.node);
    if (notes) {
      const { q, a, ...f } = notes;
      extra.push(place(q, f, a));
    }
    arrange($('#extra'), extra);
    arrange($('#followup'), cards.filter((x) => !extra.includes(x.node)).map((x) => x.node));
    drawn = JSON.stringify([s.session_version, s.edits]);
    updateSummary();
    status();
  }
  // Follow-ups in photo order: left eye, right eye, tongue.
  function followups(s) {
    const images = s.package.image_results.flatMap((block) =>
      block.images.map((image) => ({ id: image.image_id, body: block.body_part, view: image.view })),
    );
    const rank = (q) => {
      const image = images.find((x) => x.id === q.related_image_ids[0]);
      return image?.body === 'tongue' ? 2 : image?.view === 'right' ? 1 : 0;
    };
    return [...s.answered.map((a) => a.question), ...s.pending.questions]
      .filter(Boolean)
      .sort((a, b) => rank(a) - rank(b) || a.question_id.localeCompare(b.question_id));
  }
  // The photo questions sit right under the photos. A photo being analysed again
  // hides its own questions, because the new result may replace them.
  function updateFollowups() {
    const s = get();
    if (!s?.layout) return;
    const all = photos();
    const busy = all.filter((p) => p.is_analyzing);
    const results = s.package.image_results;
    const map = answers(s);
    let shown = 0,
      left = 0;
    for (const q of followups(s)) {
      const block = results.find((b) => b.images.some((x) => x.image_id === q.related_image_ids[0]));
      const image = block?.images.find((x) => x.image_id === q.related_image_ids[0]);
      const waiting = busy.some(
        (p) => p.body_part === block?.body_part && (p.body_part === 'tongue' || p.view === image.view),
      );
      const box = document.getElementById('field-' + q.question_instance_id);
      if (box) box.hidden = waiting;
      if (waiting) continue;
      shown++;
      const a = map.get(q.question_instance_id);
      if (unanswered(a)) left++;
    }
    const absent = ['eye', 'tongue'].filter((body) => !all.some((p) => p.body_part === body));
    const names = (bodies) => bodies.map((body) => (body === 'eye' ? '眼睛' : '舌頭')).join('和');
    const working = [...new Set(busy.map((p) => p.body_part))];
    const hint = working.length
      ? names(working) + '照片辨識中，完成後這裡會列出相關題目。'
      : !shown && !results.some((b) => b.images.some((x) => x.status === 'ok'))
        ? '照片還沒有可用的結果，請依下方的辨識結果重拍或重試。'
        : absent.length && all.length
          ? (shown ? '' : '目前的照片沒有需要補充的題目。') + names(absent) + '照片辨識後，相關題目也會出現在這裡。'
          : shown
            ? left
              ? ''
              : '照片的補充資料都填好了，可以到下一頁。'
            : '這次的照片沒有需要補充的題目，可以到下一頁。';
    const note = $('#follow-hint');
    note.hidden = !hint;
    if (note.textContent !== hint) note.textContent = hint;
    $('#follow-panel').hidden = !all.length && !shown;
    $('#followup').hidden = !shown;
    const link = $('#follow-link');
    link.hidden = !left || ![3, 5].includes(step);
    link.textContent = '照片補充還有 ' + left + ' 題';
    const later = !all.length
      ? '還沒有照片。可以回到「照片觀察」上傳，相關題目才會出現。'
      : working.length
        ? names(working) + '照片辨識中，完成後這裡會列出相關題目。'
        : late.size
          ? ''
          : shown
            ? '照片的題目都回答了。'
            : '這次的照片沒有需要補充的題目。';
    const extraNote = $('#extra-hint');
    extraNote.hidden = !later;
    if (extraNote.textContent !== later) extraNote.textContent = later;
  }
  const panels = { 1: '#pet-panel', 2: '#photo-panel', 3: '#general-demo', 4: '#extra-panel', 5: '#submit-panel' };
  const toTop = () => scrollTo(0, Math.min(scrollY, $('header').offsetHeight));
  function show(next, n = page) {
    if (next !== step) late.clear();
    step = next;
    page = n;
    write(key('step'), step);
    write(key('page'), page);
    draw();
    visibility();
    flush();
  }
  function turn(next, n) {
    show(next, n);
    // Good news from the page just left would only be confusing here.
    if (!$('#notice').classList.contains('error')) $('#notice').textContent = '';
    // Land just below the site header, with the step bar at the top.
    scrollTo(0, $('header').offsetHeight);
    const panel = $(panels[next]);
    panel.tabIndex = -1;
    panel.focus({ preventScroll: true });
  }
  // Open the page holding a question and put the cursor on it.
  function go(n, target) {
    show(n === 0 ? 1 : 3, n || page);
    const focus = document.getElementById('field-' + target);
    const menu = focus.querySelector('details.menu');
    if (menu) menu.open = true;
    focus.scrollIntoView({ block: 'start' });
    focus.focus({ preventScroll: true });
  }
  // Checks from before the paged questionnaire still show everything on one page.
  function openStep(next, selector) {
    if (get()?.layout) turn(next);
    else $(selector).scrollIntoView();
  }
  function visibility() {
    const s = get();
    if (!s?.layout) return;
    $('#new-session').disabled ||= blocked;
    const busy = photos().some((p) => p.is_analyzing);
    const away = advising();
    $('.save-row').hidden = away;
    $('#report-slot').hidden = away || ![1, 5].includes(step);
    $('#pet-panel').hidden = away || step !== 1;
    $('#general-demo').hidden = away || ![1, 3].includes(step);
    // Earlier versions and reports are wanted both at the start and at the end.
    const summary = $('#session-summary');
    if (step === 5 && summary.parentNode !== $('#submit-panel')) $('#submit-panel .pager').before(summary);
    if (step !== 5 && summary.parentNode !== $('#pet-panel')) $('#pet-panel').append(summary);
    $('#photo-panel').hidden = step !== 2;
    $('#extra-panel').hidden = step !== 4;
    $('#submit-panel').hidden = step !== 5;
    $('#start-general').textContent = page > 1 ? '回到問卷第 ' + page + ' 頁' : '下一頁';
    const current = away ? 5 : step;
    [...$('.steps ol').children].forEach((li, i) => {
      li.classList.toggle('done', i + 1 < current);
      if (i + 1 === current) li.setAttribute('aria-current', 'step');
      else li.removeAttribute('aria-current');
    });
    if (away !== wasAdvising) toTop();
    wasAdvising = away;
    updateFollowups();
    $('#analysis-state').textContent = busy
      ? '辨識中，可繼續填寫'
      : photos().some((p) => p.result?.status === 'retake_required')
        ? '有照片需要重拍，已保留回答'
        : photos().length
          ? '已記錄 ' + photos().length + ' 張照片'
          : '';
  }
  $('#intake-back').onclick = () => (shownPage() > 1 ? turn(3, shownPage() - 1) : turn(2));
  $('#general-continue').onclick = () => {
    if (!get()?.layout) return;
    if (step === 1) turn(2);
    else if (shownPage() < lastPage) turn(3, shownPage() + 1);
    else turn(4);
  };
  $('#photo-back').onclick = () => turn(1);
  $('#start-general').onclick = () => turn(3, Math.max(1, page));
  $('#extra-back').onclick = () => turn(3, lastPage);
  $('#extra-next').onclick = () => turn(5);
  $('#summary-back').onclick = () => turn(4);
  $('#follow-link').onclick = () => {
    turn(2);
    $('#follow-panel').scrollIntoView();
  };
  $('#retry-save').onclick = flush;
  // Catch up on what place() put off. The delay lets a click on a button in the
  // card land first.
  for (const list of [root, $('#followup'), $('#extra')])
    list.addEventListener('focusout', () => setTimeout(() => stale && get() && sessionView(get()), 300));
  function sessionView(s) {
    if (!s.layout) return;
    if (s.session_id !== id) {
      id = s.session_id;
      opened.clear();
      late.clear();
      page = read(key('page')) || 0;
      // Checks left open before the pages were split only remember the questionnaire page.
      step = read(key('step')) || (page ? 3 : 1);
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
    const active = document.activeElement;
    if (stale || JSON.stringify([s.session_version, s.edits]) !== drawn) {
      const field = active?.closest('.intake-card');
      const index = field ? [...field.querySelectorAll('input,textarea,select,button')].indexOf(active) : -1;
      draw();
      if (index >= 0 && !active.isConnected)
        document
          .getElementById(field.id)
          ?.querySelectorAll('input,textarea,select,button')
          [index]?.focus({ preventScroll: true });
    }
    visibility();
  }
  function records() {
    return keys('record.')
      .map(read)
      .filter(Boolean)
      .sort((a, b) => b.created.localeCompare(a.created));
  }
  // missing: id of a record this server does not have, usually created by
  // another copy of the project on the same address. The record and its drafts
  // stay in the browser because that copy can still open them.
  function picker(missing) {
    const pets = $('#pets');
    pets.replaceChildren();
    const seen = new Set();
    for (const record of records()) {
      const name = (record.name || record.pet) + ' · ' + (record.species === 'dog' ? '狗' : '貓');
      const row = el('div', undefined, 'pet-row');
      const lost = record.id === missing;
      row.append(el('strong', name), el('small', new Date(record.created).toLocaleString()));
      if (!lost)
        row.append(
          button('繼續檢查', () => {
            localStorage.setItem('ai-pet-session', record.id);
            location.reload();
          }),
        );
      if (lost || !seen.has(record.pet)) {
        const again = button('同一隻 · 新檢查', () => {
          $('#pet-id').value = record.pet;
          $('#species').value = record.species;
          $('#general').requestSubmit();
        });
        if (lost) again.className = '';
        row.append(again);
      }
      seen.add(record.pet);
      if (lost)
        row.append(
          el(
            'p',
            '這筆檢查不在目前的網站資料裡，可能是從另一個專案資料夾建立的。瀏覽器裡的紀錄沒有刪除，從原本的資料夾啟動網站，通常就能繼續。',
          ),
        );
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
  function reportLink(request) {
    const a = el('a', '查看這一版的體質調養報告');
    Object.assign(a, {
      href: '/report.html?id=' + encodeURIComponent(request),
      target: '_blank',
      rel: 'noopener',
    });
    return a;
  }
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
        ...(row.status === 'completed' ? [reportLink(row.health_advice_request_id)] : []),
        el(
          'p',
          row.report || (row.status === 'completed' ? '下游只回報完成，未附文字報告。' : '此版本尚無報告。'),
        ),
      );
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
    const invalid = invalids();
    if (blocked || pending().length || invalid.length) {
      if (invalid.length) go(invalid[0].page, invalid[0].target);
      notice(
        problem || (invalid.length ? invalidText(invalid) + '。' : '尚有待同步的答案，請稍後重試。'),
        true,
      );
      return false;
    }
    if (get().missing.length) {
      $('#missing-fields').scrollIntoView();
      const labels = get().missing.map((text) => '「' + shortLabel({ text }) + '」');
      notice('還有 ' + labels.length + ' 題必須回應：' + labels.join(''), true);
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
  return { sessionView, visibility, openStep, ready, prepare, flush, history, picker };
}
