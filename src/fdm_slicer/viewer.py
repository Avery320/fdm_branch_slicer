"""共用 viewer 工具，負責顯示方法專屬 output 契約中的共通幾何欄位。"""

from __future__ import annotations

import argparse
from typing import Sequence

from compas.colors import Color
from compas.datastructures import Mesh
from compas.geometry import Pointcloud
from compas_viewer import Viewer
from compas_viewer.scene import Collection

from .cli import add_model_argument
from .cli import add_no_show_argument
from .cli import load_model
from .interpolation_output import InterpolationOutput
from .slice_output import SliceOutput


# 只保留目前實際需要常調的 point / frame / camera 參數。
VIEWER_POINT_COLOR = Color.from_rgb255(0, 0, 255)
VIEWER_POINT_SIZE = 15

VIEWER_FRAME_COLOR = Color.from_rgb255(30, 136, 229)
VIEWER_FRAME_OPACITY = 15
VIEWER_FRAME_SHOW_POINTS = False
VIEWER_FRAME_SIZE_FACTOR = 0.025

VIEWER_CAMERA_DISTANCE_FACTOR = 2.0
VIEWER_CAMERA_HEIGHT_FACTOR = 1.0
VIEWER_CAMERA_NEAR_FACTOR = 0.005
VIEWER_CAMERA_FAR_FACTOR = 10.0


def create_viewer(
    model: Mesh,
    slice_output: SliceOutput | InterpolationOutput | None = None,
) -> Viewer:
    """建立顯示模型與可選 output 的 COMPAS Viewer 場景。

    Parameters
    ----------
    model
        原始模型幾何。
    slice_output
        方法專屬輸出物件；viewer 只讀取其中共通的幾何欄位。
    """

    viewer = Viewer(show_grid=False)
    _configure_default_camera(viewer, model)
    # 根層模型名稱直接對齊 `slice_output.json` 的契約命名。
    viewer.scene.add(
        model,
        name="model",
        show_lines=False,
        opacity=0.55,
        facecolor=Color.from_rgb255(180, 186, 196),
    )

    if slice_output is not None:
        _add_slicing_planes(viewer, slice_output)
        _add_polylines(viewer, slice_output)
        _add_point_set(viewer, slice_output)
        _add_frame_set(viewer, slice_output)

    return viewer


def viewer_main(argv: Sequence[str] | None = None) -> None:
    """開啟共用模型 viewer。

    這個入口只負責顯示原始模型。
    方法專屬入口若要顯示切片結果，應先建立 slice_output 再交給 viewer。
    """

    parser = argparse.ArgumentParser(description="使用 COMPAS Viewer 顯示 STL mesh。")
    add_model_argument(parser)
    add_no_show_argument(parser)
    args = parser.parse_args(argv)

    model = load_model(args.model)
    print(f"已載入模型場景：{args.model}")
    if not args.no_show:
        viewer = create_viewer(model)
        viewer.show()


def _add_slicing_planes(viewer: Viewer, slice_output: SliceOutput | InterpolationOutput) -> None:
    """若 output 有 `slicing_plane`，則加到 scene tree 中。"""

    slicing_planes = getattr(slice_output, "slicing_plane", tuple())
    if not slicing_planes:
        return

    plane_group_root = viewer.scene.add_group(name="slicing_plane")
    for layer_index, plane in enumerate(slicing_planes):
        viewer.scene.add(
            plane,
            name=f"layer_{layer_index:02d}",
            parent=plane_group_root,
            show_lines=True,
            opacity=2.5,
        )


def _add_polylines(viewer: Viewer, slice_output: SliceOutput | InterpolationOutput) -> None:
    """將 `polyline` 輸出加到 scene tree 中。

    viewer tree 直接鏡像契約階層，讓名稱與未來 Grasshopper output 保持一致：
    `polyline -> layer_xx -> polyline_xx`
    """

    layer_group_root = viewer.scene.add_group(name="polyline")

    for layer_index, polylines in enumerate(slice_output.polyline):
        # 在 viewer tree 中直接對齊 slice_output 契約。
        layer_group = viewer.scene.add_group(
            name=f"layer_{layer_index:02d}",
            parent=layer_group_root,
        )
        for path_index, polyline in enumerate(polylines):
            # 每一條 COMPAS polyline 對應一個顯示物件。
            viewer.scene.add(
                polyline,
                name=f"polyline_{path_index:02d}",
                parent=layer_group,
                linecolor=Color.from_rgb255(245, 124, 0),
                linewidth=2.0,
            )


def _add_point_set(viewer: Viewer, slice_output: SliceOutput | InterpolationOutput) -> None:
    """將 `point_set` 輸出加到 scene tree 中。

    顯示階層直接對齊契約：
    `point_set -> layer_xx -> polyline_xx`
    """

    if not slice_output.point_set:
        return

    point_group_root = viewer.scene.add_group(name="point_set")

    for layer_index, point_paths in enumerate(slice_output.point_set):
        layer_group = viewer.scene.add_group(
            name=f"layer_{layer_index:02d}",
            parent=point_group_root,
        )
        for path_index, points in enumerate(point_paths):
            if not points:
                continue
            # 同一路徑的點使用 Pointcloud 顯示，避免在 scene tree 內建立大量單點物件。
            viewer.scene.add(
                Pointcloud(list(points)),
                name=f"polyline_{path_index:02d}",
                parent=layer_group,
                pointcolor=VIEWER_POINT_COLOR,
                pointsize=VIEWER_POINT_SIZE,
            )


def _add_frame_set(viewer: Viewer, slice_output: SliceOutput | InterpolationOutput) -> None:
    """將 `frame_set` 輸出加到 scene tree 中。

    顯示階層直接對齊契約：
    `frame_set -> layer_xx -> polyline_xx`
    """

    if not slice_output.frame_set:
        return

    _, max_size = _get_model_view_metrics(slice_output.model)
    frame_size = max_size * VIEWER_FRAME_SIZE_FACTOR
    frame_group_root = viewer.scene.add_group(name="frame_set")

    for layer_index, path_frames in enumerate(slice_output.frame_set):
        layer_group = viewer.scene.add_group(
            name=f"layer_{layer_index:02d}",
            parent=frame_group_root,
        )
        for path_index, frames in enumerate(path_frames):
            if not frames:
                continue
            # 同一路徑上的姿態 frame 用 Collection 顯示，
            # 避免在 scene tree 內建立大量單獨 frame 節點。
            viewer.scene.add(
                Collection(list(frames)),
                name=f"polyline_{path_index:02d}",
                parent=layer_group,
                size=frame_size,
                facecolor=VIEWER_FRAME_COLOR,
                linecolor=VIEWER_FRAME_COLOR,
                opacity=VIEWER_FRAME_OPACITY,
                show_points=VIEWER_FRAME_SHOW_POINTS,
            )


def _configure_default_camera(viewer: Viewer, model: Mesh) -> None:
    """依模型尺寸設定預設視角與景深。"""

    center, max_size = _get_model_view_metrics(model)

    viewer.renderer.camera.reset_position(view="perspective")
    viewer.renderer.camera.target = [center.x, center.y, center.z]
    viewer.renderer.camera.position = [
        center.x - max_size * VIEWER_CAMERA_DISTANCE_FACTOR,
        center.y - max_size * VIEWER_CAMERA_DISTANCE_FACTOR,
        center.z + max_size * VIEWER_CAMERA_HEIGHT_FACTOR,
    ]
    viewer.renderer.camera.near = max(0.1, max_size * VIEWER_CAMERA_NEAR_FACTOR)
    viewer.renderer.camera.far = max(1000.0, max_size * VIEWER_CAMERA_FAR_FACTOR)


def _get_model_view_metrics(model: Mesh):
    """回傳 viewer 相關的共用模型尺度資訊。"""

    box = model.aabb()
    center = box.frame.point
    max_size = max(box.xsize, box.ysize, box.zsize, 1.0)
    return center, max_size
