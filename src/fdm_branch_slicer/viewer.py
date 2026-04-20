"""Viewer helpers for STL meshes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from compas.colors import Color
from compas.datastructures import Mesh
from compas_viewer import Viewer


def create_viewer_for_stl(
    stl_path: str | Path,
) -> Viewer:
    """Create a COMPAS Viewer scene for an STL mesh."""

    _patch_compas_viewer_qt_compatibility()

    mesh = Mesh.from_stl(str(stl_path))
    viewer = Viewer(show_grid=False)
    viewer.scene.add(
        mesh,
        show_lines=False,
        opacity=0.55,
        facecolor=Color.from_rgb255(180, 186, 196),
    )

    return viewer


def show_stl(
    stl_path: str | Path,
) -> None:
    """Open the COMPAS Viewer window."""

    viewer = create_viewer_for_stl(stl_path)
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
