# fdm-slicer

以 `COMPAS` 生態為主的 FDM 切片研究專案，目標是針對管道／流道模型建立可供後續切片使用的中心線與分岔拓樸資料。

## 核心依賴

- `compas`：基礎幾何、資料結構、Rhino/Grasshopper 生態入口
- `compas_cgal`：底層幾何演算法，例如 mesh slicing 與 skeletonization
- `compas_slicer`：切片工作流、`Layer / Path / PrintPoint / print_organization`
- `compas_viewer`：本機開發期視覺化

## 目錄結構

- `src/fdm_branch_slicer/paths.py`：專案根目錄與 STL 預設路徑。
- `src/fdm_branch_slicer/models.py`：流道 graph 的資料模型。
- `src/fdm_branch_slicer/extraction.py`：目前的 `voxel_lee` 原型中心線抽取流程。
- `src/fdm_branch_slicer/viewer.py`：顯示 STL 與內部中心線結果。
- `src/fdm_branch_slicer/cli.py`：CLI 參數解析與啟動入口。
- `scripts/viewer.py`：本機開發用 mesh viewer 啟動腳本。
- `scripts/extraction_viewer.py`：本機開發用 branch extraction + viewer 啟動腳本。
- `tests`：自動化測試。

## 開發環境

本專案使用 `conda` 管理環境，Python 版本固定為 `3.10`。

### create enviroment：
```bash
conda env create -f environment.yml
conda activate fdm-branch-slicer
```

### update enviroment：
```bash
conda env update -f environment.yml --prune
```

### install editable mode 安裝本專案套件：

```bash
python -m pip install -e . --no-deps
```

環境說明：

- `compas_viewer` 由 `conda-forge` 安裝。
- `compas_cgal` 由 GitHub source 安裝。
- `compas_slicer` 由 GitHub `v0.8.0` 安裝。
- 第一次建環境時，`compas_cgal` 會編譯原生模組，時間較久屬正常現象。

## 啟動方式

本機開發時可直接執行 `scripts/` 內的入口：

```bash
python scripts/viewer.py --model stl/zero_branch.stl
python scripts/extraction_viewer.py --model stl/one_branch.stl
python scripts/extraction_viewer.py --model stl/one_branch.stl --pitch-divisor 30 --no-show
```

完成 editable install 後，也可以直接使用安裝好的命令：

```bash
fdm-viewer --model stl/zero_branch.stl
fdm-extraction-viewer --model stl/one_branch.stl
```

## 驗證

```bash
python -m compas
python -c "import compas, compas_cgal, compas_slicer, compas_viewer; print(compas.__version__, compas_cgal.__version__, compas_slicer.__version__)"
python -c "from compas_slicer.slicers import PlanarSlicer, InterpolationSlicer, ScalarFieldSlicer; print(PlanarSlicer.__name__, InterpolationSlicer.__name__, ScalarFieldSlicer.__name__)"
python scripts/viewer.py --model stl/zero_branch.stl --no-show
python scripts/extraction_viewer.py --model stl/zero_branch.stl --no-show
pytest
```

## 參考資料

- COMPAS  
  https://compas.dev/compas/latest/
- COMPAS CGAL  
  https://compas.dev/compas_cgal/latest/
- COMPAS Slicer  
  https://compas.dev/compas_slicer/latest/
