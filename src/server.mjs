import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { validate, assert, InputError } from './validation.mjs';
import { analyzeImage } from './vision/analyze.mjs';
import { fields } from './vision/features.mjs';
import { createSessionStore, removeLegacySessions } from './session/storage.mjs';
import { createImageStore, validatePhoto } from './session/images.mjs';
import { publicSession, packageOf } from './session/aggregate.mjs';
import { refreshQuestions } from './questionnaire/selection.mjs';
import { acceptAnswers } from './questionnaire/answers.mjs';
const maxBody = 31 * 1024 * 1024;
function json(res, status, data) { res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' }); res.end(JSON.stringify(data)); }
async function bytes(req, limit) { let size = 0; const chunks = []; for await (const c of req) { size += c.length; if (size > limit) throw new InputError('請求資料太大。', 'request_too_large', 413); chunks.push(c); } return Buffer.concat(chunks); }
async function readJson(req) { assert(/^application\/json\b/i.test(req.headers['content-type'] ?? ''), '請傳送 JSON。', 'invalid_request', 415); try { return JSON.parse((await bytes(req, 256 * 1024)).toString('utf8')); } catch (e) { if (e instanceof InputError) throw e; throw new InputError('JSON 格式不正確。'); } }
const staticFiles = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };
export function createAppServer({ dataDir = fileURLToPath(new URL('../data', import.meta.url)), apiKey = process.env.GEMINI_API_KEY?.trim(), model = process.env.GEMINI_VISION_MODEL?.trim(), analyze = analyzeImage, logger = console, now = () => new Date(), cleanupIntervalMs = 60 * 60 * 1000 } = {}) {
  const store = createSessionStore(dataDir, { now });
  const originals = createImageStore({ db: store.db, directory: dataDir, repoRoot: fileURLToPath(new URL('../', import.meta.url)), now, logger });
  const ready = (async () => {
    await removeLegacySessions(resolve(dataDir, 'sessions'));
    await store.recoverInterrupted();
    await originals.cleanup();
  })();
  // Attach a handler immediately so startup failure cannot become an unhandled rejection.
  ready.catch(error => logger.error?.(`儲存初始化失敗: ${error.code || error.message}`));
  const cleanupTimer = setInterval(() => { ready.then(() => originals.cleanup()).catch(error => logger.error?.(`原圖清理失敗: ${error.code || error.message}`)); }, cleanupIntervalMs);
  cleanupTimer.unref();
  const server = createServer(async (req, res) => {
    const requestId = randomUUID();
    try {
      await ready;
      const url = new URL(req.url, 'http://localhost');
      const path = url.pathname;
      if (req.method !== 'GET') {
        const origin = req.headers.origin;
        assert(!origin || origin === `http://${req.headers.host}`, '請從本機 App 送出資料。', 'invalid_origin', 403);
      }
      if (req.method === 'GET' && path === '/api/config') return json(res, 200, { live_available: Boolean(apiKey && model), labels: { eye: fields('eye'), tongue: fields('tongue') }, questionnaire_mode: 'demo' });
      if (req.method === 'POST' && path === '/api/sessions') { const payload = await readJson(req); assert(payload && typeof payload === 'object' && !Array.isArray(payload), '請提供物種與寵物資料。'); return json(res, 201, publicSession(await store.create(payload))); }
      const originalRoute = path.match(/^\/api\/sessions\/([a-f0-9-]{36})\/images\/([\w-]{1,80})$/i);
      if (req.method === 'GET' && originalRoute) {
        const { buffer, mime } = await originals.read(originalRoute[1], originalRoute[2]);
        res.writeHead(200, { 'Content-Type': mime, 'Content-Length': buffer.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
        return res.end(buffer);
      }
      const route = path.match(/^\/api\/sessions\/([a-f0-9-]{36})(?:\/(images|answers|package|research))?$/i);
      if (route) {
        const [, id, endpoint] = route;
        if (req.method === 'GET' && !endpoint) return json(res, 200, publicSession(await store.run(id)));
        if (req.method === 'GET' && endpoint === 'package') { const s = await store.run(id); res.setHeader('Content-Disposition', `attachment; filename="session-${id}.json"`); return json(res, 200, packageOf(s)); }
        if (req.method === 'POST' && endpoint === 'answers') { const body = await readJson(req); const s = await store.run(id, s => acceptAnswers(s, body)); return json(res, 200, publicSession(s)); }
        if (req.method === 'POST' && endpoint === 'images') {
          const type = req.headers['content-type'] ?? '';
          assert(/^multipart\/form-data\s*;/i.test(type), '請用照片表單傳送。', 'invalid_request', 415);
          let form; try { form = await new Response(await bytes(req, maxBody), { headers: { 'Content-Type': type } }).formData(); } catch (e) { if (e instanceof InputError) throw e; throw new InputError('照片表單無法解析。'); }
          assert(form.getAll('metadata').length === 1, '需要一份 metadata。');
          let metadata; try { metadata = JSON.parse(form.get('metadata')); } catch { throw new InputError('metadata 必須是 JSON。'); }
          const mode = form.get('mode') || 'mock'; assert(['mock', 'live'].includes(mode), '分析模式不合法。');
          if (mode === 'live') assert(apiKey && model, '請先設定 GEMINI_API_KEY 與 GEMINI_VISION_MODEL，或使用示範模式。', 'vision_not_configured', 503);
          assert(metadata && Array.isArray(metadata.images) && metadata.images.length > 0 && metadata.images.length <= 2, '請提供照片清單。');
          assert(['eye', 'tongue'].includes(metadata.body_part), '分析部位不合法。');
          const ids = metadata.images.map(x => x.image_id);
          assert(ids.every(x => typeof x === 'string' && /^[\w-]{1,80}$/.test(x)) && new Set(ids).size === ids.length, '照片識別碼不合法或重複。');
          const originalsToSave = new Map();
          for (const descriptor of metadata.images) {
            const key = `image:${descriptor.image_id}`; const values = form.getAll(key); const photo = values[0];
            assert(values.length === 1 && photo instanceof File && photo.size > 0, '每張照片需對應一個檔案。');
            const validated = await validatePhoto(photo);
            originalsToSave.set(descriptor.image_id, validated);
            assert(form.getAll(`scenario:${descriptor.image_id}`).length <= 1, '示範情境重複。');
            assert(['success', 'retake', 'unknown', 'failure'].includes(form.get(`scenario:${descriptor.image_id}`) || 'success'), '示範情境不合法。');
          }
          const allowed = new Set(['metadata', 'mode', ...ids.map(x => `image:${x}`), ...ids.map(x => `scenario:${x}`)]);
          assert([...form.keys()].every(x => allowed.has(x)), '照片表單有未知欄位。');
          const s = await store.run(id, async s => {
            assert(metadata.pet_id === s.pet_id && metadata.session_id === s.session_id, '照片不屬於這次檢查。');
            assert(metadata.species === s.species, '照片物種與 general 問卷不一致。');
            const body = metadata.body_part;
            const old = s.image_results.find(x => x.body_part === body);
            const occupied = s.image_results.flatMap(x => x.images.map(y => ({ body: x.body_part, image: y })));
            for (const d of metadata.images) {
              const match = occupied.find(x => x.image.image_id === d.image_id);
              assert(!match || (match.body === body && (body === 'tongue' || match.image.view === d.view)), '照片 ID 已屬於另一個拍攝位置。');
            }
            assert(body !== 'eye' || new Set(metadata.images.map(x => x.view)).size === metadata.images.length, '左右眼標記不可重複。');
            const descriptors = (old?.images ?? []).filter(x => !metadata.images.some(d => body === 'tongue' || d.view === x.view)).map(x => ({ image_id: x.image_id, ...(body === 'eye' ? { view: x.view } : {}) }));
            const fullMetadata = { ...metadata, images: [...descriptors, ...metadata.images] };
            validate('photo-input-metadata', fullMetadata);
            const results = [];
            s.image_hashes ??= {};
            for (const descriptor of metadata.images) {
              const original = originalsToSave.get(descriptor.image_id);
              assert(!s.image_hashes[descriptor.image_id] || s.image_hashes[descriptor.image_id] === original.digest, '照片內容已改變，請使用新的 image_id。', 'image_id_conflict', 409);
              await originals.save(s, descriptor.image_id, original);
              s.image_hashes[descriptor.image_id] = original.digest;
              const savedPhoto = await originals.read(id, descriptor.image_id);
              const result = await analyze(new File([savedPhoto.buffer], descriptor.image_id, { type: savedPhoto.mime }), { body, descriptor, species: s.species, mode, scenario: form.get(`scenario:${descriptor.image_id}`) || 'success', apiKey, model });
              results.push(result);
            }
            const retained = (old?.images ?? []).filter(x => !metadata.images.some(d => body === 'tongue' || d.view === x.view));
            const block = validate('image-analysis-result', { pet_id: s.pet_id, session_id: s.session_id, body_part: body, images: [...retained, ...results].sort((a, b) => (a.view ?? '').localeCompare(b.view ?? '')) });
            s.image_results = [...s.image_results.filter(x => x.body_part !== body), block]; refreshQuestions(s);
          });
          return json(res, 200, publicSession(s));
        }
        throw new InputError('這個入口不支援此操作。', 'method_not_allowed', 405);
      }
      if (req.method === 'GET' && path === '/api/research-index') {
        const content = await readFile(new URL('../research/vision/sources/index.md', import.meta.url), 'utf8');
        return json(res, 200, { title: '本機舌像研究索引', content });
      }
      if (req.method === 'GET' && staticFiles[path]) { const [name, mime] = staticFiles[path]; const content = await readFile(new URL(`../public/${name}`, import.meta.url)); res.writeHead(200, { 'Content-Type': `${mime}; charset=utf-8`, 'Cache-Control': 'no-cache', 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'self'; img-src 'self' blob:; style-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'" }); return res.end(content); }
      throw new InputError('找不到入口。', 'not_found', 404);
    } catch (e) {
      if (req.aborted || res.destroyed) return;
      logger.error?.(`[${requestId}] ${e.code || 'server_error'}: ${e.message}`);
      if (!res.headersSent) json(res, e.status || 500, { error: { code: e.code || 'server_error', message: e.status ? e.message : '暫時無法處理，請重試。', request_id: requestId } });
      else res.end();
    }
  });
  server.ready = ready;
  server.on('close', () => {
    clearInterval(cleanupTimer);
    server.storageClosed = (async () => { await ready.catch(() => {}); await originals.drain(); await store.close(); })();
    server.storageClosed.catch(error => logger.error?.(`儲存關閉失敗: ${error.code || error.message}`));
  });
  return server;
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try { process.loadEnvFile(new URL('../.env', import.meta.url)); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  const server = createAppServer(); await server.ready; const host = process.env.HOST || '127.0.0.1'; const port = Number(process.env.PORT || 8766);
  server.listen(port, host, () => console.log(`AI for Pets: http://${host}:${server.address().port}/`));
}
