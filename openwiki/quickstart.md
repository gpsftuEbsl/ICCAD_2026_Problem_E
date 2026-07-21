---
type: Quickstart
title: Quickstart
description: Introduction to the ICCAD E Repository, a C++ and Python-based floorplanning optimization system.
tags: [overview, floorplanning, optimization, iccad]
---

# ICCAD E Repository Quickstart

This repository contains an advanced floorplanning optimization system designed for the ICCAD competition. It focuses on chip layout optimization using Simulated Annealing (SA), geometric routing, and dynamic aspect ratio adjustment.

## Core Domain
The system solves chip floorplanning problems by:
1. **Placement**: Using a C++ solver with dual-time-scale SA to optimize block positions and sizes.
2. **Routing**: Implementing Manhattan routing with boundary alignment.
3. **Validation**: Ensuring legality (no overlaps, boundary compliance) and minimizing chip area.

## Key Components
- **`cpp/`**: High-performance solver core (C++).
- **`solver.py`**: Original Python implementation / wrapper.
- **`visualizer.py`**: Generates layout PNGs and manages geometric constraints.
- **`compare_runs.py`**: Tool for tracking and comparing optimization performance across different solver versions.

## Getting Started
To run the solver:
```bash
python3 solver.py <input.csv> <output.cfg>
```

For a full test run of all test cases:
```bash
python3 run_cpp_all.py
```

## Documentation Map
*   **[Architecture](/openwiki/architecture/overview.md)**: System design and C++ core integration.
*   **[Workflows](/openwiki/workflows/optimization-and-testing.md)**: Testing, optimization, and validation workflows.
*   **[Concepts](/openwiki/domain/floorplanning-concepts.md)**: Key floorplanning terminology (Soft Blocks, SA, etc.).

## Backlog
*   *None currently.*
