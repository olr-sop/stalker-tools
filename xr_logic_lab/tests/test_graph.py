from __future__ import annotations

import unittest

from xr_logic_lab.core.graph import build_graph
from xr_logic_lab.core.ltx import parse_text
from xr_logic_lab.core.registry import load_registry
from pathlib import Path

GAMEDATA = Path(r"Q:\OLRDev\OLR\gamedata")


class GraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry(GAMEDATA)

    def test_simple_graph(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
on_info = {+foo} walker2

[walker2]
path_walk = b
"""
        graph = build_graph(parse_text(text), self.registry)
        self.assertIn("walker", graph.nodes)
        self.assertIn("walker2", graph.nodes)
        self.assertTrue(graph.nodes["walker2"].reachable)
        self.assertEqual(graph.unreachable, [])
        self.assertTrue(any(e.source == "walker" and e.target == "walker2" for e in graph.edges))

    def test_unreachable(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a

[remark]
anim = wait
"""
        graph = build_graph(parse_text(text), self.registry)
        self.assertIn("remark", graph.unreachable)

    def test_missing_target(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
on_info = {+foo} missing
"""
        graph = build_graph(parse_text(text), self.registry)
        self.assertTrue(any(e.target == "missing" and e.missing for e in graph.edges))
        self.assertIn("missing", graph.nodes)

    def test_danger_condition_helper_edge(self):
        text = """
[logic]
active = kamp1
danger = danger_condition

[kamp1]
center_point = camp

[danger_condition]
ignore_distance = 10
"""
        graph = build_graph(parse_text(text), self.registry)
        self.assertTrue(any(e.source == "[logic]" and e.target == "danger_condition" for e in graph.edges))
        self.assertTrue(graph.nodes["danger_condition"].reachable)
        self.assertEqual(graph.unreachable, [])


if __name__ == "__main__":
    unittest.main()
