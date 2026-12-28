"""首次运行时生成内置预设的 CUR 文件。"""
from __future__ import annotations

from ..cursor.cur_format import CUR_SIZES, build_cur, scale_hotspot
from ..paths import AppPaths
from ..roles import ROLES, ROLE_KEYS
from . import PRESET_DEFS, PRESETS_VERSION
from .base import STYLES, render_role


def preset_roles_rel(preset_id: str) -> dict[str, str]:
    return {k: f"cursors/presets/{preset_id}/{k}.cur" for k in ROLE_KEYS}


def ensure_presets(paths: AppPaths, store) -> bool:
    """确保 5 套预设的 85 个 CUR 文件存在；返回是否修改了 store（需要保存）。"""
    expected = [
        paths.root / rel
        for p in PRESET_DEFS
        for rel in preset_roles_rel(p.id).values()
    ]
    if store.data.get("presets_version") == PRESETS_VERSION and all(f.is_file() for f in expected):
        return False

    for preset in PRESET_DEFS:
        style = STYLES[preset.id]
        out_dir = paths.presets / preset.id
        out_dir.mkdir(parents=True, exist_ok=True)
        for role in ROLES:
            images = [
                (render_role(role.key, style, size), scale_hotspot(role.hotspot, size))
                for size in CUR_SIZES
            ]
            (out_dir / f"{role.key}.cur").write_bytes(build_cur(images))
    store.data["presets_version"] = PRESETS_VERSION
    return True
