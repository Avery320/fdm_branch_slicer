"""planar slicing 入口的本機薄包裝腳本。

這個檔案存在的目的，是讓本機開發時可以直接使用：
`python scripts/planar_slicer.py ...`
而不必先安裝整個套件。
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
# 允許不安裝套件時，直接用 `python scripts/...` 執行。
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from fdm_slicer.planar_slicing import planar_slicer_main


def main() -> None:
    """從本機 scripts 目錄啟動 planar slicing 入口。"""

    planar_slicer_main()


if __name__ == "__main__":
    main()
