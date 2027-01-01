import { validate } from '../validation.mjs';
import { identity, offeredQuestion, questionsForFinding } from './templates.mjs';
export function refreshQuestions(s) {
  const active = [];
  for (const block of s.image_results) for (const image of block.images) {
    if (image.status !== 'ok') continue;
    active.push(...questionsForFinding(s, block.body_part, image));
  }
  s.questions = active;
  const valid = new Set(active.map(q => q.question_instance_id));
  // Old revisions stay in archive, never in the current package or current selection.
  const removed = s.followup_answers.filter(a => !valid.has(a.question_instance_id));
  s.answer_archive.push(...removed);
  s.followup_answers = s.followup_answers.filter(a => valid.has(a.question_instance_id));
}
export function pendingQuestions(s) {
  const answered = new Set(s.followup_answers.map(a => a.question_instance_id));
  return validate('question-set', { ...identity(s, 'followup'), questions: s.questions.filter(q => !answered.has(q.question_instance_id)).map(q => offeredQuestion(q)) });
}
