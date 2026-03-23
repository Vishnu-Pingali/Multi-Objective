# SpaceNet Navigator

**Hybrid Framework for Multi-Objective Spacecraft Trajectory Synthesis**

> An AI-driven spacecraft trajectory design system with a fully interactive PyQt6 GUI, featuring a Hybrid Evolutionary Optimizer (NSGA-II + MOEA/D) and NASA GMAT Integration.

---

## Overview

SpaceNet Navigator generates Pareto-optimal spacecraft trajectories balancing:

| Objective | Description |
|---|---|
| ⛽ Fuel (∆v) | Minimize delta-v budget (km/s) |
| ⏱️ Time | Minimize time of flight (days) |
| ⚠️ Risk | Minimize mission risk (radiation, thermal, navigation complexity) |

### Key Features
- **Hybrid Optimization**: Combines NSGA-II (Global Exploration) with MOEA/D (Local Exploitation) to find the absolute best trajectories.
- **Explainable AI (XAI)**: Natural-language justification comparing trajectories to the Pareto extremes.
- **Robustness Simulator**: Monte Carlo analysis with 500 samples per trajectory to evaluate execution and navigation errors.
- **NASA GMAT Validation**: Automatically generates and executes `.script` files for NASA's General Mission Analysis Tool to validate orbital distances in high-fidelity force models (PrinceDormand78, Solar Radiation Pressure, multi-body point masses).
- **Interactive 3D Visualization**: Renders planets, escape orbits, and animated spacecraft along accurate **Hohmann transfer arcs** using Three.js inside PyQt6.
- **Anomaly Rejection**: Completely filters out high-risk or low-robustness trajectories from the final pipeline.

---

## System Architecture

```text
SpaceNet Navigator
├── core/
│   ├── orbital_mechanics.py   — Lambert solver, Hohmann transfer, ephemeris math
│   ├── trajectory_generator.py — AI candidate generation with attention-weighted sampling
│   ├── optimizer.py           — Hybrid NSGA-II + MOEA/D multi-objective optimizer
│   ├── monte_carlo.py         — Monte Carlo robustness simulation 
│   ├── explainer.py           — AI-generated natural-language justifications
│   └── gmat_runner.py         — NASA GMAT script generator and CLI execution pipeline
├── gui/
│   ├── main_window.py         — Main PyQt6 window
│   ├── mission_panel.py       — Mission setup: bodies, constraints, predefined scenarios
│   ├── optimization_panel.py  — Background threading for Generate, Optimize, and Monte Carlo
│   ├── visualization_panel.py — 3D Three.js rendering + Plotly Pareto scatter charts
│   ├── results_panel.py       — Pareto data table + XAI + GMAT Validation triggers
│   ├── dashboard_panel.py     — Mission summary metrics + PDF export
│   └── styles.py              — Deep-space dark theme styling
├── data/
│   ├── planet_data.py         — Orbital elements for planets and moons
│   └── mission_scenarios.py   — Predefined mission configurations
├── gmat_workspace/            — Automatically generated GMAT scripts and reports
├── results/                   — Exported CSV records of Pareto fronts
└── main.py                    — Application entry point
```

---

## How it Works

### 1. Hybrid Optimization (NSGA-II + MOEA/D)
The optimizer is split into two phases running in sequence:
* **Phase 1 (NSGA-II)** uses Non-dominated Sorting and Crowding Distance to explore the global search space.
* **Phase 2 (MOEA/D)** decomposes the multi-objective problem into scalar subproblems using Tchebycheff weight vectors for localized exploitation.

The results are pooled into a single consolidated Pareto Front. Both use Simulated Binary Crossover (SBX) and Polynomial Mutation.

```python
# From core/optimizer.py (Hybrid Optimizer)
# 1. NSGA-II Exploration
opt1 = NSGAIIOptimizer(population_size=pop // 2, n_generations=gens)
pareto1 = opt1.optimize(candidates)

# 2. MOEA/D Exploitation
opt2 = MOEADOptimizer(population_size=pop // 2, n_generations=gens)
pareto2 = opt2.optimize(candidates)

# 3. Merge and extract final true Pareto front
combined = pareto1 + pareto2
fronts = opt1._fast_non_dominated_sort(combined)
final_pareto = fronts[0] 
```

### 2. Anomaly Rejection
After Monte Carlo analysis identifies execution sensitivities, the system aggressively filters out anomalous outliers:
```python
# From gui/main_window.py
# Trajectories with risk >= 0.8 or robustness < 0.5 are completely excised.
self._pareto = [t for t in self._pareto if t.risk_score < 0.8 and t.robustness >= 0.5]
self.viz_panel.update_pareto(self._pareto)
```

### 3. GMAT Integration
SpaceNet bridges the gap to NASA's open-source trajectory software by formatting the Lambert targeting solutions into declarative instructions. 
```matlab
% GMAT Script Template Preview
Create CoordinateSystem SunICRF;
GMAT SunICRF.Origin = Sun;
GMAT SunICRF.Axes = ICRF;

Create Spacecraft SpaceNetSat;
GMAT SpaceNetSat.Epoch = '29 Apr 2031 20:50:24.000';
GMAT SpaceNetSat.X = -118576263.59414162;
...
Create ForceModel DeepSpaceForceModel;
GMAT DeepSpaceForceModel.PointMasses = {Sun, Earth, Luna, Mars, Venus, Jupiter, Saturn};
```

---

## Installation & Execution

### Dependencies
```bash
pip install -r requirements.txt
```
*Requires `PyQt6`, `PyQt6-WebEngine`, `numpy`, `scipy`, `scikit-learn`, `plotly`, `reportlab`, and `pandas`.*

### Running the App
```bash
python main.py
```

*Note: For GMAT integration, assure that `GMAT.exe` is located at `z:\Multi Objective trajectoy\GMAT_R2025a\bin\GMAT.exe` or update the path in `core/gmat_runner.py`.*

---

## Project Context
**Domain**: Spacecraft Systems Engineering + Applied AI / Evolutionary Algorithms  
**Technologies**: Python, PyQt6, Three.js, NASA GMAT, Plotly
