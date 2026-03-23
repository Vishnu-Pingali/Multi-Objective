"""
mission_panel.py
Mission Configuration Panel for SpaceNet Navigator.
Allows users to set launch/target bodies, constraints, and load scenarios.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QComboBox, QDoubleSpinBox, QSpinBox,
    QGroupBox, QPushButton, QCheckBox, QDateEdit,
    QFrame, QSizePolicy, QTextEdit
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QFont

from data.planet_data import get_planet_names, get_interplanetary_bodies
from data.mission_scenarios import get_scenario_names, get_scenario, SCENARIOS


class MissionPanel(QWidget):
    """
    Mission configuration panel.
    Emits mission_configured signal with config dict when user is ready.
    """

    mission_configured = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # ---- Header ----
        hdr = QLabel("⚙️  Mission Configuration")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #00d4ff; margin-bottom: 4px;")
        layout.addWidget(hdr)

        desc = QLabel("Configure mission parameters, select origin and destination bodies, "
                      "and set optimization constraints.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #5a8ab0; font-size: 12px; margin-bottom: 8px;")
        layout.addWidget(desc)

        # ---- Bodies ----
        bodies_grp = QGroupBox("Celestial Bodies")
        bg = QGridLayout(bodies_grp)
        bg.setSpacing(12)

        planets = get_interplanetary_bodies()

        bg.addWidget(self._field_label("Launch Body"), 0, 0)
        self.cb_launch = QComboBox()
        self.cb_launch.addItems(planets)
        self.cb_launch.setCurrentText("Earth")
        self.cb_launch.setToolTip("Origin body (departure point)")
        bg.addWidget(self.cb_launch, 0, 1)

        bg.addWidget(self._field_label("Target Body"), 0, 2)
        self.cb_target = QComboBox()
        self.cb_target.addItems(planets)
        self.cb_target.setCurrentText("Mars")
        self.cb_target.setToolTip("Destination body")
        bg.addWidget(self.cb_target, 0, 3)

        bg.addWidget(self._field_label("Launch Date"), 1, 0)
        self.de_launch = QDateEdit(QDate(2026, 11, 15))
        self.de_launch.setCalendarPopup(True)
        self.de_launch.setDisplayFormat("yyyy-MM-dd")
        bg.addWidget(self.de_launch, 1, 1)

        self.chk_flyby = QCheckBox("Enable Flyby")
        self.chk_flyby.setToolTip("Include intermediate flyby maneuver")
        bg.addWidget(self.chk_flyby, 1, 2, 1, 2)

        layout.addWidget(bodies_grp)

        # ---- Constraints ----
        constr_grp = QGroupBox("Mission Constraints")
        cg = QGridLayout(constr_grp)
        cg.setSpacing(12)

        cg.addWidget(self._field_label("Max ∆v (km/s)"), 0, 0)
        self.sb_dv = QDoubleSpinBox()
        self.sb_dv.setRange(0.5, 30.0)
        self.sb_dv.setSingleStep(0.5)
        self.sb_dv.setValue(6.0)
        self.sb_dv.setDecimals(2)
        self.sb_dv.setToolTip("Maximum allowable delta-v budget (km/s)")
        cg.addWidget(self.sb_dv, 0, 1)

        cg.addWidget(self._field_label("Max TOF (days)"), 0, 2)
        self.sb_tof = QSpinBox()
        self.sb_tof.setRange(1, 3000)
        self.sb_tof.setSingleStep(10)
        self.sb_tof.setValue(300)
        self.sb_tof.setToolTip("Maximum time of flight (days)")
        cg.addWidget(self.sb_tof, 0, 3)

        cg.addWidget(self._field_label("Population Size"), 1, 0)
        self.sb_pop = QSpinBox()
        self.sb_pop.setRange(20, 500)
        self.sb_pop.setSingleStep(10)
        self.sb_pop.setValue(80)
        self.sb_pop.setToolTip("NSGA-II population size")
        cg.addWidget(self.sb_pop, 1, 1)

        cg.addWidget(self._field_label("Generations"), 1, 2)
        self.sb_gen = QSpinBox()
        self.sb_gen.setRange(5, 500)
        self.sb_gen.setSingleStep(5)
        self.sb_gen.setValue(50)
        self.sb_gen.setToolTip("Number of evolutionary generations")
        cg.addWidget(self.sb_gen, 1, 3)

        cg.addWidget(self._field_label("Candidates"), 2, 0)
        self.sb_cand = QSpinBox()
        self.sb_cand.setRange(20, 1000)
        self.sb_cand.setSingleStep(20)
        self.sb_cand.setValue(150)
        self.sb_cand.setToolTip("Number of initial AI candidate trajectories")
        cg.addWidget(self.sb_cand, 2, 1)

        cg.addWidget(self._field_label("MC Simulations"), 2, 2)
        self.sb_mc = QSpinBox()
        self.sb_mc.setRange(100, 5000)
        self.sb_mc.setSingleStep(100)
        self.sb_mc.setValue(500)
        self.sb_mc.setToolTip("Monte Carlo simulation count per trajectory")
        cg.addWidget(self.sb_mc, 2, 3)

        layout.addWidget(constr_grp)

        # ---- Scenario Library ----
        scen_grp = QGroupBox("📚  Scenario Library")
        sg = QVBoxLayout(scen_grp)

        sl_row = QHBoxLayout()
        sl_row.addWidget(self._field_label("Load Scenario:"))
        self.cb_scenario = QComboBox()
        self.cb_scenario.addItem("— Select a Predefined Scenario —")
        self.cb_scenario.addItems(get_scenario_names())
        self.cb_scenario.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sl_row.addWidget(self.cb_scenario, 1)

        btn_load = QPushButton("Load →")
        btn_load.setObjectName("primaryBtn")
        btn_load.setFixedWidth(90)
        btn_load.clicked.connect(self._load_scenario)
        btn_load.setToolTip("Load selected scenario parameters")
        sl_row.addWidget(btn_load)
        sg.addLayout(sl_row)

        self.lbl_scenario_desc = QLabel("")
        self.lbl_scenario_desc.setWordWrap(True)
        self.lbl_scenario_desc.setStyleSheet("color: #5a8ab0; font-size: 12px; padding: 4px;")
        sg.addWidget(self.lbl_scenario_desc)
        self.cb_scenario.currentTextChanged.connect(self._on_scenario_hover)

        layout.addWidget(scen_grp)

        # ---- Apply Button ----
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_apply = QPushButton("✅  Apply Mission Configuration")
        self.btn_apply.setObjectName("successBtn")
        self.btn_apply.setMinimumWidth(280)
        self.btn_apply.setMinimumHeight(42)
        self.btn_apply.clicked.connect(self._apply)
        btn_row.addWidget(self.btn_apply)
        layout.addLayout(btn_row)

        layout.addStretch()

    # ------------------------------------------------------------------
    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #7090b0; font-size: 12px; font-weight: 600;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl

    def _load_scenario(self):
        name = self.cb_scenario.currentText()
        if name.startswith("—"):
            return
        try:
            sc = get_scenario(name)
            self.cb_launch.setCurrentText(sc["launch_body"])
            self.cb_target.setCurrentText(sc["target_body"])
            self.sb_dv.setValue(sc["max_dv_kms"])
            self.sb_tof.setValue(sc["max_tof_days"])
            self.chk_flyby.setChecked(sc.get("flyby", False))
        except ValueError:
            pass

    def _on_scenario_hover(self, name: str):
        if name.startswith("—"):
            self.lbl_scenario_desc.setText("")
            return
        try:
            sc = get_scenario(name)
            self.lbl_scenario_desc.setText(sc.get("description", ""))
        except ValueError:
            self.lbl_scenario_desc.setText("")

    def _apply(self):
        config = self.get_config()
        self.mission_configured.emit(config)

    def get_config(self) -> dict:
        return {
            "launch_body":   self.cb_launch.currentText(),
            "target_body":   self.cb_target.currentText(),
            "launch_date":   self.de_launch.date().toString("yyyy-MM-dd"),
            "max_dv_kms":    self.sb_dv.value(),
            "max_tof_days":  self.sb_tof.value(),
            "population":    self.sb_pop.value(),
            "generations":   self.sb_gen.value(),
            "n_candidates":  self.sb_cand.value(),
            "mc_sims":       self.sb_mc.value(),
            "flyby":         self.chk_flyby.isChecked(),
        }
