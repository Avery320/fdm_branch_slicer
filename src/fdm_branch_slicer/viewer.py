"""Viewer helpers for STL meshes and extracted internal channel graphs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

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

    _patch_compas_viewer_qt_compatibility()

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


def _patch_compas_viewer_qt_compatibility() -> None:
    """Patch known Qt/OpenGL issues seen with the current macOS viewer stack."""

    from OpenGL import GL
    from PySide6 import QtCore
    from compas_viewer.renderer.renderer import Renderer

    if getattr(Renderer, "_fdm_branch_slicer_qt_patch", False):
        return

    original_event = Renderer.event
    original_initialize_gl = Renderer.initializeGL
    original_paint_gl = Renderer.paintGL

    def safe_event(self: Any, event: Any) -> bool:
        try:
            if event.type() == QtCore.QEvent.Type.Gesture:
                return self.gestureEvent(event)
        except AttributeError:
            pass

        return super(Renderer, self).event(event)

    def safe_initialize_gl(self: Any) -> None:
        while True:
            error = GL.glGetError()
            if error == GL.GL_NO_ERROR:
                break

        original_initialize_gl(self)

    def safe_paint_gl(self: Any, is_instance: bool = False) -> None:
        if not hasattr(self, "_vao"):
            return

        original_paint_gl(self, is_instance=is_instance)

    Renderer.event = safe_event
    Renderer.initializeGL = safe_initialize_gl
    Renderer.paintGL = safe_paint_gl
    Renderer._fdm_branch_slicer_qt_patch = True
    Renderer._fdm_branch_slicer_original_event = original_event
    Renderer._fdm_branch_slicer_original_initialize_gl = original_initialize_gl
    Renderer._fdm_branch_slicer_original_paint_gl = original_paint_gl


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
