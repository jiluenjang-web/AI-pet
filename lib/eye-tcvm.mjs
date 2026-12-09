import { combinedFields, contextKeys, findingValues, tcvmKnowledge } from "./knowledge.mjs";
import { triageEye } from "./eye-triage.mjs";

export const species = ["dog", "cat"];

export class AssessmentError extends Error {
  constructor(message) {
    super(message);
    this.name = "AssessmentError";
    this.code = "invalid_assessment";
  }
}

function validate(payload) {
  if (!payload || typeof payload !== "object") throw new AssessmentError("payload must be an object");
  const { observations, context } = payload;
  if (!observations || typeof observations !== "object" || Array.isArray(observations)) {
    throw new AssessmentError("observations is required");
  }
  for (const field of combinedFields) {
    if (!findingValues.includes(observations[field])) throw new AssessmentError(`observations.${field} is invalid`);
  }
  if (!context || typeof context !== "object" || Array.isArray(context)) throw new AssessmentError("context is required");
  for (const [key, value] of Object.entries(context)) {
    if (!contextKeys.has(key)) throw new AssessmentError(`context.${key} is not a known question`);
    if (typeof value !== "boolean") throw new AssessmentError(`context.${key} must be boolean`);
  }
  if (!species.includes(payload.species)) throw new AssessmentError("species must be dog or cat");
  for (const key of ["pet_id", "session_id", "request_id"]) {
    if (payload[key] != null && (typeof payload[key] !== "string" || payload[key].length > 128)) {
      throw new AssessmentError(`${key} must be a string`);
    }
  }
}

/**
 * 結合照片觀察與問卷，產生中獸醫辨證「參考」。
 * 急症分流優先：level 為 urgent 時不輸出任何證型候選。
 */
export function assessEyeTcvm(payload, { requestId, now = new Date() } = {}) {
  validate(payload);
  const { observations, context } = payload;
  const safety = triageEye(observations, context);

  const meta = {
    request_id: requestId,
    analysis_request_id: payload.request_id ?? null,
    assessed_at: now.toISOString(),
    species: payload.species,
    pet_id: payload.pet_id ?? null,
    session_id: payload.session_id ?? null,
    knowledge_version: tcvmKnowledge.schema_version,
  };

  if (safety.level === "urgent") {
    return { schema_version: "0.2", scope: "tcvm_reference_only", status: "urgent_referral", meta, candidates: [], safety };
  }

  const observed = key => observations[key] === "observed";
  const answered = key => context[key] === true;
  const candidates = tcvmKnowledge.patterns
    .map(pattern => {
      const photoMatches = pattern.photo_clues.filter(observed);
      const contextMatches = pattern.context_keys.filter(answered);
      return {
        id: pattern.id,
        name_zh: pattern.name_zh,
        score: photoMatches.length + contextMatches.length * 2,
        photo_matches: photoMatches,
        context_matches: contextMatches,
        context_not_reported: pattern.context_keys.filter(key => !answered(key)),
        required_non_image_signs: pattern.required_non_image_signs,
        pattern_rule: pattern.pattern_rule,
        evidence_level: pattern.evidence_level,
        source_ids: pattern.source_ids,
      };
    })
    // 照片線索至少一項，且全身症狀至少兩項，才列為候選（單一問卷項目太容易誤導）
    .filter(candidate => candidate.photo_matches.length > 0 && candidate.context_matches.length >= 2)
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));

  return {
    schema_version: "0.2",
    scope: "tcvm_reference_only",
    status: candidates.length ? "reference_available" : "insufficient_context",
    meta,
    candidates: candidates.slice(0, 3),
    safety,
  };
}
