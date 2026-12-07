import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { analyzeEyePhoto } from "./eye-vision.mjs";

const vision = {
  apiKey: process.env.GEMINI_API_KEY?.trim(),
  model: process.env.GEMINI_VISION_MODEL?.trim() || "gemini-3.5-flash-lite",
};

const examples = JSON.parse(await readFile(new URL("./eye-result.examples.json", import.meta.url), "utf8"));
const tcvmKnowledge = JSON.parse(await readFile(new URL("./eye-tcvm-knowledge.json", import.meta.url), "utf8"));
const maxImageBytes = 10 * 1024 * 1024;
const maxRequestBytes = maxImageBytes + 64 * 1024;
const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const files = new Map([
  ["/", ["index.html", "text/html"]],
  ["/index.html", ["index.html", "text/html"]],
  ["/eye-preview.js", ["eye-preview.js", "text/javascript"]],
  ["/eye-preview.css", ["eye-preview.css", "text/css"]],
]);

function sendJson(response, status, data) {
  response.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  response.end(JSON.stringify(data));
}

function sendError(response, status, code, message) {
  sendJson(response, status, { error: { code, message } });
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

function assessTcvm(payload) {
  const observations = payload?.observations;
  const context = payload?.context;
  if (!observations || !context || typeof context !== "object") {
    throw Object.assign(new Error("missing_context"), { code: "invalid_assessment" });
  }

  const observed = key => observations[key] === "observed";
  const candidates = tcvmKnowledge.patterns
    .filter(pattern => pattern.status === "traditional_pattern_reference")
    .map(pattern => {
      const photoMatches = pattern.photo_clues.filter(observed);
      const contextMatches = pattern.context_keys.filter(key => context[key] === true);
      return {
        id: pattern.id,
        name_zh: pattern.name_zh,
        score: photoMatches.length + contextMatches.length * 2,
        photo_matches: photoMatches,
        context_matches: contextMatches,
        required_non_image_signs: pattern.required_non_image_signs,
        pattern_rule: pattern.pattern_rule,
        evidence_level: pattern.evidence_level,
        source_ids: pattern.source_ids,
      };
    })
    .filter(candidate => candidate.photo_matches.length > 0 && candidate.context_matches.length > 0)
    .sort((a, b) => b.score - a.score);

  const urgent = observed("squinting") || observed("cloudiness");
  return {
    scope: "tcvm_reference_only",
    status: candidates.length ? "reference_available" : "insufficient_context",
    candidates: candidates.slice(0, 3),
    safety: {
      urgent_eye_signs: urgent,
      message: urgent
        ? "照片出現瞇眼或混濁線索，請先讓獸醫師排除疼痛、角膜或眼內急症。"
        : "這些結果只是中獸醫辨證參考，不能取代獸醫檢查。"
    }
  };
}

function rejectLargeRequest(request, response) {
  response.setHeader("Connection", "close");
  sendError(response, 413, "image_too_large", "照片大小上限為 10 MB。");
  request.resume();
}

async function analyzeEye(request, response) {
  const contentType = request.headers["content-type"] || "";
  if (!/^multipart\/form-data\s*;/i.test(contentType)) {
    request.resume();
    return sendError(response, 415, "unsupported_request", "請用表單格式傳送照片。");
  }
  if (Number(request.headers["content-length"]) > maxRequestBytes) {
    return rejectLargeRequest(request, response);
  }

  const chunks = [];
  let bytes = 0;
  for await (const chunk of request.iterator({ destroyOnReturn: false })) {
    bytes += chunk.length;
    if (bytes > maxRequestBytes) return rejectLargeRequest(request, response);
    chunks.push(chunk);
  }

  let form;
  try {
    form = await new Response(Buffer.concat(chunks, bytes), {
      headers: { "Content-Type": contentType },
    }).formData();
  } catch {
    return sendError(response, 400, "invalid_form", "無法讀取表單資料，請重新送出。");
  }

  const photos = form.getAll("eye_image");
  const photo = photos[0];
  if (photos.length !== 1 || !(photo instanceof File) || photo.size === 0) {
    return sendError(response, 400, "invalid_image", "請選擇一張眼睛照片。");
  }
  if (photo.size > maxImageBytes) {
    return sendError(response, 413, "image_too_large", "照片大小上限為 10 MB。");
  }
  if (!allowedTypes.has(photo.type)) {
    return sendError(response, 415, "unsupported_image", "請選擇 JPG、PNG 或 WebP 照片。");
  }

  const scenarios = form.getAll("scenario");
  const scenario = scenarios[0];
  if (scenarios.length === 1 && scenario === "live") {
    const origin = request.headers.origin;
    const expectedOrigin = `http://127.0.0.1:${request.socket.localPort}`;
    if (origin && origin !== expectedOrigin) {
      return sendError(response, 403, "invalid_origin", "請從本機預覽頁執行影像分析。");
    }
    if (!vision.apiKey) {
      return sendError(response, 503, "vision_not_configured", "尚未設定 GEMINI_API_KEY。請設定金鑰後重新啟動伺服器，或先使用模擬情境。");
    }
    try {
      return sendJson(response, 200, await analyzeEyePhoto(photo, vision));
    } catch (error) {
      if (error.name === "TimeoutError") {
        return sendError(response, 504, "vision_timeout", "影像分析逾時，請稍後再試。");
      }
      if (error.providerStatus === 429) {
        return sendError(response, 429, "vision_quota", "Gemini 已達用量限制。請到 Google AI Studio 查看專案額度，或先使用模擬情境。");
      }
      if ([401, 403].includes(error.providerStatus)) {
        return sendError(response, 502, "vision_access_denied", "Gemini 拒絕存取。請確認金鑰和專案權限。");
      }
      if (error.providerStatus === 404) {
        return sendError(response, 502, "vision_model_unavailable", "Gemini 模型無法使用。請確認專案可用的模型。");
      }
      return sendError(response, 502, "vision_failed", "暫時無法取得影像分析結果，請稍後再試。");
    }
  }
  if (scenarios.length !== 1 || typeof scenario !== "string" || !Object.hasOwn(examples, scenario)) {
    return sendError(response, 400, "invalid_scenario", "請選擇有效的測試情境。");
  }
  sendJson(response, 200, examples[scenario]);
}

const server = createServer(async (request, response) => {
  try {
    const pathname = request.url.split("?")[0];
    if (pathname === "/api/analyze-eye") {
      if (request.method === "POST") return await analyzeEye(request, response);
      response.setHeader("Allow", "POST");
      return sendError(response, 405, "method_not_allowed", "請使用 POST 送出分析請求。");
    }

    if (pathname === "/api/eye-tcvm-knowledge") {
      if (request.method !== "GET") {
        response.setHeader("Allow", "GET");
        return sendError(response, 405, "method_not_allowed", "請使用 GET 讀取眼睛中獸醫資料庫。");
      }
      return sendJson(response, 200, tcvmKnowledge);
    }

    if (pathname === "/api/assess-eye-tcvm") {
      if (request.method !== "POST") {
        response.setHeader("Allow", "POST");
        return sendError(response, 405, "method_not_allowed", "請使用 POST 送出中獸醫辨證參考資料。");
      }
      try {
        const payload = await readJsonBody(request);
        return sendJson(response, 200, assessTcvm(payload));
      } catch (error) {
        if (error.code === "request_too_large") {
          return sendError(response, 413, "request_too_large", "問卷資料太大，請重新送出。");
        }
        if (error.code === "invalid_assessment" || error instanceof SyntaxError) {
          return sendError(response, 400, "invalid_assessment", "請先完成眼睛觀察與問卷資料。");
        }
        throw error;
      }
    }

    const file = files.get(pathname);
    if (request.method !== "GET" || !file) {
      return sendError(response, 404, "not_found", "找不到指定頁面。");
    }
    const [filename, type] = file;
    const content = await readFile(new URL(filename, import.meta.url));
    response.writeHead(200, {
      "Content-Type": `${type}; charset=utf-8`,
      "Cache-Control": "no-cache",
    });
    response.end(content);
  } catch (error) {
    if (request.aborted || response.destroyed) return;
    console.error(error);
    if (!response.headersSent) {
      sendError(response, 500, "server_error", "伺服器暫時無法處理，請稍後再試。");
    } else {
      response.end();
    }
  }
});

const port = Number(process.env.PORT ?? 8766);
server.listen(port, "127.0.0.1", () => {
  console.log(`Eye preview: http://127.0.0.1:${server.address().port}/`);
});
