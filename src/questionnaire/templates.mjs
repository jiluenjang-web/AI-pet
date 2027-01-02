import { createHash } from 'node:crypto';

// Questionnaire content is server-owned and versioned. The model may analyse
// an image, but it never invents a new question or changes an option list.
export const generalVersion = 'general-v0.1';
export const followupVersion = 'followup-v0.1';
export const version = followupVersion;
export const generalDemoVersion = generalVersion;

export function generalQuestion(session) {
  return { question_id: 'species', question_instance_id: `general-${session.session_id}`, related_image_ids: [], text: '請確認寵物物種', answer_type: 'single_choice', options: [{ value: 'dog', label: '狗' }, { value: 'cat', label: '貓' }] };
}

export function identity(s, questionnaire_id, questionnaire_version = questionnaire_id === 'general' ? generalVersion : followupVersion) {
  return { pet_id: s.pet_id, session_id: s.session_id, questionnaire_id, questionnaire_version };
}

const choice = (question_id, text, options, answer_type = 'single_choice') => ({ question_id, text, answer_type, options });
const generalDefinitions = [
  { question_id: 'pet_name', text: '平常怎麼稱呼牠？', answer_type: 'text', constraints: { type: 'string', minLength: 1, maxLength: 80 } },
  { question_id: 'weight_kg', text: '最近一次量到的體重（公斤）？', answer_type: 'number', unit: '公斤', constraints: { type: 'number', exclusiveMinimum: 0, maximum: 1000 } },
  choice('living_environment', '平常主要待在哪裡？', [{ value: 'indoor', label: '室內' }, { value: 'outdoor', label: '戶外' }, { value: 'both', label: '室內與戶外都有' }, { value: 'unknown', label: '不確定' }]),
  choice('daily_activities', '平常有哪些活動？（可複選）', [{ value: 'walk', label: '散步' }, { value: 'play', label: '玩耍' }, { value: 'rest', label: '休息' }, { value: 'none', label: '以上皆無' }, { value: 'unknown', label: '不確定' }], 'multiple_choice'),
  { question_id: 'last_weight_date', text: '最近一次量體重的日期？', answer_type: 'date', constraints: { type: 'string', format: 'date' } },
  choice('age_group', '牠目前屬於哪個年齡階段？', [{ value: 'young', label: '幼年' }, { value: 'adult', label: '成年' }, { value: 'senior', label: '熟齡／老年' }, { value: 'unknown', label: '不確定' }]),
  choice('symptom_onset', '這次讓你想檢查的狀況，大約何時注意到？', [{ value: 'today', label: '今天' }, { value: 'within_7_days', label: '最近 7 天內' }, { value: 'over_7_days', label: '超過 7 天' }, { value: 'recurring', label: '反覆出現' }, { value: 'unknown', label: '不確定' }]),
  choice('appetite_energy', '最近食慾與精神狀況？', [{ value: 'normal', label: '和平常差不多' }, { value: 'reduced', label: '食慾或精神變差' }, { value: 'increased', label: '食慾明顯增加' }, { value: 'unknown', label: '不確定' }]),
  choice('elimination', '最近排便／排尿狀況？', [{ value: 'normal', label: '和平常差不多' }, { value: 'changed', label: '有改變' }, { value: 'not_observed', label: '沒有觀察到' }, { value: 'unknown', label: '不確定' }]),
  choice('medications', '目前是否使用藥物、眼藥或保健／草本產品？', [{ value: 'eye_drops', label: '眼藥' }, { value: 'oral_medicine', label: '口服藥' }, { value: 'supplement_or_herbal', label: '保健品／草本產品' }, { value: 'none', label: '沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice'),
  choice('recent_exposure', '近期是否有可能的外傷或刺激接觸？', [{ value: 'trauma', label: '碰撞／抓傷' }, { value: 'dust_or_foreign_body', label: '灰塵／異物' }, { value: 'chemical', label: '清潔劑或其他化學品' }, { value: 'none', label: '沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice'),
];

export function generalQuestions(session) {
  return generalDefinitions.map(q => ({ ...q, question_instance_id: `general-${session.session_id}-${q.question_id}`, related_image_ids: [] }));
}
export const generalDemoQuestions = generalQuestions;

// 14 days only separates shorter from longer lasting changes. It is not a diagnosis.
const onset = (question_id, text) => choice(question_id, text, [{ value: 'today', label: '今天才注意到' }, { value: 'within_14_days', label: '14 天內（含第 14 天）' }, { value: 'over_14_days', label: '超過 14 天' }, { value: 'recurring', label: '反覆出現' }, { value: 'longstanding', label: '平常就有' }, { value: 'unknown', label: '不確定' }]);
const eyeRules = {
  redness: [onset('eye_redness_onset', '這隻眼的發紅大約何時開始？')],
  discharge: [choice('eye_discharge_type', '這隻眼的分泌物比較接近哪一種？', [{ value: 'watery', label: '透明水樣' }, { value: 'mucus', label: '黏液／白色' }, { value: 'yellow_green', label: '黃／綠色' }, { value: 'bloody', label: '帶血' }, { value: 'unknown', label: '不確定' }])],
  squinting: [choice('eye_discomfort', '牠是否有瞇眼、怕光或用腳揉眼睛？', [{ value: 'squinting', label: '瞇眼' }, { value: 'photophobia', label: '怕光' }, { value: 'rubbing', label: '揉眼睛' }, { value: 'none', label: '都沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice')],
  cloudiness: [choice('eye_vision_change', '最近是否注意到視力或行走狀況改變？', [{ value: 'yes', label: '有改變' }, { value: 'no', label: '沒有改變' }, { value: 'unknown', label: '不確定' }])],
  eyelid_swelling: [onset('eye_eyelid_swelling_onset', '眼皮腫脹大約何時開始？')],
  tearing: [onset('eye_tearing_onset', '流眼淚大約何時開始？')],
  third_eyelid_protrusion: [onset('eye_third_eyelid_onset', '第三眼瞼露出大約何時開始？')],
  injury_or_bleeding: [choice('eye_incident', '拍照前是否有眼部外傷或刺激物接觸？', [{ value: 'trauma', label: '碰撞／抓傷' }, { value: 'chemical', label: '化學品' }, { value: 'foreign_body', label: '異物' }, { value: 'none', label: '沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice')],
};
// Light can tint a photo, so the owner looks again before a colour counts. Python drops red_tongue when the answer is pink.
const tongueColor = [
  choice('tongue_color_change', '看起來偏紫或偏白。請在自然光下再看一次舌頭，這個顏色是？', [{ value: 'usual', label: '平常就這樣（含天生黑斑）' }, { value: 'changed_within_14_days', label: '14 天內才變的（含第 14 天）' }, { value: 'changed_over_14_days', label: '超過 14 天前變的' }, { value: 'pink', label: '再看一次其實是粉紅色' }, { value: 'unknown', label: '不確定' }]),
  choice('tongue_color_signs', '牠現在有沒有以下狀況？（可複選）', [{ value: 'breathing', label: '很喘或張口呼吸' }, { value: 'weak', label: '沒精神或虛弱' }, { value: 'none', label: '都沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice'),
];
const rednessOnset = onset('tongue_redness_onset', '請在自然光下再看一次舌頭。舌頭發紅大約何時開始？');
const tongueRedness = { ...rednessOnset, options: [{ value: 'pink', label: '再看一次其實是粉紅色' }, ...rednessOnset.options] };
const tongueRules = {
  dark_pigmentation: [onset('tongue_dark_area_onset', '舌頭的深色區大約何時注意到？')],
  red_tongue: [tongueRedness],
  blue_purple_tongue: tongueColor,
  pale_tongue: tongueColor,
  ulcer_like_defect: [choice('tongue_oral_discomfort', '最近是否有口臭、流口水或吃東西變慢？', [{ value: 'bad_breath', label: '口臭' }, { value: 'drooling', label: '流口水' }, { value: 'slow_eating', label: '吃東西變慢／不願吃' }, { value: 'none', label: '都沒有' }, { value: 'unknown', label: '不確定' }], 'multiple_choice')],
  visible_blood: [choice('tongue_bleeding', '是否看到舌頭或口腔出血？', [{ value: 'yes', label: '有' }, { value: 'no', label: '沒有' }, { value: 'unknown', label: '不確定' }])],
};

// Replaced on 2027-01-02. No longer offered, kept so that old answers stay readable; never guess which side of 14 days they were.
const oldOnset = [{ value: 'within_7_days', label: '最近 7 天內' }, { value: 'over_7_days', label: '超過 7 天' }, { value: 'new_change', label: '最近才出現' }];
const followupDefinitions = new Map(Object.values({ ...eyeRules, ...tongueRules }).flat().map(q => [q.question_id, q]));
export const retiredOptions = Object.fromEntries([...[...followupDefinitions.keys()].filter(id => id.endsWith('_onset')).map(id => [id, oldOnset]),
  ['tongue_color_change', [{ value: 'sudden', label: '最近突然變的' }]]]);
/** All options an answer may hold, including the ones no longer offered. */
export function withRetiredOptions(q) {
  const options = followupDefinitions.get(q.question_id)?.options;
  return options ? { ...q, options: [...options, ...(retiredOptions[q.question_id] ?? [])] } : q;
}
/** Questions are stored with a check, so an older check gets today's options plus the old one its owner chose. */
export function offeredQuestion(q, answer = null) {
  const retired = new Set((retiredOptions[q.question_id] ?? []).map(o => o.value));
  const all = withRetiredOptions(q);
  return all.options ? { ...all, options: all.options.filter(o => !retired.has(o.value) || o.value === answer?.value) } : all;
}

function questionFor(session, body, image, definition) {
  const id = createHash('sha256').update(`${session.session_id}:${image.image_id}:${definition.question_id}`).digest('hex').slice(0, 24);
  const side = body === 'eye' ? (image.view === 'left' ? '左眼' : image.view === 'right' ? '右眼' : '這隻眼') : '這張舌頭照片';
  return { ...definition, question_instance_id: `followup-${id}`, related_image_ids: [image.image_id], text: `${side}：${definition.text}` };
}
function findingOf(body, observations, feature) {
  const value = observations?.[feature];
  return body === 'tongue' && value && typeof value === 'object' ? value.finding : value;
}
export function questionsForFinding(session, body, image) {
  const rules = body === 'eye' ? eyeRules : tongueRules;
  // Two colours can share the same questions; ask them once.
  const definitions = new Set(Object.entries(rules).flatMap(([feature, questions]) => findingOf(body, image.observations, feature) === 'observed' ? questions : []));
  return [...definitions].map(definition => questionFor(session, body, image, definition));
}
export function baselineQuestion(session, body, image, feature) {
  return questionFor(session, body, image, onset('appearance_baseline', `${body === 'eye' ? '這隻眼' : '舌頭上的這個區域'}，平常就有這個外觀嗎？`));
}
