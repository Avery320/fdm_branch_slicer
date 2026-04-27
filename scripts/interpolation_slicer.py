"""interpolation slicing 入口的本機薄包裝腳本。

這個檔案存在的目的，是讓本機開發時可以直接使用：
`python scripts/interpolation_slicer.py ...`
而不必先安裝整個套件。

目前 interpolation 方法的演算法邏輯如下：
1. 讀取 `interpolation.default.json` 綁定的輸入參數。
2. 載入 STL 模型，必要時先依 `target_edge_length` 做官方 remesh。
3. 從模型的兩個 open boundaries 中，依 `boundary_axis` 排序出 LOW / HIGH targets。
4. 建立 boundary attributes 與 compound targets，交給官方 `InterpolationSlicer` 做非平面切片。
5. 將切片結果交給 `InterpolationPrintOrganizer` 建立每個點的 `PrintPoint`。
6. 從 `PrintPoint` 整理出 interpolation 方法自己的輸出契約：
   - `model`
   - `layer_height_set`
   - `point_set`
   - `polyline`
   - `frame_set`

要注意的是：
- 這個方法遵循官方 `InterpolationSlicer` 邏輯。
- LOW / HIGH boundary 是 interpolation targets，不會直接被當成第一條與最後一條輸出 path。
- `frame_set` 是在切片完成後，由 print organizer 依點位姿態建立，不是切片本身直接輸出的幾何。
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
# 允許不安裝套件時，直接用 `python scripts/...` 執行。
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from fdm_slicer.interpolation_slicing import interpolation_slicer_main


def main() -> None:
    """從本機 scripts 目錄啟動 interpolation slicing 入口。"""

    interpolation_slicer_main()


if __name__ == "__main__":
    main()
