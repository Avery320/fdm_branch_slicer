"""綁定自身契約的 planar slicing 方法。

此模組負責四件方法專屬的事情：
- 讀取 planar input 契約
- 讀取 planar information 契約
- 執行官方的 COMPAS planar slicer
- 將原始 slicer 結果轉成共享的 `SliceOutput`
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from compas.datastructures import Mesh
from compas.geometry import Frame
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Polyline
from compas.geometry import Vector
from compas_slicer.geometry import Layer
from compas_slicer.pre_processing import remesh_mesh
from compas_slicer.print_organization.planar_print_organizer import PlanarPrintOrganizer
from compas_slicer.print_organization.print_organization_utilities import smooth_printpoints_up_vectors
from compas_slicer.slicers import PlanarSlicer

from .cli import add_model_argument
from .cli import add_no_show_argument
from .cli import load_model
from .cli import print_information
from .paths import default_config_path
from .paths import default_information_path
from .slice_output import SliceOutput


@dataclass
class PlanarSlicingInput:
    """綁定 planar slicing 演算法的輸入參數。"""

    # 切片平面之間的距離。
    layer_height: float = 5.0
    # 相對於模型最低 Z 的可選高度範圍。
    slice_height_range: tuple[float, float] | None = None
    # 切片前使用官方 remesh 的目標邊長。None 代表不啟用。
    target_edge_length: float | None = None
    # 是否在輸出前整體翻轉 frame 方向。
    flip_frame: bool = False

    def __post_init__(self) -> None:
        """在載入後驗證綁定的 planar input 契約。"""

        if self.layer_height <= 0:
            raise ValueError("layer_height must be positive.")
        if self.slice_height_range is not None and self.slice_height_range[0] > self.slice_height_range[1]:
            raise ValueError("slice_height_range must be ordered as (start, end).")
        if self.target_edge_length is not None and self.target_edge_length <= 0:
            raise ValueError("target_edge_length must be positive when provided.")


@dataclass
class PlanarSlicingResult:
    """planar 方法專屬的切片結果。

    `input` 與 `information` 屬於 planar 方法本身。
    `slice_output` 則遵守共用的幾何輸出契約。
    """

    input: PlanarSlicingInput
    information: dict[str, int | float | str | tuple[float, float] | None]
    slice_output: SliceOutput


def load_planar_input(config_path: str | Path | None = None) -> PlanarSlicingInput:
    """載入綁定 planar 演算法的輸入參數。

    input 契約定義在 `config/planar.default.json`。
    """

    path = Path(config_path) if config_path is not None else default_config_path("planar.default.json")
    if not path.exists():
        raise FileNotFoundError(f"Planar slicing config not found: {path}")

    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    if not isinstance(data, dict):
        raise ValueError(f"Planar slicing config must be a JSON object: {path}")

    raw_range = data.get("slice_height_range")
    slice_height_range: tuple[float, float] | None = None
    if raw_range is not None:
        if not isinstance(raw_range, list | tuple) or len(raw_range) != 2:
            raise ValueError("slice_height_range must be null or a two-value list.")
        # JSON 用 list 表示，但執行期契約統一使用 tuple。
        slice_height_range = (float(raw_range[0]), float(raw_range[1]))

    return PlanarSlicingInput(
        layer_height=float(data.get("layer_height", 5.0)),
        slice_height_range=slice_height_range,
        target_edge_length=(
            float(data["target_edge_length"])
            if data.get("target_edge_length") is not None
            else None
        ),
        flip_frame=bool(data.get("flip_frame", False)),
    )


def load_planar_information_fields(config_path: str | Path | None = None) -> tuple[str, ...]:
    """載入綁定 planar 演算法的 information 欄位順序。

    information 契約只定義欄位名稱與順序。
    實際值仍由 planar 演算法自行計算。
    """

    path = (
        Path(config_path)
        if config_path is not None
        else default_information_path("planar.information.json")
    )
    if not path.exists():
        raise FileNotFoundError(f"Planar information config not found: {path}")

    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    fields = data.get("fields")
    if not isinstance(fields, list) or not all(isinstance(field, str) for field in fields):
        raise ValueError("Planar information config must define a string list named 'fields'.")

    return tuple(fields)


def slice_planar(
    model: Mesh,
    *,
    model_path: str | Path,
    input_parameters: PlanarSlicingInput | None = None,
) -> PlanarSlicingResult:
    """執行官方 planar slicer，並建立方法輸出與共享輸出。

    這是 `planar` 腳本實際呼叫的主要演算法入口。
    它接收已載入的 COMPAS mesh，套用 planar 方法契約後回傳：
    - 方法專屬的 `information`
    - 共用的 `slice_output`
    """

    input_parameters = input_parameters or load_planar_input()
    source_model = model
    # Information 屬於方法專屬輸出，所以欄位順序由 planar 契約決定，
    # 而不是寫死在共享層中。
    information_fields = load_planar_information_fields()

    # 使用官方前處理 remesh 作為切片前的 mesh 密度控制。
    # 這會直接影響 mesh-plane intersection 的輪廓點數。
    if input_parameters.target_edge_length is not None:
        model = remesh_mesh(
            model,
            target_edge_length=input_parameters.target_edge_length,
            number_of_iterations=10,
            do_project=True,
        )

    # `PlanarSlicer` 是官方的 COMPAS Slicer 演算法實作。
    slicer = PlanarSlicer(
        model,
        layer_height=input_parameters.layer_height,
        slice_height_range=input_parameters.slice_height_range,
    )
    slicer.slice_model()

    # `PlanarPrintOrganizer` 會將每個 contour 點轉成帶姿態資訊的 PrintPoint。
    # 這是建立 `point_set` 與 `frame_set` 的正確來源。
    organizer = PlanarPrintOrganizer(slicer)
    organizer.create_printpoints()

    # 直接使用官方提供的 up-vector 平滑工具，降低逐點姿態在路徑上翻轉的機率。
    # 這裡不自創姿態演算法，只對官方 PrintPoint 結果做官方後處理。
    smooth_printpoints_up_vectors(organizer, iterations=3, strength=0.4)

    # 將 COMPAS Slicer 與 PrintOrganizer 結果轉成共享幾何輸出契約。
    slicing_plane_output = _build_slicing_plane_output(slicer.layers)
    polyline_output = _build_polyline_output(slicer.layers)
    point_set_output = _build_point_set_output(organizer)
    frame_set_output = _build_frame_set_output(organizer, flip_frame=input_parameters.flip_frame)
    slice_output = SliceOutput(
        model=model,
        slicing_plane=slicing_plane_output,
        point_set=point_set_output,
        polyline=polyline_output,
        frame_set=frame_set_output,
    )

    information = _build_planar_information(
        model_path=model_path,
        model=model,
        source_model=source_model,
        raw_layers=tuple(slicer.layers),
        input_parameters=input_parameters,
        field_order=information_fields,
    )

    return PlanarSlicingResult(
        input=input_parameters,
        information=information,
        slice_output=slice_output,
    )


def planar_slicer_main(argv: Sequence[str] | None = None) -> None:
    """planar slicing 的方法專屬 CLI 入口。

    此入口重用共享工具處理：
    - 模型讀取
    - information 輸出
    - 可選的 viewer 顯示
    """

    parser = argparse.ArgumentParser(
        description="執行 planar slicing 演算法並顯示標準輸出。"
    )
    add_model_argument(parser)
    add_no_show_argument(parser)
    args = parser.parse_args(argv)

    model = load_model(args.model)
    result = slice_planar(model, model_path=args.model)
    # 共用 CLI 工具只負責依既定順序輸出 information。
    print_information(result.information)

    if not args.no_show:
        # 延後載入 viewer，讓 headless 執行不會在模組 import 階段就依賴 GUI。
        from .viewer import create_viewer

        # 共用 viewer 只讀標準 `slice_output` 契約。
        viewer = create_viewer(model, slice_output=result.slice_output)
        viewer.show()


def _build_slicing_plane_output(
    raw_layers: tuple[Layer, ...] | list[Layer],
) -> tuple[Plane, ...]:
    """建立與輸出 layer 一一對應的 `slicing_plane`。

    官方 `PlanarSlicer` 以水平 plane 做切片。
    這裡依照最終保留下來的每個 layer 實際高度建立 plane，
    避免和被後處理移除的無效層產生索引偏差。
    """

    planes: list[Plane] = []
    for raw_layer in raw_layers:
        if not raw_layer.paths or not raw_layer.paths[0].points:
            continue
        z_value = raw_layer.paths[0].points[0].z
        planes.append(Plane((0.0, 0.0, z_value), (0.0, 0.0, 1.0)))
    return tuple(planes)


def _build_polyline_output(
    raw_layers: tuple[Layer, ...] | list[Layer],
) -> tuple[tuple[Polyline, ...], ...]:
    """將 COMPAS Slicer paths 轉成共享的 `polyline` 結構。

    結果刻意只扁平到：
    `layer -> polyline`
    以便直接對應 viewer 群組與 Grasshopper branches。
    """

    grouped_polylines: list[tuple[Polyline, ...]] = []
    for raw_layer in raw_layers:
        paths: list[Polyline] = []
        for path in raw_layer.paths:
            if len(path.points) < 2:
                continue
            # 維持 layer -> polyline 的扁平階層，
            # 方便同時對應 viewer scene tree 與未來 Grasshopper branches。
            paths.append(Polyline([(point.x, point.y, point.z) for point in path.points]))
        grouped_polylines.append(tuple(paths))
    return tuple(grouped_polylines)


def _build_point_set_output(
    organizer: PlanarPrintOrganizer,
) -> tuple[tuple[tuple[Point, ...], ...], ...]:
    """從 `PrintPoint` 建立 `point_set`。

    `point_set` 是：
    `layer -> polyline -> point`
    位置直接來自每個 `PrintPoint.pt`。
    """

    grouped_points: list[tuple[tuple[Point, ...], ...]] = []
    for print_layer in organizer.printpoints.layers:
        path_points: list[tuple[Point, ...]] = []
        for print_path in print_layer.paths:
            path_points.append(tuple(Point(pp.pt.x, pp.pt.y, pp.pt.z) for pp in print_path.printpoints))
        grouped_points.append(tuple(path_points))
    return tuple(grouped_points)


def _build_frame_set_output(
    organizer: PlanarPrintOrganizer,
    *,
    flip_frame: bool,
) -> tuple[tuple[tuple[Frame, ...], ...], ...]:
    """從 `PrintPoint.frame` 建立 `frame_set`。

    `frame_set` 是：
    `layer -> polyline -> frame`
    每個 frame 都對應 polyline 上的一個點姿態。
    """

    grouped_frames: list[tuple[tuple[Frame, ...], ...]] = []
    for print_layer in organizer.printpoints.layers:
        path_frames: list[tuple[Frame, ...]] = []
        for print_path in print_layer.paths:
            frames_per_path: list[Frame] = []
            for printpoint in print_path.printpoints:
                frame = printpoint.frame if printpoint.frame is not None else printpoint.get_frame()
                if flip_frame:
                    frame = _flip_frame(frame)
                frames_per_path.append(Frame(frame.point, frame.xaxis, frame.yaxis))
            path_frames.append(tuple(frames_per_path))
        grouped_frames.append(tuple(path_frames))
    return tuple(grouped_frames)


def _flip_frame(frame: Frame) -> Frame:
    """翻轉 frame 的 zaxis 對應方向，同時保持座標系有效。"""

    return Frame(
        frame.point,
        Vector(-frame.xaxis.x, -frame.xaxis.y, -frame.xaxis.z),
        Vector(frame.yaxis.x, frame.yaxis.y, frame.yaxis.z),
    )


def _build_planar_information(
    *,
    model_path: str | Path,
    model: Mesh,
    source_model: Mesh,
    raw_layers: tuple[Layer, ...],
    input_parameters: PlanarSlicingInput,
    field_order: tuple[str, ...],
) -> dict[str, int | float | str | tuple[float, float] | None]:
    """依 JSON 定義的欄位順序建立 planar 方法的 information。

    這樣可以把方法專屬的 information 契約維持在共享幾何輸出契約之外。
    """

    path_count = sum(len(layer.paths) for layer in raw_layers)
    closed_path_count = sum(1 for layer in raw_layers for path in layer.paths if path.is_closed)
    point_count = sum(len(path.points) for layer in raw_layers for path in layer.paths)

    raw_information: dict[str, int | float | str | tuple[float, float] | None] = {
        "Model": str(model_path),
        "source_mesh_vertices": source_model.number_of_vertices(),
        "source_mesh_faces": source_model.number_of_faces(),
        "method": "planar",
        "target_edge_length": input_parameters.target_edge_length,
        "flip_frame": input_parameters.flip_frame,
        "mesh_vertices": model.number_of_vertices(),
        "mesh_faces": model.number_of_faces(),
        "layer_height": input_parameters.layer_height,
        "slice_height_range": input_parameters.slice_height_range,
        "layer_count": len(raw_layers),
        "path_count": path_count,
        "closed_path_count": closed_path_count,
        "open_path_count": path_count - closed_path_count,
        "point_count": point_count,
    }

    information: dict[str, int | float | str | tuple[float, float] | None] = {}
    for field in field_order:
        if field not in raw_information:
            raise KeyError(f"Planar information field is not available: {field}")
        # 保留 JSON 定義的欄位順序，讓 CLI 輸出維持穩定可預期。
        information[field] = raw_information[field]
    return information
