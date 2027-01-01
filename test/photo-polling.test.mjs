import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';

// Exercise the real frontend polling code without a browser or DOM dependencies.
const source = (await readFile(new URL('../public/app.js', import.meta.url), 'utf8'))
  .split('const photoViewer =')[0].replace(/^import .*;\r?\n/gm, '');
function harness(respond, awaitingHttp = true) {
  const calls = [], notices = [], problems = [];
  const context = { console, setTimeout: () => 1, clearTimeout() {},
    async fetch(path) { calls.push(path); return respond(path); },
    notices, problems,
  };
  runInNewContext(source + `
    render = () => {}; renderResults = () => {}; updatePhotoControls = () => {};
    schedulePhotoPoll = () => {}; notice = (message) => notices.push(message); photoProblem = (body, text) => problems.push([body, text]);
    session = { session_id: 'session', session_version: 1, photos: [], package: { image_results: [] } };
    globalThis.poll = pollPhotos;
    globalThis.jobs = localPhotoJobs;
    globalThis.getSession = () => session;
  `, context);
  context.jobs.set('new-photo', { session_id: 'session', image_id: 'new-photo', body_part: 'tongue', awaitingHttp });
  return { ...context, calls, notices, problems };
}
function session(photos = []) { return { session_id: 'session', session_version: 1, photos, package: { image_results: [] } }; }
function reply(data, status = 200) { return { ok: status < 400, status, async json() { return data; } }; }

test('pending multipart upload polls session only, never a nonexistent image status', async () => {
  const h = harness(() => reply(session())); await h.poll();
  assert.deepEqual(h.calls, ['/api/sessions/session']);
  assert.equal(h.jobs.has('new-photo'), true); assert.equal(h.notices.length, 0);
});

test('registered photo starts status checks and restores server state for cancellation', async () => {
  const photo = { image_id: 'new-photo', body_part: 'tongue', is_analyzing: true, result: null, last_error: null };
  const h = harness(path => reply(path.endsWith('/analysis-status') ? { session_id: 'session', image_id: 'new-photo', is_analyzing: true, last_error: null } : session([photo])));
  await h.poll(); assert.equal(h.calls.length, 2);
  assert.equal(h.calls[1], '/api/sessions/session/images/new-photo/analysis-status');
  assert.equal(h.getSession().photos[0].is_analyzing, true);
});

test('disconnected upload absent from saved session stops retrying an unregistered UUID', async () => {
  const h = harness(() => reply(session()), false); await h.poll();
  assert.deepEqual(h.calls, ['/api/sessions/session']); assert.equal(h.jobs.size, 0);
  assert.match(h.notices[0], /未確認照片上傳成功/);
 assert.deepEqual(h.problems.map(x => x[0]), ['tongue']);
});

test('session connection failure preserves pending work and does not query image status', async () => {
  const h = harness(() => { throw new Error('offline'); }, false); await h.poll();
  assert.equal(h.jobs.size, 1); assert.equal(h.calls.length, 1); assert.match(h.notices[0], /連線中斷/);
});
