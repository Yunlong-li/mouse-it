"""应用数据目录（%APPDATA%\\MouseIt）。"""
from __future__ import annotations

import os
from pathlib import Path


def appdata_root() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / "MouseIt"
    return Path.home() / "AppData" / "Roaming" / "MouseIt"


class AppPaths:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else appdata_root()
        self.cursors = self.root / "cursors"
        self.presets = self.cursors / "presets"
        self.assets = self.cursors / "assets"
        self.backup = self.root / "backup"
        self.logs = self.root / "logs"
        self.schemes_json = self.root / "schemes.json"

    def ensure(self) -> "AppPaths":
        for d in (self.cursors, self.presets, self.assets, self.backup, self.logs):
            d.mkdir(parents=True, exist_ok=True)
        return self

    def resolve(self, rel: str) -> Path:
        """把 schemes.json 中的相对路径（POSIX 形式）解析为绝对路径。"""
        if not rel:
            return Path()
        return self.root / Path(*rel.split("/"))

    def to_rel(self, path: Path) -> str:
        """把位于 AppData 根下的绝对路径转为相对 POSIX 形式；否则返回原样绝对路径。"""
        p = Path(path).resolve()
        try:
            return p.relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return str(p)
