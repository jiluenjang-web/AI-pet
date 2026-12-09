import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";
import { analyzeEyePhoto, normalizeModelOutput } from "./eye-vision.mjs";
import { assessEyeTcvm } from "./lib/eye-tcvm.mjs";
import { MIN_SHORT_SIDE, readImageInfo } from "./lib/image-info.mjs";
import { tcvmKnowledge } from "./lib/knowledge.mjs";

const maxImageBytes = 10 * 1024 * 1024;
const maxRequestBytes = maxImageBytes + 64 * 1024;
const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const idPattern = /^[\w.:-]{1,128}$/;
const files = new Map([
  ["/", ["index.html", "text/html"]],
  ["/index.html", ["index.html", "text/html"]],
  ["/eye-preview.js", ["eye-preview.js", "text/javascript"]],
  ["/eye-preview.css", ["eye-preview.css", "text/css"]],
]);

/** 模擬情境：以 v0.2 格式的模型輸出產生，確保與正式流程走同一段整理邏輯。 */
const mockExamples = JSON.parse(await readFile(new URL("./fixtures/mock-model-outputs.json", import.meta.url), "utf8"));

/** Gemini 錯誤 → 對使用者的訊息。所有錯誤都會先寫 log（含 request_id），方便排查 502。 */
const visionErrors = {
  vision_timeout: [504, "影像分析逾時，請稍後再試。"],
  vision_network: [502, "無法連線到 Gemini，請確認網路後再試。"],
  vision_blocked: [422, "Gemini 拒絕分析這張照片，請換一張清楚的寵物眼睛照片。"],
  vision_incomplete: [502, "Gemini 沒有完成分析，請再試一次。"],
  vision_bad_output: [502, "Gemini 回傳的格式不正確，請再試一次。"],
};

function providerError(status) {
  if (status === 429) return [429, "vision_quota", "Gemini 已達用量限制。請到 Google AI Studio 查看專案額度，或先使用模擬情境。"];
  if (status === 400) return [502, "vision_bad_request", "Gemini 無法處理這個請求，請換一張照片再試。"];
  if ([401, 403].includes(status)) return [502, "vision_access_denied", "Gemini 拒絕存取。請確認金鑰和專案權限。"];
  if (status === 404) return [502, "vision_model_unavailable", "Gemini 模型無法使用。請確認 GEMINI_VISION_MODEL 是否正確。"];
  return [502, "vision_upstream", `Gemini 暫時無法服務（HTTP ${status}），已自動重試仍失敗，請稍後再試。`];
}

function sendJson(response, status, data) {
  response.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  response.end(JSON.stringify(data));
}

function sendError(response, status, code, message, requestId) {
  sendJson(response, status, { error: { code, message, request_id: requestId ?? null } });
}

async function readJsonBody(request, limit = 64 * 1024) {
  const chunks = [];
  let bytes = 0;
  for await (const chunk of request) {
    bytes += chunk.length;
    if (bytes > limit) throw Object.assign(new Error("request_too_large"), { code: "request_too_large" });
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks, bytes).toString("utf8"));
}

function optionalId(form, name) {
  const value = form.get(name);
  if (typeof value !== "string" || value === "") return null;
  return idPattern.test(value) ? value : undefined;
}

export function createEyeServer({
  apiKey = process.env.GEMINI_API_KEY?.trim(),
  model = process.env.GEMINI_VISION_MODEL?.trim() || "gemini-3.5-flash-lite",
  analyze = analyzeEyePhoto,
  logger = console,
} = {}) {
  const rejectLargeRequest = (request, response, requestId) => {
    response.setHeader("Connection", "close");
    sendError(response, 413, "image_too_large", "照片大小上限為 10 MB。", requestId);
    request.resume();
  };

  async function analyzeEye(request, response, requestId) {
    const contentType = request.headers["content-type"] || "";
    if (!/^multipart\/form-data\s*;/i.test(contentType)) {
      request.resume();
      return sendError(response, 415, "unsupported_request", "請用表單格式傳送照片。", requestId);
    }
    if (Number(request.headers["content-length"]) > maxRequestBytes) {
      return rejectLargeRequest(request, response, requestId);
    }

    const chunks = [];
    let bytes = 0;
    for await (const chunk of request.iterator({ destroyOnReturn: false })) {
      bytes += chunk.length;
      if (bytes > maxRequestBytes) return rejectLargeRequest(request, response, requestId);
      chunks.push(chunk);
    }

    let form;
    try {
      form = await new Response(Buffer.concat(chunks, bytes), { headers: { "Content-Type": contentType } }).formData();
    } catch {
      return sendError(response, 400, "invalid_form", "無法讀取表單資料，請重新送出。", requestId);
    }

    const photos = form.getAll("eye_image");
    const photo = photos[0];
    if (photos.length !== 1 || !(photo instanceof File) || photo.size === 0) {
      return sendError(response, 400, "invalid_image", "請選擇一張眼睛照片。", requestId);
    }
    if (photo.size > maxImageBytes) {
      return sendError(response, 413, "image_too_large", "照片大小上限為 10 MB。", requestId);
    }
    if (!allowedTypes.has(photo.type)) {
      return sendError(response, 415, "unsupported_image", "請選擇 JPG、PNG 或 WebP 照片。", requestId);
    }
    const info = readImageInfo(new Uint8Array(await photo.arrayBuffer()));
    if (!info || info.type !== photo.type) {
      return sendError(response, 415, "unsupported_image", "檔案內容不是有效的 JPG、PNG 或 WebP 照片。", requestId);
    }
    const extraIssues = info.width && info.height && Math.min(info.width, info.height) < MIN_SHORT_SIDE ? ["low_resolution"] : [];

    const petId = optionalId(form, "pet_id");
    const sessionId = optionalId(form, "session_id");
    if (petId === undefined || sessionId === undefined) {
      return sendError(response, 400, "invalid_id", "pet_id 或 session_id 格式不正確。", requestId);
    }
    const meta = { request_id: requestId, analyzed_at: new Date().toISOString(), pet_id: petId, session_id: sessionId };
    const image = { width: info.width, height: info.height };

    const scenarios = form.getAll("scenario");
    const scenario = scenarios[0];
    if (scenarios.length === 1 && scenario === "live") {
      const origin = request.headers.origin;
      const host = request.headers.host;
      if (origin && host && origin !== `http://${host}`) {
        return sendError(response, 403, "invalid_origin", "請從本機預覽頁執行影像分析。", requestId);
      }
      if (!apiKey) {
        return sendError(response, 503, "vision_not_configured", "尚未設定 GEMINI_API_KEY。請設定金鑰後重新啟動伺服器，或先使用模擬情境。", requestId);
      }
      try {
        const result = await analyze(photo, { apiKey, model, meta: { ...meta, source: "gemini" }, image, extraIssues, logger });
        logger.info?.(`[eye ${requestId}] ${result.status} safety=${result.safety.level}`);
        return sendJson(response, 200, result);
      } catch (error) {
        logger.error?.(`[eye ${requestId}] ${error.code ?? error.name}: ${error.message}`, error.providerDetail ?? "");
        if (error.providerStatus) {
          const [status, code, message] = providerError(error.providerStatus);
          return sendError(response, status, code, message, requestId);
        }
        const [status, message] = visionErrors[error.code] ?? [502, "暫時無法取得影像分析結果，請稍後再試。"];
        return sendError(response, status, error.code ?? "vision_failed", message, requestId);
      }
    }
    if (scenarios.length !== 1 || typeof scenario !== "string" || !Object.hasOwn(mockExamples, scenario)) {
      return sendError(response, 400, "invalid_scenario", "請選擇有效的測試情境。", requestId);
    }
    const result = normalizeModelOutput(mockExamples[scenario], {
      meta: { ...meta, source: "mock", model: null },
      image,
      extraIssues,
    });
    return sendJson(response, 200, result);
  }

  return createServer(async (request, response) => {
    const requestId = randomUUID();
    try {
      const pathname = request.url.split("?")[0];
      if (pathname === "/api/analyze-eye") {
        if (request.method === "POST") return await analyzeEye(request, response, requestId);
        response.setHeader("Allow", "POST");
        return sendError(response, 405, "method_not_allowed", "請使用 POST 送出分析請求。", requestId);
      }

      if (pathname === "/api/eye-tcvm-knowledge") {
        if (request.method !== "GET") {
          response.setHeader("Allow", "GET");
          return sendError(response, 405, "method_not_allowed", "請使用 GET 讀取眼睛中獸醫資料庫。", requestId);
        }
        return sendJson(response, 200, tcvmKnowledge);
      }

      if (pathname === "/api/assess-eye-tcvm") {
        if (request.method !== "POST") {
          response.setHeader("Allow", "POST");
          return sendError(response, 405, "method_not_allowed", "請使用 POST 送出中獸醫辨證參考資料。", requestId);
        }
        try {
          const payload = await readJsonBody(request);
          return sendJson(response, 200, assessEyeTcvm(payload, { requestId }));
        } catch (error) {
          if (error.code === "request_too_large") {
            return sendError(response, 413, "request_too_large", "問卷資料太大，請重新送出。", requestId);
          }
          if (error.code === "invalid_assessment" || error instanceof SyntaxError) {
            logger.warn?.(`[tcvm ${requestId}] invalid payload: ${error.message}`);
            return sendError(response, 400, "invalid_assessment", "請先完成眼睛觀察與問卷資料（含物種）。", requestId);
          }
          throw error;
        }
      }

      const file = files.get(pathname);
      if (request.method !== "GET" || !file) {
        return sendError(response, 404, "not_found", "找不到指定頁面。", requestId);
      }
      const [filename, type] = file;
      const content = await readFile(new URL(filename, import.meta.url));
      response.writeHead(200, { "Content-Type": `${type}; charset=utf-8`, "Cache-Control": "no-cache" });
      response.end(content);
    } catch (error) {
      if (request.aborted || response.destroyed) return;
      logger.error?.(`[server ${requestId}]`, error);
      if (!response.headersSent) {
        sendError(response, 500, "server_error", "伺服器暫時無法處理，請稍後再試。", requestId);
      } else {
        response.end();
      }
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  // 有 .env 就讀取（Node 20.12+）；沒有就沿用環境變數
  try { process.loadEnvFile(new URL(".env", import.meta.url)); } catch (error) { if (error.code !== "ENOENT") throw error; }
  const server = createEyeServer();
  const port = Number(process.env.PORT ?? 8766);
  const host = process.env.HOST ?? "127.0.0.1";
  server.listen(port, host, () => {
    console.log(`Eye preview: http://${host}:${server.address().port}/`);
    if (!process.env.GEMINI_API_KEY?.trim()) console.log("GEMINI_API_KEY 未設定：只能使用模擬情境。");
  });
}
