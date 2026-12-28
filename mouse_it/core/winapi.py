"""Win32 API 封装（ctypes）：应用系统指针、探测/加载光标文件。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

SPI_SETCURSORS = 0x0057
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02

WM_SETCURSOR = 0x0020
HTCLIENT = 0x0001


class ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


user32.LoadCursorFromFileW.argtypes = [wintypes.LPCWSTR]
user32.LoadCursorFromFileW.restype = wintypes.HANDLE
user32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ICONINFO)]
user32.GetIconInfo.restype = wintypes.BOOL
user32.DestroyCursor.argtypes = [wintypes.HANDLE]
user32.DestroyCursor.restype = wintypes.BOOL
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.LPVOID, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.SetSystemCursor.argtypes = [wintypes.HANDLE, wintypes.DWORD]
user32.SetSystemCursor.restype = wintypes.BOOL
user32.SetCursor.argtypes = [wintypes.HANDLE]
user32.SetCursor.restype = wintypes.HANDLE
user32.CopyIcon.argtypes = [wintypes.HANDLE]
user32.CopyIcon.restype = wintypes.HANDLE
user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadCursorW.restype = wintypes.HANDLE
gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
gdi32.DeleteObject.restype = wintypes.BOOL


def probe_cursor_file(path: Path | str) -> bool:
    """用系统 API 验证光标文件能否被 Windows 加载。"""
    h = user32.LoadCursorFromFileW(str(path))
    if not h:
        return False
    user32.DestroyCursor(h)
    return True


def load_cursor_from_file(path: Path | str) -> int | None:
    h = user32.LoadCursorFromFileW(str(path))
    return int(h) if h else None


def destroy_cursor(hcursor: int) -> None:
    if hcursor:
        user32.DestroyCursor(hcursor)


def get_cursor_hotspot(path: Path | str) -> tuple[int, int] | None:
    """读取系统解析出的光标热点（用于校验生成文件）。"""
    h = user32.LoadCursorFromFileW(str(path))
    if not h:
        return None
    try:
        info = ICONINFO()
        if not user32.GetIconInfo(h, ctypes.byref(info)):
            return None
        try:
            return int(info.xHotspot), int(info.yHotspot)
        finally:
            if info.hbmColor:
                gdi32.DeleteObject(info.hbmColor)
            if info.hbmMask:
                gdi32.DeleteObject(info.hbmMask)
    finally:
        user32.DestroyCursor(h)


def notify_cursors_changed() -> bool:
    """SystemParametersInfo(SPI_SETCURSORS) 重新加载系统指针。"""
    flags = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
    if user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, flags):
        return True
    # 某些系统上 UPDATEINIFILE 会导致失败，退化为仅广播
    return bool(user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, SPIF_SENDCHANGE))


def apply_via_set_system_cursor(role_values: dict[str, str], role_ocr_ids: dict[str, int]) -> bool:
    """会话级降级：用 SetSystemCursor 立即替换当前会话的每个角色（不持久）。
    注意 SetSystemCursor 会接管并销毁传入句柄，成功时不能再 DestroyCursor。"""
    ok = False
    for key, ocr in role_ocr_ids.items():
        path = role_values.get(key, "")
        if path:
            h = user32.LoadCursorFromFileW(path)
        else:
            shared = user32.LoadCursorW(None, ctypes.cast(ctypes.c_void_p(ocr), wintypes.LPCWSTR))
            h = user32.CopyIcon(shared) if shared else None
        if not h:
            continue
        if user32.SetSystemCursor(h, ocr):
            ok = True
        else:
            user32.DestroyCursor(h)
    return ok
