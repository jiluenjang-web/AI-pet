import { createHash, randomUUID } from 'node:crypto';
import { mkdir, open, readFile, unlink } from 'node:fs/promises';
import { dirname, join, relative, resolve, sep } from 'node:path';
import sharp from 'sharp';
import { assert, InputError } from '../validation.mjs';

export const RETENTION_MS = 30 * 24 * 60 * 60 * 1000;
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const formats = { jpeg: ['image/jpeg', 'jpg'], png: ['image/png', 'png'], webp: ['image/webp', 'webp'] };
const hash = buffer => createHash('sha256').update(buffer).digest('hex');

export async function validatePhoto(photo) {
  assert(photo.size <= MAX_IMAGE_BYTES, '照片超過 10 MB，請縮小後重新上傳。', 'image_too_large', 413);
  const buffer = Buffer.from(await photo.arrayBuffer());
  let metadata;
  try { metadata = await sharp(buffer, { failOn: 'warning' }).metadata(); }
  catch {
    const signature = buffer.subarray(0, 12);
    const supported = signature.subarray(0, 3).equals(Buffer.from([255, 216, 255])) || signature.subarray(0, 4).equals(Buffer.from([137, 80, 78, 71])) || (signature.toString('ascii', 0, 4) === 'RIFF' && signature.toString('ascii', 8, 12) === 'WEBP');
    throw new InputError(supported ? '照片無法讀取，請重新選擇檔案。' : '請上傳 JPEG、PNG 或 WebP 照片。', supported ? 'invalid_image_data' : 'unsupported_image_type', supported ? 422 : 415);
  }
  const format = formats[metadata.format];
  assert(format, '請上傳 JPEG、PNG 或 WebP 照片。', 'unsupported_image_type', 415);
  try { await sharp(buffer, { failOn: 'warning' }).raw().toBuffer(); }
  catch { throw new InputError('照片無法讀取，請重新選擇檔案。', 'invalid_image_data', 422); }
  return { buffer, mime: format[0], extension: format[1], digest: hash(buffer) };
}

export function createImageStore({ db, directory, repoRoot, now = () => new Date(), logger = console, fs = { mkdir, open, readFile, unlink } }) {
  const imageRoot = resolve(directory, 'images');
  let queue = Promise.resolve();
  // Serialize original reads/renewals, writes and deletion, including awaits on disk.
  function locked(action) { const task = queue.catch(() => {}).then(action); queue = task; return task; }
  const get = db.prepare('SELECT * FROM images WHERE session_id=? AND image_id=?');
  function pathOf(row) {
    const path = resolve(repoRoot, row.file_path);
    assert(path.startsWith(imageRoot + sep), '原圖路徑不合法。', 'image_read_failed', 500);
    return path;
  }
  function ids(sessionId, imageId) {
    assert(/^[a-f0-9-]{36}$/i.test(sessionId) && /^[\w-]{1,80}$/.test(imageId), '照片識別碼不合法。');
  }
  return {
    save(s, imageId, photo) {
      return locked(async () => {
        ids(s.session_id, imageId);
        const existing = get.get(s.session_id, imageId);
        if (existing) {
          let digest = s.image_hashes?.[imageId];
          if (existing.file_path) {
            try { digest = hash(await fs.readFile(pathOf(existing))); }
            catch (error) { if (error.code !== 'ENOENT') throw error; }
          }
          assert(digest && digest === photo.digest, '照片內容已改變或無法核對，請使用新的 image_id。', 'image_id_conflict', 409);
          // An expired/deleted original is not resurrected by an upload retry.
          return existing;
        }
        const path = join(imageRoot, s.session_id, `${imageId}.${photo.extension}`);
        let created = false, handle;
        try {
          await fs.mkdir(dirname(path), { recursive: true });
          try { handle = await fs.open(path, 'wx', 0o600); created = true; await handle.writeFile(photo.buffer); await handle.sync(); }
          catch (error) {
            if (error.code !== 'EEXIST') throw error;
            assert(hash(await fs.readFile(path)) === photo.digest, '照片內容已改變，請使用新的 image_id。', 'image_id_conflict', 409);
          } finally { if (handle) { await handle.close(); handle = null; } }
          const timestamp = now();
          const row = { image_id: imageId, session_id: s.session_id, file_path: relative(repoRoot, path).split(sep).join('/'), uploaded_at: timestamp.toISOString(), expires_at: new Date(timestamp.getTime() + RETENTION_MS).toISOString() };
          db.prepare('INSERT INTO images VALUES (?,?,?,?,?)').run(row.image_id, row.session_id, row.file_path, row.uploaded_at, row.expires_at);
          return row;
        } catch (error) {
          if (handle) await handle.close().catch(() => {});
          if (created) await fs.unlink(path).catch(e => logger.error?.(`原圖保存補償失敗: ${e.code}`));
          if (error instanceof InputError) throw error;
          logger.error?.(`原圖保存失敗: ${error.code || 'storage_error'}`);
          throw new InputError('照片保存失敗，請稍後再試。', 'image_save_failed', 500);
        }
      });
    },
    read(sessionId, imageId) {
      return locked(async () => {
        ids(sessionId, imageId);
        const row = get.get(sessionId, imageId);
        assert(row, '找不到指定的照片。', 'image_not_found', 404);
        assert(row.expires_at > now().toISOString(), '原圖已到期，請重新上傳。', 'image_expired', 410);
        assert(row.file_path, '原圖無法取得，請重新上傳。', 'image_file_missing', 404);
        let buffer;
        try { buffer = await fs.readFile(pathOf(row)); }
        catch (error) {
          if (error.code === 'ENOENT') throw new InputError('原圖無法取得，請重新上傳。', 'image_file_missing', 404);
          logger.error?.(`原圖讀取失敗: ${error.code || 'storage_error'}`);
          throw new InputError('原圖暫時無法讀取，請稍後再試。', 'image_read_failed', 500);
        }
        try { db.prepare('UPDATE images SET expires_at=? WHERE session_id=? AND image_id=?').run(new Date(now().getTime() + RETENTION_MS).toISOString(), sessionId, imageId); }
        catch { throw new InputError('原圖暫時無法讀取，請稍後再試。', 'image_read_failed', 500); }
        const ext = row.file_path.split('.').pop();
        const mime = Object.values(formats).find(x => x[1] === ext)?.[0];
        assert(mime, '原圖暫時無法讀取，請稍後再試。', 'image_read_failed', 500);
        return { buffer, mime };
      });
    },
    cleanup() {
      return locked(async () => {
        let removed = 0;
        const rows = db.prepare('SELECT * FROM images WHERE file_path IS NOT NULL AND expires_at <= ?').all(now().toISOString());
        for (const row of rows) {
          try {
            try { await fs.unlink(pathOf(row)); } catch (error) { if (error.code !== 'ENOENT') throw error; }
            db.prepare('UPDATE images SET file_path=NULL WHERE session_id=? AND image_id=?').run(row.session_id, row.image_id);
            removed++;
          } catch (error) { logger.error?.(`原圖清理失敗 ${row.image_id}: ${error.code || 'storage_error'}`); }
        }
        return removed;
      });
    },
    async drain() { await queue.catch(() => {}); },
  };
}
