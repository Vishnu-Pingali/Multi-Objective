"""
optimization_panel.py
Optimization control panel for SpaceNet Navigator.
Manages background optimization threads and progress display.
"""

import time
from typing import List, Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QProgressBar, QTextEdit,
    QGroupBox, QFrame, QSizePolicy, QComboBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QObject, pyqtSlot
from PyQt6.QtGui import QTextCursor, QColor

from core.trajectory_generator import TrajectoryGenerator, TrajectoryCandidate
from core.optimizer import NSGAIIOptimizer, MOEADOptimizer
from core.monte_carlo import MonteCarloSimulator


# ============================================================
# Worker Threads
# ============================================================

class GeneratorWorker(QObject):
    progress  = pyqtSignal(int)
    log       = pyqtSignal(str)
    finished  = pyqtSignal(list)
    error     = pyqtSignal(str)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config

    @pyqtSlot()
    def run(self):
        try:
            self.log.emit("🚀  Initializing AI trajectory generator...")
            gen = TrajectoryGenerator(seed=42)
            cfg = self.config

            def on_progress(pct: int):
                self.progress.emit(pct)
                if pct % 20 == 0:
                    self.log.emit(f"   Generating candidates... {pct}%")

            candidates = gen.generate(
                launch_body=cfg["launch_body"],
                target_body=cfg["target_body"],
                n_candidates=cfg["n_candidates"],
                max_dv_kms=cfg["max_dv_kms"],
                max_tof_days=cfg["max_tof_days"],
                flyby=cfg.get("flyby", False),
                progress_callback=on_progress,
            )
            self.log.emit(f"✅  Generated {len(candidates)} valid candidates.")
            self.finished.emit(candidates)
        except Exception as e:
            self.error.emit(str(e))


class OptimizerWorker(QObject):
    progress  = pyqtSignal(int, str)
    log       = pyqtSignal(str)
    finished  = pyqtSignal(list)
    error     = pyqtSignal(str)

    def __init__(self, candidates: List[TrajectoryCandidate], config: dict):
        super().__init__()
        self.candidates = candidates
        self.config     = config

    @pyqtSlot()
    def run(self):
        try:
            self.log.emit("⚙️  Starting combined NSGA-II + MOEA/D multi-objective optimization...")
            
            # 1. NSGA-II
            self.log.emit("   → Running Phase 1: NSGA-II (Global Exploration)...")
            opt1 = NSGAIIOptimizer(
                population_size=self.config["population"] // 2,
                n_generations=self.config["generations"],
                seed=42,
            )
            def on_prog_1(pct: int, msg: str):
                self.progress.emit(int(pct * 0.5), f"NSGA-II: {msg}")
            pareto1 = opt1.optimize(self.candidates, progress_callback=on_prog_1)
            
            # 2. MOEA/D
            self.log.emit("   → Running Phase 2: MOEA/D (Local Exploitation)...")
            opt2 = MOEADOptimizer(
                population_size=self.config["population"] // 2,
                n_generations=self.config["generations"],
                seed=42,
            )
            def on_prog_2(pct: int, msg: str):
                self.progress.emit(50 + int(pct * 0.5), f"MOEA/D: {msg}")
            pareto2 = opt2.optimize(self.candidates, progress_callback=on_prog_2)
            
            # 3. Merge and extract final Pareto front
            self.log.emit("   → Merging Pareto Fronts...")
            combined = pareto1 + pareto2
            # Re-sort to find the true non-dominated front of the combined set
            fronts = opt1._fast_non_dominated_sort(combined)
            final_pareto = fronts[0] if fronts else []
            opt1._rank_and_label(final_pareto)
            
            self.log.emit(f"🏁  Optimization complete! Final merged Pareto front: {len(final_pareto)} solutions.")
            self.progress.emit(100, "Done")
            self.finished.emit(final_pareto)
        except Exception as e:
            self.error.emit(str(e))


class MonteCarloWorker(QObject):
    progress  = pyqtSignal(int, str)
    log       = pyqtSignal(str)
    finished  = pyqtSignal(list)
    error     = pyqtSignal(str)

    def __init__(self, pareto: List[TrajectoryCandidate], config: dict):
        super().__init__()
        self.pareto = pareto
        self.config = config

    @pyqtSlot()
    def run(self):
        try:
            self.log.emit(f"🎲  Running Monte Carlo simulation ({self.config['mc_sims']} samples)...")
            mc = MonteCarloSimulator(n_simulations=self.config["mc_sims"])

            def on_progress(pct: int, msg: str):
                self.progress.emit(pct, msg)
                self.log.emit(f"   {msg}")

            results = mc.simulate(
                self.pareto,
                max_dv_kms=self.config["max_dv_kms"],
                max_tof_days=self.config["max_tof_days"],
                progress_callback=on_progress,
            )
            self.log.emit(f"✅  Monte Carlo complete: robustness scores updated.")
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))


# ============================================================
# Optimization Panel
# ============================================================

class OptimizationPanel(QWidget):
    """
    Panel for running trajectory generation, optimization, and Monte Carlo.
    All compute runs in background QThread workers.
    """

    generation_complete = pyqtSignal(list)   # List[TrajectoryCandidate]
    optimization_complete = pyqtSignal(list) # List[TrajectoryCandidate] (Pareto)
    monte_carlo_complete  = pyqtSignal(list) # List[MonteCarloResult]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._config: dict = {}
        self._candidates: List[TrajectoryCandidate] = []
        self._pareto: List[TrajectoryCandidate] = []
        self._thread: Optional[QThread] = None
        self._build_ui()

    def set_config(self, config: dict):
        self._config = config
        launch = config.get("launch_body", "?")
        target = config.get("target_body", "?")
        self.lbl_mission.setText(f"Mission:  {launch}  →  {target} "
                                 f"  |  Max ∆v: {config.get('max_dv_kms', '?')} km/s "
                                 f"  |  Max TOF: {config.get('max_tof_days', '?')} days")
        self._enable_buttons(True)
        self._log("ℹ️  Mission configuration applied. Ready to generate trajectories.")

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        hdr = QLabel("🔬  Optimization Engine")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #00d4ff;")
        layout.addWidget(hdr)

        self.lbl_mission = QLabel("No mission configured. Go to Mission Setup first.")
        self.lbl_mission.setStyleSheet("color: #5ab4e8; font-size: 12px;")
        layout.addWidget(self.lbl_mission)

        # ---- Control buttons ----
        ctrl_grp = QGroupBox("Optimization Controls")
        cg = QGridLayout(ctrl_grp)
        cg.setSpacing(12)

        self.btn_generate = QPushButton("🧠  Generate AI Candidates")
        self.btn_generate.setObjectName("primaryBtn")
        self.btn_generate.setMinimumHeight(44)
        self.btn_generate.setToolTip("Use AI trajectory generator to create initial candidate pool")
        self.btn_generate.clicked.connect(self._run_generation)
        cg.addWidget(self.btn_generate, 0, 0)

        # Algorithm Selector
        from PyQt6.QtWidgets import QComboBox
        algo_layout = QVBoxLayout()
        algo_label = QLabel("Algorithm:")
        algo_label.setStyleSheet("font-size: 10px; color: #5a8ab0; font-weight: 600;")
        self.algo_combo = QComboBox()
        self.algo_combo.addItems(["NSGA-II + MOEA/D (Hybrid)"])
        self.algo_combo.setMinimumHeight(28)
        algo_layout.addWidget(algo_label)
        algo_layout.addWidget(self.algo_combo)
        algo_layout.setSpacing(2)
        
        opt_layout = QVBoxLayout()
        self.btn_optimize = QPushButton("⚙️  Run Optimization")
        self.btn_optimize.setObjectName("primaryBtn")
        self.btn_optimize.setMinimumHeight(44)
        self.btn_optimize.setEnabled(False)
        self.btn_optimize.setToolTip("Run multi-objective evolutionary optimizer on candidates")
        self.btn_optimize.clicked.connect(self._run_optimization)
        opt_layout.addWidget(self.btn_optimize)
        
        opt_container = QWidget()
        opt_container_layout = QHBoxLayout(opt_container)
        opt_container_layout.setContentsMargins(0,0,0,0)
        opt_container_layout.addLayout(algo_layout)
        opt_container_layout.addLayout(opt_layout)
        cg.addWidget(opt_container, 0, 1)

        self.btn_mc = QPushButton("🎲  Run Monte Carlo")
        self.btn_mc.setObjectName("primaryBtn")
        self.btn_mc.setMinimumHeight(44)
        self.btn_mc.setEnabled(False)
        self.btn_mc.setToolTip("Assess trajectory robustness under random perturbations")
        self.btn_mc.clicked.connect(self._run_monte_carlo)
        cg.addWidget(self.btn_mc, 0, 2)

        layout.addWidget(ctrl_grp)

        # ---- Progress ----
        prog_grp = QGroupBox("Progress")
        pg = QVBoxLayout(prog_grp)
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p% — %v")
        pg.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet("color: #3ab870; font-weight: 600; font-size: 12px;")
        pg.addWidget(self.lbl_status)
        layout.addWidget(prog_grp)

        # ---- Stats row ----
        stats_grp = QGroupBox("Session Statistics")
        sg = QHBoxLayout(stats_grp)
        self.lbl_cand_count = self._stat_card("Candidates", "—")
        self.lbl_pareto_count = self._stat_card("Pareto Solutions", "—")
        self.lbl_gen_time = self._stat_card("Gen Time (s)", "—")
        self.lbl_opt_time = self._stat_card("Opt Time (s)", "—")
        for card in [self.lbl_cand_count, self.lbl_pareto_count,
                     self.lbl_gen_time, self.lbl_opt_time]:
            sg.addWidget(card)
        layout.addWidget(stats_grp)

        # ---- Log console ----
        log_grp = QGroupBox("🖥️  Console Log")
        lg = QVBoxLayout(log_grp)
        self.log_console = QTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setMinimumHeight(200)
        self.log_console.setPlaceholderText("Optimization log will appear here...")
        lg.addWidget(self.log_console)

        btn_clear = QPushButton("Clear")
        btn_clear.setFixedWidth(80)
        btn_clear.clicked.connect(self.log_console.clear)
        lc_btns = QHBoxLayout()
        lc_btns.addStretch()
        lc_btns.addWidget(btn_clear)
        lg.addLayout(lc_btns)
        layout.addWidget(log_grp)

        self._enable_buttons(False)
        self._log("⬅️  Configure mission parameters in Mission Setup, then click Apply.")

    def _stat_card(self, label: str, value: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("cardFrame")
        v = QVBoxLayout(frame)
        v.setSpacing(2)
        v.setContentsMargins(10, 8, 10, 8)
        lbl = QLabel(label)
        lbl.setStyleSheet("font-size: 10px; color: #5a8ab0; font-weight: 600; letter-spacing: 1px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val = QLabel(value)
        val.setStyleSheet("font-size: 20px; font-weight: 800; color: #00d4ff;")
        val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val.setObjectName(f"stat_{label}")
        v.addWidget(lbl)
        v.addWidget(val)
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return frame

    def _update_stat(self, card: QFrame, value: str):
        for child in card.children():
            if isinstance(child, QLabel) and child.objectName().startswith("stat_"):
                child.setText(value)

    def _enable_buttons(self, enabled: bool):
        self.btn_generate.setEnabled(enabled)

    def _log(self, msg: str):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_console.append(f"[{ts}]  {msg}")
        self.log_console.moveCursor(QTextCursor.MoveOperation.End)

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def _run_generation(self):
        if not self._config:
            self._log("❌  No mission configured.")
            return
        self._set_running("Generating AI trajectory candidates...")
        self._start_time = time.time()

        self._thread  = QThread()
        self._worker  = GeneratorWorker(self._config)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self.progress_bar.setValue)
        self._worker.log.connect(self._log)
        self._worker.finished.connect(self._on_generation_done)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.start()

    def _on_generation_done(self, candidates):
        elapsed = round(time.time() - self._start_time, 2)
        self._candidates = candidates
        self._update_stat(self.lbl_cand_count, str(len(candidates)))
        self._update_stat(self.lbl_gen_time, str(elapsed))
        self._set_idle(f"Generated {len(candidates)} candidates in {elapsed}s")
        self.btn_optimize.setEnabled(True)
        self.generation_complete.emit(candidates)

    # ------------------------------------------------------------------
    # Optimization
    # ------------------------------------------------------------------

    def _run_optimization(self):
        if not self._candidates:
            self._log("❌  Generate candidates first.")
            return
            
        self._config["algorithm"] = self.algo_combo.currentText()
        
        self._set_running(f"Running {self._config['algorithm']} optimization...")
        self._start_time = time.time()

        self._thread = QThread()
        self._worker = OptimizerWorker(self._candidates, self._config)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(lambda p, m: self.progress_bar.setValue(p))
        self._worker.log.connect(self._log)
        self._worker.finished.connect(self._on_optimization_done)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.start()

    def _on_optimization_done(self, pareto):
        elapsed = round(time.time() - self._start_time, 2)
        self._pareto = pareto
        self._update_stat(self.lbl_pareto_count, str(len(pareto)))
        self._update_stat(self.lbl_opt_time, str(elapsed))
        self._set_idle(f"Optimization complete: {len(pareto)} Pareto solutions in {elapsed}s")
        
        # Background CSV save
        self._save_to_csv(pareto)
        
        self.btn_mc.setEnabled(True)
        self.optimization_complete.emit(pareto)

    def _save_to_csv(self, pareto):
        import os
        import csv
        from datetime import datetime
        results_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")
        os.makedirs(results_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(results_dir, f"pareto_front_{timestamp}.csv")
        try:
            with open(filepath, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Launch Body", "Target Body", "Launch Date", "Arrival Date", "TOF (days)", "Delta-V (km/s)", "Risk Score", "Robustness", "Rank"])
                for t in pareto:
                    writer.writerow([
                        t.id, t.launch_body, t.target_body, 
                        t.launch_date.strftime("%Y-%m-%d"), t.arrival_date.strftime("%Y-%m-%d"),
                        round(t.tof_days, 1), round(t.dv_kms, 3), round(t.risk_score, 3),
                        round(t.robustness, 3), t.rank
                    ])
            self._log(f"💾 Saved Pareto front to {filepath}")
        except Exception as e:
            self._log(f"⚠️ Failed to save CSV: {str(e)}")

    # ------------------------------------------------------------------
    # Monte Carlo
    # ------------------------------------------------------------------

    def _run_monte_carlo(self):
        if not self._pareto:
            self._log("❌  Run optimization first.")
            return
        self._set_running("Running Monte Carlo simulation...")

        self._thread = QThread()
        self._worker = MonteCarloWorker(self._pareto, self._config)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(lambda p, m: self.progress_bar.setValue(p))
        self._worker.log.connect(self._log)
        self._worker.finished.connect(self._on_mc_done)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.start()

    def _on_mc_done(self, results):
        self._set_idle(f"Monte Carlo complete: {len(results)} trajectories analyzed")
        self.monte_carlo_complete.emit(results)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _set_running(self, msg: str):
        self.progress_bar.setValue(0)
        self.lbl_status.setText(f"⏳  {msg}")
        self.lbl_status.setStyleSheet("color: #ffd040; font-weight: 600;")
        self.btn_generate.setEnabled(False)
        self.btn_optimize.setEnabled(False)
        self.btn_mc.setEnabled(False)
        self._log(f"▶  {msg}")

    def _set_idle(self, msg: str):
        self.progress_bar.setValue(100)
        self.lbl_status.setText(f"✅  {msg}")
        self.lbl_status.setStyleSheet("color: #3ab870; font-weight: 600;")
        self.btn_generate.setEnabled(bool(self._config))
        self.btn_optimize.setEnabled(bool(self._candidates))
        self.btn_mc.setEnabled(bool(self._pareto))

    def _on_error(self, err: str):
        self._log(f"❌  ERROR: {err}")
        self.lbl_status.setText(f"❌  Error: {err[:60]}")
        self.lbl_status.setStyleSheet("color: #ff4060; font-weight: 600;")
        self.btn_generate.setEnabled(bool(self._config))
