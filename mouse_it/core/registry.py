"""Windows 指针注册表读写（HKCU\\Control Panel\\Cursors）。"""
from __future__ import annotations

import time
import winreg
from dataclasses import dataclass
from typing import Mapping

from ..roles import ROLE_KEYS
from .scheme_string import format_scheme_string, parse_scheme_string

HKCU = winreg.HKEY_CURRENT_USER
HKLM = winreg.HKEY_LOCAL_MACHINE

CURSORS_KEY = r"Control Panel\Cursors"
USER_SCHEMES_KEY = r"Control Panel\Cursors\Schemes"
MACHINE_BASE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors"
MACHINE_SCHEMES_KEY = MACHINE_BASE + r"\Schemes"
MACHINE_DEFAULT_KEY = MACHINE_BASE + r"\Default"

SCHEME_SOURCE_USER = 1
SCHEME_SOURCE_SYSTEM = 2
DEFAULT_DISPLAY_NAME = "@main.cpl,-1020"


@dataclass
class ActiveCursors:
    name: str                      # (默认) 值
    scheme_source: int | None
    values: dict[str, str]         # 17 个角色的原始值（未展开环境变量）
    types: dict[str, int]


def _query(key, name: str):
    try:
        return winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None, None


def read_active_cursors() -> ActiveCursors:
    values: dict[str, str] = {}
    types: dict[str, int] = {}
    with winreg.OpenKey(HKCU, CURSORS_KEY, 0, winreg.KEY_READ) as key:
        name_raw, _ = _query(key, "")
        source, _ = _query(key, "Scheme Source")
        for role in ROLE_KEYS:
            v, t = _query(key, role)
            values[role] = str(v) if v is not None else ""
            types[role] = int(t) if t is not None else winreg.REG_SZ
    return ActiveCursors(
        name=str(name_raw) if name_raw is not None else "",
        scheme_source=int(source) if isinstance(source, int) else None,
        values=values,
        types=types,
    )


def read_user_schemes() -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    try:
        with winreg.OpenKey(HKCU, USER_SCHEMES_KEY, 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, raw, _typ = winreg.EnumValue(key, i)
                except OSError:
                    break
                result[name] = parse_scheme_string(str(raw))
                i += 1
    except FileNotFoundError:
        return {}
    return result


def read_system_schemes() -> dict[str, list[str]]:
    """读取 HKLM 内置方案（只读），解析为 17 槽位。"""
    result: dict[str, list[str]] = {}
    try:
        with winreg.OpenKey(HKLM, MACHINE_SCHEMES_KEY, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            i = 0
            while True:
                try:
                    name, raw, _typ = winreg.EnumValue(key, i)
                except OSError:
                    break
                result[name] = parse_scheme_string(str(raw))
                i += 1
    except FileNotFoundError:
        return {}
    return result


def read_machine_default_template() -> ActiveCursors | None:
    """读取 HKLM 系统默认指针模板（恢复默认时使用）。"""
    try:
        with winreg.OpenKey(HKLM, MACHINE_DEFAULT_KEY, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            name_raw, _ = _query(key, "")
            source, _ = _query(key, "Scheme Source")
            values: dict[str, str] = {}
            types: dict[str, int] = {}
            for role in ROLE_KEYS:
                v, t = _query(key, role)
                values[role] = str(v) if v is not None else ""
                types[role] = int(t) if t is not None else winreg.REG_SZ
    except FileNotFoundError:
        return None
    return ActiveCursors(
        name=str(name_raw) if name_raw is not None else DEFAULT_DISPLAY_NAME,
        scheme_source=int(source) if isinstance(source, int) else SCHEME_SOURCE_SYSTEM,
        values=values,
        types=types,
    )


def write_active(values: Mapping[str, str], display_name: str, source: int) -> None:
    """写入 17 个角色值 + (默认) + Scheme Source。空串同样写入（表示系统默认）。"""
    with winreg.CreateKeyEx(HKCU, CURSORS_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as key:
        for role in ROLE_KEYS:
            v = str(values.get(role, "")).strip()
            typ = winreg.REG_EXPAND_SZ if "%" in v else winreg.REG_SZ
            winreg.SetValueEx(key, role, 0, typ, v)
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(display_name))
        winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, int(source))


def register_user_scheme(name: str, values: Mapping[str, str]) -> None:
    """把方案注册到 HKCU\\...\\Cursors\\Schemes（控制面板下拉可见）。"""
    s = format_scheme_string([str(values.get(k, "")).strip() for k in ROLE_KEYS])
    with winreg.CreateKeyEx(HKCU, USER_SCHEMES_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, s)


def delete_user_scheme(name: str) -> None:
    try:
        with winreg.OpenKey(HKCU, USER_SCHEMES_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass


def snapshot_active() -> dict:
    """当前 HKCU 指针状态的原始快照（用于首次应用前备份）。"""
    active = read_active_cursors()
    return {
        "name": active.name,
        "scheme_source": active.scheme_source,
        "values": dict(active.values),
        "types": dict(active.types),
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
