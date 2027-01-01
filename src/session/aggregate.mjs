import { intakeVersion, intakeLayout, intakeQuestions, retiredQuestions, missing } from '../questionnaire/intake.mjs';
import { validate } from '../validation.mjs';
import { identity, generalQuestions, generalVersion, offeredQuestion } from '../questionnaire/templates.mjs';
import { pendingQuestions } from '../questionnaire/selection.mjs';
import { photosOf } from './photos.mjs';
export function packageOf(s) {
  return validate('session-package', { pet_id: s.pet_id, session_id: s.session_id, image_results: s.image_results, questionnaire_responses: [s.general_response, { ...identity(s, 'followup'), answers: s.followup_answers }] });
}
export function publicSession(s) {
  return { pet_id: s.pet_id, session_id: s.session_id, session_version: s.session_version, species: s.species, created_at: s.created_at, questionnaire_mode: s.intake?intakeVersion:'v0.1', ...(s.intake?{layout:intakeLayout,retired_questions:retiredQuestions,edits:s.edits??{},missing:missing(s)}:{}), general_questions: validate('question-set', {...identity(s,'general'),questionnaire_version:s.intake?intakeVersion:generalVersion,questions:s.intake?intakeQuestions(s):generalQuestions(s)}), health_advice_request_id: s.health_advice_requests?.at(-1)?.health_advice_request_id ?? null, photos: photosOf(s).map(photo => validate('session-photo-view', photo)), package: packageOf(s), pending: pendingQuestions(s), answered: s.followup_answers.map(answer => { const q = s.questions.find(q => q.question_instance_id === answer.question_instance_id); return { question: q && offeredQuestion(q, answer), answer }; }) };
}
