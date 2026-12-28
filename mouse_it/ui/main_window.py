"""主窗口：左侧方案列表、中间 17 个角色卡片、右侧预览与试一试。"""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core import registry
from ..core.scheme_service import ApplyResult, SchemeError, SchemeService
from ..cursor.cur_format import CurError
from ..cursor.image_convert import (
    IMAGE_EXTS,
    NATIVE_EXTS,
    ConvertError,
    import_native_cursor,
    load_source_image,
    make_master,
    master_preview_32,
    patch_hotspot_asset,
    write_cur_from_master,
)
from ..cursor.preview import load_cursor_visual
from ..presets import PRESET_BY_ID, PRESET_DEFS
from ..roles import ROLES, ROLE_BY_KEY, ROLE_KEYS
from .hotspot_dialog import HotspotPickerDialog
from .widgets import (
    CursorPreviewWidget,
    HoverTestArea,
    RoleCard,
    SchemeRow,
    Toast,
    compose_scheme_pixmap,
)

PRESET_PREFIX = "MouseIt - "
CUSTOM_REG_NAME = PRESET_PREFIX + "自定义"
ICON_ROLES = ("Arrow", "Hand", "IBeam", "Wait")


def _make_app_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3B82F6"))
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    pts = [(2, 2), (2, 23.5), (7.6, 18.2), (12.2, 27.2), (15.8, 25.4), (11.3, 16.8), (19, 16.8)]
    poly = QPolygonF([QPointF(10 + x * 2.15, 8 + y * 1.95) for x, y in pts])
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(poly)
    p.end()
    return QIcon(pm)


class MainWindow(QMainWindow):
    def __init__(self, service: SchemeService | None = None):
        super().__init__()
        self.svc = service or SchemeService()
        self._applied: dict | None = self.svc.store.get_applied()

        # 工作态
        self.working_roles: dict[str, str] = {k: "" for k in ROLE_KEYS}
        self.working_kind = "default"        # default | preset | user | custom
        self.working_id = ""
        self.working_name = "Windows 默认"
        self.dirty = False
        self.selected_role = "Arrow"

        self._cards: dict[str, RoleCard] = {}
        self._rows: dict[str, SchemeRow] = {}
        self._img_cache: dict[str, Image.Image | None] = {}
        self._current_visual = None
        self._last_dir = str(Path.home() / "Pictures") if (Path.home() / "Pictures").is_dir() else str(Path.home())

        self.setWindowTitle("MouseIt 鼠标指针工坊")
        self.resize(1220, 800)
        self.setMinimumSize(1080, 700)
        self.setWindowIcon(_make_app_icon())

        self._build_ui()
        self._init_state()
        self._refresh_all()

    # ================================================================ 构建界面
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---------- 顶栏
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(64)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 0, 20, 0)
        hl.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(_make_app_icon().pixmap(32, 32))
        title = QLabel("MouseIt 鼠标指针工坊")
        title.setObjectName("appTitle")
        subtitle = QLabel("自定义 Windows 鼠标指针方案")
        subtitle.setObjectName("appSubtitle")
        hl.addWidget(logo)
        hl.addWidget(title)
        hl.addSpacing(6)
        hl.addWidget(subtitle)
        hl.addStretch(1)
        self.btn_apply = QPushButton("应用到系统")
        self.btn_apply.setObjectName("primary")
        self.btn_apply.setToolTip("把当前指针方案应用到系统（Ctrl+Enter）")
        self.btn_save = QPushButton("保存为方案")
        self.btn_restore = QPushButton("恢复默认")
        self.btn_restore.setToolTip("移除自定义指针，恢复 Windows 默认")
        hl.addWidget(self.btn_apply)
        hl.addWidget(self.btn_save)
        hl.addWidget(self.btn_restore)
        outer.addWidget(header)

        # ---------- 主体
        body = QWidget()
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(16, 14, 16, 12)
        body_lay.setSpacing(14)
        outer.addWidget(body, 1)

        # 左栏：方案列表
        left = QWidget()
        left.setObjectName("leftPanel")
        left.setFixedWidth(240)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        self.left_scroll = QScrollArea()
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.left_content = QWidget()
        self.left_layout = QVBoxLayout(self.left_content)
        self.left_layout.setContentsMargins(2, 0, 4, 6)
        self.left_layout.setSpacing(2)
        self.left_scroll.setWidget(self.left_content)
        ll.addWidget(self.left_scroll, 1)
        left_hint = QLabel("单击方案立即应用 · 右键「我的方案」可删除")
        left_hint.setObjectName("hint")
        left_hint.setWordWrap(True)
        ll.addWidget(left_hint)
        body_lay.addWidget(left)

        # 中栏：角色卡片
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(8)
        top_row = QHBoxLayout()
        self.cur_label = QLabel("当前方案：Windows 默认")
        self.cur_label.setStyleSheet("font-weight: 600; font-size: 15px;")
        self.state_label = QLabel("")
        self.state_label.setObjectName("caption")
        top_row.addWidget(self.cur_label)
        top_row.addSpacing(8)
        top_row.addWidget(self.state_label, 1)
        cl.addLayout(top_row)

        center_scroll = QScrollArea()
        center_scroll.setWidgetResizable(True)
        center_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        grid_wrap = QWidget()
        self.grid = QGridLayout(grid_wrap)
        self.grid.setContentsMargins(0, 0, 8, 8)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        for i, role in enumerate(ROLES):
            card = RoleCard(role)
            card.clicked.connect(self._on_card_clicked)
            card.changeRequested.connect(self._on_change_role)
            card.resetRequested.connect(self._on_reset_role)
            self._cards[role.key] = card
            self.grid.addWidget(card, i // 2, i % 2)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.grid.setRowStretch(len(ROLES) // 2 + 1, 1)
        center_scroll.setWidget(grid_wrap)
        cl.addWidget(center_scroll, 1)
        body_lay.addWidget(center, 1)

        # 右栏：预览
        right = QWidget()
        right.setObjectName("rightPanel")
        right.setFixedWidth(344)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        cap = QLabel("预览")
        cap.setObjectName("sectionLabel")
        rl.addWidget(cap)
        self.preview = CursorPreviewWidget(196)
        rl.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        self.prev_title = QLabel("正常选择")
        self.prev_title.setObjectName("roleTitle")
        self.prev_title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        rl.addWidget(self.prev_title)
        self.prev_info = QLabel("")
        self.prev_info.setObjectName("caption")
        self.prev_info.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.prev_info.setWordWrap(True)
        rl.addWidget(self.prev_info)
        row_btn = QHBoxLayout()
        self.chk_hotspot = QCheckBox("显示热点")
        self.chk_hotspot.setChecked(True)
        row_btn.addWidget(self.chk_hotspot)
        row_btn.addStretch(1)
        self.btn_edit_hs = QPushButton("编辑热点…")
        self.btn_edit_hs.setObjectName("small")
        row_btn.addWidget(self.btn_edit_hs)
        rl.addLayout(row_btn)

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFixedHeight(1)
        rl.addWidget(sep)
        cap2 = QLabel("试一试")
        cap2.setObjectName("sectionLabel")
        rl.addWidget(cap2)
        self.hover_area = HoverTestArea()
        rl.addWidget(self.hover_area)
        tip = QLabel("此处用系统原生方式加载光标文件，效果与应用后一致（ANI 动画同样生效）。")
        tip.setObjectName("hint")
        tip.setWordWrap(True)
        rl.addWidget(tip)
        rl.addStretch(1)
        body_lay.addWidget(right)

        # ---------- 状态栏
        self.status_label = QLabel("")
        self.statusBar().addWidget(self.status_label, 1)
        self.status_label.setContentsMargins(8, 0, 0, 0)

        self.toast = Toast(root)

        # ---------- 信号
        self.btn_apply.clicked.connect(self._on_apply_clicked)
        self.btn_save.clicked.connect(self._on_save_clicked)
        self.btn_restore.clicked.connect(self._on_restore_clicked)
        self.chk_hotspot.toggled.connect(self.preview.set_show_hotspot)
        self.btn_edit_hs.clicked.connect(self._on_edit_hotspot_clicked)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self._on_apply_clicked)

    # ================================================================ 状态初始化
    def _init_state(self) -> None:
        try:
            sys_name = self.svc.system_display_name()
        except OSError:
            sys_name = ""
        applied = self._applied
        kind, wid, name = "custom", "", "系统当前方案"
        if applied and applied.get("registry_name") == sys_name:
            roles = {k: applied.get("roles", {}).get(k, "") for k in ROLE_KEYS}
            name = applied.get("name") or "自定义"
            preset = self._preset_from_registry_name(sys_name)
            if preset is not None:
                kind, wid, name = "preset", preset.id, preset.label
            elif name in self.svc.store.user_schemes and sys_name == name:
                kind, wid, name = "user", name, name
            else:
                kind, wid, name = "custom", "", name
        else:
            if sys_name in ("", registry.DEFAULT_DISPLAY_NAME):
                try:
                    roles = self.svc.system_working_roles()
                except OSError:
                    roles = {k: "" for k in ROLE_KEYS}
                kind, wid, name = "default", "", "Windows 默认"
            else:
                try:
                    roles = self.svc.system_working_roles()
                except OSError:
                    roles = {k: "" for k in ROLE_KEYS}
                preset = self._preset_from_registry_name(sys_name)
                if preset is not None:
                    kind, wid, name = "preset", preset.id, preset.label
                elif sys_name in self.svc.store.user_schemes:
                    kind, wid, name = "user", sys_name, sys_name
                else:
                    kind, wid, name = "custom", "", "系统当前方案"
        self._set_working(kind, wid, name, roles)

    def _set_working(self, kind: str, wid: str, name: str, roles: dict[str, str]) -> None:
        self.working_kind = kind
        self.working_id = wid
        self.working_name = name
        self.working_roles = {k: roles.get(k, "") for k in ROLE_KEYS}
        self.dirty = False

    @staticmethod
    def _preset_from_registry_name(reg_name: str):
        if reg_name and reg_name.startswith(PRESET_PREFIX):
            label = reg_name[len(PRESET_PREFIX):]
            for p in PRESET_DEFS:
                if p.label == label:
                    return p
        return None

    # ================================================================ 派生信息
    def _registry_name(self) -> str:
        if self.working_kind == "preset":
            return PRESET_PREFIX + self.working_name
        if self.working_kind == "user":
            return self.working_name
        if self.working_kind == "default":
            return registry.DEFAULT_DISPLAY_NAME
        return CUSTOM_REG_NAME

    def _display_name(self) -> str:
        if self.working_kind == "default":
            return "Windows 默认"
        if self.working_kind in ("preset", "user"):
            return self.working_name
        return "自定义" if self.working_name in ("系统当前方案", "自定义") else self.working_name

    def _current_key(self) -> str:
        if self.working_kind == "default":
            return "default"
        if self.working_kind == "preset":
            return f"preset:{self.working_id}"
        if self.working_kind == "user":
            return f"user:{self.working_id}"
        return ""

    def _applied_matches_system(self) -> bool:
        ap = self._applied
        if not ap:
            return False
        try:
            return self.svc.system_display_name() == ap.get("registry_name")
        except OSError:
            return False

    def _applied_key(self) -> str:
        if not self._applied_matches_system():
            return ""
        ap = self._applied
        rn = ap.get("registry_name", "")
        name = ap.get("name", "")
        preset = self._preset_from_registry_name(rn)
        if preset is not None:
            return f"preset:{preset.id}"
        if rn == name and name in self.svc.store.user_schemes:
            return f"user:{name}"
        return ""

    # ================================================================ 刷新界面
    def _refresh_all(self) -> None:
        self._rebuild_left()
        self._refresh_cards()
        self._refresh_preview()
        self._refresh_header()
        self._refresh_hover_area()

    def _preview_img_of(self, abs_path: Path | None) -> Image.Image | None:
        if abs_path is None:
            return None
        key = str(abs_path)
        if key not in self._img_cache:
            self._img_cache[key] = load_cursor_visual(abs_path).image
        return self._img_cache[key]

    def _make_icon_for_roles(self, roles: dict[str, str], fallback_to_system: bool = False) -> QPixmap:
        imgs: list[Image.Image | None] = []
        for rk in ICON_ROLES:
            rel = roles.get(rk, "")
            if rel:
                imgs.append(self._preview_img_of(self.svc.abs_path(rel)))
            elif fallback_to_system:
                imgs.append(self._system_default_image(rk))
            else:
                imgs.append(None)
        return compose_scheme_pixmap(imgs)

    def _system_default_image(self, role_key: str) -> Image.Image | None:
        cache_key = f"system:{role_key}"
        if cache_key in self._img_cache:
            return self._img_cache[cache_key]
        img = None
        sysroot = os.environ.get("SystemRoot", r"C:\Windows")
        names = {
            "Arrow": ("aero_arrow.cur",),
            "Hand": ("aero_link.cur", "aero_hand.cur"),
            "IBeam": ("aero_text.cur",),
            "Wait": ("aero_busy.ani", "aero_working.ani"),
        }.get(role_key, ())
        for n in names:
            p = Path(sysroot) / "Cursors" / n
            if p.is_file():
                img = load_cursor_visual(p).image
                if img is not None:
                    break
        self._img_cache[cache_key] = img
        return img

    def _rebuild_left(self) -> None:
        while self.left_layout.count():
            item = self.left_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._rows.clear()
        applied_key = self._applied_key()
        current_key = self._current_key()

        def add_section(text: str) -> None:
            lbl = QLabel(text)
            lbl.setObjectName("sectionLabel")
            self.left_layout.addWidget(lbl)

        def add_row(row: SchemeRow) -> None:
            row.clicked.connect(self._on_scheme_row_clicked)
            row.deleteRequested.connect(self._on_delete_scheme)
            row.set_selected(row.key == current_key)
            row.set_applied(row.key == applied_key)
            self._rows[row.key] = row
            self.left_layout.addWidget(row)

        # Windows 默认
        add_row(SchemeRow("default", "Windows 默认",
                          self._make_icon_for_roles({}, fallback_to_system=True),
                          tooltip="移除自定义指针，恢复 Windows 默认"))

        add_section("内置预设")
        for preset in PRESET_DEFS:
            roles = self.svc.preset_roles(preset.id)
            add_row(SchemeRow(f"preset:{preset.id}", preset.label,
                              self._make_icon_for_roles(roles),
                              tooltip=preset.description + " · 单击立即应用"))

        add_section("我的方案")
        if not self.svc.store.user_schemes:
            empty = QLabel("还没有保存的方案\n调整指针后点击「保存为方案」")
            empty.setObjectName("hint")
            empty.setContentsMargins(10, 4, 4, 4)
            self.left_layout.addWidget(empty)
        for name, scheme in self.svc.store.user_schemes.items():
            roles = scheme.get("roles") or {}
            add_row(SchemeRow(f"user:{name}", name, self._make_icon_for_roles(roles),
                              tooltip="右键可删除 · 单击立即应用", is_user=True))
        self.left_layout.addStretch(1)

    def _describe_role(self, rel: str, visual) -> tuple[str, bool, str]:
        """返回 (徽标文字, 是否默认样式, 来源描述)。"""
        if not rel:
            return "默认", True, "系统默认"
        if visual.kind == "missing":
            return "丢失", False, "文件缺失或损坏"
        name = Path(rel).name
        if rel.startswith("cursors/presets/"):
            return "预设", False, name
        if rel.startswith("cursors/assets/"):
            ext = Path(rel).suffix.lower()
            detail = f" · {visual.detail}" if visual.detail else ""
            if ext == ".ani":
                return "ANI", False, f"自定义 ANI 动画{detail}"
            return "CUR", False, f"自定义图片{detail}"
        return "系统", False, name

    def _refresh_cards(self) -> None:
        for role in ROLES:
            rel = self.working_roles.get(role.key, "")
            visual = load_cursor_visual(self.svc.abs_path(rel), role.hotspot)
            badge, is_default, source = self._describe_role(rel, visual)
            card = self._cards[role.key]
            card.update_visual(visual, source, badge, is_default)
            card.btn_reset.setEnabled(bool(rel))
            card.set_selected(role.key == self.selected_role)

    def _refresh_preview(self) -> None:
        role = ROLE_BY_KEY[self.selected_role]
        rel = self.working_roles.get(role.key, "")
        abs_p = self.svc.abs_path(rel)
        visual = load_cursor_visual(abs_p, role.hotspot)
        self._current_visual = visual
        self.preview.set_visual(visual, self.chk_hotspot.isChecked())
        self.prev_title.setText(role.label)
        if visual.kind == "empty":
            info = "系统默认指针（未自定义）"
        elif visual.kind == "missing":
            info = "光标文件缺失或损坏"
        else:
            info = f"热点 ({visual.hotspot[0]}, {visual.hotspot[1]}) · 32×32 基准"
            if visual.detail:
                info += f" · {visual.detail}"
        self.prev_info.setText(info)
        self.btn_edit_hs.setEnabled(visual.kind == "cur" and abs_p is not None and abs_p.suffix.lower() == ".cur")

    def _refresh_header(self) -> None:
        self.cur_label.setText(f"当前方案：{self._display_name()}")
        if self.dirty:
            self.state_label.setText("● 有未应用的更改")
            self.state_label.setStyleSheet("color: #F0B429;")
            self.btn_apply.setText("应用到系统 *")
        elif self.working_kind == "default":
            self.state_label.setText("● 系统默认")
            self.state_label.setStyleSheet("color: #8B919B;")
            self.btn_apply.setText("应用到系统")
        elif self._applied_matches_system():
            self.state_label.setText("● 已应用到系统")
            self.state_label.setStyleSheet("color: #7EE787;")
            self.btn_apply.setText("应用到系统")
        else:
            self.state_label.setText("○ 未应用")
            self.state_label.setStyleSheet("color: #8B919B;")
            self.btn_apply.setText("应用到系统")
        self.status_label.setText(self._status_text())

    def _status_text(self) -> str:
        if self._applied_matches_system() and self._applied:
            ap = self._applied
            return f"系统当前：{ap.get('registry_name', '')} · 上次应用 {ap.get('at', '')}"
        try:
            name = self.svc.system_display_name() or "Windows 默认"
        except OSError:
            name = "Windows 默认"
        return f"系统当前：{name}"

    def _refresh_hover_area(self) -> None:
        rel = self.working_roles.get("Arrow", "")
        abs_p = self.svc.abs_path(rel)
        self.hover_area.set_cursor_file(str(abs_p) if abs_p and abs_p.is_file() else None)

    # ================================================================ 交互：选择/应用
    def _maybe_discard_dirty(self) -> bool:
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("未应用的更改")
        box.setText("当前方案有未应用的更改。\n切换方案将丢弃这些更改，是否继续？")
        btn_discard = box.addButton("放弃更改", QMessageBox.ButtonRole.DestructiveRole)
        btn_cancel = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_cancel)
        box.exec()
        return box.clickedButton() is btn_discard

    def _on_scheme_row_clicked(self, key: str) -> None:
        same = key == self._current_key() and not self.dirty
        if not same and not self._maybe_discard_dirty():
            return
        if key == "default":
            self._do_restore_default()
        elif key.startswith("preset:"):
            self._load_preset(key.split(":", 1)[1])
        elif key.startswith("user:"):
            self._load_user_scheme(key.split(":", 1)[1])

    def _load_preset(self, preset_id: str) -> None:
        preset = PRESET_BY_ID.get(preset_id)
        if preset is None:
            return
        self._set_working("preset", preset.id, preset.label, self.svc.preset_roles(preset.id))
        self._apply_and_notify()

    def _load_user_scheme(self, name: str) -> None:
        scheme = self.svc.store.user_schemes.get(name)
        if scheme is None:
            self._refresh_all()
            return
        roles = {k: (scheme.get("roles") or {}).get(k, "") for k in ROLE_KEYS}
        self._set_working("user", name, name, roles)
        self._apply_and_notify()

    def _apply_and_notify(self) -> bool:
        if self.working_kind == "default":
            self._do_restore_default()
            return True
        try:
            res = self.svc.apply_roles(self.working_roles, self._display_name(), self._registry_name())
        except SchemeError as exc:
            QMessageBox.warning(self, "应用失败", str(exc))
            return False
        self._applied = self.svc.store.get_applied()
        self.dirty = False
        self._refresh_all()
        self._after_apply(res, f"已应用「{self._display_name()}」")
        return True

    def _after_apply(self, res: ApplyResult, toast_text: str) -> None:
        self.toast.show_message(toast_text)
        if res.warning:
            QMessageBox.information(self, "提示", res.warning)

    def _do_restore_default(self) -> None:
        try:
            res = self.svc.restore_default()
        except SchemeError as exc:
            QMessageBox.warning(self, "恢复默认失败", str(exc))
            return
        self._applied = None
        try:
            roles = self.svc.system_working_roles()
        except OSError:
            roles = {k: "" for k in ROLE_KEYS}
        self._set_working("default", "", "Windows 默认", roles)
        self.dirty = False
        self._refresh_all()
        self._after_apply(res, "已恢复 Windows 默认指针")

    def _on_apply_clicked(self) -> None:
        if self.working_kind == "default":
            self._do_restore_default()
        else:
            self._apply_and_notify()

    def _on_restore_clicked(self) -> None:
        ret = QMessageBox.question(
            self, "恢复 Windows 默认",
            "将移除自定义指针并恢复 Windows 默认。\n已保存的方案不会被删除，之后可以再次应用。\n\n确定继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ret != QMessageBox.StandardButton.Yes:
            return
        self._do_restore_default()

    # ================================================================ 交互：编辑
    def _on_card_clicked(self, role_key: str) -> None:
        self.selected_role = role_key
        self._refresh_cards()
        self._refresh_preview()

    def _mark_edited(self) -> None:
        if self.working_kind in ("default", "preset"):
            self.working_kind = "custom"
            self.working_id = ""
            self.working_name = "自定义"
        self.dirty = True

    def _assign_role(self, role_key: str, rel: str) -> None:
        self.working_roles[role_key] = rel
        self._mark_edited()
        self._gc_assets()
        self._refresh_all()

    def _gc_assets(self) -> None:
        keep = [v for v in self.working_roles.values() if v]
        try:
            self.svc.store.gc_assets(keep_extra=keep)
        except OSError:
            pass

    def _on_reset_role(self, role_key: str) -> None:
        if not self.working_roles.get(role_key):
            return
        self.working_roles[role_key] = ""
        self._mark_edited()
        self._gc_assets()
        self._refresh_all()

    def _on_change_role(self, role_key: str) -> None:
        role = ROLE_BY_KEY[role_key]
        flt = (
            "光标与图片 (*.cur *.ani *.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico);;"
            "光标文件 (*.cur *.ani);;"
            "图片 (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico);;"
            "所有文件 (*.*)"
        )
        path, _ = QFileDialog.getOpenFileName(self, f"为「{role.label}」选择光标", self._last_dir, flt)
        if not path:
            return
        p = Path(path)
        self._last_dir = str(p.parent)
        ext = p.suffix.lower()
        try:
            if ext in NATIVE_EXTS:
                rel, abs_dst = self.svc.store.new_asset(ext)
                import_native_cursor(p, abs_dst)
            elif ext in IMAGE_EXTS:
                src_img = load_source_image(p)

                def preview_cb(fit: str) -> Image.Image:
                    return master_preview_32(make_master(src_img, fit))

                first_master = make_master(src_img, "contain")
                dlg = HotspotPickerDialog(
                    master_preview_32(first_master), role.hotspot, role.label, parent=self,
                    default_hotspot=role.hotspot, with_fit=True, preview_callback=preview_cb,
                )
                if dlg.exec() != QDialog.DialogCode.Accepted:
                    return
                hs = dlg.hotspot()
                fit = dlg.fit_mode()
                master = first_master if fit == "contain" else make_master(src_img, fit)
                rel, abs_dst = self.svc.store.new_asset(".cur")
                write_cur_from_master(master, hs, abs_dst)
            else:
                QMessageBox.warning(self, "不支持的格式", f"不支持的文件类型：{ext}")
                return
        except (ConvertError, CurError) as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "导入失败", f"处理文件时出错：{exc}")
            return
        self._assign_role(role_key, rel)

    def _on_edit_hotspot_clicked(self) -> None:
        role_key = self.selected_role
        role = ROLE_BY_KEY[role_key]
        rel = self.working_roles.get(role_key, "")
        abs_p = self.svc.abs_path(rel)
        if abs_p is None or abs_p.suffix.lower() != ".cur" or not abs_p.is_file():
            return
        visual = load_cursor_visual(abs_p, role.hotspot)
        if visual.image is None:
            QMessageBox.warning(self, "无法编辑", "无法解析该光标文件的热点信息。")
            return
        dlg = HotspotPickerDialog(visual.image, visual.hotspot, role.label, parent=self,
                                  default_hotspot=role.hotspot)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        hs = dlg.hotspot()
        if hs == visual.hotspot:
            return
        try:
            data = abs_p.read_bytes()
            new_rel, new_abs = self.svc.store.new_asset(".cur")
            patch_hotspot_asset(data, hs, new_abs)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "修改热点失败", str(exc))
            return
        self._assign_role(role_key, new_rel)
        self.toast.show_message(f"已更新「{role.label}」热点为 ({hs[0]}, {hs[1]})，应用后生效")

    # ================================================================ 交互：保存/删除
    def _on_save_clicked(self) -> None:
        default_name = self.working_name if self.working_kind == "user" else f"我的方案 {len(self.svc.store.user_schemes) + 1}"
        name, ok = QInputDialog.getText(self, "保存为方案", "方案名称：", text=default_name)
        if not ok:
            return
        name = name.strip()
        if not name:
            return
        overwrite = False
        if name in self.svc.store.user_schemes:
            ret = QMessageBox.question(
                self, "覆盖方案", f"方案「{name}」已存在，是否覆盖？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ret != QMessageBox.StandardButton.Yes:
                return
            overwrite = True
        try:
            saved = self.svc.save_user_scheme(name, self.working_roles, overwrite=overwrite)
        except SchemeError as exc:
            QMessageBox.warning(self, "保存失败", str(exc))
            return
        self.working_kind = "user"
        self.working_id = saved
        self.working_name = saved
        self._refresh_all()
        self.toast.show_message(f"已保存方案「{saved}」")

    def _on_delete_scheme(self, name: str) -> None:
        ret = QMessageBox.question(
            self, "删除方案",
            f"确定删除方案「{name}」吗？\n已应用到系统的指针不受影响。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ret != QMessageBox.StandardButton.Yes:
            return
        keep = tuple(v for v in self.working_roles.values() if v)
        if self._applied:
            keep += tuple(v for v in (self._applied.get("roles") or {}).values() if v)
        try:
            self.svc.delete_user_scheme(name, keep_extra=keep)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "删除失败", str(exc))
            return
        if self.working_kind == "user" and self.working_id == name:
            self.working_kind = "custom"
            self.working_id = ""
            self.working_name = "自定义"
        self._refresh_all()
        self.toast.show_message(f"已删除方案「{name}」")

    # ================================================================ 生命周期
    def closeEvent(self, event) -> None:
        try:
            self.hover_area.cleanup()
        except Exception:
            pass
        super().closeEvent(event)
