"""Rhino 8 Grasshopper Python 3 component 用的 planar slicing 腳本。

建議在 Grasshopper Python 3 component 中建立下列輸入：
- model : Mesh / Item
- layer_height : Number / Item
- slice_height_range : Number / List
- target_edge_length : Number / Item
- flip_frame : Boolean / Item
- model_name : Text / Item
- run : Boolean / Item

建議建立下列輸出：
- information : Generic / Item
- model : Mesh / Item
- slicing_plane : Plane / Tree
- polyline : Curve / Tree
- point_set : Point / Tree
- frame_set : Plane / Tree
"""

from __future__ import annotations

import os
import sys

from Grasshopper import DataTree
from Grasshopper.Kernel.Data import GH_Path


# Grasshopper 內的 `__file__` 是 `rhinocode:///...` 虛擬路徑，不能拿來推專案位置。
# 因此 component 端直接綁定目前 repo 的實際 `src` 路徑。
SRC_ROOT = r"/Users/avery/Library/CloudStorage/GoogleDrive-architsai320@gmail.com/我的雲端硬碟/01_Project/concrete_printing_dev/fdm_branch_slicer/src"
CONDA_SITE_PACKAGES = r"/opt/homebrew/Caskroom/miniconda/base/envs/fdm-slicer/lib/python3.9/site-packages"
CONDA_LIB = r"/opt/homebrew/Caskroom/miniconda/base/envs/fdm-slicer/lib"

# Rhino 8 的 Python 3.9 runtime 需額外看到目前專案的 conda 環境套件，
# 否則無法匯入 `compas_slicer`、`compas_cgal` 等依賴。
if CONDA_SITE_PACKAGES not in sys.path:
    sys.path.insert(0, CONDA_SITE_PACKAGES)
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

# `compas_cgal` 為編譯套件，預先補入 conda 環境的動態函式庫搜尋路徑。
fallback_library_path = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
fallback_paths = [path for path in fallback_library_path.split(":") if path]
if CONDA_LIB not in fallback_paths:
    fallback_paths.insert(0, CONDA_LIB)
os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(fallback_paths)

from fdm_slicer.planar_grasshopper import run_planar_grasshopper_component


def _coerce_slice_height_range(value):
    """將 GH 端的 range 輸入轉成演算法需要的 tuple。

    `slice_height_range` 未輸入時回傳 `None`，代表沿用模型的完整高度範圍。
    若有輸入，必須是可迭代的兩個數值，例如 `[20, 60]`。
    """

    if value is None:
        return None

    if isinstance(value, (str, bytes)):
        raise ValueError("slice_height_range 必須是兩個數值的 list/tuple，不能是字串。")

    try:
        values = list(value)
    except TypeError as error:
        raise ValueError("slice_height_range 必須是兩個數值的 list/tuple。") from error

    if len(values) != 2:
        raise ValueError("slice_height_range 必須剛好包含兩個數值，例如 [20, 60]。")

    return float(values[0]), float(values[1])


def _to_tree_1d(items):
    """將一維 list 轉成 Grasshopper DataTree。"""

    if items is None:
        return None

    tree = DataTree[object]()
    for layer_index, item in enumerate(items):
        tree.Add(item, GH_Path(layer_index))
    return tree


def _to_tree_2d(groups):
    """將 layer -> item 的二維資料轉成 Grasshopper DataTree。"""

    if groups is None:
        return None

    tree = DataTree[object]()
    for layer_index, items in enumerate(groups):
        path = GH_Path(layer_index)
        for item in items:
            tree.Add(item, path)
    return tree


def _to_tree_3d(groups):
    """將 layer -> polyline -> item 的三維資料轉成 Grasshopper DataTree。"""

    if groups is None:
        return None

    tree = DataTree[object]()
    for layer_index, polyline_groups in enumerate(groups):
        for polyline_index, items in enumerate(polyline_groups):
            path = GH_Path(layer_index, polyline_index)
            for item in items:
                tree.Add(item, path)
    return tree


information, model, slicing_plane, polyline, point_set, frame_set = run_planar_grasshopper_component(
    model=model,
    layer_height=None if layer_height is None else float(layer_height),
    slice_height_range=_coerce_slice_height_range(slice_height_range),
    target_edge_length=None if target_edge_length is None else float(target_edge_length),
    flip_frame=None if flip_frame is None else bool(flip_frame),
    model_name=model_name,
    run=bool(run) if run is not None else True,
)

slicing_plane = _to_tree_1d(slicing_plane)
polyline = _to_tree_2d(polyline)
point_set = _to_tree_3d(point_set)
frame_set = _to_tree_3d(frame_set)
