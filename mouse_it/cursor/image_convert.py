"""任意图片 → CUR 转换，以及原生 .cur/.ani 导入。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .cur_format import CUR_SIZES, CurError, build_cur_from_master, parse_cur

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".ico"}
NATIVE_EXTS = {".cur", ".ani"}
SUPPORTED_EXTS = IMAGE_EXTS | NATIVE_EXTS
MASTER_CANVAS = 256  # 32 单位 × 8 px


class ConvertError(Exception):
    pass


@dataclass
class ConversionResult:
    rel_path: str
    abs_path: Path
    hotspot_32: tuple[int, int]
    sizes: tuple[int, ...]


def load_source_image(path: Path | str) -> Image.Image:
    """读取图片为 RGBA（处理 EXIF 方向、调色板透明）。"""
    try:
        img = Image.open(path)
        img.load()
        img = ImageOps.exif_transpose(img)
        return img.convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ConvertError(f"无法读取图片「{Path(path).name}」：{exc}") from exc


def make_master(src: Image.Image, fit: str = "contain", margin_units: float = 1.0) -> Image.Image:
    """把任意图片放入 256x256 透明画布（在 32 单位坐标系中）。
    fit: contain=完整显示并留边, cover=居中裁切填满, stretch=拉伸。"""
    src = src.convert("RGBA")
    w, h = src.size
    if w <= 0 or h <= 0:
        raise ConvertError("图片尺寸无效")
    if fit == "stretch":
        return src.resize((MASTER_CANVAS, MASTER_CANVAS), Image.Resampling.LANCZOS)
    if fit == "cover":
        scale = MASTER_CANVAS / min(w, h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        img = src.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - MASTER_CANVAS) // 2
        top = (nh - MASTER_CANVAS) // 2
        return img.crop((left, top, left + MASTER_CANVAS, top + MASTER_CANVAS))
    # contain
    margin = int(round(margin_units * 8))
    avail = MASTER_CANVAS - 2 * margin
    scale = min(avail / w, avail / h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    img = src.resize((nw, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (MASTER_CANVAS, MASTER_CANVAS), (0, 0, 0, 0))
    out.paste(img, ((MASTER_CANVAS - nw) // 2, (MASTER_CANVAS - nh) // 2), img)
    return out


def master_preview_32(master: Image.Image) -> Image.Image:
    return master.resize((32, 32), Image.Resampling.LANCZOS)


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_cur_from_master(master: Image.Image, hotspot_32: tuple[int, int], dst: Path,
                          sizes: tuple[int, ...] = CUR_SIZES) -> None:
    _atomic_write(dst, build_cur_from_master(master, hotspot_32, sizes))


def import_native_cursor(src: Path, dst: Path) -> None:
    """校验并原样复制 .cur / .ani（不修改内容与自身热点）。"""
    data = src.read_bytes()
    ext = src.suffix.lower()
    if ext == ".cur":
        try:
            parse_cur(data)
        except CurError as exc:
            raise ConvertError(f"无效的 CUR 文件：{exc}") from exc
    elif ext == ".ani":
        if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"ACON":
            raise ConvertError("无效的 ANI 文件（不是 RIFF/ACON 格式）")
    else:
        raise ConvertError(f"不支持的格式：{ext}")
    _atomic_write(dst, data)


def patch_hotspot_asset(data: bytes, hotspot_32: tuple[int, int], dst: Path) -> None:
    """修改已有 CUR 的热点并写出新资产（仅 4 字节目录字段变化，像素无损）。"""
    from .cur_format import patch_cur_hotspot
    _atomic_write(dst, patch_cur_hotspot(data, hotspot_32))
