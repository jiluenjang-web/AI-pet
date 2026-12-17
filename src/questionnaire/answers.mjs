import { ajv, validate, assert } from '../validation.mjs';
import { version, generalDemoVersion, generalDemoQuestions } from './templates.mjs';
export function validateAnswer(question, answer) {
  assert(answer.question_id === question.question_id && answer.question_instance_id === question.question_instance_id, '題目識別碼不符。');
  assert(answer.answer_state !== 'not_asked', '未問狀態由系統記錄。');
  if (answer.answer_state !== 'answered') return;
  const v = answer.value;
  const types = { single_choice: 'string', multiple_choice: 'array', text: 'string', number: 'number', date: 'string' };
  assert((Array.isArray(v) ? 'array' : typeof v) === types[question.answer_type], '回答型別不符。');
  if (question.answer_type.endsWith('choice')) {
    const values = question.answer_type === 'single_choice' ? [v] : v;
    assert(values.length > 0 && new Set(values).size === values.length, '請選擇不重複的有效選項。');
    assert(values.every(x => question.options.some(o => o.value === x)), '回答包含未知選項。');
    assert(!values.includes('none') || values.length === 1, '「以上皆無」不可與其他選項並選。');
  }
  if (question.answer_type === 'text') assert(v.trim().length > 0, '文字不能只有空白。');
  if (question.answer_type === 'number') assert(Number.isFinite(v), '數字必須有效。');
  if (question.constraints) {
    // Only server-owned templates reach this function; never compile client-provided schemas.
    const check = ajv.compile(question.constraints);
    assert(check(v), '回答不符合題目限制。');
  }
}

export function acceptAnswers(s, payload) {
  validate('questionnaire-response', payload);
  assert(payload.pet_id === s.pet_id && payload.session_id === s.session_id, '回答不屬於這次檢查。');
  const general = payload.questionnaire_id === 'general';
  assert(payload.questionnaire_version === (general ? generalDemoVersion : version), '問卷版本不符。');
  const questions = general ? generalDemoQuestions(s) : s.questions;
  const seen = new Set();
  for (const answer of payload.answers) {
    assert(!seen.has(answer.question_instance_id), '同題回答重複。'); seen.add(answer.question_instance_id);
    const q = questions.find(q => q.question_instance_id === answer.question_instance_id);
    assert(q, '題目已失效或不屬於本次檢查，請重新載入。');
    validateAnswer(q, answer);
  }
  if (general) {
    const answers = [...s.general_response.answers];
    for (const answer of payload.answers) {
      const index = answers.findIndex(a=>a.question_instance_id===answer.question_instance_id);
      if(index>=0) answers[index]=structuredClone(answer); else answers.push(structuredClone(answer));
    }
    s.general_response = {...s.general_response,questionnaire_version:generalDemoVersion,answers};
    return;
  }
  for (const answer of payload.answers) {
    s.followup_answers = s.followup_answers.filter(a => a.question_instance_id !== answer.question_instance_id);
    s.followup_answers.push(structuredClone(answer));
  }
}
