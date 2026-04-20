"""Viewer helpers for STL meshes and extracted internal channel graphs."""

from __future__ import annotations

from pathlib import Path

from compas.colors import Color
from compas.datastructures import Mesh
from compas.geometry import Point
from compas.geometry import Polyline
from compas_viewer import Viewer

from .models import ChannelGraph


def create_viewer_for_stl(
    stl_path: str | Path,
    channel_graph: ChannelGraph | None = None,
) -> Viewer:
    """Create a COMPAS Viewer scene for an STL mesh and optional channel graph."""

    mesh = Mesh.from_stl(str(stl_path))
    viewer = Viewer(show_grid=False)
    viewer.scene.add(
        mesh,
        show_lines=False,
        opacity=0.55,
        facecolor=Color.from_rgb255(180, 186, 196),
    )

    if channel_graph is not None:
        _add_channel_graph(viewer, channel_graph)

    return viewer


def show_stl(
    stl_path: str | Path,
    channel_graph: ChannelGraph | None = None,
) -> None:
    """Open the COMPAS Viewer window."""

    viewer = create_viewer_for_stl(stl_path, channel_graph=channel_graph)
    viewer.show()


def _add_channel_graph(viewer: Viewer, channel_graph: ChannelGraph) -> None:
    edge_color = Color.from_rgb255(245, 124, 0)
    port_color = Color.from_rgb255(33, 150, 243)
    junction_color = Color.from_rgb255(229, 57, 53)
    isolated_color = Color.from_rgb255(120, 120, 120)

    for edge in channel_graph.edges:
        viewer.scene.add(Polyline(edge.points), linecolor=edge_color, linewidth=3.0)

    for node in channel_graph.nodes.values():
        point = Point(*node.point)
        if node.kind == "port":
            point_color = port_color
            point_size = 18
        elif node.kind == "junction":
            point_color = junction_color
            point_size = 20
        else:
            point_color = isolated_color
            point_size = 14
        viewer.scene.add(point, pointcolor=point_color, pointsize=point_size)
