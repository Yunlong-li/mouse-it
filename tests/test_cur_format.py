import struct
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from mouse_it.core.winapi import get_cursor_hotspot, probe_cursor_file
from mouse_it.cursor.cur_format import (
    CUR_SIZES,
    CurError,
    build_cur,
    build_cur_from_master,
    decode_cur_entry,
    parse_cur,
    patch_cur_hotspot,
    scale_hotspot,
)


def _solid(size, color=(255, 0, 0, 255), corner_clear=True):
    img = Image.new("RGBA", (size, size), color)
    if corner_clear:
        img.putpixel((0, 0), (0, 0, 0, 0))
    return img


class CurFormatTest(unittest.TestCase):
    def test_single_32_size_bytes(self):
        data = build_cur([(_solid(32), (2, 2))])
        # 6 字节 ICONDIR + 16 字节条目 + DIB(40 + 32*32*4 + 128)
        self.assertEqual(len(data), 6 + 16 + 40 + 4096 + 128)
        self.assertEqual(len(data), 4286)
        reserved, typ, count = struct.unpack_from("<HHH", data, 0)
        self.assertEqual((reserved, typ, count), (0, 2, 1))
        w, h, colors, res, hx, hy, size, offset = struct.unpack_from("<BBBBHHII", data, 6)
        self.assertEqual((w, h, colors, res), (32, 32, 0, 0))
        self.assertEqual((hx, hy), (2, 2))
        self.assertEqual(offset, 22)
        self.assertEqual(size, 4264)
        # BITMAPINFOHEADER：高度为 2h，bpp=32
        hdr = struct.unpack_from("<IiiHH", data, 22)
        self.assertEqual(hdr[0], 40)
        self.assertEqual(hdr[1], 32)
        self.assertEqual(hdr[2], 64)
        self.assertEqual(hdr[4], 32)

    def test_two_sizes_layout(self):
        data = build_cur([(_solid(32), (2, 2)), (_solid(48), (3, 3))])
        self.assertEqual(len(data), 13942)
        cur = parse_cur(data)
        self.assertEqual([e.width for e in cur.entries], [32, 48])
        self.assertEqual(cur.entries[0].hotspot, (2, 2))
        self.assertEqual(cur.entries[1].hotspot, (3, 3))
        self.assertEqual(cur.entries[0].data[0:4], struct.pack("<I", 40))

    def test_decode_roundtrip_pixels(self):
        img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        for x in range(4, 20):
            for y in range(4, 20):
                img.putpixel((x, y), (10, 120, 230, 255))
        data = build_cur([(img, (4, 4))])
        parsed = parse_cur(data)
        decoded = decode_cur_entry(parsed.entries[0])
        self.assertEqual(decoded.size, (32, 32))
        self.assertEqual(decoded.getpixel((10, 10)), (10, 120, 230, 255))
        self.assertEqual(decoded.getpixel((0, 0))[3], 0)

    def test_from_master_two_sizes(self):
        master = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        for x in range(64, 192):
            for y in range(64, 192):
                master.putpixel((x, y), (255, 255, 0, 255))
        data = build_cur_from_master(master, (2, 2), CUR_SIZES)
        cur = parse_cur(data)
        self.assertEqual([e.width for e in cur.entries], [32, 48])
        self.assertEqual(cur.entries[0].hotspot, (2, 2))
        self.assertEqual(cur.entries[1].hotspot, (3, 3))  # 2 * 48 / 32

    def test_scale_hotspot_clamp(self):
        self.assertEqual(scale_hotspot((31, 31), 48), (46, 46))
        self.assertEqual(scale_hotspot((40, 40), 32), (31, 31))
        self.assertEqual(scale_hotspot((0, 0), 32), (0, 0))

    def test_patch_hotspot_only_changes_coords(self):
        data = build_cur([(_solid(32), (2, 2)), (_solid(48), (3, 3))])
        patched = patch_cur_hotspot(data, (10, 20))
        self.assertEqual(len(patched), len(data))
        diff = [i for i in range(len(data)) if data[i] != patched[i]]
        # 32: hx=10 hy=20；48: hx=15 hy=30 —— 通常 6 个字节变化，且全部位于目录项热点字段内
        allowed = {6 + 4, 6 + 5, 6 + 6, 6 + 7, 22 + 4, 22 + 5, 22 + 6, 22 + 7}
        self.assertTrue(all(i in allowed for i in diff), diff)
        cur = parse_cur(patched)
        self.assertEqual(cur.entries[0].hotspot, (10, 20))
        self.assertEqual(cur.entries[1].hotspot, (15, 30))

    def test_parse_rejects_garbage(self):
        with self.assertRaises(CurError):
            parse_cur(b"not a cursor")
        with self.assertRaises(CurError):
            parse_cur(b"")
        with self.assertRaises(CurError):
            parse_cur(struct.pack("<HHH", 0, 1, 1) + b"\x00" * 20)  # ICO type=1

    def test_hotspot_out_of_range(self):
        data = bytearray(build_cur([(_solid(32), (2, 2))]))
        struct.pack_into("<H", data, 6 + 4, 40)
        with self.assertRaises(CurError):
            parse_cur(bytes(data))

    def test_win32_accepts_file_and_reports_hotspot(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.cur"
            p.write_bytes(build_cur([(_solid(32), (5, 7)), (_solid(48), (8, 10))]))
            self.assertTrue(probe_cursor_file(p))
            self.assertEqual(get_cursor_hotspot(p), (5, 7))


if __name__ == "__main__":
    unittest.main()
