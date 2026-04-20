from __future__ import annotations

from pathlib import Path

import pytest

from fdm_slicer.cli import load_model


def test_load_model_reads_stl() -> None:
    """共用載入器應回傳已載入內容的 COMPAS mesh。"""

    mesh = load_model("stl/zero_branch.stl")

    assert mesh.number_of_vertices() > 0
    assert mesh.number_of_faces() > 0


def test_load_model_rejects_missing_file() -> None:
    """遺失的 STL 檔案應在進入後續切片前就失敗。"""

    with pytest.raises(FileNotFoundError):
        load_model(Path("stl/does_not_exist.stl"))
