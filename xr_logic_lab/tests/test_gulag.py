from __future__ import annotations

import unittest
from pathlib import Path

from xr_logic_lab.core.gulag import load_gulag_corpus, validate_gulag_corpus, validate_gulag_job
from xr_logic_lab.core.paths import load_spawn_paths, path_exists
from xr_logic_lab.core.registry import load_condlist_functions, load_registry

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


@unittest.skipUnless(GAMEDATA.is_dir(), "OLR gamedata is not available")
class GulagCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = load_gulag_corpus(GAMEDATA)
        cls.registry = load_registry(GAMEDATA)
        cls.conditions, cls.effects = load_condlist_functions(GAMEDATA)
        cls.paths = load_spawn_paths(GAMEDATA)

    def test_counts_and_sources(self):
        self.assertEqual(len(self.corpus.jobs), 138)
        self.assertEqual(len(self.corpus.sections), 319)
        self.assertEqual(sum(1 for j in self.corpus.jobs if j.referenced), 117)
        source = self.corpus.job("logic@esc_blockpost_patrol1")
        self.assertIsNotNone(source)
        self.assertEqual(source.source, "config/misc/gulag_escape.ltx")
        self.assertEqual(source.scheme, "patrol")

    def test_all_active_targets_exist_and_are_registered(self):
        for job in self.corpus.jobs:
            with self.subTest(job=job.root):
                self.assertIsNotNone(self.corpus.sections.get(job.active.lower()))
                self.assertIn(job.scheme, self.registry.schemes)

    def test_referenced_job_has_no_blocking_findings(self):
        job = self.corpus.job("logic@esc_blockpost_patrol1")
        diags = validate_gulag_job(
            job, self.corpus, self.registry, self.conditions, self.effects,
            known_paths=self.paths,
        )
        self.assertFalse(any(d.severity in ("P0", "P1") for d in diags), [d.format() for d in diags])

    def test_short_center_point_suffix_is_accepted(self):
        self.assertTrue(path_exists("kamp", self.paths, min_suffix=3))
        self.assertFalse(path_exists("kamp", self.paths, min_suffix=5))

    def test_corpus_has_no_p0_or_p1(self):
        _corpus, diags = validate_gulag_corpus(GAMEDATA, known_paths=self.paths)
        self.assertFalse(any(d.severity in ("P0", "P1") for d in diags), [d.format() for d in diags])
        rules = {(d.rule, d.severity) for d in diags}
        self.assertIn(("XL041", "P2"), rules)
        self.assertIn(("XL056", "P2"), rules)
        self.assertIn(("XL010", "P2"), rules)

    def test_test_template_paths_are_skipped_by_default(self):
        job = self.corpus.job("logic@test2_kamp1")
        diags = validate_gulag_job(
            job, self.corpus, self.registry, self.conditions, self.effects,
            known_paths=self.paths,
        )
        self.assertTrue(any(d.rule == "XL059" for d in diags))


if __name__ == "__main__":
    unittest.main()
