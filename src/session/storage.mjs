import { randomUUID } from 'node:crypto';
import { mkdir, readFile, writeFile, rename } from 'node:fs/promises';
import { join } from 'node:path';
import { assert } from '../validation.mjs';
import { generalQuestion, identity } from '../questionnaire/templates.mjs';
import { packageOf } from './aggregate.mjs';
export function createSessionStore(directory) {
  const queues = new Map();
  const validId = id => /^[a-f0-9-]{36}$/i.test(id);
  const filename = id => { assert(validId(id), '檢查 ID 不合法。'); return join(directory, `${id}.json`); };
  async function save(s) { await mkdir(directory, { recursive: true }); const path = filename(s.session_id); const tmp = `${path}.${randomUUID()}.tmp`; await writeFile(tmp, JSON.stringify(s, null, 2), { encoding: 'utf8', mode: 0o600 }); await rename(tmp, path); }
  async function load(id) { try { return JSON.parse(await readFile(filename(id), 'utf8')); } catch (e) { if (e.code === 'ENOENT') { assert(false, '找不到這次檢查。', 'not_found', 404); } throw e; } }
  return {
    async create({ pet_id, species }) {
      assert(typeof pet_id === 'string' && /^[\w.:-]{1,128}$/.test(pet_id), '寵物 ID 格式不正確。');
      assert(['dog', 'cat'].includes(species), '請先確認物種（狗或貓）。');
      const s = { pet_id, session_id: randomUUID(), species, created_at: new Date().toISOString(), image_results: [], followup_answers: [], answer_archive: [], questions: [] };
      s.general_response = { ...identity(s, 'general'), answers: [{ question_id: 'species', question_instance_id: generalQuestion(s).question_instance_id, answer_state: 'answered', value: species }] };
      await save(s); return s;
    },
    async run(id, action = null) {
      const previous = queues.get(id) ?? Promise.resolve();
      const task = previous.catch(() => {}).then(async () => { const s = await load(id); if (action) { await action(s); packageOf(s); await save(s); } return s; });
      queues.set(id, task);
      try { return await task; } finally { if (queues.get(id) === task) queues.delete(id); }
    },
  };
}
