"""HTTP 入口。只用標準函式庫，和 http_source.py 一樣不加套件。

契約內（Node 呼叫）：
    POST /api/health-advice-requests              {"health_advice_request_id": id} → 202
    POST /api/health-advice-requests/{id}/cancel  空 body → cancelling 202；cancelled、completed 200
我們自己加的（契約的 report 只有純文字，這裡是完整的 JSON，給開發時查看）：
    GET  /api/health-advice-requests/{id}/report  → 200 報告；還沒完成 409；沒有這個 ID 404
"""
from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

from petrag.handoff.service import PATH, AdviceService

log = logging.getLogger(__name__)
MAX_BODY = 64 * 1024


def make_server(service: AdviceService, host: str = "127.0.0.1", port: int = 8767) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _error(self, status: int, code: str, message: str) -> None:
            self._send(status, {"error": {"code": code, "message": message}})

        def _job_id(self, action: str) -> str | None:
            """/api/health-advice-requests/{id}/{action} → id"""
            parts = self.path.split("?", 1)[0].removeprefix(PATH + "/").split("/")
            return unquote(parts[0]) if self.path.startswith(PATH + "/") \
                and len(parts) == 2 and parts[0] and parts[1] == action else None

        def do_GET(self) -> None:
            job_id = self._job_id("report")
            job = service.store.get(job_id) if job_id else None
            if job is None:
                return self._error(404, "not_found", "找不到指定的健康建議請求。")
            if job["status"] != "completed":
                return self._error(409, "report_not_ready", f"沒有報告，目前狀態：{job['status']}。")
            self._send(200, json.loads(job["report_json"]))

        def do_POST(self) -> None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                return self._error(413, "request_too_large", "請求內容過大。")
            body = self.rfile.read(length)
            if self.path.split("?", 1)[0] == PATH:
                try:
                    payload = json.loads(body)
                except ValueError:
                    payload = None
                job_id = payload.get("health_advice_request_id") if isinstance(payload, dict) else None
                if not isinstance(job_id, str) or not job_id or len(payload) != 1:
                    return self._error(400, "invalid_request", "需要 health_advice_request_id。")
                service.start(job_id)
                return self._send(202, {"health_advice_request_id": job_id})
            job_id = self._job_id("cancel")
            if job_id is None:
                return self._error(404, "not_found", "找不到入口。")
            status = service.cancel(job_id)
            if status == "failed":      # 契約的取消回覆沒有 failed；會另外回報原本的失敗狀態
                return self._error(409, "analysis_already_failed", "分析已失敗，將重新回報原狀態。")
            self._send(202 if status == "cancelling" else 200,
                       {"health_advice_request_id": job_id, "status": status})

        def log_message(self, fmt: str, *args) -> None:
            log.info(fmt, *args)

    return ThreadingHTTPServer((host, port), Handler)
