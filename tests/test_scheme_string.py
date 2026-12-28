import unittest

from mouse_it.core.scheme_string import (
    format_scheme_string,
    parse_scheme_string,
    split_windows_scheme,
)
from mouse_it.roles import ROLES, ROLE_KEYS


class SchemeStringTest(unittest.TestCase):
    def test_roles_are_17_in_order(self):
        self.assertEqual(len(ROLES), 17)
        self.assertEqual(
            ROLE_KEYS,
            (
                "Arrow", "Help", "AppStarting", "Wait", "Crosshair", "IBeam", "NWPen",
                "No", "SizeNS", "SizeWE", "SizeNWSE", "SizeNESW", "SizeAll",
                "UpArrow", "Hand", "Pin", "Person",
            ),
        )
        self.assertNotIn("Alternate", ROLE_KEYS)

    def test_roundtrip(self):
        values = [f"C:/cursors/{k}.cur" for k in ROLE_KEYS]
        raw = format_scheme_string(values)
        self.assertEqual(parse_scheme_string(raw), values)

    def test_empty_slots_preserved(self):
        values = [""] * 17
        values[0] = "C:/a.cur"
        values[13] = "C:/b.ani"
        self.assertEqual(parse_scheme_string(format_scheme_string(values)), values)

    def test_windows_aero_tail_fields_ignored(self):
        raw = ",".join([f"%SystemRoot%\\cursors\\aero_{i}.cur" for i in range(17)]
                       + ["@%systemroot%\\system32\\main.cpl", "-1020"])
        slots, tail = split_windows_scheme(raw)
        self.assertEqual(len(slots), 17)
        self.assertEqual(slots[0], "%SystemRoot%\\cursors\\aero_0.cur")
        self.assertEqual(tail, ["@%systemroot%\\system32\\main.cpl", "-1020"])
        self.assertEqual(parse_scheme_string(raw), slots)

    def test_short_string_padded(self):
        slots = parse_scheme_string("a.cur,b.cur")
        self.assertEqual(len(slots), 17)
        self.assertEqual(slots[:2], ["a.cur", "b.cur"])
        self.assertTrue(all(s == "" for s in slots[2:]))

    def test_format_requires_17(self):
        with self.assertRaises(ValueError):
            format_scheme_string(["a"] * 16)
        with self.assertRaises(ValueError):
            format_scheme_string(["a"] * 18)


if __name__ == "__main__":
    unittest.main()
