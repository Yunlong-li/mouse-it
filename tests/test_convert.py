import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from mouse_it.cursor.ani import read_ani
from mouse_it.cursor.cur_format import decode_cur_entry, parse_cur
from mouse_it.cursor.image_convert import (
    ConvertError,
    import_native_cursor,
    load_source_image,
    make_master,
    master_preview_32,
    write_cur_from_master,
)
from mouse_it.cursor.preview import load_cursor_visual


def _sample_png(path: Path):
    img = Image.new("RGBA", (120, 80), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((10, 10, 110, 70), fill=(255, 180, 0, 255))
    img.save(path)


class ConvertTest(unittest.TestCase):
    def test_png_to_cur_all_fit_modes(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "a.png"
            _sample_png(src)
            img = load_source_image(src)
            for fit in ("contain", "cover", "stretch"):
                master = make_master(img, fit)
                self.assertEqual(master.size, (256, 256))
                out = td / f"{fit}.cur"
                write_cur_from_master(master, (4, 5), out)
                cur = parse_cur(out.read_bytes())
                self.assertEqual([e.width for e in cur.entries], [32, 48])
                self.assertEqual(cur.entries[0].hotspot, (4, 5))
                self.assertEqual(cur.entries[1].hotspot, (6, 8))
                img32 = decode_cur_entry(cur.base_entry)
                self.assertEqual(img32.size, (32, 32))
                # 内容区域不透明
                self.assertEqual(img32.getpixel((16, 16))[3], 255)

    def test_master_preview(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "a.png"
            _sample_png(src)
            prev = master_preview_32(make_master(load_source_image(src)))
            self.assertEqual(prev.size, (32, 32))

    def test_bad_image_raises(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.png"
            bad.write_bytes(b"not an image")
            with self.assertRaises(ConvertError):
                load_source_image(bad)

    def test_import_native_cur_and_ani(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            # 生成一个 cur 再原样导入
            src_img = Image.new("RGBA", (32, 32), (0, 255, 0, 255))
            from mouse_it.cursor.cur_format import build_cur
            cur_src = td / "x.cur"
            cur_src.write_bytes(build_cur([(src_img, (1, 1))]))
            dst = td / "x_copy.cur"
            import_native_cursor(cur_src, dst)
            self.assertEqual(dst.read_bytes(), cur_src.read_bytes())
            # 坏 ani 被拒绝
            bad = td / "bad.ani"
            bad.write_bytes(b"RIFFxxxxWAVE")
            with self.assertRaises(ConvertError):
                import_native_cursor(bad, td / "bad_copy.ani")

    def test_ani_system_file_if_present(self):
        p = Path(r"C:\Windows\Cursors\aero_busy.ani")
        if not p.is_file():
            self.skipTest("系统无 aero_busy.ani")
        info = read_ani(p)
        self.assertIsNotNone(info)
        self.assertGreater(len(info.frames), 0)
        self.assertTrue(all(d > 0 for _, d in info.steps))
        visual = load_cursor_visual(p)
        self.assertEqual(visual.kind, "ani")
        self.assertIsNotNone(visual.image)

    def test_missing_file_visual(self):
        v = load_cursor_visual("C:/definitely/not/exists.cur")
        self.assertEqual(v.kind, "missing")
        v2 = load_cursor_visual(None)
        self.assertEqual(v2.kind, "empty")


if __name__ == "__main__":
    unittest.main()
