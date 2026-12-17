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

export const generalDemoVersion = 'demo-general-0.1';
export function generalDemoQuestions(session) {
  const definitions = [
    {question_id:'demo_pet_name',text:'【流程示範】平常怎麼稱呼牠？',answer_type:'text',constraints:{type:'string',minLength:1,maxLength:80}},
    {question_id:'demo_weight_kg',text:'【流程示範】最近一次量到的體重',answer_type:'number',unit:'公斤',constraints:{type:'number',exclusiveMinimum:0,maximum:1000}},
    {question_id:'demo_living_environment',text:'【流程示範】平常主要待在哪裡？',answer_type:'single_choice',options:[{value:'indoor',label:'室內'},{value:'outdoor',label:'戶外'},{value:'both',label:'室內與戶外都有'}]},
    {question_id:'demo_daily_activities',text:'【流程示範】平常有哪些活動？（可複選）',answer_type:'multiple_choice',options:[{value:'walk',label:'散步'},{value:'play',label:'玩耍'},{value:'rest',label:'休息'},{value:'none',label:'以上皆無'}]},
    {question_id:'demo_last_weight_date',text:'【流程示範】最近一次量體重的日期',answer_type:'date',constraints:{type:'string',format:'date'}},
  ];
  return definitions.map(q=>({...q,question_instance_id:`general-${session.session_id}-${q.question_id}`,related_image_ids:[]}));
}
