// 由 fixtures/mock-model-outputs.json 重新產生 eye-result.examples.json：npm run examples
import { readFile, writeFile } from "node:fs/promises";
const root = new URL("../", import.meta.url);
const { normalizeModelOutput } = await import(new URL("eye-vision.mjs", root));
const mocks = JSON.parse(await readFile(new URL("fixtures/mock-model-outputs.json", root), "utf8"));
const out = {};
for (const [name, value] of Object.entries(mocks)) {
  out[name] = normalizeModelOutput(value, {
    meta: { request_id: `example-${name}`, analyzed_at: "2026-12-07T08:00:00.000Z", source: "mock", model: null, pet_id: "pet-123", session_id: "session-abc" },
    image: { width: 1200, height: 900 },
  });
}
await writeFile(new URL("eye-result.examples.json", root), JSON.stringify(out, null, 2) + "\n");
for (const [k, v] of Object.entries(out)) console.log(k, v.status, v.safety.level, v.image_quality.eyes_visible, JSON.stringify(v.observations));
