import tempfile
import time
import unittest
from pathlib import Path

from PIL import Image

from mouse_it.core.scheme_service import SchemeService
from mouse_it.core.winapi import probe_cursor_file
from mouse_it.cursor.cur_format import decode_cur_entry, parse_cur
from mouse_it.paths import AppPaths
from mouse_it.presets import PRESET_DEFS
from mouse_it.presets.base import STYLES, render_role
from mouse_it.roles import ROLES, ROLE_BY_KEY


class PresetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.paths = AppPaths(Path(cls._td.name) / "appdata")
        cls.service = SchemeService(cls.paths)
        t0 = time.time()
        cls.service.ensure_presets()
        cls.elapsed = time.time() - t0

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_all_85_files_generated_valid(self):
        total = 0
        for preset in PRESET_DEFS:
            roles = self.service.preset_roles(preset.id)
            for role in ROLES:
                p = self.paths.root / roles[role.key]
                self.assertTrue(p.is_file(), p)
                data = p.read_bytes()
                cur = parse_cur(data)
                self.assertEqual([e.width for e in cur.entries], [32, 48])
                base = cur.base_entry
                self.assertEqual(base.width, 32)
                self.assertEqual(base.hotspot, role.hotspot, f"{preset.id}/{role.key}")
                img = decode_cur_entry(base)
                self.assertEqual(img.size, (32, 32))
                alpha = img.getchannel("A")
                lo, hi = alpha.getextrema()
                self.assertEqual(lo, 0, f"{preset.id}/{role.key} 需要透明背景")
                self.assertGreater(hi, 200, f"{preset.id}/{role.key} 需要不透明像素")
                if total < 5:
                    self.assertTrue(probe_cursor_file(p), p)
                total += 1
        self.assertEqual(total, 85)

    def test_presets_version_cached(self):
        self.assertEqual(self.service.store.data["presets_version"], 1)
        # 再次调用不应重新生成
        mtime = (self.paths.root / self.service.preset_roles("neon")["Arrow"]).stat().st_mtime_ns
        self.service.ensure_presets()
        self.assertEqual(mtime, (self.paths.root / self.service.preset_roles("neon")["Arrow"]).stat().st_mtime_ns)

    def test_styles_distinct(self):
        imgs = {pid: render_role("Arrow", STYLES[pid], 32) for pid in STYLES}
        keys = list(imgs)
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a, b = imgs[keys[i]], imgs[keys[j]]
                diff = sum(1 for p, q in zip(a.getdata(), b.getdata()) if p != q)
                self.assertGreater(diff, 100, f"{keys[i]} 与 {keys[j]} 风格过于相似")

    def test_hotspot_inside_filled_pixel_for_arrow(self):
        # 箭头热点应该落在图形上（或紧邻），避免点击偏移
        img = render_role("Arrow", STYLES["minimal"], 32)
        a = img.getchannel("A").getpixel((2, 2))
        self.assertGreater(a, 0)


if __name__ == "__main__":
    unittest.main()
