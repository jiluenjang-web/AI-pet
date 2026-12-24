"""詞彙清單：patterns.txt（甲）、needs.txt（乙）。一行一個，# 開頭為註解。"""
from pathlib import Path

VOCAB_DIR = Path(__file__).parent


def load_list(name: str) -> list[str]:
    """讀 vocab/<name>.txt；檔案不存在時回傳 []。"""
    path = VOCAB_DIR / f"{name}.txt"
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            items.append(line)
    return items
