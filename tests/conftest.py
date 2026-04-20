from __future__ import annotations

import sys
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
# 讓測試在未先做 editable install 的情況下也能執行。
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))
