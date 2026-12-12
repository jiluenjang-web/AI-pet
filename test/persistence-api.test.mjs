import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm, mkdir, writeFile, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { createAppServer } from '../src/server.mjs';
import { RETENTION_MS } from '../src/session/images.mjs';
import { png } from './helpers.mjs';

async function start(directory, options={}) {
  const server=createAppServer({dataDir:directory,logger:{error(){}},...options});
  await server.ready;await new Promise(r=>server.listen(0,'127.0.0.1',r));
  return {server,base:`http://127.0.0.1:${server.address().port}`,async close(){await new Promise(r=>server.close(r));await server.storageClosed;}};
}
const post=value=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
async function upload(base,s,id='tongue') {
  const form=new FormData();form.set('mode','mock');form.set('metadata',JSON.stringify({pet_id:s.pet_id,session_id:s.session_id,species:s.species,body_part:'tongue',images:[{image_id:id}]}));
  form.set(`image:${id}`,new File([png()],'photo.png',{type:'image/png'}));
  const response=await fetch(`${base}/api/sessions/${s.session_id}/images`,{method:'POST',body:form});assert.equal(response.status,200);return response.json();
}

test('HTTP original endpoint renews retention, isolates sessions, preserves versions, and survives server restart',async t=>{
  const directory=await mkdtemp(join(tmpdir(),'ai-pet-api-storage-'));let app;
  t.after(async()=>{if(app)await app.close();await rm(directory,{recursive:true,force:true});});
  let time=Date.parse('2026-12-12T00:00:00.000Z'); const now=()=>new Date(time);
  app=await start(directory,{now});
  let s=await(await fetch(app.base+'/api/sessions',post({pet_id:'pet-test',species:'dog'}))).json();assert.equal(s.session_version,1);
  s=await upload(app.base,s);assert.equal(s.session_version,2);
  const path=`/api/sessions/${s.session_id}/images/tongue`;
  time+=8*86400000;
  const response=await fetch(app.base+path);assert.equal(response.status,200);assert.equal(response.headers.get('content-type'),'image/png');assert.equal(response.headers.get('cache-control'),'no-store');assert.deepEqual(Buffer.from(await response.arrayBuffer()),png());
  const db=new DatabaseSync(join(directory,'ai-pet.sqlite'));
  const original=db.prepare('SELECT * FROM images').get();assert.equal(original.expires_at,new Date(time+RETENTION_MS).toISOString());assert.ok(!JSON.stringify(s).includes('file_path'));
  const other=await(await fetch(app.base+'/api/sessions',post({pet_id:'other',species:'cat'}))).json();
  const missing=await fetch(`${app.base}/api/sessions/${other.session_id}/images/tongue`);assert.equal(missing.status,404);assert.equal((await missing.json()).error.code,'image_not_found');
  db.close();
  await app.close();app=null;app=await start(directory,{now});
  const restored=await(await fetch(`${app.base}/api/sessions/${s.session_id}`)).json();assert.equal(restored.session_version,2);assert.deepEqual(restored.package,s.package);
  time+=RETENTION_MS;
  const expired=await fetch(app.base+path);assert.equal(expired.status,410);assert.equal((await expired.json()).error.code,'image_expired');
  const stillSaved=await(await fetch(`${app.base}/api/sessions/${s.session_id}`)).json();assert.equal(stillSaved.session_version,2);assert.deepEqual(stillSaved.package,s.package);
});

test('startup removes only legacy session JSON, cleans expired originals, and periodic cleanup handles later expiry',async t=>{
  const directory=await mkdtemp(join(tmpdir(),'ai-pet-startup-'));let app;
  t.after(async()=>{if(app)await app.close();await rm(directory,{recursive:true,force:true});});
  let time=Date.parse('2026-12-12T00:00:00.000Z');const now=()=>new Date(time);
  app=await start(directory,{now});
  const s=await(await fetch(app.base+'/api/sessions',post({pet_id:'pet',species:'cat'}))).json();await upload(app.base,s);
  await app.close();app=null;
  await mkdir(join(directory,'sessions'));await mkdir(join(directory,'migrations'));
  const legacy='84258180-bdfa-48e9-963f-c6ed5665b701.json';
  await writeFile(join(directory,'sessions',legacy),'old');await writeFile(join(directory,'migrations','keep.txt'),'preserve');
  time+=RETENTION_MS;
  app=await start(directory,{now,cleanupIntervalMs:20});
  await assert.rejects(readFile(join(directory,'sessions',legacy)),{code:'ENOENT'});assert.equal(await readFile(join(directory,'migrations','keep.txt'),'utf8'),'preserve');
  const db=new DatabaseSync(join(directory,'ai-pet.sqlite'));
  assert.equal(db.prepare('SELECT file_path FROM images WHERE image_id=?').get('tongue').file_path,null);
  await upload(app.base,s,'second');time+=RETENTION_MS;
  const deadline=Date.now()+2000;
  while(db.prepare('SELECT file_path FROM images WHERE image_id=?').get('second').file_path!==null&&Date.now()<deadline)await new Promise(r=>setTimeout(r,10));
  assert.equal(db.prepare('SELECT file_path FROM images WHERE image_id=?').get('second').file_path,null);db.close();
});
