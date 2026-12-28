import tempfile
import unittest
from pathlib import Path

from mouse_it.core.store import Store
from mouse_it.paths import AppPaths


class StoreTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.paths = AppPaths(Path(self._td.name) / "appdata").ensure()
        self.store = Store(self.paths)

    def tearDown(self):
        self._td.cleanup()

    def test_roundtrip_and_atomic_save(self):
        self.store.user_schemes["我的方案"] = {"roles": {"Arrow": "cursors/assets/a.cur"}, "created_at": "x"}
        self.store.set_applied("我的方案", "我的方案", {"Arrow": "cursors/assets/a.cur"})
        self.store.save()
        self.assertTrue(self.paths.schemes_json.is_file())
        again = Store(self.paths)
        self.assertIn("我的方案", again.user_schemes)
        self.assertEqual(again.get_applied()["name"], "我的方案")

    def test_corrupt_json_falls_back_to_backup(self):
        self.store.user_schemes["A"] = {"roles": {}, "created_at": "x"}
        self.store.save()
        self.store.user_schemes["B"] = {"roles": {}, "created_at": "y"}
        self.store.save()  # 此时 .bak 是 {"A"} 版本
        self.paths.schemes_json.write_text("{broken", encoding="utf-8")
        again = Store(self.paths)
        self.assertIn("A", again.user_schemes)

    def test_asset_paths_relative(self):
        rel, abs_path = self.store.new_asset(".CUR")
        self.assertTrue(rel.startswith("cursors/assets/"))
        self.assertTrue(rel.endswith(".cur"))
        self.assertEqual(self.paths.resolve(rel), abs_path)
        self.assertEqual(self.paths.to_rel(abs_path), rel)

    def test_gc_assets_keeps_referenced(self):
        rel1, p1 = self.store.new_asset(".cur")
        rel2, p2 = self.store.new_asset(".cur")
        p1.write_bytes(b"x")
        p2.write_bytes(b"y")
        self.store.user_schemes["S"] = {"roles": {"Arrow": rel1}}
        removed = self.store.gc_assets()
        self.assertEqual(removed, 1)
        self.assertTrue(p1.exists())
        self.assertFalse(p2.exists())

    def test_gc_keeps_extra(self):
        rel1, p1 = self.store.new_asset(".cur")
        p1.write_bytes(b"x")
        self.store.gc_assets(keep_extra=(rel1,))
        self.assertTrue(p1.exists())


if __name__ == "__main__":
    unittest.main()
