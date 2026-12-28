"""GUI 启动入口：日志、异常钩子、主题与主窗口。"""
from __future__ import annotations

import ctypes
import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler

from .paths import AppPaths


def setup_logging(paths: AppPaths) -> logging.Logger:
    paths.ensure()
    logger = logging.getLogger("mouse_it")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(
            paths.logs / "mouse_it.log", maxBytes=512 * 1024, backupCount=2, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


def run_gui(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication, QMessageBox

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("MouseIt")
    app.setOrganizationName("MouseIt")
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MouseIt.CursorStudio.1")
    except Exception:
        pass

    from .core.scheme_service import SchemeService
    from .ui.main_window import MainWindow
    from .ui.style import apply_theme

    paths = AppPaths().ensure()
    logger = setup_logging(paths)

    def excepthook(exc_type, exc, tb):
        logger.error("未处理的异常:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        try:
            QMessageBox.critical(
                None, "出错",
                f"发生未预期的错误：\n{exc}\n\n详细信息已写入日志：\n{paths.logs / 'mouse_it.log'}",
            )
        except Exception:
            pass

    sys.excepthook = excepthook
    apply_theme(app)

    svc = SchemeService(paths)
    app.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        svc.ensure_presets()
    finally:
        app.restoreOverrideCursor()

    win = MainWindow(svc)
    win.show()
    logger.info("MouseIt 启动")
    return app.exec()
