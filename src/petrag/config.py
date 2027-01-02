"""讀 config.yaml（Node 和 Python 共用的設定）與 .env（只放金鑰）。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


def load_env(path: str | Path = ".env") -> None:
    """把 .env 的 KEY=VALUE 放進環境變數；已經存在的環境變數不覆蓋。"""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config(path: str | Path = "config.yaml", env: str | Path = ".env") -> dict[str, Any]:
    """讀設定檔並載入 .env。找不到 config.yaml 時提示從範例複製。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到 {p}，請先 cp config.example.yaml config.yaml")
    load_env(env)
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{p} 的最外層必須是 mapping")
    return data


def node_url(cfg: dict[str, Any]) -> str:
    """Node 服務的網址，跟著 web.port 走。舊的 config.yaml 沒有 web 區塊時，沿用 handoff.node_url。"""
    port = (cfg.get("web") or {}).get("port")
    if port:
        return f"http://127.0.0.1:{port}"
    return (cfg.get("handoff") or {}).get("node_url") or "http://127.0.0.1:8766"
