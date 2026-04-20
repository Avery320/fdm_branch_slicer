from __future__ import annotations

from fdm_slicer.cli import load_model
from fdm_slicer.paths import default_stl_path
from fdm_slicer.planar_slicing import load_planar_information_fields
from fdm_slicer.planar_slicing import load_planar_input
from fdm_slicer.planar_slicing import slice_planar


def test_slice_planar_stl_returns_layers() -> None:
    """Planar slicing 應建立 information 與 layer 幾何輸出。"""

    model = load_model(default_stl_path())
    result = slice_planar(model, model_path=default_stl_path())

    assert result.information["layer_count"] > 0
    assert result.information["path_count"] > 0
    assert result.information["point_count"] > 0
    assert result.information["method"] == "planar"
    assert result.information["Model"].endswith("stl/zero_branch.stl")
    assert result.information["layer_height"] == 5.0
    assert result.information["slice_height_range"] is None
    assert result.slice_output.model is model
    assert len(result.slice_output.slicing_layer) == result.information["layer_count"]
    assert result.slice_output.point_set == ()
    assert result.slice_output.plane_set == ()
    assert (
        sum(len(polylines) for polylines in result.slice_output.slicing_layer)
        == result.information["path_count"]
    )
    assert all(
        len(polyline.points) >= 2
        for polylines in result.slice_output.slicing_layer
        for polyline in polylines
    )


def test_load_planar_input_reads_bound_config() -> None:
    """planar 方法應讀取自己綁定的 input 契約。"""

    parameters = load_planar_input()

    assert parameters.layer_height == 5.0
    assert parameters.slice_height_range is None


def test_load_planar_information_fields_reads_bound_config() -> None:
    """planar 方法應讀取自己綁定的 information 欄位契約。"""

    fields = load_planar_information_fields()

    assert fields[0] == "Model"
    assert fields[-1] == "point_count"
