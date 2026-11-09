from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (TOOL_DIR, TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core.xray_ini import XRayIni, parse_ini_text


class TestXRayIni(unittest.TestCase):
    def test_include_and_inheritance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base.ltx").write_text(
                "[stalker]\nbread = 0.0006\nwater = 0.03\n[bandit]:stalker\nvodka = 0.005\n",
                encoding="cp1251",
            )
            (root / "main.ltx").write_text(
                '#include "base.ltx"\n[child]:bandit\nsigaret = 0.05\n',
                encoding="cp1251",
            )
            ini = XRayIni(root).load("main.ltx")
            self.assertAlmostEqual(ini.get_float("child", "bread"), 0.0006)
            self.assertAlmostEqual(ini.get_float("child", "vodka"), 0.005)
            self.assertAlmostEqual(ini.get_float("child", "sigaret"), 0.05)
            self.assertIn("bandit", ini.section("child").parents)

    def test_comments_and_quotes(self) -> None:
        text = '[spawn]\n device_torch = 1, prob = 1 ; comment\n water = "0.5" // tail\n'
        sections, warnings = parse_ini_text(text, ".")
        self.assertEqual(sections["spawn"]["device_torch"], "1,prob=1")
        self.assertEqual(sections["spawn"]["water"], "0.5")
        self.assertEqual(warnings, [])

    def test_section_without_keys(self) -> None:
        text = "[ammo_drop_exclude]\nwpn_knife\nwpn_binoc\n"
        sections, _ = parse_ini_text(text, ".")
        self.assertEqual(list(sections["ammo_drop_exclude"]), ["wpn_knife", "wpn_binoc"])


if __name__ == "__main__":
    unittest.main()
