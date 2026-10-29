"""Khởi tạo QApplication với giao diện tối giống các phần mềm Loop khác."""
from __future__ import annotations

import logging
import os
import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from ..config import APP_NAME
from .style_window import StyleLearningWindow

log = logging.getLogger(__name__)


def _dark_palette(app: QApplication):
    app.setStyle("Fusion")
    p = QPalette()
    c = {QPalette.Window: "#161b22", QPalette.WindowText: "#c9d1d9", QPalette.Base: "#0d1117",
         QPalette.AlternateBase: "#161b22", QPalette.ToolTipBase: "#30363d", QPalette.ToolTipText: "#c9d1d9",
         QPalette.Text: "#c9d1d9", QPalette.Button: "#21262d", QPalette.ButtonText: "#c9d1d9",
         QPalette.BrightText: "#ffffff", QPalette.Highlight: "#1f6feb", QPalette.HighlightedText: "#ffffff",
         QPalette.Link: "#58a6ff", QPalette.PlaceholderText: "#6e7681"}
    for role, col in c.items():
        p.setColor(role, QColor(col))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor("#6e7681"))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#6e7681"))
    app.setPalette(p)
    app.setStyleSheet("QPushButton{padding:5px 10px;border-radius:4px}"
                      "QGroupBox{border:1px solid #30363d;border-radius:6px;margin-top:14px;padding-top:6px}"
                      "QGroupBox::title{subcontrol-origin:margin;left:8px;color:#8b949e}"
                      "QTabBar::tab{padding:7px 16px}")


def run_app() -> int:
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.keymapper=false")
    QApplication.setApplicationName(APP_NAME)
    app = QApplication.instance() or QApplication(sys.argv)
    _dark_palette(app)
    win = StyleLearningWindow()
    win.show()
    win.raise_()
    win.activateWindow()
    log.info("Đã mở cửa sổ AI Style Learning")
    return app.exec()
