import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { loadSettings } from './config.mjs';
import { validate, assert, InputError } from './validation.mjs';
import { analyzeImage } from './vision/analyze.mjs';
import { fields } from './vision/features.mjs';
import { createSessionStore, removeLegacySessions } from './session/storage.mjs';
import { createImageStore, validatePhoto } from './session/images.mjs';
import { publicSession, packageOf } from './session/aggregate.mjs';
import { defaultGroqModel } from './vision/groq.mjs';
import { createPhotoJobs } from './vision/jobs.mjs';
import { acceptAnswers } from './questionnaire/answers.mjs';
import { editTestResult } from './session/test-results.mjs';
import { createAdviceService } from './health-advice/service.mjs';
import { reportView } from './health-advice/report.mjs';
const maxBody = 31 * 1024 * 1024;
function json(res, status, data) { res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' }); res.end(JSON.stringify(data)); }
async function bytes(req, limit) { let size = 0; const chunks = []; for await (const c of req) { size += c.length; if (size > limit) throw new InputError('請求資料太大。', 'request_too_large', 413); chunks.push(c); } return Buffer.concat(chunks); }
async function readJson(req) { assert(/^application\/json\b/i.test(req.headers['content-type'] ?? ''), '請傳送 JSON。', 'invalid_request', 415); try { return JSON.parse((await bytes(req, 256 * 1024)).toString('utf8')); } catch (e) { if (e instanceof InputError) throw e; throw new InputError('JSON 格式不正確。'); } }
const staticFiles = { '/report.html':['report.html','text/html'], '/report.js':['report.js','text/javascript'], '/report.css':['report.css','text/css'], '/fonts/report-kai.woff2':['fonts/report-kai.woff2','font/woff2'], '/fonts/intake-kai.woff2':['fonts/intake-kai.woff2','font/woff2'], '/eye-guide.svg':['eye-guide.svg','image/svg+xml'], '/tongue-guide.svg':['tongue-guide.svg','image/svg+xml'],
  '/cover.js':['cover.js','text/javascript'], '/cover.jpg':['cover.jpg','image/jpeg'], '/fonts/cover-kai.woff2':['fonts/cover-kai.woff2','font/woff2'],
  '/offline.js':['offline.js','text/javascript'], '/intake.js':['intake.js','text/javascript'],  '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/test-results.js': ['test-results.js', 'text/javascript'], '/questionnaire.js': ['questionnaire.js', 'text/javascript'], '/health-advice.js': ['health-advice.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };
export function createAppServer({ dataDir = fileURLToPath(new URL('../data', import.meta.url)), apiKey = process.env.GEMINI_API_KEY?.trim(), model, groqApiKey = process.env.GROQ_API_KEY?.trim(), groqModel = defaultGroqModel, analyze = analyzeImage, logger = console, now = () => new Date(), cleanupIntervalMs = 60 * 60 * 1000, analysisTimeoutMs = 60000, healthAdviceBaseUrl = 'http://127.0.0.1:8767', healthAdviceLabel = '健康建議服務', healthAdviceOptions = {} } = {}) {
  const store = createSessionStore(dataDir, { now });
  const originals = createImageStore({ db: store.db, directory: dataDir, repoRoot: fileURLToPath(new URL('../', import.meta.url)), now, logger });
  const jobs = createPhotoJobs({ store, originals, analyze, apiKey, model, groqApiKey, groqModel, now, timeoutMs: analysisTimeoutMs, logger });
  const advice = createAdviceService({ store, baseUrl: healthAdviceBaseUrl, now, logger, ...healthAdviceOptions });
  const ready = (async () => {
    await removeLegacySessions(resolve(dataDir, 'sessions'));
    await store.recoverInterrupted();
    await originals.cleanup();
    advice.recover();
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
      if (req.method === 'GET' && path === '/api/config') return json(res, 200, { live_available: Boolean(apiKey && model), groq_available: Boolean(groqApiKey && groqModel), labels: { eye: fields('eye'), tongue: fields('tongue') }, questionnaire_mode: 'v0.1', intake_version:'general-intake-v1',demo:Boolean(healthAdviceOptions.demo), health_advice_label: healthAdviceLabel });
      if (req.method === 'POST' && path === '/api/sessions') { const payload = await readJson(req); assert(payload && typeof payload === 'object' && !Array.isArray(payload), '請提供物種與寵物資料。'); return json(res, 201, publicSession(await store.create(payload))); }
      if (path === '/api/health-advice-requests') {
        if (req.method !== 'POST') throw new InputError('這個入口不支援此操作。', 'method_not_allowed', 405);
        const result = await advice.create(await readJson(req));
        return json(res, result.created ? 201 : 200, result.data);
      }
      const reportRoute = path.match(/^\/api\/health-advice-requests\/([^/]+)\/report-view$/);
      if (req.method === 'GET' && reportRoute) {
        let id; try { id = decodeURIComponent(reportRoute[1]); } catch { throw new InputError('請求 ID 編碼不正確。'); }
        return json(res, 200, await reportView({ db: store.db, baseUrl: healthAdviceBaseUrl, id }));
      }
      const adviceRoute = path.match(/^\/api\/health-advice-requests\/([^/]+)(?:\/(status|cancel|events|delivery|dispatch))?$/);
      if (adviceRoute) {
        let id; try { id = decodeURIComponent(adviceRoute[1]); } catch { throw new InputError('請求 ID 編碼不正確。'); }
        const operation = adviceRoute[2];
        if (req.method === 'GET' && !operation) return json(res, 200, advice.snapshot(id));
        if (req.method === 'GET' && operation === 'status') return json(res, 200, advice.status(id));
        if (req.method === 'GET' && operation === 'delivery') return json(res, 200, advice.delivery(id));
        if (req.method === 'GET' && operation === 'events') return advice.events(id, req, res);
        if (req.method === 'POST' && operation === 'status') {
          assert(['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(req.socket.remoteAddress), '狀態回報僅接受本機服務。', 'invalid_origin', 403);
          return json(res, 200, advice.notify(id, await readJson(req)));
        }
        if (req.method === 'POST' && ['cancel', 'dispatch'].includes(operation)) {
          assert((await bytes(req, 1024)).length === 0, '此操作不需要 body。');
          if (operation === 'dispatch') return json(res, 200, advice.dispatch(id));
          const result = await advice.cancel(id);
          return json(res, result.status === 'cancelling' ? 202 : 200, result);
        }
        throw new InputError('這個入口不支援此操作。', 'method_not_allowed', 405);
      }
      const testRoute = path.match(/^\/api\/sessions\/([a-f0-9-]{36})\/images\/([\w-]{1,80})\/test-result(?:\/(restore))?$/i);
      if (req.method === 'POST' && testRoute) {
        const payload = await readJson(req);
        const s = await store.run(testRoute[1], s => editTestResult(s, testRoute[2], payload, { restore: Boolean(testRoute[3]), now }));
        return json(res, 200, publicSession(s));
      }
      const analysisRoute = path.match(/^\/api\/sessions\/([a-f0-9-]{36})\/images\/([\w-]{1,80})\/(analyze|analysis-status|cancel)$/i);
      if (analysisRoute) {
        const [, id, imageId, operation] = analysisRoute;
        if (req.method === 'GET' && operation === 'analysis-status') return json(res, 200, await jobs.status(id, imageId));
        if (req.method === 'POST' && operation === 'cancel') {
          assert((await bytes(req, 1024)).length === 0, '取消辨識請求不需要 body。');
          return json(res, 200, await jobs.cancel(id, imageId));
        }
        if (req.method === 'POST' && operation === 'analyze') {
          const body = await bytes(req, 1024);
          let payload = {};
          if (body.length) {
            assert(/^application\/json\b/i.test(req.headers['content-type'] ?? ''), '請傳送 JSON。', 'invalid_request', 415);
            try { payload = JSON.parse(body.toString('utf8')); } catch { throw new InputError('JSON 格式不正確。'); }
            validate('image-reanalysis-request', payload);
          }
          return json(res, 200, await jobs.retry(id, imageId, payload.mode));
        }
        throw new InputError('這個入口不支援此操作。', 'method_not_allowed', 405);
      }
      const originalRoute = path.match(/^\/api\/sessions\/([a-f0-9-]{36})\/images\/([\w-]{1,80})$/i);
      if (req.method === 'GET' && originalRoute) {
        const { buffer, mime } = await originals.read(originalRoute[1], originalRoute[2]);
        res.writeHead(200, { 'Content-Type': mime, 'Content-Length': buffer.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
        return res.end(buffer);
      }
      const route = path.match(/^\/api\/sessions\/([a-f0-9-]{36})(?:\/(images|answers|package|research|history))?$/i);
      if (route) {
        const [, id, endpoint] = route;
        if(req.method==='GET' && endpoint==='history') {await store.run(id); return json(res,200,advice.history(id));}
        if (req.method === 'GET' && !endpoint) return json(res, 200, publicSession(await store.run(id)));
        if (req.method === 'GET' && endpoint === 'package') { const s = await store.run(id); res.setHeader('Content-Disposition', `attachment; filename="session-${id}.json"`); return json(res, 200, packageOf(s)); }
        if (req.method === 'POST' && endpoint === 'answers') { const body = await readJson(req); const s = await store.run(id, s => acceptAnswers(s, body)); return json(res, 200, publicSession(s)); }
        if (req.method === 'POST' && endpoint === 'images') {
          const type = req.headers['content-type'] ?? '';
          assert(/^multipart\/form-data\s*;/i.test(type), '請用照片表單傳送。', 'invalid_request', 415);
          let form; try { form = await new Response(await bytes(req, maxBody), { headers: { 'Content-Type': type } }).formData(); } catch (e) { if (e instanceof InputError) throw e; throw new InputError('照片表單無法解析。'); }
          assert(form.getAll('metadata').length === 1, '需要一份 metadata。');
          let metadata; try { metadata = JSON.parse(form.get('metadata')); } catch { throw new InputError('metadata 必須是 JSON。'); }
          const mode = form.get('mode') || 'mock'; assert(['mock', 'live', 'groq'].includes(mode), '分析模式不合法。');
          if (mode === 'groq') assert(groqApiKey && groqModel, '請先設定 .env 的 GROQ_API_KEY 與 config.yaml 的 vision.groq_model。', 'vision_not_configured', 503);
          if (mode === 'live') assert(apiKey && model, '請先設定 .env 的 GEMINI_API_KEY 與 config.yaml 的 vision.gemini_model，或使用示範模式。', 'vision_not_configured', 503);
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
          const scenarios = new Map(metadata.images.map(d => [d.image_id, form.get(`scenario:${d.image_id}`) || 'success']));
          const s = await jobs.upload(id, metadata, originalsToSave, mode, scenarios);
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
      const errorPath = new URL(req.url, 'http://localhost').pathname;
      logger.error?.(`[${requestId}] ${req.method} ${errorPath} ${e.code || 'server_error'}: ${e.message}`);
      if (!res.headersSent) json(res, e.status || 500, { error: { code: e.code || 'server_error', message: e.status ? e.message : '暫時無法處理，請重試。', request_id: requestId } });
      else res.end();
    }
  });
  server.ready = ready;
  const closeServer = server.close.bind(server);
  server.close = (...args) => { advice.stop(); return closeServer(...args); };
  server.on('close', () => {
    clearInterval(cleanupTimer);
    server.storageClosed = (async () => { await ready.catch(() => {}); await advice.drain(); await jobs.drain(); await originals.drain(); await store.close(); })();
    server.storageClosed.catch(error => logger.error?.(`儲存關閉失敗: ${error.code || error.message}`));
  });
  return server;
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try { process.loadEnvFile(new URL('../.env', import.meta.url)); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  let settings;
  try { settings = await loadSettings(); } catch (e) { console.error(e.message); process.exit(1); }
  for (const warning of settings.warnings) console.warn(`提醒：${warning}`);
  const { host, port, app } = settings;
  const demo=process.argv.includes('--demo');
  const server = createAppServer({ ...app, ...(demo?{healthAdviceOptions:{demo},healthAdviceLabel:'本機展示摘要（不提供醫療建議）'}:{}) }); await server.ready;
  server.listen(port, host, () => {
    console.log(`AI for Pets: http://${host}:${server.address().port}/`);
    console.log(`照片分析模型：Gemini ${app.model}${process.env.GEMINI_API_KEY?.trim() ? '' : '（.env 沒有 GEMINI_API_KEY，目前不能選）'}、Groq ${app.groqModel}${process.env.GROQ_API_KEY?.trim() ? '' : '（.env 沒有 GROQ_API_KEY，目前不能選）'}`);
  });
}
