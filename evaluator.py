import os
import glob
import sys

def check_cfg(filepath):
    print(f"\n驗證檔案: {os.path.basename(filepath)}")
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
            
    errors = 0
    # 1. Check Outline
    for b in blocks:
        if b['x'] < 0 or b['y'] < 0 or (b['x'] + b['w']) > outline_w + 0.01 or (b['y'] + b['h']) > outline_h + 0.01:
            print(f"  [錯誤] 區塊 {b['name']} 超出 Outline 範圍！")
            errors += 1
            
    # 2. Check Overlap
    for i in range(len(blocks)):
        for j in range(i+1, len(blocks)):
            b1 = blocks[i]
            b2 = blocks[j]
            
            x_overlap = max(0, min(b1['x'] + b1['w'], b2['x'] + b2['w']) - max(b1['x'], b2['x']))
            y_overlap = max(0, min(b1['y'] + b1['h'], b2['y'] + b2['h']) - max(b1['y'], b2['y']))
            
            if x_overlap > 0.01 and y_overlap > 0.01:
                print(f"  [錯誤] 區塊重疊: {b1['name']} 與 {b2['name']} 重疊面積 = {x_overlap * y_overlap:.2f}")
                errors += 1
                
    if errors == 0:
        print("  [Pass] 沒有發現幾何重疊或超出範圍！")
    else:
        print(f"  [Fail] 共發現 {errors} 個錯誤！")

def main():
    output_dir = r"c:\Users\Terry\source\repos\ICCAD_E\output"
    files = glob.glob(os.path.join(output_dir, "*.cfg"))
    if not files:
        print("沒有找到 .cfg 檔案")
        return
        
    for f in sorted(files):
        check_cfg(f)

if __name__ == "__main__":
    main()
