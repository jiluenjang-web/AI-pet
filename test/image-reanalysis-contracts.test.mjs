import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { validate } from '../src/validation.mjs';
const example = async name => JSON.parse(await readFile(new URL(`../contracts/examples/${name}.json`, import.meta.url), 'utf8'));
test('single-photo reanalysis accepts eye, tongue and persisted AI failure results', async () => {
  for (const body of ['eye', 'tongue']) {
    const value = await example(`image-reanalysis-response-${body}`);
    validate('image-reanalysis-response', value);
    Object.assign(value.result.images[0], {status:'processing_failed', observations:null, image_quality:null, retake_instructions:[], error:{code:'vision_failed',message:'暫時無法分析，請重試。'}});
    validate('image-reanalysis-response', value);
  }
  validate('request-error', await example('image-analysis-in-progress'));
});
test('single-photo reanalysis rejects wrong image counts and invalid versions', async () => {
  const value = await example('image-reanalysis-response-eye');
  for (const images of [[], [...value.result.images, ...value.result.images]]) {
    assert.throws(() => validate('image-reanalysis-response', {...value, result:{...value.result, images}}));
  }
  for (const session_version of [0, -1, 1.5, '5', null]) assert.throws(() => validate('image-reanalysis-response', {...value, session_version}));
  assert.throws(() => validate('image-reanalysis-response', {result:value.result}));
});

test('UI photo view keeps eye and tongue shapes separate and operation errors out of running state', async () => {
  const running = await example('session-photo-view-running');
  const completed = await example('session-photo-view-completed');
  validate('session-photo-view', running); validate('session-photo-view', completed);
  const noView = structuredClone(running); delete noView.view;
  for (const value of [noView, {...running,body_part:'tongue'}, {...running,is_analyzing:'true'}, {...running,last_error:{code:'error',message:'error'}}]) assert.throws(() => validate('session-photo-view', value));
});
