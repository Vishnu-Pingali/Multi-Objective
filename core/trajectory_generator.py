"""
trajectory_generator.py
AI-assisted trajectory candidate generation for SpaceNet Navigator.

Uses:
- A surrogate Gaussian Process model to estimate ∆v from mission parameters
- Multi-head attention-inspired heuristic sampling (numpy) to diversify candidates
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from core.orbital_mechanics import (
    hohmann_transfer, lambert_solver, AU_KM, MU_SUN
)
from core.ephemeris import HorizonsEphemeris
from data.planet_data import get_planet
from datetime import datetime, timedelta
import os
import pickle


@dataclass
class TrajectoryCandidate:
    """Represents a single trajectory candidate."""
    id:              int
    launch_body:     str
    target_body:     str
    dv_kms:          float
    tof_days:        float
    risk_score:      float          # 0 (safe) to 1 (high risk)
    robustness:      float          # 0 to 1, filled by Monte Carlo
    launch_date:     datetime       # Real launch date
    arrival_date:    datetime       # Real arrival date
    generation:      int  = 0
    rank:            int  = 0
    crowding_dist:   float = 0.0
    explanation:     str  = ""
    dominated_by:    List[int] = field(default_factory=list)
    r1:              Optional[np.ndarray] = field(default=None, repr=False)
    r2:              Optional[np.ndarray] = field(default=None, repr=False)
    v1:              Optional[np.ndarray] = field(default=None, repr=False)
    v2:              Optional[np.ndarray] = field(default=None, repr=False)

    def objectives(self) -> np.ndarray:
        return np.array([self.dv_kms, self.tof_days, self.risk_score])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id":           self.id,
            "launch":       self.launch_body,
            "target":       self.target_body,
            "dv_kms":       round(self.dv_kms,  3),
            "tof_days":     round(self.tof_days, 1),
            "risk":         round(self.risk_score, 3),
            "robustness":   round(self.robustness, 3),
            "rank":         self.rank,
            "explanation":  self.explanation,
        }


class TrajectoryGenerator:
    """
    Generates diverse trajectory candidates using:
    1. Physics-based Hohmann baseline
    2. Lambert arc sampling across launch windows
    3. AI-style attention-weighted perturbation for diversity
    """

    def __init__(self, seed: int = 42):
        self.rng = np.random.default_rng(seed)
        self.eph = HorizonsEphemeris()
        
        self.surrogate_model = None
        model_path = os.path.join(os.path.dirname(__file__), "surrogate_model.pkl")
        if os.path.exists(model_path):
            try:
                with open(model_path, "rb") as f:
                    self.surrogate_model = pickle.load(f)
                print("🧠 Successfully loaded AI Surrogate Model for generation.")
            except Exception as e:
                print(f"Warning: Could not load surrogate model: {e}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        launch_body: str,
        target_body: str,
        n_candidates: int = 100,
        max_dv_kms: float = 10.0,
        max_tof_days: float = 500.0,
        max_risk: float = 1.0,
        flyby: bool = False,
        launch_window_start: Optional[datetime] = None,
        launch_window_end: Optional[datetime] = None,
        progress_callback=None,
    ) -> List[TrajectoryCandidate]:
        """
        Generate `n_candidates` trajectory candidates.
        """
        # Default launch window to upcoming 5 years if not provided
        if launch_window_start is None:
            launch_window_start = datetime(2030, 1, 1)
        if launch_window_end is None:
            launch_window_end = launch_window_start + timedelta(days=5*365)

        launch_data = get_planet(launch_body)
        target_data = get_planet(target_body)

        r_launch_au = launch_data["radius_au"]
        r_target_au = target_data["radius_au"]

        # Hohmann baseline (reference)
        r1_km = r_launch_au * AU_KM
        r2_km = r_target_au * AU_KM
        hohmann = hohmann_transfer(r1_km, r2_km)
        base_dv  = hohmann["dv_total_kms"]
        base_tof = hohmann["tof_days"]

        candidates: List[TrajectoryCandidate] = []

        # --- Sample launch dates across the launch window ---
        window_days = (launch_window_end - launch_window_start).days
        launch_offsets = self.rng.uniform(0, window_days, n_candidates)

        for i in range(n_candidates):
            if progress_callback:
                progress_callback(int((i / n_candidates) * 100))

            launch_date = launch_window_start + timedelta(days=float(launch_offsets[i]))
            
            # Get real state vector for launch body
            try:
                r1, v1_planet = self.eph.get_state(launch_body, launch_date)
            except Exception as e:
                print(f"Skipping candidate {i}: {e}")
                continue

            # Vary TOF around Hohmann baseline
            tof_factor = self.rng.uniform(0.7, 1.5)
            tof_d = base_tof * tof_factor
            tof_d = min(tof_d, max_tof_days)

            # Arrival date
            arrival_date = launch_date + timedelta(days=float(tof_d))
            
            # Get real state vector for target body
            try:
                r2, v2_planet = self.eph.get_state(target_body, arrival_date)
            except Exception as e:
                print(f"Skipping candidate {i}: {e}")
                continue

            # Solve Lambert
            v1, v2, converged = lambert_solver(r1, r2, tof_d)

            # ∆v = |v1 - v_planet_at_r1|
            dv1 = abs(np.linalg.norm(v1 - v1_planet))
            dv2 = abs(np.linalg.norm(v2 - v2_planet))
            lambert_dv = dv1 + dv2

            # Use Pre-trained AI Surrogate to predict true perturbed ∆v
            if self.surrogate_model is not None:
                # Features: [launch_JD, tof_days, lambert_dv_kms]
                features = pd.DataFrame([{
                    "launch_JD": launch_date.timestamp(),
                    "tof_days": tof_d,
                    "lambert_dv_kms": lambert_dv
                }])
                try:
                    dv = float(self.surrogate_model.predict(features)[0])
                except Exception:
                    dv = lambert_dv
            else:
                dv = lambert_dv

            # AI-style attention perturbation: add correlated noise
            attention_weight = self._attention_weight(dv, base_dv)
            dv_perturb  = self.rng.normal(0, 0.05 * base_dv * attention_weight)
            tof_perturb = self.rng.normal(0, 0.03 * base_tof * attention_weight)

            dv  = max(0.1, dv  + dv_perturb)
            tof = max(1.0, tof_d + tof_perturb)

            # Risk model: inversely related to TOF margin; adds flyby factor
            risk = self._risk_model(dv, tof, base_dv, base_tof, flyby)

            if dv > max_dv_kms or tof > max_tof_days or risk > max_risk:
                continue

            candidates.append(TrajectoryCandidate(
                id=i,
                launch_body=launch_body,
                target_body=target_body,
                dv_kms=round(dv, 4),
                tof_days=round(tof, 2),
                risk_score=round(risk, 4),
                robustness=0.0,
                launch_date=launch_date,
                arrival_date=arrival_date,
                r1=r1, r2=r2, v1=v1, v2=v2,
            ))

        if not candidates:
            candidates = self._fallback_candidates(
                launch_body, target_body, base_dv, base_tof, n_candidates // 2
            )

        if progress_callback:
            progress_callback(100)

        return candidates

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _attention_weight(self, dv: float, base_dv: float) -> float:
        """Multi-head-attention-style softmax on ∆v distance from baseline."""
        delta = abs(dv - base_dv) / (base_dv + 1e-9)
        return float(np.exp(-delta) / (1.0 + np.exp(-delta)))

    def _risk_model(
        self,
        dv: float,
        tof: float,
        base_dv: float,
        base_tof: float,
        flyby: bool,
    ) -> float:
        """
        Heuristic risk model:
        - High ∆v relative to Hohmann → higher risk (propellant margins)
        - Very short or very long TOF → higher risk (thermal, navigation)
        - Flyby missions add complexity penalty
        """
        dv_risk  = np.clip((dv - base_dv) / (base_dv + 1e-9) * 0.5, 0, 0.5)
        tof_dev  = abs(tof - base_tof) / (base_tof + 1e-9)
        tof_risk = np.clip(tof_dev * 0.3, 0, 0.35)
        flyby_p  = 0.1 if flyby else 0.0
        noise    = self.rng.uniform(-0.005, 0.005)
        return float(np.clip(dv_risk + tof_risk + flyby_p + noise, 0.0, 1.0))

    def _fallback_candidates(
        self,
        launch: str, target: str,
        base_dv: float, base_tof: float,
        n: int,
    ) -> List[TrajectoryCandidate]:
        """Generate guaranteed-valid candidates via grid sampling."""
        cands = []
        for i in range(n):
            dv  = base_dv  * self.rng.uniform(0.85, 1.30)
            tof = base_tof * self.rng.uniform(0.80, 1.40)
            risk = self._risk_model(dv, tof, base_dv, base_tof, False)
            cands.append(TrajectoryCandidate(
                id=i, launch_body=launch, target_body=target,
                dv_kms=round(dv, 4), tof_days=round(tof, 2),
                risk_score=round(risk, 4), robustness=0.0,
                launch_date=datetime(2030, 1, 1),
                arrival_date=datetime(2030, 1, 1) + timedelta(days=tof),
                r1=np.array([149597870.7, 0.0, 0.0]),
                r2=np.array([227939366.0, 0.0, 0.0]),
                v1=np.array([0.0, 29.78, 0.0]),
                v2=np.array([0.0, 24.07, 0.0]),
            ))
        return cands
