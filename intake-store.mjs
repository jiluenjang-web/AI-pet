import { DatabaseSync } from "node:sqlite";
import { groups } from "./questions.mjs";

const catalog = new Map(groups.flatMap(([,qs]) => qs.map(q => [q.id,q])));
const check = (condition, status=400) => {
  if (!condition) throw Object.assign(new Error("invalid intake"),{status});
};
function validateValue(q,v) {
  switch (q.type) {
    case "single_choice": return typeof v === "string" && Object.hasOwn(q.choices,v);
    case "multiple_choice": return Array.isArray(v) && v.length > 0 &&
      new Set(v).size === v.length && (!v.includes("none") || v.length === 1) &&
      v.every(x=>typeof x === "string" && Object.hasOwn(q.choices,x));
    case "text": return typeof v === "string" && v.trim().length && v.length <= 500;
    case "number": return Number.isFinite(v) && v >= 0.001;
    case "age": return v && Object.keys(v).length === 3 && Number.isInteger(v.years) &&
      v.years >= 0 && v.years <= 99 && Number.isInteger(v.months) && v.months >= 0 &&
      v.months <= 11 && ["estimated","exact"].includes(v.precision);
  }
}
export function openIntakes(path) {
  const db = new DatabaseSync(path);
  db.exec(`CREATE TABLE IF NOT EXISTS intakes (
    id TEXT PRIMARY KEY, revision INTEGER NOT NULL, updated_at TEXT NOT NULL,
    payload TEXT NOT NULL CHECK(json_valid(payload))
  ) STRICT`);
  const save = db.prepare(`INSERT INTO intakes VALUES (?,1,?,?)
    ON CONFLICT(id) DO UPDATE SET revision=revision+1, updated_at=excluded.updated_at,
    payload=excluded.payload WHERE revision=? RETURNING revision`);
  const get = db.prepare("SELECT revision, payload FROM intakes WHERE id=?");
  const list = db.prepare("SELECT id, updated_at, json_extract(payload,'$.name') AS name FROM intakes ORDER BY updated_at DESC");
  return {
    close:()=>db.close(),
    list:()=>list.all(),
    read(id) {
      const row=get.get(id);
      check(row,404);
      return {...JSON.parse(row.payload),revision:row.revision};
    },
    write(data) {
      const id=data?.session_id;
      check(typeof id === "string" && /^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id));
      check(data.questionnaire_id === "general" && data.questionnaire_version === "general-intake-1");
      check(Number.isSafeInteger(data.revision) && data.revision >= 0);
      check(data.photo_name === null || (typeof data.photo_name === "string" && data.photo_name.length <= 1024));
      check(Array.isArray(data.answers) && data.answers.length <= catalog.size);
      const seen = new Set();
      const answers=data.answers.map(a=>{
        const q=catalog.get(a?.question_id);
        check(q && !seen.has(q.id) && a.question_instance_id==="general-"+id+"-"+q.id);
        seen.add(q.id);
        if (a.answer_state==="answered") check(validateValue(q,a.value));
        else check(a.value===null && q.id!=="species" &&
          (a.answer_state==="unknown" || (a.answer_state==="skipped" && q.id!=="age")));
        return {question_id:q.id,question_instance_id:a.question_instance_id,answer_state:a.answer_state,value:a.value};
      });
      check(seen.has("species") && seen.has("age"));
      const now=new Date().toISOString();
      const payload={session_id:id,questionnaire_id:"general",questionnaire_version:data.questionnaire_version,
        recorded_at:now,photo_name:data.photo_name,answers,name:answers.find(a=>a.question_id==="pet_name")?.value ?? null};
      if (data.revision) check(get.get(id),409);
      const result=save.get(id,now,JSON.stringify(payload),data.revision);
      check(result,409);
      return result;
    }
  };
}
