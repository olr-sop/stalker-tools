from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.validator import validate_text

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


def rules(text: str) -> set[str]:
    return {d.rule for d in validate_text(GAMEDATA, text)}


class SchemeRuleTests(unittest.TestCase):
    def test_meet_descending_is_ok(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
meet = meet

[meet]
meet_state = 30|hello@hail|20|wait@wait
"""
        self.assertNotIn("XL041", rules(text))

    def test_meet_ascending_warns(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
meet = meet

[meet]
meet_state = 20|wait@wait|30|hello@hail
"""
        self.assertIn("XL041", rules(text))

    def test_meet_nil_victim_is_ok(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
meet = meet

[meet]
victim = nil
"""
        self.assertNotIn("XL040", rules(text))

    def test_camper_sniper_and_no_retreat(self):
        text = """
[logic]
active = camper

[camper]
path_walk = a
path_look = b
sniper = true
no_retreat = true
"""
        self.assertIn("XL045", rules(text))

    def test_ph_sound_bad_range(self):
        text = """
[logic]
active = ph_sound

[ph_sound]
snd = test
min_idle = 10
max_idle = 5
"""
        self.assertIn("XL046", rules(text))

    def test_sr_teleport_without_points(self):
        text = """
[logic]
active = sr_teleport

[sr_teleport]
timeout = 100
"""
        self.assertIn("XL043", rules(text))

    def test_ph_code_without_code(self):
        text = """
[logic]
active = ph_code

[ph_code]
tips = st_codelock
"""
        self.assertIn("XL048", rules(text))

    def test_psy_antenna_1000_is_ok(self):
        text = """
[logic]
active = sr_psy_antenna

[sr_psy_antenna]
eff_intensity = 1000
hit_intensity = 1000
"""
        self.assertNotIn("XL054", rules(text))

    def test_psy_antenna_negative_warns(self):
        text = """
[logic]
active = sr_psy_antenna

[sr_psy_antenna]
eff_intensity = -10
hit_intensity = 1000
"""
        self.assertIn("XL054", rules(text))

    def test_mob_camp_without_look(self):
        text = """
[logic]
active = mob_camp

[mob_camp]
"""
        self.assertIn("XL044", rules(text))

    def test_danger_non_numeric(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
danger = danger_condition

[danger_condition]
ignore_distance = abc
"""
        self.assertIn("XL055", rules(text))

    def test_danger_missing_target(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
danger = no_such_danger
"""
        self.assertIn("XL056", rules(text))

    def test_active_scheme_without_set_scheme(self):
        text = """
[logic]
active = meet

[meet]
meet_state = 2|wait
"""
        self.assertIn("XL017", rules(text))

    def test_bool_type(self):
        text = """
[logic]
active = camper

[camper]
path_walk = a
path_look = b
sniper = maybe
"""
        self.assertIn("XL057", rules(text))

    def test_unknown_patrol_path(self):
        text = """
[logic]
active = walker

[walker]
path_walk = missing_path
"""
        diags = validate_text(GAMEDATA, text, known_paths={"known_path"})
        self.assertTrue(any(d.rule == "XL059" for d in diags))


if __name__ == "__main__":
    unittest.main()
