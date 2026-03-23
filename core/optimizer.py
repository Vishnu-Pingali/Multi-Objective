"""
optimizer.py
Multi-Objective Evolutionary Optimizers for SpaceNet Navigator.

Includes:
    - NSGA-II  (Non-dominated Sorting Genetic Algorithm II)
    - MOEA/D   (Multi-Objective Evolutionary Algorithm based on Decomposition)

Optimizes trajectories across three objectives:
    - Minimize ∆v (km/s)
    - Minimize Time of Flight (days)
    - Minimize Risk Score
"""

import numpy as np
from typing import List, Callable, Optional, Tuple
from copy import deepcopy

from core.trajectory_generator import TrajectoryCandidate, TrajectoryGenerator


class NSGAIIOptimizer:
    """
    Full NSGA-II implementation with:
    - Non-dominated sorting
    - Crowding distance assignment
    - Binary tournament selection
    - Simulated Binary Crossover (SBX)
    - Polynomial mutation
    """

    def __init__(
        self,
        population_size: int = 80,
        n_generations:   int = 50,
        crossover_prob:  float = 0.9,
        mutation_prob:   float = 0.1,
        eta_c:           float = 20.0,   # SBX distribution index
        eta_m:           float = 20.0,   # Polynomial mutation index
        seed:            int   = 42,
    ):
        self.pop_size   = population_size
        self.n_gen      = n_generations
        self.cx_prob    = crossover_prob
        self.mut_prob   = mutation_prob
        self.eta_c      = eta_c
        self.eta_m      = eta_m
        self.rng        = np.random.default_rng(seed)
        
        # New TG instance for physics evaluation
        self.tg = TrajectoryGenerator()

        # Bounds: [launch_date_timestamp, tof_days]
        # Rough bounds for timeframe a few years from 2030, and TOF up to 1000 days
        import datetime
        t0 = datetime.datetime(2028, 1, 1).timestamp()
        t1 = datetime.datetime(2035, 1, 1).timestamp()
        self.lb = np.array([t0,   1.0])
        self.ub = np.array([t1, 1000.0])

        self._pareto_front: List[TrajectoryCandidate] = []
        self._history: List[float] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def optimize(
        self,
        initial_population: List[TrajectoryCandidate],
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> List[TrajectoryCandidate]:
        """
        Run NSGA-II optimization.

        Args:
            initial_population : Seed candidates from TrajectoryGenerator
            progress_callback  : fn(percent: int, status_msg: str)

        Returns:
            List of Pareto-optimal TrajectoryCandidate objects.
        """
        # --- Initialize population ---
        population = self._initialize(initial_population)
        self._evaluate(population)
        fronts = self._fast_non_dominated_sort(population)
        self._crowding_distance(fronts)

        for gen in range(self.n_gen):
            if progress_callback:
                pct = int((gen / self.n_gen) * 100)
                f0_size = len(fronts[0]) if fronts else 0
                progress_callback(pct, f"Gen {gen+1}/{self.n_gen} | Pareto size: {f0_size}")

            # --- Variation ---
            offspring = self._make_offspring(population)
            self._evaluate(offspring)

            # --- Selection (μ + λ) ---
            combined = population + offspring
            fronts   = self._fast_non_dominated_sort(combined)
            self._crowding_distance(fronts)
            population = self._select_next_gen(fronts)

            # --- Track convergence ---
            self._history.append(self._hypervolume_indicator(fronts[0]))

        self._pareto_front = fronts[0]
        self._rank_and_label(fronts[0])

        if progress_callback:
            progress_callback(100, f"Complete! Pareto front: {len(fronts[0])} solutions")

        return self._pareto_front

    @property
    def pareto_front(self) -> List[TrajectoryCandidate]:
        return self._pareto_front

    @property
    def convergence_history(self) -> List[float]:
        return self._history

    # ------------------------------------------------------------------
    # NSGA-II Core
    # ------------------------------------------------------------------

    def _initialize(self, seed: List[TrajectoryCandidate]) -> List[TrajectoryCandidate]:
        """Fill population up to pop_size using seed + synthetic candidates."""
        import datetime
        pop = list(seed[: self.pop_size])
        while len(pop) < self.pop_size:
            base = self.rng.choice(seed)
            c = deepcopy(base)
            # Mutate variables
            ts = base.launch_date.timestamp() * self.rng.uniform(0.999, 1.001)
            ts = np.clip(ts, self.lb[0], self.ub[0])
            c.launch_date = datetime.datetime.fromtimestamp(ts)
            
            c.tof_days  = float(np.clip(base.tof_days  * self.rng.uniform(0.8, 1.2), self.lb[1], self.ub[1]))
            pop.append(c)
        return pop[: self.pop_size]

    def _evaluate(self, pop: List[TrajectoryCandidate]):
        """Evaluate physics and AI surrogate for offspring (Batched for speed)."""
        from core.orbital_mechanics import lambert_solver
        import pandas as pd
        import datetime

        import concurrent.futures

        # First pass: Calculate dates, ephemeris, and Lambert solutions IN PARALLEL
        valid_indices = []
        features_list = []
        lambert_results = []
        
        def _eval_physics(i, c):
            try:
                c.arrival_date = c.launch_date + datetime.timedelta(days=c.tof_days)
                r1, v1_planet = self.tg.eph.get_state(c.launch_body, c.launch_date)
                r2, v2_planet = self.tg.eph.get_state(c.target_body, c.arrival_date)
                c.r1, c.r2 = r1, r2
                
                v1, v2, converged = lambert_solver(r1, r2, c.tof_days)
                if not converged:
                    return i, False, None, None, None
                
                c.v1, c.v2 = v1, v2
                lambert_dv = abs(np.linalg.norm(v1 - v1_planet)) + abs(np.linalg.norm(v2 - v2_planet))
                return i, True, lambert_dv, r1, r2
            except Exception:
                return i, False, None, None, None

        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = [executor.submit(_eval_physics, i, c) for i, c in enumerate(pop)]
            for future in concurrent.futures.as_completed(futures):
                i, success, lambert_dv, r1, r2 = future.result()
                c = pop[i]
                if not success:
                    c.dv_kms = 15.0
                    c.risk_score = 1.0
                    continue
                
                valid_indices.append(i)
                lambert_results.append(lambert_dv)
                
                if self.tg.surrogate_model is not None:
                    features_list.append({
                        "launch_JD": c.launch_date.timestamp(), 
                        "tof_days": c.tof_days, 
                        "lambert_dv_kms": lambert_dv
                    })
                else:
                    c.dv_kms = lambert_dv
                    c.risk_score = self.tg._risk_model(c.dv_kms, c.tof_days, 5.0, 250.0, False)

        # Second pass: Batch Predict AI Surrogate (Maaassive Speedup)
        if self.tg.surrogate_model is not None and features_list:
            df_features = pd.DataFrame(features_list)
            batch_predictions = self.tg.surrogate_model.predict(df_features)
            
            for ptr, idx in enumerate(valid_indices):
                c = pop[idx]
                c.dv_kms = float(batch_predictions[ptr])
                c.risk_score = self.tg._risk_model(c.dv_kms, c.tof_days, 5.0, 250.0, False)

    def _fast_non_dominated_sort(
        self, pop: List[TrajectoryCandidate]
    ) -> List[List[TrajectoryCandidate]]:
        """O(MN²) non-dominated sorting using object identity (id()) to avoid
        numpy array comparison issues in TrajectoryCandidate."""
        n = len(pop)
        dom_count   = np.zeros(n, dtype=int)
        dom_set     = [[] for _ in range(n)]
        ranks       = np.full(n, -1, dtype=int)

        # Build id→index map for O(1) stable lookup
        idx_of = {id(p): i for i, p in enumerate(pop)}

        obj = np.array([p.objectives() for p in pop])

        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if self._dominates(obj[i], obj[j]):
                    dom_set[i].append(j)
                elif self._dominates(obj[j], obj[i]):
                    dom_count[i] += 1
            if dom_count[i] == 0:
                ranks[i] = 0

        fronts: List[List[TrajectoryCandidate]] = [[]]
        for i in range(n):
            if ranks[i] == 0:
                pop[i].rank = 0
                fronts[0].append(pop[i])

        fi = 0
        while fronts[fi]:
            next_front = []
            for p in fronts[fi]:
                pi = idx_of[id(p)]   # stable identity lookup
                for qi in dom_set[pi]:
                    dom_count[qi] -= 1
                    if dom_count[qi] == 0:
                        ranks[qi] = fi + 1
                        pop[qi].rank = fi + 1
                        next_front.append(pop[qi])
            fi += 1
            fronts.append(next_front)

        return [f for f in fronts if f]

    def _dominates(self, a: np.ndarray, b: np.ndarray) -> bool:
        """Return True if a dominates b (all ≤ and at least one <)."""
        return bool(np.all(a <= b) and np.any(a < b))

    def _crowding_distance(self, fronts: List[List[TrajectoryCandidate]]):
        """Assign crowding distance to each individual."""
        for front in fronts:
            n = len(front)
            if n == 0:
                continue
            for p in front:
                p.crowding_dist = 0.0
            obj = np.array([p.objectives() for p in front])
            n_obj = obj.shape[1]
            for m in range(n_obj):
                order = np.argsort(obj[:, m])
                front[order[0]].crowding_dist  = np.inf
                front[order[-1]].crowding_dist = np.inf
                spread = obj[order[-1], m] - obj[order[0], m] + 1e-9
                for k in range(1, n - 1):
                    front[order[k]].crowding_dist += (
                        obj[order[k+1], m] - obj[order[k-1], m]
                    ) / spread

    def _select_next_gen(
        self, fronts: List[List[TrajectoryCandidate]]
    ) -> List[TrajectoryCandidate]:
        """Select pop_size individuals from sorted fronts."""
        next_pop: List[TrajectoryCandidate] = []
        for front in fronts:
            if len(next_pop) + len(front) <= self.pop_size:
                next_pop.extend(front)
            else:
                needed = self.pop_size - len(next_pop)
                sorted_f = sorted(front, key=lambda p: p.crowding_dist, reverse=True)
                next_pop.extend(sorted_f[:needed])
                break
        return next_pop

    def _make_offspring(
        self, pop: List[TrajectoryCandidate]
    ) -> List[TrajectoryCandidate]:
        """Generate offspring via tournament selection + SBX + mutation."""
        offspring = []
        while len(offspring) < self.pop_size:
            p1 = self._tournament(pop)
            p2 = self._tournament(pop)
            c1, c2 = self._sbx(p1, p2)
            self._mutate(c1)
            self._mutate(c2)
            offspring.extend([c1, c2])
        return offspring[: self.pop_size]

    def _tournament(self, pop: List[TrajectoryCandidate]) -> TrajectoryCandidate:
        """Binary tournament selection."""
        i, j = self.rng.integers(0, len(pop), size=2)
        a, b = pop[i], pop[j]
        if a.rank < b.rank:
            return deepcopy(a)
        elif b.rank < a.rank:
            return deepcopy(b)
        return deepcopy(a) if a.crowding_dist >= b.crowding_dist else deepcopy(b)

    def _sbx(
        self, p1: TrajectoryCandidate, p2: TrajectoryCandidate
    ) -> Tuple[TrajectoryCandidate, TrajectoryCandidate]:
        """Simulated Binary Crossover on [dv, tof, risk]."""
        c1, c2 = deepcopy(p1), deepcopy(p2)
        if self.rng.random() > self.cx_prob:
            return c1, c2

        x1 = np.array([p1.launch_date.timestamp(), p1.tof_days])
        x2 = np.array([p2.launch_date.timestamp(), p2.tof_days])

        for k in range(2):
            if self.rng.random() < 0.5 and abs(x1[k] - x2[k]) > 1e-9:
                y1, y2 = min(x1[k], x2[k]), max(x1[k], x2[k])
                rand = self.rng.random()
                beta = 1.0 + 2.0 * (y1 - self.lb[k]) / (y2 - y1 + 1e-9)
                alpha = 2.0 - beta ** (-(self.eta_c + 1.0))
                if rand <= 1.0 / alpha:
                    betaq = (rand * alpha) ** (1.0 / (self.eta_c + 1.0))
                else:
                    betaq = (1.0 / (2.0 - rand * alpha)) ** (1.0 / (self.eta_c + 1.0))
                c1v = 0.5 * ((y1 + y2) - betaq * (y2 - y1))
                c2v = 0.5 * ((y1 + y2) + betaq * (y2 - y1))
                x1[k] = np.clip(c1v if self.rng.random() < 0.5 else c2v, self.lb[k], self.ub[k])
                x2[k] = np.clip(c2v if self.rng.random() < 0.5 else c1v, self.lb[k], self.ub[k])

        import datetime
        c1.launch_date = datetime.datetime.fromtimestamp(x1[0])
        c1.tof_days = float(x1[1])
        c2.launch_date = datetime.datetime.fromtimestamp(x2[0])
        c2.tof_days = float(x2[1])
        return c1, c2

    def _mutate(self, c: TrajectoryCandidate):
        """Polynomial mutation on [launch_timestamp, tof]."""
        x = np.array([c.launch_date.timestamp(), c.tof_days])
        for k in range(2):
            if self.rng.random() < self.mut_prob:
                delta1 = (x[k] - self.lb[k]) / (self.ub[k] - self.lb[k] + 1e-9)
                delta2 = (self.ub[k] - x[k]) / (self.ub[k] - self.lb[k] + 1e-9)
                r = self.rng.random()
                mu = self.eta_m
                if r < 0.5:
                    deltaq = (2.0 * r + (1.0 - 2.0 * r) * (1.0 - delta1) ** (mu + 1)) ** (1.0 / (mu + 1)) - 1.0
                else:
                    deltaq = 1.0 - (2.0 * (1.0 - r) + 2.0 * (r - 0.5) * (1.0 - delta2) ** (mu + 1)) ** (1.0 / (mu + 1))
                x[k] = np.clip(x[k] + deltaq * (self.ub[k] - self.lb[k]), self.lb[k], self.ub[k])
                
        import datetime
        c.launch_date = datetime.datetime.fromtimestamp(x[0])
        c.tof_days = float(x[1])

    def _hypervolume_indicator(self, front: List[TrajectoryCandidate]) -> float:
        """Compute 2D hypervolume (∆v × TOF) as convergence indicator."""
        if not front:
            return 0.0
        ref = np.array([self.ub[0], self.ub[1]])
        pts = np.array([[p.dv_kms, p.tof_days] for p in front])
        pts = pts[np.argsort(pts[:, 0])]
        hv = 0.0
        prev_y = ref[1]
        for pt in pts:
            if pt[1] < prev_y:
                hv += (ref[0] - pt[0]) * (prev_y - pt[1])
                prev_y = pt[1]
        return hv

    def _rank_and_label(self, pareto: List[TrajectoryCandidate]):
        """Number and label Pareto solutions by increasing ∆v."""
        sorted_p = sorted(pareto, key=lambda p: p.dv_kms)
        for i, p in enumerate(sorted_p):
            p.id   = i + 1
            p.rank = 1


# ==================================================================
# MOEA/D — Multi-Objective Evolutionary Algorithm based on
#           Decomposition (Tchebycheff approach)
# ==================================================================

class MOEADOptimizer:
    """
    MOEA/D implementation for spacecraft trajectory optimization.

    Decomposes the multi-objective problem into N scalar subproblems
    using uniformly distributed weight vectors and the Tchebycheff
    scalarisation function. Each subproblem is solved cooperatively
    within a neighbourhood of T closest weight vectors.

    Objectives (all minimised):
        0 — ∆v   (km/s)
        1 — TOF  (days)
        2 — Risk (0–1)
    """

    def __init__(
        self,
        population_size: int   = 80,
        n_generations:   int   = 50,
        neighborhood_size: int = 20,
        mutation_prob:   float = 0.15,
        eta_m:           float = 20.0,
        seed:            int   = 42,
    ):
        self.pop_size   = population_size
        self.n_gen      = n_generations
        self.T          = min(neighborhood_size, population_size)
        self.mut_prob   = mutation_prob
        self.eta_m      = eta_m
        self.rng        = np.random.default_rng(seed)

        self.tg = TrajectoryGenerator()

        import datetime
        t0 = datetime.datetime(2028, 1, 1).timestamp()
        t1 = datetime.datetime(2035, 1, 1).timestamp()
        self.lb = np.array([t0,   1.0])
        self.ub = np.array([t1, 1000.0])

        self._pareto_front: List[TrajectoryCandidate] = []
        self._history: List[float] = []

    # ----- weight vectors (simplex-lattice) ---------------------------
    @staticmethod
    def _generate_weights(n: int, n_obj: int = 3) -> np.ndarray:
        """Generate n uniformly distributed weight vectors on the unit simplex."""
        from itertools import combinations_with_replacement
        H = 1
        while True:
            # number of points on simplex lattice with parameter H
            from math import comb
            count = comb(H + n_obj - 1, n_obj - 1)
            if count >= n:
                break
            H += 1

        points = []
        for combo in combinations_with_replacement(range(H + 1), n_obj - 1):
            w = [combo[0]]
            for k in range(1, len(combo)):
                w.append(combo[k] - combo[k - 1])
            w.append(H - combo[-1])
            points.append([x / H for x in w])
            if len(points) >= n:
                break
        arr = np.array(points[:n])
        # Ensure no zero weights (causes div issues in Tchebycheff)
        arr = np.clip(arr, 1e-6, 1.0)
        arr /= arr.sum(axis=1, keepdims=True)
        return arr

    # ----- public API -------------------------------------------------
    @property
    def pareto_front(self) -> List[TrajectoryCandidate]:
        return self._pareto_front

    @property
    def convergence_history(self) -> List[float]:
        return self._history

    def optimize(
        self,
        initial_population: List[TrajectoryCandidate],
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> List[TrajectoryCandidate]:
        """Run MOEA/D optimisation and return Pareto-optimal trajectories."""

        # 1. Weight vectors & neighbourhoods
        weights = self._generate_weights(self.pop_size)
        N = len(weights)
        # Euclidean distance between weight vectors → neighbourhood
        dists = np.linalg.norm(weights[:, None, :] - weights[None, :, :], axis=2)
        B = np.argsort(dists, axis=1)[:, :self.T]   # B[i] = indices of T nearest

        # 2. Initialise population
        pop = self._initialize(initial_population, N)
        self._evaluate_pop(pop)

        # Objective matrix & ideal point z*
        obj = np.array([p.objectives() for p in pop])
        z_star = obj.min(axis=0).copy()

        # External Pareto archive
        archive = list(pop)

        for gen in range(self.n_gen):
            if progress_callback:
                pct = int((gen / self.n_gen) * 100)
                progress_callback(pct, f"MOEA/D Gen {gen+1}/{self.n_gen}")

            for i in range(N):
                # a) Pick two parents from neighbourhood
                k, l = self.rng.choice(B[i], 2, replace=False)
                child = self._crossover_and_mutate(pop[k], pop[l])
                self._evaluate_pop([child])
                child_obj = child.objectives()

                # b) Update ideal point
                z_star = np.minimum(z_star, child_obj)

                # c) Update neighbours using Tchebycheff
                for j in B[i]:
                    g_child  = self._tchebycheff(child_obj, weights[j], z_star)
                    g_old    = self._tchebycheff(obj[j],     weights[j], z_star)
                    if g_child < g_old:
                        pop[j] = child
                        obj[j] = child_obj

                archive.append(child)

            # Trim archive to non-dominated only (periodically)
            if (gen + 1) % 5 == 0 or gen == self.n_gen - 1:
                archive = self._extract_non_dominated(archive)

            self._history.append(float(len(archive)))

        # Final Pareto extraction
        self._pareto_front = self._extract_non_dominated(archive)
        self._rank_and_label(self._pareto_front)

        if progress_callback:
            progress_callback(100, f"MOEA/D complete! Pareto front: {len(self._pareto_front)} solutions")

        return self._pareto_front

    # ----- Tchebycheff scalarisation ----------------------------------
    @staticmethod
    def _tchebycheff(obj: np.ndarray, w: np.ndarray, z: np.ndarray) -> float:
        return float(np.max(w * np.abs(obj - z)))

    # ----- population helpers -----------------------------------------
    def _initialize(self, seed: List[TrajectoryCandidate], n: int) -> List[TrajectoryCandidate]:
        import datetime
        pop = [deepcopy(s) for s in seed[:n]]
        while len(pop) < n:
            base = self.rng.choice(seed)
            c = deepcopy(base)
            ts = base.launch_date.timestamp() * self.rng.uniform(0.999, 1.001)
            ts = np.clip(ts, self.lb[0], self.ub[0])
            c.launch_date = datetime.datetime.fromtimestamp(ts)
            c.tof_days = float(np.clip(base.tof_days * self.rng.uniform(0.8, 1.2), self.lb[1], self.ub[1]))
            pop.append(c)
        return pop[:n]

    def _evaluate_pop(self, pop: List[TrajectoryCandidate]):
        """Lightweight evaluation reusing TrajectoryGenerator physics."""
        from core.orbital_mechanics import lambert_solver
        import datetime
        for c in pop:
            try:
                c.arrival_date = c.launch_date + datetime.timedelta(days=c.tof_days)
                r1, v1p = self.tg.eph.get_state(c.launch_body, c.launch_date)
                r2, v2p = self.tg.eph.get_state(c.target_body, c.arrival_date)
                v1, v2, ok = lambert_solver(r1, r2, c.tof_days)
                if not ok:
                    c.dv_kms, c.risk_score = 15.0, 1.0
                    continue
                c.r1, c.r2, c.v1, c.v2 = r1, r2, v1, v2
                c.dv_kms = float(np.linalg.norm(v1 - v1p) + np.linalg.norm(v2 - v2p))
                c.risk_score = self.tg._risk_model(c.dv_kms, c.tof_days, 5.0, 250.0, False)
            except Exception:
                c.dv_kms, c.risk_score = 15.0, 1.0

    def _crossover_and_mutate(self, p1: TrajectoryCandidate, p2: TrajectoryCandidate) -> TrajectoryCandidate:
        import datetime
        c = deepcopy(p1)
        # Simple arithmetic crossover on decision variables
        alpha = self.rng.random()
        ts = alpha * p1.launch_date.timestamp() + (1 - alpha) * p2.launch_date.timestamp()
        ts = np.clip(ts, self.lb[0], self.ub[0])
        c.launch_date = datetime.datetime.fromtimestamp(ts)
        c.tof_days = float(np.clip(alpha * p1.tof_days + (1 - alpha) * p2.tof_days, self.lb[1], self.ub[1]))

        # Polynomial mutation
        x = np.array([c.launch_date.timestamp(), c.tof_days])
        for k in range(2):
            if self.rng.random() < self.mut_prob:
                delta1 = (x[k] - self.lb[k]) / (self.ub[k] - self.lb[k] + 1e-9)
                delta2 = (self.ub[k] - x[k]) / (self.ub[k] - self.lb[k] + 1e-9)
                r = self.rng.random()
                mu = self.eta_m
                if r < 0.5:
                    deltaq = (2.0 * r + (1.0 - 2.0 * r) * (1.0 - delta1) ** (mu + 1)) ** (1.0 / (mu + 1)) - 1.0
                else:
                    deltaq = 1.0 - (2.0 * (1.0 - r) + 2.0 * (r - 0.5) * (1.0 - delta2) ** (mu + 1)) ** (1.0 / (mu + 1))
                x[k] = np.clip(x[k] + deltaq * (self.ub[k] - self.lb[k]), self.lb[k], self.ub[k])
        c.launch_date = datetime.datetime.fromtimestamp(x[0])
        c.tof_days = float(x[1])
        return c

    def _extract_non_dominated(self, pop: List[TrajectoryCandidate]) -> List[TrajectoryCandidate]:
        """Return only non-dominated solutions."""
        obj = np.array([p.objectives() for p in pop])
        n = len(pop)
        is_dominated = np.zeros(n, dtype=bool)
        for i in range(n):
            if is_dominated[i]:
                continue
            for j in range(n):
                if i == j or is_dominated[j]:
                    continue
                if np.all(obj[j] <= obj[i]) and np.any(obj[j] < obj[i]):
                    is_dominated[i] = True
                    break
        return [pop[i] for i in range(n) if not is_dominated[i]]

    def _rank_and_label(self, pareto: List[TrajectoryCandidate]):
        sorted_p = sorted(pareto, key=lambda p: p.dv_kms)
        for i, p in enumerate(sorted_p):
            p.id   = i + 1
            p.rank = 1
