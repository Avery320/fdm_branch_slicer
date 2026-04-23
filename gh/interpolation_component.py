"""Rhino 8 Grasshopper Python 3 component 用的 interpolation slicing 腳本。

建議在 Grasshopper Python 3 component 中建立下列輸入：
- model : Mesh / Item
- avg_layer_height : Number / Item
- target_edge_length : Number / Item
- boundary_axis : Text / Item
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
import importlib

from Grasshopper import DataTree
from Grasshopper.Kernel.Data import GH_Path


SRC_ROOT = r"/Users/avery/Library/CloudStorage/GoogleDrive-architsai320@gmail.com/我的雲端硬碟/01_Project/concrete_printing_dev/fdm_branch_slicer/src"
CONDA_SITE_PACKAGES = r"/opt/homebrew/Caskroom/miniconda/base/envs/fdm-slicer/lib/python3.9/site-packages"
CONDA_LIB = r"/opt/homebrew/Caskroom/miniconda/base/envs/fdm-slicer/lib"

if CONDA_SITE_PACKAGES not in sys.path:
    sys.path.insert(0, CONDA_SITE_PACKAGES)
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

fallback_library_path = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
fallback_paths = [path for path in fallback_library_path.split(":") if path]
if CONDA_LIB not in fallback_paths:
    fallback_paths.insert(0, CONDA_LIB)
os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(fallback_paths)

# Rhino / Grasshopper 的輸出流和 loguru 的預設 sink 不相容，
# 先移除預設 logger，避免官方 compas_slicer 訊息在 GH 端報型別錯誤。
try:
    from loguru import logger

    logger.remove()
except Exception:
    pass

import fdm_slicer.interpolation_slicing as _interpolation_slicing
import fdm_slicer.interpolation_grasshopper as _interpolation_grasshopper

# Grasshopper 會快取已匯入模組；本機修改 src 後，這裡強制 reload，
# 避免 component 還在使用舊版演算法邏輯。
importlib.invalidate_caches()
_interpolation_slicing = importlib.reload(_interpolation_slicing)
_interpolation_grasshopper = importlib.reload(_interpolation_grasshopper)
run_interpolation_grasshopper_component = _interpolation_grasshopper.run_interpolation_grasshopper_component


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


information, model, slicing_plane, polyline, point_set, frame_set = run_interpolation_grasshopper_component(
    model=model,
    avg_layer_height=None if avg_layer_height is None else float(avg_layer_height),
    target_edge_length=None if target_edge_length is None else float(target_edge_length),
    boundary_axis=None if boundary_axis is None else str(boundary_axis),
    flip_frame=None if flip_frame is None else bool(flip_frame),
    model_name=model_name,
    run=bool(run) if run is not None else True,
)

slicing_plane = _to_tree_1d(slicing_plane)
polyline = _to_tree_2d(polyline)
point_set = _to_tree_3d(point_set)
frame_set = _to_tree_3d(frame_set)
