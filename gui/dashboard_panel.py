"""
dashboard_panel.py
Mission Summary Dashboard for SpaceNet Navigator.
Displays key mission metrics, optimization statistics, and PDF export.
"""

import os
import time
from typing import List, Optional
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QGroupBox, QFrame,
    QSizePolicy, QMessageBox, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor

from core.trajectory_generator import TrajectoryCandidate
from gui.styles import METRIC_CARD_STYLE, METRIC_VALUE_STYLE, METRIC_LABEL_STYLE, get_risk_color


class DashboardPanel(QWidget):
    """
    Mission summary dashboard showing best trajectory cards,
    optimization statistics, and PDF export capability.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pareto: List[TrajectoryCandidate] = []
        self._config: dict = {}
        self._opt_time: float = 0.0
        self._gen_time: float = 0.0
        self._build_ui()

    def set_config(self, config: dict):
        self._config = config
        self._update_mission_info()

    def update_pareto(self, pareto: List[TrajectoryCandidate]):
        self._pareto = pareto
        self._selected_id = None
        self._update_best_cards()
        self._update_stats()

    def set_selected_id(self, traj_id: int):
        self._selected_id = traj_id
        self._highlight_selected()

    # ------------------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        hdr_row = QHBoxLayout()
        hdr = QLabel("🚀  Mission Dashboard")
        hdr.setStyleSheet("font-size: 18px; font-weight: 900; color: #00d4ff; letter-spacing: 1px;")
        hdr_row.addWidget(hdr)
        hdr_row.addStretch()
        self.btn_export = QPushButton("📄  Export PDF Report")
        self.btn_export.setObjectName("successBtn")
        self.btn_export.setMinimumWidth(180)
        self.btn_export.setMinimumHeight(38)
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self._export_pdf)
        hdr_row.addWidget(self.btn_export)
        layout.addLayout(hdr_row)

        # ---- Mission Info ----
        self.mission_info_lbl = QLabel("⬅️  Configure a mission in Mission Setup to begin.")
        self.mission_info_lbl.setStyleSheet(
            "color: #5a8ab0; font-size: 13px; padding: 6px 0;"
        )
        layout.addWidget(self.mission_info_lbl)

        # ---- Best Trajectory Cards ----
        cards_grp = QGroupBox("🏆  Best Trajectory Candidates")
        cg = QGridLayout(cards_grp)
        cg.setSpacing(14)

        self.card_fuel    = self._metric_card("Best Fuel", "—", "km/s ∆v", "#40ff90")
        self.card_time    = self._metric_card("Fastest",   "—", "days",    "#ffd040")
        self.card_safe    = self._metric_card("Safest",    "—", "risk",    "#5ab4e8")
        self.card_balance = self._metric_card("Best Balance", "—", "score", "#c080ff")

        cg.addWidget(self.card_fuel,    0, 0)
        cg.addWidget(self.card_time,    0, 1)
        cg.addWidget(self.card_safe,    0, 2)
        cg.addWidget(self.card_balance, 0, 3)
        layout.addWidget(cards_grp)

        # ---- Optimization Stats ----
        stats_grp = QGroupBox("📊  Optimization Statistics")
        sg = QGridLayout(stats_grp)
        sg.setSpacing(10)

        self.stat_labels = {}
        stats = [
            ("Total Candidates",    "n_candidates",  "—"),
            ("Pareto Solutions",    "n_pareto",      "—"),
            ("Generations Run",     "n_gen",         "—"),
            ("Population Size",     "n_pop",         "—"),
            ("Monte Carlo Sims",    "n_mc",          "—"),
            ("∆v Range (km/s)",     "dv_range",      "—"),
            ("TOF Range (days)",    "tof_range",     "—"),
            ("Analysis Date",       "date",          "—"),
        ]
        for i, (label, key, default) in enumerate(stats):
            row, col = i // 4, (i % 4) * 2
            lbl = QLabel(label + ":")
            lbl.setStyleSheet("color: #5a8ab0; font-size: 11px; font-weight: 600;")
            val = QLabel(default)
            val.setStyleSheet("color: #c0d4f0; font-size: 12px; font-weight: 700;")
            sg.addWidget(lbl, row, col)
            sg.addWidget(val, row, col + 1)
            self.stat_labels[key] = val

        layout.addWidget(stats_grp)

        # ---- Comparison Table (top 5) ----
        compare_grp = QGroupBox("📋  Top Trajectories Summary")
        comp_lay = QVBoxLayout(compare_grp)
        self.comparison_widget = _TrajectoryCompareWidget()
        comp_lay.addWidget(self.comparison_widget)
        layout.addWidget(compare_grp)

        layout.addStretch()

    def _update_mission_info(self):
        cfg = self._config
        if not cfg:
            return
        self.mission_info_lbl.setText(
            f"📡  Mission:  {cfg.get('launch_body', '?')} → {cfg.get('target_body', '?')}  "
            f"|  Max ∆v: {cfg.get('max_dv_kms', '?')} km/s  "
            f"|  Max TOF: {cfg.get('max_tof_days', '?')} days  "
            f"|  Launch: {cfg.get('launch_date', '?')}"
        )

    def _update_best_cards(self):
        if not self._pareto:
            return

        best_dv   = min(self._pareto, key=lambda t: t.dv_kms)
        best_tof  = min(self._pareto, key=lambda t: t.tof_days)
        best_risk = min(self._pareto, key=lambda t: t.risk_score)
        # Balance = normalized sum of all objectives
        import numpy as np
        dvs  = np.array([t.dv_kms    for t in self._pareto])
        tofs = np.array([t.tof_days  for t in self._pareto])
        rsks = np.array([t.risk_score for t in self._pareto])
        scores = (
            (dvs  - dvs.min())  / (dvs.max()  - dvs.min()  + 1e-9) +
            (tofs - tofs.min()) / (tofs.max() - tofs.min() + 1e-9) +
            (rsks - rsks.min()) / (rsks.max() - rsks.min() + 1e-9)
        )
        best_balance = self._pareto[int(np.argmin(scores))]

        self._set_metric_card(self.card_fuel,    f"{best_dv.dv_kms:.3f}",
                              f"km/s ∆v  (#{best_dv.id})", "#40ff90")
        self._set_metric_card(self.card_time,    f"{best_tof.tof_days:.1f}",
                              f"days  (#{best_tof.id})", "#ffd040")
        self._set_metric_card(self.card_safe,    f"{best_risk.risk_score:.3f}",
                              f"risk  (#{best_risk.id})", "#5ab4e8")
        self._set_metric_card(self.card_balance, f"#{best_balance.id}",
                              f"∆v={best_balance.dv_kms:.2f}  TOF={best_balance.tof_days:.0f}d",
                              "#c080ff")

        self.btn_export.setEnabled(True)
        self.comparison_widget.update_data(self._pareto[:5])

    def _update_stats(self):
        cfg = self._config
        if not self._pareto:
            return

        dvs  = [t.dv_kms   for t in self._pareto]
        tofs = [t.tof_days for t in self._pareto]

        self.stat_labels["n_candidates"].setText(str(cfg.get("n_candidates", "—")))
        self.stat_labels["n_pareto"].setText(str(len(self._pareto)))
        self.stat_labels["n_gen"].setText(str(cfg.get("generations", "—")))
        self.stat_labels["n_pop"].setText(str(cfg.get("population", "—")))
        self.stat_labels["n_mc"].setText(str(cfg.get("mc_sims", "—")))
        self.stat_labels["dv_range"].setText(f"{min(dvs):.2f} – {max(dvs):.2f}")
        self.stat_labels["tof_range"].setText(f"{min(tofs):.0f} – {max(tofs):.0f}")
        self.stat_labels["date"].setText(datetime.now().strftime("%Y-%m-%d %H:%M"))

    def _highlight_selected(self):
        """Refresh the comparison table with the selected trajectory highlighted."""
        if not self._pareto:
            return
        sel_id = getattr(self, "_selected_id", None)
        # Put selected trajectory first, then show remaining top-4
        sel = next((t for t in self._pareto if t.id == sel_id), None)
        others = [t for t in self._pareto if t.id != sel_id][:4]
        display = ([sel] + others) if sel else self._pareto[:5]
        self.comparison_widget.update_data(display)

    # ------------------------------------------------------------------
    # PDF Export
    # ------------------------------------------------------------------

    def _export_pdf(self):
        if not self._pareto:
            QMessageBox.warning(self, "No Data", "Run optimization before exporting.")
            return

        default_name = (
            f"SpaceNet_{self._config.get('launch_body','X')}_"
            f"{self._config.get('target_body','X')}_"
            f"{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF Report", default_name, "PDF Files (*.pdf)"
        )
        if not path:
            return

        try:
            from utils.report_generator import generate_pdf_report
            generate_pdf_report(self._pareto, self._config, path, self._selected_id)
            QMessageBox.information(
                self, "Export Complete",
                f"PDF report saved to:\n{path}"
            )
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    # ------------------------------------------------------------------
    # Card helpers
    # ------------------------------------------------------------------

    def _metric_card(self, title: str, value: str, unit: str, color: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("cardFrame")
        frame.setMinimumHeight(100)
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        v = QVBoxLayout(frame)
        v.setSpacing(2)
        v.setContentsMargins(14, 10, 14, 10)

        lbl = QLabel(title.upper())
        lbl.setStyleSheet(f"font-size: 10px; color: {color}; font-weight: 700; letter-spacing: 1px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setObjectName(f"card_lbl_{title}")

        val = QLabel(value)
        val.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {color};")
        val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val.setObjectName(f"card_val_{title}")

        unit_lbl = QLabel(unit)
        unit_lbl.setStyleSheet("font-size: 11px; color: #5a8ab0; font-weight: 600;")
        unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unit_lbl.setObjectName(f"card_unit_{title}")

        v.addWidget(lbl)
        v.addWidget(val)
        v.addWidget(unit_lbl)
        return frame

    def _set_metric_card(self, card: QFrame, value: str, unit: str, color: str):
        for child in card.findChildren(QLabel):
            name = child.objectName()
            if "card_val_" in name:
                child.setText(value)
                child.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {color};")
            elif "card_unit_" in name:
                child.setText(unit)
            elif "card_lbl_" in name:
                child.setStyleSheet(
                    f"font-size: 10px; color: {color}; font-weight: 700; letter-spacing: 1px;"
                )


# ============================================================
# Internal table widget for top-5 comparison
# ============================================================

class _TrajectoryCompareWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("cardFrame")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.table = _make_comparison_table()
        layout.addWidget(self.table)

    def update_data(self, trajs: List[TrajectoryCandidate]):
        self.table.setRowCount(0)
        from PyQt6.QtWidgets import QTableWidgetItem
        from PyQt6.QtGui import QBrush, QColor
        from PyQt6.QtCore import Qt
        from gui.styles import get_risk_color, get_robustness_color

        for t in trajs:
            row = self.table.rowCount()
            self.table.insertRow(row)
            cells = [
                (f"#{t.id}",                   "#5ab4e8"),
                (f"{t.dv_kms:.3f} km/s",       "#00d4ff"),
                (f"{t.tof_days:.1f} d",         "#c0d4f0"),
                (f"{t.risk_score:.3f}",         get_risk_color(t.risk_score)),
                (f"{t.robustness*100:.1f}%",    get_robustness_color(t.robustness)),
            ]
            for col, (text, color) in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setForeground(QBrush(QColor(color)))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, item)


def _make_comparison_table():
    from PyQt6.QtWidgets import QTableWidget, QHeaderView
    t = QTableWidget(0, 5)
    t.setHorizontalHeaderLabels(["Trajectory", "∆v", "TOF", "Risk", "Robustness"])
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    t.setMaximumHeight(200)
    return t
