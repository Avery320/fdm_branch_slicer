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
from compas_viewer import Viewer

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
            opacity=0.10,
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
