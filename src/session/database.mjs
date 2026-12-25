import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';

export function openDatabase(filename) {
  mkdirSync(dirname(filename), { recursive: true });
  const db = new DatabaseSync(filename);
  try {
    db.exec(`
      PRAGMA foreign_keys = ON;
      PRAGMA busy_timeout = 5000;
      PRAGMA journal_mode = WAL;
      CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        session_version INTEGER NOT NULL CHECK(session_version >= 1),
        pet_id TEXT NOT NULL,
        species TEXT NOT NULL CHECK(species IN ('dog','cat')),
        data_json TEXT NOT NULL CHECK(json_valid(data_json)),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
      ) STRICT;
      CREATE TABLE IF NOT EXISTS health_advice_requests (
        health_advice_request_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(session_id),
        snapshot_json TEXT NOT NULL CHECK(json_valid(snapshot_json)),
        created_at TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'processing' CHECK(status IN ('processing','cancelling','cancelled','completed','failed')),
        error_json TEXT CHECK(error_json IS NULL OR json_valid(error_json)),
        request_status TEXT NOT NULL DEFAULT 'pending' CHECK(request_status IN ('pending','delivered','failed')),
        request_attempts INTEGER NOT NULL DEFAULT 0 CHECK(request_attempts >= 0),
        last_request_at TEXT,
        last_request_error TEXT,
        CHECK((status = 'failed' AND error_json IS NOT NULL) OR (status != 'failed' AND error_json IS NULL))
      ) STRICT;
      CREATE UNIQUE INDEX IF NOT EXISTS one_active_request_per_session
        ON health_advice_requests(session_id) WHERE status IN ('processing','cancelling');
      CREATE TRIGGER IF NOT EXISTS immutable_health_advice_snapshot
        BEFORE UPDATE OF health_advice_request_id, session_id, snapshot_json, created_at ON health_advice_requests
        WHEN NEW.health_advice_request_id IS NOT OLD.health_advice_request_id
          OR NEW.session_id IS NOT OLD.session_id OR NEW.snapshot_json IS NOT OLD.snapshot_json
          OR NEW.created_at IS NOT OLD.created_at
        BEGIN SELECT RAISE(ABORT, 'health advice snapshot is immutable'); END;
      CREATE TRIGGER IF NOT EXISTS immutable_health_advice_terminal_state
        BEFORE UPDATE OF status, error_json ON health_advice_requests
        WHEN OLD.status IN ('completed','failed','cancelled')
          AND (NEW.status IS NOT OLD.status OR NEW.error_json IS NOT OLD.error_json)
        BEGIN SELECT RAISE(ABORT, 'health advice terminal state is immutable'); END;
      CREATE TABLE IF NOT EXISTS images (
        image_id TEXT NOT NULL,
        session_id TEXT NOT NULL REFERENCES sessions(session_id),
        file_path TEXT,
        uploaded_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        PRIMARY KEY(session_id, image_id)
      ) STRICT;
      CREATE INDEX IF NOT EXISTS images_expiry ON images(expires_at) WHERE file_path IS NOT NULL;
    `);
    if(!db.prepare('PRAGMA table_info(health_advice_requests)').all().some(c=>c.name==='report')){
      db.exec('ALTER TABLE health_advice_requests ADD COLUMN report TEXT');
    }
    db.exec(`CREATE TRIGGER IF NOT EXISTS immutable_report BEFORE UPDATE OF report ON health_advice_requests
      WHEN OLD.status IN ('completed','failed','cancelled') OR (NEW.report IS NOT NULL AND NEW.status != 'completed')
      BEGIN SELECT RAISE(ABORT,'report must accompany completion'); END;`);
    return db;
  } catch (error) { db.close(); throw error; }
}
