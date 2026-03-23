"""
styles.py
PyQt6 dark space-themed stylesheet for SpaceNet Navigator.
"""

DARK_STYLESHEET = """
/* ============================================================
   SpaceNet Navigator — Deep Space Dark Theme
   ============================================================ */

QMainWindow, QDialog, QWidget {
    background-color: #0a0e1a;
    color: #e0e8ff;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}

/* ---- Tab Widget ---- */
QTabWidget::pane {
    border: 1px solid #1e3a5f;
    background: #0d1220;
    border-radius: 6px;
}
QTabBar::tab {
    background: #111827;
    color: #7090b0;
    padding: 10px 22px;
    border: 1px solid #1e3a5f;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
    min-width: 120px;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1a3d6e, stop:1 #0d2040);
    color: #00d4ff;
    border-color: #00d4ff;
    border-bottom: 2px solid #00d4ff;
}
QTabBar::tab:hover:!selected {
    background: #182840;
    color: #90c8e8;
}

/* ---- Group Box ---- */
QGroupBox {
    border: 1px solid #1e3a5f;
    border-radius: 8px;
    margin-top: 18px;
    padding: 10px;
    font-weight: 700;
    color: #5ab4e8;
    background: #0d1828;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    color: #00d4ff;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1px;
}

/* ---- Labels ---- */
QLabel {
    color: #c0d4f0;
}
QLabel#titleLabel {
    font-size: 24px;
    font-weight: 800;
    color: #00d4ff;
    letter-spacing: 2px;
}
QLabel#subtitleLabel {
    font-size: 12px;
    color: #4a8ab8;
    letter-spacing: 1px;
}
QLabel#statusLabel {
    color: #3ab870;
    font-weight: 600;
}

/* ---- Buttons ---- */
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1a4a80, stop:1 #0f2d50);
    color: #a0d4ff;
    border: 1px solid #2a6aaf;
    border-radius: 6px;
    padding: 8px 20px;
    font-weight: 700;
    font-size: 12px;
    letter-spacing: 0.5px;
    min-height: 32px;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #2060a0, stop:1 #143560);
    color: #00d4ff;
    border-color: #00d4ff;
}
QPushButton:pressed {
    background: #0a1e3a;
    border-color: #00a0d0;
}
QPushButton:disabled {
    background: #111827;
    color: #3a4a60;
    border-color: #1a2a40;
}
QPushButton#primaryBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0060c0, stop:1 #003070);
    color: #ffffff;
    border: 1px solid #00a0ff;
    font-size: 13px;
    min-height: 38px;
}
QPushButton#primaryBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0080e0, stop:1 #004090);
    border-color: #40c0ff;
}
QPushButton#dangerBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5a1020, stop:1 #2a0810);
    color: #ff8080;
    border: 1px solid #8a2030;
}
QPushButton#dangerBtn:hover {
    border-color: #ff4060;
    color: #ffb0b0;
}
QPushButton#successBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0a5030, stop:1 #052818);
    color: #40ff90;
    border: 1px solid #1a8050;
}
QPushButton#successBtn:hover {
    border-color: #40ff90;
}

/* ---- ComboBox ---- */
QComboBox {
    background: #111827;
    color: #c0d4f0;
    border: 1px solid #2a4a70;
    border-radius: 5px;
    padding: 6px 10px;
    min-height: 30px;
}
QComboBox:hover { border-color: #00d4ff; }
QComboBox::drop-down {
    border: none;
    width: 28px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #5a9ad0;
    margin-right: 6px;
}
QComboBox QAbstractItemView {
    background: #0d1828;
    color: #c0d4f0;
    border: 1px solid #2a4a70;
    selection-background-color: #1a3a60;
    selection-color: #00d4ff;
}

/* ---- SpinBox / DoubleSpinBox ---- */
QSpinBox, QDoubleSpinBox {
    background: #111827;
    color: #c0d4f0;
    border: 1px solid #2a4a70;
    border-radius: 5px;
    padding: 6px 8px;
    min-height: 30px;
}
QSpinBox:hover, QDoubleSpinBox:hover { border-color: #00d4ff; }
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {
    background: #1a2d4a;
    border: none;
    width: 20px;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background: #1e3d60;
}

/* ---- Progress Bar ---- */
QProgressBar {
    background: #0d1828;
    border: 1px solid #1e3a5f;
    border-radius: 8px;
    height: 18px;
    text-align: center;
    color: #c0d4f0;
    font-weight: 700;
    font-size: 11px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0050b0, stop:0.5 #00a0ff, stop:1 #00d4ff);
    border-radius: 8px;
}

/* ---- Text Edit / Log Console ---- */
QTextEdit, QPlainTextEdit {
    background: #060d1a;
    color: #7abfe8;
    border: 1px solid #1e3a5f;
    border-radius: 6px;
    padding: 8px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 12px;
    selection-background-color: #1a3a60;
}

/* ---- Table Widget ---- */
QTableWidget {
    background: #0a1220;
    color: #c0d4f0;
    gridline-color: #1a2a40;
    border: 1px solid #1e3a5f;
    border-radius: 6px;
    selection-background-color: #1a3a60;
    selection-color: #00d4ff;
    font-size: 12px;
}
QTableWidget::item:hover {
    background: #141e38;
}
QHeaderView::section {
    background: #0d1828;
    color: #5ab4e8;
    border: none;
    border-bottom: 2px solid #00d4ff;
    padding: 8px 10px;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.5px;
}
QHeaderView::section:hover {
    background: #142030;
    color: #00d4ff;
}

/* ---- Scroll Bars ---- */
QScrollBar:vertical {
    background: #0a0e1a;
    width: 10px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #1a3a60;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #2a5a90; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #0a0e1a;
    height: 10px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #1a3a60;
    border-radius: 5px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover { background: #2a5a90; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ---- Slider ---- */
QSlider::groove:horizontal {
    background: #1a2d4a;
    height: 6px;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #00d4ff;
    border: 2px solid #005080;
    width: 16px;
    height: 16px;
    border-radius: 8px;
    margin: -5px 0;
}
QSlider::handle:horizontal:hover {
    background: #40e8ff;
    border-color: #0080c0;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0060c0, stop:1 #00d4ff);
    border-radius: 3px;
}

/* ---- Check Box ---- */
QCheckBox {
    color: #a0c8e8;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #2a4a70;
    border-radius: 3px;
    background: #111827;
}
QCheckBox::indicator:checked {
    background: #0060c0;
    border-color: #00a0ff;
    image: none;
}

/* ---- Status Bar ---- */
QStatusBar {
    background: #060d1a;
    color: #4a8ab8;
    border-top: 1px solid #1a3050;
    font-size: 11px;
}
QStatusBar::item { border: none; }

/* ---- Splitter ---- */
QSplitter::handle {
    background: #1a2840;
}
QSplitter::handle:hover {
    background: #00d4ff;
}

/* ---- Tool Tip ---- */
QToolTip {
    background: #0d1828;
    color: #c0d4f0;
    border: 1px solid #00d4ff;
    padding: 5px 8px;
    border-radius: 4px;
    font-size: 12px;
}

/* ---- Date Edit ---- */
QDateEdit {
    background: #111827;
    color: #c0d4f0;
    border: 1px solid #2a4a70;
    border-radius: 5px;
    padding: 6px 8px;
    min-height: 30px;
}
QDateEdit:hover { border-color: #00d4ff; }
QDateEdit::drop-down { border: none; width: 24px; }
QCalendarWidget QAbstractItemView {
    background: #0d1828;
    color: #c0d4f0;
    selection-background-color: #1a3a60;
}
QCalendarWidget QWidget { background: #0a0e1a; color: #c0d4f0; }

/* ---- Frame / Card ---- */
QFrame#cardFrame {
    background: #0d1828;
    border: 1px solid #1a3050;
    border-radius: 10px;
}
"""


METRIC_CARD_STYLE = """
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #0d1e3a, stop:1 #080f1e);
    border: 1px solid #1e4070;
    border-radius: 10px;
    padding: 10px;
"""

METRIC_VALUE_STYLE = "font-size: 22px; font-weight: 800; color: #00d4ff;"
METRIC_LABEL_STYLE = "font-size: 11px; color: #5a8ab0; letter-spacing: 1px; font-weight: 600;"
METRIC_UNIT_STYLE  = "font-size: 13px; color: #4a7a9a;"


def get_risk_color(risk: float) -> str:
    """Return CSS color string for a risk value 0–1."""
    if risk < 0.2:   return "#40ff90"
    if risk < 0.4:   return "#a0ff40"
    if risk < 0.6:   return "#ffd040"
    if risk < 0.8:   return "#ff8040"
    return "#ff4060"


def get_robustness_color(rob: float) -> str:
    if rob > 0.8:  return "#40ff90"
    if rob > 0.5:  return "#ffd040"
    return "#ff4060"
