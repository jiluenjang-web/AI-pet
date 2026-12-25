import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { createSessionStore } from '../src/session/storage.mjs';
import { publicSession, packageOf } from '../src/session/aggregate.mjs';
import { acceptAnswers } from '../src/questionnaire/answers.mjs';
import { intakeVersion, required, requireComplete } from '../src/questionnaire/intake.mjs';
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
test('46 fields, six pages, prefill rules, distinct drafts and required responses', async (t) => {
  const { view, edit, save, session } = await fixture(t);
  assert.equal(view.layout.length, 46);
  assert.equal(new Set(view.layout.map((f) => f.id)).size, 46);
  assert.deepEqual(
    ['auto', 'confirm', 'none'].map((k) => view.layout.filter((f) => f.prefill === k).length),
    [4, 20, 22],
  );
  assert.equal(new Set(view.layout.map((f) => f.page)).size, 6);
  assert.equal(required.length, 16);
  assert.throws(() => requireComplete(session), { code: 'intake_incomplete' });
  await assert.rejects(save(edit('age', null, 123, 'skipped')));
  await assert.rejects(save(edit('species', 'cat')));
  await assert.rejects(save(edit('age', '3y12m:exact')));
  await assert.rejects(save(edit('weight_kg', 0)));
  await assert.rejects(save(edit('stool', ['unseen', 'dry'])));
  const s = await save(...required.slice(1).map((k) => edit(k, k === 'age' ? '3y5m:estimated' : null)));
  requireComplete(s);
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
