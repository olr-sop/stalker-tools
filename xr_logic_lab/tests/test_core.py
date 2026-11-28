from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.condlist import parse_condlist
from xr_logic_lab.core.registry import load_registry
from xr_logic_lab.core.validator import validate_text

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


class CondlistTests(unittest.TestCase):
    def test_effects_only_clause_has_empty_target(self):
        clauses = parse_condlist("%+hello -bye%")
        self.assertEqual(len(clauses), 1)
        self.assertEqual(clauses[0].target, "")
        self.assertEqual(len(clauses[0].sets), 2)
        self.assertFalse(clauses[0].errors)

    def test_probability(self):
        clauses = parse_condlist("{~25} a, {~50} b, c")
        self.assertEqual(clauses[0].checks[0].prob, 25)
        self.assertEqual(clauses[2].target, "c")

    def test_params_split_by_colon(self):
        clauses = parse_condlist("{=foo(1:bar)} a")
        self.assertEqual(clauses[0].checks[0].params, [1, "bar"])

    def test_comma_breaks_clause(self):
        clauses = parse_condlist("{=foo(1,2)} a")
        self.assertEqual(len(clauses), 2)

    def test_unbalanced(self):
        clauses = parse_condlist("{+a a")
        self.assertTrue(clauses[0].errors)


class RegistryTests(unittest.TestCase):
    def test_registry_count_and_missing(self):
        registry = load_registry(GAMEDATA)
        self.assertEqual(len(registry.schemes), 80)
        missing = [s for s in registry.schemes.values() if not s.exists]
        self.assertEqual(missing, [])
        self.assertNotIn("reactions", registry.schemes)

    def test_walker_required_path(self):
        registry = load_registry(GAMEDATA)
        walker = registry.schemes["walker"]
        self.assertIn("path_walk", walker.required_fields)
        self.assertIn("path_look", walker.optional_fields)

    def test_heli_velocity_is_not_required(self):
        registry = load_registry(GAMEDATA)
        heli = registry.schemes["heli_move"]
        self.assertNotIn("velocity", heli.required_fields)


class ValidatorTests(unittest.TestCase):
    def test_active_without_else(self):
        text = "[logic]\nactive = {+foo} walker\n\n[walker]\npath_walk = a\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL019" and d.severity == "P0" for d in diags))

    def test_missing_target(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info = {+foo} missing\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL013" for d in diags))

    def test_on_info_gap(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info2 = {+foo} walker\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL018" for d in diags))

    def test_unknown_condition(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info = {=no_such_func} walker\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL014" for d in diags))

    def test_probability_out_of_range(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info = {~150} walker\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL016" for d in diags))

    def test_probability_in_effects(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info = {+foo} walker %~50%\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL017" for d in diags))

    def test_duplicate_key(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\npath_walk = b\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL010" for d in diags))

    def test_self_target_with_effects(self):
        text = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\non_info = {+foo} walker %+bar%\n"
        diags = validate_text(GAMEDATA, text)
        self.assertTrue(any(d.rule == "XL021" for d in diags))

    def test_lamp_logic_is_not_xr_logic(self):
        text = "[logic]\ninfo_enable = some_info\n"
        diags = validate_text(GAMEDATA, text)
        self.assertFalse(any(d.rule == "XL003" for d in diags))


if __name__ == "__main__":
    unittest.main()
