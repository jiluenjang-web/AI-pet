import {test} from "node:test";
import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {openIntakes} from "./intake-store.mjs";
import {groups} from "./questions.mjs";
import {checkEyePhoto} from "./eye-vision.mjs";

function sample(){
  const id=randomUUID();
  const answers=groups.flatMap(g=>g[1]).map(q=>{
    const first=Object.keys(q.choices??{})[0];
    const value={text:"測試",age:{years:0,months:7,precision:"estimated"},number:2.5,
      single_choice:first,multiple_choice:[first]}[q.type];
    return {question_id:q.id,question_instance_id:"general-"+id+"-"+q.id,answer_state:"answered",value};
  });
  return {session_id:id,revision:0,questionnaire_id:"general",questionnaire_version:"general-intake-1",photo_name:"pet.jpg",answers};
}
test("46 answers persist across restart and edits preserve other pets",t=>{
  const dir=mkdtempSync(join(tmpdir(),"eye-intake-"));
  const path=join(dir,"test.sqlite");
  let db=openIntakes(path);
  t.after(()=>{db.close();rmSync(dir,{recursive:true,force:true});});
  const s=sample();
  assert.equal(s.answers.length,46);
  db.write(s);
  db.write(sample());
  db.close();
  db=openIntakes(path);
  const saved=db.read(s.session_id);
  assert.deepEqual(saved.answers,s.answers);
  assert.equal(saved.photo_name,"pet.jpg");
  Object.assign(saved.answers[1],{answer_state:"unknown",value:null});
  Object.assign(saved.answers[2],{answer_state:"skipped",value:null});
  assert.equal(db.write(saved).revision,2);
  assert.throws(()=>db.write(saved),{status:409});
  assert.deepEqual(db.read(s.session_id).answers,saved.answers);
  assert.equal(db.list().length,2);
});
test("reject incomplete, invalid, duplicate or contradictory data",()=>{
  const db=openIntakes(":memory:");
  for(const change of [a=>a.shift(),a=>a[1].value.months=12,a=>a.push(a[0]),
    a=>a.find(x=>x.question_id==="medications").value=["none","oral"],
    a=>a[0].value="other",a=>a[0].question_instance_id="wrong"]){
    const s=sample();change(s.answers);
    assert.throws(()=>db.write(s),{status:400});
  }
  assert.equal(db.list().length,0);
  db.close();
});
test("quality only, no health findings",async()=>{
  for(const clear of [true,false]){
    const text=JSON.stringify({clear,eyes_visible:"one",unusable_issues:clear?[]:["blur"]});
    const fetchImpl=async()=>Response.json({candidates:[{finishReason:"STOP",content:{parts:[{text}]}}]});
    const r=await checkEyePhoto(new Blob(["example"]),{fetchImpl,model:"mock"});
    assert.equal(r.status,clear?"ok":"retake_required");
    assert.equal("observations" in r,false);
  }
});
