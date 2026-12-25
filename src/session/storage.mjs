import { intakeVersion } from '../questionnaire/intake.mjs';
import { randomUUID } from 'node:crypto';
import { readdir, unlink } from 'node:fs/promises';
import { join, resolve, dirname, sep } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { assert } from '../validation.mjs';
import { generalQuestion, identity } from '../questionnaire/templates.mjs';
import { packageOf } from './aggregate.mjs';
import { openDatabase } from './database.mjs';
import { versionedPhotoResults } from './photos.mjs';

// File/object key order is not a content change. Questionnaire answer order is not meaningful.
function versionedContent(s) {
  return { pet_id: s.pet_id, species: s.species, image_results: s.image_results, photo_results: versionedPhotoResults(s),
    general_response: s.general_response,
    followup_answers: [...s.followup_answers].sort((a, b) => a.question_instance_id.localeCompare(b.question_instance_id)) };
}

export async function removeLegacySessions(directory) {
  const root = resolve(directory);
  let files;
  try { files = await readdir(root, { withFileTypes: true }); }
  catch (error) { if (error.code === 'ENOENT') return; throw error; }
  for (const file of files) {
    // Deliberately non-recursive: never touch research, migrations or arbitrary files.
    if (!file.isFile() || !/^[a-f0-9-]{36}\.json$/i.test(file.name)) continue;
    const target = resolve(root, file.name);
    assert(dirname(target) === root && target.startsWith(root + sep), '舊資料清理路徑不合法。');
    await unlink(target);
  }
}

export function createSessionStore(directory, { now = () => new Date() } = {}) {
  const db = openDatabase(join(directory, 'ai-pet.sqlite'));
  const queues = new Map();
  const validId = id => typeof id === 'string' && /^[a-f0-9-]{36}$/i.test(id);
  const get = db.prepare('SELECT * FROM sessions WHERE session_id = ?');
  const update = db.prepare('UPDATE sessions SET session_version=?, pet_id=?, species=?, data_json=?, updated_at=? WHERE session_id=? AND data_json=?');
  function load(id) {
    assert(validId(id), '檢查 ID 不合法。');
    const row = get.get(id);
    assert(row, '找不到這次檢查。', 'session_not_found', 404);
    return row;
  }
  return {
    db,
    async create({ pet_id, species, intake_version }) {
      assert(typeof pet_id === 'string' && /^[\w.:-]{1,128}$/.test(pet_id), '寵物 ID 格式不正確。');
      assert(['dog', 'cat'].includes(species), '請先確認物種（狗或貓）。');
      const timestamp = now().toISOString();
      const s = { pet_id, session_id: randomUUID(), species, created_at: timestamp, image_results: [], followup_answers: [], answer_archive: [], questions: [], image_analysis_operations: [] };
      s.general_response = { ...identity(s, 'general'), answers: [{ question_id: 'species', question_instance_id: generalQuestion(s).question_instance_id, answer_state: 'answered', value: species }] };
      if (intake_version !== undefined) {
        assert(intake_version===intakeVersion, '不支援的問卷版本。');
        s.intake=true;
        s.general_response.questionnaire_version=intakeVersion;
      }
      packageOf(s);
      db.prepare('INSERT INTO sessions VALUES (?, 1, ?, ?, ?, ?, ?)').run(s.session_id, pet_id, species, JSON.stringify(s), timestamp, timestamp);
      return { ...s, session_version: 1 };
    },
    async run(id, action = null, { atomic = false } = {}) {
      const previous = queues.get(id) ?? Promise.resolve();
      const task = previous.catch(() => {}).then(async () => {
        if (atomic) db.exec('BEGIN IMMEDIATE');
        try {
          const row = load(id);
          const s = { ...JSON.parse(row.data_json), session_version: row.session_version };
          if (action) {
            const before = versionedContent(structuredClone(s));
            const actionResult = action(s);
            if (atomic) assert(!actionResult?.then, '原子資料操作不能等待外部服務。');
            else await actionResult;
            packageOf(s);
            const changed = !isDeepStrictEqual(before, versionedContent(s));
            // Version is owned by this store, not by callers mutating the state object.
            s.session_version = row.session_version + (changed ? 1 : 0);
            const { session_version, ...state } = s;
            const serialized = JSON.stringify(state);
            if (serialized !== row.data_json || changed) {
              const result = update.run(session_version, s.pet_id, s.species, serialized, now().toISOString(), id, row.data_json);
              assert(result.changes === 1, '資料已更新，請重新載入。', 'session_version_conflict', 409);
            }
          }
          if (atomic) db.exec('COMMIT');
          return s;
        } catch (error) { if (atomic) db.exec('ROLLBACK'); throw error; }
      });
      queues.set(id, task);
      try { return await task; } finally { if (queues.get(id) === task) queues.delete(id); }
    },
    async recoverInterrupted() {
      for (const { session_id } of db.prepare('SELECT session_id FROM sessions').all()) {
        await this.run(session_id, s => {
          for (const op of s.image_analysis_operations ?? []) if (op.is_analyzing) {
            op.is_analyzing = false;
            op.last_error = { code: 'image_analysis_interrupted', message: '照片辨識因服務重啟而中斷，請重試。' };
          }
        });
      }
    },
    async close() { await Promise.allSettled([...queues.values()]); db.close(); },
  };
}
