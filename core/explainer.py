"""
explainer.py
Explainable AI module for SpaceNet Navigator.

Generates human-readable justifications for why a trajectory was selected,
comparing it to min-fuel and min-time reference trajectories.
"""

from typing import List, Optional
from core.trajectory_generator import TrajectoryCandidate


class TrajectoryExplainer:
    """
    Generates natural-language explanations for trajectory selection decisions.
    Compares selected trajectory to Pareto extremes (min-fuel, min-time, min-risk).
    """

    def __init__(self):
        self._min_dv_ref:   Optional[TrajectoryCandidate] = None
        self._min_tof_ref:  Optional[TrajectoryCandidate] = None
        self._min_risk_ref: Optional[TrajectoryCandidate] = None

    def set_pareto_front(self, pareto: List[TrajectoryCandidate]):
        """Cache reference trajectories from the Pareto front."""
        if not pareto:
            return
        self._min_dv_ref   = min(pareto, key=lambda t: t.dv_kms)
        self._min_tof_ref  = min(pareto, key=lambda t: t.tof_days)
        self._min_risk_ref = min(pareto, key=lambda t: t.risk_score)

    def explain(self, selected: TrajectoryCandidate) -> str:
        """
        Generate an explanation for the selected trajectory.

        Returns:
            Multi-line explanation string.
        """
        if self._min_dv_ref is None:
            return "No reference trajectories available. Run optimization first."

        lines = []
        lines.append(f"━━━  Trajectory #{selected.id} — AI Explanation  ━━━")
        lines.append("")

        # --- ∆v comparison ---
        min_dv = self._min_dv_ref.dv_kms
        sel_dv = selected.dv_kms
        dv_diff_pct = ((sel_dv - min_dv) / (min_dv + 1e-9)) * 100.0

        if abs(dv_diff_pct) < 1.0:
            lines.append("⛽  Fuel:  This trajectory achieves minimum fuel consumption "
                         f"({sel_dv:.3f} km/s ∆v) — optimal for fuel-constrained missions.")
        elif dv_diff_pct > 0:
            lines.append(f"⛽  Fuel:  Uses {dv_diff_pct:.1f}% more fuel than the minimum-∆v "
                         f"solution ({min_dv:.3f} km/s), but gains advantages in other objectives.")
        else:
            lines.append(f"⛽  Fuel:  Uses {abs(dv_diff_pct):.1f}% less fuel than the reference "
                         f"minimum ({min_dv:.3f} km/s). Excellent for payload-maximization.")

        # --- TOF comparison ---
        min_tof = self._min_tof_ref.tof_days
        sel_tof = selected.tof_days
        tof_diff_pct = ((sel_tof - min_tof) / (min_tof + 1e-9)) * 100.0

        if abs(tof_diff_pct) < 1.0:
            lines.append(f"⏱️  Time:  This is the fastest available trajectory "
                         f"({sel_tof:.1f} days) — ideal for crew missions.")
        elif tof_diff_pct > 0:
            lines.append(f"⏱️  Time:  Takes {tof_diff_pct:.1f}% longer than the minimum-time "
                         f"solution ({min_tof:.1f} days), trading speed for fuel efficiency.")
        else:
            lines.append(f"⏱️  Time:  Arrives {abs(tof_diff_pct):.1f}% faster than reference "
                         f"minimum ({min_tof:.1f} days).")

        # --- Risk comparison ---
        min_risk = self._min_risk_ref.risk_score
        sel_risk = selected.risk_score
        risk_diff_pct = ((sel_risk - min_risk) / (min_risk + 1e-9)) * 100.0
        risk_label = self._risk_label(sel_risk)

        if abs(risk_diff_pct) < 5.0:
            lines.append(f"⚠️  Risk:  {risk_label} risk profile ({sel_risk:.3f}) — "
                         f"near-minimum risk trajectory.")
        elif risk_diff_pct > 0:
            lines.append(f"⚠️  Risk:  {risk_label} risk ({sel_risk:.3f}), "
                         f"{risk_diff_pct:.1f}% higher than minimum-risk trajectory ({min_risk:.3f}).")
        else:
            lines.append(f"⚠️  Risk:  {risk_label} risk ({sel_risk:.3f}), "
                         f"{abs(risk_diff_pct):.1f}% safer than average.")

        # --- Robustness ---
        rob_pct = selected.robustness * 100.0
        rob_label = "Highly robust" if rob_pct > 80 else "Moderately robust" if rob_pct > 50 else "Fragile"
        lines.append(f"🛡️  Robustness:  {rob_label} — {rob_pct:.1f}% of Monte Carlo simulations "
                     f"satisfied all mission constraints.")

        # --- Trade-off summary ---
        lines.append("")
        lines.append("📊  Trade-off Summary:")
        lines.append(self._tradeoff_summary(selected))

        # --- Recommendation ---
        lines.append("")
        lines.append("🤖  AI Recommendation:")
        lines.append(self._recommendation(selected))

        return "\n".join(lines)

    def compare(
        self,
        t1: TrajectoryCandidate,
        t2: TrajectoryCandidate,
    ) -> str:
        """Generate a side-by-side comparison explanation for two trajectories."""
        lines = []
        lines.append(f"📋  Comparison:  Trajectory #{t1.id}  vs  Trajectory #{t2.id}")
        lines.append("")

        # ∆v
        dv_winner = t1.id if t1.dv_kms <= t2.dv_kms else t2.id
        dv_save   = abs(t1.dv_kms - t2.dv_kms)
        lines.append(f"⛽  ∆v:     #{t1.id}={t1.dv_kms:.3f} km/s  |  #{t2.id}={t2.dv_kms:.3f} km/s  "
                     f"→  #{dv_winner} saves {dv_save:.3f} km/s")

        # TOF
        tof_winner = t1.id if t1.tof_days <= t2.tof_days else t2.id
        tof_diff   = abs(t1.tof_days - t2.tof_days)
        lines.append(f"⏱️  TOF:    #{t1.id}={t1.tof_days:.1f} d  |  #{t2.id}={t2.tof_days:.1f} d  "
                     f"→  #{tof_winner} is {tof_diff:.1f} days faster")

        # Risk
        risk_winner = t1.id if t1.risk_score <= t2.risk_score else t2.id
        risk_diff   = abs(t1.risk_score - t2.risk_score)
        lines.append(f"⚠️  Risk:   #{t1.id}={t1.risk_score:.3f}  |  #{t2.id}={t2.risk_score:.3f}  "
                     f"→  #{risk_winner} is {risk_diff:.3f} safer")

        # Robustness
        rob_winner = t1.id if t1.robustness >= t2.robustness else t2.id
        lines.append(f"🛡️  Robustness:  #{t1.id}={t1.robustness*100:.1f}%  |  "
                     f"#{t2.id}={t2.robustness*100:.1f}%  →  #{rob_winner} more robust")

        # Verdict
        lines.append("")
        scores = {t1.id: 0, t2.id: 0}
        scores[dv_winner]   += 1
        scores[tof_winner]  += 1
        scores[risk_winner] += 1
        scores[rob_winner]  += 1
        winner = max(scores, key=scores.get)  # type: ignore
        lines.append(f"🏆  Verdict:  Trajectory #{winner} wins {scores[winner]}/4 criteria overall.")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _risk_label(self, risk: float) -> str:
        if risk < 0.2:   return "Very Low"
        if risk < 0.4:   return "Low"
        if risk < 0.6:   return "Medium"
        if risk < 0.8:   return "High"
        return "Very High"

    def _tradeoff_summary(self, t: TrajectoryCandidate) -> str:
        # Categorize on each objective
        dv_ok  = t.dv_kms     <= (self._min_dv_ref.dv_kms   * 1.10 if self._min_dv_ref  else t.dv_kms)
        tof_ok = t.tof_days   <= (self._min_tof_ref.tof_days * 1.10 if self._min_tof_ref else t.tof_days)
        risk_ok= t.risk_score <= (self._min_risk_ref.risk_score * 1.10 if self._min_risk_ref else t.risk_score)

        goods = []
        if dv_ok:   goods.append("low fuel")
        if tof_ok:  goods.append("fast transit")
        if risk_ok: goods.append("low risk")

        if len(goods) == 3:
            return "  ✅  Best-balance trajectory — near-optimal on all three objectives."
        elif len(goods) == 2:
            return f"  ✅  Strong on {goods[0]} and {goods[1]}; slight compromise on the third objective."
        elif len(goods) == 1:
            return f"  ⚡  Specialized trajectory — excels in {goods[0]} at expense of other factors."
        else:
            return "  ⚠️  Dominated in all objectives — consider removing from shortlist."

    def _recommendation(self, t: TrajectoryCandidate) -> str:
        if t.robustness > 0.80 and t.risk_score < 0.3:
            return ("  This trajectory is highly recommended for crewed missions. High robustness "
                    "ensures mission success even under navigation uncertainties.")
        elif t.dv_kms == (self._min_dv_ref.dv_kms if self._min_dv_ref else t.dv_kms):
            return ("  Best choice for maximum payload delivery — minimizing ∆v leaves more "
                    "propellant margin for orbital insertion and contingencies.")
        elif t.tof_days == (self._min_tof_ref.tof_days if self._min_tof_ref else t.tof_days):
            return ("  Fastest arrival — recommended when time-criticality outweighs fuel cost, "
                    "such as resupply or crew rescue missions.")
        else:
            return ("  Balanced trajectory suitable for standard cargo missions. "
                    "Good trade-off between propellant, transit time, and safety margins.")
