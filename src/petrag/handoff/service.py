"""收到請求後的流程：讀固定快照 → 轉成 PetProfile → 跑 pipeline → 存報告 → 回報 Node。

規則來自 doc/spec/health-advice.md：同一個 ID 只分析一次、先到的取消要記住、
終態不覆寫、回報沒被確認就重送但不重新分析。
"""
from __future__ import annotations

import json
import logging
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from petrag.handoff.report_text import report_text
from petrag.handoff.store import TERMINAL, JobStore
from petrag.sources import (HttpSource, ProfileError, SourceError, data_notes,
                            from_session_package)

log = logging.getLogger(__name__)

PATH = "/api/health-advice-requests"
RETRYABLE = {408, 429, 500, 502, 503, 504}

# 會直接顯示給飼主，不放程式的原始錯誤
ANALYSIS_FAILED = {"code": "analysis_failed", "message": "健康建議分析失敗，請稍後再試。"}
SNAPSHOT_UNAVAILABLE = {"code": "snapshot_unavailable", "message": "讀取不到這次檢查的資料，請重新分析。"}
INVALID_PACKAGE = {"code": "invalid_session_package", "message": "這次檢查的資料不完整，無法產生健康建議。"}
INTERRUPTED = {"code": "analysis_interrupted", "message": "健康建議服務重新啟動，分析已中斷，請重新分析。"}


class AnalysisCancelled(Exception):
    """使用者按了中斷。不是 LLMError，所以 pipeline 不會把它當成 LLM 失敗吞掉。"""


class CallbackRejected(Exception):
    """Node 明確拒絕這次回報（例如 409 狀態衝突），重送也不會成功。"""


class StoppableLLM:
    """包住 LLMClient，每次呼叫前先看有沒有要中斷。已送出的那次呼叫會等它結束。"""

    def __init__(self, inner: Any, stop: threading.Event):
        self._inner, self._stop, self.model = inner, stop, inner.model

    def _check(self) -> None:
        if self._stop.is_set():
            raise AnalysisCancelled

    def generate(self, system, messages, images=None) -> str:
        self._check()
        return self._inner.generate(system, messages, images)

    def generate_json(self, system, messages, schema) -> dict[str, Any]:
        self._check()
        return self._inner.generate_json(system, messages, schema)


class NodeClient:
    def __init__(self, base_url: str, timeout: float = 10.0):
        self.base_url, self.timeout = base_url.rstrip("/"), timeout
        self._source = HttpSource(self.base_url, path=PATH + "/{pet_id}", timeout=timeout)

    def session_package(self, job_id: str) -> dict[str, Any]:
        data = self._source.get_pet(job_id)
        if data.get("health_advice_request_id") != job_id or not isinstance(data.get("session_package"), dict):
            raise SourceError("Node 回傳的固定資料包格式不符")
        return data["session_package"]

    def report_status(self, payload: dict[str, Any]) -> None:
        job_id = payload["health_advice_request_id"]
        req = urllib.request.Request(
            f"{self.base_url}{PATH}/{urllib.parse.quote(job_id, safe='')}/status",
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                ack = json.load(resp)
                if resp.status != 200 or ack != {"health_advice_request_id": job_id}:
                    raise SourceError("Node 的收件確認格式不符")
        except urllib.error.HTTPError as e:
            if e.code not in RETRYABLE:
                raise CallbackRejected(f"HTTP {e.code}") from e
            raise SourceError(f"HTTP {e.code}") from e
        except (OSError, ValueError) as e:
            raise SourceError(str(e)) from e


class AdviceService:
    """make_pipeline(wrap) 每個任務呼叫一次；wrap 用來把 LLM 包成可中斷的版本。"""

    def __init__(self, store: JobStore, node: NodeClient,
                 make_pipeline: Callable[[Callable[[Any], Any]], Any],
                 retry_delays: tuple[float, ...] = (10, 30), extra_notes: list[str] | None = None):
        self.store, self.node, self.make_pipeline = store, node, make_pipeline
        self.retry_delays, self.extra_notes = retry_delays, extra_notes or []
        self._lock = threading.RLock()
        self._stops: dict[str, threading.Event] = {}
        self._notifying: set[str] = set()
        self._closing = threading.Event()

    # ---------- Node 呼叫的入口 ----------

    def start(self, job_id: str) -> None:
        """重複通知不會重新分析；已有終態就再回報一次（Node 可能漏收）。"""
        with self._lock:
            if self.store.create(job_id):
                stop = self._stops[job_id] = threading.Event()
                threading.Thread(target=self._run, args=(job_id, stop), daemon=True).start()
                return
            if self.store.get(job_id)["status"] in TERMINAL:
                self.notify_later(job_id)

    def cancel(self, job_id: str) -> str:
        """回傳目前狀態。沒收過的 ID 先記成已取消，之後晚到的開始通知就不會執行。"""
        with self._lock:
            if not self.store.create(job_id, "cancelled"):
                self.store.request_cancel(job_id)
                if job_id in self._stops:
                    self._stops[job_id].set()
            status = self.store.get(job_id)["status"]
            if status in TERMINAL:
                self.notify_later(job_id)
            return status

    def resume(self) -> None:
        """啟動時呼叫一次：收拾上次沒跑完的任務，補送沒被確認的終態。"""
        self.store.recover(INTERRUPTED)
        for job_id in self.store.unconfirmed():
            self.notify_later(job_id)

    def close(self) -> None:
        self._closing.set()

    # ---------- 分析 ----------

    def _analyze(self, job_id: str, stop: threading.Event) -> tuple[str, dict[str, Any]]:
        """回傳 (status, 報告或錯誤)。"""
        try:
            package = self.node.session_package(job_id)
            profile = from_session_package(package)
        except SourceError as e:
            log.error("讀取快照失敗 %s：%s", job_id, e)
            return "failed", SNAPSHOT_UNAVAILABLE
        except ProfileError as e:
            log.error("資料包無法轉換 %s：%s", job_id, e)
            return "failed", INVALID_PACKAGE
        result = self.make_pipeline(lambda llm: StoppableLLM(llm, stop)).run(profile)
        if result.get("status") == "error":
            log.error("分析失敗 %s：%s", job_id, result.get("message"))
            return "failed", ANALYSIS_FAILED
        return "completed", {"health_advice_request_id": job_id, "result": result,
                             "data_notes": data_notes(package, profile) + self.extra_notes}

    def _run(self, job_id: str, stop: threading.Event) -> None:
        try:
            status, value = self._analyze(job_id, stop)
        except AnalysisCancelled:
            status, value = "cancelled", {}
        except Exception:
            log.exception("分析發生未預期的錯誤 %s", job_id)
            status, value = "failed", ANALYSIS_FAILED
        with self._lock:
            self.store.finish(job_id, status, report=value if status == "completed" else None,
                              error=value if status == "failed" else None)
            self._stops.pop(job_id, None)
        self.notify_later(job_id)

    # ---------- 回報 ----------

    def notify_later(self, job_id: str) -> None:
        with self._lock:
            if job_id in self._notifying:
                return
            self._notifying.add(job_id)
        threading.Thread(target=self._notify, args=(job_id,), daemon=True).start()

    def _notify(self, job_id: str) -> None:
        try:
            job = self.store.get(job_id)
            payload = {"health_advice_request_id": job_id, "status": job["status"]}
            if job["status"] == "failed":
                payload["error"] = json.loads(job["error_json"])
            elif job["status"] == "completed":
                payload["report"] = report_text(json.loads(job["report_json"]))
            for wait in (0, *self.retry_delays):
                if self._closing.wait(wait):
                    return
                try:
                    self.node.report_status(payload)
                    self.store.set_callback(job_id, "confirmed")
                    return
                except CallbackRejected as e:
                    log.error("Node 拒絕狀態回報 %s（%s）：%s", job_id, job["status"], e)
                    self.store.set_callback(job_id, "rejected")
                    return
                except SourceError as e:
                    log.warning("狀態回報未確認 %s：%s", job_id, e)
        finally:
            with self._lock:
                self._notifying.discard(job_id)
