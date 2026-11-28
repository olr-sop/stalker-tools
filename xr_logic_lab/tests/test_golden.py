from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.validator import validate_file

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


class GoldenTests(unittest.TestCase):
    def _rules(self, rel: str) -> list[tuple[str, str]]:
        diags = validate_file(GAMEDATA, GAMEDATA / rel)
        return [(d.rule, d.severity) for d in diags]

    def test_clean_walker_and_trader(self):
        self.assertEqual(self._rules(r"config\scripts\levels\military\mil_toad.ltx"), [])
        self.assertEqual(self._rules(r"config\scripts\levels\swamp\swa_stalker_bullfrog.ltx"), [])

    def test_known_combat_ignore_in_logic(self):
        rules = self._rules(r"config\scripts\levels\agroprom\agr_stalker_killer_quest.ltx")
        self.assertEqual(rules, [("XL009", "P1"), ("XL009", "P1")])

    def test_known_on_info_gap(self):
        rules = self._rules(r"config\scripts\levels\escape\esc_rupor.ltx")
        self.assertEqual(rules, [("XL018", "P1"), ("XL018", "P1")])

    def test_known_duplicate_and_logic_fields(self):
        rules = self._rules(r"config\scripts\levels\pripyat\pri_monolith_unknown.ltx")
        self.assertIn(("XL010", "P2"), rules)
        self.assertIn(("XL009", "P1"), rules)

    def test_no_p0_in_samples(self):
        for rel in (
            r"config\scripts\levels\military\mil_toad.ltx",
            r"config\scripts\levels\swamp\swa_stalker_bullfrog.ltx",
            r"config\scripts\levels\rostok\ros_code_door_1.ltx",
            r"config\scripts\levels\yantar\yan_scientist_professor.ltx",
        ):
            with self.subTest(rel=rel):
                self.assertFalse(any(sev == "P0" for _rule, sev in self._rules(rel)))


if __name__ == "__main__":
    unittest.main()
