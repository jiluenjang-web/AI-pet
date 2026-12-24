import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, readFile, rm, access } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createSessionStore, removeLegacySessions } from '../src/session/storage.mjs';
import { packageOf, publicSession } from '../src/session/aggregate.mjs';

async function fixture(t) {
  const directory = await mkdtemp(join(tmpdir(), 'ai-pet-storage-'));
  let store = createSessionStore(directory);
  t.after(async () => { await store.close(); await rm(directory, { recursive: true, force: true }); });
  return { directory, get store() { return store; }, async reopen() { await store.close(); store = createSessionStore(directory); } };
}

test('SQLite keeps sessions, versions and operation state across reopen without leaking internals', async t => {
  const f = await fixture(t);
  const s = await f.store.create({ pet_id: 'pet-test', species: 'dog' });
  assert.equal(s.session_version, 1);
  assert.equal(publicSession(s).session_version, 1);
  const saved = await f.store.run(s.session_id, state => {
    state.image_analysis_operations.push({ image_id: 'img-1', is_analyzing: true, last_error: null });
  });
  assert.equal(saved.session_version, 1);
  await f.reopen();
  await f.store.recoverInterrupted();
  const restored = await f.store.run(s.session_id);
  assert.equal(restored.session_version, 1);
  assert.equal(restored.image_analysis_operations[0].is_analyzing, false);
  assert.equal(restored.image_analysis_operations[0].last_error.code, 'image_analysis_interrupted');
  assert.equal('image_analysis_operations' in packageOf(restored), false);
  assert.equal('session_version' in packageOf(restored), false);
  assert.equal('image_analysis_operations' in publicSession(restored), false);
});

test('versions change only with successfully saved content; no-op, errors and internal state do not increment', async t => {
  const { store } = await fixture(t);
  const s = await store.create({ pet_id: 'pet-test', species: 'cat' });
  assert.equal((await store.run(s.session_id, () => {})).session_version, 1);
  const change = state => { Object.assign(state.general_response.answers[0], { answer_state: 'unknown', value: null }); };
  assert.equal((await store.run(s.session_id, change)).session_version, 2);
  assert.equal((await store.run(s.session_id, change)).session_version, 2);
  await assert.rejects(store.run(s.session_id, state => { state.general_response.answers = []; throw Error('save aborted'); }));
  assert.equal((await store.run(s.session_id)).session_version, 2);
  // A database constraint failure must atomically preserve the previous JSON and version.
  await assert.rejects(store.run(s.session_id, state => { state.species = 'invalid'; }));
  const after = await store.run(s.session_id);
  assert.equal(after.species, 'cat'); assert.equal(after.session_version, 2);
  const row = store.db.prepare('SELECT * FROM sessions WHERE session_id=?').get(s.session_id);
  assert.equal(JSON.parse(row.data_json).species, row.species);
});

test('queued edits merge and independent SQLite connections cannot silently overwrite an edit', async t => {
  const f = await fixture(t); const store = f.store;
  const s = await store.create({ pet_id: 'pet-test', species: 'dog' });
  await Promise.all([store.run(s.session_id, async state => { await new Promise(r => setTimeout(r, 5)); state.first_internal = true; }), store.run(s.session_id, state => { state.second_internal = true; })]);
  assert.equal((await store.run(s.session_id)).first_internal, true);
  const other = createSessionStore(f.directory);
  try {
    await assert.rejects(store.run(s.session_id, async state => { state.first_internal = false; await other.run(s.session_id, x => { x.external_internal = true; }); }), { code: 'session_version_conflict' });
    assert.equal((await store.run(s.session_id)).external_internal, true);
  } finally { await other.close(); }
});

test('database has exactly three domain tables and enforces immutable snapshots and one active request', async t => {
  const { store } = await fixture(t); const db = store.db;
  assert.deepEqual(db.prepare("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").all().map(x => x.name), ['health_advice_requests','images','sessions']);
  for (const [name, count] of [['sessions',7],['health_advice_requests',10],['images',5]]) assert.equal(db.prepare(`PRAGMA table_info(${name})`).all().length, count);
  const s = await store.create({ pet_id: 'pet-test', species: 'dog' });
  const insert = db.prepare('INSERT INTO health_advice_requests(health_advice_request_id,session_id,snapshot_json,created_at) VALUES (?,?,?,?)');
  insert.run('r1', s.session_id, JSON.stringify(packageOf(s)), s.created_at);
  assert.throws(() => insert.run('r2', s.session_id, '{}', s.created_at));
  assert.throws(() => db.prepare('UPDATE health_advice_requests SET snapshot_json=? WHERE health_advice_request_id=?').run('{}','r1'));
  db.prepare("UPDATE health_advice_requests SET status='completed' WHERE health_advice_request_id='r1'").run();
  assert.throws(() => db.prepare("UPDATE health_advice_requests SET status='cancelled' WHERE health_advice_request_id='r1'").run());
  insert.run('r2', s.session_id, '{}', s.created_at);
  assert.throws(() => db.prepare('INSERT INTO images VALUES (?,?,?,?,?)').run('img','no-session',null,s.created_at,s.created_at));
});

test('legacy cleanup removes only direct UUID session JSON files, with no import or backup', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'ai-pet-legacy-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const legacy = join(directory,'sessions'); await mkdir(join(legacy,'nested'),{recursive:true}); await mkdir(join(directory,'migrations'));
  const name = '84258180-bdfa-48e9-963f-c6ed5665b701.json';
  for (const path of [join(legacy,name),join(legacy,'keep.txt'),join(legacy,'nested',name),join(directory,'migrations',name)]) await writeFile(path,'preserve');
  await removeLegacySessions(legacy);
  await assert.rejects(access(join(legacy,name)),{code:'ENOENT'});
  for (const path of [join(legacy,'keep.txt'),join(legacy,'nested',name),join(directory,'migrations',name)]) assert.equal(await readFile(path,'utf8'),'preserve');
});
