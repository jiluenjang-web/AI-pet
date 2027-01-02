import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createAppServer } from '../src/server.mjs';
import { patternNotes } from '../src/health-advice/pattern-notes.mjs';
import { png } from './helpers.mjs';

const json = value => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(value) });
// 起一個真的 Node 服務，搭配只會收件和回報告的假 Python 服務。
async function fixture(t) {
  const reports = new Map(), directory = await mkdtemp(join(tmpdir(), 'ai-pet-report-'));
  const python = createServer(async (req, res) => {
    const chunks = []; for await (const chunk of req) chunks.push(chunk);
    const id = req.method === 'GET' ? decodeURIComponent(req.url.split('/')[3]) : JSON.parse(Buffer.concat(chunks)).health_advice_request_id;
    const found = req.method === 'GET' ? reports.get(id) : { health_advice_request_id: id };
    res.writeHead(req.method === 'POST' ? 202 : found ? 200 : 404, { 'Content-Type': 'application/json' }).end(JSON.stringify(found ?? {}));
  });
  await new Promise(r => python.listen(0, '127.0.0.1', r));
  const app = createAppServer({ dataDir: directory, logger: { error() {} }, healthAdviceBaseUrl: `http://127.0.0.1:${python.address().port}` });
  await app.ready; await new Promise(r => app.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${app.address().port}`;
  t.after(async () => { app.closeAllConnections(); await new Promise(r => app.close(r)); await app.storageClosed; python.closeAllConnections(); await new Promise(r => python.close(r)); await rm(directory, { recursive: true, force: true }); });
  const s = await (await fetch(base + '/api/sessions', json({ pet_id: 'cat-1', species: 'cat', intake_version: 'general-intake-v1' }))).json();
  const session = `${base}/api/sessions/${s.session_id}`;
  const form = new FormData(); form.set('mode', 'mock');
  form.set('metadata', JSON.stringify({ pet_id: s.pet_id, session_id: s.session_id, species: 'cat', body_part: 'tongue', images: [{ image_id: 'tongue' }] }));
  form.set('image:tongue', new File([png()], 'photo.png', { type: 'image/png' }));
  assert.equal((await fetch(session + '/images', { method: 'POST', body: form })).status, 200);
  const save = async values => {
    const answers = s.layout.filter(f => f.id in values).map(f => ({ question_id: f.id, question_instance_id: s.general_questions.questions.find(q => q.question_id === f.id).question_instance_id, value: values[f.id], answer_state: values[f.id] === null ? 'unknown' : 'answered', edited_at: Date.now() }));
    const response = await fetch(session + '/answers', json({ ...s.package.questionnaire_responses[0], answers })); assert.equal(response.status, 200); return response.json();
  };
  const required = Object.fromEntries(s.layout.filter(f => f.required && f.id !== 'species').map(f => [f.id, null]));
  let current = await save({ ...required, pet_name: '小花', age: '3y5m:estimated', weight_kg: 4.2, skin_coat: ['itchy'], appetite: 'same' });
  return {
    base, reports, save: async values => { current = await save(values); },
    create: async id => assert.equal((await fetch(base + '/api/health-advice-requests', json({ health_advice_request_id: id, source: { use_previous_snapshot: false, session_id: s.session_id, session_version: current.session_version } }))).status, 201),
    finish: async (id, body = { status: 'completed', report: '文字報告' }) => assert.equal((await fetch(`${base}/api/health-advice-requests/${id}/status`, json({ health_advice_request_id: id, ...body }))).status, 200),
    view: id => fetch(`${base}/api/health-advice-requests/${id}/report-view`),
  };
}
const result = changes => ({ status: 'ok', health_status: { summary: '摘要', patterns: [{ name: '血熱生風', confidence: '中', evidence: ['皮膚很癢'], sources: ['A-1', 'A-9'] }] }, diet_advice: [{ advice: '建議', reason: '原因', sources: ['A-1'] }],
  products: [{ product_id: 'RC-C-4071', name: '濕糧', reason: '皮膚', caution: '', url: 'https://example.com/a' }, { product_id: 'x', name: '壞連結', reason: '', caution: '', url: 'javascript:alert(1)' }],
  warnings: ['注意'], vet_visit: ['軟便'], reminders: [], disclaimer: '僅供參考', sources: [{ chunk_id: 'A-1', source: 'Wynn SG, Marsden S (2003). Manual of Natural Veterinary Medicine: Science and Tradition. Mosby, ISBN 1.', section: '皮膚病 > 血熱' }], debug: { plan: 'secret' }, ...changes });

test('report view joins the snapshot with the stored analysis and leaves out internals', async t => {
  const f = await fixture(t); await f.create('r1');
  assert.equal((await f.view('r1')).status, 409); assert.equal((await f.view('nope')).status, 404);
  f.reports.set('r1', { health_advice_request_id: 'r1', result: result({ diet_note: '可以維持原本的飲食。' }), data_notes: ['年齡是飼主估計的。'] });
  await f.finish('r1');
  const raw = await (await f.view('r1')).text(), view = JSON.parse(raw);
  assert.ok(!raw.includes('secret') && !raw.includes('javascript:'));
  assert.equal(view.pet.name, '小花'); assert.deepEqual(view.pet.facts, ['貓', '3 歲 5 個月（估計）', '4.2 公斤']);
  assert.deepEqual(view.answers.slice(0, 3), [{ label: '24 小時內的緊急狀況', value: '不確定' }, { label: '皮膚與毛髮', value: '很癢' }, { label: '食慾', value: '和平常一樣' }]);
  assert.equal(view.photos[0].title, '舌頭'); assert.ok(view.photos[0].seen.length);
  assert.equal((await fetch(f.base + view.photos[0].src)).status, 200);
  assert.deepEqual(view.analysis.patterns[0].sources, ['皮膚病 > 血熱（Manual of Natural Veterinary Medicine: Science and Tradition）']);
  assert.equal(view.analysis.patterns[0].explain, patternNotes['血熱生風']); assert.equal(view.analysis.products[0].form, '濕糧');
  assert.deepEqual(view.analysis.products.map(p => p.name), ['皇家 HS33W 亮毛貓主食濕糧', '壞連結']); assert.equal(view.analysis.diet_note, '可以維持原本的飲食。');
  assert.deepEqual(view.analysis.vet_visit, ['軟便']); assert.deepEqual(view.analysis.visit_details, []); assert.deepEqual(view.notes, ['年齡是飼主估計的。']); assert.equal(view.text, '');
});
test('the answers include what a vet will ask about', async t => {
  const f = await fixture(t);
  await f.save({ history: 'yes', history_notes: '心臟病', medications: ['oral'], medication_notes: '利尿劑', food_allergies: ['beef'], emergency_signs: ['none'] });
  await f.create('vet'); await f.finish('vet');
  const said = Object.fromEntries((await (await f.view('vet')).json()).answers.map(a => [a.label, a.value]));
  assert.deepEqual(['24 小時內的緊急狀況', '食物過敏', '確診疾病、外傷或手術', '病史說明', '30 天內用藥', '用藥說明'].map(k => said[k]), ['以上都沒有', '牛肉', '有', '心臟病', '口服藥', '利尿劑']);
});
test('referral reaches the page without advice, and the text report is the fallback', async t => {
  const f = await fixture(t); await f.create('urgent');
  f.reports.set('urgent', { health_advice_request_id: 'urgent', data_notes: [], result: { status: 'referral', health_status: { summary: '就醫', patterns: [] }, diet_advice: [], products: [], warnings: ['嘔吐：請盡快帶寵物就醫。'], disclaimer: '僅供參考' } });
  await f.finish('urgent');
  const urgent = await (await f.view('urgent')).json();
  assert.equal(urgent.analysis.status, 'referral'); assert.deepEqual([urgent.analysis.diet, urgent.analysis.products, urgent.analysis.patterns], [[], [], []]);
  assert.deepEqual([urgent.analysis.urgent, urgent.analysis.warnings], [[], ['嘔吐：請盡快帶寵物就醫。']]);   // 舊報告沒有 urgent
  const old = f.reports.get('urgent'), item = { finding: '嘔吐', basis: '問卷的回答', possible: '腸胃疾病', why: '會脫水。', advice: '', care: '不要禁水。' };
  const detail = url => ({ name: '胰臟炎', text: '會吐。', sources: [{ name: '手冊', url }] });
  f.reports.set('urgent', { ...old, result: { ...old.result, urgent: [{ ...item, details: [detail('https://example.com/b'), detail('javascript:alert(1)')], sources: [{ name: '手冊', url: 'https://example.com/a' }, { name: '壞連結', url: 'javascript:alert(1)' }] }] } });
  assert.deepEqual((await (await f.view('urgent')).json()).analysis.urgent, [{ ...item, details: [detail('https://example.com/b'), detail('')], sources: [{ name: '手冊', url: 'https://example.com/a' }, { name: '壞連結', url: '' }] }]);
  for (const broken of [undefined, { health_advice_request_id: 'other', result: result() }]) {
    if (broken) f.reports.set('urgent', broken); else f.reports.delete('urgent');
    const view = await (await f.view('urgent')).json();
    assert.equal(view.analysis, null); assert.equal(view.text, '文字報告'); assert.equal(view.pet.name, '小花');
  }
});
test('an old report keeps the answers it was made from', async t => {
  const f = await fixture(t); await f.create('first'); await f.finish('first');
  await f.save({ weight_kg: 5 }); await f.create('second'); await f.finish('second');
  const view = await (await f.view('first')).json();
  assert.ok(view.pet.facts.includes('4.2 公斤')); assert.deepEqual(view.versions.map(v => v.id), ['first', 'second']);
});
test('every pattern has an explanation, and the page files are served', async t => {
  const names = (await readFile(new URL('../src/petrag/vocab/patterns.txt', import.meta.url), 'utf8')).split('\n').map(x => x.trim()).filter(x => x && !x.startsWith('#'));
  assert.deepEqual(Object.keys(patternNotes).sort(), names.sort());
  const f = await fixture(t);
  for (const [path, type] of [['/report.html', 'text/html'], ['/report.js', 'text/javascript'], ['/report.css', 'text/css'], ['/fonts/report-kai.woff2', 'font/woff2']]) {
    const response = await fetch(f.base + path); assert.equal(response.status, 200); assert.ok(response.headers.get('content-type').startsWith(type)); await response.arrayBuffer();
  }
});
