from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.descriptions import get_scheme_info, stype_label
from xr_logic_lab.core.registry import collect_fields, load_registry, strip_lua_comments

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

    def test_path_guides_keep_existing_card_text(self):
        info = get_scheme_info("walker", self.registry.schemes["walker"])
        self.assertIn("path_walk", info.summary + " " + " ".join(info.how))
        self.assertIn("syn", info.details)
        self.assertIn("sigtm", info.details)

    def test_direct_ini_fields_are_registered(self):
        sr_sound = self.registry.schemes["sr_sound"]
        self.assertIn("snd", sr_sound.optional_fields)
        self.assertIn("type", sr_sound.optional_fields)
        self.assertIn("skip_transfer_enemy", self.registry.schemes["mob_camp"].optional_fields)
        self.assertIn("aggressive_home", self.registry.schemes["mob_home"].optional_fields)

    def test_every_registered_scheme_has_details(self):
        missing = [
            name for name in self.registry.order
            if not get_scheme_info(name, self.registry.schemes[name]).details
        ]
        self.assertEqual(missing, [])

    def test_details_are_substantial(self):
        short = [
            name for name in self.registry.order
            if len(get_scheme_info(name, self.registry.schemes[name]).details) < 600
        ]
        self.assertEqual(short, [])

    def test_commented_fields_are_ignored(self):
        text = (
            '-- utils.cfg_get_string(ini, section, "commented", npc, true)\n'
            '--[[\n'
            'utils.cfg_get_string(ini, section, "blocked", npc, true)\n'
            ']]\n'
            'utils.cfg_get_string(ini, section, "real", npc, true)\n'
        )
        required, optional = collect_fields(strip_lua_comments(text))
        self.assertIn("real", required)
        self.assertNotIn("commented", required)
        self.assertNotIn("blocked", required)


if __name__ == "__main__":
    unittest.main()
