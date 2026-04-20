"""專案路徑工具。"""

from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    """回傳專案 repository 根目錄。"""

    # 所有 config、scripts 與測試模型都從這個根目錄往下解析。
    return Path(__file__).resolve().parents[2]


def default_stl_path(name: str = "zero_branch.stl") -> Path:
    """回傳 repository 內預設 STL 測試檔案的路徑。"""

    return project_root() / "stl" / name


def default_config_path(name: str = "planar.default.json") -> Path:
    """回傳 repository 內預設 config 檔案的路徑。"""

    return project_root() / "config" / name


def default_information_path(name: str = "planar.information.json") -> Path:
    """回傳 repository 內方法專屬 information 檔案的路徑。"""

    return project_root() / "config" / name
