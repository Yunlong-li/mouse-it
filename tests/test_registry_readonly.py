import unittest

from mouse_it.core import registry
from mouse_it.roles import ROLE_KEYS


class RegistryReadOnlyTest(unittest.TestCase):
    """只读测试：不修改真实注册表。"""

    def test_read_active_has_17_roles(self):
        active = registry.read_active_cursors()
        self.assertEqual(set(active.values.keys()), set(ROLE_KEYS))

    def test_read_system_schemes_parses_slots(self):
        schemes = registry.read_system_schemes()
        for name, slots in schemes.items():
            self.assertEqual(len(slots), 17, name)
            self.assertFalse(any(s.startswith("@") for s in slots), name)

    def test_machine_default_template(self):
        tpl = registry.read_machine_default_template()
        if tpl is None:
            self.skipTest("HKLM 默认模板不存在")
        self.assertEqual(set(tpl.values.keys()), set(ROLE_KEYS))

    def test_snapshot_shape(self):
        snap = registry.snapshot_active()
        self.assertIn("values", snap)
        self.assertEqual(len(snap["values"]), 17)


if __name__ == "__main__":
    unittest.main()
