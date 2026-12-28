"""统一的指针预览模型：.cur / .ani / 缺失文件。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .ani import AniInfo, read_ani
from .cur_format import CurError, decode_cur_entry, parse_cur


@dataclass
class CursorVisual:
    kind: str                                 # "cur" | "ani" | "missing" | "empty"
    image: Image.Image | None                 # 32x32 RGBA 基准图（ani 为首帧）
    hotspot: tuple[int, int]                  # 32 基准热点
    ani: AniInfo | None = None
    detail: str = ""                          # 附加信息（如尺寸列表）

    @property
    def has_image(self) -> bool:
        return self.image is not None


def load_cursor_visual(abs_path: Path | str | None, default_hotspot: tuple[int, int] = (0, 0)) -> CursorVisual:
    if not abs_path:
        return CursorVisual("empty", None, default_hotspot)
    path = Path(abs_path)
    if not path.is_file():
        return CursorVisual("missing", None, default_hotspot)
    ext = path.suffix.lower()
    try:
        if ext == ".cur":
            data = path.read_bytes()
            cur = parse_cur(data)
            entry = cur.base_entry
            img = decode_cur_entry(entry)
            if img.size != (entry.width, entry.height):
                img = img.resize((entry.width, entry.height))
            hx = round(entry.hotspot[0] * 32 / entry.width)
            hy = round(entry.hotspot[1] * 32 / entry.height)
            img32 = img.resize((32, 32), Image.Resampling.LANCZOS) if img.size != (32, 32) else img
            sizes = "/".join(str(e.width) for e in cur.entries)
            return CursorVisual("cur", img32, (min(31, hx), min(31, hy)), detail=f"{sizes} px")
        if ext == ".ani":
            info = read_ani(path)
            if info is None or not info.frames:
                return CursorVisual("ani", None, default_hotspot, detail="ANI 动画指针")
            first = info.frames[0]
            hx, hy = info.hotspots[0] if info.hotspots else (0, 0)
            w, h = first.size
            if first.size != (32, 32):
                first = first.resize((32, 32), Image.Resampling.LANCZOS)
            sx, sy = (round(hx * 32 / w), round(hy * 32 / h)) if w and h else (0, 0)
            return CursorVisual("ani", first, (min(31, max(0, sx)), min(31, max(0, sy))),
                                ani=info, detail=f"ANI · {w}x{h}")
    except (CurError, OSError, ValueError):
        return CursorVisual("missing", None, default_hotspot, detail="文件损坏")
    return CursorVisual("missing", None, default_hotspot)
