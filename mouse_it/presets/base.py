"""用 Pillow 程序化绘制 17 种指针角色形状，并套用不同的视觉风格。

所有形状在 32x32 单位坐标系中定义（左上为原点），按 scale 映射到画布像素空间；
平滑风格在高分辨率画布上绘制后 LANCZOS 降采样；像素风格在 16x16 网格直接绘制后最近邻放大。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RGBA = tuple[int, int, int, int]
TRANSPARENT: RGBA = (0, 0, 0, 0)


@dataclass(frozen=True)
class Style:
    key: str
    fill: RGBA
    accent: RGBA
    outline: RGBA | None = (255, 255, 255, 255)
    outline_width: float = 1.0          # 32 单位
    glow: RGBA | None = None
    glow_radius: float = 2.0            # 32 单位
    shadow: RGBA | None = None
    shadow_offset: tuple[float, float] = (0.8, 1.2)
    shadow_blur: float = 1.0            # 32 单位
    pixel: bool = False
    text_color: RGBA = (255, 255, 255, 255)


# ---------------------------------------------------------------- 绘制辅助

@lru_cache(maxsize=64)
def _load_font(px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("segoeuib.ttf", "arialbd.ttf", "msyhbd.ttc"):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{name}", px)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=px)
    except TypeError:  # 旧版 Pillow
        return ImageFont.load_default()


def _pts(S: float, pts) -> list[tuple[float, float]]:
    return [(x * S, y * S) for x, y in pts]


def _poly(d: ImageDraw.ImageDraw, S: float, pts, fill: RGBA) -> None:
    d.polygon(_pts(S, pts), fill=fill)


def _line(d: ImageDraw.ImageDraw, S: float, pts, width: float, fill: RGBA, round_caps: bool = True) -> None:
    w = max(1, int(round(width * S)))
    pp = _pts(S, pts)
    d.line(pp, fill=fill, width=w, joint="curve")
    if round_caps:
        r = w / 2.0
        for x, y in pp:
            d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def _circle(d: ImageDraw.ImageDraw, S: float, cx: float, cy: float, r: float,
            fill: RGBA | None = None, outline: RGBA | None = None, width: float = 0) -> None:
    box = ((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S)
    d.ellipse(box, fill=fill, outline=outline, width=max(1, int(round(width * S))) if width else 0)


def _rrect(d: ImageDraw.ImageDraw, S: float, x0: float, y0: float, x1: float, y1: float,
           radius: float, fill: RGBA) -> None:
    d.rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), radius=radius * S, fill=fill)


def _text(d: ImageDraw.ImageDraw, S: float, cx: float, cy: float, text: str, size_units: float, fill: RGBA) -> None:
    font = _load_font(max(6, int(round(size_units * S))))
    d.text((cx * S, cy * S), text, font=font, fill=fill, anchor="mm")


def _double_arrow(d: ImageDraw.ImageDraw, S: float, a, b,
                  shaft_hw: float, head_hw: float, head_len: float, fill: RGBA) -> None:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    abx, aby = ax + ux * head_len, ay + uy * head_len
    bbx, bby = bx - ux * head_len, by - uy * head_len
    pts = [
        (ax, ay),
        (abx + px * head_hw, aby + py * head_hw),
        (abx + px * shaft_hw, aby + py * shaft_hw),
        (bbx + px * shaft_hw, bby + py * shaft_hw),
        (bbx + px * head_hw, bby + py * head_hw),
        (bx, by),
        (bbx - px * head_hw, bby - py * head_hw),
        (bbx - px * shaft_hw, bby - py * shaft_hw),
        (abx - px * shaft_hw, aby - py * shaft_hw),
        (abx - px * head_hw, aby - py * head_hw),
    ]
    _poly(d, S, pts, fill)


# ---------------------------------------------------------------- 17 种形状

ARROW_PTS = [(2, 2), (2, 23.5), (7.6, 18.2), (12.2, 27.2), (15.8, 25.4), (11.3, 16.8), (19, 16.8)]


def _scaled_arrow(factor: float, dx: float = 1.0, dy: float = 1.0):
    return [(dx + x * factor, dy + y * factor) for x, y in ARROW_PTS]


def shape_arrow(d, S, st: Style):
    _poly(d, S, ARROW_PTS, st.fill)


def shape_help(d, S, st: Style):
    _poly(d, S, _scaled_arrow(0.82), st.fill)
    _circle(d, S, 23, 23, 8, fill=st.accent)
    _text(d, S, 23, 22.6, "?", 12, st.text_color)


def shape_appstarting(d, S, st: Style):
    _poly(d, S, _scaled_arrow(0.82), st.fill)
    w = max(1, int(round(2.6 * S)))
    d.arc((17 * S, 17 * S, 30 * S, 30 * S), 35, 305, fill=st.accent, width=w)


def shape_wait(d, S, st: Style):
    # 沙漏
    _poly(d, S, [(8, 4), (24, 4), (16, 15), (24, 28), (8, 28), (16, 17)], st.fill)
    _poly(d, S, [(7, 2.5), (25, 2.5), (25, 5), (7, 5)], st.accent)
    _poly(d, S, [(7, 27), (25, 27), (25, 29.5), (7, 29.5)], st.accent)


def shape_crosshair(d, S, st: Style):
    _line(d, S, [(2, 16), (30, 16)], 2.4, st.fill)
    _line(d, S, [(16, 2), (16, 30)], 2.4, st.fill)
    _circle(d, S, 16, 16, 2.6, fill=st.accent)


def shape_ibeam(d, S, st: Style):
    _line(d, S, [(16, 4), (16, 28)], 2.6, st.fill, round_caps=False)
    _line(d, S, [(9, 4), (23, 4)], 2.6, st.fill)
    _line(d, S, [(9, 28), (23, 28)], 2.6, st.fill)


def shape_nwpen(d, S, st: Style):
    # 斜放的笔：主体矩形 + 笔尖（accent）+ 尾部色带（accent）
    _poly(d, S, [(9.44, 26.44), (5.56, 22.56), (24.06, 4.06), (27.94, 7.94)], st.fill)
    _poly(d, S, [(4, 28), (9.44, 26.44), (5.56, 22.56)], st.accent)
    _poly(d, S, [(23.23, 12.65), (19.35, 8.77), (24.06, 4.06), (27.94, 7.94)], st.accent)


def shape_no(d, S, st: Style):
    _circle(d, S, 16, 16, 11.5, outline=st.fill, width=3.2)
    _line(d, S, [(8.4, 8.4), (23.6, 23.6)], 3.2, st.fill)


def shape_sizens(d, S, st: Style):
    _double_arrow(d, S, (16, 1.5), (16, 30.5), 2.2, 7.5, 8.0, st.fill)


def shape_sizewe(d, S, st: Style):
    _double_arrow(d, S, (1.5, 16), (30.5, 16), 2.2, 7.5, 8.0, st.fill)


def shape_sizenwse(d, S, st: Style):
    _double_arrow(d, S, (2.5, 2.5), (29.5, 29.5), 2.2, 6.5, 8.0, st.fill)


def shape_sizenesw(d, S, st: Style):
    _double_arrow(d, S, (29.5, 2.5), (2.5, 29.5), 2.2, 6.5, 8.0, st.fill)


def shape_sizeall(d, S, st: Style):
    _double_arrow(d, S, (16, 1.5), (16, 30.5), 2.0, 6.5, 7.0, st.fill)
    _double_arrow(d, S, (1.5, 16), (30.5, 16), 2.0, 6.5, 7.0, st.fill)


def shape_uparrow(d, S, st: Style):
    _poly(d, S, [(16, 2), (27, 13), (20.5, 13), (20.5, 29.5), (11.5, 29.5), (11.5, 13), (5, 13)], st.fill)


def shape_hand(d, S, st: Style):
    f = st.fill
    _rrect(d, S, 8, 15, 27, 30, 5, f)          # 手掌
    _rrect(d, S, 8, 2, 14, 21, 3, f)           # 食指（指尖顶部 y=2，热点 (10,2) 在此）
    _rrect(d, S, 3, 16, 9.5, 25, 3.5, f)       # 拇指
    _rrect(d, S, 14, 11, 18.5, 20, 2.2, f)     # 折起的手指 1
    _rrect(d, S, 18.5, 12.5, 23, 21, 2.2, f)   # 折起的手指 2
    _rrect(d, S, 22.5, 13.5, 26.5, 21.5, 2.2, f)  # 折起的手指 3


def shape_pin(d, S, st: Style):
    _circle(d, S, 16, 12, 8.5, fill=st.fill)
    _poly(d, S, [(8.8, 16), (23.2, 16), (16, 29.5)], st.fill)
    _circle(d, S, 16, 12, 3.2, fill=TRANSPARENT)   # 挖孔


def shape_person(d, S, st: Style):
    _circle(d, S, 16, 10, 6.2, fill=st.fill)
    _rrect(d, S, 5.5, 18.5, 26.5, 36, 9, st.fill)  # 肩部（底部被画布裁切）


SHAPES: dict[str, Callable] = {
    "Arrow": shape_arrow,
    "Help": shape_help,
    "AppStarting": shape_appstarting,
    "Wait": shape_wait,
    "Crosshair": shape_crosshair,
    "IBeam": shape_ibeam,
    "NWPen": shape_nwpen,
    "No": shape_no,
    "SizeNS": shape_sizens,
    "SizeWE": shape_sizewe,
    "SizeNWSE": shape_sizenwse,
    "SizeNESW": shape_sizenesw,
    "SizeAll": shape_sizeall,
    "UpArrow": shape_uparrow,
    "Hand": shape_hand,
    "Pin": shape_pin,
    "Person": shape_person,
}


# ---------------------------------------------------------------- 合成

def _colorized(alpha: Image.Image, color: RGBA, strength: float = 1.0) -> Image.Image:
    """按 alpha 通道给纯色着色，返回 RGBA 图层。"""
    r, g, b, a = color
    factor = (a / 255.0) * strength
    lut = [min(255, int(v * factor)) for v in range(256)]
    out_a = alpha.point(lut)
    w, h = alpha.size
    return Image.merge(
        "RGBA",
        (Image.new("L", (w, h), r), Image.new("L", (w, h), g), Image.new("L", (w, h), b), out_a),
    )


def _compose(layer: Image.Image, st: Style, S: float) -> Image.Image:
    """在形状图层下方叠加投影、发光与描边。"""
    alpha = layer.getchannel("A")
    result = Image.new("RGBA", layer.size, TRANSPARENT)

    if st.shadow is not None:
        r, g, b, a = st.shadow
        sh = _colorized(alpha, (r, g, b, 255), a / 255.0)
        sh = sh.filter(ImageFilter.GaussianBlur(max(0.5, st.shadow_blur * S)))
        dx = int(round(st.shadow_offset[0] * S))
        dy = int(round(st.shadow_offset[1] * S))
        shifted = Image.new("RGBA", layer.size, TRANSPARENT)
        shifted.paste(sh, (dx, dy))
        result = Image.alpha_composite(result, shifted)

    if st.glow is not None:
        r, g, b, a = st.glow
        gl = _colorized(alpha, (r, g, b, 255), 1.0)
        gl = gl.filter(ImageFilter.GaussianBlur(max(0.8, st.glow_radius * S)))
        gl.putalpha(gl.getchannel("A").point(lambda v: min(255, int(v * (a / 255.0) * 1.4))))
        result = Image.alpha_composite(result, gl)
        result = Image.alpha_composite(result, gl)

    if st.outline is not None and st.outline_width > 0:
        radius = max(1, int(round(st.outline_width * S)))
        dilated = alpha.filter(ImageFilter.MaxFilter(2 * radius + 1))
        outline_layer = _colorized(dilated, st.outline)
        result = Image.alpha_composite(result, outline_layer)

    return Image.alpha_composite(result, layer)


def render_role(role_key: str, style: Style, size: int = 32) -> Image.Image:
    """渲染单个角色为 size x size 的 RGBA 图像。"""
    fn = SHAPES[role_key]
    if style.pixel:
        grid = 16
        layer = Image.new("RGBA", (grid, grid), TRANSPARENT)
        fn(ImageDraw.Draw(layer), grid / 32.0, style)
        if style.outline is not None and style.outline_width > 0:
            alpha = layer.getchannel("A")
            dilated = alpha.filter(ImageFilter.MaxFilter(3))
            layer = Image.alpha_composite(_colorized(dilated, style.outline), layer)
        return layer.resize((size, size), Image.Resampling.NEAREST)

    canvas = size * 4
    S = canvas / 32.0
    layer = Image.new("RGBA", (canvas, canvas), TRANSPARENT)
    fn(ImageDraw.Draw(layer), S, style)
    composed = _compose(layer, style, S)
    return composed.resize((size, size), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- 风格与预设

STYLES: dict[str, Style] = {
    "neon": Style(
        key="neon",
        fill=(15, 23, 42, 255),
        accent=(244, 114, 182, 255),
        outline=(34, 211, 238, 255),
        outline_width=0.9,
        glow=(34, 211, 238, 220),
        glow_radius=2.2,
    ),
    "minimal": Style(
        key="minimal",
        fill=(17, 17, 17, 255),
        accent=(17, 17, 17, 255),
        outline=(255, 255, 255, 255),
        outline_width=1.0,
    ),
    "pixel": Style(
        key="pixel",
        fill=(255, 233, 176, 255),
        accent=(200, 85, 61, 255),
        outline=(59, 42, 32, 255),
        outline_width=1.0,
        pixel=True,
        text_color=(59, 42, 32, 255),
    ),
    "candy": Style(
        key="candy",
        fill=(255, 143, 177, 255),
        accent=(184, 161, 255, 255),
        outline=(255, 255, 255, 255),
        outline_width=1.3,
        shadow=(30, 20, 40, 90),
        shadow_offset=(0.8, 1.2),
        shadow_blur=1.0,
    ),
    "glacier": Style(
        key="glacier",
        fill=(125, 211, 252, 235),
        accent=(224, 242, 254, 255),
        outline=(30, 58, 138, 255),
        outline_width=0.9,
        glow=(186, 230, 253, 150),
        glow_radius=1.8,
        shadow=(10, 30, 60, 70),
        shadow_offset=(0.6, 1.0),
        shadow_blur=1.0,
    ),
}
