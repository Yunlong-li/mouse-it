"""业务编排：应用 / 保存 / 删除 / 恢复默认 / 资产与预设管理。"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from ..paths import AppPaths
from ..presets.builder import ensure_presets, preset_roles_rel
from ..roles import ROLE_BY_KEY, ROLE_KEYS, ROLES
from . import registry
from .store import Store
from .winapi import apply_via_set_system_cursor, notify_cursors_changed, probe_cursor_file


class SchemeError(Exception):
    pass


@dataclass
class ApplyResult:
    ok: bool
    registry_name: str
    warning: str = ""


class SchemeService:
    def __init__(self, paths: AppPaths | None = None):
        self.paths = (paths or AppPaths()).ensure()
        self.store = Store(self.paths)

    # ------------------------------------------------------------ 预设
    def ensure_presets(self) -> None:
        if ensure_presets(self.paths, self.store):
            self.store.save()

    @staticmethod
    def preset_roles(preset_id: str) -> dict[str, str]:
        return preset_roles_rel(preset_id)

    # ------------------------------------------------------------ 路径
    def abs_path(self, rel_or_abs: str) -> Path | None:
        if not rel_or_abs:
            return None
        p = Path(rel_or_abs)
        return p if p.is_absolute() else self.paths.resolve(rel_or_abs)

    def to_rel(self, path: Path | str) -> str:
        return self.paths.to_rel(Path(path))

    def absolute_values(self, roles: Mapping[str, str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for k in ROLE_KEYS:
            p = self.abs_path(roles.get(k, ""))
            out[k] = str(p) if p else ""
        return out

    def _relative_map(self, roles: Mapping[str, str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for k in ROLE_KEYS:
            p = self.abs_path(roles.get(k, ""))
            out[k] = self.paths.to_rel(p) if p else ""
        return out

    # ------------------------------------------------------------ 校验
    def validate_roles(self, abs_values: Mapping[str, str]) -> list[str]:
        errors: list[str] = []
        for key in ROLE_KEYS:
            val = abs_values.get(key, "")
            if not val:
                continue
            label = ROLE_BY_KEY[key].label
            p = Path(val)
            if "," in val:
                errors.append(f"「{label}」路径中不能包含逗号")
            elif not p.is_absolute() or not p.is_file():
                errors.append(f"「{label}」光标文件不存在：{val}")
            elif p.suffix.lower() not in (".cur", ".ani"):
                errors.append(f"「{label}」不是 .cur / .ani 文件")
            elif not probe_cursor_file(p):
                errors.append(f"「{label}」Windows 无法加载该光标文件：{p.name}")
        return errors

    # ------------------------------------------------------------ 备份
    def ensure_initial_backup(self) -> None:
        backup_file = self.paths.backup / "initial_cursors.json"
        if backup_file.exists():
            return
        try:
            snap = registry.snapshot_active()
            backup_file.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    # ------------------------------------------------------------ 应用
    def apply_roles(self, roles: Mapping[str, str], display_name: str, registry_name: str) -> ApplyResult:
        abs_values = self.absolute_values(roles)
        errors = self.validate_roles(abs_values)
        if errors:
            raise SchemeError("无法应用：\n" + "\n".join(errors[:6]))
        self.ensure_initial_backup()
        try:
            registry.register_user_scheme(registry_name, abs_values)
            registry.write_active(abs_values, registry_name, registry.SCHEME_SOURCE_USER)
        except OSError as exc:
            raise SchemeError(f"写入注册表失败：{exc}") from exc

        ok = notify_cursors_changed()
        warning = ""
        if not ok:
            ids = {r.key: r.ocr_id for r in ROLES}
            if apply_via_set_system_cursor(abs_values, ids):
                warning = "系统未刷新指针，已对当前会话临时生效；注销或重新登录后由方案接管。"
            else:
                warning = "系统未刷新指针，重新登录 Windows 后生效。"
        self.store.set_applied(display_name, registry_name, self._relative_map(roles))
        self.store.save()
        return ApplyResult(ok=ok, registry_name=registry_name, warning=warning)

    def _initial_backup_if_default(self) -> dict | None:
        """首次应用前的备份若本身是 Windows 默认状态，恢复时原样还原以获得精确回滚。"""
        f = self.paths.backup / "initial_cursors.json"
        if not f.exists():
            return None
        try:
            snap = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        vals = snap.get("values")
        if not isinstance(vals, dict) or set(vals.keys()) != set(ROLE_KEYS):
            return None
        sysroot = os.path.expandvars("%SystemRoot%").lower().rstrip("\\") + "\\"
        for v in vals.values():
            if not v:
                continue
            if not os.path.expandvars(str(v)).lower().startswith(sysroot):
                return None
        name = str(snap.get("name") or "")
        if name not in ("", "Windows 默认", registry.DEFAULT_DISPLAY_NAME) and not name.startswith("@"):
            return None
        return snap

    def restore_default(self) -> ApplyResult:
        self.ensure_initial_backup()
        snap = self._initial_backup_if_default()
        tpl = registry.read_machine_default_template()
        if snap is not None:
            values = {k: str((snap.get("values") or {}).get(k, "")) for k in ROLE_KEYS}
            display = str(snap.get("name") or registry.DEFAULT_DISPLAY_NAME)
            source = int(snap.get("scheme_source") or registry.SCHEME_SOURCE_SYSTEM)
        elif tpl is not None and any(tpl.values.values()):
            values = dict(tpl.values)
            display = tpl.name or registry.DEFAULT_DISPLAY_NAME
            source = tpl.scheme_source if tpl.scheme_source is not None else registry.SCHEME_SOURCE_SYSTEM
        else:
            values = {k: "" for k in ROLE_KEYS}
            display = registry.DEFAULT_DISPLAY_NAME
            source = registry.SCHEME_SOURCE_SYSTEM
        try:
            registry.write_active(values, display, source)
        except OSError as exc:
            raise SchemeError(f"写入注册表失败：{exc}") from exc
        ok = notify_cursors_changed()
        warning = ""
        if not ok:
            ids = {r.key: r.ocr_id for r in ROLES}
            expanded = {k: (os.path.expandvars(v) if v else "") for k, v in values.items()}
            if apply_via_set_system_cursor(expanded, ids):
                warning = "系统未刷新指针，已对当前会话临时生效；注销或重新登录后生效。"
            else:
                warning = "系统未刷新指针，重新登录 Windows 后生效。"
        self.store.clear_applied()
        self.store.save()
        return ApplyResult(ok=ok, registry_name="Windows 默认", warning=warning)

    # ------------------------------------------------------------ 系统状态
    def system_roles(self) -> dict[str, str]:
        """当前注册表中的 17 个角色值（展开环境变量）。"""
        active = registry.read_active_cursors()
        return {k: (os.path.expandvars(v) if v else "") for k, v in active.values.items()}

    def system_working_roles(self) -> dict[str, str]:
        """当前系统状态映射为工作态（AppData 内的路径转为相对路径）。"""
        out: dict[str, str] = {}
        for k, v in self.system_roles().items():
            if not v:
                out[k] = ""
            else:
                p = Path(v)
                out[k] = self.paths.to_rel(p) if p.is_relative_to(self.paths.root.resolve()) else v
        return out

    def system_display_name(self) -> str:
        try:
            return registry.read_active_cursors().name
        except OSError:
            return ""

    # ------------------------------------------------------------ 用户方案
    def validate_scheme_name(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise SchemeError("方案名称不能为空")
        if len(name) > 40:
            raise SchemeError("方案名称不能超过 40 个字符")
        if any(c in name for c in ',/\\:*?"<>|'):
            raise SchemeError('方案名称不能包含 , / \\ : * ? " < > | 等字符')
        try:
            if name in registry.read_system_schemes():
                raise SchemeError("该名称与系统内置方案重名，请换一个名称")
        except OSError:
            pass
        return name

    def save_user_scheme(self, name: str, roles: Mapping[str, str], overwrite: bool = False) -> str:
        name = self.validate_scheme_name(name)
        if name in self.store.user_schemes and not overwrite:
            raise SchemeError(f"方案「{name}」已存在")
        abs_values = self.absolute_values(roles)
        errors = self.validate_roles(abs_values)
        if errors:
            raise SchemeError("无法保存：\n" + "\n".join(errors[:6]))
        try:
            registry.register_user_scheme(name, abs_values)
        except OSError as exc:
            raise SchemeError(f"写入方案注册表失败：{exc}") from exc
        self.store.user_schemes[name] = {
            "roles": self._relative_map(roles),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.store.save()
        return name

    def delete_user_scheme(self, name: str, keep_extra: tuple[str, ...] = ()) -> None:
        self.store.user_schemes.pop(name, None)
        try:
            registry.delete_user_scheme(name)
        except OSError:
            pass
        self.store.save()
        self.store.gc_assets(keep_extra)
