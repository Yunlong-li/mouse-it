"""热点选择对话框：在 32x32 像素画布上单击 / 拖动 / 方向键微调热点。"""
from __future__ import annotations

from typing import Callable

from PIL import Image
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .qt_image import pil_to_qimage
from .widgets import draw_checker


def _to_32(img: Image.Image) -> Image.Image:
    img = img.convert("RGBA")
    if img.size != (32, 32):
        img = img.resize((32, 32), Image.Resampling.LANCZOS)
    return img


class HotspotCanvas(QWidget):
    hotspotChanged = Signal(int, int)

    def __init__(self, image: Image.Image, hotspot: tuple[int, int] = (0, 0),
                 zoom: int = 12, margin: int = 14, parent=None):
        super().__init__(parent)
        self._img = _to_32(image)
        self._qimg = pil_to_qimage(self._img)
        self._zoom = zoom
        self._margin = margin
        self._hot = [max(0, min(31, int(hotspot[0]))), max(0, min(31, int(hotspot[1])))]
        self.setFixedSize(32 * zoom + 2 * margin, 32 * zoom + 2 * margin)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def hotspot(self) -> tuple[int, int]:
        return self._hot[0], self._hot[1]

    def set_image(self, image: Image.Image) -> None:
        self._img = _to_32(image)
        self._qimg = pil_to_qimage(self._img)
        self.update()

    def set_hotspot(self, x: int, y: int, emit: bool = True) -> None:
        x = max(0, min(31, int(x)))
        y = max(0, min(31, int(y)))
        if [x, y] != self._hot:
            self._hot = [x, y]
            self.update()
            if emit:
                self.hotspotChanged.emit(x, y)

    def _img_rect(self) -> QRect:
        return QRect(self._margin, self._margin, 32 * self._zoom, 32 * self._zoom)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self._img_rect()
        p.fillRect(self.rect(), QColor("#1E1F22"))
        draw_checker(p, r, 12 if self._zoom >= 12 else 8)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(r, self._qimg)
        # 像素网格
        if self._zoom >= 8:
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
            for i in range(1, 32):
                x = r.left() + i * self._zoom
                y = r.top() + i * self._zoom
                p.drawLine(x, r.top(), x, r.bottom())
                p.drawLine(r.left(), y, r.right(), y)
        p.setPen(QPen(QColor("#3D4148"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r.adjusted(0, 0, -1, -1))

        # 热点像素高亮 + 全画布十字
        hx, hy = self._hot
        z = self._zoom
        px, py = r.left() + hx * z, r.top() + hy * z
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(QPen(QColor("#FF5C5C"), 2))
        p.drawRect(QRect(px + 1, py + 1, z - 2, z - 2))
        cx, cy = px + z / 2.0, py + z / 2.0
        for width, col in ((3, QColor(0, 0, 0, 170)), (1.5, QColor("#FF5C5C"))):
            p.setPen(QPen(col, width))
            p.drawLine(QPointF(4, cy), QPointF(self.width() - 4, cy))
            p.drawLine(QPointF(cx, 4), QPointF(cx, self.height() - 4))
        p.end()

    def _pos_to_hot(self, pos: QPoint) -> tuple[int, int]:
        r = self._img_rect()
        x = (pos.x() - r.left()) // self._zoom
        y = (pos.y() - r.top()) // self._zoom
        return max(0, min(31, x)), max(0, min(31, y))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_hotspot(*self._pos_to_hot(event.position().toPoint()))

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.set_hotspot(*self._pos_to_hot(event.position().toPoint()))

    def keyPressEvent(self, event):
        dx = dy = 0
        key = event.key()
        if key == Qt.Key.Key_Left:
            dx = -1
        elif key == Qt.Key.Key_Right:
            dx = 1
        elif key == Qt.Key.Key_Up:
            dy = -1
        elif key == Qt.Key.Key_Down:
            dy = 1
        else:
            super().keyPressEvent(event)
            return
        self.set_hotspot(self._hot[0] + dx, self._hot[1] + dy)


class Magnifier(QWidget):
    """热点周围的局部放大视图。"""

    def __init__(self, image: Image.Image, hotspot: tuple[int, int], span: int = 10,
                 zoom: int = 22, parent=None):
        super().__init__(parent)
        self._img = _to_32(image)
        self._qimg = pil_to_qimage(self._img)
        self._hot = hotspot
        self._span = span
        self._zoom = zoom
        self.setFixedSize(span * zoom, span * zoom)

    def set_image(self, image: Image.Image) -> None:
        self._img = _to_32(image)
        self._qimg = pil_to_qimage(self._img)
        self.update()

    def set_hotspot(self, x: int, y: int) -> None:
        self._hot = (x, y)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        span, z = self._span, self._zoom
        hx, hy = self._hot
        cx = max(0, min(32 - span, hx - span // 2))
        cy = max(0, min(32 - span, hy - span // 2))
        draw_checker(p, self.rect(), z // 2)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(0, 0, span * z, span * z),
                    self._qimg.copy(QRect(cx, cy, span, span)))
        p.setPen(QPen(QColor(255, 255, 255, 28), 1))
        for i in range(1, span):
            p.drawLine(i * z, 0, i * z, span * z)
            p.drawLine(0, i * z, span * z, i * z)
        # 当前热点格
        px, py = (hx - cx) * z, (hy - cy) * z
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(QPen(QColor("#FF5C5C"), 2))
        p.drawRect(QRect(px + 1, py + 1, z - 2, z - 2))
        p.drawLine(px + z // 2, 0, px + z // 2, span * z)
        p.drawLine(0, py + z // 2, span * z, py + z // 2)
        p.setPen(QPen(QColor("#3D4148"), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


class HotspotPickerDialog(QDialog):
    def __init__(self, base_image: Image.Image, initial_hotspot: tuple[int, int],
                 role_label: str = "", parent=None,
                 default_hotspot: tuple[int, int] | None = None,
                 with_fit: bool = False,
                 preview_callback: Callable[[str], Image.Image] | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"选择热点 — {role_label}" if role_label else "选择热点")
        self.setModal(True)
        self._default_hotspot = default_hotspot if default_hotspot is not None else initial_hotspot
        self._preview_callback = preview_callback
        self._syncing = False

        self.canvas = HotspotCanvas(base_image, initial_hotspot, zoom=12)
        self.magnifier = Magnifier(base_image, initial_hotspot)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 14)
        root.setSpacing(12)
        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self.canvas, 0, Qt.AlignmentFlag.AlignTop)

        right = QVBoxLayout()
        right.setSpacing(8)
        cap = QLabel("局部放大")
        cap.setObjectName("caption")
        right.addWidget(cap)
        right.addWidget(self.magnifier)
        xy_row = QHBoxLayout()
        xy_row.setSpacing(6)
        xy_row.addWidget(QLabel("X"))
        self.spin_x = QSpinBox()
        self.spin_x.setRange(0, 31)
        self.spin_x.setValue(initial_hotspot[0])
        xy_row.addWidget(self.spin_x)
        xy_row.addWidget(QLabel("Y"))
        self.spin_y = QSpinBox()
        self.spin_y.setRange(0, 31)
        self.spin_y.setValue(initial_hotspot[1])
        xy_row.addWidget(self.spin_y)
        right.addLayout(xy_row)

        self.btn_default = QPushButton("恢复默认热点")
        self.btn_default.setObjectName("small")
        right.addWidget(self.btn_default)

        self.fit_combo: QComboBox | None = None
        if with_fit:
            fit_row = QHBoxLayout()
            fit_label = QLabel("缩放方式")
            fit_label.setObjectName("caption")
            fit_row.addWidget(fit_label)
            self.fit_combo = QComboBox()
            self.fit_combo.addItem("适应（留边完整显示）", "contain")
            self.fit_combo.addItem("填充（居中裁切）", "cover")
            self.fit_combo.addItem("拉伸", "stretch")
            fit_row.addWidget(self.fit_combo, 1)
            right.addLayout(fit_row)
        right.addStretch(1)
        hint = QLabel("在左侧图片上单击或拖动，\n十字中心即点击生效的热点位置。\n方向键可微调 1 像素。")
        hint.setObjectName("hint")
        right.addWidget(hint)
        body.addLayout(right, 1)
        root.addLayout(body)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("确定")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.canvas.hotspotChanged.connect(self._on_canvas_changed)
        self.spin_x.valueChanged.connect(self._on_spin_changed)
        self.spin_y.valueChanged.connect(self._on_spin_changed)
        self.btn_default.clicked.connect(self._restore_default)
        if self.fit_combo is not None:
            self.fit_combo.currentIndexChanged.connect(self._on_fit_changed)

    def _on_canvas_changed(self, x: int, y: int) -> None:
        self._syncing = True
        self.spin_x.setValue(x)
        self.spin_y.setValue(y)
        self._syncing = False
        self.magnifier.set_hotspot(x, y)

    def _on_spin_changed(self, _value: int) -> None:
        if self._syncing:
            return
        x, y = self.spin_x.value(), self.spin_y.value()
        self.canvas.set_hotspot(x, y, emit=False)
        self.magnifier.set_hotspot(x, y)

    def _restore_default(self) -> None:
        self.spin_x.setValue(self._default_hotspot[0])
        self.spin_y.setValue(self._default_hotspot[1])

    def _on_fit_changed(self, _index: int) -> None:
        if self._preview_callback is None:
            return
        try:
            img = self._preview_callback(self.fit_mode())
        except Exception:
            return
        self.canvas.set_image(img)
        self.magnifier.set_image(img)

    def hotspot(self) -> tuple[int, int]:
        return self.spin_x.value(), self.spin_y.value()

    def fit_mode(self) -> str:
        if self.fit_combo is None:
            return "contain"
        return str(self.fit_combo.currentData())
