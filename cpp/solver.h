#ifndef SOLVER_H
#define SOLVER_H

#include <string>
#include <vector>
#include <map>
#include <set>
#include <queue>
#include <iostream>
#include <fstream>
#include <sstream>
#include <cmath>
#include <algorithm>
#include <random>
#include <chrono>

struct Block {
    std::string name;
    int id = -1;
    double x = 0.0;
    double y = 0.0;
    double width = 0.0;
    double height = 0.0;
    std::string type; // "EDGE", "MACRO", "SOFT"
    std::string fixed_location;
    double base_area = 0.0;
    int ft_nets = 0;
    std::vector<double> ft_conversion_rates;
    
    // Touch constraints
    bool must_touch_L = false;
    bool must_touch_R = false;
    bool must_touch_T = false;
    bool must_touch_B = false;
    
    // For aspect ratio scaling
    double min_aspect_ratio = 0.5;
    double max_aspect_ratio = 2.0;
};

struct Connection {
    std::string src_block;
    std::string dst_block;
    int src_id = -1;
    int dst_id = -1;
    int net_count = 0;
    Connection() = default;
    Connection(std::string s, std::string d, int n) : src_block(s), dst_block(d), net_count(n) {}
};

struct Net {
    std::string name;
    std::vector<std::string> pin_blocks;
};

struct Channel {
    std::string name;
    double x = 0.0;
    double y = 0.0;
    double width = 0.0;
    double height = 0.0;
    int nets = 0;
    Channel() = default;
    Channel(std::string n, double _x, double _y, double w, double h) : name(n), x(_x), y(_y), width(w), height(h), nets(0) {}
};

struct Segment {
    std::string node;
    int edge; // 1: L, 2: T, 3: R, 4: B
    Segment(std::string n, int e) : node(n), edge(e) {}
};

struct Path {
    int net_count;
    std::vector<Segment> segments;
    Path(int c, std::vector<Segment> s) : net_count(c), segments(s) {}
};

class Solver {
public:
    double outline_width = 0.0;
    double outline_height = 0.0;
    double alpha = 0.2; // Area vs WL weight
    
    std::map<std::string, Block> blocks;
    std::vector<Block> blocks_by_id;
    std::map<std::string, int> name_to_id;
    
    std::vector<Connection> connections;
    std::vector<Net> nets;
    std::vector<Channel> channels;
    std::vector<Path> routing_paths;
    
    std::vector<std::string> block_names;
    
    // Simulated Annealing State (using integer IDs)
    std::vector<int> pos_seq;
    std::vector<int> neg_seq;
    
    Solver() = default;
    
    bool parse_input(const std::string& filepath);
    void write_output(const std::string& filepath);
    
    // Core placement engine (Sequence Pair + LCS)
    double eval_sequence_pair(const std::vector<int>& pos,
                              const std::vector<int>& neg,
                              double padding,
                              std::vector<double>& x_coords,
                              std::vector<double>& y_coords);
    void edge_snap();
    
    // Channel extraction
    void extract_channels();
    
    // A* routing
    bool astar_route();
    
    // Feedthrough calculations
    double get_expanded_area(const Block& b, int nets);
    double get_ft_penalty_area(const Block& b, int additional_nets);
    
    // Dual-Time-Scale SA Flow
    void run_optimization(int time_limit_sec);
    
private:
    // Helper structures for A* routing
    struct Node {
        std::string name; // block name or channel name
        bool is_block;
        double x1, y1, x2, y2; // bounding box
        Node() : name(""), is_block(false), x1(0), y1(0), x2(0), y2(0) {}
        Node(std::string n, bool ib, double _x1, double _y1, double _x2, double _y2)
            : name(n), is_block(ib), x1(_x1), y1(_y1), x2(_x2), y2(_y2) {}
    };
    
    struct Edge {
        std::string to;
        int edge_idx; // 1, 2, 3, 4
        double length;
        Edge(std::string t, int e, double l) : to(t), edge_idx(e), length(l) {}
    };
    
    std::map<std::string, Node> graph_nodes;
    std::map<std::string, std::vector<Edge>> graph_edges;
    
    void build_routing_graph();
};

#endif // SOLVER_H
