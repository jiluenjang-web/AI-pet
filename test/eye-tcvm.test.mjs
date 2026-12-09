import assert from "node:assert/strict";
import { test } from "node:test";
import { assessEyeTcvm } from "../lib/eye-tcvm.mjs";
import { allNotObserved, readJson } from "./helpers.mjs";

const assess = (observations, context, extra = {}) =>
  assessEyeTcvm({ observations: { ...allNotObserved, ...observations }, context, species: "dog", ...extra }, { requestId: "r1" });

test("every pattern photo clue and context key can actually be produced", async () => {
  const knowledge = await readJson("eye-tcvm-knowledge.json");
  const schema = await readJson("eye-result.schema.json");
  const photoFields = new Set(schema.$defs.combinedObservations.required);
  const questions = new Set([...knowledge.context_questions.map(question => question.id), "senior_or_weak"]);
  for (const pattern of knowledge.patterns) {
    for (const clue of pattern.photo_clues) assert.ok(photoFields.has(clue), `${pattern.id}: photo clue ${clue} has no schema field`);
    for (const key of pattern.context_keys) assert.ok(questions.has(key), `${pattern.id}: context key ${key} has no question`);
  }
  for (const key of [...knowledge.triage.urgent_photo_signs, ...knowledge.triage.soon_photo_signs]) assert.ok(photoFields.has(key));
  for (const key of [...knowledge.triage.urgent_context_keys, ...knowledge.triage.soon_context_keys]) assert.ok(questions.has(key));
});

test("liver heat candidate needs photo clue and ≥2 context matches", () => {
  const one = assess({ redness: "observed" }, { photophobia: true });
  assert.equal(one.status, "insufficient_context");
  const two = assess({ redness: "observed" }, { photophobia: true, itching_or_rubbing: true });
  assert.equal(two.status, "reference_available");
  assert.equal(two.candidates[0].id, "liver_heat");
  assert.deepEqual(two.candidates[0].context_not_reported, ["yellow_urine_or_dry_stool"]);
});

test("tearing now reaches liver-kidney yin deficiency", () => {
  const result = assess({ tearing: "observed" }, { senior_or_weak: true, dry_eye: true });
  assert.ok(result.candidates.some(candidate => candidate.id === "liver_kidney_yin_deficiency"));
});

test("pale_mucosa and dry_environment are usable", () => {
  const result = assess({ discharge: "observed" }, { dry_environment: true, dry_skin_or_coat: true });
  assert.ok(result.candidates.some(candidate => candidate.id === "lung_yin_deficiency_or_dryness"));
});

test("urgent photo sign blocks all TCVM candidates", () => {
  const result = assess({ cloudiness: "observed" }, { dry_eye: true, reduced_vision: true, pale_mucosa: true });
  assert.equal(result.status, "urgent_referral");
  assert.deepEqual(result.candidates, []);
  assert.equal(result.safety.level, "urgent");
});

test("urgent questionnaire answer blocks candidates too", () => {
  const result = assess({ redness: "observed" }, { photophobia: true, itching_or_rubbing: true, sudden_vision_loss: true });
  assert.equal(result.status, "urgent_referral");
  assert.deepEqual(result.safety.reasons, ["sudden_vision_loss"]);
});

test("safety is returned even when context is insufficient", () => {
  const result = assess({ third_eyelid_protrusion: "observed" }, {});
  assert.equal(result.status, "insufficient_context");
  assert.equal(result.safety.level, "soon");
});

test("meta carries ids for health_profile merge", () => {
  const result = assess({ redness: "observed" }, {}, { pet_id: "pet-1", session_id: "s-1", request_id: "eye-1" });
  assert.equal(result.meta.pet_id, "pet-1");
  assert.equal(result.meta.analysis_request_id, "eye-1");
  assert.equal(result.meta.species, "dog");
});

test("rejects invalid payloads", () => {
  assert.throws(() => assess({ redness: "maybe" }, {}), { code: "invalid_assessment" });
  assert.throws(() => assess({}, { unknown_key: true }), { code: "invalid_assessment" });
  assert.throws(() => assess({}, { dry_eye: "yes" }), { code: "invalid_assessment" });
  assert.throws(() => assess({}, {}, { species: "rabbit" }), { code: "invalid_assessment" });
  assert.throws(() => assessEyeTcvm({ observations: { redness: "observed" }, context: {}, species: "dog" }), { code: "invalid_assessment" });
});
