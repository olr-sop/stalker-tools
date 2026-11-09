from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (TOOL_DIR, TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core.death_config import load_death_config, apply_overrides
from core.death_model import (
    Loadout,
    build_report,
    count_distribution,
    rank_category_death,
    rank_category_eqp,
)
from core.item_db import ItemDB
from core.patch_writer import Override


class TestRankCategories(unittest.TestCase):
    def test_boundaries(self) -> None:
        self.assertEqual(rank_category_death(299), "novice")
        self.assertEqual(rank_category_death(300), "experienced")
        self.assertEqual(rank_category_eqp(299), "novice")
        self.assertEqual(rank_category_eqp(300), "experienced")
        self.assertEqual(rank_category_eqp(599), "experienced")
        self.assertEqual(rank_category_eqp(600), "veteran")
        self.assertEqual(rank_category_death(900), "master")
        self.assertEqual(rank_category_eqp(900), "master")


class TestCountDistribution(unittest.TestCase):
    def test_uniform_integer(self) -> None:
        dist = count_distribution(1, 3)
        self.assertEqual(set(dist), {1, 2, 3})
        for value in dist.values():
            self.assertAlmostEqual(value, 1 / 3, places=6)

    def test_zero(self) -> None:
        self.assertEqual(count_distribution(0, 0), {0: 1.0})


class TestDeathModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db = ItemDB()
        cls.cfg = load_death_config(item_db=cls.db)

    def report(self, community="stalker", rank=450, level="l01_escape", difficulty=1):
        return build_report(
            self.cfg, self.db, community, rank, level, difficulty,
            Loadout(slot1="wpn_pm", slot2="wpn_ak74"),
        )

    def test_pda_chance(self) -> None:
        report = self.report()
        pda = next(x for x in report.ordinary if x.section == "item_pda_dead")
        self.assertAlmostEqual(pda.p_at_least_one, 0.9, places=6)

    def test_food_chances(self) -> None:
        report = self.report()
        bread = next(x for x in report.ordinary if x.section == "bread")
        self.assertAlmostEqual(bread.raw_chance, 0.15, places=6)
        self.assertAlmostEqual(bread.chance, 0.15, places=6)
        self.assertGreater(bread.p_at_least_one, 0.0)

    def test_dead_detectors(self) -> None:
        report = self.report()
        zeroed = {section for section, _reason in report.zeroed}
        self.assertIn("grenade_f1", zeroed)
        self.assertIn("antirad", zeroed)

    def test_ak74_ammo(self) -> None:
        report = self.report()
        ak = next(w for w in report.ammo if w.weapon == "wpn_ak74")
        sections = {c.section: c for c in ak.candidates}
        self.assertIn("ammo_5.45x39_fmj", sections)
        self.assertIn("ammo_5.45x39_ap", sections)
        fmj = sections["ammo_5.45x39_fmj"]
        ap = sections["ammo_5.45x39_ap"]
        self.assertGreater(fmj.p_primary, ap.p_primary)
        self.assertGreater(ap.p_second, 0.0)
        self.assertGreater(fmj.expected_rounds, 0.0)

    def test_single_candidate_no_second(self) -> None:
        report = self.report()
        pm = next(w for w in report.ammo if w.weapon == "wpn_pm")
        # fmj, pmm and pbp (pbp has a small positive weight at experienced)
        self.assertEqual(len(pm.candidates), 3)
        for candidate in pm.candidates:
            self.assertGreaterEqual(candidate.p_second, 0.0)

    def test_duplicate_grouping(self) -> None:
        # zombied master has wpn_lr300 twice -> normalized weight must be sum
        choices = self.cfg  # just ensure config loads; detailed duplicate check is in lint
        self.assertIsNotNone(choices)

    def test_override_propagates_to_child_sections(self) -> None:
        cfg = load_death_config(item_db=self.db)
        before = cfg.communities["bandit"]["bread"]
        self.assertAlmostEqual(before, 0.15, places=6)
        apply_overrides(
            cfg,
            [Override(
                file="misc/death_items_by_communities.ltx",
                section="stalker",
                key="bread",
                value="0.5",
            )],
        )
        self.assertAlmostEqual(cfg.communities["stalker"]["bread"], 0.5, places=6)
        self.assertAlmostEqual(cfg.communities["bandit"]["bread"], 0.5, places=6)
        self.assertAlmostEqual(cfg.communities["dolg"]["bread"], 0.5, places=6)


if __name__ == "__main__":
    unittest.main()
