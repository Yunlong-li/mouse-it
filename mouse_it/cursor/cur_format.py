"""CUR（Windows 光标）二进制格式的写入 / 解析 / 热点修改。

CUR 容器与 ICO 相同，只是：
  - ICONDIR.idType = 2
  - ICONDIRENTRY 中 wPlanes / wBitCount 两个字段替换为热点 xHotspot / yHotspot
图像负载采用最可靠的 32bpp BGRA DIB（自底向上）+ AND 掩码；不含 PNG 压缩条目。
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Sequence

from PIL import Image

ICONDIR = struct.Struct("<HHH")          # reserved, type, count
ICONDIRENTRY = struct.Struct("<BBBBHHII")  # w, h, colors, res, hotX, hotY, size, offset
BITMAPINFOHEADER = struct.Struct("<IiiHHIIiiII")

CUR_SIZES: tuple[int, ...] = (32, 48)    # 32 基准 + 48 适配 150% 缩放
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class CurError(ValueError):
    """非法的 CUR 数据。"""


def _and_mask_stride(w: int) -> int:
    return ((w + 31) // 32) * 4


def build_dib32(img: Image.Image) -> bytes:
    """把 RGBA 图像编码为 32bpp DIB（BITMAPINFOHEADER + XOR BGRA + AND mask）。"""
    img = img.convert("RGBA")
    w, h = img.size
    rgba = img.tobytes("raw", "RGBA")
    bgra = img.tobytes("raw", "BGRA")  # 通道顺序 B,G,R,A

    xor_rows = bytearray()
    and_rows = bytearray()
    stride = _and_mask_stride(w)
    for y in range(h - 1, -1, -1):     # 自底向上
        row_start = y * w * 4
        row = bytearray(bgra[row_start:row_start + w * 4])
        mask = bytearray(stride)
        for x in range(w):
            a = rgba[row_start + x * 4 + 3]
            if a == 0:
                row[x * 4] = row[x * 4 + 1] = row[x * 4 + 2] = 0
                mask[x >> 3] |= 0x80 >> (x & 7)  # 透明像素在 AND 掩码中置 1
        xor_rows += row
        and_rows += mask

    xor_len = len(xor_rows)
    and_len = len(and_rows)
    header = BITMAPINFOHEADER.pack(40, w, h * 2, 1, 32, 0, xor_len + and_len, 0, 0, 0, 0)
    return header + bytes(xor_rows) + bytes(and_rows)


def build_cur(images: Sequence[tuple[Image.Image, tuple[int, int]]]) -> bytes:
    """从若干 (图像, 热点像素坐标) 构建多尺寸 CUR 文件。"""
    if not images:
        raise CurError("至少需要一个图像条目")
    payloads: list[tuple[int, int, int, int, bytes]] = []
    for img, (hx, hy) in images:
        img = img.convert("RGBA")
        w, h = img.size
        if not (0 <= hx < w and 0 <= hy < h):
            raise CurError(f"热点 ({hx}, {hy}) 超出图像范围 {w}x{h}")
        payloads.append((w, h, int(hx), int(hy), build_dib32(img)))

    n = len(payloads)
    dir_bytes = ICONDIR.pack(0, 2, n)
    offset = 6 + 16 * n
    entries = bytearray()
    body = bytearray()
    for w, h, hx, hy, data in payloads:
        entries += ICONDIRENTRY.pack(w & 0xFF, h & 0xFF, 0, 0, hx, hy, len(data), offset)
        body += data
        offset += len(data)
    return dir_bytes + bytes(entries) + bytes(body)


def scale_hotspot(hotspot_32: tuple[int, int], size: int, base: int = 32) -> tuple[int, int]:
    hx = min(size - 1, max(0, round(hotspot_32[0] * size / base)))
    hy = min(size - 1, max(0, round(hotspot_32[1] * size / base)))
    return hx, hy


def build_cur_from_master(
    master: Image.Image,
    hotspot_32: tuple[int, int],
    sizes: Sequence[int] = CUR_SIZES,
    resample: int = Image.Resampling.LANCZOS,
) -> bytes:
    """把一张高分辨率 master 图按各目标尺寸降采样并打包为 CUR（热点按 32 基准缩放）。"""
    images = []
    for size in sizes:
        img = master.convert("RGBA").resize((size, size), resample)
        images.append((img, scale_hotspot(hotspot_32, size)))
    return build_cur(images)


@dataclass(frozen=True)
class CurEntry:
    width: int
    height: int
    hotspot: tuple[int, int]
    data: bytes


@dataclass(frozen=True)
class CurFile:
    entries: tuple[CurEntry, ...]

    @property
    def base_entry(self) -> CurEntry:
        """32 尺寸条目优先，其次最接近 32 的，最后取第一个。"""
        for e in self.entries:
            if e.width == 32:
                return e
        bigger = [e for e in self.entries if e.width >= 32]
        if bigger:
            return min(bigger, key=lambda e: e.width)
        return self.entries[0]

    @property
    def largest_entry(self) -> CurEntry:
        return max(self.entries, key=lambda e: e.width)


def parse_cur(data: bytes) -> CurFile:
    """解析 CUR 容器，提取每个条目的尺寸、热点与原始图像负载。"""
    if len(data) < 6:
        raise CurError("文件太小，不是有效的 CUR")
    reserved, typ, count = ICONDIR.unpack_from(data, 0)
    if reserved != 0 or typ != 2:
        raise CurError("不是有效的 CUR 文件（头部类型错误）")
    if count < 1:
        raise CurError("CUR 不包含任何图像条目")
    entries: list[CurEntry] = []
    for i in range(count):
        off = 6 + 16 * i
        if off + 16 > len(data):
            raise CurError("CUR 目录项被截断")
        bw, bh, _colors, _res, hx, hy, size, img_off = ICONDIRENTRY.unpack_from(data, off)
        w = bw or 256
        h = bh or 256
        if img_off + size > len(data):
            raise CurError("CUR 图像数据超出文件范围")
        if not (0 <= hx < w and 0 <= hy < h):
            raise CurError(f"热点 ({hx}, {hy}) 超出图像范围 {w}x{h}")
        entries.append(CurEntry(w, h, (hx, hy), data[img_off:img_off + size]))
    return CurFile(tuple(entries))


def decode_cur_entry(entry: CurEntry) -> Image.Image:
    """把单个条目解码为 RGBA 图像。DIB 负载借 Pillow 的 ICO 解码器处理。"""
    if entry.data.startswith(PNG_MAGIC):
        return Image.open(BytesIO(entry.data)).convert("RGBA")
    if len(entry.data) < 40:
        raise CurError("CUR 图像负载被截断")
    bi_size, bi_w, bi_h, bi_planes, bi_bpp = struct.unpack_from("<IiiHH", entry.data, 0)
    if bi_size < 40:
        raise CurError("不支持的 DIB 头")
    ico = ICONDIR.pack(0, 1, 1) + ICONDIRENTRY.pack(
        entry.width & 0xFF, entry.height & 0xFF, 0, 0, bi_planes or 1, bi_bpp, len(entry.data), 22
    ) + entry.data
    return Image.open(BytesIO(ico)).convert("RGBA")


def load_cur_image(path: Path | str) -> Image.Image:
    """读取 .cur 并返回 32x32 基准图的 RGBA 副本。"""
    data = Path(path).read_bytes()
    cur = parse_cur(data)
    entry = cur.base_entry
    img = decode_cur_entry(entry)
    if img.size != (32, 32):
        img = img.resize((32, 32), Image.Resampling.LANCZOS)
    return img


def patch_cur_hotspot(data: bytes, hotspot_32: tuple[int, int]) -> bytes:
    """只修改目录项中的热点字段，返回新的 CUR 字节。"""
    cur = parse_cur(data)  # 校验
    buf = bytearray(data)
    count = ICONDIR.unpack_from(buf, 0)[2]
    for i in range(count):
        off = 6 + 16 * i
        bw = buf[off] or 256
        # 目录条目中 hotspot X 位于 +4，hotspot Y 位于 +6
        hx = min(bw - 1, max(0, round(hotspot_32[0] * bw / 32)))
        bh = buf[off + 1] or 256
        hy = min(bh - 1, max(0, round(hotspot_32[1] * bh / 32)))
        struct.pack_into("<HH", buf, off + 4, hx, hy)
    return bytes(buf)
