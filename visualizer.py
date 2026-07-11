import os
import sys
import csv
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import argparse

# 解決 matplotlib 中文顯示為方塊的問題
plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei']  # 微軟正黑體
plt.rcParams['axes.unicode_minus'] = False  # 正常顯示負號

def parse_cfg(filepath):
    outline_w, outline_h = 0, 0
    blocks = {}
    channels = {}
    paths = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = [l.strip() for l in f.readlines() if l.strip()]
        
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
                    blocks[name] = {
                        "name": name,
                        "x": float(parts[2]),
                        "y": float(parts[3]),
                        "w": float(parts[4]),
                        "h": float(parts[5]),
                        "type": "UNKNOWN",
                        "base_area": 0.0,
                        "ft_nets": 0
                    }
                idx += 1
            idx += 1
        elif line.startswith("CHANNEL") and "NumChannels" not in line:
            idx += 1
            while idx < len(lines) and lines[idx] != "END":
                parts = lines[idx].split()
                if parts[0] == "CHANNEL" and len(parts) >= 6:
                    name = parts[1]
                    channels[name] = {
                        "name": name,
                        "x": float(parts[2]),
                        "y": float(parts[3]),
                        "w": float(parts[4]),
                        "h": float(parts[5]),
                        "nets": 0
                    }
                idx += 1
            idx += 1
        elif line.startswith("PATH") and "NumRoutingPattern" not in line:
            idx += 1
            while idx < len(lines) and lines[idx] != "END":
                parts = lines[idx].split()
                if parts[0] == "PATH":
                    net_count = int(parts[1])
                    segments = []
                    for i in range(2, len(parts), 2):
                        if i+1 < len(parts):
                            segments.append((parts[i], int(parts[i+1])))
                    paths.append({'nets': net_count, 'segments': segments})
                    
                    # Compute stats
                    visited_nodes = set()
                    for seg in segments:
                        node = seg[0]
                        if node not in visited_nodes:
                            if node in channels:
                                channels[node]["nets"] += net_count
                            elif node in blocks and node != segments[0][0] and node != segments[-1][0]:
                                blocks[node]["ft_nets"] += net_count
                        visited_nodes.add(node)

                idx += 1
            idx += 1
        else:
            idx += 1
            
    return outline_w, outline_h, blocks, channels, paths

def parse_types_from_csv(csv_path, blocks):
    if not os.path.exists(csv_path):
        return
        
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or not row[0].strip(): continue
            first_col = row[0].strip()
            if first_col == "OUTLINE":
                break
            if first_col.startswith("BLK") and len(row) > 5:
                b_type = row[5].strip()
                if first_col in blocks:
                    blocks[first_col]["type"] = b_type
                    if len(row) > 1 and row[1].strip():
                        blocks[first_col]["base_area"] = float(row[1])

def find_overlaps(blocks_list, channels_list):
    overlaps = []
    rects = blocks_list
    for i in range(len(rects)):
        for j in range(i+1, len(rects)):
            b1 = rects[i]
            b2 = rects[j]
            
            x_start = max(b1['x'], b2['x'])
            y_start = max(b1['y'], b2['y'])
            x_end = min(b1['x'] + b1['w'], b2['x'] + b2['w'])
            y_end = min(b1['y'] + b1['h'], b2['y'] + b2['h'])
            
            w_overlap = x_end - x_start
            h_overlap = y_end - y_start
            
            if w_overlap > 0.01 and h_overlap > 0.01:
                overlaps.append({
                    'b1': b1['name'], 'b2': b2['name'],
                    'x': x_start, 'y': y_start,
                    'w': w_overlap, 'h': h_overlap
                })
    return overlaps

def get_boundary_segment(n1, edge1, n2, edge2, blocks, channels):
    obj1 = blocks.get(n1) or channels.get(n1)
    obj2 = blocks.get(n2) or channels.get(n2)
    if not obj1 or not obj2:
        return None
    
    # x_start, y_start, x_end, y_end of overlap
    x_start = max(obj1['x'], obj2['x'])
    y_start = max(obj1['y'], obj2['y'])
    x_end = min(obj1['x'] + obj1['w'], obj2['x'] + obj2['w'])
    y_end = min(obj1['y'] + obj1['h'], obj2['y'] + obj2['h'])
    
    return x_start, y_start, x_end, y_end

def get_guiding_point(n1, edge1, n2, edge2, blocks, channels):
    seg = get_boundary_segment(n1, edge1, n2, edge2, blocks, channels)
    if not seg: return (0, 0)
    x_start, y_start, x_end, y_end = seg
    return (x_start + x_end)/2, (y_start + y_end)/2


def draw_layout(outline_w, outline_h, blocks_dict, channels_dict, paths, overlaps, save_path=None, max_w=None, max_h=None):
    fig, ax = plt.subplots(figsize=(16, 12))
    
    # 實際優化的邊界 (藍色密虛線)
    outline_rect = patches.Rectangle((0, 0), outline_w, outline_h, linewidth=2.5, edgecolor='blue', facecolor='none', linestyle=':', label='Optimized Bounds')
    ax.add_patch(outline_rect)
    
    # 題目規定的最大外圍限制 (紅色粗虛線)
    if max_w and max_h:
        max_rect = patches.Rectangle((0, 0), max_w, max_h, linewidth=2.0, edgecolor='red', facecolor='none', linestyle='--', label='Max Outline Limit')
        ax.add_patch(max_rect)
    
    color_map = {
        'EDGE': 'lightgreen',
        'MACRO': 'pink',
        'SOFT': 'lightblue',
        'UNKNOWN': 'lightyellow'
    }
    
    blocks = list(blocks_dict.values())
    channels = list(channels_dict.values())
    
    for ch in channels:
        rect = patches.Rectangle((ch['x'], ch['y']), ch['w'], ch['h'], linewidth=1, edgecolor='gray', facecolor='whitesmoke', alpha=0.5, linestyle=':')
        ax.add_patch(rect)
        label = f"{ch['name']}\n(Nets: {ch['nets']})" if ch['nets'] > 0 else ch['name']
        ax.text(ch['x'] + ch['w']/2, ch['y'] + ch['h']/2, label, ha='center', va='center', fontsize=6, color='gray')
        
    for b in blocks:
        color = color_map.get(b['type'], color_map['UNKNOWN'])
        rect = patches.Rectangle((b['x'], b['y']), b['w'], b['h'], linewidth=1.5, edgecolor='black', facecolor=color, alpha=0.8)
        ax.add_patch(rect)
        
        label = f"{b['name']}\n({b['type']})"
        if b['type'] == 'SOFT' and b['ft_nets'] > 0 and b['base_area'] > 0:
            curr_area = b['w'] * b['h']
            diff = curr_area - b['base_area']
            pct = (diff / b['base_area']) * 100
            label += f"\nFT Penalty: +{pct:.1f}%"
            
        ax.text(b['x'] + b['w']/2, b['y'] + b['h']/2, label, ha='center', va='center', fontsize=8, color='black', weight='bold')

    total_wl = 0.0
    # Draw Paths
    import matplotlib.cm as cm
    import numpy as np
    
    num_paths = len(paths)
    # 使用 rainbow 或是 tab20 產生豐富色彩
    colors = cm.rainbow(np.linspace(0, 1, num_paths)) if num_paths > 0 else []
    
    for idx, p in enumerate(paths):
        segs = p['segments']
        if len(segs) < 2: continue
        
        color = colors[idx % len(colors)]
        
        # A valid path has pairs of entry/exit. 
        # (Start, exit_edge), (N1, entry_edge), (N1, exit_edge), ..., (End, entry_edge)
        # Paths start/end on block boundaries (pin edges) and only pass through the geometric
        # centers of intermediate nodes (channels and feedthrough blocks).
        guiding_points = []
        m = len(segs) // 2
        if m >= 1:
            boundary_segs = []
            boundaries = []
            for j in range(m):
                n1, e1 = segs[2*j]
                n2, e2 = segs[2*j + 1]
                seg = get_boundary_segment(n1, e1, n2, e2, blocks_dict, channels_dict)
                boundary_segs.append(seg)
                if seg:
                    x_start, y_start, x_end, y_end = seg
                    gp = ((x_start + x_end)/2, (y_start + y_end)/2)
                else:
                    gp = (0, 0)
                boundaries.append(gp)
            
            guiding_info = []
            
            pt_list = list(boundaries[0])
            guiding_points.append(pt_list)
            guiding_info.append({'type': 'boundary', 'idx': 0})
            
            for i in range(1, m):
                node_name = segs[2*i][0]
                obj = blocks_dict.get(node_name) or channels_dict.get(node_name)
                if obj:
                    center = [obj['x'] + obj['w']/2, obj['y'] + obj['h']/2]
                    guiding_points.append(center)
                    guiding_info.append({'type': 'center'})
                
                pt_list = list(boundaries[i])
                guiding_points.append(pt_list)
                guiding_info.append({'type': 'boundary', 'idx': i})
            
            # Coordinate alignment pass to align consecutive vertical/horizontal points
            for k in range(len(guiding_points)):
                if guiding_info[k]['type'] == 'boundary':
                    b_idx = guiding_info[k]['idx']
                    seg = boundary_segs[b_idx]
                    if not seg:
                        continue
                    x_start, y_start, x_end, y_end = seg
                    y_min, y_max = min(y_start, y_end), max(y_start, y_end)
                    x_min, x_max = min(x_start, x_end), max(x_start, x_end)
                    
                    # Check if boundary is vertical
                    if abs(x_start - x_end) < 1e-5:
                        y_prev = guiding_points[k-1][1] if k > 0 else None
                        y_next = guiding_points[k+1][1] if k < len(guiding_points) - 1 else None
                        
                        target_y = None
                        if y_prev is not None and y_min <= y_prev <= y_max:
                            target_y = y_prev
                        elif y_next is not None and y_min <= y_next <= y_max:
                            target_y = y_next
                        elif y_prev is not None:
                            target_y = max(y_min, min(y_max, y_prev))
                        elif y_next is not None:
                            target_y = max(y_min, min(y_max, y_next))
                            
                        if target_y is not None:
                            guiding_points[k][1] = target_y
                            
                    # Check if boundary is horizontal
                    elif abs(y_start - y_end) < 1e-5:
                        x_prev = guiding_points[k-1][0] if k > 0 else None
                        x_next = guiding_points[k+1][0] if k < len(guiding_points) - 1 else None
                        
                        target_x = None
                        if x_prev is not None and x_min <= x_prev <= x_max:
                            target_x = x_prev
                        elif x_next is not None and x_min <= x_next <= x_max:
                            target_x = x_next
                        elif x_prev is not None:
                            target_x = max(x_min, min(x_max, x_prev))
                        elif x_next is not None:
                            target_x = max(x_min, min(x_max, x_next))
                            
                        if target_x is not None:
                            guiding_points[k][0] = target_x
            
        # Draw Manhattan lines between guiding points
        for i in range(len(guiding_points)-1):
            x1, y1 = guiding_points[i]
            x2, y2 = guiding_points[i+1]
            total_wl += abs(x1 - x2) + abs(y1 - y2)
            
            # Manhattan L-shape
            ax.plot([x1, x2], [y1, y1], color=color, alpha=0.8, linewidth=2.0)
            ax.plot([x2, x2], [y1, y2], color=color, alpha=0.8, linewidth=2.0)
            
        # 繪製起點與終點三角形箭頭（按走線方向指）
        def get_arrow_marker(p1, p2):
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            if abs(dx) > abs(dy):
                return '>' if dx > 0 else '<'
            else:
                return '^' if dy > 0 else 'v'
                
        if len(guiding_points) >= 2:
            marker_start = get_arrow_marker(guiding_points[0], guiding_points[1])
            marker_end = get_arrow_marker(guiding_points[-2], guiding_points[-1])
            # 起點三角形 (s=80)
            ax.scatter(guiding_points[0][0], guiding_points[0][1], marker=marker_start, color=color, s=80, edgecolors='black', linewidths=0.5, zorder=6)
            # 終點三角形 (s=200)
            ax.scatter(guiding_points[-1][0], guiding_points[-1][1], marker=marker_end, color=color, s=200, edgecolors='black', linewidths=0.8, zorder=6)
        elif len(guiding_points) == 1:
            ax.scatter(guiding_points[0][0], guiding_points[0][1], marker='^', color=color, s=200, edgecolors='black', linewidths=0.8, zorder=6)

    for ov in overlaps:
        rect = patches.Rectangle((ov['x'], ov['y']), ov['w'], ov['h'], linewidth=2, edgecolor='red', facecolor='red', alpha=0.6, hatch='//')
        ax.add_patch(rect)
        ax.text(ov['x'] + ov['w']/2, ov['y'] + ov['h']/2, "OVERLAP", ha='center', va='center', fontsize=8, color='white', weight='bold', bbox=dict(facecolor='red', alpha=0.7, edgecolor='none', pad=1))
        
    disp_w = max(max_w or 0.0, outline_w)
    disp_h = max(max_h or 0.0, outline_h)
    ax.set_xlim(-disp_w * 0.05, disp_w * 1.05)
    ax.set_ylim(-disp_h * 0.05, disp_h * 1.05)
    ax.set_aspect('equal')
    
    # Global Stats
    outline_area = outline_w * outline_h
    # alpha roughly 0.2 from case0
    cost = outline_area + 0.2 * total_wl
    
    stats_text = (
        f"全域計分板 (Global Stats)\n"
        f"------------------------\n"
        f"Outline Area:   {outline_area:,.2f}\n"
        f"Total WL(HPWL): {total_wl:,.2f}\n"
        f"Current Cost:   {cost:,.2f}"
    )
    
    ax.text(1.02, 0.05, stats_text, transform=ax.transAxes, fontsize=10,
            verticalalignment='bottom', bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

    ax.set_title(f'Floorplan Visualization', fontsize=14)
    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    
    handles = [
        patches.Patch(color='lightgreen', label='EDGE'),
        patches.Patch(color='pink', label='MACRO'),
        patches.Patch(color='lightblue', label='SOFT'),
        patches.Patch(color='whitesmoke', label='CHANNEL'),
        patches.Patch(color='red', label='OVERLAP', hatch='//'),
        plt.Line2D([0], [0], color='blue', alpha=0.6, lw=1.5, label='Routing Path (Manhattan)'),
        patches.Patch(edgecolor='red', facecolor='none', linewidth=2.0, linestyle='--', label='Max Outline Limit'),
        patches.Patch(edgecolor='blue', facecolor='none', linewidth=2.5, linestyle=':', label='Optimized Bounds')
    ]
    ax.legend(handles=handles, loc='upper left', bbox_to_anchor=(1.05, 1))
    
    plt.tight_layout(rect=[0, 0, 0.85, 1]) # Make room for legend on the right
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"圖表已儲存至: {save_path}")
    plt.show()

def parse_max_outline(csv_path):
    max_w, max_h = 0.0, 0.0
    if not os.path.exists(csv_path):
        return None
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        for row in reader:
            if not row: continue
            if row[0].strip() == 'MAX' and len(row) >= 3:
                max_w = float(row[1])
                max_h = float(row[2])
                break
    return max_w, max_h

def main():
    parser = argparse.ArgumentParser(description="Visualize ICCAD Early Floorplanning CFG Output")
    parser.add_argument("cfg_path", help="Path to the .cfg file")
    args = parser.parse_args()
    
    cfg_path = args.cfg_path
    if not os.path.exists(cfg_path):
        print(f"找不到檔案: {cfg_path}")
        sys.exit(1)
        
    outline_w, outline_h, blocks, channels, paths = parse_cfg(cfg_path)
    
    cfg_name = os.path.basename(cfg_path)
    base_name = os.path.splitext(cfg_name)[0]
    for suffix in ["_cpp", "_opt", "_solver"]:
        if base_name.endswith(suffix):
            base_name = base_name[:-len(suffix)]
    csv_name = base_name + ".csv"
    csv_dir = r"c:\Users\Terry\source\repos\ICCAD_E\E_testcase_20260618\testcase - upload - 20260618"
    csv_path = os.path.join(csv_dir, csv_name)
    
    parse_types_from_csv(csv_path, blocks)
    
    max_w, max_h = 0.0, 0.0
    res = parse_max_outline(csv_path)
    if res:
        max_w, max_h = res
        
    overlaps = find_overlaps(list(blocks.values()), list(channels.values()))
        
    save_img_path = os.path.splitext(cfg_path)[0] + "_layout.png"
    draw_layout(outline_w, outline_h, blocks, channels, paths, overlaps, save_img_path, max_w, max_h)

if __name__ == "__main__":
    main()
