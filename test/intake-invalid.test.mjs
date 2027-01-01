import { test } from 'node:test';
import assert from 'node:assert/strict';
import { invalidReason, outOfRange, shortLabel } from '../public/intake.js';
import { intakeQuestions } from '../src/questionnaire/intake.mjs';

const questions = intakeQuestions({ session_id: 's' });
const find = (id) => questions.find((q) => q.question_id === id);
const age = (years, months) => invalidReason(find('age'), { value: { parts: [null, years, months, 'exact'] } });

test('an unfinished age says which half is missing or out of range', () => {
  assert.match(age('3', ''), /缺月數/);
  assert.match(age('', '5'), /缺歲數/);
  assert.match(age('3', '12'), /月數請填 0 至 11/);
  assert.match(age('100', '1'), /歲數請填 0 至 99/);
  assert.match(age('1.5', ''), /歲數請填 0 至 99/);
});

test('an invalid number states the range the server accepts', () => {
  assert.match(invalidReason(find('weight_kg'), { value: 0 }), /大於 0/);
  for (const q of questions.filter((q) => q.constraints?.type === 'integer'))
    assert.ok(invalidReason(q, { value: -1 }).includes('0 至 ' + q.constraints.maximum));
});

test('an unfinished or future date says what is accepted', () => {
  assert.match(invalidReason(find('vaccine_date'), { value: null }), /年、月、日.*到今天/);
});

test('question names drop the required note', () => {
  assert.equal(shortLabel(find('age')), '目前年齡');
});

test('an impossible weight says the limit and the unit, also for answers saved earlier', () => {
  const weight = (species) =>
    intakeQuestions({ session_id: 's', species }).find((q) => q.question_id === 'weight_kg');
  const given = (value) => ({ answer_state: 'answered', value });
  assert.match(invalidReason(weight('dog'), given(9999)), /9999 公斤超過上限.*160 公斤.*4\.5/);
  assert.match(invalidReason(weight('cat'), given(4500)), /25 公斤/);
  assert.equal(outOfRange(weight('dog'), given(9999)), true);
  assert.equal(outOfRange(weight('dog'), given(110)), false);
  assert.equal(outOfRange(weight('cat'), given(110)), true);
  assert.equal(outOfRange(weight('cat'), { answer_state: 'unknown', value: null }), false);
});
