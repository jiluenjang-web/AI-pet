// 報告頁用的唯讀資料。只讀既有的快照和 Python 已存好的報告，不寫入任何東西，也不改變交接流程。
import { readFile } from 'node:fs/promises';
import { assert, InputError } from '../validation.mjs';
import { intakeQuestions, retiredQuestions } from '../questionnaire/intake.mjs';
import { questionsForFinding, withRetiredOptions } from '../questionnaire/templates.mjs';
import { fields } from '../vision/features.mjs';
import { patternNotes, reviewed } from './pattern-notes.mjs';

const regionLabels = { tip: '舌尖', body: '舌中段', root: '舌根' };
const statusNotes = { retake_required: '照片需要重拍，這次沒有判讀。', unable_to_assess: '照片無法判讀。', processing_failed: '照片處理失敗，這次沒有判讀。' };
// 問診區塊的題目與短標題，依顯示順序。沒回答或跳過的不顯示，不確定只有 medical 的題目顯示。
const asked = { emergency_signs: '24 小時內的緊急狀況', skin_coat: '皮膚與毛髮', ear_airway: '耳朵與口鼻', appetite: '食慾', hours_since_meal: '上次進食', water_intake: '飲水量', stool: '糞便', urination: '排尿', vomiting_days: '過去 7 天嘔吐', vomiting_24h: '24 小時內嘔吐', energy: '精神', behavior: '行為變化', temperature_preference: '常休息的地方', weight_trend: '一個月內的體重', diet: '主食', ration: '主食內容與份量', food_allergies: '食物過敏', history: '確診疾病、外傷或手術', history_notes: '病史說明', medications: '30 天內用藥', medication_notes: '用藥說明', reactions: '曾有不良反應', reaction_notes: '不良反應說明', vaccination: '接種過疫苗', vaccine_date: '最近接種日期', vaccine_notes: '疫苗名稱', concern: '飼主最想記錄的事', notes: '其他補充' };
// 獸醫會問的題目：飼主選了不確定也要寫出來，不能看起來像沒問。
const medical = new Set(['emergency_signs', 'food_allergies', 'history', 'medications', 'reactions', 'vaccination']);
// 追問的時間分成 14 天內和超過 14 天，只描述時間長短，不是診斷。舊選項分不出是哪一邊，不加說明。
const shorter = '較短期的變化', longer = '持續較久的狀況';
const durations = { today: shorter, within_14_days: shorter, changed_within_14_days: shorter, over_14_days: longer, changed_over_14_days: longer };
const list = value => Array.isArray(value) ? value : [];
const text = value => typeof value === 'string' ? value : '';
const texts = value => list(value).filter(x => typeof x === 'string' && x);

// 名稱從商品表拿，加上廠牌之前就存好的舊報告也會顯示廠牌。
let catalog;
async function productOf(id) {
  catalog ??= readFile(new URL('../../data/products/products.json', import.meta.url), 'utf8')
    .then(raw => new Map(JSON.parse(raw).map(p => [p.product_id, p]))).catch(() => new Map());
  return (await catalog).get(id) ?? {};
}
function show(question, answer) {
  if (question.question_id === 'age') {
    const [, years, months, precision] = /^(\d+)y(\d+)m:(\w+)$/.exec(answer.value) ?? [];
    return years === undefined ? '' : `${years} 歲 ${months} 個月${precision === 'estimated' ? '（估計）' : ''}`;
  }
  const value = [answer.value].flat().map(v => question.options?.find(o => o.value === v)?.label ?? String(v)).join('、');
  return question.unit ? `${value} ${question.unit === 'kg' ? '公斤' : question.unit}` : value;
}
function owner(session, species) {
  const [general, followup] = ['general', 'followup'].map(id => session.questionnaire_responses.find(r => r.questionnaire_id === id)?.answers ?? []);
  const questions = new Map([...intakeQuestions(session), ...retiredQuestions].map(q => [q.question_id, q]));
  const said = id => {
    const answer = general.find(a => a.question_id === id && a.answer_state === 'answered');
    if (answer && questions.has(id)) return show(questions.get(id), answer);
    return medical.has(id) && general.some(a => a.question_id === id && a.answer_state === 'unknown') ? '不確定' : '';
  };
  const neutered = said('neutered');
  const facts = [species === 'cat' ? '貓' : '狗', said('breed'), [said('sex'), neutered].filter(Boolean).join('，'), said('age'), said('weight_kg')].filter(Boolean);
  const answers = Object.entries(asked).map(([id, label]) => ({ label, value: said(id) })).filter(x => x.value);
  // 照片追問：題目由照片特徵決定，用同一份固定題庫找回題目文字。
  const followups = new Map(session.image_results.flatMap(b => b.images.filter(i => i.status === 'ok').flatMap(i => questionsForFinding(session, b.body_part, i))).map(q => [q.question_instance_id, q]));
  for (const a of followup) {
    const q = followups.get(a.question_instance_id);
    if (q && a.answer_state === 'answered' && a.value !== 'unknown') answers.push({ label: q.text, value: [show(withRetiredOptions(q), a), durations[a.value]].filter(Boolean).join('，') });
  }
  return { pet: { name: said('pet_name'), facts }, answers };
}
function photos(session) {
  return session.image_results.flatMap(block => block.images.map(image => {
    const labels = fields(block.body_part), seen = [], unclear = [];
    for (const [key, value] of Object.entries(image.status === 'ok' ? image.observations ?? {} : {})) {
      const finding = typeof value === 'string' ? value : value.finding;
      const regions = list(value.regions).map(r => regionLabels[r]).filter(Boolean).join('、');
      if (finding === 'observed') seen.push((labels[key] ?? key) + (regions ? `（${regions}）` : ''));
      if (finding === 'unknown') unclear.push(labels[key] ?? key);
    }
    return {
      title: block.body_part === 'tongue' ? '舌頭' : image.view === 'left' ? '左眼' : '右眼',
      src: `/api/sessions/${encodeURIComponent(session.session_id)}/images/${encodeURIComponent(image.image_id)}`,
      seen, unclear, note: statusNotes[image.status] ?? '',
    };
  }));
}
// 「作者 (年份). 書名. 出版社、ISBN、各章…」只留到書名。
const bookOf = source => /^.+?\(\d{4}\)\.\s+(.+?)\./.exec(source)?.[1] ?? source.split(/[（(]/)[0];
const links = value => list(value).map(s => ({ name: text(s.name), url: /^https:\/\//.test(s.url) ? s.url : '' }));
// 就醫提醒的每一項：發現、依據、可能的問題、注意事項、詳細說明、出處。
const causes = value => list(value).map(u => ({ finding: text(u.finding), basis: text(u.basis), possible: text(u.possible), why: text(u.why), advice: text(u.advice), care: text(u.care),
  details: list(u.details).map(d => ({ name: text(d.name), text: text(d.text), sources: links(d.sources) })), sources: links(u.sources) }));
async function analysis(result) {
  const sources = new Map(list(result.sources).map(s => [s.chunk_id, `${text(s.section)}（${bookOf(text(s.source))}）`]));
  const cite = ids => [...new Set(texts(ids).map(id => sources.get(id)).filter(Boolean))];
  return {
    status: result.status,
    summary: text(result.health_status?.summary),
    patterns: list(result.health_status?.patterns).map(p => ({ name: text(p.name), confidence: text(p.confidence), evidence: texts(p.evidence), explain: patternNotes[p.name] ?? '', sources: cite(p.sources) })),
    diet: list(result.diet_advice).map(a => ({ advice: text(a.advice), reason: text(a.reason), sources: cite(a.sources) })),
    diet_note: text(result.diet_note),
    products: await Promise.all(list(result.products).map(async p => { const item = await productOf(p.product_id); return { name: text(item.display_name) || text(p.name), form: text(item.form), reason: text(p.reason), caution: text(p.caution), url: /^https:\/\//.test(p.url) ? p.url : '' }; })),
    urgent: causes(result.urgent), visit_details: causes(result.visit_details),
    warnings: texts(result.warnings), reminders: texts(result.reminders), vet_visit: texts(result.vet_visit), disclaimer: text(result.disclaimer),
  };
}
/** Python 沒開、沒有這筆或格式不符時回 null，報告頁改顯示原本的純文字報告。 */
async function fetchReport(baseUrl, id, fetchImpl, timeoutMs) {
  try {
    const response = await fetchImpl(new URL(`/api/health-advice-requests/${encodeURIComponent(id)}/report`, baseUrl), { signal: AbortSignal.timeout(timeoutMs), redirect: 'error' });
    if (!response.ok) return null;
    const data = await response.json();
    return data?.health_advice_request_id === id && ['ok', 'referral'].includes(data.result?.status) ? data : null;
  } catch { return null; }
}
export async function reportView({ db, baseUrl, id, fetchImpl = fetch, timeoutMs = 5000 }) {
  const row = db.prepare('SELECT r.*, s.species FROM health_advice_requests r JOIN sessions s USING(session_id) WHERE health_advice_request_id=?').get(id);
  if (!row) throw new InputError('找不到指定的健康建議請求。', 'health_advice_request_not_found', 404);
  assert(row.status === 'completed', '這次分析還沒有完成的報告。', 'report_not_ready', 409);
  const session = JSON.parse(row.snapshot_json);
  const data = await fetchReport(baseUrl, id, fetchImpl, timeoutMs);
  const result = data && await analysis(data.result);
  return {
    health_advice_request_id: id, created_at: row.created_at,
    ...owner(session, row.species), photos: photos(session),
    analysis: result, notes: data ? texts(data.data_notes) : [], text: result ? '' : row.report ?? '',
    explain_reviewed: reviewed,
    versions: db.prepare("SELECT health_advice_request_id AS id, created_at FROM health_advice_requests WHERE session_id=? AND status='completed' ORDER BY rowid").all(row.session_id),
  };
}
