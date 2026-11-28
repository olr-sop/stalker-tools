from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from xr_logic_lab.core.ltx import parse_file, parse_text
from xr_logic_lab.core.resolve import resolve_logic_file


class ResolveTests(unittest.TestCase):
    def test_include(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "b.ltx").write_text("[logic]\nactive = walker\n", encoding="utf-8")
            (root / "a.ltx").write_text('#include "b.ltx"\n[walker]\npath_walk = a\n', encoding="utf-8")
            ltx = parse_file(root / "a.ltx")
            self.assertTrue(ltx.has_section("logic"))
            self.assertTrue(ltx.has_section("walker"))

    def test_cfg_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts" / "ext.ltx").write_text("[logic]\nactive = walker\n\n[walker]\npath_walk = a\n", encoding="utf-8")
            main = parse_text("[logic]\ncfg = scripts\\ext.ltx\n")
            resolved, target = resolve_logic_file(root, main)
            self.assertIsNotNone(target)
            self.assertTrue(target.is_file())
            self.assertEqual(resolved.section("logic").value("active"), "walker")

    def test_missing_cfg(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main = parse_text("[logic]\ncfg = scripts\\missing.ltx\n")
            resolved, target = resolve_logic_file(root, main)
            self.assertIsNotNone(target)
            self.assertFalse(target.is_file())
            self.assertIs(resolved, main)


if __name__ == "__main__":
    unittest.main()
