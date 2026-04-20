"""通用模型 viewer 的本機薄包裝腳本。"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
# 允許不安裝套件時，直接用 `python scripts/...` 執行。
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from fdm_slicer.viewer import viewer_main


def main() -> None:
    """從本機 scripts 目錄啟動共享 viewer 入口。"""

    viewer_main()


if __name__ == "__main__":
    main()
