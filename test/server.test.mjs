import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createEyeServer } from "../eye-server.mjs";
import { readImageInfo } from "../lib/image-info.mjs";
import { allNotObserved, jpegHeader, pngHeader, silentLogger, validateEyeResult } from "./helpers.mjs";

let server;
let base;
let analyzeImpl;

before(async () => {
  server = createEyeServer({ apiKey: "test-key", analyze: (...args) => analyzeImpl(...args), logger: silentLogger });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

function form({ bytes = pngHeader(800, 600), type = "image/png", scenario = "success", extra = {} } = {}) {
  const body = new FormData();
  body.set("eye_image", new File([bytes], "eye", { type }));
  body.set("scenario", scenario);
  for (const [key, value] of Object.entries(extra)) body.set(key, value);
  return body;
}

const post = body => fetch(`${base}/api/analyze-eye`, { method: "POST", body });

test("readImageInfo reads PNG and JPEG dimensions", () => {
  assert.deepEqual(readImageInfo(pngHeader(640, 480)), { type: "image/png", width: 640, height: 480 });
  assert.deepEqual(readImageInfo(jpegHeader(1024, 768)), { type: "image/jpeg", width: 1024, height: 768 });
  assert.equal(readImageInfo(new TextEncoder().encode("hello world, not an image")), null);
});

test("mock scenario returns schema-valid result with ids and size", async () => {
  const response = await post(form({ extra: { pet_id: "pet-1", session_id: "sess-1" } }));
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.ok(validateEyeResult(data), JSON.stringify(validateEyeResult.errors));
  assert.equal(data.meta.pet_id, "pet-1");
  assert.equal(data.meta.source, "mock");
  assert.equal(data.image_quality.width, 800);
});

test("urgent mock scenario", async () => {
  const data = await (await post(form({ scenario: "urgent_signs" }))).json();
  assert.equal(data.safety.level, "urgent");
});

test("rejects file whose bytes do not match its MIME type", async () => {
  const response = await post(form({ bytes: jpegHeader(800, 600), type: "image/png" }));
  assert.equal(response.status, 415);
  const data = await response.json();
  assert.equal(data.error.code, "unsupported_image");
  assert.ok(data.error.request_id);
});

test("low resolution photo needs a retake", async () => {
  const data = await (await post(form({ bytes: pngHeader(120, 90) }))).json();
  assert.equal(data.status, "retake_required");
  assert.ok(data.image_quality.issues.includes("low_resolution"));
});

test("invalid pet_id is rejected", async () => {
  const response = await post(form({ extra: { pet_id: "<script>" } }));
  assert.equal(response.status, 400);
});

test("provider errors map to distinct codes", async () => {
  const cases = [
    [Object.assign(new Error("x"), { providerStatus: 429 }), 429, "vision_quota"],
    [Object.assign(new Error("x"), { providerStatus: 503 }), 502, "vision_upstream"],
    [Object.assign(new Error("x"), { providerStatus: 404 }), 502, "vision_model_unavailable"],
    [Object.assign(new Error("x"), { code: "vision_blocked" }), 422, "vision_blocked"],
    [Object.assign(new Error("x"), { code: "vision_bad_output" }), 502, "vision_bad_output"],
    [Object.assign(new Error("x"), { code: "vision_timeout" }), 504, "vision_timeout"],
  ];
  for (const [error, status, code] of cases) {
    analyzeImpl = async () => { throw error; };
    const response = await post(form({ scenario: "live" }));
    assert.equal(response.status, status, code);
    assert.equal((await response.json()).error.code, code);
  }
});

test("live mode passes meta and image info to the analyzer", async () => {
  let received;
  analyzeImpl = async (_photo, options) => { received = options; throw Object.assign(new Error("x"), { code: "vision_timeout" }); };
  await post(form({ scenario: "live", extra: { session_id: "s-9" } }));
  assert.equal(received.meta.session_id, "s-9");
  assert.equal(received.meta.source, "gemini");
  assert.deepEqual(received.image, { width: 800, height: 600 });
});

test("assess endpoint validates and returns urgent_referral", async () => {
  const bad = await fetch(`${base}/api/assess-eye-tcvm`, { method: "POST", body: JSON.stringify({ observations: {}, context: {} }) });
  assert.equal(bad.status, 400);
  const good = await fetch(`${base}/api/assess-eye-tcvm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ observations: { ...allNotObserved, squinting: "observed" }, context: {}, species: "cat" }),
  });
  assert.equal(good.status, 200);
  assert.equal((await good.json()).status, "urgent_referral");
});

test("static files are served", async () => {
  const response = await fetch(`${base}/`);
  assert.equal(response.status, 200);
  assert.match(await response.text(), /寵物眼睛照片/);
});
