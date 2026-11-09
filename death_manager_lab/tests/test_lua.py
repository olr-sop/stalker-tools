from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (TOOL_DIR, TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core import paths
from core.lua_tables import load_equipment_tables


class TestLuaTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tables = load_equipment_tables(paths.EQUIPMENT_SCRIPT)

    def test_top_level_tables(self) -> None:
        for name in (
            "weapon_tables",
            "weapon_tables_sniper",
            "weapon_tables_specnaz",
            "class_tables",
            "skip_npc_names",
            "faction_groups",
            "addon_rules",
        ):
            self.assertIn(name, self.tables)

    def test_stalker_novice(self) -> None:
        rank = self.tables["weapon_tables"].get("stalker").get("novice")
        self.assertAlmostEqual(float(rank.get("second_chance")), 0.33, places=3)
        first = rank.get("first").array
        sections = [entry.get("section") for entry in first]
        self.assertIn("wpn_pm", sections)

    def test_class_table_refs_resolved(self) -> None:
        for entry in self.tables["class_tables"].array:
            table = entry.get("table")
            self.assertIsNotNone(table)
            self.assertTrue(hasattr(table, "get"))

    def test_skip_names(self) -> None:
        self.assertGreater(len(self.tables["skip_npc_names"].map), 100)
        self.assertTrue(self.tables["skip_npc_names"].map.get("lvl1_escape_stalker"))


if __name__ == "__main__":
    unittest.main()
