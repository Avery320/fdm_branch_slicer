# CONTRIBUTING

本專案採用 `COMPAS` 生態為核心，新增功能時請遵守下列分工。

## 核心原則

- 入口檔直接呼叫對應演算法
- `cli.py` 只做共用模型讀取與 `information` 輸出
- `viewer.py` 只做共用 `slice_output` 顯示
- 幾何輸出一律走標準 `slice_output`

## 共用層

### `src/fdm_slicer/cli.py`

負責：

- 讀模型
- 共用 CLI 參數片段
- 輸出 `information`

不負責：

- 演算法 dispatch
- 演算法計算
- viewer 顯示

### `src/fdm_slicer/viewer.py`

負責：

- 顯示標準 `slice_output`

不負責：

- 方法專屬演算法
- 方法專屬參數讀取

### `src/fdm_slicer/paths.py`

負責：

- 共用路徑規則
- 尋找方法綁定的 config 檔

### `src/fdm_slicer/slice_output.py`

負責：

- 定義固定標準幾何輸出格式

目前標準欄位：

- `model`
- `slicing_plane`
- `point_set`
- `polyline`
- `frame_set`

對應契約檔：

- `config/slice_output.json`

目前 `planar` 與 `interpolation` 已作為完整範例，以上欄位都已提供實作。

## 新增一種切片方法

每新增一種方法，最少新增這四個方法檔案：

1. 入口檔  
   例如：`scripts/scalar_field_slicer.py`

2. 演算法檔  
   例如：`src/fdm_slicer/scalar_field_slicing.py`

3. 輸入參數  
   例如：`config/scalar_field.default.json`

4. 輸出資訊  
   例如：`config/scalar_field.information.json`

## 方法檔責任

每個方法模組要自己處理：

- 讀取自己的 `input`
- 定義自己的 `information`
- 執行自己的演算法
- 把幾何結果整理成標準 `slice_output`

也就是：

- `input / information`：依演算法調整
- `model / slicing_plane / point_set / polyline / frame_set`：固定標準輸出

其中契約分工如下：

- `config/<method>.default.json`：方法專屬 `input` 契約
- `config/<method>.information.json`：方法專屬 `information` 契約
- `config/slice_output.json`：全方法共用 `slice_output` 契約

## 建議流程

以新方法 `<method>` 為例：

1. 建立 `config/<method>.default.json`
2. 建立 `config/<method>.information.json`
3. 建立 `src/fdm_slicer/<method>_slicing.py`
4. 建立 `scripts/<method>_slicer.py`
5. 在方法入口中：
   - 用 `cli.py` 讀模型
   - 呼叫方法演算法
   - 用 `cli.py` 印 `information`
   - 用 `viewer.py` 顯示 `slice_output`

若該方法要進 Grasshopper，另外新增：

6. 建立 `gh/<method>_component.py`
   - 只做 Grasshopper 輸入輸出轉接
   - 不重寫演算法本體

## 測試

新增方法時，至少同步補：

- 方法測試
- viewer 相容測試
- CLI / model loading 測試（若有新共用邏輯）

完成後請執行：

```bash
pytest
```
