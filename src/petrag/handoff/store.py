"""我們這邊的資料庫：請求狀態與產生的報告。

不另存問卷和照片結果：原始資料由 Node 的 SQLite 保存，
要用時以同一個 health_advice_request_id 向 Node 讀固定快照。
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TERMINAL = ("completed", "failed", "cancelled")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS advice_jobs (
    id          TEXT PRIMARY KEY,                    -- health_advice_request_id
    status      TEXT NOT NULL CHECK (status IN ('processing','cancelling','completed','failed','cancelled')),
    error_json  TEXT,                                -- status = failed 時的 {code, message}
    report_json TEXT,                                -- status = completed 時的報告
    callback    TEXT NOT NULL DEFAULT 'pending'      -- 終態有沒有回報給 Node
                CHECK (callback IN ('pending','confirmed','rejected')),
    created_at  TEXT NOT NULL,
    finished_at TEXT
)"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobStore:
    """每個方法各自是一筆交易；多執行緒共用一條連線，所以用鎖保護。"""

    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock, self._db:
            self._db.execute(_SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM advice_jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        """最新的請求在前。"""
        with self._lock:
            return [dict(r) for r in self._db.execute(
                "SELECT * FROM advice_jobs ORDER BY rowid DESC LIMIT ?", (limit,))]

    def create(self, job_id: str, status: str = "processing") -> bool:
        """回傳 True 代表這次新建；同一個 ID 已存在就不動它。"""
        finished = _now() if status in TERMINAL else None
        with self._lock, self._db:
            cur = self._db.execute(
                "INSERT OR IGNORE INTO advice_jobs(id,status,created_at,finished_at) VALUES (?,?,?,?)",
                (job_id, status, _now(), finished))
        return cur.rowcount == 1

    def request_cancel(self, job_id: str) -> None:
        with self._lock, self._db:
            self._db.execute("UPDATE advice_jobs SET status='cancelling' WHERE id=? AND status='processing'",
                             (job_id,))

    def finish(self, job_id: str, status: str, *, report: dict | None = None,
               error: dict[str, str] | None = None) -> str:
        """寫入終態並回傳實際的狀態。已是終態不覆寫；取消中的任務一律以 cancelled 結束。"""
        with self._lock, self._db:
            row = self._db.execute("SELECT status FROM advice_jobs WHERE id=?", (job_id,)).fetchone()
            if row["status"] in TERMINAL:
                return row["status"]
            if row["status"] == "cancelling":
                status, report, error = "cancelled", None, None
            self._db.execute(
                "UPDATE advice_jobs SET status=?,report_json=?,error_json=?,finished_at=? WHERE id=?",
                (status, json.dumps(report, ensure_ascii=False) if report is not None else None,
                 json.dumps(error, ensure_ascii=False) if error is not None else None, _now(), job_id))
        return status

    def set_callback(self, job_id: str, callback: str) -> None:
        with self._lock, self._db:
            self._db.execute("UPDATE advice_jobs SET callback=? WHERE id=?", (callback, job_id))

    def recover(self, error: dict[str, str]) -> None:
        """服務重啟：沒跑完的不自動重跑。取消中的算已取消，分析中的算失敗。"""
        with self._lock, self._db:
            self._db.execute("UPDATE advice_jobs SET status='cancelled',finished_at=? WHERE status='cancelling'",
                             (_now(),))
            self._db.execute("UPDATE advice_jobs SET status='failed',error_json=?,finished_at=? "
                             "WHERE status='processing'", (json.dumps(error, ensure_ascii=False), _now()))

    def unconfirmed(self) -> list[str]:
        with self._lock:
            return [r["id"] for r in self._db.execute(
                "SELECT id FROM advice_jobs WHERE callback='pending' "
                "AND status IN ('completed','failed','cancelled')")]
