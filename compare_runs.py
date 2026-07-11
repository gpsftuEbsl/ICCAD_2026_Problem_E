import os
import glob

def check_cfg_status(filepath):
    if not os.path.exists(filepath):
        return None, None, ["File not found"]
        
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
            errors.append(f"Block {b['name']} exceeds outline")
            
    # 2. Check Overlap
    for i in range(len(blocks)):
        for j in range(i+1, len(blocks)):
            b1 = blocks[i]
            b2 = blocks[j]
            
            x_overlap = max(0, min(b1['x'] + b1['w'], b2['x'] + b2['w']) - max(b1['x'], b2['x']))
            y_overlap = max(0, min(b1['y'] + b1['h'], b2['y'] + b2['h']) - max(b1['y'], b2['y']))
            
            if x_overlap > 0.01 and y_overlap > 0.01:
                errors.append(f"Overlap between {b1['name']} and {b2['name']}")
                
    return outline_w, outline_h, errors

def main():
    prev_dir = r"C:\Users\Terry\source\repos\ICCAD_E\results"
    curr_dir = r"C:\Users\Terry\source\repos\ICCAD_E\output"
    
    cases = ["case0", "case1", "case2", "case3", "case4"]
    
    print("| Case | Previous Width | Previous Height | Previous Area | Previous Status | Current Width | Current Height | Current Area | Current Status | Area Change |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    
    for case in cases:
        # Match files that contain the case name
        prev_file = None
        curr_file = None
        
        # Check files in prev_dir
        for f in glob.glob(os.path.join(prev_dir, f"*{case}*.cfg")):
            prev_file = f
            break
        # Check files in curr_dir
        for f in glob.glob(os.path.join(curr_dir, f"*{case}*.cfg")):
            curr_file = f
            break
            
        prev_w, prev_h, prev_errs = check_cfg_status(prev_file) if prev_file else (None, None, ["No file"])
        curr_w, curr_h, curr_errs = check_cfg_status(curr_file) if curr_file else (None, None, ["No file"])
        
        prev_area_str = "-"
        prev_w_str = "-"
        prev_h_str = "-"
        prev_status = "No File"
        if prev_w is not None:
            prev_w_str = f"{prev_w:.2f}"
            prev_h_str = f"{prev_h:.2f}"
            prev_area_str = f"{prev_w * prev_h:.2f}"
            prev_status = "Pass" if not prev_errs else "Fail"
            
        curr_area_str = "-"
        curr_w_str = "-"
        curr_h_str = "-"
        curr_status = "No File"
        if curr_w is not None:
            curr_w_str = f"{curr_w:.2f}"
            curr_h_str = f"{curr_h:.2f}"
            curr_area_str = f"{curr_w * curr_h:.2f}"
            curr_status = "Pass" if not curr_errs else "Fail"
            
        change_str = "-"
        if prev_w is not None and curr_w is not None:
            prev_area = prev_w * prev_h
            curr_area = curr_w * curr_h
            change = ((curr_area - prev_area) / prev_area) * 100
            change_str = f"{change:+.2f}%"
            
        print(f"| {case} | {prev_w_str} | {prev_h_str} | {prev_area_str} | {prev_status} | {curr_w_str} | {curr_h_str} | {curr_area_str} | {curr_status} | {change_str} |")

if __name__ == "__main__":
    main()
