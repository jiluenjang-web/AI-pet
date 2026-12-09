import { readFile } from "node:fs/promises";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

export const root = new URL("../", import.meta.url);
export const readJson = name => readFile(new URL(name, root), "utf8").then(JSON.parse);

const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv);
export const validateEyeResult = ajv.compile(await readJson("eye-result.schema.json"));

export const perEyeFields = ["redness", "discharge", "tearing", "cloudiness", "eyelid_swelling", "squinting", "third_eyelid_protrusion", "injury_or_bleeding"];

export function eye(side, overrides = {}, visible = "yes") {
  return {
    side,
    visible,
    observations: Object.fromEntries(perEyeFields.map(field => {
      const finding = overrides[field] ?? "not_observed";
      return [field, { detail: finding === "unknown" ? "unclear" : "clear", finding }];
    })),
  };
}

export function modelOutput({ subject = "dog", issues = [], eyes = [eye("left"), eye("right")], anisocoria = { detail: "unclear", finding: "unknown" } } = {}) {
  return { subject, unusable_issues: issues, eyes, anisocoria };
}

export const meta = {
  request_id: "test-request",
  analyzed_at: "2026-12-07T08:00:00.000Z",
  source: "mock",
  model: null,
  pet_id: null,
  session_id: null,
};

export const allNotObserved = Object.fromEntries([...perEyeFields, "anisocoria"].map(field => [field, "not_observed"]));

export function geminiResponse(body, { status = 200, finishReason = "STOP", headers = {} } = {}) {
  const payload = status === 200
    ? { candidates: [{ finishReason, content: { parts: [{ text: typeof body === "string" ? body : JSON.stringify(body) }] } }] }
    : { error: { code: status, message: "upstream error" } };
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json", ...headers } });
}

export const silentLogger = { info() {}, warn() {}, error() {} };

/** 最小的合法 PNG 檔頭（只用來測試格式與尺寸判斷）。 */
export function pngHeader(width, height) {
  const bytes = new Uint8Array(33);
  bytes.set([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52]);
  const view = new DataView(bytes.buffer);
  view.setUint32(16, width);
  view.setUint32(20, height);
  return bytes;
}

export function jpegHeader(width, height) {
  return new Uint8Array([
    0xff, 0xd8,
    0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00, 0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00,
    0xff, 0xc0, 0x00, 0x11, 0x08, height >> 8, height & 0xff, width >> 8, width & 0xff, 0x03,
    0x01, 0x22, 0x00, 0x02, 0x11, 0x01, 0x03, 0x11, 0x01,
  ]);
}
