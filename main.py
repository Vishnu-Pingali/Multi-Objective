"""
main.py
Application entry point for SpaceNet Navigator.

Usage:
    python main.py
"""

import sys
import os

os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-logging"

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(__file__))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt, QCoreApplication
from PyQt6.QtGui import QFont

from gui.styles      import DARK_STYLESHEET
from gui.main_window import SpaceNetMainWindow


def main():
    # High-DPI support (native in PyQt6)


    app = QApplication(sys.argv)
    app.setApplicationName("SpaceNet Navigator")
    app.setApplicationVersion("1.0")
    app.setOrganizationName("SpaceNet")

    # ---- Global font ----
    font = QFont("Segoe UI", 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    # ---- Dark theme ----
    app.setStyleSheet(DARK_STYLESHEET)

    # ---- Launch main window ----
    window = SpaceNetMainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
