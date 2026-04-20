from fdm_slicer import __version__


def test_version() -> None:
    """套件應暴露穩定的版本字串。"""

    assert __version__ == "0.1.0"
