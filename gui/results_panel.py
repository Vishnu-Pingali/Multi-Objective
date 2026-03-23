"""
results_panel.py
Results & Comparison Panel for SpaceNet Navigator.
Displays Pareto-optimal solutions in a table, with AI explanations and comparison view.
"""

from typing import List, Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QPushButton, QGroupBox, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QBrush

from core.trajectory_generator import TrajectoryCandidate
from core.explainer import TrajectoryExplainer
from core.gmat_runner import GMATRunner
from gui.styles import get_risk_color, get_robustness_color


class ResultsPanel(QWidget):
    """
    Results panel showing Pareto solutions table, AI explanation, and comparison tool.
    """

    trajectory_selected = pyqtSignal(int)   # emits trajectory id for visualization

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pareto: List[TrajectoryCandidate] = []
        self._explainer = TrajectoryExplainer()
        self._gmat = GMATRunner()
        self._selected_rows: List[int] = []
        self._build_ui()

    def update_pareto(self, pareto: List[TrajectoryCandidate]):
        self._pareto = pareto
        self._explainer.set_pareto_front(pareto)
        self._populate_table()
        self._update_summary_labels()

    def update_robustness(self):
        """Refresh table data after Monte Carlo updates robustness values."""
        self._populate_table()

    # ------------------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        hdr = QLabel("📋  Optimization Results")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #00d4ff;")
        layout.addWidget(hdr)

        # ---- Summary row ----
        sum_row = QHBoxLayout()
        self.lbl_total     = self._mini_card("Pareto Solutions", "—")
        self.lbl_best_dv   = self._mini_card("Best ∆v (km/s)", "—")
        self.lbl_best_tof  = self._mini_card("Best TOF (days)", "—")
        self.lbl_best_risk = self._mini_card("Min Risk", "—")
        for card in [self.lbl_total, self.lbl_best_dv, self.lbl_best_tof, self.lbl_best_risk]:
            sum_row.addWidget(card)
        layout.addLayout(sum_row)

        # ---- Main split ----
        splitter = QSplitter(Qt.Orientation.Vertical)

        # --- Table ---
        table_grp = QGroupBox("Pareto-Optimal Trajectory Solutions")
        tg = QVBoxLayout(table_grp)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "#", "∆v (km/s)", "TOF (days)", "Risk", "Robustness",
            "Launch Date", "Arrival Date", "Rank"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget { alternate-background-color: #0f1828; }
        """)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        tg.addWidget(self.table)

        btn_row = QHBoxLayout()
        self.btn_explain = QPushButton("🤖  Explain Selected")
        self.btn_explain.setEnabled(False)
        self.btn_explain.clicked.connect(self._explain_selected)
        btn_row.addWidget(self.btn_explain)

        self.btn_compare = QPushButton("⚡  Compare Two Trajectories")
        self.btn_compare.setEnabled(False)
        self.btn_compare.clicked.connect(self._compare_selected)
        btn_row.addWidget(self.btn_compare)

        self.btn_view = QPushButton("🌌  View in 3D")
        self.btn_view.setEnabled(False)
        self.btn_view.clicked.connect(self._view_selected)
        btn_row.addWidget(self.btn_view)
        
        self.btn_gmat = QPushButton("🛰️  Validate in GMAT")
        self.btn_gmat.setEnabled(False)
        self.btn_gmat.clicked.connect(self._validate_gmat)
        self.btn_gmat.setStyleSheet("background-color: #1a3050; color: #4fa8d5; font-weight: bold;")
        btn_row.addWidget(self.btn_gmat)

        tg.addLayout(btn_row)
        splitter.addWidget(table_grp)

        # --- AI Explanation + Comparison ----
        bottom_split = QSplitter(Qt.Orientation.Horizontal)

        exp_grp = QGroupBox("🤖  AI Trajectory Explanation")
        eg = QVBoxLayout(exp_grp)
        self.txt_explanation = QTextEdit()
        self.txt_explanation.setReadOnly(True)
        self.txt_explanation.setMinimumHeight(180)
        self.txt_explanation.setPlaceholderText(
            "Select a trajectory and click 'Explain Selected' to see AI reasoning..."
        )
        eg.addWidget(self.txt_explanation)
        bottom_split.addWidget(exp_grp)

        cmp_grp = QGroupBox("📊  Trajectory Comparison")
        cg = QVBoxLayout(cmp_grp)
        self.txt_comparison = QTextEdit()
        self.txt_comparison.setReadOnly(True)
        self.txt_comparison.setMinimumHeight(180)
        self.txt_comparison.setPlaceholderText(
            "Select exactly 2 trajectories, then click 'Compare Two Trajectories'..."
        )
        cg.addWidget(self.txt_comparison)
        bottom_split.addWidget(cmp_grp)

        splitter.addWidget(bottom_split)
        splitter.setSizes([350, 250])
        layout.addWidget(splitter, 1)

    # ------------------------------------------------------------------
    # Table population
    # ------------------------------------------------------------------

    def _populate_table(self):
        self.table.setRowCount(0)
        for t in self._pareto:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            is_anomaly = t.risk_score >= 0.8 or t.robustness < 0.5
            id_str = f"⚠️ {t.id}" if is_anomaly else str(t.id)

            items = [
                (id_str, "#ff3333" if is_anomaly else "#5ab4e8"),
                (f"{t.dv_kms:.3f}", "#00d4ff"),
                (f"{t.tof_days:.1f}", "#c0d4f0"),
                (f"{t.risk_score:.3f}", get_risk_color(t.risk_score)),
                (f"{t.robustness*100:.1f}%", get_robustness_color(t.robustness)),
                (t.launch_date.strftime("%Y-%m-%d"), "#7090a0"),
                (t.arrival_date.strftime("%Y-%m-%d"), "#7090a0"),
                (str(t.rank), "#5a8ab0"),
            ]

            for col, (text, color) in enumerate(items):
                item = QTableWidgetItem(text)
                item.setForeground(QBrush(QColor(color)))
                if is_anomaly:
                    item.setBackground(QBrush(QColor("#3a0a0a"))) # Dark red background for anomalies
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setData(Qt.ItemDataRole.UserRole, t.id)
                self.table.setItem(row, col, item)

    def _update_summary_labels(self):
        if not self._pareto:
            return
        dvs  = [t.dv_kms    for t in self._pareto]
        tofs = [t.tof_days  for t in self._pareto]
        rsks = [t.risk_score for t in self._pareto]

        self._set_card_value(self.lbl_total,     str(len(self._pareto)))
        self._set_card_value(self.lbl_best_dv,   f"{min(dvs):.3f}")
        self._set_card_value(self.lbl_best_tof,  f"{min(tofs):.1f}")
        self._set_card_value(self.lbl_best_risk, f"{min(rsks):.3f}")

    # ------------------------------------------------------------------
    # Selection handling
    # ------------------------------------------------------------------

    def _on_selection_changed(self):
        rows = list(set(idx.row() for idx in self.table.selectedIndexes()))
        n = len(rows)
        self.btn_explain.setEnabled(n == 1)
        self.btn_compare.setEnabled(n == 2)
        self.btn_view.setEnabled(n == 1)
        self.btn_gmat.setEnabled(n == 1)
        self._selected_rows = rows

    def _get_selected_trajectories(self) -> List[TrajectoryCandidate]:
        ids = []
        for row in self._selected_rows:
            item = self.table.item(row, 0)
            if item:
                ids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        return [t for t in self._pareto if t.id in ids]

    def _explain_selected(self):
        trajs = self._get_selected_trajectories()
        if not trajs:
            return
        text = self._explainer.explain(trajs[0])
        self.txt_explanation.setPlainText(text)

    def _compare_selected(self):
        trajs = self._get_selected_trajectories()
        if len(trajs) < 2:
            return
        text = self._explainer.compare(trajs[0], trajs[1])
        self.txt_comparison.setPlainText(text)

    def _view_selected(self):
        trajs = self._get_selected_trajectories()
        if not trajs:
            return
        self.trajectory_selected.emit(trajs[0].id)

    def _validate_gmat(self):
        trajs = self._get_selected_trajectories()
        if not trajs:
            return
        
        cand = trajs[0]
        self.btn_gmat.setText("🔄 Running GMAT...")
        self.btn_gmat.setEnabled(False)
        # In a real app, this should run in a QThread
        is_success, msg, results = self._gmat.validate_trajectory(cand)
        
        current_text = self.txt_explanation.toPlainText()
        header = f"\n\n--- GMAT Validaton Report (Trajectory #{cand.id}) ---\n"
        status = "✅ SUCCESS: " if is_success else "❌ FAILURE: "
        
        self.txt_explanation.setPlainText(current_text + header + status + msg)
        self.btn_gmat.setText("🛰️  Validate in GMAT")
        self.btn_gmat.setEnabled(True)

    # ------------------------------------------------------------------
    # Mini card widgets
    # ------------------------------------------------------------------

    def _mini_card(self, label: str, value: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("cardFrame")
        frame.setFixedHeight(70)
        v = QVBoxLayout(frame)
        v.setSpacing(2)
        v.setContentsMargins(12, 6, 12, 6)

        lbl = QLabel(label)
        lbl.setStyleSheet("font-size: 10px; color: #5a8ab0; font-weight: 600; letter-spacing: 1px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        val = QLabel(value)
        val.setStyleSheet("font-size: 20px; font-weight: 800; color: #00d4ff;")
        val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val.setObjectName(f"card_val_{label}")

        v.addWidget(lbl)
        v.addWidget(val)
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return frame

    def _set_card_value(self, card: QFrame, value: str):
        for child in card.findChildren(QLabel):
            if child.objectName().startswith("card_val_"):
                child.setText(value)
