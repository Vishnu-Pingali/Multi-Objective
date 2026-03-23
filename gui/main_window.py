"""
main_window.py
Main Application Window for SpaceNet Navigator.
Integrates all panels via a tab widget and connects signals/slots.
"""

from typing import List, Optional

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QStatusBar, QFrame, QSizePolicy, QToolBar
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QAction, QIcon

from gui.mission_panel      import MissionPanel
from gui.optimization_panel import OptimizationPanel
from gui.visualization_panel import VisualizationPanel
from gui.results_panel      import ResultsPanel
from gui.dashboard_panel    import DashboardPanel
from gui.benchmark_panel    import BenchmarkPanel
from core.trajectory_generator import TrajectoryCandidate


class SpaceNetMainWindow(QMainWindow):
    """
    Main window of SpaceNet Navigator.

    Tab layout:
        0 — ⚙️ Mission Setup
        1 — 🔬 Optimization
        2 — 🌌 Visualization
        3 — 📋 Results
        4 — 🚀 Dashboard
        5 — 📊 Benchmarks
    """

    def __init__(self):
        super().__init__()
        self._pareto: List[TrajectoryCandidate] = []
        self._config: dict = {}
        self._setup_window()
        self._build_ui()
        self._connect_signals()

    # ------------------------------------------------------------------
    def _setup_window(self):
        self.setWindowTitle("SpaceNet Navigator  —  Multi-Objective Spacecraft Trajectory Synthesis")
        self.setMinimumSize(1280, 780)
        self.resize(1440, 900)

    def _build_ui(self):
        # ---- Central widget ----
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        # ---- Top header bar ----
        header = self._build_header()
        root.addWidget(header)

        # ---- Tab widget ----
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        root.addWidget(self.tabs, 1)

        # Create panels
        self.mission_panel    = MissionPanel()
        self.optim_panel      = OptimizationPanel()
        self.viz_panel        = VisualizationPanel()
        self.results_panel    = ResultsPanel()
        self.dashboard_panel  = DashboardPanel()
        self.benchmark_panel  = BenchmarkPanel()

        self.tabs.addTab(self.mission_panel,   "⚙️  Mission Setup")
        self.tabs.addTab(self.optim_panel,     "🔬  Optimization")
        self.tabs.addTab(self.viz_panel,       "🌌  Visualization")
        self.tabs.addTab(self.results_panel,   "📋  Results")
        self.tabs.addTab(self.dashboard_panel, "🚀  Dashboard")
        self.tabs.addTab(self.benchmark_panel, "📊  Benchmarks")

        # ---- Status bar ----
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("SpaceNet Navigator ready.  Configure a mission to begin  ›  Mission Setup tab")

        self._lbl_pareto_count = QLabel("  Pareto Front: —  ")
        self._lbl_pareto_count.setStyleSheet("color: #5ab4e8; font-size: 11px;")
        self.status_bar.addPermanentWidget(self._lbl_pareto_count)

        self._lbl_version = QLabel("  v1.0  ")
        self._lbl_version.setStyleSheet("color: #3a5a80; font-size: 11px;")
        self.status_bar.addPermanentWidget(self._lbl_version)

    def _build_header(self) -> QFrame:
        frame = QFrame()
        frame.setFixedHeight(56)
        frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #060d1a, stop:0.4 #0a1428, stop:1 #060d1a);
                border-bottom: 1px solid #1a3050;
            }
        """)
        h = QHBoxLayout(frame)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(14)

        # Logo / title
        icon_lbl = QLabel("🛸")
        icon_lbl.setStyleSheet("font-size: 26px;")
        h.addWidget(icon_lbl)

        title_lbl = QLabel("SpaceNet Navigator")
        title_lbl.setStyleSheet(
            "font-size: 18px; font-weight: 900; color: #00d4ff; letter-spacing: 1px;"
        )
        h.addWidget(title_lbl)

        sep = QLabel(" | ")
        sep.setStyleSheet("color: #1e3a5f; font-size: 18px;")
        h.addWidget(sep)

        sub_lbl = QLabel("Hybrid Multi-Objective Spacecraft Trajectory Synthesis")
        sub_lbl.setStyleSheet("font-size: 12px; color: #3a6a96; letter-spacing: 0.5px;")
        h.addWidget(sub_lbl)

        h.addStretch()

        # Quick-nav buttons in header
        for tab_idx, (icon, label, tooltip) in enumerate([
            ("⚙️",  "Setup",   "Mission Setup"),
            ("🔬", "Optimize", "Run Optimization"),
            ("🌌",  "View",    "Visualization"),
            ("📋",  "Results", "Results & Comparison"),
            ("🚀",  "Dashboard","Mission Dashboard"),
            ("📊",  "SOTA",    "Benchmarks vs Baseline"),
        ]):
            btn = QLabel(f" {icon} {label} ")
            btn.setStyleSheet("""
                QLabel { color: #3a6a96; font-size: 11px; font-weight: 600;
                          padding: 4px 10px; border-radius: 4px; }
                QLabel:hover { color: #00d4ff; background: #0d1e38; }
            """)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(tooltip)
            # Capture tab_idx for lambda
            btn.mousePressEvent = (lambda e, idx=tab_idx: self.tabs.setCurrentIndex(idx))
            h.addWidget(btn)

        return frame

    def _connect_signals(self):
        # Mission → Optimization
        self.mission_panel.mission_configured.connect(self._on_mission_configured)

        # Optimization → other panels
        self.optim_panel.generation_complete.connect(self._on_candidates_ready)
        self.optim_panel.optimization_complete.connect(self._on_pareto_ready)
        self.optim_panel.monte_carlo_complete.connect(self._on_mc_ready)

        # Visualization ↔ Results (mutual selection sync)
        self.results_panel.trajectory_selected.connect(self._on_traj_selected_in_results)

    # ------------------------------------------------------------------
    # Signal handlers
    # ------------------------------------------------------------------

    def _on_mission_configured(self, config: dict):
        self._config = config
        self.optim_panel.set_config(config)
        self.viz_panel.set_config(config)
        self.dashboard_panel.set_config(config)
        self.status_bar.showMessage(
            f"Mission configured: {config['launch_body']} → {config['target_body']}  "
            f"|  Max ∆v={config['max_dv_kms']} km/s  |  Max TOF={config['max_tof_days']} days"
        )
        self.tabs.setCurrentIndex(1)   # Jump to optimization tab

    def _on_candidates_ready(self, candidates: list):
        self.status_bar.showMessage(
            f"✅  {len(candidates)} AI trajectory candidates generated. Ready to optimize."
        )

    def _on_pareto_ready(self, pareto: List[TrajectoryCandidate]):
        self._pareto = pareto
        self.viz_panel.update_pareto(pareto)
        self.results_panel.update_pareto(pareto)
        self.dashboard_panel.update_pareto(pareto)
        self.benchmark_panel.update_pareto(pareto)
        self._lbl_pareto_count.setText(f"  Pareto Front: {len(pareto)} solutions  ")
        self.status_bar.showMessage(
            f"✅  Optimization complete.  {len(pareto)} Pareto-optimal trajectories found."
        )
        self.tabs.setCurrentIndex(2)   # Jump to visualization

    def _on_mc_ready(self, mc_results: list):
        # mc_results is List[MonteCarloResult] — merge scores back into TrajectoryCandidate pareto
        mc_lookup = {r.trajectory_id: r for r in mc_results}
        for traj in self._pareto:
            mc = mc_lookup.get(traj.id)
            if mc:
                traj.robustness  = mc.robustness
                traj.risk_score  = mc.mean_risk   # update with MC-averaged risk

        # Completely remove anomalies from Pareto front as requested by user
        self._pareto = [t for t in self._pareto if t.risk_score < 0.8 and t.robustness >= 0.5]

        self.viz_panel.update_pareto(self._pareto)   # refresh 3D + auto-select best
        self.results_panel.update_robustness()
        self.dashboard_panel.update_pareto(self._pareto)
        self._lbl_pareto_count.setText(f"  Pareto Front: {len(self._pareto)} solutions  ")
        self.status_bar.showMessage(
            f"✅  Monte Carlo complete.  Robustness scores updated for {len(mc_results)} trajectories."
        )
        self.tabs.setCurrentIndex(2)   # Switch to visualization

    def _on_traj_selected_in_results(self, traj_id: int):
        self.viz_panel.select_trajectory(traj_id)
        self.dashboard_panel.set_selected_id(traj_id)
        self.tabs.setCurrentIndex(2)   # Switch to visualization
        self.status_bar.showMessage(f"Viewing trajectory #{traj_id} in 3D")

