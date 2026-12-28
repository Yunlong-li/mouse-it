"""Windows 指针角色定义（唯一权威来源）。

顺序即注册表 HKCU\\Control Panel\\Cursors\\Schemes 字符串的 17 个槽位顺序，
不要增删或调整顺序。
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoleSpec:
    key: str                     # 注册表值名
    label: str                   # 中文显示名
    hotspot: tuple[int, int]     # 默认热点（32x32 基准）
    ocr_id: int                  # SetSystemCursor 备用 ID


ROLES: tuple[RoleSpec, ...] = (
    RoleSpec("Arrow", "正常选择", (2, 2), 32512),
    RoleSpec("Help", "帮助选择", (2, 2), 32651),
    RoleSpec("AppStarting", "后台运行", (2, 2), 32650),
    RoleSpec("Wait", "忙碌", (16, 16), 32514),
    RoleSpec("Crosshair", "精确选择", (16, 16), 32515),
    RoleSpec("IBeam", "文本选择", (16, 16), 32513),
    RoleSpec("NWPen", "手写", (4, 28), 32631),
    RoleSpec("No", "不可用", (16, 16), 32648),
    RoleSpec("SizeNS", "垂直调整大小", (16, 16), 32645),
    RoleSpec("SizeWE", "水平调整大小", (16, 16), 32644),
    RoleSpec("SizeNWSE", "沿对角线调整大小 1", (16, 16), 32642),
    RoleSpec("SizeNESW", "沿对角线调整大小 2", (16, 16), 32643),
    RoleSpec("SizeAll", "移动", (16, 16), 32646),
    RoleSpec("UpArrow", "候选", (16, 2), 32516),
    RoleSpec("Hand", "链接选择", (10, 2), 32649),
    RoleSpec("Pin", "位置选择", (16, 29), 32671),
    RoleSpec("Person", "个人选择", (16, 16), 32672),
)

ROLE_KEYS: tuple[str, ...] = tuple(r.key for r in ROLES)
ROLE_BY_KEY: dict[str, RoleSpec] = {r.key: r for r in ROLES}

assert len(ROLES) == 17 and "Alternate" not in ROLE_BY_KEY
