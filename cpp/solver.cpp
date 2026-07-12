#include "solver.h"

// Helper function to split a string by comma or other char
std::vector<std::string> split(const std::string& str, char delim) {
    std::vector<std::string> tokens;
    std::string token;
    std::istringstream tokenStream(str);
    while (std::getline(tokenStream, token, delim)) {
        tokens.push_back(token);
    }
    return tokens;
}

// Split CSV line correctly respecting double quotes
std::vector<std::string> split_csv(const std::string& line) {
    std::vector<std::string> result;
    std::string current = "";
    bool in_quotes = false;
    for (size_t i = 0; i < line.size(); ++i) {
        char c = line[i];
        if (c == '"') {
            in_quotes = !in_quotes;
        } else if (c == ',' && !in_quotes) {
            result.push_back(current);
            current = "";
        } else {
            current += c;
        }
    }
    result.push_back(current);
    return result;
}

// Trim whitespace from string
std::string trim(const std::string& str) {
    size_t first = str.find_first_not_of(" \t\r\n");
    if (std::string::npos == first) {
        return "";
    }
    size_t last = str.find_last_not_of(" \t\r\n");
    return str.substr(first, (last - first + 1));
}

bool Solver::parse_input(const std::string& filepath) {
    std::ifstream file(filepath);
    if (!file.is_open()) {
        std::cerr << "Could not open file: " << filepath << std::endl;
        return false;
    }
    
    std::string line;
    std::string current_section = "";
    std::vector<std::string> block_headers;
    
    while (std::getline(file, line)) {
        line = trim(line);
        if (line.empty()) continue;
        
        std::vector<std::string> row = split_csv(line);
        for (auto& cell : row) cell = trim(cell);
        if (row.empty() || row[0].empty()) continue;
        
        std::string first_cell = row[0];
        
        if (current_section == "CONNECTION" && first_cell.rfind("BLK", 0) == 0) {
            std::string src = first_cell;
            for (size_t i = 1; i < row.size() && i - 1 < block_headers.size(); ++i) {
                if (!row[i].empty()) {
                    int nets_count = std::stoi(row[i]);
                    if (nets_count > 0) {
                        std::string dst = block_headers[i - 1];
                        connections.push_back(Connection(src, dst, nets_count));
                    }
                }
            }
        }
        else if (first_cell.rfind("BLK", 0) == 0) {
            std::string name = first_cell;
            double area = std::stod(row[1]);
            std::string width_str = row[2];
            std::string height_str = row[3];
            std::string aspect_str = row[4];
            std::string b_type = row[5];
            std::string location = row[6];
            
            Block block;
            block.name = name;
            block.base_area = area;
            block.type = b_type;
            block.fixed_location = location;
            
            if (b_type == "SOFT") {
                if (!aspect_str.empty()) {
                    std::vector<std::string> aspect_range = split(aspect_str, ',');
                    if (aspect_range.size() >= 2) {
                        block.min_aspect_ratio = std::stod(aspect_range[0]);
                        block.max_aspect_ratio = std::stod(aspect_range[1]);
                    }
                } else {
                    block.min_aspect_ratio = 0.5;
                    block.max_aspect_ratio = 2.0;
                }
                block.width = std::sqrt(area);
                block.height = std::sqrt(area);
            } else {
                block.width = std::stod(width_str);
                block.height = std::stod(height_str);
                double a_ratio = !aspect_str.empty() ? std::stod(aspect_str) : block.width / block.height;
                block.min_aspect_ratio = a_ratio;
                block.max_aspect_ratio = a_ratio;
                if (b_type == "EDGE") {
                    block.fixed_location = location;
                    std::vector<std::string> tokens = split(location, ',');
                    for (auto& t : tokens) {
                        std::string token = trim(t);
                        if (token.find('L') != std::string::npos) block.must_touch_L = true;
                        if (token.find('B') != std::string::npos) block.must_touch_B = true;
                        if (token.find('R') != std::string::npos) block.must_touch_R = true;
                        if (token.find('T') != std::string::npos) block.must_touch_T = true;
                    }
                }
            }
            
            // Parse ft_rates (columns 8 to 12)
            for (size_t i = 8; i < row.size() && i < 12; ++i) {
                if (!row[i].empty()) {
                    std::string rate_str = row[i];
                    if (!rate_str.empty() && rate_str.back() == '%') {
                        rate_str.pop_back();
                    }
                    block.ft_conversion_rates.push_back(std::stod(rate_str) / 100.0);
                }
            }
            
            blocks[name] = block;
            block_names.push_back(name);
        }
        else if (first_cell == "OUTLINE") {
            if (std::getline(file, line)) {
                line = trim(line);
                std::vector<std::string> next_row = split(line, ',');
                for (auto& cell : next_row) cell = trim(cell);
                if (next_row[0] == "MAX") {
                    outline_width = std::stod(next_row[1]);
                    outline_height = std::stod(next_row[2]);
                } else {
                    outline_width = std::stod(next_row[0]);
                    outline_height = std::stod(next_row[1]);
                }
            }
        }
        else if (first_cell.find("alpha") != std::string::npos || first_cell.find("α") != std::string::npos) {
            alpha = std::stod(row[1]);
        }
        else if (first_cell == "ON CHIP INTERFACE CONNECTION (1-1) MATRIX") {
            current_section = "CONNECTION";
            if (std::getline(file, line)) { // Header row
                line = trim(line);
                std::vector<std::string> next_row = split(line, ',');
                for (auto& cell : next_row) {
                    std::string c = trim(cell);
                    if (!c.empty()) block_headers.push_back(c);
                }
            }
        }
    }
    
    file.close();
    
    // Assign ID mapping
    blocks_by_id.resize(block_names.size());
    for (size_t i = 0; i < block_names.size(); ++i) {
        std::string name = block_names[i];
        name_to_id[name] = i;
        blocks[name].id = i;
        blocks_by_id[i] = blocks[name];
    }
    
    // Map Connection block names to IDs
    for (auto& conn : connections) {
        conn.src_id = name_to_id[conn.src_block];
        conn.dst_id = name_to_id[conn.dst_block];
    }
    
    return true;
}

double Solver::eval_sequence_pair(const std::vector<int>& pos,
                                  const std::vector<int>& neg,
                                  double padding,
                                  std::vector<double>& x_coords,
                                  std::vector<double>& y_coords) {
    int n = pos.size();
    std::fill(x_coords.begin(), x_coords.end(), 0.0);
    std::fill(y_coords.begin(), y_coords.end(), 0.0);
    
    std::vector<int> neg_idx(n);
    for (int i = 0; i < n; ++i) {
        neg_idx[neg[i]] = i;
    }
    
    // Horizontal LCS Compaction
    for (int i = 0; i < n; ++i) {
        int b_i = pos[i];
        for (int j = i + 1; j < n; ++j) {
            int b_j = pos[j];
            if (neg_idx[b_i] < neg_idx[b_j]) {
                x_coords[b_j] = std::max(x_coords[b_j], x_coords[b_i] + blocks_by_id[b_i].width + padding);
            }
        }
    }
    
    // Vertical LCS Compaction
    std::vector<int> pos_idx(n);
    for (int i = 0; i < n; ++i) {
        pos_idx[pos[i]] = i;
    }
    for (int i = 0; i < n; ++i) {
        int b_i = neg[i];
        for (int j = i + 1; j < n; ++j) {
            int b_j = neg[j];
            if (pos_idx[b_i] > pos_idx[b_j]) {
                y_coords[b_j] = std::max(y_coords[b_j], y_coords[b_i] + blocks_by_id[b_i].height + padding);
            }
        }
    }
    
    double max_x = 0.0;
    double max_y = 0.0;
    for (int i = 0; i < n; ++i) {
        max_x = std::max(max_x, x_coords[i] + blocks_by_id[i].width);
        max_y = std::max(max_y, y_coords[i] + blocks_by_id[i].height);
    }
    
    double penalty = 0.0;
    if (max_x > outline_width) {
        penalty += (max_x - outline_width) * 100000000.0;
    }
    if (max_y > outline_height) {
        penalty += (max_y - outline_height) * 100000000.0;
    }
    
    // EDGE block guidance penalty
    for (int i = 0; i < n; ++i) {
        auto& b = blocks_by_id[i];
        if (b.type == "EDGE") {
            double cx = x_coords[i];
            double cy = y_coords[i];
            
            if (b.must_touch_L && std::abs(cx) > 0.01) {
                penalty += std::abs(cx) * 1000000.0;
            }
            if (b.must_touch_B && std::abs(cy) > 0.01) {
                penalty += std::abs(cy) * 1000000.0;
            }
            if (b.must_touch_R && std::abs(cx - (max_x - b.width)) > 0.01) {
                penalty += std::abs(cx - (max_x - b.width)) * 1000000.0;
            }
            if (b.must_touch_T && std::abs(cy - (max_y - b.height)) > 0.01) {
                penalty += std::abs(cy - (max_y - b.height)) * 1000000.0;
            }
        }
    }
    
    double area = max_x * max_y;
    return area + penalty;
}

void Solver::edge_snap() {
    double max_x = 0.0;
    double max_y = 0.0;
    for (auto& pair : blocks) {
        max_x = std::max(max_x, pair.second.x + pair.second.width);
        max_y = std::max(max_y, pair.second.y + pair.second.height);
    }
    
    for (auto& pair : blocks) {
        auto& b = pair.second;
        if (b.type == "EDGE") {
            if (b.must_touch_L) {
                bool can_slide = true;
                for (auto& other_pair : blocks) {
                    auto& other = other_pair.second;
                    if (other.name == b.name) continue;
                    if (!(other.y + other.height <= b.y + 0.01 || other.y >= b.y + b.height - 0.01)) {
                        bool h_overlap = std::max(0.0, other.x) < std::min(b.width, other.x + other.width) - 0.01;
                        if (h_overlap) {
                            can_slide = false;
                            break;
                        }
                    }
                }
                if (can_slide) b.x = 0.0;
            }
            
            if (b.must_touch_R) {
                double target_x = max_x - b.width;
                bool can_slide = true;
                for (auto& other_pair : blocks) {
                    auto& other = other_pair.second;
                    if (other.name == b.name) continue;
                    if (!(other.y + other.height <= b.y + 0.01 || other.y >= b.y + b.height - 0.01)) {
                        bool h_overlap = std::max(target_x, other.x) < std::min(max_x, other.x + other.width) - 0.01;
                        if (h_overlap) {
                            can_slide = false;
                            break;
                        }
                    }
                }
                if (can_slide) b.x = target_x;
            }
            
            if (b.must_touch_B) {
                bool can_slide = true;
                for (auto& other_pair : blocks) {
                    auto& other = other_pair.second;
                    if (other.name == b.name) continue;
                    if (!(other.x + other.width <= b.x + 0.01 || other.x >= b.x + b.width - 0.01)) {
                        bool v_overlap = std::max(0.0, other.y) < std::min(b.height, other.y + other.height) - 0.01;
                        if (v_overlap) {
                            can_slide = false;
                            break;
                        }
                    }
                }
                if (can_slide) b.y = 0.0;
            }
            
            if (b.must_touch_T) {
                double target_y = max_y - b.height;
                bool can_slide = true;
                for (auto& other_pair : blocks) {
                    auto& other = other_pair.second;
                    if (other.name == b.name) continue;
                    if (!(other.x + other.width <= b.x + 0.01 || other.x >= b.x + b.width - 0.01)) {
                        bool v_overlap = std::max(target_y, other.y) < std::min(max_y, other.y + other.height) - 0.01;
                        if (v_overlap) {
                            can_slide = false;
                            break;
                        }
                    }
                }
                if (can_slide) b.y = target_y;
            }
        }
    }
    
    // Sync back to blocks_by_id
    for (size_t i = 0; i < block_names.size(); ++i) {
        blocks_by_id[i].x = blocks[block_names[i]].x;
        blocks_by_id[i].y = blocks[block_names[i]].y;
    }
}

double Solver::get_expanded_area(const Block& b, int nets) {
    if (nets == 0) return b.base_area;
    double rate = 0.0;
    if (b.ft_conversion_rates.size() >= 4) {
        if (nets <= 3000) rate = b.ft_conversion_rates[0];
        else if (nets <= 6000) rate = b.ft_conversion_rates[1];
        else if (nets <= 9000) rate = b.ft_conversion_rates[2];
        else rate = b.ft_conversion_rates[3];
    }
    double expansion_length = std::ceil((nets / 25.0) * rate / 2.0);
    double orig_side = std::sqrt(b.base_area);
    double new_side = orig_side + expansion_length * 2.0;
    return std::round(new_side * new_side * 100.0) / 100.0;
}

double Solver::get_ft_penalty_area(const Block& b, int additional_nets) {
    if (b.type != "SOFT") return 1e9;
    double current_routing_area = get_expanded_area(b, b.ft_nets);
    double new_routing_area = get_expanded_area(b, b.ft_nets + additional_nets);
    double physical_area = b.width * b.height;
    double effective_current_area = std::max({physical_area, current_routing_area, b.base_area});
    if (new_routing_area > effective_current_area) {
        return new_routing_area - effective_current_area;
    }
    return 0.0;
}

void Solver::extract_channels() {
    channels.clear();
    double max_x = outline_width;
    double max_y = outline_height;
    if (!blocks.empty()) {
        max_x = 0.0;
        max_y = 0.0;
        for (auto& pair : blocks) {
            max_x = std::max(max_x, pair.second.x + pair.second.width);
            max_y = std::max(max_y, pair.second.y + pair.second.height);
        }
    }
    
    std::set<double> x_coords_set = {0.0, max_x};
    for (auto& pair : blocks) {
        x_coords_set.insert(pair.second.x);
        x_coords_set.insert(pair.second.x + pair.second.width);
    }
    std::vector<double> x_coords(x_coords_set.begin(), x_coords_set.end());
    
    int channel_id = 1;
    for (size_t i = 0; i < x_coords.size() - 1; ++i) {
        double x1 = x_coords[i];
        double x2 = x_coords[i+1];
        if (x2 - x1 < 0.01) continue;
        
        std::vector<std::pair<double, double>> y_intervals;
        for (auto& pair : blocks) {
            auto& b = pair.second;
            if (b.x <= x1 + 0.01 && (b.x + b.width) >= x2 - 0.01) {
                y_intervals.push_back({b.y, b.y + b.height});
            }
        }
        std::sort(y_intervals.begin(), y_intervals.end());
        
        double curr_y = 0.0;
        for (auto& interval : y_intervals) {
            if (interval.first > curr_y + 0.01) {
                channels.push_back(Channel("CH" + std::to_string(channel_id++), x1, curr_y, x2 - x1, interval.first - curr_y));
            }
            curr_y = std::max(curr_y, interval.second);
        }
        if (curr_y < max_y - 0.01) {
            channels.push_back(Channel("CH" + std::to_string(channel_id++), x1, curr_y, x2 - x1, max_y - curr_y));
        }
    }
}

void Solver::build_routing_graph() {
    graph_nodes.clear();
    graph_edges.clear();
    
    for (auto& pair : blocks) {
        auto& b = pair.second;
        graph_nodes[b.name] = Node(b.name, true, b.x, b.y, b.x + b.width, b.y + b.height);
    }
    for (auto& ch : channels) {
        graph_nodes[ch.name] = Node(ch.name, false, ch.x, ch.y, ch.x + ch.width, ch.y + ch.height);
    }
    
    std::vector<std::string> all_names;
    for (auto& pair : graph_nodes) all_names.push_back(pair.first);
    
    int n = all_names.size();
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            auto& n1 = graph_nodes[all_names[i]];
            auto& n2 = graph_nodes[all_names[j]];
            
            double x_overlap = std::max(0.0, std::min(n1.x2, n2.x2) - std::max(n1.x1, n2.x1));
            double y_overlap = std::max(0.0, std::min(n1.y2, n2.y2) - std::max(n1.y1, n2.y1));
            
            if (x_overlap > 0.01) {
                if (std::abs(n1.y2 - n2.y1) < 0.01) {
                    graph_edges[n1.name].push_back(Edge(n2.name, 2, 0.0));
                    graph_edges[n2.name].push_back(Edge(n1.name, 4, 0.0));
                }
                else if (std::abs(n1.y1 - n2.y2) < 0.01) {
                    graph_edges[n1.name].push_back(Edge(n2.name, 4, 0.0));
                    graph_edges[n2.name].push_back(Edge(n1.name, 2, 0.0));
                }
            }
            if (y_overlap > 0.01) {
                if (std::abs(n1.x2 - n2.x1) < 0.01) {
                    graph_edges[n1.name].push_back(Edge(n2.name, 3, 0.0));
                    graph_edges[n2.name].push_back(Edge(n1.name, 1, 0.0));
                }
                else if (std::abs(n1.x1 - n2.x2) < 0.01) {
                    graph_edges[n1.name].push_back(Edge(n2.name, 1, 0.0));
                    graph_edges[n2.name].push_back(Edge(n1.name, 3, 0.0));
                }
            }
        }
    }
}

bool Solver::astar_route() {
    build_routing_graph();
    
    std::vector<Connection> sorted_conn = connections;
    std::sort(sorted_conn.begin(), sorted_conn.end(), [](const Connection& a, const Connection& b) {
        return a.net_count > b.net_count;
    });
    
    routing_paths.clear();
    for (auto& b : blocks) b.second.ft_nets = 0;
    for (auto& ch : channels) ch.nets = 0;
    
    for (auto& conn : sorted_conn) {
        std::string src = conn.src_block;
        std::string dst = conn.dst_block;
        int nets = conn.net_count;
        
        struct PQElement {
            double f;
            double g;
            std::string curr;
            std::vector<std::string> path;
            
            bool operator>(const PQElement& other) const {
                return f > other.f;
            }
        };
        
        std::priority_queue<PQElement, std::vector<PQElement>, std::greater<PQElement>> pq;
        pq.push({0.0, 0.0, src, {src}});
        
        std::set<std::string> visited;
        std::vector<std::string> found_path;
        
        while (!pq.empty()) {
            auto elem = pq.top();
            pq.pop();
            
            if (elem.curr == dst) {
                found_path = elem.path;
                break;
            }
            
            if (visited.count(elem.curr)) continue;
            visited.insert(elem.curr);
            
            for (auto& edge : graph_edges[elem.curr]) {
                if (visited.count(edge.to)) continue;
                
                auto& n_obj = graph_nodes[edge.to];
                double step_cost = 0.0;
                
                if (edge.to == dst) {
                    auto& curr_node = graph_nodes[elem.curr];
                    auto& dst_node = graph_nodes[dst];
                    double cx1 = (curr_node.x1 + curr_node.x2)/2.0;
                    double cy1 = (curr_node.y1 + curr_node.y2)/2.0;
                    double cx2 = (dst_node.x1 + dst_node.x2)/2.0;
                    double cy2 = (dst_node.y1 + dst_node.y2)/2.0;
                    step_cost = std::abs(cx1 - cx2) + std::abs(cy1 - cy2);
                }
                else if (n_obj.is_block) {
                    auto& b = blocks[edge.to];
                    if (b.type == "MACRO" || b.type == "EDGE") continue;
                    
                    double area_penalty = 1e9;
                    if (b.type == "SOFT") {
                        area_penalty = get_ft_penalty_area(b, nets);
                    }
                    
                    auto& curr_node = graph_nodes[elem.curr];
                    double cx1 = (curr_node.x1 + curr_node.x2)/2.0;
                    double cy1 = (curr_node.y1 + curr_node.y2)/2.0;
                    double cx2 = (n_obj.x1 + n_obj.x2)/2.0;
                    double cy2 = (n_obj.y1 + n_obj.y2)/2.0;
                    step_cost = area_penalty + std::abs(cx1 - cx2) + std::abs(cy1 - cy2);
                }
                else {
                    Channel* ch_ptr = nullptr;
                    for (auto& ch : channels) {
                        if (ch.name == edge.to) {
                            ch_ptr = &ch;
                            break;
                        }
                    }
                    if (!ch_ptr) continue;
                    
                    double routing_penalty = 0.0;
                    char dir_char = (edge.edge_idx == 1 || edge.edge_idx == 3) ? 'V' : 'H';
                    double cap = (dir_char == 'V') ? ch_ptr->width * 25.0 : ch_ptr->height * 25.0;
                    if (ch_ptr->nets + nets > cap) {
                        double extra_um = std::ceil(((ch_ptr->nets + nets) - cap) / 25.0);
                        routing_penalty = extra_um * ((dir_char == 'V') ? ch_ptr->height : ch_ptr->width);
                    }
                    
                    auto& curr_node = graph_nodes[elem.curr];
                    double cx1 = (curr_node.x1 + curr_node.x2)/2.0;
                    double cy1 = (curr_node.y1 + cy1)/2.0; // wait, cy1 or curr_node.y1+curr_node.y2?
                    double cx2 = (n_obj.x1 + n_obj.x2)/2.0;
                    double cy2 = (n_obj.y1 + n_obj.y2)/2.0;
                    // Fix: cy1 = (curr_node.y1 + curr_node.y2)/2.0;
                    cy1 = (curr_node.y1 + curr_node.y2)/2.0;
                    step_cost = routing_penalty + std::abs(cx1 - cx2) + std::abs(cy1 - cy2);
                }
                
                auto& dst_node = graph_nodes[dst];
                double h = std::abs((n_obj.x1 + n_obj.x2)/2.0 - (dst_node.x1 + dst_node.x2)/2.0) +
                           std::abs((n_obj.y1 + n_obj.y2)/2.0 - (dst_node.y1 + dst_node.y2)/2.0);
                
                auto next_path = elem.path;
                next_path.push_back(edge.to);
                pq.push({elem.g + step_cost + h * 0.01, elem.g + step_cost, edge.to, next_path});
            }
        }
        
        if (!found_path.empty()) {
            auto get_edge_idx = [&](const std::string& u_name, const std::string& v_name) {
                auto& u = graph_nodes[u_name];
                auto& v = graph_nodes[v_name];
                if (std::abs(u.x2 - v.x1) < 0.01) return 3;
                if (std::abs(v.x2 - u.x1) < 0.01) return 1;
                if (std::abs(u.y2 - v.y1) < 0.01) return 2;
                if (std::abs(v.y2 - u.y1) < 0.01) return 4;
                return 1;
            };
            
            std::vector<Segment> segs;
            for (size_t i = 0; i < found_path.size() - 1; ++i) {
                std::string curr = found_path[i];
                std::string nxt = found_path[i+1];
                int exit_edge = get_edge_idx(curr, nxt);
                int entry_edge = get_edge_idx(nxt, curr);
                
                segs.push_back(Segment(curr, exit_edge));
                segs.push_back(Segment(nxt, entry_edge));
            }
            
            routing_paths.push_back(Path(nets, segs));
            
            for (size_t i = 0; i < found_path.size(); ++i) {
                std::string node = found_path[i];
                if (graph_nodes[node].is_block) {
                    if (node != src && node != dst) {
                        blocks[node].ft_nets += nets;
                    }
                } else {
                    for (auto& ch : channels) {
                        if (ch.name == node) {
                            ch.nets += nets;
                            break;
                        }
                    }
                }
            }
        }
    }
    return true;
}

void Solver::write_output(const std::string& filepath) {
    std::cout << "Writing output to " << filepath << "..." << std::endl;
    std::ofstream file(filepath);
    if (!file.is_open()) {
        std::cerr << "Could not open output file: " << filepath << std::endl;
        return;
    }
    
    double max_x = 0.0;
    double max_y = 0.0;
    for (auto& pair : blocks) {
        max_x = std::max(max_x, pair.second.x + pair.second.width);
        max_y = std::max(max_y, pair.second.y + pair.second.height);
    }
    
    file << "OUTLINE " << max_x << " " << max_y << "\n";
    file << "END\n\n";
    
    file << "BLOCK\n";
    for (auto& name : block_names) {
        auto& b = blocks[name];
        file << "BLOCK " << name << " " << b.x << " " << b.y << " " << b.width << " " << b.height << "\n";
    }
    file << "END\n\n";
    
    file << "CHANNEL\n";
    file << "NumChannels " << channels.size() << "\n";
    for (auto& ch : channels) {
        file << "CHANNEL " << ch.name << " " << ch.x << " " << ch.y << " " << ch.width << " " << ch.height << "\n";
    }
    file << "END\n\n";
    
    file << "PATH\n";
    file << "NumRoutingPattern " << routing_paths.size() << "\n";
    for (auto& p : routing_paths) {
        file << "PATH " << p.net_count;
        for (auto& seg : p.segments) {
            file << " " << seg.node << " " << seg.edge;
        }
        file << "\n";
    }
    file << "END\n";
    
    file.close();
}

#include <thread>
#include <mutex>

struct SAResult {
    double cost;
    std::vector<int> pos;
    std::vector<int> neg;
    std::vector<std::pair<double, double>> sizes;
};

void Solver::run_optimization(int time_limit_sec) {
    std::vector<int> tl_blocks, tr_blocks, bl_blocks, br_blocks;
    std::vector<int> l_blocks, r_blocks, t_blocks, b_blocks;
    std::vector<int> core_blocks;
    
    int num_blocks = blocks_by_id.size();
    
    for (int i = 0; i < num_blocks; ++i) {
        auto& b = blocks_by_id[i];
        if (b.type == "EDGE") {
            bool tl = b.must_touch_T && b.must_touch_L;
            bool tr = b.must_touch_T && b.must_touch_R;
            bool bl = b.must_touch_B && b.must_touch_L;
            bool br = b.must_touch_B && b.must_touch_R;
            
            bool t = b.must_touch_T && !tl && !tr;
            bool b_ = b.must_touch_B && !bl && !br;
            bool l = b.must_touch_L && !tl && !bl;
            bool r = b.must_touch_R && !tr && !br;
            
            if (tl) tl_blocks.push_back(i);
            else if (tr) tr_blocks.push_back(i);
            else if (bl) bl_blocks.push_back(i);
            else if (br) br_blocks.push_back(i);
            else if (l) l_blocks.push_back(i);
            else if (r) r_blocks.push_back(i);
            else if (t) t_blocks.push_back(i);
            else if (b_) b_blocks.push_back(i);
            else core_blocks.push_back(i);
        } else {
            core_blocks.push_back(i);
        }
    }
    
    // Initial Sequence Pair
    std::vector<int> init_pos;
    for (int id : tl_blocks) init_pos.push_back(id);
    for (int id : t_blocks) init_pos.push_back(id);
    for (int id : tr_blocks) init_pos.push_back(id);
    for (int id : l_blocks) init_pos.push_back(id);
    for (int id : core_blocks) init_pos.push_back(id);
    for (int id : r_blocks) init_pos.push_back(id);
    for (int id : bl_blocks) init_pos.push_back(id);
    for (int id : b_blocks) init_pos.push_back(id);
    for (int id : br_blocks) init_pos.push_back(id);
    
    std::vector<int> init_neg;
    for (int id : bl_blocks) init_neg.push_back(id);
    for (int id : b_blocks) init_neg.push_back(id);
    for (int id : br_blocks) init_neg.push_back(id);
    for (int id : l_blocks) init_neg.push_back(id);
    for (int id : core_blocks) init_neg.push_back(id);
    for (int id : r_blocks) init_neg.push_back(id);
    for (int id : tl_blocks) init_neg.push_back(id);
    for (int id : t_blocks) init_neg.push_back(id);
    for (int id : tr_blocks) init_neg.push_back(id);
    
    std::mutex result_mutex;
    std::vector<SAResult> thread_results;
    
    int num_threads = std::max(1, (int)std::thread::hardware_concurrency());
    std::cout << "Starting parallel SA with " << num_threads << " workers..." << std::endl;
    
    auto sa_thread = [&](int seed) {
        try {
            std::mt19937 rng(seed);
            std::uniform_real_distribution<double> dist_u(0.0, 1.0);
            std::uniform_int_distribution<int> dist_op(1, 5);
            std::uniform_int_distribution<int> dist_idx(0, num_blocks - 1);
            
            Solver local_solver = *this;
            
            std::vector<int> pos_seq = init_pos;
            std::vector<int> neg_seq = init_neg;
            
            double best_cost = 1e30;
            std::vector<int> best_pos = pos_seq;
            std::vector<int> best_neg = neg_seq;
            std::vector<std::pair<double, double>> best_sizes(num_blocks);
            for (int i = 0; i < num_blocks; ++i) {
                best_sizes[i] = {local_solver.blocks_by_id[i].width, local_solver.blocks_by_id[i].height};
            }
            
            std::vector<double> best_x(num_blocks, 0.0), best_y(num_blocks, 0.0);
            
            int max_restarts = 3;
            for (int attempt = 0; attempt < max_restarts; ++attempt) {
                double T = 10000.0;
                double cooling_rate = 0.96;
                int iter_per_T = 1500;
                int temp_step = 0;
                int update_count = 0;
                
                std::vector<double> x_c(num_blocks), y_c(num_blocks);
                
                while (T > 1.0) {
                    temp_step++;
                    double sa_padding = (T <= 2000.0) ? 12.0 * (T / 2000.0) : 12.0;
                    
                    // Dual-Time-Scale macro step: periodically route and expand soft blocks
                    if (T <= 2000.0 && temp_step % 5 == 0) {
                        // Restore best coordinates
                        for (int i = 0; i < num_blocks; ++i) {
                            auto& b_local = local_solver.blocks_by_id[i];
                            b_local.width = best_sizes[i].first;
                            b_local.height = best_sizes[i].second;
                            b_local.x = best_x[i];
                            b_local.y = best_y[i];
                            
                            // Sync to blocks map
                            auto& b_map = local_solver.blocks[b_local.name];
                            b_map.width = b_local.width;
                            b_map.height = b_local.height;
                            b_map.x = b_local.x;
                            b_map.y = b_local.y;
                        }
                        
                        local_solver.extract_channels();
                        local_solver.astar_route();
                        
                        double scale = std::min(1.0, 0.2 + 0.2 * update_count);
                        update_count++;
                        
                        for (int i = 0; i < num_blocks; ++i) {
                            auto& b_local = local_solver.blocks_by_id[i];
                            b_local.ft_nets = local_solver.blocks[b_local.name].ft_nets;
                            if (b_local.type == "SOFT") {
                                double expanded = local_solver.get_expanded_area(b_local, b_local.ft_nets);
                                b_local.base_area = b_local.base_area + scale * (expanded - b_local.base_area);
                                double aspect = b_local.width / b_local.height;
                                b_local.height = std::sqrt(b_local.base_area / aspect);
                                b_local.width = b_local.base_area / b_local.height;
                            }
                        }
                        for (int i = 0; i < num_blocks; ++i) {
                            best_sizes[i] = {local_solver.blocks_by_id[i].width, local_solver.blocks_by_id[i].height};
                        }
                    }
                    
                    // Micro step
                    for (int step = 0; step < iter_per_T; ++step) {
                        std::vector<int> new_pos = pos_seq;
                        std::vector<int> new_neg = neg_seq;
                        
                        int op;
                        if (T <= 2000.0) {
                            double r = dist_u(rng);
                            if (r < 0.20) {
                                std::uniform_int_distribution<int> dist_swap(1, 3);
                                op = dist_swap(rng);
                            } else if (r < 0.60) {
                                op = 4;
                            } else {
                                op = 5;
                            }
                        } else {
                            op = dist_op(rng);
                        }
                        
                        int undo_id = -1;
                        double undo_w = 0.0, undo_h = 0.0;
                        
                        if (op == 1) {
                            int i = dist_idx(rng);
                            int j = dist_idx(rng);
                            std::swap(new_pos[i], new_pos[j]);
                        }
                        else if (op == 2) {
                            int i = dist_idx(rng);
                            int j = dist_idx(rng);
                            std::swap(new_neg[i], new_neg[j]);
                        }
                        else if (op == 3) {
                            int i = dist_idx(rng);
                            int j = dist_idx(rng);
                            std::swap(new_pos[i], new_pos[j]);
                            std::swap(new_neg[i], new_neg[j]);
                        }
                        else if (op == 4) {
                            int b_id = dist_idx(rng);
                            auto& b = local_solver.blocks_by_id[b_id];
                            if (b.type == "MACRO" || b.type == "SOFT") {
                                undo_id = b_id;
                                undo_w = b.width;
                                undo_h = b.height;
                                std::swap(b.width, b.height);
                            }
                        }
                        else if (op == 5) {
                            int b_id = dist_idx(rng);
                            auto& b = local_solver.blocks_by_id[b_id];
                            if (b.type == "SOFT") {
                                undo_id = b_id;
                                undo_w = b.width;
                                undo_h = b.height;
                                std::uniform_real_distribution<double> dist_aspect(b.min_aspect_ratio, b.max_aspect_ratio);
                                double aspect = dist_aspect(rng);
                                b.height = std::sqrt(b.base_area / aspect);
                                b.width = b.base_area / b.height;
                            }
                        }
                        
                        double sp_area_cost = local_solver.eval_sequence_pair(new_pos, new_neg, sa_padding, x_c, y_c);
                        
                        // HPWL Estimation
                        double hpwl = 0.0;
                        for (auto& conn : local_solver.connections) {
                            double cx1 = x_c[conn.src_id] + local_solver.blocks_by_id[conn.src_id].width / 2.0;
                            double cy1 = y_c[conn.src_id] + local_solver.blocks_by_id[conn.src_id].height / 2.0;
                            double cx2 = x_c[conn.dst_id] + local_solver.blocks_by_id[conn.dst_id].width / 2.0;
                            double cy2 = y_c[conn.dst_id] + local_solver.blocks_by_id[conn.dst_id].height / 2.0;
                            hpwl += (std::abs(cx1 - cx2) + std::abs(cy1 - cy2)) * conn.net_count;
                        }
                        
                        double total_cost = sp_area_cost + local_solver.alpha * hpwl;
                        double delta = total_cost - best_cost;
                        
                        if (delta < 0.0 || dist_u(rng) < std::exp(-delta / T)) {
                            pos_seq = new_pos;
                            neg_seq = new_neg;
                            if (total_cost < best_cost) {
                                best_cost = total_cost;
                                best_pos = pos_seq;
                                best_neg = neg_seq;
                                best_x = x_c;
                                best_y = y_c;
                                for (int i = 0; i < num_blocks; ++i) {
                                    best_sizes[i] = {local_solver.blocks_by_id[i].width, local_solver.blocks_by_id[i].height};
                                }
                            }
                        } else {
                            if (undo_id != -1) {
                                local_solver.blocks_by_id[undo_id].width = undo_w;
                                local_solver.blocks_by_id[undo_id].height = undo_h;
                            }
                        }
                    }
                    T *= cooling_rate;
                }
                
                // Validate if final layout satisfies outline
                double max_x = 0.0, max_y = 0.0;
                for (int i = 0; i < num_blocks; ++i) {
                    max_x = std::max(max_x, best_x[i] + best_sizes[i].first);
                    max_y = std::max(max_y, best_y[i] + best_sizes[i].second);
                }
                bool is_valid = (max_x <= local_solver.outline_width + 0.01 && max_y <= local_solver.outline_height + 0.01);
                for (int i = 0; i < num_blocks; ++i) {
                    auto& b = local_solver.blocks_by_id[i];
                    if (b.type == "EDGE") {
                        if (b.must_touch_L && std::abs(best_x[i]) > 0.01) is_valid = false;
                        if (b.must_touch_B && std::abs(best_y[i]) > 0.01) is_valid = false;
                        if (b.must_touch_R && std::abs(best_x[i] - (max_x - best_sizes[i].first)) > 0.01) is_valid = false;
                        if (b.must_touch_T && std::abs(best_y[i] - (max_y - best_sizes[i].second)) > 0.01) is_valid = false;
                    }
                }
                if (is_valid) {
                    break;
                } else {
                    std::shuffle(pos_seq.begin(), pos_seq.end(), rng);
                    std::shuffle(neg_seq.begin(), neg_seq.end(), rng);
                }
            }
            
            std::lock_guard<std::mutex> lock(result_mutex);
            thread_results.push_back({best_cost, best_pos, best_neg, best_sizes});
        } catch (const std::exception& e) {
            std::lock_guard<std::mutex> lock(result_mutex);
            std::cerr << "Thread " << seed << " caught exception: " << e.what() << std::endl;
        } catch (...) {
            std::lock_guard<std::mutex> lock(result_mutex);
            std::cerr << "Thread " << seed << " caught unknown exception." << std::endl;
        }
    };
    
    std::vector<std::thread> threads;
    for (int i = 0; i < num_threads; ++i) {
        threads.push_back(std::thread(sa_thread, 42 + i * 100));
    }
    for (auto& th : threads) {
        th.join();
    }
    
    // Select the best result by evaluating their actual final post-processed outline
    SAResult best_result;
    double best_evaluated_cost = 1e30;
    bool found_best = false;
    
    for (auto& res : thread_results) {
        Solver eval_solver = *this;
        eval_solver.pos_seq = res.pos;
        eval_solver.neg_seq = res.neg;
        for (int i = 0; i < num_blocks; ++i) {
            eval_solver.blocks_by_id[i].width = res.sizes[i].first;
            eval_solver.blocks_by_id[i].height = res.sizes[i].second;
            std::string name = eval_solver.block_names[i];
            eval_solver.blocks[name].width = res.sizes[i].first;
            eval_solver.blocks[name].height = res.sizes[i].second;
        }
        
        std::vector<double> compact_x(num_blocks), compact_y(num_blocks);
        eval_solver.eval_sequence_pair(eval_solver.pos_seq, eval_solver.neg_seq, 0.0, compact_x, compact_y);
        for (int i = 0; i < num_blocks; ++i) {
            eval_solver.blocks_by_id[i].x = compact_x[i];
            eval_solver.blocks_by_id[i].y = compact_y[i];
            std::string name = eval_solver.block_names[i];
            eval_solver.blocks[name].x = compact_x[i];
            eval_solver.blocks[name].y = compact_y[i];
        }
        
        eval_solver.extract_channels();
        eval_solver.astar_route();
        
        for (int i = 0; i < num_blocks; ++i) {
            auto& b = eval_solver.blocks_by_id[i];
            b.ft_nets = eval_solver.blocks[b.name].ft_nets;
            if (b.type == "SOFT" && b.ft_nets > 0) {
                double final_area = eval_solver.get_expanded_area(b, b.ft_nets);
                double aspect = b.width / b.height;
                b.height = std::sqrt(final_area / aspect);
                b.width = final_area / b.height;
                eval_solver.blocks[b.name].width = b.width;
                eval_solver.blocks[b.name].height = b.height;
            }
        }
        
        // Greedy aspect ratio adjustment to fit within outline limits
        int max_attempts = 100;
        for (int attempt = 0; attempt < max_attempts; ++attempt) {
            eval_solver.eval_sequence_pair(eval_solver.pos_seq, eval_solver.neg_seq, 0.0, compact_x, compact_y);
            for (int i = 0; i < num_blocks; ++i) {
                eval_solver.blocks_by_id[i].x = compact_x[i];
                eval_solver.blocks_by_id[i].y = compact_y[i];
                std::string name = eval_solver.block_names[i];
                eval_solver.blocks[name].x = compact_x[i];
                eval_solver.blocks[name].y = compact_y[i];
            }
            eval_solver.edge_snap();
            for (int i = 0; i < num_blocks; ++i) {
                std::string name = eval_solver.block_names[i];
                eval_solver.blocks[name].x = eval_solver.blocks_by_id[i].x;
                eval_solver.blocks[name].y = eval_solver.blocks_by_id[i].y;
            }
            
            double cur_max_x = 0.0;
            double cur_max_y = 0.0;
            for (auto& pair : eval_solver.blocks) {
                cur_max_x = std::max(cur_max_x, pair.second.x + pair.second.width);
                cur_max_y = std::max(cur_max_y, pair.second.y + pair.second.height);
            }
            
            if (cur_max_x <= eval_solver.outline_width && cur_max_y <= eval_solver.outline_height) {
                break;
            }
            
            bool adjusted = false;
            if (cur_max_x > eval_solver.outline_width) {
                for (int i = 0; i < num_blocks; ++i) {
                    auto& b = eval_solver.blocks_by_id[i];
                    if (b.type == "SOFT") {
                        double current_aspect = b.width / b.height;
                        if (current_aspect > b.min_aspect_ratio) {
                            double new_aspect = std::max(b.min_aspect_ratio, current_aspect * 0.98);
                            double area = b.width * b.height;
                            b.height = std::sqrt(area / new_aspect);
                            b.width = area / b.height;
                            eval_solver.blocks[b.name].width = b.width;
                            eval_solver.blocks[b.name].height = b.height;
                            adjusted = true;
                        }
                    }
                }
            }
            if (cur_max_y > eval_solver.outline_height) {
                for (int i = 0; i < num_blocks; ++i) {
                    auto& b = eval_solver.blocks_by_id[i];
                    if (b.type == "SOFT") {
                        double current_aspect = b.width / b.height;
                        if (current_aspect < b.max_aspect_ratio) {
                            double new_aspect = std::min(b.max_aspect_ratio, current_aspect * 1.02);
                            double area = b.width * b.height;
                            b.height = std::sqrt(area / new_aspect);
                            b.width = area / b.height;
                            eval_solver.blocks[b.name].width = b.width;
                            eval_solver.blocks[b.name].height = b.height;
                            adjusted = true;
                        }
                    }
                }
            }
            if (!adjusted) {
                break;
            }
        }
        
        double max_x = 0.0;
        double max_y = 0.0;
        for (auto& pair : eval_solver.blocks) {
            max_x = std::max(max_x, pair.second.x + pair.second.width);
            max_y = std::max(max_y, pair.second.y + pair.second.height);
        }
        
        double eval_penalty = 0.0;
        if (max_x > eval_solver.outline_width) {
            eval_penalty += (max_x - eval_solver.outline_width) * 1e12;
        }
        if (max_y > eval_solver.outline_height) {
            eval_penalty += (max_y - eval_solver.outline_height) * 1e12;
        }
        
        // EDGE block validation
        for (auto& pair : eval_solver.blocks) {
            auto& b = pair.second;
            if (b.type == "EDGE") {
                if (b.must_touch_L && std::abs(b.x) > 0.01) eval_penalty += std::abs(b.x) * 1e6;
                if (b.must_touch_B && std::abs(b.y) > 0.01) eval_penalty += std::abs(b.y) * 1e6;
                if (b.must_touch_R && std::abs(b.x - (max_x - b.width)) > 0.01) eval_penalty += std::abs(b.x - (max_x - b.width)) * 1e6;
                if (b.must_touch_T && std::abs(b.y - (max_y - b.height)) > 0.01) eval_penalty += std::abs(b.y - (max_y - b.height)) * 1e6;
            }
        }
        
        double evaluated_cost = max_x * max_y + eval_penalty;
        if (evaluated_cost < best_evaluated_cost) {
            best_evaluated_cost = evaluated_cost;
            best_result = res;
            found_best = true;
        }
    }
    
    if (!found_best && !thread_results.empty()) {
        best_result = thread_results[0];
    }
    
    pos_seq = best_result.pos;
    neg_seq = best_result.neg;
    for (int i = 0; i < num_blocks; ++i) {
        blocks_by_id[i].width = best_result.sizes[i].first;
        blocks_by_id[i].height = best_result.sizes[i].second;
        
        std::string name = block_names[i];
        blocks[name].width = best_result.sizes[i].first;
        blocks[name].height = best_result.sizes[i].second;
    }
    
    std::vector<double> compact_x(num_blocks), compact_y(num_blocks);
    eval_sequence_pair(pos_seq, neg_seq, 0.0, compact_x, compact_y);
    for (int i = 0; i < num_blocks; ++i) {
        blocks_by_id[i].x = compact_x[i];
        blocks_by_id[i].y = compact_y[i];
        
        std::string name = block_names[i];
        blocks[name].x = compact_x[i];
        blocks[name].y = compact_y[i];
    }
    
    extract_channels();
    astar_route();
    
    for (int i = 0; i < num_blocks; ++i) {
        auto& b = blocks_by_id[i];
        b.ft_nets = blocks[b.name].ft_nets;
        if (b.type == "SOFT" && b.ft_nets > 0) {
            double final_area = get_expanded_area(b, b.ft_nets);
            double aspect = b.width / b.height;
            b.height = std::sqrt(final_area / aspect);
            b.width = final_area / b.height;
            
            blocks[b.name].width = b.width;
            blocks[b.name].height = b.height;
        }
    }
    
    // Greedy aspect ratio adjustment to fit within outline limits
    int max_attempts = 100;
    for (int attempt = 0; attempt < max_attempts; ++attempt) {
        eval_sequence_pair(pos_seq, neg_seq, 0.0, compact_x, compact_y);
        for (int i = 0; i < num_blocks; ++i) {
            blocks_by_id[i].x = compact_x[i];
            blocks_by_id[i].y = compact_y[i];
            std::string name = block_names[i];
            blocks[name].x = compact_x[i];
            blocks[name].y = compact_y[i];
        }
        edge_snap();
        for (int i = 0; i < num_blocks; ++i) {
            std::string name = block_names[i];
            blocks[name].x = blocks_by_id[i].x;
            blocks[name].y = blocks_by_id[i].y;
        }
        
        double cur_max_x = 0.0;
        double cur_max_y = 0.0;
        for (auto& pair : blocks) {
            cur_max_x = std::max(cur_max_x, pair.second.x + pair.second.width);
            cur_max_y = std::max(cur_max_y, pair.second.y + pair.second.height);
        }
        
        if (cur_max_x <= outline_width && cur_max_y <= outline_height) {
            break;
        }
        
        bool adjusted = false;
        if (cur_max_x > outline_width) {
            for (int i = 0; i < num_blocks; ++i) {
                auto& b = blocks_by_id[i];
                if (b.type == "SOFT") {
                    double current_aspect = b.width / b.height;
                    if (current_aspect > b.min_aspect_ratio) {
                        double new_aspect = std::max(b.min_aspect_ratio, current_aspect * 0.98);
                        double area = b.width * b.height;
                        b.height = std::sqrt(area / new_aspect);
                        b.width = area / b.height;
                        blocks[b.name].width = b.width;
                        blocks[b.name].height = b.height;
                        adjusted = true;
                    }
                }
            }
        }
        if (cur_max_y > outline_height) {
            for (int i = 0; i < num_blocks; ++i) {
                auto& b = blocks_by_id[i];
                if (b.type == "SOFT") {
                    double current_aspect = b.width / b.height;
                    if (current_aspect < b.max_aspect_ratio) {
                        double new_aspect = std::min(b.max_aspect_ratio, current_aspect * 1.02);
                        double area = b.width * b.height;
                        b.height = std::sqrt(area / new_aspect);
                        b.width = area / b.height;
                        blocks[b.name].width = b.width;
                        blocks[b.name].height = b.height;
                        adjusted = true;
                    }
                }
            }
        }
        if (!adjusted) {
            break;
        }
    }
    
    extract_channels();
    astar_route();
}
