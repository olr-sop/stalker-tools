from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = TOOL_DIR.parent
for path in (TOOL_DIR, TOOLS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.game_graph import (  # noqa: E402
    build_level_gct,
    read_game_graph,
    read_game_graph_bytes,
    read_level_ai_header,
    read_level_gct_header,
    read_spawn_graph_points,
)
from core.all_spawn import read_all_spawn  # noqa: E402
from core.game_maps import read_level_maps  # noqa: E402
from core.paths import GamePaths  # noqa: E402
from core.presets import read_terrain_presets  # noqa: E402
from core.dds import decode_dds, dds_to_png  # noqa: E402
from core.smart_terrain import (  # noqa: E402
    read_config_sections,
    read_spawn_respawners,
    read_spawn_smart_terrains,
)
from core.simulation import read_simulation  # noqa: E402
from core.spawn_categories import SpawnCategories, load_spawn_categories  # noqa: E402
from core.texture_cache import TextureCache, sha256_file  # noqa: E402


class PathResolutionTest(unittest.TestCase):
    def _gamedata(self, root: Path) -> Path:
        gamedata = root / "gamedata"
        (gamedata / "config").mkdir(parents=True)
        (gamedata / "config" / "system.ltx").write_text(
            "[root]\n", encoding="cp1251")
        (gamedata / "scripts").mkdir()
        return gamedata

    def test_direct_gamedata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = self._gamedata(root)
            paths = GamePaths.from_value(gamedata)
            self.assertEqual(paths.gamedata, gamedata.resolve())
            self.assertEqual(paths.source, gamedata.resolve())

    def test_workspace_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = self._gamedata(root)
            paths = GamePaths.from_value(root)
            self.assertEqual(paths.gamedata, gamedata.resolve())
            self.assertEqual(paths.source, root.resolve())

    def test_does_not_guess_neighbour_gamedata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._gamedata(root / "nested")
            other = root / "unpack"
            other.mkdir()
            with self.assertRaises(ValueError):
                GamePaths.from_value(other)

    def test_extra_texture_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = self._gamedata(root)
            textures = root / "unpack" / "textures"
            map_file = textures / "ui" / "pda" / "map.dds"
            map_file.parent.mkdir(parents=True)
            map_file.write_bytes(b"")

            paths = GamePaths.from_value(
                gamedata, extra_texture_roots=[textures])
            self.assertEqual(paths.texture_roots[0], textures.resolve())
            self.assertEqual(paths.texture_file("ui/pda/map"), map_file.resolve())

    def test_missing_extra_texture_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = self._gamedata(root)
            with self.assertRaises(ValueError):
                GamePaths.from_value(
                    gamedata, extra_texture_roots=[root / "missing"])


class GraphParsingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        value = os.environ.get("STALKER_GAMEDATA") or os.environ.get("GAMEDATA")
        if not value:
            raise unittest.SkipTest(
                "set STALKER_GAMEDATA to a real game folder to run data tests")
        try:
            cls.paths = GamePaths.from_value(value)
        except ValueError as exc:
            raise unittest.SkipTest(f"gamedata not usable: {exc}")
        cls.graph = read_game_graph(cls.paths.game_graph)

    def test_game_graph_totals(self):
        self.assertEqual(len(self.graph.vertices), 3111)
        self.assertGreater(sum(len(v.edges) for v in self.graph.vertices), 8000)
        self.assertEqual(len(self.graph.levels), 18)

    def test_known_vertices(self):
        start = self.graph.vertices[2832]
        target = self.graph.vertices[2570]
        self.assertEqual(start.level_id, 15)
        self.assertEqual(target.level_id, 13)
        self.assertEqual(target.types, (10, 0, 0, 0))
        self.assertEqual(start.types, (14, 0, 0, 0))

    def test_military_one_way_edge(self):
        self.assertIn(2334, [target for target, _ in self.graph.vertices[2268].edges])
        self.assertIn(2268, [target for target, _ in self.graph.vertices[2334].edges])

    def test_level_10_files(self):
        header = read_level_ai_header(self.paths.level_ai("l09_military"))
        self.assertGreater(header.count, 300000)
        self.assertGreater(header.row_length, 0)
        gct = read_level_gct_header(self.paths.level_gct("l09_military"))
        self.assertEqual(gct.node_count, header.count)

    def test_spawn_names(self):
        header = read_level_ai_header(self.paths.level_ai("l09_military"))
        points = read_spawn_graph_points(
            self.paths.level_spawn("l09_military"), (header.min, header.max)
        )
        self.assertEqual(len(points), 300)
        by_name = {point["name"]: point for point in points}
        self.assertIn("mil_graph_point_0001", by_name)
        self.assertIn("jnm", by_name)
        self.assertIn("mil_graph_point_00e8", by_name)

    def test_spawn_smart_terrains(self):
        spawn = self.paths.level_spawn("l01_escape")
        smart = read_spawn_smart_terrains(spawn)
        respawners = read_spawn_respawners(spawn)
        self.assertEqual(len(smart), 34)
        self.assertEqual(len(respawners), 2)

        blockpost = next(item for item in smart if item["name"] == "esc_blokpost")
        sections, source = read_config_sections(
            self.paths.gamedata, blockpost["include"], blockpost["inline"])
        self.assertTrue(source.endswith("scripts/smart/escape/esc_smart_military_chekpoint.ltx"))
        self.assertEqual(sections["smart_terrain"]["type"], "esc_blokpost")
        self.assertEqual(sections["smart_terrain"]["capacity"], "10")

        soldier = next(item for item in respawners
                       if item["name"] == "esc2_blockpost_soldier_respawn")
        sections, _ = read_config_sections(
            self.paths.gamedata, soldier["include"], soldier["inline"])
        self.assertEqual(sections["respawn"]["max_count"], "10")
        self.assertIn("sim_respawn_soldier_regular", sections["respawn"]["respawn_section"])

    def test_fsgame_paths(self):
        if self.paths.fsgame is None:
            self.skipTest("fsgame.ltx not found")
        self.assertTrue((self.paths.config_dir / "system.ltx").is_file())
        game = GamePaths.from_value(self.paths.game_root or self.paths.gamedata)
        self.assertEqual(game.gamedata, self.paths.gamedata)
        self.assertEqual(game.config_dir, self.paths.config_dir)
        self.assertEqual(game.levels_dir, self.paths.levels_dir)
        self.assertEqual(game.spawns_dir, self.paths.spawns_dir)

    def test_fsgame_custom_roots(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = root / "gamedata"
            gamedata.mkdir()
            (gamedata / "scripts").mkdir()
            (gamedata / "levels").mkdir()
            (gamedata / "my_spawns").mkdir()
            (gamedata / "textures").mkdir()
            (gamedata / "my_spawns" / "all.spawn").write_bytes(b"")
            config = root / "myconfig"
            config.mkdir()
            (config / "system.ltx").write_text("[root]\n", encoding="cp1251")
            (root / "fsgame.ltx").write_text(
                "$game_data$ = false|true|$fs_root$|gamedata\\\n"
                "$game_config$ = true|false|$fs_root$|myconfig\\\n"
                "$game_levels$ = true|false|$game_data$|levels\\\n"
                "$game_spawn$ = true|false|$game_data$|my_spawns\\\n"
                "$game_textures$ = true|false|$game_data$|textures\\\n",
                encoding="cp1251",
            )
            paths = GamePaths.from_value(root)
            self.assertEqual(paths.game_root, root.resolve())
            self.assertEqual(paths.gamedata, gamedata.resolve())
            self.assertEqual(paths.config_dir, config.resolve())
            self.assertEqual(paths.levels_dir, (gamedata / "levels").resolve())
            self.assertEqual(paths.spawns_dir, (gamedata / "my_spawns").resolve())
            self.assertEqual(paths.spawn_file, (gamedata / "my_spawns" / "all.spawn").resolve())

    def test_all_smart_terrains(self):
        from server import ViewerState  # local import: server builds the graph too

        state = ViewerState(self.paths)
        payload = state.smart_terrains()
        self.assertEqual(payload["counts"]["smart_terrains"], 261)
        self.assertEqual(payload["counts"]["respawners"], 97)
        self.assertEqual(payload["counts"]["by_type"]["general_lair"], 189)
        self.assertEqual(payload["counts"]["by_type"]["general_lager"], 62)
        self.assertTrue(all(item["vertex"] is not None
                            for item in payload["smart_terrains"]))
        self.assertTrue(all(item["spawns"] for item in payload["respawners"]))
        spawns = state.spawn_objects()
        self.assertGreater(len(spawns["objects"]), 20000)
        self.assertEqual(spawns["counts"]["smart_terrain"], 261)
        self.assertEqual(spawns["counts"]["respawner"], 97)
        self.assertGreater(spawns["counts"]["stalkers"], 0)
        self.assertGreater(spawns["counts"]["monsters"], 0)
        self.assertGreater(spawns["counts"]["items"], 0)
        self.assertEqual(state._classify_spawn("novice_outfit"), "items")
        self.assertEqual(state._classify_spawn("ammo_9x19_fmj"), "items")
        self.assertEqual(state._classify_spawn("space_restrictor"), "restrictors")
        self.assertEqual(state._classify_spawn("lights_hanging_lamp"), "lights")
        self.assertEqual(state._classify_spawn("zone_flame_small"), "zones")
        self.assertEqual(state._classify_spawn("level_changer"), "transitions")
        config = state.config_text("scripts\\smart\\general_smart_stalker.ltx")
        self.assertEqual(config["name"], "general_smart_stalker.ltx")
        self.assertIn("[smart_terrain]", config["text"])
        prefixed = state.config_text("config/scripts/smart/general_smart_stalker.ltx")
        self.assertEqual(prefixed["name"], "general_smart_stalker.ltx")
        story = state.config_text("game_story_ids.ltx")
        self.assertIn("Номер SID", story["text"])
        with self.assertRaises(ValueError):
            state.config_text("../creatures/actor.ltx")

    def test_all_spawn_objects(self):
        spawn = self.paths.spawn_file
        if spawn is None:
            self.skipTest("global *.spawn not found")
        objects = read_all_spawn(spawn, len(self.graph.vertices))
        self.assertGreater(len(objects), 20000)
        self.assertTrue(all(item.graph_id < len(self.graph.vertices) for item in objects))
        self.assertEqual(sum(1 for item in objects if item.section == "smart_terrain"), 261)
        self.assertEqual(sum(1 for item in objects if item.section == "respawn"), 97)
        first = next(item for item in objects if item.section == "smart_terrain")
        self.assertIn("scripts\\", first.custom)
        stalker = next(item for item in objects if item.section == "stalker")
        self.assertLess(stalker.graph_id, len(self.graph.vertices))

    def test_texture_cache_hash_replacement(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.dds"
            source.write_bytes(b"DDS version one")
            cache = TextureCache(root / "cache")
            first = cache.get("level:test", source,
                              lambda path: b"PNG one", name="level_test")
            self.assertEqual(first, b"PNG one")
            manifest = json.loads((root / "cache" / "manifest.json").read_text(encoding="utf-8"))
            entry = manifest["entries"]["level:test"]
            self.assertEqual(entry["sha256"], sha256_file(source))
            output = root / "cache" / entry["png"]
            self.assertTrue(output.is_file())

            source.write_bytes(b"DDS version two")
            second = cache.get("level:test", source,
                               lambda path: b"PNG two", name="level_test")
            self.assertEqual(second, b"PNG two")
            updated = json.loads((root / "cache" / "manifest.json").read_text(encoding="utf-8"))
            new_entry = updated["entries"]["level:test"]
            self.assertNotEqual(new_entry["png"], entry["png"])
            self.assertFalse(output.exists())
            self.assertTrue((root / "cache" / new_entry["png"]).is_file())

    def test_terrain_presets(self):
        presets = {item["id"]: item for item in read_terrain_presets(self.paths)}
        self.assertIn("flesh_terrain", presets)
        self.assertTrue(presets["flesh_terrain"]["masks"])
        self.assertIn("rat_terrain", presets)
        self.assertTrue(presets["rat_terrain"]["masks"])
        self.assertIn("all-255", presets)

    def test_map_placements(self):
        names = [level.name for level in self.graph.levels.values()]
        maps = read_level_maps(self.paths, names)
        self.assertEqual(maps["global_map"]["bound_rect"], [0.0, 0.0, 1024.0, 2048.0])
        military = maps["levels"]["l09_military"]
        self.assertTrue(military["placed"])
        self.assertEqual(military["global_rect"], [550.0, 900.0, 685.0, 1054.0])
        self.assertTrue(military["texture"].endswith("military"))
        darkvalley = maps["levels"]["l04_darkvalley"]
        if darkvalley["texture_variants"]:
            self.assertGreater(len(darkvalley["texture_variants"]), 1)
        indoor = [item for item in maps["levels"].values() if not item["placed"]]
        self.assertEqual(len(indoor), 3)
        self.assertEqual(
            {item["indoor_parent"] for item in indoor},
            {"l04_darkvalley", "l10_radar", "l14_stancia"},
        )

    def test_level_ltx_map_fallback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gamedata = root / "gamedata"
            configs = gamedata / "configs"
            configs.mkdir(parents=True)
            (gamedata / "scripts").mkdir()
            (configs / "system.ltx").write_text("[root]\n", encoding="cp1251")
            (configs / "game_maps_single.ltx").write_text(
                "[global_map]\n"
                "bound_rect = 0,0,1024,2634\n"
                "texture = ui\\ui_global_map\n"
                "[test_level]\n"
                "global_rect = 10,20,30,40\n",
                encoding="cp1251",
            )
            level_dir = gamedata / "levels" / "test_level"
            level_dir.mkdir(parents=True)
            (level_dir / "level.ltx").write_text(
                "[level_map]\n"
                "bound_rect = -100,-200,300,400\n"
                "texture = map\\test_map\n",
                encoding="cp1251",
            )
            textures = gamedata / "textures" / "map"
            textures.mkdir(parents=True)
            (textures / "test_map.dds").write_bytes(b"")
            paths = GamePaths(gamedata)
            maps = read_level_maps(paths, ["test_level"])
            level = maps["levels"]["test_level"]
            self.assertTrue(level["placed"])
            self.assertEqual(level["bound_rect"], [-100.0, -200.0, 300.0, 400.0])
            self.assertEqual(level["texture"], "map\\test_map")
            self.assertIn("map/test_map", level["texture_variants"])

    def test_dds_textures(self):
        arrows = self.paths.ai_arrows_texture
        if arrows is None:
            self.skipTest("texture dump not found")
        image = decode_dds(arrows)
        self.assertEqual((image.width, image.height, image.fourcc), (256, 256, "DXT1"))
        self.assertTrue(dds_to_png(arrows).startswith(b"\x89PNG\r\n\x1a\n"))
        level = self.paths.texture_file("ui/pda/map/military")
        if level is not None:
            decoded = decode_dds(level)
            self.assertEqual((decoded.width, decoded.height), (1024, 1024))
            self.assertIn(decoded.fourcc, {"DXT3", "DXT5"})


class SimulationParsingTest(unittest.TestCase):
    def _gamedata(self, root: Path) -> Path:
        gamedata = root / "gamedata"
        (gamedata / "scripts").mkdir(parents=True)
        (gamedata / "configs" / "misc").mkdir(parents=True)
        return gamedata

    def test_clear_sky_start_squads_and_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            gamedata = self._gamedata(Path(temporary))
            scripts = gamedata / "scripts"
            (scripts / "sim_board.script").write_text(
                "sim_level_cluster = {\n"
                "  test_level = 2,\n"
                "}\n"
                "sim_fight = {\n"
                "  stalker = \"bandit\",\n"
                "}\n",
                encoding="cp1251",
            )
            (scripts / "sim_faction.script").write_text("", encoding="cp1251")
            misc = gamedata / "configs" / "misc"
            (misc / "squad_descr.ltx").write_text(
                "#include \"squad_descr_test.ltx\"\n", encoding="cp1251")
            (misc / "squad_descr_test.ltx").write_text(
                "[test_squad]\n"
                "faction = stalker\n"
                "npc = a, b\n"
                "target_smart = smart_b\n",
                encoding="cp1251",
            )
            (misc / "faction_test.ltx").write_text(
                "[start_position]\n"
                "test_squad = smart_a, smart_a\n",
                encoding="cp1251",
            )
            paths = GamePaths(gamedata)
            records = [{
                "section": "sim_faction",
                "name": "test_faction",
                "level_name": "test_level",
                "custom": "[faction]\r\n"
                          "name = stalker\r\n"
                          "base_smart = smart_a\r\n"
                          "settings = misc\\faction_test.ltx\r\n",
            }]
            smart_items = [
                {"name": "smart_a", "level_name": "test_level",
                 "targets": ["smart_b"]},
                {"name": "smart_b", "level_name": "test_level", "targets": []},
            ]
            payload = read_simulation(paths, smart_items, records)
            self.assertEqual(payload["mode"], "cs")
            self.assertEqual(payload["level_clusters"], {"test_level": "2"})
            self.assertEqual(payload["faction_fights"], {"stalker": "bandit"})
            self.assertEqual(payload["factions"][0]["start_squads"], 2)
            self.assertEqual(len(payload["start_positions"]["smart_a"]), 2)
            self.assertEqual(payload["links"][0]["target"], "smart_b")
            self.assertFalse(payload["links"][0]["missing"])
            self.assertEqual(payload["squad_templates"][0]["target_smart"], "smart_b")

    def test_call_of_pripyat_start_positions_and_props(self):
        with tempfile.TemporaryDirectory() as temporary:
            gamedata = self._gamedata(Path(temporary))
            scripts = gamedata / "scripts"
            (scripts / "sim_board.script").write_text("", encoding="cp1251")
            (scripts / "simulation_objects.script").write_text("", encoding="cp1251")
            misc = gamedata / "configs" / "misc"
            (misc / "simulation.ltx").write_text(
                "[start_position_zaton]\n"
                "test_squad = zat_a\n"
                "test_squad = zat_a\n",
                encoding="cp1251",
            )
            (misc / "squad_descr.ltx").write_text(
                "[test_squad]:online_offline_group\n"
                "faction = stalker\n"
                "npc_random = a, b\n"
                "npc_in_squad = 2, 3\n",
                encoding="cp1251",
            )
            (misc / "simulation_objects_props.ltx").write_text(
                "[default]\n"
                "base = 0\n"
                "resource = 0\n"
                "[default_base]:default\n"
                "base = 2\n"
                "[zat_a]:default_base\n"
                "sim_avail = true\n",
                encoding="cp1251",
            )
            (misc / "squad_behaviours.ltx").write_text(
                "[default_behaviour]\n"
                "base = 1\n"
                "[stalker]:default_behaviour\n",
                encoding="cp1251",
            )
            paths = GamePaths(gamedata)
            smart_items = [{"name": "zat_a", "level_name": "zaton", "targets": []}]
            payload = read_simulation(paths, smart_items, [])
            self.assertEqual(payload["mode"], "cop")
            self.assertEqual(len(payload["start_positions"]["zat_a"]), 2)
            self.assertEqual(payload["smart_props"]["zat_a"]["base"], 2)
            self.assertEqual(payload["smart_props"]["zat_a"]["sim_avail"], "true")
            self.assertEqual(payload["behaviour_templates"]["stalker"]["base"], 1)
            self.assertEqual(payload["squad_templates"][0]["faction"], "stalker")

    def test_gulag_gamedata_has_no_sim_board(self):
        with tempfile.TemporaryDirectory() as temporary:
            gamedata = self._gamedata(Path(temporary))
            payload = read_simulation(GamePaths(gamedata), [], [])
            self.assertEqual(payload["mode"], "none")


class SpawnCategoriesTest(unittest.TestCase):
    def test_default_coarse_categories(self):
        categories = SpawnCategories()
        self.assertEqual(categories.classify("space_restrictor"), "restrictors")
        self.assertEqual(categories.classify("level_changer"), "transitions")
        self.assertEqual(categories.classify("lights_hanging_lamp"), "lights")
        self.assertEqual(categories.classify("campfire"), "lights")
        self.assertEqual(categories.classify("zone_flame_small"), "zones")
        self.assertEqual(categories.classify("anomal_zone"), "zones")
        self.assertEqual(categories.classify("stalker_monolith"), "stalkers")
        self.assertEqual(categories.classify("m_flesh_e"), "monsters")
        self.assertEqual(categories.classify("novice_outfit"), "items")
        self.assertEqual(categories.classify("wpn_ak74"), "items")

    def test_custom_category_and_fallback(self):
        categories = SpawnCategories({
            "fallback": "other",
            "categories": [
                {"id": "outfits", "label": "костюмы",
                 "sections": ["novice_outfit", "stalker_outfit"]},
                {"id": "other", "label": "прочее"},
            ],
        })
        self.assertEqual(categories.classify("novice_outfit"), "outfits")
        self.assertEqual(categories.classify("stalker_outfit"), "outfits")
        self.assertEqual(categories.classify("wpn_ak74"), "other")

    def test_invalid_json_uses_defaults(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "spawn_categories.json"
            target.write_text("{not json", encoding="utf-8")
            categories = load_spawn_categories(target)
        self.assertTrue(categories.error)
        self.assertEqual(categories.classify("space_restrictor"), "restrictors")


class EmbeddedCrossTableTest(unittest.TestCase):
    """CS/CoP store per-level cross tables inside all.spawn chunk 4."""

    LEVEL_GUID = bytes(range(16))
    GAME_GUID = bytes(range(16, 32))

    def _game_graph_bytes(self, cross_table: bytes | None) -> bytes:
        data = bytearray()
        data += struct.pack("<BHI I", 10, 1, 0, 0)
        data += self.GAME_GUID
        data += struct.pack("<B", 1)
        data += b"test_level\x00"
        data += struct.pack("<fff", 0.0, 0.0, 0.0)
        data += struct.pack("<B", 1)
        data += b"test_section\x00"
        data += self.LEVEL_GUID
        # one CGameGraph::CVertex (42 bytes)
        data += struct.pack("<ffffff", 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        data += struct.pack("<I", 1)
        data += b"\x00\x00\x00\x00"
        data += struct.pack("<II BB", 0, 0, 0, 0)
        if cross_table is not None:
            data += struct.pack("<I", 4 + len(cross_table))
            data += cross_table
        return bytes(data)

    def _cross_table(self, node_count: int = 3) -> bytes:
        data = bytearray()
        data += struct.pack("<III", 10, node_count, 1)
        data += self.LEVEL_GUID
        data += self.GAME_GUID
        for index in range(node_count):
            data += struct.pack("<Hf", index, float(index) * 0.5)
        return bytes(data)

    def test_embedded_cross_table_is_parsed(self):
        table = self._cross_table()
        graph = read_game_graph_bytes(self._game_graph_bytes(table))
        self.assertEqual(len(graph.levels), 1)
        self.assertIn(1, graph.cross_tables)
        self.assertEqual(graph.cross_tables[1], table)
        level = graph.levels[1]
        self.assertEqual(level.guid, self.LEVEL_GUID)

    def test_standalone_graph_has_no_cross_tables(self):
        graph = read_game_graph_bytes(self._game_graph_bytes(None))
        self.assertEqual(graph.cross_tables, {})

    def test_level_gct_synthesis(self):
        table = self._cross_table()
        payload = build_level_gct(table)
        self.assertEqual(len(payload), 60 + 3 * 6)
        self.assertEqual(struct.unpack_from("<II", payload, 0), (0, 44))
        self.assertEqual(payload[8:52], table[:44])
        self.assertEqual(struct.unpack_from("<II", payload, 52), (1, 3 * 6))
        self.assertEqual(payload[60:], table[44:])
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "level.gct"
            target.write_bytes(payload)
            header = read_level_gct_header(target)
        self.assertEqual(header.version, 10)
        self.assertEqual(header.node_count, 3)
        self.assertEqual(header.graph_point_count, 1)
        self.assertEqual(header.level_guid, self.LEVEL_GUID)
        self.assertEqual(header.game_guid, self.GAME_GUID)


if __name__ == "__main__":
    unittest.main()
