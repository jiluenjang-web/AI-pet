// UI operation data is deliberately separate from the downstream session-package.
export function photoInputs(s) {
  return s.image_inputs ?? s.image_results.flatMap(block => block.images.map(image => ({ image_id: image.image_id, body_part: block.body_part, ...(block.body_part === 'eye' ? { view: image.view } : {}), mode: image.meta.source === 'groq' ? 'groq' : image.meta.source === 'gemini' ? 'live' : 'mock' })));
}
export function resultFor(s, imageId) {
  return s.photo_results?.find(x => x.image_id === imageId)?.result ?? s.image_results.flatMap(x => x.images).find(x => x.image_id === imageId) ?? null;
}
export function photosOf(s) {
  return photoInputs(s).map(input => {
    const operation = s.image_analysis_operations?.find(x => x.image_id === input.image_id);
    return { ...input, ...(s.test_result_edits?.some(x => x.image_id === input.image_id) ? { is_test_edited: true } : {}), result: resultFor(s, input.image_id), is_analyzing: operation?.is_analyzing ?? false, last_error: operation?.last_error ?? null };
  });
}
export function versionedPhotoResults(s) {
  // Include individually saved results before an initial eye pair can form a valid block.
  const byId = new Map(s.image_results.flatMap(x => x.images).map(result => [result.image_id, result]));
  for (const { image_id, result } of s.photo_results ?? []) byId.set(image_id, result);
  return [...byId].sort(([a], [b]) => a.localeCompare(b));
}
