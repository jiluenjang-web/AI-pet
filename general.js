import {groups} from "./questions.mjs";
const form = document.querySelector("#intake");
const progress = document.querySelector("#progress");
const key = "pet-general-v1";
const fields = [];
const make = (tag,text) => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  return el;
};
let saved;
try { saved = JSON.parse(sessionStorage.getItem(key)); } catch {}
const session = saved?.id || crypto.randomUUID();
let revision = saved?.revision ?? 0;
let photoName = saved?.photoName ?? null;
const storage = document.querySelector("#storage");
const feedback = document.querySelector("#save-status");
const records = document.querySelector("#records");
const image = document.querySelector("#image");
let edits=0;
async function api(path="/api/intakes",options) {
  const response=await fetch(path,options);
  const data=await response.json();
  if (!response.ok) throw Error(data.error.message);
  return data;
}
async function refresh() {
  try {
    const rows=await api();
    records.replaceChildren(new Option("請選擇紀錄",""));
    for (const row of rows) records.add(new Option(
      (row.name || "未命名")+" · "+new Date(row.updated_at).toLocaleString()+" · "+row.id.slice(0,6),row.id));
    if (revision) records.value=session;
  } catch { storage.textContent="無法取得清單，請確認新版伺服器已啟動。"; }
}
document.querySelector("#load").onclick=async()=>{
  if (!records.value || !confirm("載入會取代目前草稿和預覽，確定繼續嗎？")) return;
  const before=edits;
  try {
    const data=await api("/api/intakes/"+records.value);
    if (before!==edits) throw Error("草稿已變更，請重試。");
    const draft={};
    for (const a of data.answers) {
      const q=groups.flatMap(g=>g[1]).find(q=>q.id===a.question_id);
      const v=a.value;
      const state=a.answer_state==="answered" ? (q.type==="single_choice" ? v : "") : a.answer_state;
      const values=q.type==="age" ? [v?.years??"",v?.months??"",v?.precision??"exact"] :
        q.type==="multiple_choice" ? Object.keys(q.choices).map(k=>v?.includes(k)??false) : [v??""];
      draft[q.id]={state,values};
    }
    sessionStorage.setItem(key,JSON.stringify({id:data.session_id,revision:data.revision,photoName:data.photo_name,draft}));
    location.reload();
  } catch(e) { storage.textContent="無法載入。"+e.message; }
};
function select(options) {
  const el = make("select");
  for (const [v,label] of Object.entries(options)) el.add(new Option(label,v));
  return el;
}
function field(q,root) {
  const box = make("fieldset");
  box.className = "q q-"+q.type;
  const multi = q.type === "multiple_choice";
  box.append(make("legend", q.label + (multi ? "（可複選）" : "")));
  root.append(box);
  const inputs = [];
  const required = ["age","species"].includes(q.id);
  const states = q.id === "species" ? {} : {unknown:"不確定",...(!required && {skipped:"跳過"})};
  const state = select({"":q.choices && !multi ? "請選擇" : "自行填寫",...(!multi && q.choices),...states});
  state.setAttribute("aria-label",q.label);
  state.name = q.id;
  state.required = q.id === "species";
  function add(el,name,label) {
    el.name = q.id+"_"+name;
    el.setAttribute("aria-label",label);
    inputs.push(el);
    const wrap = make("label");
    wrap.append(el,label);
    box.append(wrap);
  }
  if (multi) {
    for (const [value,label] of Object.entries(q.choices)) {
      const el = make("input");
      el.type = "checkbox";
      el.value = value;
      add(el,value,label);
      el.onchange = () => {
        if (el.checked) for (const other of inputs)
          if (other !== el && (value === "none" || other.value === "none")) other.checked = false;
        update();
      };
    }
  } else if (q.type === "age") {
    for (const [name,label,max] of [["years","歲",99],["months","個月",11]]) {
      const el = make("input");
      Object.assign(el,{type:"number",min:"0",max,step:"1",required:true,placeholder:"0"});
      add(el,name,label);
    }
    add(select({exact:"已知",estimated:"估計"}),"precision","年齡來源");
    box.append(make("small","請填歲和月，不滿一歲填 0 歲，未滿一個月填 0 歲 0 個月。"));
  } else if (!q.choices) {
    const el = make(q.type === "text" ? "textarea" : "input");
    if (q.type === "text") { el.maxLength = 500; el.rows = 2; }
    else Object.assign(el,{type:"number",min:"0.001",step:"any"});
    el.name = q.id+"_value";
    el.setAttribute("aria-label",q.label);
    inputs.push(el);
    box.append(el);
  }
  if (inputs.length) {
    const row = make("div");
    row.className = "state-row";
    row.append(make("span","填答方式"),state);
    box.append(row);
  } else box.append(state);
  if (required) box.classList.add("required");
  const draft = saved?.draft?.[q.id];
  if (draft) {
    state.value = draft.state;
    inputs.forEach((el,i) => { if (multi) el.checked = draft.values[i]; else el.value = draft.values[i]; });
  }
  function read() {
    const special = Object.hasOwn(states,state.value);
    inputs.forEach(el => el.disabled = special);
    const values = inputs.map(el=>multi ? el.checked : el.value);
    let value = state.value;
    if (multi) value = inputs.filter(el=>el.checked).map(el=>el.value);
    else if (q.type === "age") value = values.slice(0,2).includes("") ? null :
      {years:Number(values[0]),months:Number(values[1]),precision:values[2]};
    else if (inputs.length) value = q.type === "text" ? values[0].trim() : Number(values[0]);
    const filled = multi ? value.length > 0 : Boolean(value) && inputs.every(el=>el.validity.valid);
    const status = special ? state.value : filled ? "answered" : "unanswered";
    box.dataset.state = status;
    return {draft:{state:state.value,values},answer:{question_id:q.id,question_instance_id:"general-"+session+"-"+q.id,
      answer_state:status,value:status === "answered" ? value : null}};
  }
  return read;
}
for (const [title,questions] of groups) {
  const section = make("details");
  section.open = fields.length === 0;
  const summary = make("summary",title);
  const root = make("div");
  root.className = "fields";
  section.append(summary,root);
  document.querySelector("#groups").append(section);
  const readers = questions.map(q=>field(q,root));
  fields.push({title,summary,readers});
}
function update() {
  const draft = {}, answers = [];
  let total = 0;
  for (const {title,summary,readers} of fields) {
    const start = answers.length;
    for (const read of readers) {
      const {draft:entry,answer} = read();
      draft[answer.question_id] = entry;
      if (answer.answer_state !== "unanswered") answers.push(answer);
    }
    total += readers.length;
    const done = answers.length-start;
    summary.replaceChildren(make("span",title),make("span",done+" / "+readers.length));
    summary.lastChild.className = "count";
    summary.parentElement.classList.toggle("complete",done===readers.length);
  }
  progress.textContent = "已記錄 "+answers.length+"／"+total+" 題（含不確定與跳過）";
  try { sessionStorage.setItem(key,JSON.stringify({id:session,revision,photoName,draft})); }
  catch { progress.textContent += "。無法暫存，請先下載再離開。"; }
  return answers;
}
function changed() {
  edits++;
  feedback.textContent="有尚未儲存的變更。";
  update();
}
form.oninput = changed;
form.onchange = changed;
image.addEventListener("change",()=>{photoName=null;changed();});
document.querySelector("#remove").addEventListener("click",()=>{photoName=null;changed();});
form.addEventListener("invalid",e=>e.target.closest("details").open = true,true);
form.onsubmit = async event => {
  event.preventDefault();
  const answers = update();
  const data = {session_id:session,questionnaire_id:"general",questionnaire_version:"general-intake-1",
    recorded_at:new Date().toISOString(),photo_name:image.files[0]?.name ?? photoName,answers};
  if (event.submitter?.id!=="download") {
    const before=edits;
    const buttons=form.querySelectorAll("button");
    buttons.forEach(b=>b.disabled=true);
    document.querySelector("#load").disabled=true;
    feedback.textContent="儲存中…";
    try {
      const result=await api("/api/intakes",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...data,revision})});
      revision=result.revision;
      if (edits===before) photoName=data.photo_name;
      update();
      storage.textContent="正在編輯第 "+revision+" 版。"+(photoName ? "關聯檔名為 "+photoName : "");
      feedback.textContent=edits===before ? "已儲存至 SQLite，第 "+revision+" 版。" : "已儲存，仍有新修改尚未儲存。";
      await refresh();
    } catch(e) { feedback.textContent="未儲存。"+e.message; }
    finally {
      buttons.forEach(b=>b.disabled=false);
      document.querySelector("#load").disabled=false;
    }
    return;
  }
  const link = make("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  link.download = "pet-general-"+session+".json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
};
document.querySelector("#restart").onclick = () => {
  if (!confirm("將清除本頁草稿與照片，已存入 SQLite 的紀錄會保留。確定換一隻寵物嗎？")) return;
  document.querySelector("#remove").click();
  try { sessionStorage.removeItem(key); } catch {}
  location.reload();
};
update();
if (revision) storage.textContent="正在編輯第 "+revision+" 版的分頁草稿。"+(photoName ? "關聯檔名為 "+photoName : "");
refresh();
