"""向組員的本地 server 拿資料。只用標準函式庫，不加套件。"""
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from petrag.sources.base import SourceError


class HttpSource:
    def __init__(self, base_url: str, path: str = "/pets/{pet_id}",
                 timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.path = path
        self.timeout = timeout

    def url_for(self, pet_id: str) -> str:
        return self.base_url + self.path.format(
            pet_id=urllib.parse.quote(pet_id, safe=""))

    def get_pet(self, pet_id: str) -> dict[str, Any]:
        url = self.url_for(pet_id)
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raise SourceError(f"server 回傳 HTTP {e.code}：{url}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise SourceError(f"連不到寵物資料 server：{url}（{e}）") from e
        try:
            data = json.loads(body)
        except json.JSONDecodeError as e:
            raise SourceError(f"server 回傳的不是 JSON：{url}") from e
        if not isinstance(data, dict):
            raise SourceError(f"server 回傳的必須是 JSON 物件：{url}")
        return data
