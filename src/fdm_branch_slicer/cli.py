"""Command-line entry points for local viewing and branch extraction."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .extraction import DEFAULT_PITCH_DIVISOR
from .extraction import extract_channel_graph_from_stl
from .viewer import create_viewer_for_stl


def viewer_main(argv: Sequence[str] | None = None) -> None:
    """Load a model and open the plain mesh viewer."""

    parser = argparse.ArgumentParser(description="Display an STL mesh with COMPAS Viewer.")
    parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="Path to the model file. Current viewer input expects an STL file.",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Skip viewer creation and only validate the CLI input.",
    )
    args = parser.parse_args(argv)

    if not args.model.exists():
        raise FileNotFoundError(f"Model file not found: {args.model}")

    print(f"Loaded mesh scene from: {args.model}")
    if not args.no_show:
        viewer = create_viewer_for_stl(args.model)
        viewer.show()


def extraction_viewer_main(argv: Sequence[str] | None = None) -> None:
    """Extract the channel graph, print a summary, and open the overlay viewer."""

    parser = argparse.ArgumentParser(
        description="Extract and display the internal channel centerline graph using voxel_lee."
    )
    parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="Path to the model file. Current branch extraction input expects an STL file.",
    )
    parser.add_argument(
        "--pitch-divisor",
        type=float,
        default=DEFAULT_PITCH_DIVISOR,
        help="Use max(mesh extent) / pitch_divisor as the voxel pitch.",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Skip viewer creation and only print the extraction summary.",
    )
    args = parser.parse_args(argv)

    channel_graph = extract_channel_graph_from_stl(
        args.model,
        pitch_divisor=args.pitch_divisor,
    )
    print(f"Model: {args.model}")
    for key, value in channel_graph.summary().items():
        print(f"{key}: {value}")

    if not args.no_show:
        viewer = create_viewer_for_stl(args.model, channel_graph=channel_graph)
        viewer.show()
