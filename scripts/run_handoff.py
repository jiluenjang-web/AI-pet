"""啟動健康建議服務，接收夥伴 Node 服務送來的分析請求。

    python scripts/run_handoff.py            # 有 GEMINI_API_KEY 就用 Gemini，沒有就用離線示範
    python scripts/run_handoff.py --offline  # 不打 API，只確認流程

先啟動這支，再到另一個 terminal 執行 npm start。設定在 config.yaml 的 handoff 區塊。
報告在 demo 頁看：streamlit run viewer/app.py。原始 JSON：http://127.0.0.1:8767/api/health-advice-requests/<請求 ID>/report
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "viewer")]

import demo_backend as backend  # noqa: E402
from petrag.config import node_url  # noqa: E402
from petrag.handoff import AdviceService, JobStore, NodeClient  # noqa: E402
from petrag.handoff.server import make_server  # noqa: E402

OFFLINE_NOTE = "離線示範模式：建議由簡單規則產生，不是 AI 分析。"


def main() -> None:
    cfg = backend.load_demo_config()
    h = cfg.get("handoff", {})
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=h.get("port", 8767))
    parser.add_argument("--node-url", default=node_url(cfg))
    parser.add_argument("--database", default=str(backend.report_database(cfg)))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if urlparse(args.node_url).hostname not in ("127.0.0.1", "localhost", "::1"):
        parser.error("--node-url 只能是本機位址")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    offline = args.offline or not os.environ.get("GEMINI_API_KEY")

    def make_pipeline(wrap):
        pipe, _ = backend.build_pipeline(cfg, offline, wrap_llm=wrap)
        return pipe

    _, parts = backend.build_pipeline(cfg, offline)   # 設定有錯就在啟動時停下來，不要等收到請求
    service = AdviceService(JobStore(args.database), NodeClient(args.node_url), make_pipeline,
                            extra_notes=[OFFLINE_NOTE] if offline else [])
    server = make_server(service, port=args.port)
    print(f"健康建議服務：http://127.0.0.1:{server.server_port}（Node：{args.node_url}）", flush=True)
    print("　".join(f"{k}：{v}" for k, v in parts.items()), flush=True)
    service.resume()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.close()
        server.server_close()


if __name__ == "__main__":
    main()
