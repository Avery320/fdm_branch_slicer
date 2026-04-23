from fdm_slicer import __version__
from fdm_slicer.interpolation_grasshopper import run_interpolation_grasshopper_component
from fdm_slicer.planar_grasshopper import run_planar_grasshopper_component


def test_version() -> None:
    """套件應暴露穩定的版本字串。"""

    assert __version__ == "0.1.0"


def test_planar_grasshopper_module_imports_without_rhino() -> None:
    """Grasshopper 模組在一般 Python 環境也應可被安全匯入。"""

    outputs = run_planar_grasshopper_component(model=None, run=False)

    assert outputs == (None, None, None, None, None, None)


def test_interpolation_grasshopper_module_imports_without_rhino() -> None:
    """Interpolation Grasshopper 模組在一般 Python 環境也應可被安全匯入。"""

    outputs = run_interpolation_grasshopper_component(model=None, run=False)

    assert outputs == (None, None, None, None, None, None)
