import { groups, retired } from '../../integration/intake/questions.mjs';
import { assert } from '../validation.mjs';

export const intakeVersion = 'general-intake-v1';
export const required =
  'species age sex neutered emergency_signs purpose temperature_preference diet food_allergies appetite water_intake stool urine_volume vomiting_days energy sleep history medications'.split(
    ' ',
  );
const auto = new Set(['species', 'pet_name', 'breed', 'sex']);
const confirm = new Set(
  'age neutered weight_kg living_environment temperature_preference strangers diet ration extras food_allergies feeding water_source activity_baseline history history_notes medications medication_notes reactions reaction_notes vaccination vaccine_date vaccine_notes'.split(
    ' ',
  ),
);
const depends = {
  history_notes: 'history',
  medication_notes: 'medications',
  reaction_notes: 'reactions',
  vaccine_date: 'vaccination',
  vaccine_notes: 'vaccination',
  vomiting_24h: 'vomiting_days',
  hours_since_meal: 'appetite',
};
// Shown only for this parent answer, instead of the usual yes / any / more than zero.
const dependsOn = { hours_since_meal: 'refuse' };
const fields = groups.flatMap(([title, items], page) =>
  items.map((q) => ({
    ...q,
    title,
    page,
    required: required.includes(q.id),
    parent: depends[q.id],
    parent_value: dependsOn[q.id],
    prefill: auto.has(q.id) ? 'auto' : confirm.has(q.id) ? 'confirm' : 'none',
  })),
);
export const intakeLayout = fields.map(({ id, title, page, required, parent, parent_value, prefill, hint, menu }) => ({
  id,
  title,
  page,
  required,
  parent,
  parent_value,
  prefill,
  hint,
  menu,
}));
// Today in the earliest time zone, so an owner's own "today" is never refused.
const latestToday = () => new Date(Date.now() + 14 * 3600000).toISOString().slice(0, 10);
const optionsOf = (q) => Object.entries(q.choices).map(([value, label]) => ({ value, label }));
// Only for showing answers saved before a question was replaced. Not part of any contract.
export const retiredQuestions = retired.map((q) => ({
  question_id: q.id,
  text: q.label,
  options: optionsOf(q),
}));
export function intakeQuestions(s) {
  return fields.map((q) => ({
    question_id: q.id,
    question_instance_id: 'general-' + s.session_id + (q.id === 'species' ? '' : '-' + q.id),
    related_image_ids: [],
    text: q.label,
    answer_type: q.type === 'age' ? 'text' : q.type,
    ...(q.choices ? { options: optionsOf(q) } : {}),
    ...(q.type === 'text' ? { constraints: { maxLength: 500 } } : {}),
    ...(q.type === 'date'
      ? { constraints: { format: 'date', formatMinimum: '1990-01-01', formatMaximum: latestToday() } }
      : {}),
    ...(q.id === 'weight_kg' ? { constraints: { minimum: 0.001 }, unit: 'kg' } : {}),
    ...(q.max ? { constraints: { type: 'integer', minimum: 0, maximum: q.max }, unit: q.unit } : {}),
    ...(q.id === 'age'
      ? { constraints: { pattern: '^(0|[1-9][0-9]?)y(0|[1-9]|1[01])m:(exact|estimated)$' } }
      : {}),
  }));
}
export function visible(field, answers) {
  if (!field.parent) return true;
  const parent = answers.find((a) => a.question_id === field.parent);
  if (parent?.answer_state !== 'answered') return false;
  if (field.parent_value) return parent.value === field.parent_value;
  return (
    parent.value === 'yes' ||
    parent.value > 0 ||
    (Array.isArray(parent.value) && !parent.value.includes('none'))
  );
}
export function missing(s) {
  const answers = s.general_response.answers;
  return fields
    .filter(
      (f) =>
        f.required &&
        !answers.some((a) => a.question_id === f.id && ['answered', 'unknown'].includes(a.answer_state)),
    )
    .map((f) => f.label);
}
export function requireComplete(s) {
  if (!s.intake) return;
  const labels = missing(s);
  assert(!labels.length, '請先回應：' + labels.join('、'), 'intake_incomplete', 422);
}

// The edit clock never goes in the downstream answer value. Retain clocks for
// cleared fields too so a delayed offline edit cannot resurrect an old answer.
export function mergeIntake(s, payload) {
  const general = payload.questionnaire_id === 'general';
  const answers = general ? s.general_response.answers : s.followup_answers;
  s.edits ??= {};
  for (const { edited_at, ...answer } of payload.answers) {
    const id = answer.question_instance_id;
    assert(
      Number.isSafeInteger(edited_at) && edited_at > 0 && edited_at <= Date.now() + 300000,
      '請確認裝置時間及修改時間。',
    );
    assert(answer.question_id !== 'species', '請建立新檢查以更換物種。');
    if (general && required.includes(answer.question_id))
      assert(answer.answer_state !== 'skipped', '必答題不可跳過。');
    if ((s.edits[id] ?? 0) >= edited_at) continue;
    s.edits[id] = edited_at;
    const index = answers.findIndex((a) => a.question_instance_id === id);
    if (answer.answer_state === 'cleared') {
      if (index >= 0) answers.splice(index, 1);
    } else if (index >= 0) answers[index] = answer;
    else answers.push(answer);
  }
  if (!general) return;
  for (const f of fields.filter((f) => f.parent && !visible(f, answers))) {
    const index = answers.findIndex((a) => a.question_id === f.id);
    if (index >= 0) answers.splice(index, 1);
    const key = 'general-' + s.session_id + '-';
    s.edits[key + f.id] = Math.max(s.edits[key + f.id] || 0, s.edits[key + f.parent] || 0);
  }
}
