"""Project path helpers."""

from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    """Return the repository root."""

    return Path(__file__).resolve().parents[2]


def default_stl_path(name: str = "zero_branch.stl") -> Path:
    """Return the path to a default STL fixture inside the repository."""

    return project_root() / "stl" / name
