"""
monte_carlo.py
Robustness analysis via Monte Carlo simulation for SpaceNet Navigator.

Perturbs each Pareto-optimal trajectory under realistic uncertainties:
  - ∆v execution error: ±2%
  - TOF navigation error: ±1%
  - Atmospheric / gravitational perturbations affecting risk: ±5%

Outputs a robustness score (0–1) where 1 = perfectly robust.
"""

import numpy as np
from typing import List, Callable, Optional
from dataclasses import dataclass

from core.trajectory_generator import TrajectoryCandidate


@dataclass
class MonteCarloResult:
    trajectory_id: int
    mean_dv:       float
    std_dv:        float
    mean_tof:      float
    std_tof:       float
    mean_risk:     float
    std_risk:      float
    worst_dv:      float
    worst_tof:     float
    worst_risk:    float
    success_rate:  float   # fraction of sims within constraints
    robustness:    float   # composite score 0–1


class MonteCarloSimulator:
    """
    Runs N Monte Carlo simulations per trajectory.
    Estimates robustness under uncertainty.
    """

    def __init__(
        self,
        n_simulations:    int   = 500,
        dv_error_pct:     float = 0.02,
        tof_error_pct:    float = 0.01,
        risk_error_pct:   float = 0.05,
        seed:             int   = 42,
    ):
        self.n_sim       = n_simulations
        self.dv_err      = dv_error_pct
        self.tof_err     = tof_error_pct
        self.risk_err    = risk_error_pct
        self.rng         = np.random.default_rng(seed)

    def simulate(
        self,
        trajectories:      List[TrajectoryCandidate],
        max_dv_kms:        float = 10.0,
        max_tof_days:      float = 500.0,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> List[MonteCarloResult]:
        """
        Run Monte Carlo analysis for each trajectory in the list.

        Returns a list of MonteCarloResult (parallel to input list).
        Updates trajectory.robustness in-place.
        """
        results = []
        total = len(trajectories)

        for idx, traj in enumerate(trajectories):
            if progress_callback:
                pct = int((idx / max(total, 1)) * 100)
                progress_callback(pct, f"MC simulation {idx+1}/{total}")

            result = self._simulate_one(traj, max_dv_kms, max_tof_days)
            traj.robustness = result.robustness
            results.append(result)

        if progress_callback:
            progress_callback(100, f"Monte Carlo complete: {total} trajectories analyzed")

        return results

    def _simulate_one(
        self,
        traj:         TrajectoryCandidate,
        max_dv:       float,
        max_tof:      float,
    ) -> MonteCarloResult:
        """Run N simulations for a single trajectory."""
        # Sample base perturbations (noise)
        dv_samples   = traj.dv_kms   * (1.0 + self.rng.normal(0, self.dv_err,   self.n_sim))
        tof_samples  = traj.tof_days * (1.0 + self.rng.normal(0, self.tof_err,  self.n_sim))
        risk_samples = traj.risk_score * (1.0 + self.rng.normal(0, self.risk_err, self.n_sim))

        # Inject Explicit Anomalies — 5:100 ratio
        # Anomalies cause proportional degradation, NOT a hard peg to 1.0,
        # so low-risk trajectories can still pass the success threshold.
        anomaly_mask = self.rng.random(self.n_sim) < 0.05   # 5% chance of anomaly (5:100)
        n_anomalies = np.sum(anomaly_mask)
        if n_anomalies > 0:
            # ∆v spikes moderately during anomaly (1.05–1.25×)
            dv_samples[anomaly_mask] *= self.rng.uniform(1.05, 1.25, n_anomalies)
            # TOF extends slightly (1.02–1.10×)
            tof_samples[anomaly_mask] *= self.rng.uniform(1.02, 1.10, n_anomalies)
            # Risk scales proportionally — good trajectories stay below 0.8 threshold
            risk_samples[anomaly_mask] = np.clip(
                risk_samples[anomaly_mask] * self.rng.uniform(1.1, 1.5, n_anomalies),
                0.0, 1.0
            )

        # Clip to physical bounds
        dv_samples   = np.clip(dv_samples,  0.01, 50.0)
        tof_samples  = np.clip(tof_samples, 1.0,  2000.0)
        risk_samples = np.clip(risk_samples, 0.0,  1.0)

        # Success: within constraints
        success_mask = (dv_samples <= max_dv) & (tof_samples <= max_tof) & (risk_samples < 0.8)
        success_rate = float(np.mean(success_mask))

        # Statistics
        mean_dv   = float(np.mean(dv_samples))
        std_dv    = float(np.std(dv_samples))
        mean_tof  = float(np.mean(tof_samples))
        std_tof   = float(np.std(tof_samples))
        mean_risk = float(np.mean(risk_samples))
        std_risk  = float(np.std(risk_samples))
        worst_dv  = float(np.percentile(dv_samples,  95))
        worst_tof = float(np.percentile(tof_samples, 95))
        worst_risk = float(np.percentile(risk_samples, 95))

        # Robustness score: success_rate is the primary driver (80% weight).
        # Variance penalty is small and only activates for highly unstable trajectories.
        cv_dv   = std_dv  / (mean_dv  + 1e-9)
        cv_tof  = std_tof / (mean_tof + 1e-9)
        cv_risk = std_risk / (mean_risk + 1e-9)
        # Normalise CV penalty gently — divide by 12 instead of 6
        variance_penalty = np.clip((cv_dv + cv_tof + cv_risk) / 12.0, 0.0, 0.5)
        robustness = float(np.clip(success_rate * (1.0 - 0.1 * variance_penalty), 0.0, 1.0))

        return MonteCarloResult(
            trajectory_id=traj.id,
            mean_dv=round(mean_dv, 4),
            std_dv=round(std_dv, 4),
            mean_tof=round(mean_tof, 2),
            std_tof=round(std_tof, 2),
            mean_risk=round(mean_risk, 4),
            std_risk=round(std_risk, 4),
            worst_dv=round(worst_dv, 4),
            worst_tof=round(worst_tof, 2),
            worst_risk=round(worst_risk, 4),
            success_rate=round(success_rate, 4),
            robustness=round(robustness, 4),
        )
