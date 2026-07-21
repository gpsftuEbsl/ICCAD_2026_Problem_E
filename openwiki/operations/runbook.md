---
type: Runbook
title: Runbook
description: Standard operational procedures for building, testing, and visualizing chip floorplans.
tags: [operations, runbook, test, build]
---

# Runbook: Operations and Maintenance

This runbook documents common procedures for building the solver, validating layouts, and regenerating visualizations.

## Build the C++ Solver

To ensure the high-performance C++ solver is ready:

```bash
cd cpp
make clean
make
```

## Running Tests

### Individual Test Case
To run a specific test case manually:

```bash
python3 solver.py E_testcase_20260712/case0.csv output/case0.cfg
```

### Full Test Suite (C++)
Run all test cases using the C++ backend:

```bash
python3 run_cpp_all.py
```

## Visualization and Validation

To refresh all layout PNGs and validate outputs against the latest routing logic:

```bash
python3 redraw_all.py
```

## Comparing Performance

Use `compare_runs.py` to evaluate the impact of recent changes on chip area and convergence time:

```bash
python3 compare_runs.py
```
