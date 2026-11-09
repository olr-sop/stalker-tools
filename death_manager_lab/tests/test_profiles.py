from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (TOOL_DIR, TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core import paths
from core.item_db import ItemDB
from core.profiles import ProfileDB


class TestProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db = ItemDB()
        cls.profiles = ProfileDB(cls.db)

    def test_profiles_loaded(self) -> None:
        self.assertGreater(len(self.profiles.profiles), 300)
        self.assertGreater(len(self.profiles.characters), 100)

    def test_supplies_include_expanded(self) -> None:
        profile = self.profiles.profile("sim_stalker_novice_default1")
        self.assertIsNotNone(profile)
        sections = {entry.section for entry in profile.supplies}
        self.assertIn("device_torch", sections)
        self.assertIn("bread", sections)
        self.assertIn("harmonica_a", sections)

    def test_specific_character_pool(self) -> None:
        pool = self.profiles.pool_for_character("sim_stalker_novice")
        self.assertGreater(len(pool), 1)
        for profile in pool:
            self.assertIn("sim_stalker_novice", profile.classes)

    def test_named_character(self) -> None:
        pool = self.profiles.pool_for_character("esc_wolf")
        self.assertEqual([p.id for p in pool], ["esc_wolf"])

    def test_indented_supplies_include_is_ignored(self) -> None:
        # character_desc_simulation.xml uses "\t#include ..." inside <supplies>;
        # CXml::ParseFile only expands column-0 includes, so the food file is lost.
        profile = self.profiles.profile("agreh_regular")
        self.assertIsNotNone(profile)
        sections = {entry.section for entry in profile.supplies}
        self.assertIn("device_torch", sections)
        self.assertNotIn("bread", sections)


if __name__ == "__main__":
    unittest.main()
