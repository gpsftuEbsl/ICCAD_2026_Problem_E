import os
import glob
import subprocess
import time

def check_cfg_status(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = [l.strip() for l in f.readlines() if l.strip()]
        
    outline_w, outline_h = 0, 0
    blocks = []
    
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if line.startswith("OUTLINE"):
            parts = line.split()
            if len(parts) >= 3:
                outline_w = float(parts[1])
                outline_h = float(parts[2])
            idx += 1
        elif line.startswith("BLOCK"):
            idx += 1
            while idx < len(lines) and lines[idx] != "END":
                parts = lines[idx].split()
                if parts[0] == "BLOCK" and len(parts) >= 6:
                    name = parts[1]
                    x = float(parts[2])
                    y = float(parts[3])
                    w = float(parts[4])
                    h = float(parts[5])
                    blocks.append({"name": name, "x": x, "y": y, "w": w, "h": h})
                idx += 1
            idx += 1
        else:
            idx += 1
            
    errors = []
    # 1. Check Outline
    for b in blocks:
        if b['x'] < 0 or b['y'] < 0 or (b['x'] + b['w']) > outline_w + 0.01 or (b['y'] + b['h']) > outline_h + 0.01:
            errors.append(f"Block {b['name']} exceeds outline (x={b['x']}, y={b['y']}, w={b['w']}, h={b['h']}, outline_w={outline_w}, outline_h={outline_h})")
            
    # 2. Check Overlap
    for i in range(len(blocks)):
        for j in range(i+1, len(blocks)):
            b1 = blocks[i]
            b2 = blocks[j]
            
            x_overlap = max(0, min(b1['x'] + b1['w'], b2['x'] + b2['w']) - max(b1['x'], b2['x']))
            y_overlap = max(0, min(b1['y'] + b1['h'], b2['y'] + b2['h']) - max(b1['y'], b2['y']))
            
            if x_overlap > 0.01 and y_overlap > 0.01:
                errors.append(f"Overlap between {b1['name']} and {b2['name']}: area={x_overlap * y_overlap:.2f}")
                
    return outline_w, outline_h, errors

def main():
    testcase_dir = r"C:\Users\Terry\source\repos\ICCAD_E\E_testcase_20260618\testcase - upload - 20260618"
    output_dir = r"C:\Users\Terry\source\repos\ICCAD_E\output"
    solver_exe = r"C:\Users\Terry\source\repos\ICCAD_E\cpp\solver.exe"
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Remove existing .cfg files to avoid stale results
    for f in glob.glob(os.path.join(output_dir, "*.cfg")):
        try:
            os.remove(f)
        except Exception:
            pass
            
    # Find all CSV files
    test_files = sorted(glob.glob(os.path.join(testcase_dir, "*.csv")))
    
    print(f"{'Testcase':<30} | {'Outline Width':<15} | {'Outline Height':<15} | {'Area':<18} | {'Time (s)':<10} | {'Status':<10}")
    print("-" * 110)
    
    for filepath in test_files:
        filename = os.path.basename(filepath)
        output_filename = os.path.splitext(filename)[0] + ".cfg"
        output_filepath = os.path.join(output_dir, output_filename)
        
        start_time = time.time()
        cmd = [solver_exe, filepath, output_filepath]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            elapsed = time.time() - start_time
            
            # Parse output CFG
            if os.path.exists(output_filepath):
                w, h, errors = check_cfg_status(output_filepath)
                area = w * h
                status = "Pass" if not errors else f"Fail ({len(errors)} errs)"
                print(f"{filename:<30} | {w:<15.2f} | {h:<15.2f} | {area:<18.2f} | {elapsed:<10.2f} | {status:<10}")
                if errors:
                    for err in errors:
                        print(f"  -> {err}")
            else:
                print(f"{filename:<30} | {'-':<15} | {'-':<15} | {'-':<18} | {elapsed:<10.2f} | {'No CFG output':<10}")
                
        except subprocess.CalledProcessError as e:
            elapsed = time.time() - start_time
            print(f"{filename:<30} | {'-':<15} | {'-':<15} | {'-':<18} | {elapsed:<10.2f} | {'Execution Fail':<10}")
            print(f"  Error message: {e.stderr.strip()}")

if __name__ == "__main__":
    main()
