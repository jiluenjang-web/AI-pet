import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { createSessionStore } from '../src/session/storage.mjs';
import { publicSession, packageOf } from '../src/session/aggregate.mjs';
import { acceptAnswers } from '../src/questionnaire/answers.mjs';
import { intakeVersion, required, requireComplete } from '../src/questionnaire/intake.mjs';
import { questionsForFinding } from '../src/questionnaire/templates.mjs';
import { analyzeImage } from '../src/vision/analyze.mjs';
import { eyeFields } from '../src/vision/eye.mjs';
import { photo } from './helpers.mjs';
import { validate } from '../src/validation.mjs';

async function fixture(t) {
  const dir = await mkdtemp(join(tmpdir(), 'intake-'));
  const db = createSessionStore(dir);
  t.after(async () => {
    await db.close();
    await rm(dir, { recursive: true, force: true });
  });
  const session = await db.create({ pet_id: 'black', species: 'dog', intake_version: intakeVersion });
  const view = publicSession(session);
  const edit = (id, value, edited_at = 100, answer_state = value === null ? 'unknown' : 'answered') => {
    const q = view.general_questions.questions.find((q) => q.question_id === id);
    return { question_id: id, question_instance_id: q.question_instance_id, answer_state, value, edited_at };
  };
  const save = (...answers) =>
    db.run(session.session_id, (s) => acceptAnswers(s, { ...session.general_response, answers }));
  return { db, view, session, edit, save };
}
const answer = (s, id) => s.general_response.answers.find((a) => a.question_id === id);
test('52 fields, six pages, prefill rules, distinct drafts and required responses', async (t) => {
  const { view, edit, save, session } = await fixture(t);
  assert.equal(view.layout.length, 52);
  assert.equal(new Set(view.layout.map((f) => f.id)).size, 52);
  assert.deepEqual(
    ['auto', 'confirm', 'none'].map((k) => view.layout.filter((f) => f.prefill === k).length),
    [4, 22, 26],
  );
  assert.equal(new Set(view.layout.map((f) => f.page)).size, 6);
  assert.equal(required.length, 17);
  assert.deepEqual(view.layout.filter((f) => f.menu).map((f) => f.id), ['food_allergies']);
  assert.throws(() => requireComplete(session), { code: 'intake_incomplete' });
  await assert.rejects(save(edit('age', null, 123, 'skipped')));
  await assert.rejects(save(edit('species', 'cat')));
  await assert.rejects(save(edit('age', '3y12m:exact')));
  await assert.rejects(save(edit('weight_kg', 0)));
  await assert.rejects(save(edit('weight_kg', 161)));
  await save(edit('weight_kg', 110, 50));
  await assert.rejects(save(edit('stool', ['unseen', 'dry'])));
  const s = await save(...required.slice(1).map((k) => edit(k, k === 'age' ? '3y5m:estimated' : null)));
  requireComplete(s);
  const old = structuredClone(s);
  old.general_response.answers.find((a) => a.question_id === 'weight_kg').value = 9999;
  assert.throws(() => requireComplete(old), { code: 'weight_out_of_range' });
  assert.equal(publicSession(s).missing.length, 0);
  assert.equal(answer(s, 'age').value, '3y5m:estimated');
  assert.equal(JSON.stringify(packageOf(s)).includes('edited_at'), false);
});
test('older offline edits merge by question, retries do not undo clears', async (t) => {
  const { edit, save } = await fixture(t);
  const one = await save(edit('weight_kg', 7, 200));
  const retry = await save(edit('weight_kg', 6, 100));
  assert.equal(one.session_version, retry.session_version);
  const merged = await save(edit('weight_kg', 6, 200), edit('breed', '米克斯', 50));
  assert.equal(answer(merged, 'weight_kg').value, 7);
  assert.equal(answer(merged, 'breed').value, '米克斯');
  await save(edit('weight_kg', null, 300, 'cleared'));
  assert.equal(answer(await save(edit('weight_kg', 6, 280)), 'weight_kg'), undefined);
});
test('parent changes discard hidden details, even for late offline submissions', async (t) => {
  const { edit, save } = await fixture(t);
  const s = await save(edit('history', 'yes'), edit('history_notes', '測試'));
  assert.equal(answer(s, 'history_notes').value, '測試');
  await save(edit('history', 'no', 300));
  const next = await save(edit('history', 'yes', 400), edit('history_notes', '舊答案', 200));
  assert.equal(answer(next, 'history_notes'), undefined);
});
test('day and time counts are bounded whole numbers and never default to zero', async (t) => {
  const { view, edit, save } = await fixture(t);
  assert.equal(view.missing.includes('過去 7 天內，有幾天出現嘔吐？'), true);
  for (const [id, max, unit] of [
    ['vomiting_days', 7, '天'],
    ['vomiting_24h', 99, '次'],
    ['hours_since_meal', 168, '小時前'],
  ]) {
    const q = view.general_questions.questions.find((q) => q.question_id === id);
    assert.equal(q.unit, unit);
    for (const bad of [-1, 1.5, max + 1, '2']) await assert.rejects(save(edit(id, bad)));
  }
  let s = await save(edit('vomiting_days', 7), edit('vomiting_24h', 2));
  assert.deepEqual(
    ['vomiting_days', 'vomiting_24h'].map((id) => answer(s, id).value),
    [7, 2],
  );
  // Follow-up only makes sense when vomiting was seen.
  s = await save(edit('vomiting_days', 0, 200));
  assert.equal(answer(s, 'vomiting_24h'), undefined);
  s = await save(edit('vomiting_days', null, 300), edit('vomiting_24h', 3, 300));
  assert.equal(answer(s, 'vomiting_24h'), undefined);
  assert.equal(answer(s, 'vomiting_days').answer_state, 'unknown');
});
test('the vaccine date is separate, never in the future, and kept only for a vaccinated pet', async (t) => {
  const { view, edit, save } = await fixture(t);
  const ids = view.layout.map((f) => f.id);
  assert.equal(ids.indexOf('vaccine_date') + 1, ids.indexOf('vaccine_notes'));
  const yes = edit('vaccination', 'yes');
  const far = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10);
  for (const bad of ['2026-02-30', '2026/10/01', '0202-10-01', far, 20261001])
    await assert.rejects(save(yes, edit('vaccine_date', bad)));
  let s = await save(yes, edit('vaccine_date', '2026-10-01'), edit('vaccine_notes', '2025/10 八合一'));
  assert.equal(answer(s, 'vaccine_date').value, '2026-10-01');
  assert.equal(answer(s, 'vaccine_notes').value, '2025/10 八合一');
  s = await save(edit('vaccination', 'no', 200));
  assert.equal(answer(s, 'vaccine_date'), undefined);
  assert.equal(answer(s, 'vaccine_notes'), undefined);
});
test('tongue colour follow-ups match the photo feature names and are asked once', () => {
  const ask = (...features) =>
    questionsForFinding({ session_id: 's' }, 'tongue', {
      image_id: 't',
      observations: Object.fromEntries(features.map((k) => [k, { finding: 'observed', regions: [] }])),
    }).map((q) => q.question_id);
  const color = ['tongue_color_change', 'tongue_color_signs'];
  assert.deepEqual(ask('pale_tongue'), color);
  assert.deepEqual(ask('blue_purple_tongue', 'pale_tongue'), color);
  assert.deepEqual(ask('red_tongue'), ['tongue_redness_onset']);
  assert.deepEqual(ask('yellow_coating'), []);
});
test('hours since the last meal are kept only while the pet refuses food', async (t) => {
  const { edit, save } = await fixture(t);
  let s = await save(edit('appetite', 'refuse'), edit('hours_since_meal', 9));
  assert.equal(answer(s, 'hours_since_meal').value, 9);
  s = await save(edit('appetite', 'less', 200));
  assert.equal(answer(s, 'hours_since_meal'), undefined);
  s = await save(edit('appetite', null, 300), edit('hours_since_meal', 9, 300));
  assert.equal(answer(s, 'hours_since_meal'), undefined);
  s = await save(edit('appetite', 'refuse', 400), edit('hours_since_meal', null, 400));
  assert.equal(answer(s, 'hours_since_meal').answer_state, 'unknown');
});
test('a draft holding the old vomiting range stays readable and is asked the new question', async (t) => {
  const { db, session, edit, save } = await fixture(t);
  await db.run(session.session_id, (s) => {
    s.general_response.answers.push({
      question_id: 'vomiting',
      question_instance_id: 'general-' + s.session_id + '-vomiting',
      answer_state: 'answered',
      value: 'few',
    });
  });
  const s = await save(edit('breed', '米克斯'));
  assert.equal(answer(s, 'vomiting').value, 'few');
  const view = publicSession(s);
  assert.equal(view.missing.includes('過去 7 天內，有幾天出現嘔吐？'), true);
  assert.equal(view.retired_questions[0].options.find((o) => o.value === 'few').label, '2～3 天');
});
test('the removed emergency question is not asked, but a saved answer is kept and labelled', async (t) => {
  const { db, session, edit, save } = await fixture(t);
  await db.run(session.session_id, (s) => {
    s.general_response.answers.push({
      question_id: 'emergency_signs',
      question_instance_id: 'general-' + s.session_id + '-emergency_signs',
      answer_state: 'answered',
      value: ['seizure'],
    });
  });
  const s = await save(edit('breed', '米克斯'));
  const view = publicSession(s);
  assert.equal(view.general_questions.questions.some((q) => q.question_id === 'emergency_signs'), false);
  assert.equal(view.missing.some((label) => label.includes('緊急狀況')), false);
  assert.deepEqual(answer(s, 'emergency_signs').value, ['seizure']);
  const q = view.retired_questions.find((q) => q.question_id === 'emergency_signs');
  assert.equal(q.options.find((o) => o.value === 'seizure').label, '抽搐、抽筋或口吐白沫');
});
test('unclear blurred eyes require retake without a second provider call', async () => {
  let calls = 0;
  const analyzer = async () => {
    calls++;
    return {
      subject: 'dog',
      target_visible: true,
      issues: ['blur'],
      retake_required: false,
      visible_regions: [],
      observations: Object.fromEntries(
        Object.keys(eyeFields).map((k) => [k, { detail: 'unclear', finding: 'unknown' }]),
      ),
    };
  };
  const result = await analyzeImage(photo(), {
    body: 'eye',
    descriptor: { image_id: 'test', view: 'left' },
    species: 'dog',
    analyzer,
    apiKey: 'test',
    model: 'test',
    mode: 'live',
  });
  assert.equal(calls, 1);
  assert.equal(result.status, 'retake_required');
  assert.equal(result.observations, null);
});
test('reports are permitted on completion only', () => {
  for (const name of ['health-advice-status-notification', 'health-advice-status-response']) {
    const data = { health_advice_request_id: 'a', status: 'completed', report: '測試' };
    validate(name, data);
    assert.throws(() => validate(name, { ...data, status: 'cancelled' }));
  }
});

test('published edit and completion examples match the active contracts', async () => {
  const { readFile } = await import('node:fs/promises');
  for (const [file, schema] of [
    ['intake-edit', 'intake-edit'],
    ['health-advice-report', 'health-advice-status-notification'],
  ]) {
    validate(
      schema,
      JSON.parse(await readFile(new URL('../contracts/examples/' + file + '.json', import.meta.url), 'utf8')),
    );
  }
});
