import { tcvmKnowledge } from "./knowledge.mjs";

const { triage } = tcvmKnowledge;

/**
 * 急症分流。照片分析與辨證參考共用同一套規則，結果寫在 safety 欄位。
 * @param {Record<string, string> | null} observations 合併後的照片觀察
 * @param {Record<string, boolean>} [context] 問卷（可省略）
 */
export function triageEye(observations, context = {}) {
  const observed = key => observations?.[key] === "observed";
  const answered = key => context?.[key] === true;
  const urgent = [
    ...triage.urgent_photo_signs.filter(observed),
    ...triage.urgent_context_keys.filter(answered),
  ];
  const soon = [
    ...triage.soon_photo_signs.filter(observed),
    ...triage.soon_context_keys.filter(answered),
  ];
  const level = urgent.length ? "urgent" : soon.length ? "soon" : "none";
  return {
    level,
    reasons: level === "urgent" ? urgent : level === "soon" ? soon : [],
    message: triage.messages[level],
  };
}
