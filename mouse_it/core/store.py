"""schemes.json 持久化：用户方案、已应用快照、资产路径管理。"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Iterable

from ..paths import AppPaths

SCHEMES_VERSION = 1


class Store:
    def __init__(self, paths: AppPaths):
        self.paths = paths
        self.data = self._load()

    # ------------------------------------------------------------ 基础 IO
    def _default(self) -> dict:
        return {
            "version": SCHEMES_VERSION,
            "presets_version": None,
            "user_schemes": {},
            "applied": None,
        }

    def _load(self) -> dict:
        p = self.paths.schemes_json
        for candidate in (p, p.with_suffix(".json.bak")):
            if candidate.exists():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        base = self._default()
                        base.update(data)
                        return base
                except (OSError, ValueError):
                    continue
        return self._default()

    def save(self) -> None:
        self.paths.ensure()
        p = self.paths.schemes_json
        text = json.dumps(self.data, ensure_ascii=False, indent=2)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(text, encoding="utf-8")
        if p.exists():
            try:
                p.with_suffix(".json.bak").write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
            except OSError:
                pass
        os.replace(tmp, p)

    # ------------------------------------------------------------ 访问器
    @property
    def user_schemes(self) -> dict[str, dict]:
        return self.data.setdefault("user_schemes", {})

    def get_applied(self) -> dict | None:
        return self.data.get("applied")

    def set_applied(self, name: str, registry_name: str, roles: dict[str, str]) -> None:
        self.data["applied"] = {
            "name": name,
            "registry_name": registry_name,
            "roles": {k: v for k, v in roles.items()},
            "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def clear_applied(self) -> None:
        self.data["applied"] = None

    # ------------------------------------------------------------ 资产
    def new_asset(self, ext: str) -> tuple[str, Path]:
        """生成新的资产文件路径（.cur / .ani），返回 (相对路径, 绝对路径)。"""
        self.paths.ensure()
        fname = f"{uuid.uuid4().hex}{ext.lower()}"
        abs_path = self.paths.assets / fname
        rel = self.paths.to_rel(abs_path)
        return rel, abs_path

    def referenced_assets(self) -> set[str]:
        """所有被用户方案 / 已应用快照引用到的资产相对路径。"""
        keep: set[str] = set()
        for scheme in self.user_schemes.values():
            for v in (scheme.get("roles") or {}).values():
                if v:
                    keep.add(v)
        applied = self.get_applied()
        if applied:
            for v in (applied.get("roles") or {}).values():
                if v:
                    keep.add(v)
        return keep

    def gc_assets(self, keep_extra: Iterable[str] = ()) -> int:
        """删除 assets 目录中未被任何方案引用的文件。返回删除数量。"""
        keep = set(self.referenced_assets()) | {k for k in keep_extra if k}
        removed = 0
        if not self.paths.assets.is_dir():
            return 0
        for f in self.paths.assets.iterdir():
            if not f.is_file():
                continue
            rel = self.paths.to_rel(f)
            if rel not in keep:
                try:
                    f.unlink()
                    removed += 1
                except OSError:
                    pass
        return removed
