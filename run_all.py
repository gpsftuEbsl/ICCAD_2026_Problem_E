import os
import subprocess
import time
import glob

def main():
    # 測試資料所在的資料夾路徑
    testcase_dir = r"c:\Users\Terry\source\repos\ICCAD_E\E_testcase_20260618\testcase - upload - 20260618"
    
    # 輸出的資料夾路徑
    output_dir = r"c:\Users\Terry\source\repos\ICCAD_E\output"
    
    # ICCAD solver 的路徑
    solver_path = r"c:\Users\Terry\source\repos\ICCAD_E\solver.py"
    
    # 確保輸出資料夾存在
    os.makedirs(output_dir, exist_ok=True)
    
    # 搜尋所有 .csv 檔案
    search_pattern = os.path.join(testcase_dir, "*.csv")
    test_files = glob.glob(search_pattern)
    
    if not test_files:
        print(f"在 {testcase_dir} 找不到任何 csv 測試資料！")
        return
        
    print(f"找到 {len(test_files)} 個測試檔案。開始自動化測試...\n")
    print("-" * 60)
    
    for filepath in sorted(test_files):
        # 取得檔案名稱 (e.g. "2026 ICCAD_case.case0.csv")
        filename = os.path.basename(filepath)
        
        # 決定輸出的 .cfg 檔名 (e.g. "2026 ICCAD_case.case0.cfg")
        output_filename = os.path.splitext(filename)[0] + ".cfg"
        output_filepath = os.path.join(output_dir, output_filename)
        
        print(f"正在處理: {filename}")
        print(f"輸出目標: {output_filepath}")
        
        start_time = time.time()
        
        # 執行 solver.py
        # 指令等同於: python solver.py "input.csv" "output.cfg"
        cmd = ["python", solver_path, filepath, output_filepath]
        
        try:
            # 這裡用 subprocess.run 執行並擷取輸出，避免畫面太雜亂
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            elapsed = time.time() - start_time
            
            print(f"[成功] 耗時: {elapsed:.2f} 秒")
            # 如果需要看詳細 log，可以把這行註解打開：
            # print("  Log:", result.stdout.strip())
            
        except subprocess.CalledProcessError as e:
            elapsed = time.time() - start_time
            print(f"[失敗] 耗時: {elapsed:.2f} 秒")
            print(f"  錯誤代碼: {e.returncode}")
            print(f"  錯誤訊息:\n{e.stderr.strip()}")
            print(f"  標準輸出:\n{e.stdout.strip()}")
            
        print("-" * 60)
        
    print("所有測試執行完畢！結果已儲存至:", output_dir)

if __name__ == "__main__":
    main()
