#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for the engine-faithful parts of trade_core.

Run from ``stalker_tools``:
    python -m unittest discover -s trade_editor/tests -p "test_*.py"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (TOOL_DIR, TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core import trade_core as tc


class PriceFormulaTests(unittest.TestCase):
    def test_condition_factor(self):
        self.assertAlmostEqual(tc.condition_factor(1.0), 1.0, places=6)
        self.assertAlmostEqual(tc.condition_factor(0.0), 0.1 ** 0.75, places=6)
        self.assertAlmostEqual(tc.condition_factor(0.5), 0.55 ** 0.75, places=6)

    def test_relation_factor(self):
        self.assertEqual(tc.relation_factor(-1000), 0.0)
        self.assertEqual(tc.relation_factor(0), 0.5)
        self.assertEqual(tc.relation_factor(1000), 1.0)
        self.assertEqual(tc.relation_factor(-5000), 0.0)
        self.assertEqual(tc.relation_factor(5000), 1.0)

    def test_action_factor_both_orders(self):
        # buy: friend > enemy
        self.assertAlmostEqual(tc.action_factor(0.2, 0.1, 0.0), 0.1)
        self.assertAlmostEqual(tc.action_factor(0.2, 0.1, 0.5), 0.15)
        self.assertAlmostEqual(tc.action_factor(0.2, 0.1, 1.0), 0.2)
        # sell: friend < enemy
        self.assertAlmostEqual(tc.action_factor(4.5, 6.5, 0.0), 6.5)
        self.assertAlmostEqual(tc.action_factor(4.5, 6.5, 0.5), 5.5)
        self.assertAlmostEqual(tc.action_factor(4.5, 6.5, 1.0), 4.5)

    def test_ak74_examples(self):
        # 170 * 1.0 * 5.5 = 935
        b = tc.compute_price(170, 1.0, 0, 4.5, 6.5)
        self.assertEqual(b.unit_price, 935)
        # 50% condition: 0.55^0.75 * 935
        b = tc.compute_price(170, 0.5, 0, 4.5, 6.5)
        self.assertEqual(b.unit_price, int(935 * (0.55 ** 0.75)))
        # buy neutral: 170 * 0.15 = 25.5 -> 25
        b = tc.compute_price(170, 1.0, 0, 0.2, 0.1)
        self.assertEqual(b.unit_price, 25)

    def test_quantity(self):
        b = tc.compute_price(170, 1.0, 0, 4.5, 6.5, quantity=3)
        self.assertEqual(b.total, 935 * 3)


class FactorParserTests(unittest.TestCase):
    def test_two_numbers(self):
        fs = tc.parse_factor_value("0.5,\t\t0.4")
        self.assertEqual(fs.kind, "explicit")
        self.assertAlmostEqual(fs.friend, 0.5)
        self.assertAlmostEqual(fs.enemy, 0.4)

    def test_empty_is_disabled(self):
        self.assertEqual(tc.parse_factor_value("").kind, "disabled")
        self.assertEqual(tc.parse_factor_value("   ").kind, "disabled")

    def test_decimal_comma_is_invalid(self):
        self.assertEqual(tc.parse_factor_value("1, 0,6").kind, "invalid")
        self.assertEqual(tc.parse_factor_value("4, 0,95").kind, "invalid")

    def test_missing_comma_is_invalid(self):
        self.assertEqual(tc.parse_factor_value("2\t\t0.8").kind, "invalid")

    def test_atoi_like(self):
        self.assertEqual(tc.atoi_like("0.7"), 0)
        self.assertEqual(tc.atoi_like("4.9"), 4)
        self.assertEqual(tc.atoi_like(" 12\t"), 12)
        self.assertEqual(tc.atof_like("0,6"), 0.0)


class CondlistTests(unittest.TestCase):
    def test_else_and_checks(self):
        clauses = tc.parse_condlist("{+a -b} foo, {~50} bar, baz")
        self.assertEqual(len(clauses), 3)
        self.assertEqual(clauses[0].target, "foo")
        self.assertEqual([c.sign for c in clauses[0].checks], ["+", "-"])
        self.assertEqual(clauses[1].checks[0].kind, "prob")
        self.assertEqual(clauses[2].checks, [])

    def test_func_params_use_colon(self):
        clauses = tc.parse_condlist("{=npc_community(trader)} yes, no")
        func = clauses[0].checks[0]
        self.assertEqual(func.func, "npc_community")
        self.assertEqual(func.params, ["trader"])

    def test_comma_inside_params_is_not_supported(self):
        # Mirrors trade_manager's split on every comma.
        clauses = tc.parse_condlist("{=foo(1,2)} a, b")
        self.assertGreaterEqual(len(clauses), 2)

    def test_sets(self):
        clauses = tc.parse_condlist("{+a} foo %+b -c%, bar")
        self.assertEqual(clauses[0].target, "foo")
        self.assertEqual([x.name for x in clauses[0].sets], ["b", "c"])

    def test_never(self):
        clauses = tc.parse_condlist("{+a} never, fallback")
        self.assertTrue(clauses[0].target_is_never)

    def test_sim(self):
        clauses = tc.parse_condlist("{+quest} late, early")
        state = tc.SimState(infos={"quest"})
        res = tc.evaluate_condlist(clauses, state)
        self.assertEqual(res.target, "late")
        state = tc.SimState(infos=set())
        res = tc.evaluate_condlist(clauses, state)
        self.assertEqual(res.target, "early")

    def test_sim_func(self):
        clauses = tc.parse_condlist("{=actor_in_dolg} duty, other")
        state = tc.SimState(actor_community="actor_dolg")
        self.assertEqual(tc.evaluate_condlist(clauses, state).target, "duty")
        state = tc.SimState(actor_community="actor")
        self.assertEqual(tc.evaluate_condlist(clauses, state).target, "other")


class LtxRoundTripTests(unittest.TestCase):
    def test_edit_preserves_crlf_and_cp1251(self):
        text = ("[trader]\r\n"
                "buy_condition = b\r\n"
                "\r\n"
                "[b]\r\n"
                "wpn_ak74\t\t= 0.2,\t\t0.1 ; comment\r\n"
                "af_x\t\t\t;NO TRADE\r\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trade_test.ltx"
            path.write_bytes(text.encode("cp1251"))
            doc = tc.LtxDocument.from_file(path)
            self.assertEqual(doc.section("b").entry("wpn_ak74").value, "0.2,\t\t0.1")
            doc.set_entry("b", "wpn_ak74", "0.5, 0.4")
            doc.disable_entry("b", "af_x")
            doc.save()
            raw = path.read_bytes()
            self.assertIn(b"\r\n", raw)
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
            decoded = raw.decode("cp1251")
            self.assertIn("wpn_ak74", decoded)
            self.assertIn("= 0.5, 0.4", decoded)
            self.assertIn(";NO TRADE", decoded)

    def test_insert_remove(self):
        text = "[trader]\nbuy_condition = b\n\n[b]\nfoo = 1, 1\n"
        doc = tc.LtxDocument(None, text)
        doc.insert_entry("b", "bar", "2, 2")
        doc.remove_entry("b", "foo")
        self.assertIsNone(doc.section("b").entry("foo"))
        self.assertEqual(doc.section("b").entry("bar").value, "2, 2")


class CommaFixTests(unittest.TestCase):
    def test_find_fixes(self):
        text = ("[trader]\nbuy_condition = b\n\n[b]\n"
                "a = 1, 0,6\n"
                "c = 2\t\t0.8\n"
                "d = 0.7, 0.6\n")
        doc = tc.LtxDocument(None, text)
        preset = tc.TradePreset(Path("trade_test.ltx"), doc)
        fixes = tc.find_comma_fixes(preset)
        by_item = {f.item: f.new for f in fixes}
        self.assertEqual(by_item.get("a"), "1, 0.6")
        self.assertEqual(by_item.get("c"), "2, 0.8")
        self.assertNotIn("d", by_item)  # fractional count is ambiguous


if __name__ == "__main__":
    unittest.main()
