"""共用 viewer 工具，負責顯示共享的 slice-output 契約。

此模組刻意保持與方法無關：
- 各切片方法負責建立 `information` 與 `SliceOutput`
- viewer 只負責根據標準幾何輸出來顯示內容
"""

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
from .slice_output import SliceOutput


def create_viewer(
    model: Mesh,
    slice_output: SliceOutput | None = None,
) -> Viewer:
    """建立顯示模型與可選 slice_output 的 COMPAS Viewer 場景。

    Parameters
    ----------
    model
        原始模型幾何。
    slice_output
        所有切片方法共用的標準幾何輸出。
    """

    viewer = Viewer(show_grid=False)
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
        _add_plane_set(viewer, slice_output)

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


def _add_slicing_planes(viewer: Viewer, slice_output: SliceOutput) -> None:
    """將共享的 `slicing_plane` 輸出加到 scene tree 中。"""

    if not slice_output.slicing_plane:
        return

    plane_group_root = viewer.scene.add_group(name="slicing_plane")
    for layer_index, plane in enumerate(slice_output.slicing_plane):
        viewer.scene.add(
            plane,
            name=f"layer_{layer_index:02d}",
            parent=plane_group_root,
            show_lines=True,
            opacity=2.5,
        )


def _add_polylines(viewer: Viewer, slice_output: SliceOutput) -> None:
    """將共享的 `polyline` 輸出加到 scene tree 中。

    viewer tree 直接鏡像契約階層，讓名稱與未來 Grasshopper output 保持一致：
    `polyline -> layer_xx -> polyline_xx`
    """

    path_color = Color.from_rgb255(245, 124, 0)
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
                linecolor=path_color,
                linewidth=2.0,
            )


def _add_point_set(viewer: Viewer, slice_output: SliceOutput) -> None:
    """將共享的 `point_set` 輸出加到 scene tree 中。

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
                pointcolor=Color.from_rgb255(220, 20, 60),
                pointsize=20,
            )


def _add_plane_set(viewer: Viewer, slice_output: SliceOutput) -> None:
    """將共享的 `plane_set` 輸出加到 scene tree 中。

    顯示階層直接對齊契約：
    `plane_set -> layer_xx -> polyline_xx`
    """

    if not slice_output.plane_set:
        return

    plane_group_root = viewer.scene.add_group(name="plane_set")

    for layer_index, path_planes in enumerate(slice_output.plane_set):
        layer_group = viewer.scene.add_group(
            name=f"layer_{layer_index:02d}",
            parent=plane_group_root,
        )
        for path_index, planes in enumerate(path_planes):
            if not planes:
                continue
            # 同一路徑上的姿態 plane 用 Collection 顯示，
            # 避免在 scene tree 內建立大量單獨 plane 節點。
            viewer.scene.add(
                Collection(list(planes)),
                name=f"polyline_{path_index:02d}",
                parent=layer_group,
                facecolor=Color.from_rgb255(30, 136, 229),
                linecolor=Color.from_rgb255(30, 136, 229),
                opacity=0.08,
                planesize=1,
                show_points=False,
            )
