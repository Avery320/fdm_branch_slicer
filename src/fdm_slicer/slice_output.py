"""所有切片方法共用的標準幾何輸出資料結構。"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field

from compas.datastructures import Mesh
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Polyline


@dataclass(slots=True)
class SliceOutput:
    """所有切片方法共用的標準幾何輸出。"""

    # 契約欄位：原始模型幾何。
    model: Mesh
    # 契約欄位：依 layer 直接分組的切片 polyline。
    # 維持 layer -> polyline 的階層，以對應預期的 Grasshopper tree。
    slicing_layer: tuple[tuple[Polyline, ...], ...]
    # 保留契約欄位：提供未來方法使用的分組點集合。
    # 先用空集合而不是 None，讓所有方法在尚未實作前仍符合共享契約。
    point_set: tuple[tuple[tuple[Point, ...], ...], ...] = field(default_factory=tuple)
    # 保留契約欄位：提供未來方法使用的各 layer plane 集合。
    plane_set: tuple[Plane, ...] = field(default_factory=tuple)
