import { createHash } from 'node:crypto';
export const version = 'demo-0.1';
export function generalQuestion(session) {
  return { question_id: 'species', question_instance_id: `general-${session.session_id}`, related_image_ids: [], text: '請確認寵物物種', answer_type: 'single_choice', options: [{ value: 'dog', label: '狗' }, { value: 'cat', label: '貓' }] };
}
export function identity(s, questionnaire_id) { return { pet_id: s.pet_id, session_id: s.session_id, questionnaire_id, questionnaire_version: version }; }
export function baselineQuestion(session, body, image, feature) {
  const id = `followup-${createHash('sha256').update(`${session.session_id}:${image.image_id}:${feature}`).digest('hex').slice(0, 24)}`;
  const side = body === 'eye' ? `${image.view === 'left' ? '左' : '右'}眼的發紅外觀` : '舌頭上的深色區';
  return { question_id: 'appearance_baseline', question_instance_id: id, related_image_ids: [image.image_id], text: `【流程示範】${side}，平常就有嗎？`, answer_type: 'single_choice', options: [{ value: 'longstanding', label: '平常就有' }, { value: 'new_change', label: '最近才出現' }] };
}
