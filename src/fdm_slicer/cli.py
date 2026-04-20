"""各方法共用的模型載入與 information 輸出工具。"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Mapping

from compas.datastructures import Mesh


def add_model_argument(parser: argparse.ArgumentParser) -> None:
    """為命令列解析器加入共用的模型路徑參數。"""

    # 每一種切片方法都使用同一個 STL 模型輸入規則。
    parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="STL 模型檔案路徑。",
    )


def add_no_show_argument(parser: argparse.ArgumentParser) -> None:
    """為命令列解析器加入共用的 no-show 參數。"""

    # 所有方法都可以在不開 viewer 的情況下執行並輸出 information。
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="不建立 viewer，只輸出 information。",
    )


def load_model(model_path: str | Path) -> Mesh:
    """將 STL 模型載入為 COMPAS mesh，並做基本檢查。"""

    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")

    # 這是所有切片方法共用的唯一 STL 載入路徑。
    mesh = Mesh.from_stl(str(path))
    if mesh.number_of_vertices() == 0 or mesh.number_of_faces() == 0:
        raise RuntimeError("載入的 STL mesh 為空。")
    return mesh


def print_information(information: Mapping[str, object]) -> None:
    """依照既定順序將 information 欄位輸出到終端機。"""

    for key, value in information.items():
        print(f"{key}: {value}")
