// Optional browser regression test. Install Playwright and its browser separately.
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { mkdtemp, rm } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { createAppServer } from '../src/server.mjs';
import { png } from '../test/helpers.mjs';
const { chromium, webkit } = createRequire(import.meta.url)('playwright');
const dataDir = await mkdtemp(join(tmpdir(), 'pet-ui-'));
const restart = process.argv[3] === 'restart';
let server = createAppServer({ dataDir, healthAdviceOptions: { demo: true } });
await server.ready;
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = 'http://127.0.0.1:' + server.address().port;
const browser = await (process.argv[2] === 'webkit' ? webkit : chromium).launch();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage(),
  errors = [];
page.setDefaultTimeout(5000);
page.on('pageerror', (e) => {
  errors.push(e);
  console.error(e.message, e.stack.slice(0, 300));
});
page.on('response', async (r) => {
  if (r.status() >= 400) console.log(r.url(), r.status(), (await r.text()).slice(0, 150));
});
const click = (sel) => page.locator(sel).first().click(),
  wait = (sel) => page.locator(sel).first().waitFor();
// Exactly one screen is open, and the bar above lights up its step.
const step = async (name) => {
  assert.match(await page.textContent('.steps [aria-current]'), new RegExp(name));
  assert.equal(await page.locator('main > .panel:visible:not(.compact), #workflow > .panel:visible').count(), name === '確認資料' ? 2 : 1);
};
const saved = () =>
  page.waitForFunction(() => document.getElementById('save-state').textContent === '已儲存');
try {
  await page.goto(base);
  await page.selectOption('#species', 'dog');
  await click('#general button');
  await wait('#field-age');
  await page.fill('#field-age input:first-of-type >> nth=0', '3');
  await click('#field-sex input');
  await page.waitForTimeout(200);
  assert.equal(await page.locator('#field-age input').first().inputValue(), '3');
  await page.locator('#field-age input').nth(1).fill('5');
  await page.selectOption('#field-age select', 'estimated');
  await page.fill('#field-pet_name textarea', '小黑');
  await click('#field-neutered input');
  await saved();
  console.log('basic saved');
  const other = await ctx.newPage();
  await other.goto(base);
  await other.locator('#field-age').waitFor();
  await other.fill('#field-breed textarea', '米克斯');
  await page.fill('#field-pet_name textarea', '小黑二號');
  await other.fill('#field-pet_name textarea', '小黑');
  await other.waitForFunction(() => document.querySelector('#save-state').textContent === '已儲存');
  await other.close();
  await page.reload();
  await wait('#field-breed');
  assert.equal(await page.inputValue('#field-breed textarea'), '米克斯');
  assert.equal(await page.inputValue('#field-pet_name textarea'), '小黑');
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await page.reload();
  await wait('#field-age');
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  const port = server.address().port;
  if (restart) {
    await new Promise((done) => {
      server.close(done);
      server.closeAllConnections();
    });
    await server.storageClosed;
  } else await ctx.setOffline(true);
  await page.fill('#field-weight_kg input', '5');
  await page.waitForTimeout(1200);
  if (process.argv[3] !== 'online') {
    await page.goto(base);
    await wait('#field-age');
    assert.equal(await page.inputValue('#field-weight_kg input'), '5');
  }
  if (restart) {
    server = createAppServer({ dataDir, healthAdviceOptions: { demo: true } });
    await server.ready;
    await new Promise((done) => server.listen(port, '127.0.0.1', done));
    await page.waitForTimeout(5500);
  } else await ctx.setOffline(false);
  await page.waitForTimeout(600);
  await wait('#field-age');
  await saved();
  await page.reload();
  await wait('#field-age');
  assert.equal(await page.inputValue('#field-weight_kg input'), '5');
  await click('#general-continue');
  await step('照片觀察');
  const buffer = png(420, 300);
  const file = { name: 'test.png', mimeType: 'image/png', buffer };
  for (let i = 0; i < 2; i++) {
    await page.locator('#eye-slots input[type=file]').nth(i).setInputFiles(file);
    await page
      .locator('#eye-slots select:not(.demo-control select)')
      .nth(i)
      .selectOption(i ? 'right' : 'left');
  }
  await page.locator('#eye-slots .demo-control select').first().selectOption('retake');
  await click('#analyze-eye');
  await wait('#results .saved-photo');
  await page.waitForFunction(() => document.querySelector('#analysis-state').textContent.includes('重拍'));
  await click('#photo-back');
  assert.equal(await page.inputValue('#field-weight_kg input'), '5');
  await click('#general-continue');
  await page.locator('#eye-slots input[type=file]').first().setInputFiles(file);
  await page.locator('#eye-slots .demo-control select').first().selectOption('success');
  await page.waitForTimeout(200);
  await click('#analyze-eye');
  await page.waitForFunction(
    () =>
      !document.querySelector('#analysis-state').textContent.includes('重拍') &&
      !document.querySelector('#analyze-eye').disabled,
  );

  await page.setInputFiles('#tongue-slot input[type=file]', file);
  await page.waitForTimeout(200);
  await click('#analyze-tongue');
  await click('#start-general');
  await step('病史與照護');
  for (const group of [
    ['purpose', 'temperature_preference'],
    ['diet', 'food_allergies', 'appetite', 'water_intake'],
    ['stool', 'urine_volume', 'vomiting_days'],
    ['energy', 'sleep'],
    ['history', 'medications'],
  ]) {
    for (const q of group) await click('#field-' + q + ' .intake-actions button');
    if (group[0] === 'diet') {
      // The hours follow-up belongs to refusing food only, and leaves with it.
      const hours = '#field-hours_since_meal';
      assert.equal(await page.isVisible(hours), false);
      await click('#field-appetite input[value=refuse]');
      await click(hours + ' [aria-label="增加"]');
      await saved();
      assert.equal(await page.inputValue(hours + ' input'), '0');
      await click('#field-appetite input[value=less]');
      assert.equal(await page.isVisible(hours), false);
      await saved();
    }
    if (group[0] === 'stool') {
      // Steppers start empty; the first press gives 0 and the 24-hour question follows from day 1.
      const value = () => page.inputValue('#field-vomiting_days input');
      const plus = '#field-vomiting_days [aria-label="增加"]';
      assert.equal(await value(), '');
      await click(plus);
      assert.equal(await value(), '0');
      assert.equal(await page.isVisible('#field-vomiting_24h'), false);
      for (let n = 0; n < 9; n++) await click(plus);
      assert.equal(await value(), '7');
      await click('#field-vomiting_24h [aria-label="減少"]');
      await saved();
      assert.equal(await page.inputValue('#field-vomiting_24h input'), '0');
      await page.fill('#field-vomiting_days input', '0');
      assert.equal(await page.isVisible('#field-vomiting_24h'), false);
    }
    await click('#general-continue');
  }
  await saved();
  await step('補充回答');
  await wait('#extra #field-' + (await page.evaluate(() => document.querySelector('#extra .intake-card').id.slice(6))));
  await click('#extra input');
  await saved();
  await click('#extra-next');
  await step('資料彙整');
  console.log('summary', await page.textContent('#totals'), await page.textContent('#package-status'));
  await click('#health-submit');
  await wait('#health-missing-confirm');
  if (await page.isVisible('#health-missing-confirm')) await click('#health-missing-confirm');
  await wait('#health-back');
  console.log('result', await page.textContent('#health-message'));
  await click('#health-back');
  await click('#versions-toggle summary');
  await wait('#versions summary');
  await click('#versions-toggle summary');
  await click('#summary-back');
  await click('#extra-back');
  for (let n = 0; n < 5; n++) await click('#intake-back');
  await click('#photo-back');
  await step('確認資料');
  await page.fill('#field-weight_kg input', '7');
  await saved();
  await click('#general-continue');
  await click('#start-general');
  for (let n = 0; n < 5; n++) await click('#general-continue');
  await click('#extra-next');
  await click('#health-submit');
  await wait('#health-missing-confirm');
  await click('#health-missing-confirm');
  await wait('#health-back');
  await click('#health-back');
  await click('#versions-toggle summary');
  await page.locator('#versions summary').nth(1).waitFor();
  assert.match(await page.locator('#versions details').nth(1).textContent(), /5 kg/);
  assert.match(await page.locator('#versions details').first().textContent(), /7 kg/);
  console.log('versions verified');
  await click('#new-session');
  await wait('#pets button');
  await page.locator('#pets button').nth(1).click();
  await wait('#field-age .previous');
  assert.equal(await page.inputValue('#field-pet_name textarea'), '小黑');
  assert.equal(await page.inputValue('#field-weight_kg input'), '');
  await click('#field-age .previous button');
  await saved();
  assert.equal(await page.locator('#field-age input').nth(1).inputValue(), '5');
  await click('#general-continue');
  await click('#start-general');
  assert.equal(await page.locator('#field-purpose input:checked').count(), 0);
  await click('#new-session');
  await wait('#pets button');
  await page.selectOption('#species', 'cat');
  await click('#general button');
  await wait('#field-age');
  assert.equal(await page.inputValue('#field-pet_name textarea'), '');
  await click('#new-session');
  await wait('#pets button');
  page.once('dialog', (d) => d.accept());
  await click('#clear-browser');
  await page.waitForFunction(() => !Object.keys(localStorage).some((k) => k.startsWith('pets.v1.')));
  assert.deepEqual(errors, []);
  console.log('browser passed', await page.evaluate(() => document.documentElement.scrollWidth));
} catch (e) {
  console.error(e.message, e.stack.slice(-420));
  console.log((await page.locator('body').innerText()).slice(-700));
  process.exitCode = 1;
} finally {
  await browser.close();
  await new Promise((resolve) => {
    server.close(resolve);
    server.closeAllConnections();
  });
  await server.storageClosed;
  await rm(dataDir, { recursive: true, force: true });
}
