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
const questions = document.querySelector("#questions");

const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const maxBytes = 10 * 1024 * 1024;
const findingLabels = { observed: "有觀察到", not_observed: "照片中未見", unknown: "看不清楚" };
const sideLabels = { left: "左眼", right: "右眼", unknown: "眼睛（左右不明）" };
const groupLabels = {
  urgent: "是否有以下急症情況？",
  eye: "眼睛相關",
  body: "全身狀況",
  environment: "環境",
};
// 欄位名稱與問卷由 /api/eye-tcvm-knowledge 提供，前端不再寫死
let fieldLabels = {};
let photoUrl;
let previewReady = false;
let pendingRequest;
let lastAnalysis;

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (className) node.className = className;
  return node;
}

async function readJsonResponse(response) {
  try {
    return await response.json();
  } catch {
    return { error: { message: `伺服器回應無法解析（HTTP ${response.status}），請稍後再試。` } };
  }
}

function errorText(data, fallback) {
  const message = data?.error?.message || fallback;
  return data?.error?.request_id ? `${message}（錯誤代碼：${data.error.request_id.slice(0, 8)}）` : message;
}

async function loadKnowledge() {
  try {
    const response = await fetch("/api/eye-tcvm-knowledge");
    const knowledge = await readJsonResponse(response);
    if (!response.ok) throw new Error(errorText(knowledge, "無法載入問卷。"));
    fieldLabels = Object.fromEntries(knowledge.photo_observation_map.map(entry => [entry.id, entry.label]));
    const groups = new Map();
    for (const question of knowledge.context_questions) {
      if (!groups.has(question.group)) groups.set(question.group, []);
      groups.get(question.group).push(question);
    }
    const fieldsets = [...groups].map(([group, items]) => {
      const fieldset = document.createElement("fieldset");
      fieldset.append(element("legend", groupLabels[group] ?? group));
      for (const question of items) {
        const label = element("label", undefined, "check");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.value = question.id;
        label.append(box, question.label);
        fieldset.append(label);
      }
      return fieldset;
    });
    questions.replaceChildren(...fieldsets);
  } catch (error) {
    questions.replaceChildren(element("p", error.message || "無法載入問卷，請重新整理頁面。", "status"));
  }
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

function safetyBox(safety) {
  if (!safety) return [];
  const box = element("p", safety.message, `safety ${safety.level}`);
  box.setAttribute("role", safety.level === "urgent" ? "alert" : "note");
  return [box];
}

function findingCell(value) {
  const cell = document.createElement("td");
  cell.append(element("span", findingLabels[value] ?? value, `pill ${value}`));
  return cell;
}

function observationTable(data) {
  const table = document.createElement("table");
  const head = document.createElement("tr");
  head.append(element("th", "項目"));
  for (const entry of data.per_eye) head.append(element("th", sideLabels[entry.side]));
  if (data.per_eye.length > 1) head.append(element("th", "合併"));
  table.append(head);
  for (const [field, combined] of Object.entries(data.observations)) {
    const row = document.createElement("tr");
    row.append(element("td", fieldLabels[field] ?? field));
    if (field === "anisocoria") {
      // 瞳孔大小不一需兩眼比較，只有合併值
      const cell = findingCell(combined);
      cell.colSpan = data.per_eye.length + (data.per_eye.length > 1 ? 1 : 0);
      row.append(cell);
    } else {
      for (const entry of data.per_eye) row.append(findingCell(entry.findings[field]));
      if (data.per_eye.length > 1) row.append(findingCell(combined));
    }
    table.append(row);
  }
  return table;
}

function showResult(data) {
  lastAnalysis = data;
  tcvmRun.disabled = data.status !== "ok" || !data.observations;
  if (data.status === "retake_required") {
    const tips = document.createElement("ul");
    for (const tip of data.retake_instructions) tips.append(element("li", tip));
    result.replaceChildren(element("h3", "照片需要重拍"), tips, ...(data.safety.level === "urgent" ? safetyBox(data.safety) : []));
    return;
  }
  if (data.status === "unable_to_assess") {
    result.replaceChildren(element("h3", "無法判讀"), element("p", "這次沒有可用的眼睛外觀觀察，請換個角度或光線再拍一張。"));
    return;
  }
  result.replaceChildren(
    element("h3", "照片外觀觀察"),
    ...safetyBox(data.safety),
    observationTable(data),
    element("p", "左右以寵物本身為準。外觀觀察不等於診斷。", "note"),
  );
}

function showTcvmResult(data) {
  const safety = safetyBox(data.safety);
  if (data.status === "urgent_referral") {
    tcvmResult.replaceChildren(element("h4", "請優先就醫"), ...safety);
    return;
  }
  if (data.status === "insufficient_context") {
    tcvmResult.replaceChildren(
      element("h4", "目前資料不足"),
      element("p", "照片線索和問卷還不足以形成中獸醫辨證參考，請補充更多全身症狀，或交由中獸醫師評估。"),
      ...safety,
    );
    return;
  }
  const list = document.createElement("ol");
  for (const candidate of data.candidates) {
    const item = document.createElement("li");
    item.append(
      element("strong", candidate.name_zh),
      element("span", `（${candidate.evidence_level === "low" ? "低證據等級" : candidate.evidence_level}，僅供參考）`),
      element("p", `符合：${[...candidate.photo_matches.map(key => fieldLabels[key] ?? key), ...candidate.context_matches.length ? [`問卷 ${candidate.context_matches.length} 項`] : []].join("、")}`),
      element("p", `辨證需要的全身表現：${candidate.required_non_image_signs.join("、")}`, "note"),
      element("p", candidate.pattern_rule),
    );
    list.append(item);
  }
  tcvmResult.replaceChildren(element("h4", "可能的辨證線索"), list, ...safety);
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
  result.replaceChildren(element("p", live ? "正在分析照片…（失敗時會自動重試）" : "正在取得模擬結果…"));
  try {
    const response = await fetch("/api/analyze-eye", { method: "POST", body, signal: request.signal });
    const data = await readJsonResponse(response);
    if (pendingRequest !== request) return;
    if (!response.ok) {
      result.replaceChildren(element("p", errorText(data, "伺服器暫時無法處理，請再試一次。")));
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
  const context = Object.fromEntries([...tcvmForm.querySelectorAll("input[type=checkbox]")].map(box => [box.value, box.checked]));
  context.senior_or_weak = document.querySelector("#age-group").value === "senior_or_weak";
  try {
    const response = await fetch("/api/assess-eye-tcvm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        observations: lastAnalysis.observations,
        context,
        species: document.querySelector("#species").value,
        request_id: lastAnalysis.meta.request_id,
        pet_id: lastAnalysis.meta.pet_id,
        session_id: lastAnalysis.meta.session_id,
      }),
    });
    const data = await readJsonResponse(response);
    if (!response.ok) throw new Error(errorText(data, "無法取得辨證參考。"));
    showTcvmResult(data);
  } catch (error) {
    tcvmResult.replaceChildren(element("p", error.message || "無法取得辨證參考，請稍後再試。"));
  } finally {
    tcvmRun.disabled = !lastAnalysis?.observations;
  }
});

// 拖曳照片到預覽區
const dropzone = document.querySelector("#dropzone");
for (const type of ["dragenter", "dragover"]) {
  dropzone.addEventListener(type, event => { event.preventDefault(); dropzone.classList.add("dragover"); });
}
for (const type of ["dragleave", "drop"]) {
  dropzone.addEventListener(type, () => dropzone.classList.remove("dragover"));
}
dropzone.addEventListener("drop", event => {
  event.preventDefault();
  if (!event.dataTransfer?.files?.length) return;
  input.files = event.dataTransfer.files;
  input.dispatchEvent(new Event("change"));
});

loadKnowledge();
