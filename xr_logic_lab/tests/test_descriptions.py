from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.descriptions import get_scheme_info, stype_label
from xr_logic_lab.core.registry import load_registry

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


class DescriptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry(GAMEDATA)

    def test_mobile_means_mutants(self):
        self.assertEqual(stype_label("stype_mobile"), "мутанты")
        self.assertEqual(stype_label("stype_stalker"), "сталкеры")
        self.assertEqual(stype_label("stype_item"), "предметы")
        self.assertEqual(stype_label("stype_restrictor"), "рестрикторы")
        self.assertEqual(stype_label("stype_heli"), "вертолёты")

    def test_danger_card_documents_condition(self):
        info = get_scheme_info("danger", self.registry.schemes["danger"])
        self.assertIn("danger_condition", info.details)
        self.assertIn("ignore_distance_hit", info.details)
        self.assertIn("ignore_distance_danger_hit", info.details)
        self.assertIn("danger_inertion_time_grenade", info.details)
        self.assertIn("ignore_types", info.details)
        self.assertIn("метрах", info.details)

    def test_generic_cards_have_details(self):
        for name in (
            "danger",
            "meet",
            "wounded",
            "combat_ignore",
            "death",
            "combat",
            "use",
            "hit",
            "actor_dialogs",
            "mob_combat",
            "ph_on_hit",
        ):
            info = get_scheme_info(name, self.registry.schemes[name])
            self.assertTrue(info.details, name)
            self.assertNotIn("mobile", info.summary.lower())


if __name__ == "__main__":
    unittest.main()
