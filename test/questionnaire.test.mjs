import { test } from 'node:test';
import assert from 'node:assert/strict';
import { acceptAnswers, validateAnswer } from '../src/questionnaire/answers.mjs';
import { pendingQuestions } from '../src/questionnaire/selection.mjs';
import { offeredQuestion, questionsForFinding } from '../src/questionnaire/templates.mjs';
test('five answer types validate against server-owned questions',()=>{const q=(type,extra={})=>({question_id:'q',question_instance_id:'i',answer_type:type,...extra});const a=value=>({question_id:'q',question_instance_id:'i',answer_state:'answered',value});validateAnswer(q('number',{constraints:{exclusiveMinimum:0}}),a(8.5));assert.throws(()=>validateAnswer(q('number'),a('8.5')));assert.throws(()=>validateAnswer(q('number',{constraints:{exclusiveMinimum:0}}),a(0)));validateAnswer(q('date',{constraints:{format:'date'}}),a('2026-12-10'));assert.throws(()=>validateAnswer(q('date',{constraints:{format:'date'}}),a('2026-02-30')));assert.throws(()=>validateAnswer(q('text',{constraints:{minLength:1,maxLength:500}}),a('   ')));const multi=q('multiple_choice',{options:[{value:'none'},{value:'oral_product'}]});assert.throws(()=>validateAnswer(multi,a(['none','oral_product'])));assert.throws(()=>validateAnswer(multi,a(['oral_product','oral_product'])));});

test('onset is split at 14 days while checks saved with the old options stay readable', () => {
  const s = { pet_id: 'p', session_id: 's', followup_answers: [], general_response: {}, image_results: [] };
  const [asked] = questionsForFinding(s, 'eye', { image_id: 'e', view: 'left', observations: { tearing: 'observed' } });
  const offered = ['today', 'within_14_days', 'over_14_days', 'recurring', 'longstanding', 'unknown'];
  const values = q => q.options.map(o => o.value);
  assert.deepEqual(values(asked), offered);
  // Stored before the change, with the old list of options.
  s.questions = [{ ...asked, options: [{ value: 'new_change', label: '最近才出現' }, { value: 'unknown', label: '不確定' }] }];
  assert.deepEqual(values(pendingQuestions(s).questions[0]), offered);
  const reply = value => acceptAnswers(s, { pet_id: 'p', session_id: 's', questionnaire_id: 'followup', questionnaire_version: 'followup-v0.1',
    answers: [{ question_id: asked.question_id, question_instance_id: asked.question_instance_id, answer_state: 'answered', value }] });
  reply('new_change');
  assert.equal(offeredQuestion(s.questions[0], s.followup_answers[0]).options.find(o => o.value === 'new_change').label, '最近才出現');
  reply('over_14_days');
  assert.equal(s.followup_answers[0].value, 'over_14_days');
  assert.deepEqual(values(offeredQuestion(s.questions[0], s.followup_answers[0])), offered);
  assert.throws(() => reply('made_up'), /未知選項/);
});

test('only the tongue redness question lets the owner say the colour is normal', () => {
  const ask = (body, feature) => questionsForFinding({ session_id: 's' }, body, { image_id: 'i', observations: { [feature]: 'observed' } })[0];
  const red = ask('tongue', 'red_tongue');
  assert.match(red.text, /自然光/);
  assert.deepEqual(red.options.map(o => o.value), ['pink', 'today', 'within_14_days', 'over_14_days', 'recurring', 'longstanding', 'unknown']);
  for (const other of [ask('tongue', 'dark_pigmentation'), ask('eye', 'redness')]) assert.ok(!other.options.some(o => o.value === 'pink'));
  // A check stored before this change gets the new option too.
  const old = { ...red, options: red.options.slice(1) };
  assert.equal(offeredQuestion(old).options[0].value, 'pink');
});
