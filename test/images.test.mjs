import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm, access, unlink, mkdir, open, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import sharp from 'sharp';
import { createSessionStore } from '../src/session/storage.mjs';
import { createImageStore, validatePhoto, RETENTION_MS } from '../src/session/images.mjs';
import { png, photo } from './helpers.mjs';

async function fixture(t, fs) {
  const directory = await mkdtemp(join(tmpdir(),'ai-pet-images-'));
  let timestamp = Date.parse('2026-12-12T00:00:00.000Z');
  const now = () => new Date(timestamp);
  const store = createSessionStore(directory,{now});
  const s = await store.create({pet_id:'pet-test',species:'dog'});
  const errors=[];
  const images = createImageStore({db:store.db,directory,repoRoot:directory,now,logger:{error:x=>errors.push(x)},...(fs?{fs}:{})});
  t.after(async()=>{await images.drain();await store.close();await rm(directory,{recursive:true,force:true});});
  return {directory,store,s,images,errors,now,advance:ms=>{timestamp+=ms;},row:id=>store.db.prepare('SELECT * FROM images WHERE session_id=? AND image_id=?').get(s.session_id,id)};
}

test('validates actual JPEG/PNG/WebP and rejects unsupported, corrupted and oversized data before persistence',async()=>{
  for(const format of ['jpeg','png','webp']) {
    const bytes=await sharp(png()).toFormat(format).toBuffer();
    const value=await validatePhoto(new File([bytes],'fake.bin',{type:'application/octet-stream'}));
    assert.equal(value.mime,`image/${format}`);
  }
  await assert.rejects(validatePhoto(new File(['not image'],'fake.png',{type:'image/png'})),{code:'unsupported_image_type',status:415});
  await assert.rejects(validatePhoto(new File([png().subarray(0,24)],'bad.png',{type:'image/png'})),{code:'invalid_image_data',status:422});
  const gif=await sharp(png()).gif().toBuffer();
  await assert.rejects(validatePhoto(new File([gif],'fake.png',{type:'image/png'})),{code:'unsupported_image_type',status:415});
  await assert.rejects(validatePhoto(new File([Buffer.alloc(10*1024*1024+1)],'large.png',{type:'image/png'})),{code:'image_too_large',status:413});
});

test('same photo upload retry preserves times; changed bytes cannot overwrite; identity includes session',async t=>{
  const f=await fixture(t);const valid=await validatePhoto(photo());
  const first=await f.images.save(f.s,'img',valid);
  f.advance(1000);
  assert.deepEqual({...await f.images.save(f.s,'img',valid)}, {...first});
  const different=await validatePhoto(new File([png(400,300)],'other.png',{type:'image/png'}));
  await assert.rejects(f.images.save(f.s,'img',different),{code:'image_id_conflict'});
  assert.deepEqual((await f.images.read(f.s.session_id,'img')).buffer,valid.buffer);
  const other=await f.store.create({pet_id:'other',species:'cat'});
  await f.images.save(other,'img',different);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM images').get().n,2);
});

test('successful read renews 30 days without changing uploaded_at, session version or snapshots; expired read cannot revive',async t=>{
  const f=await fixture(t); const original=await f.images.save(f.s,'img',await validatePhoto(photo()));
  f.store.db.prepare('INSERT INTO health_advice_requests(health_advice_request_id,session_id,snapshot_json,created_at) VALUES (?,?,?,?)').run('request',f.s.session_id,'{}',original.uploaded_at);
  f.advance(8*24*60*60*1000);
  await f.images.read(f.s.session_id,'img');
  const renewed=f.row('img');assert.equal(renewed.uploaded_at,original.uploaded_at);assert.equal(renewed.expires_at,new Date(f.now().getTime()+RETENTION_MS).toISOString());
  assert.equal((await f.store.run(f.s.session_id)).session_version,1);
  assert.equal(f.store.db.prepare('SELECT snapshot_json FROM health_advice_requests').get().snapshot_json,'{}');
  f.advance(RETENTION_MS);
  await assert.rejects(f.images.read(f.s.session_id,'img'),{code:'image_expired',status:410});
  assert.equal(f.row('img').expires_at,renewed.expires_at);
  assert.equal(await f.images.cleanup(),1);
  assert.equal(f.row('img').file_path,null);
  assert.equal(f.row('img').uploaded_at,original.uploaded_at);
  await assert.rejects(access(join(f.directory,original.file_path)),{code:'ENOENT'});
});

test('missing original and other read failures do not renew or delete results',async t=>{
  let failRead=false;
  const f=await fixture(t,{mkdir,open,unlink,readFile:async path=>{if(failRead)throw Object.assign(Error('denied'),{code:'EACCES'});return readFile(path);}});
  const row=await f.images.save(f.s,'img',await validatePhoto(photo()));f.advance(1000);
  failRead=true;
  await assert.rejects(f.images.read(f.s.session_id,'img'),{code:'image_read_failed',status:500});
  assert.equal(f.row('img').expires_at,row.expires_at);
  failRead=false;await unlink(join(f.directory,row.file_path));
  await assert.rejects(f.images.read(f.s.session_id,'img'),{code:'image_file_missing',status:404});
  await assert.rejects(f.images.read(f.s.session_id,'unknown'),{code:'image_not_found',status:404});
});

test('cleanup failure keeps path, continues other images, and next pass retries',async t=>{
  let fail=true;
  const f=await fixture(t,{mkdir,open,readFile,unlink:async path=>{if(fail&&path.endsWith('first.png'))throw Object.assign(Error('locked'),{code:'EBUSY'});return unlink(path);}});
  const photoData=await validatePhoto(photo());
  const first=await f.images.save(f.s,'first',photoData);await f.images.save(f.s,'second',photoData);
  f.advance(RETENTION_MS);
  assert.equal(await f.images.cleanup(),1);assert.equal(f.row('first').file_path,first.file_path);assert.equal(f.row('second').file_path,null);assert.equal(f.errors.length,1);
  fail=false;assert.equal(await f.images.cleanup(),1);assert.equal(f.row('first').file_path,null);
});

test('read/renew and cleanup serialize so an in-flight unexpired read is not deleted',async t=>{
  let release,entered;
  const started=new Promise(r=>{entered=r;});const gate=new Promise(r=>{release=r;});
  const f=await fixture(t,{mkdir,open,unlink,readFile:async path=>{entered();await gate;return readFile(path);}});
  await f.images.save(f.s,'img',await validatePhoto(photo()));f.advance(RETENTION_MS-1);
  const read=f.images.read(f.s.session_id,'img');await started;f.advance(2);
  const cleanup=f.images.cleanup();release();await read;
  assert.equal(await cleanup,0);assert.notEqual(f.row('img').file_path,null);
});

test('file save failure and SQLite insert failure leave no successful image row or new file',async t=>{
  const f=await fixture(t,{mkdir:async()=>{throw Object.assign(Error('full'),{code:'ENOSPC'});},open,unlink,readFile});
  const valid=await validatePhoto(photo());
  await assert.rejects(f.images.save(f.s,'img',valid),{code:'image_save_failed',status:500});assert.equal(f.row('img'),undefined);
  const other=createImageStore({db:f.store.db,directory:f.directory,repoRoot:f.directory,now:f.now,logger:{error(){}}});
  f.store.db.exec("CREATE TRIGGER reject_image BEFORE INSERT ON images BEGIN SELECT RAISE(ABORT,'test disk failure'); END;");
  await assert.rejects(other.save(f.s,'img',valid),{code:'image_save_failed'});
  await assert.rejects(access(join(f.directory,'images',f.s.session_id,'img.png')),{code:'ENOENT'});
});
