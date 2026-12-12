"""寵物資料來源介面。

組員的本地 server 回傳格式還沒定，所以拆成兩步：
1. PetDataSource.get_pet(pet_id) 只負責「拿到原始 JSON（dict）」。
2. adapter.to_profile(raw) 負責「原始 JSON → PetProfile」。
之後格式定了，通常只要改 adapter 的欄位對照表。
"""
from typing import Any, Protocol


class SourceError(Exception):
    """拿不到資料：檔案不存在、server 沒開、回傳不是 JSON 等。"""


class PetDataSource(Protocol):
    def get_pet(self, pet_id: str) -> dict[str, Any]:
        """回傳這隻寵物的原始資料；失敗時 raise SourceError。"""
        ...
