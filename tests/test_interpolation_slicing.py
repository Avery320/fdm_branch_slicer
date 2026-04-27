from __future__ import annotations

from types import SimpleNamespace

from compas.geometry import Point
from fdm_slicer.cli import load_model
from fdm_slicer.interpolation_slicing import _recompute_support_distances_3d
from fdm_slicer.interpolation_slicing import load_interpolation_information_fields
from fdm_slicer.interpolation_slicing import load_interpolation_input
from fdm_slicer.interpolation_slicing import slice_interpolation
from fdm_slicer.paths import default_stl_path


def test_slice_interpolation_stl_returns_method_outputs() -> None:
    """Interpolation slicing 應建立 information 與完整方法專屬幾何輸出。"""

    model = load_model(default_stl_path())
    parameters = load_interpolation_input()
    result = slice_interpolation(model, model_path=default_stl_path())

    assert result.information["method"] == "interpolation"
    assert result.information["Model"].endswith("stl/zero_branch.stl")
    assert result.information["source_mesh_vertices"] == model.number_of_vertices()
    assert result.information["source_mesh_faces"] == model.number_of_faces()
    assert result.information["target_edge_length"] == parameters.target_edge_length
    assert result.information["boundary_axis"] == parameters.boundary_axis
    assert result.information["avg_layer_height"] == parameters.avg_layer_height
    assert result.information["layer_count"] > 0
    assert result.information["path_count"] > 0
    assert result.information["point_count"] > 0

    assert result.output.model.number_of_vertices() == result.information["mesh_vertices"]
    assert result.output.model.number_of_faces() == result.information["mesh_faces"]
    assert len(result.output.polyline) == result.information["layer_count"]
    assert len(result.output.point_set) == result.information["layer_count"]
    assert len(result.output.frame_set) == result.information["layer_count"]
    assert len(result.output.layer_height_set) == result.information["layer_count"]

    assert (
        sum(len(polylines) for polylines in result.output.polyline)
        == result.information["path_count"]
    )
    assert (
        sum(len(path_points) for path_points in result.output.point_set)
        == result.information["path_count"]
    )
    assert (
        sum(len(path_frames) for path_frames in result.output.frame_set)
        == result.information["path_count"]
    )
    assert (
        sum(len(path_values) for path_values in result.output.layer_height_set)
        == result.information["path_count"]
    )

    assert all(
        len(polyline.points) >= 2
        for polylines in result.output.polyline
        for polyline in polylines
    )
    assert all(
        len(points) >= 2
        for path_points in result.output.point_set
        for points in path_points
    )
    assert all(
        len(frames) >= 2
        for path_frames in result.output.frame_set
        for frames in path_frames
    )
    assert all(
        len(values) >= 2
        for path_values in result.output.layer_height_set
        for values in path_values
    )
    assert all(
        len(polylines) == len(path_points) == len(path_frames) == len(path_values)
        for polylines, path_points, path_frames, path_values in zip(
            result.output.polyline,
            result.output.point_set,
            result.output.frame_set,
            result.output.layer_height_set,
        )
    )
    assert all(
        len(polyline.points) == len(points) == len(frames) == len(values)
        for polylines, path_points, path_frames, path_values in zip(
            result.output.polyline,
            result.output.point_set,
            result.output.frame_set,
            result.output.layer_height_set,
        )
        for polyline, points, frames, values in zip(polylines, path_points, path_frames, path_values)
    )
    assert all(
        value > 0.0
        for path_values in result.output.layer_height_set
        for values in path_values
        for value in values
    )


def test_load_interpolation_input_reads_bound_config() -> None:
    """interpolation 方法應讀取自己綁定的 input 契約。"""

    parameters = load_interpolation_input()

    assert parameters.avg_layer_height == 50.0
    assert parameters.target_edge_length == 200.0
    assert parameters.boundary_axis == "z"
    assert parameters.flip_frame is True


def test_load_interpolation_information_fields_reads_bound_config() -> None:
    """interpolation 方法應讀取自己綁定的 information 欄位契約。"""

    fields = load_interpolation_information_fields()

    assert fields[0] == "Model"
    assert fields[-1] == "point_count"
    assert "avg_layer_height" in fields
    assert "boundary_axis" in fields
    assert "flip_frame" in fields


def test_recompute_support_distances_uses_3d_distance() -> None:
    """支撐距離應以 3D 距離重算，而不是只看 XY 投影。"""

    printpoint = SimpleNamespace(
        pt=Point(0.0, 0.0, 50.0),
        closest_support_pt=Point(0.0, 0.0, 0.0),
        distance_to_support=0.0,
        layer_height=0.0,
    )
    organizer = SimpleNamespace(
        printpoints=SimpleNamespace(
            layers=[SimpleNamespace(paths=[SimpleNamespace(printpoints=[printpoint])])]
        )
    )

    _recompute_support_distances_3d(
        organizer,
        min_layer_height=0.5,
        max_layer_height=100.0,
    )

    assert printpoint.distance_to_support == 50.0
    assert printpoint.layer_height == 50.0
