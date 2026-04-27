"""綁定自身契約的 interpolation slicing 方法。

此模組負責四件方法專屬的事情：
- 讀取 interpolation input 契約
- 讀取 interpolation information 契約
- 執行官方的 COMPAS interpolation slicer
- 將原始 slicer 結果轉成 interpolation 自己的 `InterpolationOutput`
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from compas.datastructures import Mesh
from compas.geometry import Frame
from compas.geometry import Point
from compas.geometry import Polyline
from compas.geometry import Vector
from compas.geometry import distance_point_point
from compas_slicer.config import InterpolationConfig
from compas_slicer.pre_processing import InterpolationSlicingPreprocessor
from compas_slicer.pre_processing import create_mesh_boundary_attributes
from compas_slicer.pre_processing import remesh_mesh
from compas_slicer.print_organization import InterpolationPrintOrganizer
from compas_slicer.print_organization.print_organization_utilities import smooth_printpoints_up_vectors
from compas_slicer.slicers import InterpolationSlicer

from .cli import add_model_argument
from .cli import add_no_show_argument
from .cli import load_model
from .cli import print_information
from .interpolation_output import InterpolationOutput
from .paths import default_config_path
from .paths import default_information_path
from .paths import project_root


@dataclass
class InterpolationSlicingInput:
    """綁定 interpolation slicing 演算法的輸入參數。"""

    # 非平面切片的平均層高。
    avg_layer_height: float = 5.0
    # 切片前使用官方 remesh 的目標邊長。None 代表不啟用。
    target_edge_length: float | None = None
    # 自動從兩個 open boundaries 中排序 LOW/HIGH target 的軸向。
    boundary_axis: str = "z"
    # 是否在輸出前整體翻轉 frame 方向。
    flip_frame: bool = False

    def __post_init__(self) -> None:
        """在載入後驗證綁定的 interpolation input 契約。"""

        if self.avg_layer_height <= 0:
            raise ValueError("avg_layer_height must be positive.")
        if self.target_edge_length is not None and self.target_edge_length <= 0:
            raise ValueError("target_edge_length must be positive when provided.")
        if self.boundary_axis not in {"x", "y", "z"}:
            raise ValueError("boundary_axis must be one of: x, y, z.")


@dataclass
class InterpolationSlicingResult:
    """interpolation 方法專屬的切片結果。"""

    input: InterpolationSlicingInput
    information: dict[str, int | float | str | None]
    output: InterpolationOutput


def load_interpolation_input(
    config_path: str | Path | None = None,
) -> InterpolationSlicingInput:
    """載入綁定 interpolation 演算法的輸入參數。"""

    path = (
        Path(config_path)
        if config_path is not None
        else default_config_path("interpolation.default.json")
    )
    if not path.exists():
        raise FileNotFoundError(f"Interpolation slicing config not found: {path}")

    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    if not isinstance(data, dict):
        raise ValueError(f"Interpolation slicing config must be a JSON object: {path}")

    return InterpolationSlicingInput(
        avg_layer_height=float(data.get("avg_layer_height", 5.0)),
        target_edge_length=(
            float(data["target_edge_length"])
            if data.get("target_edge_length") is not None
            else None
        ),
        boundary_axis=str(data.get("boundary_axis", "z")),
        flip_frame=bool(data.get("flip_frame", False)),
    )


def load_interpolation_information_fields(
    config_path: str | Path | None = None,
) -> tuple[str, ...]:
    """載入綁定 interpolation 演算法的 information 欄位順序。"""

    path = (
        Path(config_path)
        if config_path is not None
        else default_information_path("interpolation.information.json")
    )
    if not path.exists():
        raise FileNotFoundError(f"Interpolation information config not found: {path}")

    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    fields = data.get("fields")
    if not isinstance(fields, list) or not all(isinstance(field, str) for field in fields):
        raise ValueError("Interpolation information config must define a string list named 'fields'.")

    return tuple(fields)


def slice_interpolation(
    model: Mesh,
    *,
    model_path: str | Path,
    input_parameters: InterpolationSlicingInput | None = None,
    data_path: str | Path | None = None,
) -> InterpolationSlicingResult:
    """執行官方 interpolation slicer，並建立方法專屬輸出。"""

    input_parameters = input_parameters or load_interpolation_input()
    source_model = model
    information_fields = load_interpolation_information_fields()
    output_data_path = Path(data_path) if data_path is not None else project_root()

    if input_parameters.target_edge_length is not None:
        model = remesh_mesh(
            model,
            target_edge_length=input_parameters.target_edge_length,
            number_of_iterations=10,
            do_project=True,
        )

    low_boundary_vs, high_boundary_vs = _select_interpolation_boundaries(
        model,
        axis=input_parameters.boundary_axis,
    )
    create_mesh_boundary_attributes(model, low_boundary_vs, high_boundary_vs)

    # 以 avg_layer_height 作為切片密度基準，並放寬 min/max，
    # 讓後續重算的 3D support distance 能反映實際層高變化。
    config = InterpolationConfig(
        avg_layer_height=input_parameters.avg_layer_height,
        min_layer_height=input_parameters.avg_layer_height * 0.01,
        max_layer_height=input_parameters.avg_layer_height * 100,
    )
    preprocessor = InterpolationSlicingPreprocessor(model, config, DATA_PATH=output_data_path)
    preprocessor.create_compound_targets()

    slicer = InterpolationSlicer(model, preprocessor, config)
    slicer.slice_model()

    organizer = InterpolationPrintOrganizer(slicer, config, DATA_PATH=output_data_path)
    organizer.create_printpoints()
    _recompute_support_distances_3d(
        organizer,
        min_layer_height=config.min_layer_height,
        max_layer_height=config.max_layer_height,
    )
    smooth_printpoints_up_vectors(organizer, iterations=3, strength=0.4)

    output = InterpolationOutput(
        model=model,
        layer_height_set=_build_layer_height_set_output(organizer),
        point_set=_build_point_set_output(organizer),
        polyline=_build_polyline_output(slicer.layers),
        frame_set=_build_frame_set_output(organizer, flip_frame=input_parameters.flip_frame),
    )

    information = _build_interpolation_information(
        model_path=model_path,
        model=model,
        source_model=source_model,
        input_parameters=input_parameters,
        raw_layers=tuple(slicer.layers),
        field_order=information_fields,
        low_boundary_vertex_count=len(low_boundary_vs),
        high_boundary_vertex_count=len(high_boundary_vs),
    )

    return InterpolationSlicingResult(
        input=input_parameters,
        information=information,
        output=output,
    )


def interpolation_slicer_main(argv: Sequence[str] | None = None) -> None:
    """interpolation slicing 的方法專屬 CLI 入口。"""

    parser = argparse.ArgumentParser(
        description="執行 interpolation slicing 演算法並顯示標準輸出。"
    )
    add_model_argument(parser)
    add_no_show_argument(parser)
    args = parser.parse_args(argv)

    model = load_model(args.model)
    result = slice_interpolation(model, model_path=args.model)
    print_information(result.information)

    if not args.no_show:
        from .viewer import create_viewer

        viewer = create_viewer(model, slice_output=result.output)
        viewer.show()


def _select_interpolation_boundaries(model: Mesh, *, axis: str) -> tuple[list[int], list[int]]:
    """自動從兩個 open boundaries 中選出 LOW/HIGH targets。"""

    boundaries = model.vertices_on_boundaries()
    if len(boundaries) != 2:
        raise ValueError(
            f"Interpolation slicing 目前只支援具有兩個 open boundaries 的模型，實際找到 {len(boundaries)} 個。"
        )

    axis_index = {"x": 0, "y": 1, "z": 2}[axis]

    def average_axis(boundary: list[int]) -> float:
        values = [model.vertex_coordinates(vkey)[axis_index] for vkey in boundary]
        return sum(values) / len(values)

    ordered = sorted(boundaries, key=average_axis)
    return list(ordered[0]), list(ordered[1])


def _build_polyline_output(raw_layers) -> tuple[tuple[Polyline, ...], ...]:
    """將 slicer layers 轉成共享的 `polyline` 結構。"""

    grouped_polylines: list[tuple[Polyline, ...]] = []
    for raw_layer in raw_layers:
        paths: list[Polyline] = []
        for path in raw_layer.paths:
            if len(path.points) < 2:
                continue
            paths.append(Polyline([(point.x, point.y, point.z) for point in path.points]))
        grouped_polylines.append(tuple(paths))
    return tuple(grouped_polylines)


def _build_point_set_output(
    organizer: InterpolationPrintOrganizer,
) -> tuple[tuple[tuple[Point, ...], ...], ...]:
    """從 `PrintPoint` 建立 `point_set`。"""

    grouped_points: list[tuple[tuple[Point, ...], ...]] = []
    for print_layer in organizer.printpoints.layers:
        path_points: list[tuple[Point, ...]] = []
        for print_path in print_layer.paths:
            path_points.append(tuple(Point(pp.pt.x, pp.pt.y, pp.pt.z) for pp in print_path.printpoints))
        grouped_points.append(tuple(path_points))
    return tuple(grouped_points)


def _build_layer_height_set_output(
    organizer: InterpolationPrintOrganizer,
) -> tuple[tuple[tuple[float, ...], ...], ...]:
    """從 `PrintPoint.layer_height` 建立 `layer_height_set`。"""

    grouped_layer_heights: list[tuple[tuple[float, ...], ...]] = []
    for print_layer in organizer.printpoints.layers:
        path_layer_heights: list[tuple[float, ...]] = []
        for print_path in print_layer.paths:
            path_layer_heights.append(tuple(float(pp.layer_height) for pp in print_path.printpoints))
        grouped_layer_heights.append(tuple(path_layer_heights))
    return tuple(grouped_layer_heights)


def _recompute_support_distances_3d(
    organizer: InterpolationPrintOrganizer,
    *,
    min_layer_height: float,
    max_layer_height: float,
) -> None:
    """以 3D 距離重算 support distance 與 layer height。

    官方 InterpolationPrintOrganizer 在 CGAL batch query 分支中會使用
    最近支撐點的 XY 距離作為 `distance_to_support`。這會讓 nonplanar 路徑
    在 Z 高差明顯、但 XY 投影接近時出現過小的支撐距離。

    這裡保留官方已找到的 `closest_support_pt`，但將距離統一改回
    `Point -> closest_support_pt` 的 3D 歐氏距離，並同步更新 layer height。
    """

    for print_layer in organizer.printpoints.layers:
        for print_path in print_layer.paths:
            for printpoint in print_path.printpoints:
                if printpoint.closest_support_pt is None:
                    continue
                distance = float(distance_point_point(printpoint.pt, printpoint.closest_support_pt))
                printpoint.distance_to_support = distance
                printpoint.layer_height = max(min(distance, max_layer_height), min_layer_height)


def _build_frame_set_output(
    organizer: InterpolationPrintOrganizer,
    *,
    flip_frame: bool,
) -> tuple[tuple[tuple[Frame, ...], ...], ...]:
    """從 `PrintPoint.frame` 建立 `frame_set`。"""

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


def _build_interpolation_information(
    *,
    model_path: str | Path,
    model: Mesh,
    source_model: Mesh,
    input_parameters: InterpolationSlicingInput,
    raw_layers,
    field_order: tuple[str, ...],
    low_boundary_vertex_count: int,
    high_boundary_vertex_count: int,
) -> dict[str, int | float | str | None]:
    """依 JSON 定義的欄位順序建立 interpolation 方法的 information。"""

    path_count = sum(len(layer.paths) for layer in raw_layers)
    closed_path_count = sum(1 for layer in raw_layers for path in layer.paths if path.is_closed)
    point_count = sum(len(path.points) for layer in raw_layers for path in layer.paths)

    raw_information: dict[str, int | float | str | None] = {
        "Model": str(model_path),
        "source_mesh_vertices": source_model.number_of_vertices(),
        "source_mesh_faces": source_model.number_of_faces(),
        "method": "interpolation",
        "target_edge_length": input_parameters.target_edge_length,
        "flip_frame": input_parameters.flip_frame,
        "boundary_axis": input_parameters.boundary_axis,
        "low_boundary_vertex_count": low_boundary_vertex_count,
        "high_boundary_vertex_count": high_boundary_vertex_count,
        "mesh_vertices": model.number_of_vertices(),
        "mesh_faces": model.number_of_faces(),
        "avg_layer_height": input_parameters.avg_layer_height,
        "layer_count": len(raw_layers),
        "path_count": path_count,
        "closed_path_count": closed_path_count,
        "open_path_count": path_count - closed_path_count,
        "point_count": point_count,
    }

    information: dict[str, int | float | str | None] = {}
    for field in field_order:
        if field not in raw_information:
            raise KeyError(f"Interpolation information field is undefined: {field}")
        information[field] = raw_information[field]
    return information
