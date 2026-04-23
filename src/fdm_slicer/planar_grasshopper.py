"""Grasshopper 專用的 planar slicing 轉接模組。

此模組不承載切片演算法本體，只負責：
- 接收 Grasshopper Python component 的輸入
- 將 Rhino.Geometry.Mesh 轉成 COMPAS Mesh
- 呼叫既有的 planar 演算法
- 將 `SliceOutput` 轉成 Grasshopper 可直接輸出的 Rhino 幾何

正式演算法仍維持在 `planar_slicing.py`。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from compas.datastructures import Mesh

from .planar_slicing import PlanarSlicingInput
from .planar_slicing import load_planar_input
from .planar_slicing import slice_planar


def run_planar_grasshopper_component(
    *,
    model: Any | None,
    layer_height: float | None = None,
    slice_height_range: tuple[float, float] | None = None,
    target_edge_length: float | None = None,
    flip_frame: bool | None = None,
    model_name: str | Path | None = None,
    run: bool = True,
) -> tuple[dict[str, object] | None, Any, list[Any] | None, list[list[Any]] | None, list[list[list[Any]]] | None, list[list[list[Any]]] | None]:
    """執行 Grasshopper 用的 planar slicing。

    Parameters
    ----------
    model
        Grasshopper 輸入的 `Rhino.Geometry.Mesh`。
    layer_height
        可選覆寫的層高。若為 `None`，沿用 `planar.default.json`。
    slice_height_range
        可選覆寫的切片高度範圍。若為 `None`，沿用 `planar.default.json`。
    target_edge_length
        可選覆寫的 remesh 目標邊長。若為 `None`，沿用 `planar.default.json`。
    flip_frame
        可選覆寫的 frame 翻轉開關。若為 `None`，沿用 `planar.default.json`。
    model_name
        可選的模型名稱，會寫入 `information["Model"]`。
        若未提供，預設使用 `"<gh_mesh>"`。
    run
        `False` 時不執行演算法，所有輸出回傳 `None`。

    Returns
    -------
    tuple
        `information, model, slicing_plane, polyline, point_set, frame_set`
        皆為 Grasshopper 可直接輸出的資料。
    """

    if not run:
        return None, None, None, None, None, None
    if model is None:
        raise ValueError("model is required.")

    rhino_geometry = _import_rhino_geometry()

    default_input = load_planar_input()
    effective_input = PlanarSlicingInput(
        layer_height=default_input.layer_height if layer_height is None else layer_height,
        slice_height_range=default_input.slice_height_range if slice_height_range is None else slice_height_range,
        target_edge_length=default_input.target_edge_length if target_edge_length is None else target_edge_length,
        flip_frame=default_input.flip_frame if flip_frame is None else flip_frame,
    )

    compas_model = _to_compas_mesh(model, rhino_geometry)
    result = slice_planar(
        compas_model,
        model_path=str(model_name) if model_name is not None else "<gh_mesh>",
        input_parameters=effective_input,
    )

    information = dict(result.information)
    gh_model = _to_rhino_mesh(result.slice_output.model, rhino_geometry)
    gh_slicing_plane = [_to_rhino_plane(plane, rhino_geometry) for plane in result.slice_output.slicing_plane]
    gh_polyline = [
        [_to_rhino_polyline_curve(polyline, rhino_geometry) for polyline in polylines]
        for polylines in result.slice_output.polyline
    ]
    gh_point_set = [
        [[_to_rhino_point(point, rhino_geometry) for point in points] for points in point_paths]
        for point_paths in result.slice_output.point_set
    ]
    gh_frame_set = [
        [[_to_rhino_frame(frame, rhino_geometry) for frame in frames] for frames in path_frames]
        for path_frames in result.slice_output.frame_set
    ]

    return information, gh_model, gh_slicing_plane, gh_polyline, gh_point_set, gh_frame_set


def _import_rhino_geometry() -> Any:
    """延後載入 Rhino.Geometry，避免一般 Python 環境 import 失敗。"""

    try:
        import Rhino.Geometry as rg
    except ImportError as error:
        raise ImportError(
            "此模組需在 Rhino / Grasshopper Python 環境中執行，因為需要 Rhino.Geometry。"
        ) from error

    return rg


def _to_rhino_mesh(model, rg: Any):
    """將 COMPAS Mesh 轉成 Rhino.Geometry.Mesh。"""

    rhino_mesh = rg.Mesh()

    vertex_index_map: dict[int, int] = {}
    for vertex in model.vertices():
        x, y, z = model.vertex_coordinates(vertex)
        vertex_index_map[vertex] = rhino_mesh.Vertices.Add(x, y, z)

    for face in model.faces():
        vertices = model.face_vertices(face)
        if len(vertices) == 3:
            rhino_mesh.Faces.AddFace(
                vertex_index_map[vertices[0]],
                vertex_index_map[vertices[1]],
                vertex_index_map[vertices[2]],
            )
        elif len(vertices) == 4:
            rhino_mesh.Faces.AddFace(
                vertex_index_map[vertices[0]],
                vertex_index_map[vertices[1]],
                vertex_index_map[vertices[2]],
                vertex_index_map[vertices[3]],
            )
        else:
            raise ValueError("Grasshopper mesh conversion expects triangular or quad faces.")

    rhino_mesh.Normals.ComputeNormals()
    rhino_mesh.Compact()
    return rhino_mesh


def _to_compas_mesh(model, rg: Any) -> Mesh:
    """將 Rhino.Geometry.Mesh 轉成 COMPAS Mesh。

    PlanarSlicer 需要三角網格，因此這裡會先複製一份 Rhino mesh，
    並將 quads 轉成 triangles。
    """

    if not isinstance(model, rg.Mesh):
        raise TypeError("model must be a Rhino.Geometry.Mesh.")

    rhino_mesh = model.DuplicateMesh()
    rhino_mesh.Faces.ConvertQuadsToTriangles()

    vertices = [(vertex.X, vertex.Y, vertex.Z) for vertex in rhino_mesh.Vertices]
    faces = []
    for face in rhino_mesh.Faces:
        if face.IsTriangle:
            faces.append((face.A, face.B, face.C))
        elif face.IsQuad:
            faces.append((face.A, face.B, face.C))
            faces.append((face.A, face.C, face.D))
        else:
            raise ValueError("Unsupported Rhino mesh face type.")

    return Mesh.from_vertices_and_faces(vertices, faces)


def _to_rhino_point(point, rg: Any):
    """將 COMPAS Point 轉成 Rhino.Geometry.Point3d。"""

    return rg.Point3d(point.x, point.y, point.z)


def _to_rhino_plane(plane, rg: Any):
    """將 COMPAS Plane 轉成 Rhino.Geometry.Plane。"""

    origin = rg.Point3d(plane.point.x, plane.point.y, plane.point.z)
    normal = rg.Vector3d(plane.normal.x, plane.normal.y, plane.normal.z)
    return rg.Plane(origin, normal)


def _to_rhino_frame(frame, rg: Any):
    """將 COMPAS Frame 轉成 Rhino.Geometry.Plane。

    Rhino / Grasshopper 沒有獨立的 Frame output，這裡使用 Plane 承載
    frame 的 origin、xaxis、yaxis。
    """

    origin = rg.Point3d(frame.point.x, frame.point.y, frame.point.z)
    xaxis = rg.Vector3d(frame.xaxis.x, frame.xaxis.y, frame.xaxis.z)
    yaxis = rg.Vector3d(frame.yaxis.x, frame.yaxis.y, frame.yaxis.z)
    return rg.Plane(origin, xaxis, yaxis)


def _to_rhino_polyline_curve(polyline, rg: Any):
    """將 COMPAS Polyline 轉成 Rhino.Geometry.PolylineCurve。"""

    rhino_polyline = rg.Polyline([_to_rhino_point(point, rg) for point in polyline.points])
    return rg.PolylineCurve(rhino_polyline)
