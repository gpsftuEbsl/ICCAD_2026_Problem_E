# 專案導讀報告：ICCAD E — Early Floorplanning with Global Route
> Chip Floorplanning Optimization using Simulated Annealing
> 適合匯入 NotebookLM 進行語音學習與測驗

---

## 一句話簡介

本專案針對 **ICCAD Contest Problem E** 開發，目標是透過**模擬退火（Simulated Annealing, SA）**與動態邊界貼齊演算法，在滿足硬性佈局約束的前提下，將晶片面積（Chip Outline Area）最小化。

---

## 系統架構

```mermaid
graph TD
    Input["📄 input.csv\n（Hard/Soft Blocks、EDGE 約束）"]
    Solver["solver.py / cpp/\nSimulated Annealing 核心"]
    SA["模擬退火引擎\nSequence Pair 表示法"]
    EdgeSnap["Dynamic Edge Snapping\n動態邊界貼齊"]
    Router["建立繞線圖\nbuild_routing_graph()"]
    Output["📄 output.cfg\n（最終佈局結果）"]
    Visualizer["visualizer.py\n輸出 PNG 佈局圖"]
    Evaluator["evaluator.py\n合法性驗證"]

    Input --> Solver
    Solver --> SA
    SA --> EdgeSnap
    EdgeSnap --> Router
    Router --> Output
    Output --> Visualizer
    Output --> Evaluator
```

---

## 核心概念說明

### Sequence Pair 表示法
用兩個序列（正向、反向）來隱性編碼各區塊的相對位置關係，是 Floorplanning 領域的經典表示法，可以高效地對佈局進行「移動（Perturbation）」與「還原」操作。

### Simulated Annealing（SA，模擬退火）
仿造金屬退火的物理過程，在高溫時允許接受「變差的解」以跳出局部最佳，隨溫度逐漸降低後趨向穩定最佳解。本專案採用雙時間尺度 SA（Dual-time-scale SA）。

### Dynamic Edge Snapping（動態邊界貼齊）— 關鍵突破
- **舊版錯誤**：具有 `EDGE R`（右側）或 `EDGE T`（上方）屬性的區塊，被死死固定在輸入檔的最大畫布邊界（`MAX_WIDTH` / `MAX_HEIGHT`），導致 SA 無法縮小晶片面積。
- **正確做法**：EDGE 區塊應貼齊**由當前所有區塊實際位置決定的動態邊界**（`max_x` / `max_y`），讓 SA 可以帶著 EDGE 區塊一起向內收縮，大幅壓縮晶片面積。
- **效果**：Case 0 面積最高縮小了 **35.32%**。

### Greedy Aspect Ratio Wiggler
貪婪長寬比調整機制，處理 Soft Block 在後處理階段可能發生的尺寸膨脹問題，確保最終佈局不會超出最大邊界硬上限（解法合法性 100%）。

### Q41 繞線公式修正
根據官方 Q&A Q41，路徑在不同 Channel 之間移動時，必須**經過兩個 Channel 重疊邊界的中點（midpoint of overlapping boundary）**。已在 `build_routing_graph()` 中修正 Edge Length 的計算方式。

---

## 核心檔案說明

| 檔案 / 目錄 | 語言 | 功能說明 |
|---|---|---|
| `solver.py` | Python | SA 核心演算法、Sequence Pair、Edge Snapping 主邏輯 |
| `cpp/` | C++ | 高效能 C++ 求解器核心（Alpha/Beta 提交版本） |
| `run_all.py` | Python | Python 版本批次跑所有測資 |
| `run_cpp_all.py` | Python | C++ 版本批次跑所有測資 |
| `visualizer.py` | Python | 讀取輸出結果，產生 PNG 佈局視覺化圖 |
| `evaluator.py` | Python | 合法性驗證（重疊、邊界合規、面積計算） |
| `compare_runs.py` | Python | 跨版本效能對比工具，追蹤各 case 的面積變化 |
| `E_testcase_20260712/` | — | 最新官方測資（2026-07-12 更新） |
| `spec/` | — | 官方題目規格說明文件 |
| `results/` | — | 各版本跑測的輸出結果存放處 |
| `openwiki/` | Markdown | 詳細開發文件（架構、Domain 概念、工作流） |

---

## 環境建置與執行

### 執行 Python 求解器（單一測資）
```bash
python3 solver.py <input.csv> <output.cfg>
```

### 批次跑所有測資（C++ 版本）
```bash
python3 run_cpp_all.py
```

### 產生視覺化佈局圖
```bash
python3 redraw_all.py
```

### 跨版本對比
```bash
python3 compare_runs.py
```

### 備用直接執行指令（若 wrapper 腳本有問題）
```bash
python3 solver.py <input.csv> <output.cfg>
```

---

## 優化進度紀錄

### 最新版本（2026-07-14）：Q41 繞線公式修正版

使用新測資 `E_testcase_20260712`，全數 Pass。

| Case | 優化前 | 動態貼邊重構後 | Q41 修正前（日常優化最佳解） | Q41 修正後（最新版本） |
|---|---|---|---|---|
| case0 | 6,473,520 | 4,186,825(-35.32%) | 3,770,654(-9.94%) | 4,137,492(+9.73%) |
| case1 | 7,920,000 | 5,828,536(-26.41%) | 7,176,821(+23.13%) | 7,176,821(0.00%) |
| case2 | 42,000,000 | 39,212,841(-6.64%) | 38,171,113(-2.66%) | 38,171,113(0.00%) |
| case3 | 23,415,704 | 16,410,976(-29.91%) | 15,814,647(-3.63%) | 15,814,647(0.00%) |
| case4 | 37,781,944 | 33,534,413(-11.24%) | 33,328,981(-0.61%) | 33,328,981(0.00%) |

> case0 面積微增係因繞線公式修正後 Wire Length 實際變長，SA 選擇了不同的 Placement trade-off；其餘 case 在修正前後維持相同解。

### 動態貼邊重構版（vs 初始穩定版）

| Case | 優化前 | 動態貼邊重構後 | Q41 修正前（日常優化最佳解） | Q41 修正後（最新版本） |
|---|---|---|---|---|
| case0 | 6,473,520 | 4,186,825(-35.32%) | 3,770,654(-9.94%) | 4,137,492(+9.73%) |
| case1 | 7,920,000 | 5,828,536(-26.41%) | 7,176,821(+23.13%) | 7,176,821(0.00%) |
| case2 | 42,000,000 | 39,212,841(-6.64%) | 38,171,113(-2.66%) | 38,171,113(0.00%) |
| case3 | 23,415,704 | 16,410,976(-29.91%) | 15,814,647(-3.63%) | 15,814,647(0.00%) |
| case4 | 37,781,944 | 33,534,413(-11.24%) | 33,328,981(-0.61%) | 33,328,981(0.00%) |

---

## 延伸閱讀（openwiki）

| 文件 | 說明 |
|---|---|
| [openwiki/quickstart.md](openwiki/quickstart.md) | 快速上手指南 |
| [openwiki/architecture/](openwiki/architecture/) | 系統架構與 C++ 核心整合說明 |
| [openwiki/domain/floorplanning-concepts.md](openwiki/domain/floorplanning-concepts.md) | Soft Blocks、SA、Sequence Pair 等專有名詞解釋 |
| [openwiki/workflows/](openwiki/workflows/) | 測試、優化、驗證工作流 |
| [developer_notes.md](developer_notes.md) | Dynamic Edge Snapping 重要開發筆記 |
