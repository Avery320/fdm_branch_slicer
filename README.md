# fdm-branch-slicer

針對管道／流道內部中心線與分岔拓樸分析的 FDM 切片研究專案。

## 專案初期目標

- 建立以 Python 為核心的流道分析與切片模組，方便先在 VSCode 中開發與測試。
- 使用 COMPAS Viewer 觀察 STL 流道表面與內部中心線結果。
- 將 Grasshopper 整合層維持為核心模組之外的薄封裝。

## 目錄結構

- `src/fdm_branch_slicer/paths.py`：專案根目錄與 STL 預設路徑。
- `src/fdm_branch_slicer/models.py`：流道 graph 的資料模型。
- `src/fdm_branch_slicer/extraction.py`：流道 port 偵測、封口、voxel 化與中心線抽取。
- `src/fdm_branch_slicer/viewer.py`：顯示 STL 與內部中心線結果。
- `src/fdm_branch_slicer/cli.py`：CLI 參數解析與啟動入口。
- `scripts/viewer.py`：本機開發用 mesh viewer 啟動腳本。
- `scripts/extraction_viewer.py`：本機開發用 branch extraction + viewer 啟動腳本。
- `tests`：自動化測試。

## 開發環境

本專案使用 `conda` 管理開發環境。

請先依據專案設定檔建立環境：

```bash
conda env create -f environment.yml
conda activate fdm-branch-slicer
```

接著以 editable mode 安裝本專案套件：

```bash
python -m pip install -e . --no-deps
```

若新增或修改了 CLI entry points，也請重新執行一次上面的安裝指令，讓命令列腳本更新。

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

安裝完成後可用以下指令驗證環境：

```bash
python -m compas
python scripts/viewer.py --model stl/zero_branch.stl --no-show
python scripts/extraction_viewer.py --model stl/zero_branch.stl --no-show
pytest
```

若後續修改了 `environment.yml`，可用下列指令更新環境：

```bash
conda env update -f environment.yml --prune
```
