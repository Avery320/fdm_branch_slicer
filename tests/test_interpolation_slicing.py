from __future__ import annotations

from fdm_slicer.cli import load_model
from fdm_slicer.interpolation_slicing import load_interpolation_information_fields
from fdm_slicer.interpolation_slicing import load_interpolation_input
from fdm_slicer.interpolation_slicing import slice_interpolation
from fdm_slicer.paths import default_stl_path


def test_slice_interpolation_stl_returns_standard_outputs() -> None:
    """Interpolation slicing 應建立 information 與完整標準幾何輸出。"""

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

    assert result.slice_output.model.number_of_vertices() == result.information["mesh_vertices"]
    assert result.slice_output.model.number_of_faces() == result.information["mesh_faces"]
    assert len(result.slice_output.slicing_plane) == 0
    assert len(result.slice_output.polyline) == result.information["layer_count"]
    assert len(result.slice_output.point_set) == result.information["layer_count"]
    assert len(result.slice_output.frame_set) == result.information["layer_count"]

    assert (
        sum(len(polylines) for polylines in result.slice_output.polyline)
        == result.information["path_count"]
    )
    assert (
        sum(len(path_points) for path_points in result.slice_output.point_set)
        == result.information["path_count"]
    )
    assert (
        sum(len(path_frames) for path_frames in result.slice_output.frame_set)
        == result.information["path_count"]
    )

    assert all(
        len(polyline.points) >= 2
        for polylines in result.slice_output.polyline
        for polyline in polylines
    )
    assert all(
        len(points) >= 2
        for path_points in result.slice_output.point_set
        for points in path_points
    )
    assert all(
        len(frames) >= 2
        for path_frames in result.slice_output.frame_set
        for frames in path_frames
    )
    assert all(
        len(polylines) == len(path_points) == len(path_frames)
        for polylines, path_points, path_frames in zip(
            result.slice_output.polyline,
            result.slice_output.point_set,
            result.slice_output.frame_set,
        )
    )
    assert all(
        len(polyline.points) == len(points) == len(frames)
        for polylines, path_points, path_frames in zip(
            result.slice_output.polyline,
            result.slice_output.point_set,
            result.slice_output.frame_set,
        )
        for polyline, points, frames in zip(polylines, path_points, path_frames)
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
