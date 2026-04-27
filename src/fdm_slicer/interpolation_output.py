"""interpolation slicing 方法專屬的幾何輸出資料結構。"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field

from compas.datastructures import Mesh
from compas.geometry import Frame
from compas.geometry import Point
from compas.geometry import Polyline


@dataclass
class InterpolationOutput:
    """interpolation slicing 方法專屬的標準幾何輸出。"""

    # 契約欄位：原始模型幾何。
    model: Mesh
    # 契約欄位：依 layer 與 polyline 對齊的每點層高。
    layer_height_set: tuple[tuple[tuple[float, ...], ...], ...] = field(default_factory=tuple)
    # 契約欄位：依 layer 與 polyline 分組的點集合。
    point_set: tuple[tuple[tuple[Point, ...], ...], ...] = field(default_factory=tuple)
    # 契約欄位：依 layer 分組的 polyline。
    polyline: tuple[tuple[Polyline, ...], ...] = field(default_factory=tuple)
    # 契約欄位：依 layer 與 polyline 分組、對應每個點姿態的 frame。
    frame_set: tuple[tuple[tuple[Frame, ...], ...], ...] = field(default_factory=tuple)
