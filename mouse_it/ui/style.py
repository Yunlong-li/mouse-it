"""深色主题：调色板 + QSS。"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

QSS = """
* { color: #E6E8EB; font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; font-size: 13px; }
QMainWindow, QWidget#root, QDialog { background: #1E1F22; }
QWidget#leftPanel, QWidget#rightPanel { background: transparent; }
QFrame#header { background: #232529; border-bottom: 1px solid #2F3237; }
QLabel#appTitle { font-size: 19px; font-weight: 600; }
QLabel#appSubtitle { color: #8B919B; font-size: 12px; }
QLabel#sectionLabel { color: #8B919B; font-size: 12px; font-weight: 600; padding: 10px 4px 4px 4px; }
QLabel#caption { color: #8B919B; font-size: 12px; }
QLabel#roleTitle { font-size: 16px; font-weight: 600; }
QLabel#hint { color: #8B919B; font-size: 12px; }
QLabel#badge { background: #1E4620; color: #7EE787; border-radius: 6px; padding: 1px 6px; font-size: 11px; }
QLabel#badgeKind { background: #33363C; color: #A8B0BA; border-radius: 6px; padding: 1px 6px; font-size: 11px; }
QLabel#errorText { color: #FF8A80; }
QPushButton { background: #31343A; border: 1px solid #3D4148; border-radius: 8px; padding: 6px 14px; }
QPushButton:hover { background: #3A3E45; border-color: #4C8DFF; }
QPushButton:pressed { background: #2A2D32; }
QPushButton:disabled { color: #6B717A; background: #2A2C30; border-color: #33363B; }
QPushButton#primary { background: #3B82F6; border: 1px solid #3B82F6; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #4C8DFF; }
QPushButton#primary:disabled { background: #2A3548; border-color: #2A3548; color: #7C8AA3; }
QPushButton#danger { color: #FF8A80; }
QPushButton#small { padding: 3px 10px; font-size: 12px; border-radius: 7px; }
QPushButton#flat { background: transparent; border: none; padding: 2px 4px; color: #6EA8FF; font-size: 12px; }
QPushButton#flat:hover { color: #8FBEFF; }
QFrame#card { background: #2B2D31; border: 1px solid #35383E; border-radius: 12px; }
QFrame#card:hover { border-color: #4A4F58; }
QFrame#card[selected="true"] { border: 1px solid #4C8DFF; background: #2C3340; }
QFrame#schemeRow { background: transparent; border: 1px solid transparent; border-radius: 10px; }
QFrame#schemeRow:hover { background: #2B2E33; }
QFrame#schemeRow[selected="true"] { background: #2A3446; border-color: #3E5A8A; }
QFrame#hoverTest { background: #2B2D31; border: 1px dashed #4A4F58; border-radius: 10px; }
QFrame#separator { background: #33363C; max-height: 1px; min-height: 1px; border: none; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #454A52; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { height: 0; }
QSpinBox, QComboBox, QLineEdit { background: #2B2D31; border: 1px solid #3D4148; border-radius: 6px; padding: 4px 8px; }
QSpinBox:focus, QComboBox:focus, QLineEdit:focus { border-color: #4C8DFF; }
QComboBox QAbstractItemView { background: #2B2D31; border: 1px solid #3D4148; selection-background-color: #2A3446; }
QCheckBox { color: #C7CCD3; spacing: 6px; }
QStatusBar { background: #1A1B1E; color: #9AA0A6; }
QStatusBar::item { border: none; }
QToolTip { background: #14161A; color: #E6E8EB; border: 1px solid #3D4148; padding: 4px 8px; }
QMessageBox { background: #232529; }
QMenu { background: #2B2D31; border: 1px solid #3D4148; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected { background: #2A3446; }
QLabel#toast { background: #2F3A4D; color: #E6E8EB; border: 1px solid #4C8DFF; border-radius: 10px; padding: 10px 22px; font-size: 13px; }
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#1E1F22"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#E6E8EB"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#2B2D31"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#26282C"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#E6E8EB"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#31343A"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#E6E8EB"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#3B82F6"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#14161A"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#E6E8EB"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#7C828C"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#6B717A"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#6B717A"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#6B717A"))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
