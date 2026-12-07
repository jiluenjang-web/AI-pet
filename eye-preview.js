const input = document.querySelector("#image");
const photo = document.querySelector("#photo");
const placeholder = document.querySelector("#placeholder");
const remove = document.querySelector("#remove");
const photoStatus = document.querySelector("#photo-status");
const form = document.querySelector("#demo");
const scenario = document.querySelector("#scenario");
const run = document.querySelector("#run");
const result = document.querySelector("#result");
const tcvmForm = document.querySelector("#tcvm-form");
const tcvmRun = document.querySelector("#tcvm-run");
const tcvmResult = document.querySelector("#tcvm-result");

const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const maxBytes = 10 * 1024 * 1024;
const findings = {
  redness: "發紅",
  discharge: "分泌物",
  cloudiness: "混濁",
  eyelid_swelling: "眼皮腫脹",
  squinting: "瞇眼",
};
const findingLabels = {
  observed: "有觀察到",
  not_observed: "照片中未見",
  unknown: "看不清楚",
};
let photoUrl;
let previewReady = false;
let pendingRequest;
let lastAnalysis;

function element(tag, content) {
  const node = document.createElement(tag);
  node.textContent = content;
  return node;
}

function resetResult() {
  pendingRequest?.abort();
  pendingRequest = undefined;
  run.disabled = !previewReady;
  run.textContent = scenario.value === "live" ? "傳送照片並分析" : "顯示模擬結果";
  result.replaceChildren(element("p", previewReady ? "選好測試情境後，即可顯示結果。" : "請先選取一張照片。"));
  lastAnalysis = undefined;
  tcvmRun.disabled = true;
  tcvmResult.replaceChildren(element("p", "完成照片分析後，才能取得參考。"));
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

scenario.addEventListener("change", resetResult);

function showResult(data) {
  lastAnalysis = data;
  tcvmRun.disabled = data.status !== "ok" || !data.observations;
  if (data.status === "retake_required") {
    const tips = document.createElement("ul");
    for (const tip of data.retake_instructions) tips.append(element("li", tip));
    result.replaceChildren(element("h3", "照片需要重拍"), tips);
    return;
  }
  if (data.status === "unable_to_assess") {
    result.replaceChildren(element("h3", "無法判讀"), element("p", "這次沒有可用的眼睛外觀觀察。"));
    return;
  }

  const details = document.createElement("dl");
  for (const [key, label] of Object.entries(findings)) {
    const row = document.createElement("div");
    row.append(element("dt", label), element("dd", findingLabels[data.observations[key]]));
    details.append(row);
  }
  result.replaceChildren(element("h3", "照片外觀觀察"), details);
}

function showTcvmResult(data) {
  if (data.status === "insufficient_context") {
    tcvmResult.replaceChildren(
      element("h4", "目前資料不足"),
      element("p", "照片線索和問卷還不足以形成中獸醫辨證參考，請補充更多全身症狀，或交由中獸醫師評估。")
    );
    return;
  }
  const heading = element("h4", "可能的辨證線索");
  const list = document.createElement("ol");
  for (const candidate of data.candidates) {
    const item = document.createElement("li");
    item.append(
      element("strong", candidate.name_zh),
      element("span", `（${candidate.evidence_level === "low" ? "低證據等級" : candidate.evidence_level}，僅供參考）`),
      element("p", candidate.pattern_rule)
    );
    list.append(item);
  }
  const safety = element("p", data.safety.message);
  if (data.safety.urgent_eye_signs) safety.className = "warning";
  tcvmResult.replaceChildren(heading, list, safety);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!previewReady || pendingRequest) return;

  const request = new AbortController();
  pendingRequest = request;
  run.disabled = true;
  const body = new FormData();
  body.set("eye_image", input.files[0]);
  body.set("scenario", scenario.value);
  const live = scenario.value === "live";
  result.replaceChildren(element("p", live ? "正在分析照片…" : "正在取得模擬結果…"));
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

tcvmForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (!lastAnalysis?.observations || tcvmRun.disabled) return;
  tcvmRun.disabled = true;
  tcvmResult.replaceChildren(element("p", "正在整理中獸醫辨證參考…"));
  const context = Object.fromEntries([...tcvmForm.querySelectorAll("input[type=checkbox]")].map(input => [input.value, input.checked]));
  context.senior_or_weak = document.querySelector("#age-group").value === "senior_or_weak";
  try {
    const response = await fetch("/api/assess-eye-tcvm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        observations: lastAnalysis.observations,
        context,
        species: document.querySelector("#species").value,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || "無法取得辨證參考。");
    showTcvmResult(data);
  } catch (error) {
    tcvmResult.replaceChildren(element("p", error.message || "無法取得辨證參考，請稍後再試。"));
  } finally {
    tcvmRun.disabled = !lastAnalysis?.observations;
  }
});
