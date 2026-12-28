"""命令行入口：默认启动 GUI；附带环境检查与无界面操作。"""
from __future__ import annotations

import argparse
import sys


def _check(ui: bool = False) -> int:
    import platform

    print("Python:", sys.version.split()[0], platform.architecture()[0])
    ok = True
    try:
        import PIL

        print("Pillow:", PIL.__version__)
    except Exception as exc:  # noqa: BLE001
        print("Pillow 缺失：", exc)
        ok = False
    try:
        import PySide6

        print("PySide6:", PySide6.__version__)
    except Exception as exc:  # noqa: BLE001
        print("PySide6 缺失：", exc)
        print("请先运行：pip install -r requirements.txt")
        ok = False

    try:
        from .core import registry

        active = registry.read_active_cursors()
        print("注册表可读：当前方案名 =", active.name or "(空)", "| 已读取 17 个角色值")
        print("HKLM 内置指针方案数：", len(registry.read_system_schemes()))
    except Exception as exc:  # noqa: BLE001
        print("注册表读取失败：", exc)
        ok = False

    if ok and ui:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from .core.scheme_service import SchemeService
        from .paths import AppPaths
        from .ui.main_window import MainWindow
        from .ui.style import apply_theme

        app = QApplication.instance() or QApplication([])
        apply_theme(app)
        win = MainWindow(SchemeService(AppPaths()))
        win.show()
        app.processEvents()
        win.close()
        print("UI 冒烟：主窗口构造成功")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mouse_it", description="MouseIt 鼠标指针工坊")
    parser.add_argument("--check", action="store_true", help="检查运行环境（只读，不写数据）")
    parser.add_argument("--ui", action="store_true", help="配合 --check：离屏构造界面做冒烟检查")
    parser.add_argument("--list-presets", action="store_true", help="列出内置预设")
    parser.add_argument("--generate-presets", action="store_true", help="生成内置预设光标文件（不改注册表）")
    parser.add_argument("--apply-preset", metavar="ID", help="命令行应用内置预设（会修改系统指针）")
    parser.add_argument("--restore-default", action="store_true", help="命令行恢复 Windows 默认指针")
    args = parser.parse_args(argv)

    if args.check:
        return _check(ui=args.ui)

    if args.list_presets:
        from .presets import PRESET_DEFS

        for p in PRESET_DEFS:
            print(f"{p.id:10s} {p.label} — {p.description}")
        return 0

    if args.generate_presets:
        from .core.scheme_service import SchemeService
        from .paths import AppPaths

        svc = SchemeService(AppPaths())
        svc.ensure_presets()
        print("内置预设已生成：", svc.paths.presets)
        return 0

    if args.apply_preset:
        from .core.scheme_service import SchemeError, SchemeService
        from .paths import AppPaths
        from .presets import PRESET_BY_ID

        preset = PRESET_BY_ID.get(args.apply_preset)
        if preset is None:
            print("未知预设：", args.apply_preset)
            return 2
        svc = SchemeService(AppPaths())
        svc.ensure_presets()
        try:
            res = svc.apply_roles(svc.preset_roles(preset.id), preset.label, f"MouseIt - {preset.label}")
        except SchemeError as exc:
            print(exc)
            return 1
        print("已应用：", preset.label, "| 系统刷新成功：" , res.ok)
        if res.warning:
            print(res.warning)
        return 0

    if args.restore_default:
        from .core.scheme_service import SchemeError, SchemeService
        from .paths import AppPaths

        svc = SchemeService(AppPaths())
        try:
            res = svc.restore_default()
        except SchemeError as exc:
            print(exc)
            return 1
        print("已恢复 Windows 默认指针 | 系统刷新成功：", res.ok)
        if res.warning:
            print(res.warning)
        return 0

    from .app import run_gui

    return run_gui([])


if __name__ == "__main__":
    sys.exit(main())
