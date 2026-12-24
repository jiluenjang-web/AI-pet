import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { validate } from '../src/validation.mjs';

const requestSchema = 'health-advice-create-request';
const example = async name => JSON.parse(await readFile(new URL(`../contracts/examples/${name}.json`, import.meta.url), 'utf8'));

test('health advice creation accepts current session and previous snapshot examples', async () => {
  for (const name of ['health-advice-create-session', 'health-advice-create-snapshot']) {
    const value = await example(name);
    assert.equal(validate(requestSchema, value), value);
  }
});

test('health advice source requires a boolean and rejects mixed or incomplete sources', async () => {
  const current = await example('health-advice-create-session');
  const previous = await example('health-advice-create-snapshot');
  const invalidSources = [
    { ...current.source, use_previous_snapshot: 'false' },
    { ...previous.source, use_previous_snapshot: 1 },
    { session_id: 'session-abc', session_version: 4 },
    { use_previous_snapshot: false, session_id: 'session-abc' },
    { use_previous_snapshot: true },
    { ...current.source, health_advice_request_id: 'old-request' },
    { ...previous.source, session_version: 4 },
    { ...previous.source, session_id: 'session-abc' },
    ...[0, -1, 1.5, '4', null].map(session_version => ({ ...current.source, session_version })),
  ];
  for (const source of invalidSources) assert.throws(() => validate(requestSchema, { ...current, source }));
});

test('health advice creation rejects removed submission ID and source type fields', async () => {
  const current = await example('health-advice-create-session');
  const withoutId = structuredClone(current);
  delete withoutId.health_advice_request_id;
  for (const value of [
    withoutId,
    { ...current, health_advice_request_id: '' },
    { ...current, submission_id: 'old-submission' },
    { ...current, source: { type: 'session', session_id: 'session-abc', session_version: 4 } },
    { ...current, source: { ...current.source, type: 'session' } },
  ]) assert.throws(() => validate(requestSchema, value));
});

test('health advice creation response returns only the existing request ID', async () => {
  const value = await example('health-advice-create-response');
  validate('health-advice-create-response', value);
  assert.deepEqual(Object.keys(value), ['health_advice_request_id']);
  for (const invalid of [{}, { ...value, submission_id: 'old-submission' }, { health_advice_request_id: '' }]) {
    assert.throws(() => validate('health-advice-create-response', invalid));
  }
});
