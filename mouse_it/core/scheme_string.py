"""Windows 指针方案字符串（逗号分隔的 17 个槽位）的解析与格式化。"""
from __future__ import annotations

from typing import Sequence

from ..roles import ROLE_KEYS

ROLE_COUNT = len(ROLE_KEYS)  # 17


def parse_scheme_string(raw: str) -> list[str]:
    """解析为 17 槽位列表；忽略尾部多余的资源引用字段（@main.cpl, -1020）。"""
    slots, _ = split_windows_scheme(raw)
    return slots


def split_windows_scheme(raw: str) -> tuple[list[str], list[str]]:
    parts = raw.split(",")
    slots = [p.strip() for p in parts[:ROLE_COUNT]]
    if len(slots) < ROLE_COUNT:
        slots += [""] * (ROLE_COUNT - len(slots))
    tail = [p.strip() for p in parts[ROLE_COUNT:]]
    return slots, tail


def format_scheme_string(values: Sequence[str]) -> str:
    if len(values) != ROLE_COUNT:
        raise ValueError(f"方案字符串必须恰好包含 {ROLE_COUNT} 项，得到 {len(values)}")
    return ",".join(str(v).strip() for v in values)
