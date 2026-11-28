from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from xr_logic_lab.core.editor_model import EditError, add_section, add_transition, delete_section, diff, rename_section, set_field, sections
from xr_logic_lab.core.ltx import parse_text
from xr_logic_lab.core.paths import path_exists, read_spawn_paths
from xr_logic_lab.core.registry import Registry, SchemeSpec
from xr_logic_lab.core.resolve import resolve_logic_file
from xr_logic_lab.core.resources import build_resource_index, check_resources
from xr_logic_lab.core.symbols import build_symbol_index
from xr_logic_lab.core.descriptions import FIELD_HINTS, CURATED
from xr_logic_lab.core.messages_ru import localize_diagnostic
from xr_logic_lab.core.rulebook import XL_RULES
from xr_logic_lab.core.registry import load_registry
from xr_logic_lab.core.validator import Diagnostic, validate_model
from xr_logic_lab.core.editor_model import sections as section_spans


def chunk(chunk_id: int, data: bytes) -> bytes:
    return struct.pack("<II", chunk_id, len(data)) + data


class SpawnPathTests(unittest.TestCase):
    def test_reads_chunk3_names(self):
        paths = []
        for index, name in enumerate(("alpha_walk", "beta_look")):
            body = chunk(0, name.encode("cp1251") + b"\x00") + chunk(1, b"")
            paths.append(chunk(index, body))
        container = chunk(1, b"".join(paths))
        count = chunk(0, struct.pack("<I", len(paths)))
        blob = chunk(3, count + container)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.spawn"
            path.write_bytes(blob)
            self.assertEqual(read_spawn_paths(path), {"alpha_walk", "beta_look"})

    def test_gulag_prefix(self):
        known = {"esc_lager_camp_center_task"}
        self.assertTrue(path_exists("camp_center_task", known))
        self.assertFalse(path_exists("med_patrol", known))


class ConfigResolveTests(unittest.TestCase):
    def test_cfg_prefers_config_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config" / "scripts").mkdir(parents=True)
            (root / "config" / "scripts" / "ext.ltx").write_text("[logic]\nactive = walker\n", encoding="utf-8")
            main = parse_text("[logic]\ncfg = scripts\\ext.ltx\n")
            resolved, target = resolve_logic_file(root, main)
            self.assertEqual(target, (root / "config" / "scripts" / "ext.ltx").resolve())
            self.assertEqual(resolved.section("logic").value("active"), "walker")


class EditorTests(unittest.TestCase):
    BASE = "[logic]\nactive = walker\n\n[walker]\npath_walk = a\n"

    def test_add_and_delete(self):
        text = add_section(self.BASE, "remark")
        self.assertIn("[remark]", text)
        self.assertEqual([s.name for s in sections(text)], ["logic", "walker", "remark"])
        text = delete_section(text, "remark")
        self.assertNotIn("[remark]", text)

    def test_add_transition_uses_next_suffix(self):
        text = self.BASE + "\n[remark]\n"
        text = add_transition(text, "walker", "on_info", "remark", condition="{+done}")
        self.assertIn("on_info = {+done} remark", text)
        text = add_transition(text, "walker", "on_info", "remark", condition="{+again}")
        self.assertIn("on_info2 = {+again} remark", text)

    def test_timer_and_signal(self):
        text = self.BASE + "\n[remark]\n"
        text = add_transition(text, "walker", "on_timer", "remark", prefix="5000")
        self.assertIn("on_timer = 5000|remark", text)
        text = add_transition(text, "walker", "on_signal", "remark", prefix="go")
        self.assertIn("on_signal = go|remark", text)

    def test_rename_set_field_and_diff(self):
        text = rename_section(self.BASE, "walker", "walker2")
        self.assertIn("[walker2]", text)
        text = set_field(text, "walker2", "path_walk", "b")
        self.assertIn("path_walk = b", text)
        changes = diff(self.BASE, text)
        self.assertTrue(any(x["kind"] == "remove" for x in changes))
        self.assertTrue(any(x["kind"] == "add" for x in changes))

    def test_invalid_edit(self):
        with self.assertRaises(EditError):
            add_section(self.BASE, "walker")
        with self.assertRaises(EditError):
            add_transition(self.BASE, "walker", "on_info", "missing")


class ResourceTests(unittest.TestCase):
    def test_index_and_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "config" / "misc").mkdir(parents=True)
            (root / "config" / "gameplay" / "dialogs").mkdir(parents=True)
            (root / "scripts" / "sound_theme.script").write_text("theme = {\n  reac_see = {min_snd = 1},\n}\n", encoding="utf-8")
            (root / "scripts" / "state_lib.script").write_text("wait = {\n}\n", encoding="utf-8")
            (root / "scripts" / "mob_sound.script").write_text("hello = {\n}\n", encoding="utf-8")
            (root / "config" / "misc" / "script_sound.ltx").write_text("[radio]\nstalker = 0,x\n", encoding="utf-8")
            (root / "config" / "gameplay" / "dialogs" / "d.xml").write_text('<dialog id="talk_one"></dialog>', encoding="utf-8")
            index = build_resource_index(root)
            text = """
[logic]
active = remark

[remark]
anim = wait
snd = reac_see

[remark2]
anim = missing_anim
snd = missing_sound

[meet]
meet_dialog = talk_one, missing_dialog
"""
            hits = check_resources(parse_text(text), Registry(gamedata=root), index)
            messages = " ".join(h[4] for h in hits)
            self.assertIn("missing_sound", messages)
            self.assertIn("missing_anim", messages)
            self.assertIn("missing_dialog", messages)
            self.assertNotIn("reac_see", messages)


class EventAndIdTests(unittest.TestCase):
    def test_unsupported_event_and_missing_id(self):
        registry = Registry(gamedata=Path("."))
        spec = SchemeSpec(
            scheme="heli_move", file="heli_move", stype="stype_heli", registered_at=1,
            exists=True, has_set_scheme=True, has_add_to_binder=True,
            methods={"execute"}, action_ids={"missing_action"},
        )
        registry.schemes["heli_move"] = spec
        registry.action_names = {"known_action"}
        text = "[logic]\nactive = heli_move\non_death = death\n\n[heli_move]\n\n[death]\n"
        diags = validate_model(parse_text(text), registry, set(), set(), file_label="<test>")
        rules = [(d.rule, d.severity) for d in diags]
        self.assertIn(("XL026", "P1"), rules)
        self.assertIn(("XL027", "P1"), rules)


class SymbolTests(unittest.TestCase):
    def test_function_and_infoportion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "config" / "gameplay" / "infoportions").mkdir(parents=True)
            (root / "scripts" / "xr_conditions.script").write_text(
                "-- check flag\nfunction has_flag(npc, section, field)\n\treturn true\nend\n", encoding="utf-8")
            (root / "config" / "gameplay" / "infoportions" / "info.xml").write_text(
                '<info_portion id="quest_done"><action>give_reward</action><task>quest_end</task></info_portion>', encoding="utf-8")
            index = build_symbol_index(root)
            function = index.find("has_flag")[0]
            self.assertEqual(function.kind, "function")
            self.assertIn("has_flag", function.source)
            infop = index.find("quest_done")[0]
            self.assertEqual(infop.kind, "infoportion")
            self.assertIn("give_reward", infop.actions)
            self.assertIn("quest_end", infop.tasks)


class FieldCoverageTests(unittest.TestCase):
    def test_every_registry_field_has_hint(self):
        gamedata = Path(r"Q:\OLRDev\OLR\gamedata")
        if not gamedata.is_dir():
            self.skipTest("OLR gamedata is not available")
        registry = load_registry(gamedata)
        fields = {f.name for spec in registry.schemes.values() for f in spec.fields.values()}
        self.assertEqual(sorted(fields - set(FIELD_HINTS)), [])
        self.assertEqual(sorted(set(registry.schemes) - set(CURATED)), [])


class RussianPresentationTests(unittest.TestCase):
    def test_rulebook_is_complete_range(self):
        codes = [rule.code for rule in XL_RULES]
        self.assertIn("XL001", codes)
        self.assertIn("XL062", codes)
        self.assertGreaterEqual(len(codes), 50)

    def test_xl059_message_has_path(self):
        localized = localize_diagnostic(Diagnostic(
            rule="XL059", severity="P1",
            message="patrol path 'med_patrol' is not in all.spawn",
            field="path_walk",
        ))
        self.assertIn("med_patrol", localized["message"])
        self.assertIn("all.spawn", localized["message"])


if __name__ == "__main__":
    unittest.main()
