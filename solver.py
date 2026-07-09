import sys
import os
import math
import time
import random
import copy
import heapq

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
            new_side = orig_side + expansion_length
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
        self.alpha = 0.2  # Default alpha
        
        self.channels = []
        self.routing_paths = []
        self.graph = RoutingGraph()
        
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
            
            # Parse Blocks (Assumes block names start with 'BLK')
            if first_cell.startswith("BLK"):
                name = first_cell
                area = float(row[1])
                width_str = row[2].strip()
                height_str = row[3].strip()
                aspect_str = row[4].strip()
                b_type = row[5].strip()
                location = row[6].strip()
                # row[7] is PORT EDGE
                # row[8:] are FT CONVERSION rates
                ft_rates = [float(r.strip('%'))/100.0 for r in row[8:12] if r.strip()]
                
                block = Block(name, area, b_type, ft_rates)
                
                if b_type == "SOFT":
                    aspect_range = aspect_str.split(',')
                    block.aspect_ratio_range = (float(aspect_range[0]), float(aspect_range[1])) if aspect_str else (1.0, 1.0)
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
            elif "α" in first_cell or "alpha" in first_cell.lower():
                val_str = row[1].strip() if len(row) > 1 else ""
                if val_str:
                    self.alpha = float(val_str)
                idx += 1
            else:
                idx += 1
            
    # --- 模組 A：拓撲佈局與模擬退火 ---
    def eval_sequence_pair(self, pos_seq, neg_seq):
        """依據 Sequence Pair 計算 x, y 座標，回傳總面積與邊界懲罰"""
        n = len(pos_seq)
        block_names = pos_seq
        
        x_coords = {name: 0.0 for name in block_names}
        y_coords = {name: 0.0 for name in block_names}
        
        # Absolute Pinning for EDGE blocks
        # No hardcoded initialization! We rely purely on the V-shaped penalty gradient
        # to gently guide the blocks to their exact boundary positions without creating cliffs.

        neg_idx = {name: i for i, name in enumerate(neg_seq)}
        
        # Horizontal (Left to Right)
        for i in range(n):
            b_i = pos_seq[i]
            for j in range(i+1, n):
                b_j = pos_seq[j]
                if neg_idx[b_i] < neg_idx[b_j]: # i 在 j 的左邊
                    x_coords[b_j] = max(x_coords[b_j], x_coords[b_i] + self.blocks[b_i].width)
                    
        # Vertical (Bottom to Top)
        pos_idx_map = {name: i for i, name in enumerate(pos_seq)}
        for i in range(n):
            b_i = neg_seq[i]
            for j in range(i+1, n):
                b_j = neg_seq[j]
                if pos_idx_map[b_i] > pos_idx_map[b_j]: 
                    y_coords[b_j] = max(y_coords[b_j], y_coords[b_i] + self.blocks[b_i].height)
                    
        max_x = max([x_coords[b] + self.blocks[b].width for b in block_names])
        max_y = max([y_coords[b] + self.blocks[b].height for b in block_names])
        
        penalty = 0.0
        
        # Outline Violation Penalty (Must equal EDGE penalty to prevent loopholes)
        if max_x > self.outline_width:
            penalty += (max_x - self.outline_width) * 1000000
        if max_y > self.outline_height:
            penalty += (max_y - self.outline_height) * 1000000
            
        # EDGE block penalty
        for name, b in self.blocks.items():
            if b.type == 'EDGE' and b.fixed_location:
                cx, cy = x_coords[name], y_coords[name]
                tokens = [t.strip() for t in b.fixed_location.split(',')]
                
                min_block_penalty = float('inf')
                for token in tokens:
                    token_penalty = 0.0
                    if token in ['TL', 'TM', 'TR']:
                        token_penalty += abs(cy - (self.outline_height - b.height))
                    elif token in ['BL', 'BM', 'BR']:
                        token_penalty += abs(cy)
                    elif token in ['LT', 'LM', 'LB']:
                        token_penalty += abs(cx)
                    elif token in ['RT', 'RM', 'RB']:
                        token_penalty += abs(cx - (self.outline_width - b.width))
                    
                    if token_penalty < min_block_penalty:
                        min_block_penalty = token_penalty
                
                penalty += min_block_penalty * 1000000
                
        # Wirelength estimation using block centers
        wl_est = 0.0
        for conn in self.connections:
            src, dst, nets = conn.src_block, conn.dst_block, conn.net_count
            scx = x_coords[src] + self.blocks[src].width / 2.0
            scy = y_coords[src] + self.blocks[src].height / 2.0
            dcx = x_coords[dst] + self.blocks[dst].width / 2.0
            dcy = y_coords[dst] + self.blocks[dst].height / 2.0
            wl_est += (abs(scx - dcx) + abs(scy - dcy)) * nets
                
        area = max_x * max_y
        return area + self.alpha * wl_est + penalty, x_coords, y_coords
        
    def floorplanning_sa(self, init_pos=None, init_neg=None, warm_start=False):
        print("[Module A] Starting Simulated Annealing for Floorplanning...")
        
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
        if warm_start and init_pos is not None and init_neg is not None:
            pos_seq = list(init_pos)
            neg_seq = list(init_neg)
            T = 500.0
        else:
            pos_seq = tl_blocks + t_blocks + tr_blocks + l_blocks + core_blocks + r_blocks + bl_blocks + b_blocks + br_blocks
            neg_seq = bl_blocks + b_blocks + br_blocks + l_blocks + core_blocks + r_blocks + tl_blocks + t_blocks + tr_blocks
            T = 10000.0
        
        best_cost, best_x, best_y = self.eval_sequence_pair(pos_seq, neg_seq)
        best_pos, best_neg = pos_seq[:], neg_seq[:]
        best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
        
        cooling_rate = 0.98
        iter_per_T = 3000
        
        while T > 1.0:
            if time.time() - self.start_time > self.TIME_LIMIT:
                print("Time limit approaching! Terminating SA.")
                break
                
            for _ in range(iter_per_T):
                new_pos, new_neg = pos_seq[:], neg_seq[:]
                op = random.choice([1, 2, 3, 4, 5])
                
                undo_b = None
                undo_w, undo_h = 0, 0
                
                if op == 1: # Swap pos
                    i, j = random.sample(range(len(names)), 2)
                    new_pos[i], new_pos[j] = new_pos[j], new_pos[i]
                elif op == 2: # Swap neg
                    i, j = random.sample(range(len(names)), 2)
                    new_neg[i], new_neg[j] = new_neg[j], new_neg[i]
                elif op == 3: # Swap both
                    i, j = random.sample(range(len(names)), 2)
                    new_pos[i], new_pos[j] = new_pos[j], new_pos[i]
                    new_neg[i], new_neg[j] = new_neg[j], new_neg[i]
                elif op == 4: # Rotate MACRO or SOFT
                    b_name = random.choice(names)
                    b = self.blocks[b_name]
                    if b.type in ['MACRO', 'SOFT']:
                        undo_b = b
                        undo_w, undo_h = b.width, b.height
                        b.width, b.height = b.height, b.width
                elif op == 5: # Resize SOFT
                    b_name = random.choice(names)
                    b = self.blocks[b_name]
                    if b.type == 'SOFT':
                        undo_b = b
                        undo_w, undo_h = b.width, b.height
                        new_aspect = random.uniform(b.aspect_ratio_range[0], b.aspect_ratio_range[1])
                        b.height = math.sqrt(b.target_area / new_aspect)
                        b.width = b.target_area / b.height
                        
                cost, x_c, y_c = self.eval_sequence_pair(new_pos, new_neg)
                delta = cost - best_cost
                
                if delta < 0 or random.random() < math.exp(-delta / T):
                    pos_seq, neg_seq = new_pos, new_neg
                    if cost < best_cost:
                        best_cost = cost
                        best_x, best_y = x_c, y_c
                        self.best_pos, self.best_neg = pos_seq[:], neg_seq[:]
                        best_sizes = {name: (b.width, b.height) for name, b in self.blocks.items()}
                else:
                    # Undo
                    if undo_b:
                        undo_b.width, undo_b.height = undo_w, undo_h
            T *= cooling_rate
            
        # Apply Best
        for name, b in self.blocks.items():
            b.width, b.height = best_sizes[name]
        self.eval_sequence_pair(self.best_pos, self.best_neg)
        for name, b in self.blocks.items():
            b.x = best_x[name]
            b.y = best_y[name]
        print(f"Floorplanning done. Best Cost: {best_cost}")

    # --- 模組 B：通道提取與圖論建構 ---
    def extract_channels(self):
        print("[Module B] Channel Extraction...")
        x_coords = set([0.0, self.outline_width])
        for b in self.blocks.values():
            x_coords.add(b.x)
            x_coords.add(b.x + b.width)
        x_coords = sorted(list(x_coords))
        
        channel_id = 1
        for i in range(len(x_coords)-1):
            x1, x2 = x_coords[i], x_coords[i+1]
            if x2 - x1 < 0.01: continue
            
            # Find vertical empty spaces in this strip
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
            if curr_y < self.outline_height - 0.01:
                self.channels.append(Channel(f"CH{channel_id}", x1, curr_y, x2-x1, self.outline_height-curr_y))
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
                # Check Overlap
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
        print("[Module C] Dynamic Global Routing...")
        # Sort by net count descending
        self.connections.sort(key=lambda c: c.net_count, reverse=True)
        
        for conn in self.connections:
            src = conn.src_block
            dst = conn.dst_block
            nets = conn.net_count
            
            # A* Search
            queue = []
            heapq.heappush(queue, (0.0, 0.0, src, [src]))
            visited = set()
            found_path = []
            
            while queue:
                f, g, current, path = heapq.heappop(queue)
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
                        step_cost = dist * self.alpha # Arrived
                    elif isinstance(n_obj, Block):
                        if n_obj.type in ['MACRO', 'EDGE']:
                            continue # INF cost, skip
                        elif n_obj.type == 'SOFT':
                            area_penalty = n_obj.get_ft_penalty_area(nets)
                            curr_obj = self.graph.nodes[current]
                            cx1, cy1 = curr_obj.x + curr_obj.width/2, curr_obj.y + curr_obj.height/2
                            cx2, cy2 = n_obj.x + n_obj.width/2, n_obj.y + n_obj.height/2
                            dist = abs(cx1 - cx2) + abs(cy1 - cy2)
                            step_cost = area_penalty + dist * self.alpha
                    elif isinstance(n_obj, Channel):
                        curr_obj = self.graph.nodes[current]
                        cx1, cy1 = curr_obj.x + curr_obj.width/2, curr_obj.y + curr_obj.height/2
                        cx2, cy2 = n_obj.x + n_obj.width/2, n_obj.y + n_obj.height/2
                        dist = abs(cx1 - cx2) + abs(cy1 - cy2)
                        dir_char = 'V' if edge_type == 'H_EDGE' else 'H'
                        step_cost = dist * self.alpha + n_obj.get_routing_penalty(nets, dir_char)
                        
                    # HPWL Heuristic
                    dst_obj = self.graph.nodes[dst]
                    n_cx = n_obj.x + n_obj.width/2.0
                    n_cy = n_obj.y + n_obj.height/2.0
                    dst_cx = dst_obj.x + dst_obj.width/2.0
                    dst_cy = dst_obj.y + dst_obj.height/2.0
                    h = (abs(n_cx - dst_cx) + abs(n_cy - dst_cy)) * self.alpha
                    
                    g_new = g + step_cost
                    f_new = g_new + h
                    heapq.heappush(queue, (f_new, g_new, neighbor, path + [neighbor]))
            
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
                
                # Update traffic for next iterations
                for node in found_path:
                    n_obj = self.graph.nodes[node]
                    if isinstance(n_obj, Block) and node != src and node != dst:
                        n_obj.ft_nets_count += nets
                        
                for idx in range(len(found_path) - 1):
                    u = found_path[idx]
                    v = found_path[idx+1]
                    edge_type = None
                    for neighbor, etype in self.graph.edges[u]:
                        if neighbor == v:
                            edge_type = etype
                            break
                    if edge_type == 'H_EDGE':
                        u_obj = self.graph.nodes[u]
                        v_obj = self.graph.nodes[v]
                        if isinstance(u_obj, Channel):
                            u_obj.vertical_nets_count += nets
                        if isinstance(v_obj, Channel):
                            v_obj.vertical_nets_count += nets
                    elif edge_type == 'V_EDGE':
                        u_obj = self.graph.nodes[u]
                        v_obj = self.graph.nodes[v]
                        if isinstance(u_obj, Channel):
                            u_obj.horizontal_nets_count += nets
                        if isinstance(v_obj, Channel):
                            v_obj.horizontal_nets_count += nets
            else:
                print(f"Warning: Route failed for {src} to {dst}")

    def solve(self):
        self.floorplanning_sa()
        
        # Save original aspect ratios from SA
        sa_aspect_ratios = {}
        for name, b in self.blocks.items():
            if b.height > 0:
                sa_aspect_ratios[name] = b.width / b.height
            else:
                sa_aspect_ratios[name] = 1.0

        print("Starting Iterative Routing and Floorplan Expansion...")
        for iteration in range(3):
            print(f"--- Routing Pass {iteration + 1} ---")
            self.extract_channels()
            self.route_a_star()
            
            changed = False
            for b in self.blocks.values():
                if b.type == 'SOFT':
                    nets = b.ft_nets_count
                    rate = 0.0
                    if nets <= 3000: rate = b.ft_conversion_rates[0]
                    elif nets <= 6000: rate = b.ft_conversion_rates[1]
                    elif nets <= 9000: rate = b.ft_conversion_rates[2]
                    else: rate = b.ft_conversion_rates[3]
                        
                    # Calculate new area mathematically based on spec
                    expansion_length = math.ceil((nets / 25.0) * rate / 2.0)
                    orig_side = math.sqrt(b.base_area)
                    new_side = orig_side + expansion_length
                    new_area = round(new_side * new_side, 2)
                    
                    # Apply area while preserving SA aspect ratio!
                    aspect_ratio = sa_aspect_ratios[b.name]
                    new_h = math.sqrt(new_area / aspect_ratio)
                    new_w = new_area / new_h
                    
                    if abs(b.width - new_w) > 0.1 or abs(b.height - new_h) > 0.1:
                        changed = True
                        if iteration < 2:
                            b.width = new_w
                            b.height = new_h
                            b.target_area = new_area
            
            if not changed and iteration > 0:
                print(f"Routing converged after {iteration + 1} passes!")
                break
                
            if iteration < 2:
                print("Floorplan expanded. Running full SA to strictly enforce outline and boundary rules...")
                self.floorplanning_sa(init_pos=self.best_pos, init_neg=self.best_neg, warm_start=True)
                    
                # Reset state for next routing pass
                self.channels = []
                self.routing_paths = []
                self.graph = RoutingGraph()
                for b in self.blocks.values():
                    b.ft_nets_count = 0

    # --- 輸出模組 ---
    def write_output(self, filepath):
        print(f"Writing output to {filepath}...")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"OUTLINE {self.outline_width:.4f} {self.outline_height:.4f}\n")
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

def get_guiding_point(n1, n2, blocks, channels):
    obj1 = blocks.get(n1) or next((c for c in channels if c.name == n1), None)
    obj2 = blocks.get(n2) or next((c for c in channels if c.name == n2), None)
    if not obj1 or not obj2:
        return (0.0, 0.0)
    x_start = max(obj1.x, obj2.x)
    y_start = max(obj1.y, obj2.y)
    x_end = min(obj1.x + obj1.width, obj2.x + obj2.width)
    y_end = min(obj1.y + obj1.height, obj2.y + obj2.height)
    return (x_start + x_end) / 2.0, (y_start + y_end) / 2.0

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python solver.py <input.txt> <output.cfg>")
        sys.exit(1)
        
    best_cost = float('inf')
    num_runs = 5  # 預設跑 5 次挑選最佳解
    
    for i in range(num_runs):
        print(f"\n========================================")
        print(f"=== GLOBAL RUN {i+1}/{num_runs} ===")
        print(f"========================================")
        
        solver = ICCADSolver()
        solver.parse_input(sys.argv[1])
        
        try:
            solver.solve()
            
            # 計算成本: 線長 (WL) + 溢出懲罰 (Outline Penalty)
            total_wl = 0.0
            for p in solver.routing_paths:
                segs = p.route_segments
                if len(segs) < 2:
                    continue
                guiding_points = []
                for j in range(0, len(segs)-1, 2):
                    n1, _ = segs[j]
                    n2, _ = segs[j+1]
                    gp = get_guiding_point(n1, n2, solver.blocks, solver.channels)
                    guiding_points.append(gp)
                path_wl = 0.0
                for j in range(len(guiding_points)-1):
                    x1, y1 = guiding_points[j]
                    x2, y2 = guiding_points[j+1]
                    path_wl += abs(x1 - x2) + abs(y1 - y2)
                total_wl += path_wl
            
            max_x = max([b.x + b.width for b in solver.blocks.values()] + [0])
            max_y = max([b.y + b.height for b in solver.blocks.values()] + [0])
            penalty = 0
            if max_x > solver.outline_width: penalty += (max_x - solver.outline_width) * 1000000
            if max_y > solver.outline_height: penalty += (max_y - solver.outline_height) * 1000000
            
            outline_area = solver.outline_width * solver.outline_height
            final_cost = outline_area + solver.alpha * total_wl + penalty
            print(f"Run {i+1} completed. Area: {outline_area:.2f}, WL: {total_wl:.2f}, Alpha: {solver.alpha:.2f}, Penalty: {penalty:.2f}, Final Evaluation Cost: {final_cost:.2f}")
            
            if final_cost < best_cost:
                print(f"--> New Best Solution! ({best_cost} -> {final_cost}). Saving to {sys.argv[2]}")
                best_cost = final_cost
                solver.write_output(sys.argv[2])
                
        except Exception as e:
            print(f"Run {i+1} failed due to error: {e}")
            import traceback
            traceback.print_exc()
            
    print(f"\n[DONE] Best cost across {num_runs} runs: {best_cost}")
