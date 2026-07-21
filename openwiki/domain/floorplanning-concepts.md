---
type: Reference
title: Floorplanning Concepts
description: Definition of domain concepts used in the floorplanning optimization process.
tags: [concepts, floorplanning, sa, soft-blocks]
---

# Floorplanning Concepts

This document summarizes key concepts used in the ICCAD floorplanning optimization domain.

## Soft Blocks
Blocks whose dimensions (width/height) can vary, provided they stay within a defined total area. The solver dynamically adjusts these dimensions to minimize total chip area.

## Simulated Annealing (SA)
The primary optimization heuristic used for placement.
*   **Mechanism**: Probabilistically accepts worse solutions to escape local minima at high temperatures, gradually cooling to find high-quality solutions.
*   **Dual-time-scale**: A strategy used in the C++ solver to manage different optimization rates for block positioning and sizing.

## Routing
The process of connecting blocks.
*   **Manhattan Routing**: Routing paths follow grid edges (horizontal/vertical).
*   **Boundary Alignment**: Ensures routing paths that cross between channels go through the specific **midpoint** of the overlapping boundary, as required by ICCAD problem constraints (e.g., Q41).

## Constraints
*   **Outline Limits**: The total width and height of the placement must fit within the specified chip boundaries.
*   **Overlap**: Strictly forbidden; the solver uses penalties in its cost function to discourage and eliminate overlaps.
