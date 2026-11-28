from __future__ import annotations

import unittest

from xr_logic_lab.core.ltx import parse_text
from xr_logic_lab.core.simulator import SimState, Simulator


def run(text: str, *, steps: int = 2, dt: int = 1, seed: int = 1, **state_kwargs):
    ltx = parse_text(text)
    state = SimState(**state_kwargs)
    return Simulator(ltx, state, seed=seed).run(steps, dt)


class SimulatorTests(unittest.TestCase):
    def test_active_and_info_switch(self):
        text = """
[logic]
active = walker

[walker]
path_walk = a
on_info = {+foo} walker2

[walker2]
path_walk = b
"""
        result = run(text, steps=1, infos={"foo"})
        self.assertEqual(result.initial_section, "walker")
        self.assertEqual(result.state.section, "walker2")
        self.assertTrue(any(e.outcome == "switched" and e.target == "walker2" for e in result.events))

    def test_timer(self):
        text = """
[logic]
active = walker

[walker]
on_timer = 5| walker2

[walker2]
"""
        result = run(text, steps=7, dt=1)
        switch = [e for e in result.events if e.outcome == "switched"]
        self.assertEqual(len(switch), 1)
        self.assertEqual(switch[0].time, 5)

    def test_effects_only_does_not_switch(self):
        text = """
[logic]
active = walker

[walker]
on_info = {+foo} %+bar%

[walker2]
"""
        result = run(text, steps=1, infos={"foo"})
        self.assertEqual(result.state.section, "walker")
        self.assertIn("bar", result.state.infos)
        self.assertTrue(any(e.outcome == "effects-only" for e in result.events))

    def test_never_does_not_switch(self):
        text = """
[logic]
active = walker

[walker]
on_info = {+foo} never %+bar%
"""
        result = run(text, steps=1, infos={"foo"})
        self.assertEqual(result.state.section, "walker")
        self.assertIn("bar", result.state.infos)
        self.assertTrue(any(e.target == "never" for e in result.events))

    def test_probability_100(self):
        text = """
[logic]
active = walker

[walker]
on_info = {~100} walker2

[walker2]
"""
        result = run(text, steps=1, seed=1)
        self.assertEqual(result.state.section, "walker2")

    def test_probability_0(self):
        text = """
[logic]
active = walker

[walker]
on_info = {~0} walker2

[walker2]
"""
        result = run(text, steps=1, seed=1)
        self.assertEqual(result.state.section, "walker")

    def test_unknown_condition_warns_and_does_not_switch(self):
        text = """
[logic]
active = walker

[walker]
on_info = {=no_such_condition} walker2

[walker2]
"""
        result = run(text, steps=1)
        self.assertEqual(result.state.section, "walker")
        self.assertTrue(any("unknown condition" in w for w in result.warnings))

    def test_distance_ge_is_strict(self):
        text = """
[logic]
active = walker

[walker]
on_actor_dist_ge = 5| walker2

[walker2]
"""
        self.assertEqual(run(text, steps=1, dist=5).state.section, "walker")
        self.assertEqual(run(text, steps=1, dist=6).state.section, "walker2")

    def test_signal_gate(self):
        text = """
[logic]
active = walker

[walker]
on_signal = go| walker2

[walker2]
"""
        self.assertEqual(run(text, steps=1).state.section, "walker")
        self.assertEqual(run(text, steps=1, signals={"go"}).state.section, "walker2")

    def test_same_section_reapplies_effects(self):
        text = """
[logic]
active = walker

[walker]
on_info = {+foo} walker %=inc_counter(c)%
"""
        result = run(text, steps=2, infos={"foo"})
        self.assertEqual(result.state.section, "walker")
        self.assertEqual(result.state.counters.get("c"), 2)


if __name__ == "__main__":
    unittest.main()
