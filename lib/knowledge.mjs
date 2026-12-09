import { readFile } from "node:fs/promises";

const read = name => readFile(new URL(`../${name}`, import.meta.url), "utf8").then(JSON.parse);

export const contract = await read("eye-result.schema.json");
export const tcvmKnowledge = await read("eye-tcvm-knowledge.json");

export const findingValues = contract.$defs.finding.enum;
/** 單眼欄位（每隻眼睛各自判讀）。 */
export const perEyeFields = contract.$defs.perEyeObservations.required;
/** 合併欄位（單眼欄位 + 需要兩眼才能判讀的欄位）。 */
export const combinedFields = contract.$defs.combinedObservations.required;
export const issueCodes = contract.properties.image_quality.properties.issues.items.enum;
export const contextKeys = new Set([
  ...tcvmKnowledge.context_questions.map(question => question.id),
  "senior_or_weak",
]);
