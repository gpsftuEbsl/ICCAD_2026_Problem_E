If the wrapper script `EarlyFloorplanning_with_GlobalRoute` encounters any unexpected environment execution issues, the direct command to run our algorithm is:

python3 solver.py <input.csv> <output.cfg>


================================================================================
晶片佈局優化版本對比數據表 (Floorplanning Optimization Comparison)
================================================================================

以下為「貼邊優化重構前（Previous）」與「導入動態邊界貼齊與邊界微調修正後（Current）」的數據對比：

| Case | Previous Width | Previous Height | Previous Area | Previous Status | Current Width | Current Height | Current Area | Current Status | Area Change |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| case0 | 2916.00 | 2220.00 | 6473520.00 | Pass | 2051.36 | 2041.00 | 4186825.76 | Pass | -35.32% |
| case1 | 3600.00 | 2200.00 | 7920000.00 | Pass | 3145.29 | 1853.10 | 5828536.90 | Pass | -26.41% |
| case2 | 6000.00 | 7000.00 | 42000000.00 | Pass | 5989.83 | 6546.57 | 39212841.38 | Pass | -6.64% |
| case3 | 6344.00 | 3691.00 | 23415704.00 | Fail | 5534.19 | 2965.38 | 16410976.34 | Pass | -29.91% |
| case4 | 5482.00 | 6892.00 | 37781944.00 | Fail | 5466.18 | 6134.89 | 33534413.02 | Pass | -11.24% |

說明：
1. Previous 版本在 case3 與 case4 因為軟區塊後處理放大而超出了晶片的最大邊界約束，導致檢驗失敗（Fail）。
2. Current 版本導入了 Greedy Aspect Ratio Wiggler（貪婪長寬比調整），完全修正了邊界溢出的問題（全部通過 Pass），並且透過動態貼邊（Dynamic Edge Snapping），使晶片總面積大幅縮小，Case 0 最高減少了 35.32% 的面積浪費！
