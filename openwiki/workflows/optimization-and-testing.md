---
type: Workflow
title: Optimization and Testing
description: Workflows for optimization, layout validation, and performance comparison.
tags: [workflow, testing, optimization, validation]
---

# Optimization and Testing

This repository includes several automated workflows to ensure optimization quality, validate geometric constraints, and track performance improvements.

## Optimization Workflow
1. **Compilation**: Build the C++ solver using `make` inside the `/cpp` directory.
2. **Execute**: Run `run_cpp_all.py` to process the latest test cases.
3. **Analyze**: Use `compare_runs.py` to compare current run results against historical data.

## Testing & Validation
*   **Geometric Validation**: `visualizer.py` checks for layout legality, including overlap detection and outline limit violations.
*   **Performance Metrics**: Comparisons between different SA strategies (e.g., SA-Restart, Soft Block Resizing) are stored in `README.md`.
*   **Continuous Improvement**: The project iterates on solver logic, regularly regenerating layout PNGs via `redraw_all.py` to verify visual correctness.

## Layout Comparison
The tool `compare_runs.py` is central to tracking development progress. It evaluates:
*   Chip area improvement (e.g., -9.94% for case0).
*   Legality status (Pass/Fail).
*   Execution time.

## Key Files
*   `run_all.py` / `run_cpp_all.py`: Batch execution scripts.
*   `compare_runs.py`: Performance analysis tool.
*   `visualizer.py`: Geometric validation and rendering.
