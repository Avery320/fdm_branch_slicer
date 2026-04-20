"""Thin local wrapper for the extraction-plus-viewer CLI."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from fdm_branch_slicer.cli import extraction_viewer_main


def main() -> None:
    extraction_viewer_main()


if __name__ == "__main__":
    main()
