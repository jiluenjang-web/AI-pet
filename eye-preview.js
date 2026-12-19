const input = document.querySelector("#image");
const photo = document.querySelector("#photo");
const placeholder = document.querySelector("#placeholder");
const remove = document.querySelector("#remove");
const photoStatus = document.querySelector("#photo-status");
const form = document.querySelector("#quality");
const run = document.querySelector("#run");
const result = document.querySelector("#result");

const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const maxBytes = 10 * 1024 * 1024;
let photoUrl;
let previewReady = false;
let pendingRequest;

function element(tag, content) {
  const node = document.createElement(tag);
  node.textContent = content;
  return node;
}

function resetResult() {
  pendingRequest?.abort();
  pendingRequest = undefined;
  run.disabled = !previewReady;
  result.textContent = previewReady ? "照片已載入，請按上方按鈕檢查。" : "請先選取一張照片。";
}

function clearPreview() {
  previewReady = false;
  run.disabled = true;
  photo.hidden = true;
  placeholder.hidden = false;
  remove.hidden = true;
  photo.removeAttribute("src");
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = undefined;
  photoStatus.textContent = "";
  resetResult();
}

input.addEventListener("change", async () => {
  clearPreview();
  const file = input.files[0];
  if (!file) return;

  if (!allowedTypes.has(file.type) || file.size > maxBytes) {
    photoStatus.textContent = "請選擇 10 MB 以內的 JPG、PNG 或 WebP 照片。";
    input.value = "";
    return;
  }

  const url = URL.createObjectURL(file);
  photoUrl = url;
  photo.src = url;
  try {
    await photo.decode();
  } catch {
    if (photoUrl !== url) return;
    clearPreview();
    input.value = "";
    photoStatus.textContent = "這個檔案無法開啟，請選擇另一張照片。";
    return;
  }

  if (photoUrl !== url) return;
  previewReady = true;
  photo.hidden = false;
  placeholder.hidden = true;
  remove.hidden = false;
  run.disabled = false;
  photoStatus.textContent = "照片已就緒。";
  resetResult();
});

remove.addEventListener("click", () => {
  input.value = "";
  clearPreview();
  input.focus();
});

function showResult(data) {
  if (data.status === "ok") {
    result.textContent = "照片清楚，可以辨識寵物眼睛。";
    return;
  }
  const tips = document.createElement("ul");
  for (const tip of data.retake_instructions) tips.append(element("li", tip));
  result.replaceChildren(element("h3", "照片需要重拍"), tips);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!previewReady || pendingRequest) return;

  const request = new AbortController();
  pendingRequest = request;
  run.disabled = true;
  const body = new FormData();
  body.set("eye_image", input.files[0]);
  body.set("scenario", "live");
  result.textContent = "正在檢查照片清晰度…";
  try {
    const response = await fetch("/api/analyze-eye", { method: "POST", body, signal: request.signal });
    const data = await response.json();
    if (pendingRequest !== request) return;
    if (!response.ok) {
      result.replaceChildren(element("p", data.error?.message || "伺服器暫時無法處理，請再試一次。"));
      return;
    }
    showResult(data);
  } catch {
    if (pendingRequest === request) {
      result.replaceChildren(element("p", "無法取得結果，請確認本機伺服器已啟動後再試一次。"));
    }
  } finally {
    if (pendingRequest === request) {
      pendingRequest = undefined;
      run.disabled = !previewReady;
    }
  }
});
