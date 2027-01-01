import { test } from 'node:test';
import assert from 'node:assert/strict';
import { photoReason } from '../public/health-advice.js';

test('the blocked submit reason says what is wrong with each photo', () => {
  assert.match(photoReason({ photos: [] }), /還沒有辨識過的照片/);
  const text = photoReason({ photos: [{ result: { view: 'left', status: 'retake_required' } }, { result: { view: 'right', status: 'processing_failed' } }, { result: { status: 'unable_to_assess' } }] });
  assert.match(text, /左眼需要重拍、右眼辨識失敗、舌頭無法判讀/);
});
