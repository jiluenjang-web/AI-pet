import test from 'node:test';
import assert from 'node:assert/strict';
import { copyFile, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadSettings } from '../src/config.mjs';

async function folder(t, files) {
  const dir = await mkdtemp(join(tmpdir(), 'ai-pet-config-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  await copyFile(new URL('../config.example.yaml', import.meta.url), join(dir, 'config.example.yaml'));
  for (const [name, text] of Object.entries(files)) await writeFile(join(dir, name), text);
  return pathToFileURL(dir + '/');
}

test('config.yaml decides the photo model and ports', async t => {
  const root = await folder(t, { 'config.yaml': '\uFEFFvision:\r\n  gemini_model: my-model\r\n  groq_model: my-groq\r\nweb:\r\n  port: 9001\r\nhandoff:\r\n  port: 9002\r\n  label: 測試\r\n' });
  assert.deepEqual(await loadSettings(root), {
    host: '127.0.0.1', port: 9001, warnings: [],
    app: { model: 'my-model', groqModel: 'my-groq', healthAdviceBaseUrl: 'http://127.0.0.1:9002', healthAdviceLabel: '測試' },
  });
});

test('an old config.yaml without the new sections falls back to the example', async t => {
  const own = { 'config.yaml': 'llm:\n  model: abc\nvision:\nhandoff:\n  port: 8767\n  node_url: http://127.0.0.1:8766\n' };
  for (const files of [own, {}]) {
    const { port, app, warnings } = await loadSettings(await folder(t, files));
    assert.equal(port, 8766); assert.deepEqual(warnings, []);
    assert.deepEqual(app, { model: 'gemini-3.5-flash-lite', groqModel: 'qwen/qwen3.8-27b', healthAdviceBaseUrl: 'http://127.0.0.1:8767', healthAdviceLabel: '健康建議服務' });
  }
});

test('old .env settings are ignored with a reminder that never shows a key', async t => {
  const root = await folder(t, { '.env': 'GEMINI_API_KEY=secret-key\nGEMINI_VISION_MODEL=old-model\nPORT=9999\nGROQ_VISION_MODEL=\n' });
  const { port, app, warnings } = await loadSettings(root);
  assert.equal(port, 8766); assert.equal(app.model, 'gemini-3.5-flash-lite');
  assert.equal(warnings.length, 2);
  assert.match(warnings[0], /GEMINI_VISION_MODEL.*vision\.gemini_model/); assert.match(warnings[1], /PORT.*web\.port/);
  assert.doesNotMatch(warnings.join(), /secret-key/);
});

test('mistakes in config.yaml are explained', async t => {
  await assert.rejects(async () => loadSettings(await folder(t, { 'config.yaml': 'web:\n  port: abc\n' })), /web\.port/);
  await assert.rejects(async () => loadSettings(await folder(t, { 'config.yaml': 'web: {port: 1\n' })), /格式不正確/);
});
