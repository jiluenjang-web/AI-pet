import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHealthAdviceUI } from '../public/health-advice.js';

// 只驗證完成畫面：報告按鈕、文字版收合，以及就醫提醒不能被收起來。
async function completed(report) {
  const nodes = new Map(), store = new Map();
  globalThis.document = { querySelector: s => { if (!nodes.has(s)) nodes.set(s, { dataset: {}, textContent: '', addEventListener() {} }); return nodes.get(s); } };
  globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) };
  const session = { session_id: 's', health_advice_request_id: 'r1' };
  store.set('ai-pet-health-advice-intent', JSON.stringify({ session_id: 's', payload: { health_advice_request_id: 'r1' } }));
  const ui = createHealthAdviceUI({ api: async () => ({ health_advice_request_id: 'r1', status: 'completed', report }), notice() {}, getSession: () => session, getPhotoBusy: () => false, refreshSession: async () => {}, onChange() {}, getLabel: () => '' });
  await ui.restore();
  return { nodes, ui };
}

test('a normal report puts the report button first and folds the text version', async () => {
  const { nodes, ui } = await completed('【健康狀態】\n平穩');
  assert.equal(nodes.get('#health-report-link').hidden, false); assert.equal(nodes.get('#health-report-link').href, '/report.html?id=r1');
  assert.equal(nodes.get('#health-text').open, false); assert.equal(nodes.get('#health-text-body').textContent, '【健康狀態】\n平穩');
  assert.equal(nodes.get('#latest-report').hidden, true);
  ui.reset(); assert.equal(nodes.get('#latest-report').hidden, false, 'the report stays reachable after leaving the result');
  await ui.restore(); assert.equal(nodes.get('#latest-report').href, '/report.html?id=r1');
});

test('a see-a-vet-now report, or an unknown format, is never folded away', async () => {
  for (const text of ['【建議盡快就醫】\n・整天沒進食', '沒有標題的報告']) assert.equal((await completed(text)).nodes.get('#health-text').open, true);
  assert.match((await completed('【健康狀態】\n平穩\n\n【建議近期安排看診】\n・口臭')).nodes.get('#health-message').textContent, /留意的提醒/);
});
