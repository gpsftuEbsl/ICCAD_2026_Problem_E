#include "solver.h"
#include <iostream>
#include <chrono>
#include <exception>

int main(int argc, char* argv[]) {
    try {
        if (argc < 3) {
            std::cerr << "Usage: " << argv[0] << " <input.csv> <output.cfg>" << std::endl;
            return 1;
        }
        
        std::string csv_path = argv[1];
        std::string cfg_path = argv[2];
        
        auto start_time = std::chrono::high_resolution_clock::now();
        
        Solver solver;
        std::cout << "Parsing input CSV: " << csv_path << std::endl;
        if (!solver.parse_input(csv_path)) {
            std::cerr << "Failed to parse input file." << std::endl;
            return 1;
        }
        
        std::cout << "Running dynamic edge-snapping and routing-aware Simulated Annealing..." << std::endl;
        solver.run_optimization(600); // 600 seconds limit
        
        std::cout << "Optimization done. Writing result to: " << cfg_path << std::endl;
        solver.write_output(cfg_path);
        
        auto end_time = std::chrono::high_resolution_clock::now();
        std::chrono::duration<double> elapsed = end_time - start_time;
        std::cout << "Total elapsed time: " << elapsed.count() << " seconds." << std::endl;
        
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "Caught global exception: " << e.what() << std::endl;
        return 1;
    } catch (...) {
        std::cerr << "Caught unknown global exception." << std::endl;
        return 1;
    }
}
