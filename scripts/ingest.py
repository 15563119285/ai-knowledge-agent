"""重建知识库向量索引。

在项目根目录执行：python scripts/ingest.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rag.ingest import ingest  # noqa: E402


if __name__ == "__main__":
    result = ingest(rebuild=True)
    print(f"知识库导入完成：{result}")
