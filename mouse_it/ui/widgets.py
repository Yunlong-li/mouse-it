"""通用控件：棋盘格预览、方案行、角色卡片、试一试区域、Toast。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..core import winapi
from ..cursor.preview import CursorVisual
from ..roles import RoleSpec
from .qt_image import pil_to_qpixmap


# ---------------------------------------------------------------- 绘制辅助

def draw_checker(p: QPainter, rect: QRect, cell: int = 8,
                 c1: str = "#3A3D41", c2: str = "#2F3236") -> None:
    p.fillRect(rect, QColor(c2))
    col1 = QColor(c1)
    cols = (rect.width() + cell - 1) // cell
    rows = (rect.height() + cell - 1) // cell
    for j in range(rows):
        for i in range(cols):
            if (i + j) % 2 == 0:
                p.fillRect(rect.left() + i * cell, rect.top() + j * cell,
                           min(cell, rect.right() - (rect.left() + i * cell) + 1),
                           min(cell, rect.bottom() - (rect.top() + j * cell) + 1), col1)


def draw_cross(p: QPainter, x: float, y: float, r: float = 6, color: str = "#FF5C5C") -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for width, col in ((3.4, QColor(0, 0, 0, 170)), (1.6, QColor(color))):
        p.setPen(QPen(col, width))
        p.drawLine(QPointF(x - r, y), QPointF(x + r, y))
        p.drawLine(QPointF(x, y - r), QPointF(x, y + r))
    p.restore()


def compose_scheme_pixmap(images: list[Image.Image | None], size: int = 44) -> QPixmap:
    """2x2 拼合四个角色缩略图作为方案图标。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#33363C"))
    p.drawRoundedRect(QRectF(0, 0, size, size), 9, 9)
    cell = (size - 6) / 2.0
    for i, img in enumerate(images[:4]):
        if img is None:
            continue
        pix = pil_to_qpixmap(img)
        x = 2 + (i % 2) * (cell + 2)
        y = 2 + (i // 2) * (cell + 2)
        p.drawPixmap(QRectF(x, y, cell, cell), pix, QRectF(pix.rect()))
    p.end()
    return pm


# ---------------------------------------------------------------- 棋盘格缩略图

class CheckerTile(QWidget):
    def __init__(self, size: int = 56, radius: float = 8, checker: int = 8, parent=None):
        super().__init__(parent)
        self._size = size
        self._radius = radius
        self._checker = checker
        self._pad = max(4, size // 9)
        self._pix: QPixmap | None = None
        self._hotspot: tuple[int, int] | None = None
        self._show_hotspot = False
        self._placeholder = ""
        self.setFixedSize(size, size)

    def set_image(self, img: Image.Image | None, hotspot: tuple[int, int] | None = None,
                  show_hotspot: bool = False) -> None:
        self._pix = pil_to_qpixmap(img) if img is not None else None
        self._hotspot = hotspot
        self._show_hotspot = show_hotspot
        self._placeholder = "" if img is not None else self._placeholder
        self.update()

    def set_placeholder(self, text: str) -> None:
        self._placeholder = text
        self.update()

    def _image_rect(self) -> QRectF:
        if self._pix is None:
            return QRectF()
        inner = QRectF(self.rect()).adjusted(self._pad, self._pad, -self._pad, -self._pad)
        pw, ph = max(1, self._pix.width()), max(1, self._pix.height())
        scale = min(inner.width() / pw, inner.height() / ph)
        w, h = pw * scale, ph * scale
        return QRectF(inner.center().x() - w / 2, inner.center().y() - h / 2, w, h)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self._radius, self._radius)
        p.setClipPath(path)
        draw_checker(p, self.rect(), self._checker)
        if self._pix is not None:
            target = self._image_rect()
            p.drawPixmap(target, self._pix, QRectF(self._pix.rect()))
            if self._show_hotspot and self._hotspot is not None:
                hx = target.left() + (self._hotspot[0] + 0.5) * target.width() / 32.0
                hy = target.top() + (self._hotspot[1] + 0.5) * target.height() / 32.0
                draw_cross(p, hx, hy, max(4.0, self._size / 22.0))
        elif self._placeholder:
            p.setPen(QColor("#6E747D"))
            f = QFont("Microsoft YaHei UI")
            f.setPointSize(max(8, int(self._size / (5 if len(self._placeholder) <= 2 else 9))))
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._placeholder)
        p.end()


class CursorPreviewWidget(CheckerTile):
    """大图预览，支持 ANI 动画播放与热点显示。"""

    def __init__(self, size: int = 200, parent=None):
        super().__init__(size=size, radius=12, checker=10, parent=parent)
        self._pad = 26
        self._visual: CursorVisual | None = None
        self._show_hs = True
        self._steps: list[tuple[int, int]] = []
        self._step_idx = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next_frame)

    def set_visual(self, visual: CursorVisual | None, show_hotspot: bool = True) -> None:
        self._visual = visual
        self._show_hs = show_hotspot
        self._timer.stop()
        self._steps = []
        if visual is None or visual.image is None:
            self._pix = None
            self._placeholder = ""
            if visual is not None and visual.kind == "ani":
                self._placeholder = "ANI"
            elif visual is not None and visual.kind == "empty":
                self._placeholder = "系统默认"
            elif visual is not None and visual.kind == "missing":
                self._placeholder = "丢失"
            self.update()
            return
        if visual.kind == "ani" and visual.ani and len(visual.ani.steps) > 1:
            self._steps = visual.ani.steps
            self._step_idx = 0
            self._apply_step()
        else:
            self._show(visual.image, visual.hotspot)

    def _show(self, img: Image.Image, hotspot: tuple[int, int]) -> None:
        self._pix = pil_to_qpixmap(img)
        self._hotspot = hotspot
        self._show_hotspot = self._show_hs
        self.update()

    def _apply_step(self) -> None:
        visual = self._visual
        frame_idx, _dur = self._steps[self._step_idx]
        img = visual.ani.frames[frame_idx]
        w, h = img.size
        if (w, h) != (32, 32):
            img = img.resize((32, 32), Image.Resampling.LANCZOS)
        hx, hy = visual.ani.hotspots[frame_idx] if frame_idx < len(visual.ani.hotspots) else (0, 0)
        sx = min(31, max(0, round(hx * 32 / w))) if w else 0
        sy = min(31, max(0, round(hy * 32 / h))) if h else 0
        self._show(img, (sx, sy))
        self._timer.start(max(30, _dur))

    def _next_frame(self) -> None:
        if not self._steps:
            return
        self._step_idx = (self._step_idx + 1) % len(self._steps)
        self._apply_step()

    def set_show_hotspot(self, flag: bool) -> None:
        self._show_hs = flag
        self._show_hotspot = flag
        self.update()


# ---------------------------------------------------------------- 试一试区域

class HoverTestArea(QFrame):
    """悬停时显示真实的光标文件（含 ANI 动画），通过原生 WM_SETCURSOR 处理。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("hoverTest")
        self.setMinimumHeight(116)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self._hcur: int | None = None
        self._path: str | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        self.label = QLabel("把鼠标移到这里\n体验「正常选择」指针")
        self.label.setObjectName("hint")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.label)

    def set_cursor_file(self, path: str | None) -> None:
        path = path or None
        if path == self._path:
            return
        self._release()
        self._path = path
        if path and Path(path).is_file():
            self._hcur = winapi.load_cursor_from_file(path)

    def _release(self) -> None:
        if self._hcur:
            winapi.destroy_cursor(self._hcur)
            self._hcur = None

    def nativeEvent(self, eventType, message):
        try:
            if bytes(eventType) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                msg = winapi.wintypes.MSG.from_address(int(message))
                if msg.message == winapi.WM_SETCURSOR and (msg.lParam & 0xFFFF) == winapi.HTCLIENT:
                    if self._hcur:
                        winapi.user32.SetCursor(self._hcur)
                        return True, 0
                    return False, 0
        except Exception:
            pass
        return super().nativeEvent(eventType, message)

    def cleanup(self) -> None:
        self._release()


# ---------------------------------------------------------------- 角色卡片

class RoleCard(QFrame):
    clicked = Signal(str)
    changeRequested = Signal(str)
    resetRequested = Signal(str)

    def __init__(self, role: RoleSpec, parent=None):
        super().__init__(parent)
        self.role = role
        self.setObjectName("card")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 10, 10)
        lay.setSpacing(10)
        self.tile = CheckerTile(60, radius=10, checker=7)
        self.tile.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.tile)

        col = QVBoxLayout()
        col.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.title = QLabel(role.label)
        self.title.setStyleSheet("font-weight: 600;")
        self.badge = QLabel("默认")
        self.badge.setObjectName("badgeKind")
        self.badge.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        top.addWidget(self.title, 1)
        top.addWidget(self.badge)
        col.addLayout(top)
        self.sub = QLabel("系统默认")
        self.sub.setObjectName("caption")
        col.addWidget(self.sub)
        col.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        self.btn_change = QPushButton("更换…")
        self.btn_change.setObjectName("small")
        self.btn_reset = QPushButton("重置")
        self.btn_reset.setObjectName("small")
        btn_row.addWidget(self.btn_change)
        btn_row.addWidget(self.btn_reset)
        btn_row.addStretch(1)
        col.addLayout(btn_row)
        lay.addLayout(col, 1)

        for w in (self.title, self.sub, self.badge):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.btn_change.clicked.connect(lambda: self.changeRequested.emit(self.role.key))
        self.btn_reset.clicked.connect(lambda: self.resetRequested.emit(self.role.key))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.role.key)

    def set_selected(self, selected: bool) -> None:
        if bool(self.property("selected")) != selected:
            self.setProperty("selected", selected)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def update_visual(self, visual: CursorVisual, source_text: str, badge: str, is_default: bool) -> None:
        self.tile._placeholder = ""
        if visual.image is not None:
            self.tile.set_image(visual.image, visual.hotspot, show_hotspot=False)
        else:
            self.tile.set_image(None)
            self.tile.set_placeholder("系统" if visual.kind == "empty" else "!")
        self.sub.setText(source_text)
        self.sub.setToolTip(source_text)
        self.badge.setText(badge)
        self.badge.setObjectName("badgeKind" if is_default else "badge")
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)
        self.btn_reset.setEnabled(True)


# ---------------------------------------------------------------- 方案行

class SchemeRow(QFrame):
    clicked = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, key: str, name: str, pixmap: QPixmap | None,
                 tooltip: str = "", is_user: bool = False, parent=None):
        super().__init__(parent)
        self.key = key
        self.user_name = name if is_user else None
        self.setObjectName("schemeRow")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(10)
        icon = QLabel()
        icon.setFixedSize(44, 44)
        if pixmap is not None:
            icon.setPixmap(pixmap)
        icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(icon)
        self.name_label = QLabel(name)
        self.name_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.name_label.setWordWrap(False)
        lay.addWidget(self.name_label, 1)
        self.badge = QLabel("已应用")
        self.badge.setObjectName("badge")
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.badge.setVisible(False)
        lay.addWidget(self.badge)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)
        elif event.button() == Qt.MouseButton.RightButton and self.user_name:
            menu = QMenu(self)
            act = menu.addAction("删除方案")
            act.triggered.connect(lambda: self.deleteRequested.emit(self.user_name))
            menu.exec(event.globalPosition().toPoint())

    def set_selected(self, selected: bool) -> None:
        if bool(self.property("selected")) != selected:
            self.setProperty("selected", selected)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def set_applied(self, applied: bool) -> None:
        self.badge.setVisible(applied)


# ---------------------------------------------------------------- Toast

class Toast(QLabel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, ms: int = 2400) -> None:
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            x = (parent.width() - self.width()) // 2
            y = parent.height() - self.height() - 72
            self.move(max(0, x), max(0, y))
        self.raise_()
        self.show()
        self._timer.start(ms)
