# -*- coding: utf-8 -*-
import sys
import os
import math
import time
import random
import copy
import heapq
import multiprocessing

# --- 2. 核心資料結構 (Core Data Structures) ---

class Block:
    def __init__(self, name, area, b_type, ft_rates):
        self.name = name
        self.base_area = area
        self.target_area = area  # Used for SA resizing
        self.type = b_type # 'EDGE', 'MACRO', 'SOFT'
        self.ft_conversion_rates = ft_rates
        
        # 幾何狀態
        self.x = 0.0
        self.y = 0.0
        self.width = 0.0
        self.height = 0.0
        
        # 限制條件
        self.aspect_ratio_range = (1.0, 1.0)
        self.fixed_location = "" # e.g., 'TL', 'LT', 'BR', etc.
        
        # FT 動態狀態
        self.ft_nets_count = 0
        
    def get_ft_penalty_area(self, additional_nets):
        """計算 Feedthrough 造成的面積膨脹"""
        if self.type != 'SOFT':
            return float('inf') # 非 SOFT 不可穿越
            
        def calc_area(nets):
            if nets == 0: return self.base_area
            rate = 0.0
            if nets <= 3000: rate = self.ft_conversion_rates[0]
            elif nets <= 6000: rate = self.ft_conversion_rates[1]
            elif nets <= 9000: rate = self.ft_conversion_rates[2]
            else: rate = self.ft_conversion_rates[3]
                
            expansion_length = math.ceil((nets / 25.0) * rate / 2.0)
            orig_side = math.sqrt(self.base_area)
            new_side = orig_side + expansion_length * 2.0
            return round(new_side * new_side, 2)
            
        current_routing_area = calc_area(self.ft_nets_count)
        new_routing_area = calc_area(self.ft_nets_count + additional_nets)
        
        # The block might already be physically expanded from a previous iteration!
        physical_area = self.width * self.height
        effective_current_area = max(physical_area, current_routing_area, self.base_area)
        
        if new_routing_area > effective_current_area:
            return new_routing_area - effective_current_area
        else:
            return 0.0

class Channel:
    def __init__(self, name, x, y, width, height):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        
        # 路由狀態
        self.horizontal_nets_count = 0
        self.vertical_nets_count = 0
        
    def get_routing_penalty(self, additional_nets, direction):
        # 基礎 channel 每 1um 可容納 25 條線
        cap = self.width * 25 if direction == 'V' else self.height * 25
        curr = self.vertical_nets_count if direction == 'V' else self.horizontal_nets_count
        if curr + additional_nets > cap:
            # 推估懲罰面積：需要拓寬的程度
            extra_um = math.ceil(((curr + additional_nets) - cap) / 25.0)
            return extra_um * (self.height if direction == 'V' else self.width)
        return 0

class Connection:
    def __init__(self, src, dst, count):
        self.src_block = src
        self.dst_block = dst
        self.net_count = count

class Path:
    def __init__(self, net_count, route_segments):
        self.net_count = net_count
        self.route_segments = route_segments

class RoutingGraph:
    def __init__(self):
        self.nodes = {} # name -> Block/Channel obj
        self.edges = {} # name -> list of (neighbor_name, overlap_segment)
        
    def add_node(self, name, obj):
        self.nodes[name] = obj
        self.edges[name] = []
        
    def add_edge(self, u, v, overlap):
        self.edges[u].append((v, overlap))
        self.edges[v].append((u, overlap))

# --- 核心引擎 ---

class ICCADSolver:
    def __init__(self):
        self.blocks = {}
        self.outline_width = 0.0
        self.outline_height = 0.0
        self.connections = []
        
        self.channels = []
        self.routing_paths = []
        self.graph = RoutingGraph()
        self.alpha = 0.2  # Default weight
        
        self.start_time = time.time()
        self.TIME_LIMIT = 2 * 3600 - 300 # 2小時限制，預留 5 分鐘輸出

    def parse_input(self, filepath):
        import csv
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = [row for row in reader if any(cell.strip() for cell in row)]
            
        idx = 0
        while idx < len(rows):
            row = rows[idx]
            if not row or not row[0].strip():
                idx += 1
                continue
                
            first_cell = row[0].strip()
            
            # Parse Blocks
            if first_cell.startswith("BLK"):
                name = first_cell
                area = float(row[1])
                width_str = row[2].strip()
                height_str = row[3].strip()
                aspect_str = row[4].strip()
                b_type = row[5].strip()
                location = row[6].strip()
                ft_rates = [float(r.strip('%'))/100.0 for r in row[8:12] if r.strip()]
                
                block = Block(name, area, b_type, ft_rates)
                
                if b_type == "SOFT":
                    aspect_range = aspect_str.split(',')
                    block.aspect_ratio_range = (float(aspect_range[0]), float(aspect_range[1])) if aspect_str else (0.5, 2.0)
                    block.width = math.sqrt(area)
                    block.height = math.sqrt(area)
                elif b_type == "MACRO":
                    block.width = float(width_str)
                    block.height = float(height_str)
                    a_ratio = float(aspect_str) if aspect_str else block.width / block.height
                    block.aspect_ratio_range = (a_ratio, a_ratio)
                elif b_type == "EDGE":
                    block.width = float(width_str)
                    block.height = float(height_str)
                    a_ratio = float(aspect_str) if aspect_str else block.width / block.height
                    block.aspect_ratio_range = (a_ratio, a_ratio)
                    block.fixed_location = location
                    
                self.blocks[name] = block
                idx += 1
                
            elif first_cell == "OUTLINE":
                idx += 1
                next_row = rows[idx]
                if next_row[0].strip() == "MAX":
                    self.outline_width = float(next_row[1])
                    self.outline_height = float(next_row[2])
                else:
                    self.outline_width = float(next_row[0])
                    self.outline_height = float(next_row[1])
                idx += 1
                
            elif "α" in first_cell or "alpha" in first_cell.lower():
                self.alpha = float(row[1])
                idx += 1
                
            elif first_cell == "ON CHIP INTERFACE CONNECTION (1-1) MATRIX":
                idx += 1
                header_row = rows[idx]
                block_names = [col.strip() for col in header_row if col.strip()]
                idx += 1
                while idx < len(rows) and rows[idx][0].strip().startswith("BLK"):
                    r = rows[idx]
                    src = r[0].strip()
                    for i, count_str in enumerate(r[1:1+len(block_names)]):
                        if count_str.strip():
                            nets = int(count_str)
                            if nets > 0:
                                dst = block_names[i]
                                self.connections.append(Connection(src, dst, nets))
                    idx += 1
            else:
                idx += 1

    def eval_sequence_pair(self, pos_seq, neg_seq, padding=0.0):
        """依據 Sequence Pair 計算 x, y 座標，加入選用邊距"""
        n = len(pos_seq)
        block_names = pos_seq
        
        x_coords = {name: 0.0 for name in block_names}
        y_coords = {name: 0.0 for name in block_names}
        
        neg_idx = {name: i for i, name in enumerate(neg_seq)}
        
        # Horizontal (Left to Right)
        for i in range(n):
            b_i = pos_seq[i]
            for j in range(i+1, n):
                b_j = pos_seq[j]
                if neg_idx[b_i] < neg_idx[b_j]: # i 在 j 的左邊
                    x_coords[b_j] = max(x_coords[b_j], x_coords[b_i] + self.blocks[b_i].width + padding)
                    
        # Vertical (Bottom to Top)
        pos_idx_map = {name: i for i, name in enumerate(pos_seq)}
        for i in range(n):
            b_i = neg_seq[i]
            for j in range(i+1, n):
                b_j = neg_seq[j]
                if pos_idx_map[b_i] > pos_idx_map[b_j]: 
                    y_coords[b_j] = max(y_coords[b_j], y_coords[b_i] + self.blocks[b_i].height + padding)
                    
        max_x = max([x_coords[b] + self.blocks[b].width for b in block_names])
        max_y = max([y_coords[b] + self.blocks[b].height for b in block_names])
        
        penalty = 0.0
        
        # Outline Violation Penalty
        if max_x > self.outline_width:
            penalty += (max_x - self.outline_width) * 1000000
        if max_y > self.outline_height:
            penalty += (max_y - self.outline_height) * 1000000
            
        # EDGE block penalty (Guiding gentle force)
        for name, b in self.blocks.items():
            if b.type == 'EDGE' and b.fixed_location:
                cx, cy = x_coords[name], y_coords[name]
                tokens = [t.strip() for t in b.fixed_location.split(',')]
                must_touch_L = all('L' in t for t in tokens)
                must_touch_B = all('B' in t for t in tokens)
                must_touch_R = all('R' in t for t in tokens)
                must_touch_T = all('T' in t for t in tokens)
                
                if must_touch_L and abs(cx) > 0.01: 
                    penalty += abs(cx) * 1000000
                if must_touch_B and abs(cy) > 0.01: 
                    penalty += abs(cy) * 1000000
                if must_touch_R and abs(cx - (max_x - b.width)) > 0.01: 
                    penalty += abs(cx - (max_x - b.width)) * 1000000
                if must_touch_T and abs(cy - (max_y - b.height)) > 0.01: 
                    penalty += abs(cy - (max_y - b.height)) * 1000000
                
        area = max_x * max_y
        return area + penalty, x_coords, y_coords

    def edge_snap(self):
        """將 Edge 區塊強制移動至最邊緣位置，確保無空隙且合法"""
        max_x = max([b.x + b.width for b in self.blocks.values()])
        max_y = max([b.y + b.height for b in self.blocks.values()])
        for name, b in self.blocks.items():
            if b.type == 'EDGE' and b.fixed_location:
                tokens = [t.strip() for t in b.fixed_location.split(',')]
                must_touch_L = all('L' in t for t in tokens)
                must_touch_B = all('B' in t for t in tokens)
                must_touch_R = all('R' in t for t in tokens)
                must_touch_T = all('T' in t for t in tokens)
                
                if must_touch_L:
                    can_slide = True
                    for other_name, other in self.blocks.items():
                        if other_name == name: continue
                        # Check vertical overlap
                        if not (other.y + other.height <= b.y + 0.01 or other.y >= b.y + b.height - 0.01):
                            # Check horizontal overlap with target range [0, b.width]
                            h_overlap = max(0.0, other.x) < min(b.width, other.x + other.width) - 0.01
                            if h_overlap:
                                can_slide = False
                                break
                    if can_slide: b.x = 0.0
                        
                if must_touch_R:
                    target_x = max_x - b.width
                    can_slide = True
                    for other_name, other in self.blocks.items():
                        if other_name == name: continue
                        # Check vertical overlap
                        if not (other.y + other.height <= b.y + 0.01 or other.y >= b.y + b.height - 0.01):
                            # Check horizontal overlap with target range [target_x, max_x]
                            h_overlap = max(target_x, other.x) < min(max_x, other.x + other.width) - 0.01
                            if h_overlap:
                                can_slide = False
                                break
                    if can_slide: b.x = target_x
                        
                if must_touch_B:
                    can_slide = True
                    for other_name, other in self.blocks.items():
                        if other_name == name: continue
                        # Check horizontal overlap
                        if not (other.x + other.width <= b.x + 0.01 or other.x >= b.x + b.width - 0.01):
                            # Check vertical overlap with target range [0, b.height]
                            v_overlap = max(0.0, other.y) < min(b.height, other.y + other.height) - 0.01
                            if v_overlap:
                                can_slide = False
                                break
                    if can_slide: b.y = 0.0
                        
                if must_touch_T:
                    target_y = max_y - b.height
                    can_slide = True
                    for other_name, other in self.blocks.items():
                        if other_name == name: continue
                        # Check horizontal overlap
                        if not (other.x + other.width <= b.x + 0.01 or other.x >= b.x + b.width - 0.01):
                            # Check vertical overlap with target range [target_y, max_y]
                            v_overlap = max(target_y, other.y) < min(max_y, other.y + other.height) - 0.01
                            if v_overlap:
                                can_slide = False
                                break
                    if can_slide: b.y = target_y

    def get_expanded_area(self, b, nets):
        if nets == 0: return b.base_area
        rate = 0.0
        if nets <= 3000: rate = b.ft_conversion_rates[0]
        elif nets <= 6000: rate = b.ft_conversion_rates[1]
        elif nets <= 9000: rate = b.ft_conversion_rates[2]
        else: rate = b.ft_conversion_rates[3]
            
        expansion_length = math.ceil((nets / 25.0) * rate / 2.0)
        orig_side = math.sqrt(b.base_area)
        new_side = orig_side + expansion_length * 2.0
        return round(new_side * new_side, 2)

    def run_single_sa(self):
        """執行單一線程之雙時間尺度模擬退火"""
        tl_blocks, tr_blocks, bl_blocks, br_blocks = [], [], [], []
        l_blocks, r_blocks, t_blocks, b_blocks = [], [], [], []
        core_blocks = []
        
        for name, b in self.blocks.items():
            if b.type == 'EDGE' and b.fixed_location:
                tokens = [t.strip() for t in b.fixed_location.split(',')]
                must_touch_L = all('L' in t for t in tokens)
                must_touch_B = all('B' in t for t in tokens)
                must_touch_R = all('R' in t for t in tokens)
                must_touch_T = all('T' in t for t in tokens)
                
                tl = must_touch_T and must_touch_L
                tr = must_touch_T and must_touch_R
                bl = must_touch_B and must_touch_L
                br = must_touch_B and must_touch_R
                
                t = must_touch_T and not tl and not tr
                b_ = must_touch_B and not bl and not br
                l = must_touch_L and not tl and not bl
                r = must_touch_R and not tr and not br
                
                if tl: tl_blocks.append(name)
                elif tr: tr_blocks.append(name)
                elif bl: bl_blocks.append(name)
                elif br: br_blocks.append(name)
                elif l: l_blocks.append(name)
                elif r: r_blocks.append(name)
                elif t: t_blocks.append(name)
                elif b_: b_blocks.append(name)
                else: core_blocks.append(name)
            else:
                core_blocks.append(name)

        names = list(self.blocks.keys())
        pos_seq = tl_blocks + t_blocks + tr_blocks + l_blocks + core_blocks + r_blocks + bl_blocks + b_blocks + br_blocks
        neg_seq = bl_blocks + b_blocks + br_blocks + l_blocks + core_blocks + r_blocks + tl_blocks + t_blocks + tr_blocks
        
        max_restarts = 3
        for attempt in range(max_restarts):
            T = 10000.0
            best_cost = float('inf')
            best_x = {name: 0.0 for name in names}
            best_y = {name: 0.0 for name in names}
            best_pos, best_neg = pos_seq[:], neg_seq[:]
            best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
            
            cooling_rate = 0.95
            iter_per_T = 1000
            
            update_count = 0
            temp_step = 0
            
            while T > 1.0:
                temp_step += 1
                sa_padding = 12.0 * (T / 2000.0) if T <= 2000.0 else 12.0
                
                # 雙時間尺度：低溫時定時更新 Soft Block 面積與繞線 (Macro step)
                if T <= 2000.0 and temp_step % 5 == 0:
                    for name, b in self.blocks.items():
                        b.width, b.height = best_sizes[name]
                        b.x = best_x[name]
                        b.y = best_y[name]
                        
                    self.channels = []
                    self.routing_paths = []
                    self.graph = RoutingGraph()
                    for b in self.blocks.values():
                        b.ft_nets_count = 0
                        
                    self.extract_channels()
                    self.route_a_star()
                    
                    # 漸進式放大 Soft Block (20%, 40%, 80%, 100%)
                    scale = min(1.0, 0.2 + 0.2 * update_count)
                    update_count += 1
                    
                    for b in self.blocks.values():
                        if b.type == 'SOFT':
                            nets = b.ft_nets_count
                            expanded_area = self.get_expanded_area(b, nets)
                            b.target_area = b.base_area + scale * (expanded_area - b.base_area)
                            
                            aspect_ratio = b.width / b.height if b.height > 0 else 1.0
                            b.height = math.sqrt(b.target_area / aspect_ratio)
                            b.width = b.target_area / b.height
                            
                    best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
                
                # 微觀尺度：快速位置形狀擾動 (Micro step)
                for _ in range(iter_per_T):
                    new_pos, new_neg = pos_seq[:], neg_seq[:]
                    
                    # 低溫擾動比例調整 (降低序列交換，提高旋轉與長寬比微調的機率)
                    if T <= 2000.0:
                        r = random.random()
                        if r < 0.20:
                            op = random.choice([1, 2, 3])
                        elif r < 0.60:
                            op = 4
                        else:
                            op = 5
                    else:
                        op = random.choice([1, 2, 3, 4, 5])
                    
                    undo_b = None
                    undo_w, undo_h = 0.0, 0.0
                    
                    if op == 1:
                        i, j = random.sample(range(len(names)), 2)
                        new_pos[i], new_pos[j] = new_pos[j], new_pos[i]
                    elif op == 2:
                        i, j = random.sample(range(len(names)), 2)
                        new_neg[i], new_neg[j] = new_neg[j], new_neg[i]
                    elif op == 3:
                        i, j = random.sample(range(len(names)), 2)
                        new_pos[i], new_pos[j] = new_pos[j], new_pos[i]
                        new_neg[i], new_neg[j] = new_neg[j], new_neg[i]
                    elif op == 4:
                        b_name = random.choice(names)
                        b = self.blocks[b_name]
                        if b.type in ['MACRO', 'SOFT']:
                            undo_b = b
                            undo_w, undo_h = b.width, b.height
                            b.width, b.height = b.height, b.width
                    elif op == 5:
                        b_name = random.choice(names)
                        b = self.blocks[b_name]
                        if b.type == 'SOFT':
                            undo_b = b
                            undo_w, undo_h = b.width, b.height
                            new_aspect = random.uniform(b.aspect_ratio_range[0], b.aspect_ratio_range[1])
                            b.height = math.sqrt(b.target_area / new_aspect)
                            b.width = b.target_area / b.height
                            
                    # 序列對計算與 HPWL 線長估算
                    cost, x_c, y_c = self.eval_sequence_pair(new_pos, new_neg, sa_padding)
                    
                    hpwl = 0.0
                    for conn in self.connections:
                        src_name = conn.src_block
                        dst_name = conn.dst_block
                        cx1 = x_c[src_name] + self.blocks[src_name].width / 2.0
                        cy1 = y_c[src_name] + self.blocks[src_name].height / 2.0
                        cx2 = x_c[dst_name] + self.blocks[dst_name].width / 2.0
                        cy2 = y_c[dst_name] + self.blocks[dst_name].height / 2.0
                        hpwl += (abs(cx1 - cx2) + abs(cy1 - cy2)) * conn.net_count
                        
                    total_cost = cost + self.alpha * hpwl
                    delta = total_cost - best_cost
                    
                    if delta < 0 or random.random() < math.exp(-delta / T):
                        pos_seq, neg_seq = new_pos, new_neg
                        if total_cost < best_cost:
                            best_cost = total_cost
                            best_x, best_y = x_c, y_c
                            best_pos, best_neg = pos_seq[:], neg_seq[:]
                            best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
                    else:
                        if undo_b:
                            undo_b.width, undo_b.height = undo_w, undo_h
                            
                T *= cooling_rate
            
            # 檢查結果是否合法，若合法則提前結束加熱重試
            max_x = max([best_x[name] + best_sizes[name][0] for name in names])
            max_y = max([best_y[name] + best_sizes[name][1] for name in names])
            is_valid = (max_x <= self.outline_width + 0.01 and max_y <= self.outline_height + 0.01)
            for name, b in self.blocks.items():
                if b.type == 'EDGE' and b.fixed_location:
                    tokens = [t.strip() for t in b.fixed_location.split(',')]
                    must_touch_L = all('L' in t for t in tokens)
                    must_touch_B = all('B' in t for t in tokens)
                    must_touch_R = all('R' in t for t in tokens)
                    must_touch_T = all('T' in t for t in tokens)
                    if must_touch_L and abs(best_x[name]) > 0.01: is_valid = False
                    if must_touch_B and abs(best_y[name]) > 0.01: is_valid = False
                    if must_touch_R and abs(best_x[name] - (max_x - best_sizes[name][0])) > 0.01: is_valid = False
                    if must_touch_T and abs(best_y[name] - (max_y - best_sizes[name][1])) > 0.01: is_valid = False
            
            if is_valid:
                break
            else:
                # 稍微打亂以利重新加熱搜尋
                random.shuffle(pos_seq)
                random.shuffle(neg_seq)
            
        # 後處理：壓縮與邊緣貼齊 (EDGE-snap)
        for name, b in self.blocks.items():
            b.width, b.height = best_sizes[name]
            
        # 2. 以緊密座標佈局，先跑一次通道提取與 A* 繞線取得真實的最終 Feedthrough 數量
        _, compact_x, compact_y = self.eval_sequence_pair(best_pos, best_neg, padding=0.0)
        for name, b in self.blocks.items():
            b.x = compact_x[name]
            b.y = compact_y[name]
            
        self.channels = []
        self.routing_paths = []
        self.graph = RoutingGraph()
        for b in self.blocks.values():
            b.ft_nets_count = 0
        self.extract_channels()
        self.route_a_star()
        
        # 3. 根據最終繞線的 Feedthrough 實際數量，將 Soft Block 進行物理放大！
        for b in self.blocks.values():
            if b.type == 'SOFT':
                nets = b.ft_nets_count
                if nets > 0:
                    final_area = self.get_expanded_area(b, nets)
                    aspect_ratio = b.width / b.height if b.height > 0 else 1.0
                    b.height = math.sqrt(final_area / aspect_ratio)
                    b.width = final_area / b.height
                    
        # 更新最佳尺寸字典
        best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
        
        # 4. 用最終放大後的尺寸重新進行緊密 Sequence Pair 座標計算，確保 100% 無重疊
        _, compact_x, compact_y = self.eval_sequence_pair(best_pos, best_neg, padding=0.0)
        for name, b in self.blocks.items():
            b.x = compact_x[name]
            b.y = compact_y[name]
            
        # 5. 執行動態貼邊
        self.edge_snap()
        
        # 6. 重新跑最後一次佈線，使輸出路徑與貼邊後的座標完全一致
        self.channels = []
        self.routing_paths = []
        self.graph = RoutingGraph()
        for b in self.blocks.values():
            b.ft_nets_count = 0
        self.extract_channels()
        self.route_a_star()
        
        best_x_snapped = {name: b.x for name, b in self.blocks.items()}
        best_y_snapped = {name: b.y for name, b in self.blocks.items()}
        
        max_x = max([b.x + b.width for b in self.blocks.values()])
        max_y = max([b.y + b.height for b in self.blocks.values()])
        final_area = max_x * max_y
        
        return best_pos, best_neg, best_sizes, final_area, best_x_snapped, best_y_snapped, self.channels, self.routing_paths

    def extract_channels(self):
        max_x = max([b.x + b.width for b in self.blocks.values()]) if self.blocks else self.outline_width
        max_y = max([b.y + b.height for b in self.blocks.values()]) if self.blocks else self.outline_height
        
        x_coords = set([0.0, max_x])
        for b in self.blocks.values():
            x_coords.add(b.x)
            x_coords.add(b.x + b.width)
        x_coords = sorted(list(x_coords))
        
        channel_id = 1
        for i in range(len(x_coords)-1):
            x1, x2 = x_coords[i], x_coords[i+1]
            if x2 - x1 < 0.01: continue
            
            y_intervals = []
            for b in self.blocks.values():
                if b.x <= x1 + 0.01 and (b.x + b.width) >= x2 - 0.01:
                    y_intervals.append((b.y, b.y + b.height))
            y_intervals.sort()
            
            curr_y = 0.0
            for y_start, y_end in y_intervals:
                if y_start > curr_y + 0.01:
                    self.channels.append(Channel(f"CH{channel_id}", x1, curr_y, x2-x1, y_start-curr_y))
                    channel_id += 1
                curr_y = max(curr_y, y_end)
            if curr_y < max_y - 0.01:
                self.channels.append(Channel(f"CH{channel_id}", x1, curr_y, x2-x1, max_y-curr_y))
                channel_id += 1
                
        # Build Graph
        for name, b in self.blocks.items():
            self.graph.add_node(name, b)
        for ch in self.channels:
            self.graph.add_node(ch.name, ch)
            
        all_rects = list(self.blocks.values()) + self.channels
        for i in range(len(all_rects)):
            for j in range(i+1, len(all_rects)):
                r1, r2 = all_rects[i], all_rects[j]
                x_overlap = max(0, min(r1.x + r1.width, r2.x + r2.width) - max(r1.x, r2.x))
                y_overlap = max(0, min(r1.y + r1.height, r2.y + r2.height) - max(r1.y, r2.y))
                
                if x_overlap > 0.01 and abs((r1.y+r1.height) - r2.y) < 0.01:
                    self.graph.add_edge(r1.name, r2.name, "H_EDGE")
                elif x_overlap > 0.01 and abs(r1.y - (r2.y+r2.height)) < 0.01:
                    self.graph.add_edge(r1.name, r2.name, "H_EDGE")
                elif y_overlap > 0.01 and abs((r1.x+r1.width) - r2.x) < 0.01:
                    self.graph.add_edge(r1.name, r2.name, "V_EDGE")
                elif y_overlap > 0.01 and abs(r1.x - (r2.x+r2.width)) < 0.01:
                    self.graph.add_edge(r1.name, r2.name, "V_EDGE")

    # --- 模組 C：動態全域繞線 ---
    def route_a_star(self):
        self.connections.sort(key=lambda c: c.net_count, reverse=True)
        
        for conn in self.connections:
            src = conn.src_block
            dst = conn.dst_block
            nets = conn.net_count
            
            queue = []
            heapq.heappush(queue, (0.0, src, [src]))
            visited = set()
            found_path = []
            
            while queue:
                cost, current, path = heapq.heappop(queue)
                if current == dst:
                    found_path = path
                    break
                    
                if current in visited: continue
                visited.add(current)
                
                for neighbor, edge_type in self.graph.edges[current]:
                    if neighbor in visited or neighbor in path:
                        continue
                        
                    n_obj = self.graph.nodes[neighbor]
                    step_cost = 0.0
                    
                    if neighbor == dst:
                        curr_obj = self.graph.nodes[current]
                        dst_obj = self.graph.nodes[dst]
                        cx1, cy1 = curr_obj.x + curr_obj.width/2, curr_obj.y + curr_obj.height/2
                        cx2, cy2 = dst_obj.x + dst_obj.width/2, dst_obj.y + dst_obj.height/2
                        dist = abs(cx1 - cx2) + abs(cy1 - cy2)
                        step_cost = dist
                    elif isinstance(n_obj, Block):
                        if n_obj.type in ['MACRO', 'EDGE']:
                            continue
                        elif n_obj.type == 'SOFT':
                            area_penalty = n_obj.get_ft_penalty_area(nets)
                            curr_obj = self.graph.nodes[current]
                            cx1, cy1 = curr_obj.x + curr_obj.width/2, curr_obj.y + curr_obj.height/2
                            cx2, cy2 = n_obj.x + n_obj.width/2, n_obj.y + n_obj.height/2
                            dist = abs(cx1 - cx2) + abs(cy1 - cy2)
                            step_cost = area_penalty + dist
                    elif isinstance(n_obj, Channel):
                        curr_obj = self.graph.nodes[current]
                        cx1, cy1 = curr_obj.x + curr_obj.width/2, curr_obj.y + curr_obj.height/2
                        cx2, cy2 = n_obj.x + n_obj.width/2, n_obj.y + n_obj.height/2
                        dist = abs(cx1 - cx2) + abs(cy1 - cy2)
                        dir_char = 'V' if edge_type == 'H_EDGE' else 'H'
                        step_cost = dist + n_obj.get_routing_penalty(nets, dir_char)
                        
                    src_obj, dst_obj = self.graph.nodes[current], self.graph.nodes[dst]
                    h = abs(src_obj.x - dst_obj.x) + abs(src_obj.y - dst_obj.y)
                    
                    heapq.heappush(queue, (cost + step_cost + h*0.01, neighbor, path + [neighbor]))
            
            if found_path:
                def get_edge_idx(u_name, v_name):
                    u = self.graph.nodes[u_name]
                    v = self.graph.nodes[v_name]
                    if abs((u.x + u.width) - v.x) < 0.01: return 3
                    if abs((v.x + v.width) - u.x) < 0.01: return 1
                    if abs((u.y + u.height) - v.y) < 0.01: return 2
                    if abs((v.y + v.height) - u.y) < 0.01: return 4
                    return 1
                    
                segments = []
                for i in range(len(found_path) - 1):
                    curr = found_path[i]
                    nxt = found_path[i+1]
                    exit_edge = get_edge_idx(curr, nxt)
                    entry_edge = get_edge_idx(nxt, curr)
                    
                    segments.append((curr, exit_edge))
                    segments.append((nxt, entry_edge))
                    
                self.routing_paths.append(Path(nets, segments))
                
                for i in range(len(found_path)):
                    node = found_path[i]
                    n_obj = self.graph.nodes[node]
                    if isinstance(n_obj, Block) and node != src and node != dst:
                        n_obj.ft_nets_count += nets
                    elif isinstance(n_obj, Channel):
                        n_obj.horizontal_nets_count += nets

    def solve(self, filepath):
        """主入口：啟動多進程 (8個獨立進程) 平行模擬退火探索"""
        print(f"Starting Multi-process Parallel Simulated Annealing (8 Workers) on {filepath}...")
        
        # 啟動並行進程池 (相容 Python 3.6)
        pool = multiprocessing.Pool(processes=8)
        
        results = []
        # 給予 8 個獨立隨機子進程不同的隨機種子
        for i in range(8):
            seed = random.randint(1, 1000000)
            results.append(pool.apply_async(sa_worker, args=(filepath, seed)))
            
        pool.close()
        pool.join()
        
        # 挑選出 8 個進程中表現最佳（面積最小且無邊界違規）的擺放佈局
        best_res = None
        min_cost = float('inf')
        
        for r in results:
            res = r.get()
            best_pos, best_neg, best_sizes, final_area, best_x_snapped, best_y_snapped, channels, routing_paths = res
            
            # 計算是否違反 Outline
            outline_violation = 0.0
            for name, (w, h) in best_sizes.items():
                cx = best_x_snapped[name]
                cy = best_y_snapped[name]
                if cx < -0.01 or cy < -0.01 or (cx + w) > self.outline_width + 0.01 or (cy + h) > self.outline_height + 0.01:
                    outline_violation += 10000000
                    
            cost_key = final_area + outline_violation
            if cost_key < min_cost:
                min_cost = cost_key
                best_res = res
                
        # 應用最佳結果
        best_pos, best_neg, best_sizes, final_area, best_x_snapped, best_y_snapped, channels, routing_paths = best_res
        
        for name, b in self.blocks.items():
            b.width, b.height = best_sizes[name]
            b.x = best_x_snapped[name]
            b.y = best_y_snapped[name]
            
        self.channels = channels
        self.routing_paths = routing_paths
        
        print(f"Multi-process optimization done. Best Snapped Area: {final_area}")

    # --- 輸出模組 ---
    def write_output(self, filepath):
        print(f"Writing output to {filepath}...")
        max_x = max([b.x + b.width for b in self.blocks.values()]) if self.blocks else self.outline_width
        max_y = max([b.y + b.height for b in self.blocks.values()]) if self.blocks else self.outline_height
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"OUTLINE {max_x:.4f} {max_y:.4f}\n")
            f.write("END\n\n")
            
            f.write("BLOCK\n")
            for name, b in self.blocks.items():
                f.write(f"BLOCK {name} {b.x:.4f} {b.y:.4f} {b.width:.4f} {b.height:.4f}\n")
            f.write("END\n\n")
            
            f.write("CHANNEL\n")
            f.write(f"NumChannels {len(self.channels)}\n")
            for ch in self.channels:
                f.write(f"CHANNEL {ch.name} {ch.x:.4f} {ch.y:.4f} {ch.width:.4f} {ch.height:.4f}\n")
            f.write("END\n\n")
            
            f.write("PATH\n")
            f.write(f"NumRoutingPattern {len(self.routing_paths)}\n")
            for p in self.routing_paths:
                path_str = f"PATH {p.net_count}"
                for rect, edge in p.route_segments:
                    path_str += f" {rect} {edge}"
                f.write(f"{path_str}\n")
            f.write("END\n")

# --- 模組外部平行 Worker 函式 (必備，解決 Windows 及 Python 3.6 的序列化要求) ---
def sa_worker(filepath, seed):
    random.seed(seed)
    solver = ICCADSolver()
    solver.parse_input(filepath)
    return solver.run_single_sa()

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python solver.py <input.csv> <output.cfg>")
        sys.exit(1)
        
    solver = ICCADSolver()
    solver.parse_input(sys.argv[1])
    solver.solve(sys.argv[1])
    solver.write_output(sys.argv[2])
