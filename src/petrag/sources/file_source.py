"""從本地資料夾讀 <pet_id>.json。server 還沒好之前開發、測試用。"""
import json
from pathlib import Path
from typing import Any

from petrag.sources.base import SourceError


class FileSource:
    def __init__(self, directory: str | Path):
        self.directory = Path(directory)

    def list_ids(self) -> list[str]:
        return sorted(p.stem for p in self.directory.glob("*.json"))

    def get_pet(self, pet_id: str) -> dict[str, Any]:
        if "/" in pet_id or "\\" in pet_id or pet_id.startswith("."):
            raise SourceError(f"不合法的 pet_id：{pet_id!r}")
        path = self.directory / f"{pet_id}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise SourceError(f"找不到寵物資料：{path}") from e
        except json.JSONDecodeError as e:
            raise SourceError(f"不是合法的 JSON：{path}（{e}）") from e
        if not isinstance(data, dict):
            raise SourceError(f"寵物資料必須是 JSON 物件：{path}")
        return data
