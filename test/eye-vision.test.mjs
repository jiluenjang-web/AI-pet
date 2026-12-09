import assert from "node:assert/strict";
import { test } from "node:test";
import { analyzeEyePhoto, combineFindings, normalizeModelOutput } from "../eye-vision.mjs";
import { eye, geminiResponse, meta, modelOutput, readJson, silentLogger, validateEyeResult } from "./helpers.mjs";

const normalize = (value, extra = {}) => normalizeModelOutput(value, { meta, image: { width: 800, height: 600 }, ...extra });
const assertValid = result => assert.ok(validateEyeResult(result), JSON.stringify(validateEyeResult.errors, null, 2));

test("examples file matches schema v0.2", async () => {
  const examples = await readJson("eye-result.examples.json");
  for (const [name, example] of Object.entries(examples)) {
    assert.ok(validateEyeResult(example), `${name}: ${JSON.stringify(validateEyeResult.errors)}`);
  }
});

test("combineFindings: any observed wins, all not_observed required", () => {
  assert.equal(combineFindings(["not_observed", "observed"]), "observed");
  assert.equal(combineFindings(["not_observed", "not_observed"]), "not_observed");
  assert.equal(combineFindings(["not_observed", "unknown"]), "unknown");
  assert.equal(combineFindings([]), "unknown");
});

test("both eyes, findings kept per eye with laterality", () => {
  const result = normalize(modelOutput({ eyes: [eye("left", { tearing: "observed" }), eye("right")] }));
  assertValid(result);
  assert.equal(result.status, "ok");
  assert.equal(result.image_quality.eyes_visible, "both");
  assert.equal(result.observations.tearing, "observed");
  assert.deepEqual(result.per_eye.map(entry => [entry.side, entry.findings.tearing]), [["left", "observed"], ["right", "not_observed"]]);
});

test("unclear detail is forced to unknown even if model says observed", () => {
  const value = modelOutput({ eyes: [eye("left")] });
  value.eyes[0].observations.cloudiness = { detail: "unclear", finding: "observed" };
  const result = normalize(value);
  assert.equal(result.observations.cloudiness, "unknown");
});

test("anisocoria only counts when both eyes are visible", () => {
  const clear = { detail: "clear", finding: "observed" };
  const single = normalize(modelOutput({ eyes: [eye("left")], anisocoria: clear }));
  assert.equal(single.observations.anisocoria, "unknown");
  const both = normalize(modelOutput({ anisocoria: clear }));
  assert.equal(both.observations.anisocoria, "observed");
  assert.equal(both.safety.level, "urgent");
});

test("duplicate sides are collapsed", () => {
  const result = normalize(modelOutput({ eyes: [eye("left", { redness: "observed" }), eye("left")] }));
  assert.equal(result.image_quality.eyes_visible, "one");
  assert.equal(result.per_eye.length, 1);
});

test("urgent photo signs set safety.level in the photo result itself", () => {
  const result = normalize(modelOutput({ eyes: [eye("right", { squinting: "observed" })] }));
  assertValid(result);
  assert.equal(result.safety.level, "urgent");
  assert.deepEqual(result.safety.reasons, ["squinting"]);
});

test("soon-level signs", () => {
  const result = normalize(modelOutput({ eyes: [eye("right", { third_eyelid_protrusion: "observed" })] }));
  assert.equal(result.safety.level, "soon");
});

test("not_pet and low_resolution force a retake", () => {
  const notPet = normalize(modelOutput({ subject: "other" }));
  assertValid(notPet);
  assert.equal(notPet.status, "retake_required");
  assert.ok(notPet.image_quality.issues.includes("not_pet"));

  const lowRes = normalize(modelOutput(), { extraIssues: ["low_resolution"] });
  assertValid(lowRes);
  assert.equal(lowRes.status, "retake_required");
  assert.equal(lowRes.retake_instructions.length, 1);
});

test("retake still flags clearly visible urgent signs", () => {
  const result = normalize(modelOutput({ issues: ["glare"], eyes: [eye("left", { injury_or_bleeding: "observed" })] }));
  assertValid(result);
  assert.equal(result.status, "retake_required");
  assert.equal(result.safety.level, "urgent");
});

test("no visible eye → retake with no_eye_visible", () => {
  const result = normalize(modelOutput({ eyes: [] }));
  assertValid(result);
  assert.deepEqual(result.image_quality.issues, ["no_eye_visible"]);
});

test("all unknown → unable_to_assess", () => {
  const unknown = Object.fromEntries(["redness", "discharge", "tearing", "cloudiness", "eyelid_swelling", "squinting", "third_eyelid_protrusion", "injury_or_bleeding"].map(field => [field, "unknown"]));
  const result = normalize(modelOutput({ eyes: [eye("left", unknown)] }));
  assertValid(result);
  assert.equal(result.status, "unable_to_assess");
});

test("malformed model output throws vision_bad_output", () => {
  assert.throws(() => normalize({ subject: "dog" }), { code: "vision_bad_output" });
});

const photo = new File([new Uint8Array([1, 2, 3])], "eye.png", { type: "image/png" });
const options = extra => ({ apiKey: "test", model: "test-model", meta, logger: silentLogger, baseDelayMs: 1, ...extra });

test("retries 503 then succeeds", async () => {
  let calls = 0;
  const fetchImpl = async () => (++calls < 3 ? geminiResponse(null, { status: 503 }) : geminiResponse(modelOutput()));
  const result = await analyzeEyePhoto(photo, options({ fetchImpl }));
  assert.equal(calls, 3);
  assert.equal(result.status, "ok");
  assert.equal(result.meta.model, "test-model");
});

test("gives up after max retries with providerStatus", async () => {
  let calls = 0;
  const fetchImpl = async () => { calls += 1; return geminiResponse(null, { status: 500 }); };
  await assert.rejects(analyzeEyePhoto(photo, options({ fetchImpl })), { providerStatus: 500 });
  assert.equal(calls, 3);
});

test("does not retry 403", async () => {
  let calls = 0;
  const fetchImpl = async () => { calls += 1; return geminiResponse(null, { status: 403 }); };
  await assert.rejects(analyzeEyePhoto(photo, options({ fetchImpl })), { providerStatus: 403 });
  assert.equal(calls, 1);
});

test("retries network errors", async () => {
  let calls = 0;
  const fetchImpl = async () => { if (++calls === 1) throw new TypeError("fetch failed"); return geminiResponse(modelOutput()); };
  const result = await analyzeEyePhoto(photo, options({ fetchImpl }));
  assert.equal(result.status, "ok");
});

test("SAFETY finish reason → vision_blocked; MAX_TOKENS → vision_incomplete; bad JSON → vision_bad_output", async () => {
  await assert.rejects(analyzeEyePhoto(photo, options({ fetchImpl: async () => geminiResponse({}, { finishReason: "SAFETY" }) })), { code: "vision_blocked" });
  await assert.rejects(analyzeEyePhoto(photo, options({ fetchImpl: async () => geminiResponse({}, { finishReason: "MAX_TOKENS" }) })), { code: "vision_incomplete" });
  await assert.rejects(analyzeEyePhoto(photo, options({ fetchImpl: async () => geminiResponse("not json") })), { code: "vision_bad_output" });
});
