"""接收服務：先用假的 Node 測每條規則，最後和真的 Node 服務跑一次。"""
import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viewer"))

import demo_backend as backend  # noqa: E402
from petrag.handoff import AdviceService, JobStore, NodeClient  # noqa: E402
from petrag.handoff.report_text import MAX_CHARS, report_text  # noqa: E402
from petrag.handoff.server import make_server  # noqa: E402
from petrag.handoff.service import (ANALYSIS_FAILED, INTERRUPTED, INVALID_PACKAGE, PATH,
                                    SNAPSHOT_UNAVAILABLE)  # noqa: E402
from petrag.product_filter import load_products  # noqa: E402
from petrag.red_flags import referral_result  # noqa: E402
from petrag.sources import intake_v1  # noqa: E402
from test_session_package import answer, package  # noqa: E402


def until(fn, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if value := fn():
            return value
        time.sleep(0.01)
    raise AssertionError("等不到預期的狀態")


def call(method, url, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


class FakeNode:
    """只做契約上的兩件事：給固定快照、收狀態回報。"""

    def __init__(self):
        self.package = package([answer("weight_kg", 4.2)])
        self.reads, self.callbacks, self.replies = [], [], []     # replies：接下來幾次回報要回的狀態碼
        node = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, status, payload):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                job_id = self.path.rsplit("/", 1)[1]
                node.reads.append(job_id)
                if node.package is None:
                    return self._send(404, {"error": {}})
                self._send(200, {"health_advice_request_id": job_id, "session_package": node.package})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                node.callbacks.append(body)
                status = node.replies.pop(0) if node.replies else 200
                self._send(status, {"health_advice_request_id": body["health_advice_request_id"]})

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()


OK_RESULT = {"status": "ok", "health_status": {"summary": "狀況穩定", "patterns": []}, "diet_advice": [],
             "products": [], "warnings": [], "disclaimer": "僅供參考"}


class StubPipeline:
    """run 會卡住直到 release，且像真的 pipeline 一樣中途呼叫 LLM。"""

    def __init__(self, result=None, gate=None):
        self.result = result or OK_RESULT
        self.gate, self.started, self.profiles = gate, threading.Event(), []

    def __call__(self, wrap):
        self.llm = wrap(type("LLM", (), {"model": "x", "generate_json": lambda *a: {}})())
        return self

    def run(self, profile):
        self.profiles.append(profile)
        self.started.set()
        if self.gate:
            self.gate.wait(5)
        self.llm.generate_json("", [], {})
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def node():
    n = FakeNode()
    yield n
    n.server.shutdown()
    n.server.server_close()


@pytest.fixture
def running(node, tmp_path):
    """啟動服務；可多次呼叫模擬重啟（同一個資料庫）。"""
    opened = []

    def start(pipeline=None, delays=(0, 0)):
        store = JobStore(tmp_path / "petrag.sqlite")
        service = AdviceService(store, NodeClient(node.url, timeout=2), pipeline or StubPipeline(),
                                retry_delays=delays)
        server = make_server(service, port=0)
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        opened.append((service, server))
        return service, f"http://127.0.0.1:{server.server_port}{PATH}"

    yield start
    for service, server in opened:
        service.close()
        server.shutdown()
        server.server_close()


def notify(url, job_id="r1"):
    return call("POST", url, {"health_advice_request_id": job_id})


def confirmed(service, job_id="r1"):
    return until(lambda: (j := service.store.get(job_id)) and j["callback"] == "confirmed" and j)


def test_request_is_analysed_stored_and_reported(node, running):
    pipeline = StubPipeline()
    service, url = running(pipeline)
    assert notify(url) == (202, {"health_advice_request_id": "r1"})
    assert confirmed(service)["status"] == "completed"
    text = node.callbacks[0].pop("report")
    assert "狀況穩定" in text and text.endswith("僅供參考")
    assert node.callbacks == [{"health_advice_request_id": "r1", "status": "completed"}]
    assert pipeline.profiles[0]["pet"] == {"species": "cat", "weight_kg": 4.2}
    status, report = call("GET", f"{url}/r1/report")
    assert status == 200 and report["result"]["status"] == "ok" and report["data_notes"]


def test_questionnaire_is_not_copied_into_our_database(node, running, tmp_path):
    node.package = package([answer("pet_name", "獨特名字")])
    service, url = running()
    notify(url)
    confirmed(service)
    service.store.close()
    assert "獨特名字".encode() not in b"".join(p.read_bytes() for p in tmp_path.iterdir())


def test_duplicate_request_runs_once_and_reports_again(node, running):
    pipeline = StubPipeline()
    service, url = running(pipeline)
    notify(url)
    confirmed(service)
    until(lambda: not service._notifying)
    assert notify(url)[0] == 202
    until(lambda: len(node.callbacks) == 2)
    assert len(pipeline.profiles) == 1 and node.reads == ["r1"]


@pytest.mark.parametrize("setup,error", [
    ("no_snapshot", SNAPSHOT_UNAVAILABLE), ("no_species", INVALID_PACKAGE),
    ("llm_error", ANALYSIS_FAILED), ("crash", ANALYSIS_FAILED)])
def test_failures_are_reported_without_internal_details(node, running, setup, error):
    pipeline = StubPipeline({"llm_error": {"status": "error", "message": "Traceback secret"},
                             "crash": RuntimeError("secret")}.get(setup))
    if setup == "no_snapshot":
        node.package = None
    if setup == "no_species":
        node.package = package(species=None)
    service, url = running(pipeline)
    notify(url)
    confirmed(service)
    assert node.callbacks == [{"health_advice_request_id": "r1", "status": "failed", "error": error}]
    assert call("GET", f"{url}/r1/report")[0] == 409
    assert call("POST", f"{url}/r1/cancel")[0] == 409


def test_cancel_running_analysis(node, running):
    gate = threading.Event()
    pipeline = StubPipeline(gate=gate)
    service, url = running(pipeline)
    notify(url)
    assert pipeline.started.wait(5)
    assert call("POST", f"{url}/r1/cancel") == (202, {"health_advice_request_id": "r1", "status": "cancelling"})
    gate.set()
    assert confirmed(service)["status"] == "cancelled"
    assert node.callbacks == [{"health_advice_request_id": "r1", "status": "cancelled"}]
    assert call("GET", f"{url}/r1/report")[0] == 409


def test_cancel_after_completion_keeps_the_report(node, running):
    service, url = running()
    notify(url)
    confirmed(service)
    assert call("POST", f"{url}/r1/cancel") == (200, {"health_advice_request_id": "r1", "status": "completed"})


def test_cancel_before_start_survives_restart(node, running):
    _, url = running()
    assert call("POST", f"{url}/late/cancel") == (200, {"health_advice_request_id": "late", "status": "cancelled"})
    pipeline = StubPipeline()
    service, url = running(pipeline)
    assert notify(url, "late")[0] == 202
    confirmed(service, "late")
    assert pipeline.profiles == [] and service.store.get("late")["status"] == "cancelled"


def test_callback_is_retried_then_resent_after_restart(node, running):
    node.replies = [503, 503, 503]
    pipeline = StubPipeline()
    service, url = running(pipeline)
    notify(url)
    until(lambda: len(node.callbacks) == 3 and not service._notifying)
    assert service.store.get("r1")["callback"] == "pending"
    service, _ = running(pipeline)
    service.resume()
    assert confirmed(service)["status"] == "completed"
    assert len(pipeline.profiles) == 1 and len(node.callbacks) == 4
    assert node.callbacks[0] == node.callbacks[3]       # 重啟後補送的也要有報告


def test_rejected_callback_is_not_retried(node, running):
    node.replies = [409]
    service, url = running()
    notify(url)
    until(lambda: (j := service.store.get("r1")) and j["callback"] == "rejected")
    assert len(node.callbacks) == 1


def test_restart_does_not_rerun_unfinished_work(node, running):
    service, _ = running()
    service.store.create("run")
    service.store.create("stop")
    service.store.request_cancel("stop")
    pipeline = StubPipeline()
    service, url = running(pipeline)
    service.resume()
    job = confirmed(service, "run")
    assert job["status"] == "failed" and json.loads(job["error_json"]) == INTERRUPTED
    assert confirmed(service, "stop")["status"] == "cancelled"
    assert pipeline.profiles == []


@pytest.mark.parametrize("payload", [None, [], {}, {"health_advice_request_id": ""},
                                     {"health_advice_request_id": "a", "x": 1}])
def test_bad_requests_are_rejected(node, running, payload):
    _, url = running()
    assert call("POST", url, payload)[0] == 400


def test_unknown_paths(node, running):
    _, url = running()
    assert call("GET", f"{url}/nope/report")[0] == 404
    assert call("POST", f"{url}/a/b/cancel")[0] == 404


# ---------- 報告的純文字版 ----------

def full_report(**changes):
    return {"data_notes": ["沒有體重資料。"], "result": {
        "status": "ok", "disclaimer": "僅供參考", "warnings": ["食慾變差"],
        "health_status": {"summary": "消化較弱", "patterns": [
            {"name": "脾虛濕盛", "confidence": "中", "evidence": ["軟便", "舌淡"], "sources": ["A-1"]}]},
        "diet_advice": [{"advice": "少量多餐", "reason": "減輕負擔", "sources": ["B-1"]}],
        "products": [{"product_id": "p1", "name": "某乾糧", "reason": "好消化", "caution": "慢慢換", "url": "https://x"}],
        **changes}}


def test_report_text_has_everything_the_owner_needs():
    text = report_text(full_report())
    for part in ("消化較弱", "脾虛濕盛（可能性：中，依據：軟便、舌淡）", "少量多餐", "減輕負擔", "某乾糧", "好消化",
                 "慢慢換", "https://x", "食慾變差", "沒有體重資料", "僅供參考"):
        assert part in text, part
    assert "A-1" not in text and "p1" not in text          # 內部代號不給飼主看


def test_reminders_come_first_and_visit_soon_last():
    text = report_text(full_report(vet_visit=["軟便"], reminders=["請再看一次"]))
    assert text.startswith("【請先再確認】") and text.index("【注意事項】") < text.index("看診】") < text.index("僅供參考")
    assert "・軟便" in text and "【推薦商品】" in text
    assert "看診】" not in report_text(full_report(vet_visit=[], reminders=[]))


def test_visit_soon_survives_a_cut_report():
    text = report_text(full_report(vet_visit=["軟便"], warnings=["長" * 30_000]))
    assert len(text) <= 20_000 and "・軟便" in text


def test_referral_text_only_tells_to_see_a_vet():
    text = report_text({"data_notes": [], "result": referral_result(["持續嘔吐"], {"pet": {"species": "cat"}})})
    assert text.startswith("【建議盡快就醫】") and "持續嘔吐" in text
    assert "推薦商品" not in text and "飲食建議】" not in text


def test_long_report_is_cut_but_keeps_disclaimer():
    text = report_text(full_report(warnings=["長" * MAX_CHARS]))
    assert len(text) == MAX_CHARS and text.endswith("僅供參考") and "省略" in text


# ---------- 和真的 Node 服務跑一次 ----------

NODE_APP = """
import { createAppServer } from './src/server.mjs';
import { png } from './test/helpers.mjs';
import { writeFileSync } from 'node:fs';
const [dir, advice] = process.argv.slice(-2);
writeFileSync(dir + '/photo.png', png());
const app = createAppServer({ dataDir: dir, healthAdviceBaseUrl: advice, apiKey: '', groqApiKey: '' });
await app.ready;
app.listen(0, '127.0.0.1', () => console.log(app.address().port));
"""


@pytest.mark.skipif(not shutil.which("node") or not (ROOT / "node_modules").is_dir(),
                    reason="需要 Node 和 npm install")
def test_with_real_node_service(tmp_path):
    (tmp_path / "node").mkdir()
    store = JobStore(tmp_path / "petrag.sqlite")

    def offline(wrap):
        return backend.build_pipeline({}, True, wrap_llm=wrap)[0]

    service = AdviceService(store, None, offline, retry_delays=(0, 0))
    server = make_server(service, port=0)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    ours = f"http://127.0.0.1:{server.server_port}"
    proc = subprocess.Popen(["node", "--input-type=module", "-e", NODE_APP, str(tmp_path / "node"), ours],
                            cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        base = f"http://127.0.0.1:{int(proc.stdout.readline())}"
        service.node = NodeClient(base)
        _, s = call("POST", f"{base}/api/sessions", {
            "pet_id": "pet-e2e", "species": "cat", "intake_version": intake_v1.VERSION})
        sid = s["session_id"]
        questions = {q["question_id"]: q for q in s["general_questions"]["questions"]}
        given = {"weight_kg": 4.2, "age": "8y0m:estimated", "appetite": "less",
                 "reactions": "yes", "reaction_notes": "吃雞肉會抓癢"}
        required = [f["id"] for f in s["layout"] if f["required"] and f["id"] not in ("species", *given)]
        answers = [{"question_id": q, "question_instance_id": questions[q]["question_instance_id"],
                    "answer_state": "answered" if q in given else "unknown", "value": given.get(q),
                    "edited_at": int(time.time() * 1000)} for q in [*given, *required]]
        status, _ = call("POST", f"{base}/api/sessions/{sid}/answers", {
            "pet_id": "pet-e2e", "session_id": sid, "questionnaire_id": "general",
            "questionnaire_version": s["general_questions"]["questionnaire_version"], "answers": answers})
        assert status == 200
        s = _upload_tongue(base, sid, (tmp_path / "node" / "photo.png").read_bytes())
        status, _ = call("POST", f"{base}/api/health-advice-requests", {
            "health_advice_request_id": "e2e", "source": {"use_previous_snapshot": False, "session_id": sid,
                                                          "session_version": s["session_version"]}})
        assert status == 201
        until(lambda: call("GET", f"{base}{PATH}/e2e/status")[1]["status"] == "completed", 15)
        _, delivery = call("GET", f"{base}{PATH}/e2e/delivery")
        assert delivery["request_status"] == "delivered"
        assert until(lambda: store.get("e2e")["callback"] == "confirmed")
        status, report = call("GET", f"{ours}{PATH}/e2e/report")
        assert status == 200 and report["result"]["status"] == "ok"
        assert any("示範模式" in n for n in report["data_notes"])
        # 夥伴的頁面拿到同一份報告的文字版，而且真的用到了年齡和不良反應
        text = call("GET", f"{base}{PATH}/e2e/status")[1]["report"]
        assert text == report_text(report) and "【推薦商品】" in text and "家禽" in text
        picked = {p["product_id"] for p in report["result"]["products"]}
        assert picked and all("senior" in p["life_stage"] and "家禽" not in p["allergens"]
                              for p in load_products() if p["product_id"] in picked)
    finally:
        proc.terminate()
        proc.wait(10)
        proc.stdout.close()
        service.close()
        server.shutdown()
        server.server_close()


def _upload_tongue(base, sid, png):
    meta = json.dumps({"pet_id": "pet-e2e", "session_id": sid, "species": "cat", "body_part": "tongue",
                       "images": [{"image_id": "t1"}]})
    b = "----petrag"
    body = b"".join([f'--{b}\r\nContent-Disposition: form-data; name="mode"\r\n\r\nmock\r\n'.encode(),
                     f'--{b}\r\nContent-Disposition: form-data; name="metadata"\r\n\r\n{meta}\r\n'.encode(),
                     f'--{b}\r\nContent-Disposition: form-data; name="image:t1"; filename="p.png"\r\n'
                     f'Content-Type: image/png\r\n\r\n'.encode(), png, f"\r\n--{b}--\r\n".encode()])
    req = urllib.request.Request(f"{base}/api/sessions/{sid}/images", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)
