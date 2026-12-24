"""寵物資料來源。用 make_source(config) 依設定建立，pipeline 只認 PetDataSource。"""
from typing import Any

from petrag.profile import PetProfile
from petrag.sources.adapter import ProfileError, to_profile
from petrag.sources.base import PetDataSource, SourceError
from petrag.sources.file_source import FileSource
from petrag.sources.http_source import HttpSource
from petrag.sources.session_package import data_notes, from_session_package

__all__ = ["PetDataSource", "SourceError", "ProfileError", "FileSource",
           "HttpSource", "make_source", "load_profile", "to_profile",
           "from_session_package", "data_notes"]


def make_source(cfg: dict[str, Any]) -> PetDataSource:
    """cfg 是 config.yaml 的 source 區塊，例如 {"impl": "file", "dir": "data/pets"}。"""
    impl = cfg.get("impl", "file")
    if impl == "file":
        return FileSource(cfg.get("dir", "data/pets"))
    if impl == "http":
        if not cfg.get("url"):
            raise ValueError("source.impl 是 http 時必須設定 source.url")
        return HttpSource(cfg["url"], path=cfg.get("path", "/pets/{pet_id}"),
                          timeout=float(cfg.get("timeout", 5.0)))
    raise ValueError(f"未知的 source.impl：{impl!r}（file | http）")


def load_profile(source: PetDataSource, pet_id: str) -> PetProfile:
    return to_profile(source.get_pet(pet_id))
