from __future__ import annotations

from compas_viewer import Viewer

from fdm_slicer.cli import load_model
from fdm_slicer.paths import default_stl_path
from fdm_slicer.planar_slicing import slice_planar
from fdm_slicer.viewer import create_viewer


def test_create_viewer_returns_viewer_instance() -> None:
    """共享 viewer 應能為純模型建立 viewer instance。"""

    model = load_model("stl/zero_branch.stl")
    viewer = create_viewer(model)

    assert isinstance(viewer, Viewer)


def test_create_viewer_accepts_standard_slice_output() -> None:
    """共享 viewer 也應接受標準的 slice_output 物件。"""

    model = load_model(default_stl_path())
    result = slice_planar(model, model_path=default_stl_path())
    viewer = create_viewer(model, slice_output=result.slice_output)

    assert isinstance(viewer, Viewer)
