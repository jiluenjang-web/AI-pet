import { readFile, mkdir } from "node:fs/promises";
import { openIntakes } from "./intake-store.mjs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "node:http";
import { checkEyePhoto } from "./eye-vision.mjs";

const vision = {
  apiKey: process.env.GEMINI_API_KEY?.trim(),
  model: process.env.GEMINI_VISION_MODEL?.trim() || "gemini-3.5-flash-lite",
};

const maxImageBytes = 10 * 1024 * 1024;
const maxRequestBytes = maxImageBytes + 64 * 1024;
const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const files = new Map([
  ["/general.js", ["general.js", "text/javascript"]],
  ["/questions.mjs", ["questions.mjs", "text/javascript"]],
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

function rejectLargeRequest(request, response) {
  response.setHeader("Connection", "close");
  sendError(response, 413, "image_too_large", "照片大小上限為 10 MB。");
  request.resume();
}

async function checkEye(request, response) {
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
  if (scenarios.length !== 1 || scenario !== "live") {
    return sendError(response, 400, "invalid_scenario", "請重新整理頁面後再檢查照片。");
  }
  const origin = request.headers.origin;
  const expectedOrigin = `http://127.0.0.1:${request.socket.localPort}`;
  if (origin && origin !== expectedOrigin) {
    return sendError(response, 403, "invalid_origin", "請從本機預覽頁執行照片清晰度檢查。");
  }
  if (!vision.apiKey) {
    return sendError(response, 503, "vision_not_configured", "尚未設定 GEMINI_API_KEY。請設定金鑰後重新啟動伺服器。");
  }
  try {
    return sendJson(response, 200, await checkEyePhoto(photo, vision));
  } catch (error) {
    if (error.name === "TimeoutError") {
      return sendError(response, 504, "vision_timeout", "照片清晰度檢查逾時，請稍後再試。");
    }
    if (error.providerStatus === 429) {
      return sendError(response, 429, "vision_quota", "Gemini 已達用量限制。請到 Google AI Studio 查看專案額度。");
    }
    if ([401, 403].includes(error.providerStatus)) {
      return sendError(response, 502, "vision_access_denied", "Gemini 拒絕存取。請確認金鑰和專案權限。");
    }
    if (error.providerStatus === 404) {
      return sendError(response, 502, "vision_model_unavailable", "Gemini 模型無法使用。請確認專案可用的模型。");
    }
    return sendError(response, 502, "vision_failed", "暫時無法取得照片清晰度檢查結果，請稍後再試。");
  }
}

const dir = process.env.INTAKE_DIR || fileURLToPath(new URL("./data/",import.meta.url));
await mkdir(dir,{recursive:true,mode:0o700});
const store = openIntakes(join(dir,"intakes.sqlite"));
async function intake(request,response,path) {
  const host="127.0.0.1:"+request.socket.localPort;
  if (request.headers.host!==host || (request.headers.origin && request.headers.origin!=="http://"+host))
    return sendError(response,403,"origin","請使用本機網頁。");
  if (request.method==="GET") return sendJson(response,200,
    path==="/api/intakes" ? store.list() : store.read(path.slice(13)));
  if (request.method!=="POST" || path!=="/api/intakes")
    return sendError(response,405,"method","不支援此操作。");
  if (request.headers["content-type"]?.split(";")[0]!=="application/json")
    return sendError(response,415,"format","請傳送 JSON。");
  const chunks=[];
  let size=0;
  for await (const chunk of request.iterator({destroyOnReturn:false})) {
    size+=chunk.length;
    if (size>128*1024) {
      request.resume();
      return sendError(response,413,"size","問卷超過大小上限。");
    }
    chunks.push(chunk);
  }
  let data;
  try { data=JSON.parse(Buffer.concat(chunks).toString()); }
  catch { return sendError(response,400,"json","問卷格式有誤。"); }
  sendJson(response,200,store.write(data));
}
const server = createServer(async (request, response) => {
  try {
    const pathname = request.url.split("?")[0];
    if (pathname==="/api/intakes" || pathname.startsWith("/api/intakes/")) {
      try { return await intake(request,response,pathname); }
      catch (e) {
        if (![400,404,409].includes(e.status)) throw e;
        return sendError(response,e.status,"intake",e.status===409 ?
          "資料已在其他分頁變更。請先下載目前答案，再重新載入紀錄。" :
          e.status===404 ? "找不到問卷。" : "請檢查問卷內容和必填欄位。");
      }
    }
    if (pathname === "/api/analyze-eye") {
      if (request.method === "POST") return await checkEye(request, response);
      response.setHeader("Allow", "POST");
      return sendError(response, 405, "method_not_allowed", "請使用 POST 送出檢查請求。");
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

server.on("close",()=>store.close());
const port = Number(process.env.PORT ?? 8770);
server.listen(port, "127.0.0.1", () => {
  console.log(`Eye preview: http://127.0.0.1:${server.address().port}/`);
});
