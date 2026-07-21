---
type: Architecture Overview
title: Architecture Overview
description: Overview of the repository's C++/Python hybrid architecture for floorplanning optimization.
tags: [architecture, cpp, python, solver]
---

# Architecture Overview

The ICCAD E repository employs a hybrid architecture, leveraging Python for orchestration and visualization, and C++ for compute-intensive optimization.

## High-Level Data Flow
1. **Input**: CSV-based floorplanning test cases are ingested.
2. **Optimization**: The `cpp/` solver runs a multi-stage Simulated Annealing (SA) process to find optimal block positions.
3. **Post-Processing**: Python scripts perform layout refinement, boundary alignment, and validation.
4. **Output**: `.cfg` configuration files and PNG visualizations are generated.

## Component Breakdown

### C++ Solver (`/cpp/`)
*   **Purpose**: Core optimization engine.
*   **Implementation**: Dual-time-scale Simulated Annealing, ID-based block representation, and edge-snapping algorithms.
*   **Build**: Managed by `Makefile`.

### Python Orchestrator (`/solver.py`)
*   **Purpose**: Acts as the interface between the input files and the C++ solver.
*   **Responsibility**: Manages the life cycle of the placement process, including pre-processing, invoking the C++ solver, and initial validation.

### Visualization (`/visualizer.py`)
*   **Purpose**: Validates geometric constraints and renders layouts.
*   **Key Algorithms**: 
    *   Manhattan routing.
    *   Boundary alignment (straight-line constraint).
    *   Geometric center routing for feedthrough blocks.

## Relationship to Other Concepts
*   The **[Architecture](/openwiki/architecture/overview.md)** drives the **[Optimization Workflow](/openwiki/workflows/optimization-and-testing.md)**.
*   The solver is configured via **[Floorplanning Concepts](/openwiki/domain/floorplanning-concepts.md)**, specifically those related to soft block resizing.
