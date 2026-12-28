"""ANI（RIFF/ACON 动画光标）只读解析，用于应用内预览。"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image

from .cur_format import CurError, decode_cur_entry, parse_cur


@dataclass
class AniInfo:
    frames: list[Image.Image]                 # 每个 icon 负载解码后的 RGBA 帧
    hotspots: list[tuple[int, int]]           # 与 frames 对应的像素热点
    steps: list[tuple[int, int]]              # (帧序号, 显示时长 ms)
    size: tuple[int, int]                     # 声明的宽高


def read_ani(path: Path | str) -> AniInfo | None:
    """解析 ANI 文件；任何异常或结构缺失时返回 None（UI 显示占位）。"""
    try:
        return _read_ani_bytes(Path(path).read_bytes())
    except Exception:
        return None


def _read_ani_bytes(data: bytes) -> AniInfo | None:
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"ACON":
        return None
    anih = None
    rate: list[int] | None = None
    seq: list[int] | None = None
    fram: list[int] | None = None
    icons: list[bytes] = []

    def walk(start: int, end: int) -> None:
        nonlocal anih, rate, seq, fram
        pos = start
        while pos + 8 <= end:
            cid = data[pos:pos + 4]
            size = struct.unpack_from("<I", data, pos + 4)[0]
            payload_start = pos + 8
            payload_end = min(len(data), payload_start + size)
            payload = data[payload_start:payload_end]
            if cid == b"anih" and len(payload) >= 36:
                anih = struct.unpack_from("<9I", payload, 0)
            elif cid == b"rate" and len(payload) >= 4:
                rate = list(struct.unpack_from(f"<{len(payload) // 4}I", payload, 0))
            elif cid == b"seq " and len(payload) >= 4:
                seq = list(struct.unpack_from(f"<{len(payload) // 4}I", payload, 0))
            elif cid == b"fram" and len(payload) >= 4:
                fram = list(struct.unpack_from(f"<{len(payload) // 4}I", payload, 0))
            elif cid == b"icon":
                icons.append(payload)
            elif cid == b"LIST" and len(payload) >= 4:
                walk(payload_start + 4, payload_end)
            pos = payload_start + size + (size & 1)

    walk(12, len(data))
    if anih is None or not icons:
        return None

    _cb, n_frames, n_steps, cx, cy, _bits, _planes, jif_rate, flags = anih
    frames: list[Image.Image] = []
    hotspots: list[tuple[int, int]] = []
    for blob in icons:
        img, hotspot = _decode_icon_blob(blob)
        if img is None:
            return None
        frames.append(img)
        hotspots.append(hotspot)

    steps_n = n_steps or n_frames or len(frames)
    steps: list[tuple[int, int]] = []
    for i in range(steps_n):
        if seq and i < len(seq):
            frame_no = seq[i]
        else:
            frame_no = i % max(1, len(fram) if fram else len(frames))
        if fram and frame_no < len(fram):
            icon_idx = fram[frame_no]
        else:
            icon_idx = frame_no
        icon_idx %= len(frames)
        jiffies = rate[i] if rate and i < len(rate) else (jif_rate or 10)
        steps.append((icon_idx, max(10, int(round(jiffies * 1000 / 60)))))

    size = (cx, cy) if cx and cy else frames[0].size
    return AniInfo(frames=frames, hotspots=hotspots, steps=steps, size=size)


def _decode_icon_blob(blob: bytes) -> tuple[Image.Image | None, tuple[int, int]]:
    if len(blob) < 6:
        return None, (0, 0)
    magic = blob[:4]
    try:
        if magic == b"\x00\x00\x02\x00":  # 内嵌 CUR
            cur = parse_cur(blob)
            entry = cur.base_entry
            img = decode_cur_entry(entry)
            if img.size != (entry.width, entry.height):
                img = img.resize((entry.width, entry.height))
            hx = round(entry.hotspot[0] * img.size[0] / entry.width)
            hy = round(entry.hotspot[1] * img.size[1] / entry.height)
            return img, (hx, hy)
        if magic == b"\x00\x00\x01\x00":  # 内嵌 ICO
            img = Image.open(BytesIO(blob))
            img.load()
            return img.convert("RGBA"), (0, 0)
    except (CurError, OSError, ValueError):
        return None, (0, 0)
    return None, (0, 0)
