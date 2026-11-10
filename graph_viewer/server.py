"""HTTP server for the X-Ray graph viewer.

The server is intentionally stdlib-only: no Flask, no external dependencies.
It serves the static UI from ``web/`` and a small read-only JSON API.
"""
from __future__ import annotations

import json
import mimetypes
import re
import threading
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from core.dds import dds_to_png, dds_to_png_auto
from core.all_spawn import read_all_spawn, read_all_spawn_chunk
from core.game_graph import (
    GameGraph,
    build_level_gct,
    read_game_graph,
    read_game_graph_bytes,
    read_level_ai_header,
    read_level_gct_header,
    read_spawn_graph_points,
)
from core.game_maps import read_level_maps
from core.paths import TOOL_DIR, GamePaths, WEB_DIR
from core.presets import read_terrain_presets
from core.smart_terrain import (
    first_section,
    iter_spawn_objects,
    object_custom_text,
    parse_number,
    parse_respawn_sections,
    read_config_sections,
    read_spawn_respawners,
    read_spawn_smart_terrains,
)
from core.simulation import read_simulation
from core.texture_cache import TextureCache, sha256_file
from shared.settings import load_settings, save_settings

SETTINGS_PATH = TOOL_DIR / "settings.json"


def _graph_header(path: Path) -> tuple[int, int, int, bytes] | None:
    """Read version, vertex count, level count and GUID without full parsing."""
    try:
        head = path.read_bytes()[:28]
    except OSError:
        return None
    if len(head) < 28:
        return None
    version = head[0]
    vertex_count = int.from_bytes(head[1:3], "little")
    level_count = head[27]
    guid = head[11:27]
    return version, vertex_count, level_count, guid


def _spawn_game_guid(spawn: Path) -> bytes | None:
    """GUID of the game graph the spawn was built against (chunk 0)."""
    try:
        with spawn.open("rb") as handle:
            head = handle.read(8)
            if len(head) < 8:
                return None
            chunk_id = int.from_bytes(head[:4], "little")
            size = int.from_bytes(head[4:8], "little")
            if chunk_id != 0 or size < 36 or size > 4096:
                return None
            data = handle.read(size)
    except OSError:
        return None
    return data[20:36] if len(data) >= 36 else None


def _candidate_gamedatas(paths: GamePaths) -> list[Path]:
    """Nearby gamedata folders that can provide overlay resources."""
    roots: list[Path] = []
    game_root = paths.game_root or paths.gamedata.parent
    for base in (game_root, game_root.parent):
        if base not in roots:
            roots.append(base)
        try:
            children = list(base.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_dir() and child not in roots:
                roots.append(child)
    result: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        candidates = [root / "gamedata"]
        try:
            candidates.extend(
                child for child in root.iterdir()
                if child.is_dir() and child.name.lower().startswith("gamedata")
            )
        except OSError:
            pass
        for candidate in candidates:
            try:
                resolved = candidate.resolve()
            except OSError:
                continue
            if resolved in seen or not candidate.is_dir():
                continue
            seen.add(resolved)
            result.append(resolved)
    return result


def _find_compatible_gamedata(paths: GamePaths,
                              target: bytes | None) -> Path | None:
    """Find the base gamedata whose graph GUID matches *target*."""
    if target is None:
        return None
    current = paths.gamedata.resolve()
    current_levels = 0
    current_levels_dir = paths.gamedata / "levels"
    if current_levels_dir.is_dir():
        try:
            current_levels = sum(
                1 for item in current_levels_dir.iterdir() if item.is_dir())
        except OSError:
            pass
    candidates: list[tuple[int, int, Path]] = []
    for candidate in _candidate_gamedatas(paths):
        if candidate == current:
            continue
        graph = candidate / "game.graph"
        guid = _graph_header(graph)[3] if graph.is_file() else None
        if guid is None:
            spawn_file = candidate / "spawns" / "all.spawn"
            guid = _spawn_game_guid(spawn_file) if spawn_file.is_file() else None
        if guid != target:
            continue
        levels_dir = candidate / "levels"
        level_count = 0
        if levels_dir.is_dir():
            try:
                level_count = sum(1 for item in levels_dir.iterdir() if item.is_dir())
            except OSError:
                pass
        # Never replace a more complete mod gamedata with an overlay/base one.
        if level_count <= current_levels:
            continue
        candidates.append((level_count, 1 if (candidate / "config").is_dir()
                           or (candidate / "configs").is_dir() else 0, candidate))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][2]


def _find_compatible_game_graph(paths: GamePaths, spawn: Path) -> Path | None:
    """Find a nearby game.graph whose GUID matches the spawn header.

    Overlay mods often ship only ``gamedata`` and rely on the base game's
    ``game.graph``.  The GUID in all.spawn chunk 0 identifies the exact graph
    the spawn was built against, so a graph from a sibling game installation
    can be used safely when it matches.
    """
    target = _spawn_game_guid(spawn)
    if target is None:
        return None
    candidates: dict[Path, tuple[int, int, int]] = {}
    for gamedata in _candidate_gamedatas(paths):
        candidate = gamedata / "game.graph"
        if not candidate.is_file():
            continue
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        header = _graph_header(resolved)
        if header is None or header[3] != target:
            continue
        candidates[resolved] = (
            header[1], header[2], resolved.stat().st_size)
    if not candidates:
        return None
    # Prefer the most complete graph (largest vertex/level count).  Base-game
    # copies are identical in practice; a mod-specific smaller graph must not
    # shadow the full one.
    return max(candidates, key=lambda item: candidates[item])


def load_game_graph(paths: GamePaths) -> GameGraph:
    """Load game.graph, or its embedded copy from all.spawn chunk 4."""
    if paths.game_graph.is_file():
        graph = read_game_graph(paths.game_graph)
        header = _graph_header(paths.game_graph)
        if header is not None:
            fallback = _find_compatible_gamedata(paths, header[3])
            if fallback is not None:
                paths.fallback_gamedata = fallback
        return graph
    spawn = paths.spawn_file
    if spawn is not None:
        embedded = read_all_spawn_chunk(spawn, 4)
        if embedded:
            graph = read_game_graph_bytes(embedded, spawn)
            fallback = _find_compatible_gamedata(
                paths, _spawn_game_guid(spawn))
            if fallback is not None:
                paths.fallback_gamedata = fallback
            return graph
        fallback = _find_compatible_game_graph(paths, spawn)
        if fallback is not None:
            fallback_gamedata = fallback.parent
            if (fallback_gamedata / "config").is_dir() or (
                    fallback_gamedata / "configs").is_dir():
                paths.fallback_gamedata = fallback_gamedata
            return read_game_graph(fallback)
    raise FileNotFoundError(
        "game.graph not found and all.spawn has no embedded game graph")




@dataclass
class LevelInfo:
    id: int
    name: str
    section: str
    vertices: int
    ai_nodes: int | None
    gct_nodes: int | None
    has_spawn: bool


class ViewerState:
    def __init__(self, paths: GamePaths, cache_dir: str | Path | None = None):
        self.paths = paths
        default_spawn = paths.spawn_file
        self.active_spawn_name = default_spawn.name if default_spawn is not None else None
        self.graph: GameGraph = load_game_graph(paths)
        self._graph_json: dict | None = None
        self._meta: dict | None = None
        self._presets: list[dict] | None = None
        self._spawn_cache: dict[str, dict] = {}
        self._level_files: dict[str, dict] = {}
        self._maps: dict | None = None
        self._smart_terrains: dict | None = None
        self._simulation: dict | None = None
        self._spawn_objects: dict | None = None
        self._section_paths: dict[str, str] | None = None
        self._textures: dict[tuple[str, str | None, str | None], tuple[str, bytes]] = {}
        self._texture_cache = TextureCache(cache_dir or (TOOL_DIR / "cache" / "textures"))
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ gamedata
    def switch_gamedata(self, value: str) -> dict:
        """Validate and load a game root or gamedata without restarting."""
        paths = GamePaths.from_value(value)
        graph = load_game_graph(paths)
        with self._lock:
            self.paths = paths
            self.graph = graph
            default_spawn = paths.spawn_file
            self.active_spawn_name = default_spawn.name if default_spawn is not None else None
            self._graph_json = None
            self._meta = None
            self._presets = None
            self._spawn_cache.clear()
            self._level_files.clear()
            self._maps = None
            self._smart_terrains = None
            self._simulation = None
            self._spawn_objects = None
            self._section_paths = None
            self._textures.clear()
        return {
            "gamedata": str(paths.gamedata),
            "game_root": str(paths.game_root) if paths.game_root else str(paths.gamedata),
            "fsgame": str(paths.fsgame) if paths.fsgame else None,
            "meta": self.meta(),
        }

    # ------------------------------------------------------------------ levels
    def level_by_name(self, name: str):
        for level in self.graph.levels.values():
            if level.name == name:
                return level
        return None

    def level_files(self, name: str) -> dict:
        if name in self._level_files:
            return self._level_files[name]
        level = self.level_by_name(name)
        if level is None:
            raise KeyError(name)
        ai = self.paths.level_ai(name)
        gct = self.paths.level_gct(name)
        spawn = self.paths.level_spawn(name)
        embedded_gct = self.graph.cross_tables.get(level.id)
        result: dict[str, Any] = {
            "name": name,
            "ai": ai.is_file(),
            "gct": gct.is_file() or embedded_gct is not None,
            "spawn": spawn.is_file(),
            "ai_nodes": None,
            "gct_nodes": None,
            "ai_box": None,
        }
        try:
            if ai.is_file():
                header = read_level_ai_header(ai)
                result["ai_nodes"] = header.count
                result["ai_box"] = {
                    "min": list(header.min),
                    "max": list(header.max),
                    "cell_size": header.cell_size,
                    "size_y": header.size_y,
                    "row_length": header.row_length,
                    "column_length": header.column_length,
                }
        except Exception as exc:  # noqa: BLE001
            result["ai_error"] = str(exc)
        try:
            if gct.is_file():
                result["gct_nodes"] = read_level_gct_header(gct).node_count
            elif embedded_gct is not None:
                result["gct_nodes"] = (len(embedded_gct) - 44) // 6
        except Exception as exc:  # noqa: BLE001
            result["gct_error"] = str(exc)
        self._level_files[name] = result
        return result

    def meta(self) -> dict:
        if self._meta is not None:
            return self._meta
        levels = []
        for level in sorted(self.graph.levels.values(), key=lambda item: item.id):
            files = self.level_files(level.name)
            levels.append({
                "id": level.id,
                "name": level.name,
                "section": level.section,
                "vertices": sum(1 for v in self.graph.vertices if v.level_id == level.id),
                "ai": files["ai"],
                "gct": files["gct"],
                "spawn": files["spawn"],
                "ai_nodes": files["ai_nodes"],
                "gct_nodes": files["gct_nodes"],
                "ai_box": files["ai_box"],
            })
        self._meta = {
            "gamedata": str(self.paths.gamedata),
            "game_root": str(self.paths.game_root) if self.paths.game_root else str(self.paths.gamedata),
            "fsgame": str(self.paths.fsgame) if self.paths.fsgame else None,
            "game_graph": str(self.graph.source),
            "game_graph_embedded": not self.paths.game_graph.is_file(),
            "graph_version": self.graph.version,
            "graph_size": self.graph.size,
            "graph_sha256": self.graph.sha256,
            "vertex_count": len(self.graph.vertices),
            "edge_count": sum(len(v.edges) for v in self.graph.vertices),
            "levels": levels,
            "level_stats": self.graph.level_stats(),
            "level_links": self.graph.level_links(),
            "one_way": len(self.graph.one_way_edges()),
        }
        return self._meta

    def graph_json(self) -> dict:
        if self._graph_json is None:
            self._graph_json = self.graph.to_json()
        return self._graph_json

    def presets(self) -> list[dict]:
        if self._presets is None:
            self._presets = read_terrain_presets(self.paths)
        return self._presets

    def maps(self) -> dict:
        if self._maps is None:
            names = [level.name for level in self.graph.levels.values()]
            self._maps = read_level_maps(self.paths, names)
        return self._maps

    def _nearest_vertex(self, level_id: int, x: float, z: float):
        best = None
        best_distance = float("inf")
        for vertex in self.graph.vertices:
            if vertex.level_id != level_id:
                continue
            dx = vertex.local[0] - x
            dz = vertex.local[2] - z
            distance = dx * dx + dz * dz
            if distance < best_distance:
                best_distance = distance
                best = vertex
        return best, best_distance ** 0.5 if best is not None else None

    def spawns(self) -> dict:
        files = self.paths.spawn_files
        active = self._active_spawn_file()
        return {
            "active": active.name if active is not None else None,
            "spawns": [
                {"name": path.name, "size": path.stat().st_size}
                for path in sorted(files, key=lambda item: item.name.lower())
            ],
        }

    def select_spawn(self, name: str) -> dict:
        files = {path.name: path for path in self.paths.spawn_files}
        if name not in files:
            raise ValueError(f"spawn not found: {name}")
        self.active_spawn_name = name
        self._spawn_cache.clear()
        self._smart_terrains = None
        self._simulation = None
        self._spawn_objects = None
        return self.spawns()

    def config_text(self, relative: str) -> dict:
        """Read a config file referenced by spawn custom data.

        ``cfg = scripts\\...`` is resolved relative to the configured
        ``$game_config$`` folder (fallback ``gamedata/config``); absolute
        paths and ``..`` escapes are rejected.
        """
        cleaned = (relative or "").strip().replace("\\", "/").lstrip("/")
        # Smart-terrain and respawner configs are stored as
        # ``config/scripts/...`` or ``configs/scripts/...``; strip the
        # config prefix so the same API accepts both forms.
        while re.match(r"^(?:gamedata/)?configs?/", cleaned, re.IGNORECASE):
            cleaned = re.sub(r"^(?:gamedata/)?configs?/", "", cleaned,
                             count=1, flags=re.IGNORECASE)
        if not cleaned:
            raise ValueError("path is required")
        target = None
        escaped = False
        for config_dir in self.paths.config_dirs:
            root = config_dir.resolve()
            candidate = (root / cleaned).resolve()
            if not candidate.is_relative_to(root):
                escaped = True
                continue
            if candidate.is_file():
                target = candidate
                break
        if target is None:
            if escaped:
                raise ValueError("config path escapes the config directory")
            raise FileNotFoundError(f"config file not found: {cleaned}")
        data = target.read_bytes()
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = data.decode("utf-16", "replace")
        else:
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("cp1251", "replace")
        truncated = len(text) > 400_000
        if truncated:
            text = text[:400_000]
        return {
            "name": target.name,
            "path": cleaned,
            "text": text,
            "truncated": truncated,
        }

    def _active_spawn_file(self) -> Path | None:
        files = self.paths.spawn_files
        if self.active_spawn_name:
            for path in files:
                if path.name == self.active_spawn_name:
                    return path
        return self.paths.spawn_file

    def _spawn_records(self) -> list[dict]:
        """Return section/name/position records from all.spawn or level.spawn."""
        spawn_file = self._active_spawn_file()
        if spawn_file is not None:
            records = []
            for item in read_all_spawn(spawn_file, len(self.graph.vertices)):
                if item.graph_id >= len(self.graph.vertices):
                    continue
                vertex = self.graph.vertices[item.graph_id]
                level = self.graph.levels.get(vertex.level_id)
                if level is None:
                    continue
                records.append({
                    "id": item.vertex_id,
                    "spawn_id": item.vertex_id,
                    "graph_id": item.graph_id,
                    "section": item.section,
                    "name": item.name,
                    "pos": list(item.pos),
                    "level": level.id,
                    "level_name": level.name,
                    "custom": item.custom,
                    "source": spawn_file.name,
                    "spawn_flags": item.spawn_flags,
                    "state_flags": item.state_flags,
                    "story_id": item.story_id,
                    "spawn_story_id": item.spawn_story_id,
                })
            return records

        records = []
        for level in sorted(self.graph.levels.values(), key=lambda item: item.id):
            spawn = self.paths.level_spawn(level.name)
            if not spawn.is_file():
                continue
            for item in iter_spawn_objects(spawn):
                records.append({
                    "id": item["id"],
                    "spawn_id": None,
                    "graph_id": None,
                    "section": item["section"],
                    "name": item["name"],
                    "pos": item["pos"],
                    "level": level.id,
                    "level_name": level.name,
                    "custom": object_custom_text(item),
                    "source": spawn.name,
                })
        return records

    @staticmethod
    def _custom_include(custom: str) -> str:
        match = re.search(r'#include\s+"([^"]+)"', custom or "", re.IGNORECASE)
        return match.group(1) if match else ""

    @staticmethod
    def _custom_cfg(custom: str) -> str:
        match = re.search(r'(?:^|\r?\n)\s*cfg\s*=\s*([^\r\n;]+)',
                          custom or "", re.IGNORECASE)
        if not match:
            return ""
        value = match.group(1).strip().strip('"').strip("'")
        value = value.replace("\\", "/").lstrip("/")
        while re.match(r"^(?:gamedata/)?configs?/", value, re.IGNORECASE):
            value = re.sub(r"^(?:gamedata/)?configs?/", "", value,
                           count=1, flags=re.IGNORECASE)
        return value

    def _config_for_raw(self, raw: dict) -> tuple[dict, str]:
        custom = raw.get("custom", "")
        include = (raw.get("include") or self._custom_include(custom)
                   or self._custom_cfg(custom))
        inline = raw.get("inline") or custom
        fallback = (self.paths.config_dirs[1]
                    if len(self.paths.config_dirs) > 1 else None)
        return read_config_sections(
            self.paths.gamedata, include, inline, self.paths.config_dir,
            fallback)

    def _make_smart_terrain(self, raw: dict) -> dict:
        sections, source = self._config_for_raw(raw)
        config = first_section(sections, ("smart_terrain", "gulag1"))
        level_id = raw["level"]
        vertex, distance = self._nearest_vertex(level_id, *raw["pos"][0::2])
        communities = [
            value for value in
            (part.strip() for part in config.get("communities", "").split(","))
            if value
        ]
        capacity = parse_number(config.get("capacity"))
        if capacity is None:
            capacity = parse_number(config.get("squad_capacity"))
        if capacity is None:
            capacity = parse_number(config.get("max_population"))
        if capacity is None:
            capacity = parse_number(config.get("max_count"))
        targets = [
            part.strip() for part in config.get("targets", "").split(",")
            if part.strip()
        ]
        sim_keys = (
            "sim_type", "squad_id", "squad_capacity", "respawn_sector",
            "respawn_radius", "important_point", "mutant_lair", "no_mutant",
            "forbidden_point", "def_restr", "att_restr", "safe_restr",
            "spawn_point", "sim_avail", "max_population", "behaviour",
        )
        sim = {
            key: config[key] for key in sim_keys
            if config.get(key) not in (None, "")
        }
        return {
            "id": raw.get("id"),
            "spawn_id": raw.get("spawn_id"),
            "graph_id": raw.get("graph_id"),
            "name": raw["name"],
            "level": level_id,
            "level_name": raw["level_name"],
            "pos": raw["pos"],
            "vertex": vertex.id if vertex is not None else None,
            "distance": round(distance, 3) if distance is not None else None,
            "type": config.get("type") or config.get("sim_type") or "",
            "capacity": capacity,
            "communities": communities,
            "respawn": config.get("respawn", ""),
            "preset": config.get("preset", ""),
            "stay": config.get("stay", ""),
            "groups": config.get("groups", ""),
            "cond": config.get("cond", ""),
            "targets": targets,
            "sim": sim,
            "config": source,
            "include": raw.get("include") or self._custom_include(raw.get("custom", "")),
        }

    def _make_respawner(self, raw: dict) -> dict:
        sections, source = self._config_for_raw(raw)
        config = first_section(sections, ("respawn",))
        spawns = parse_respawn_sections(config.get("respawn_section", ""))
        level_id = raw["level"]
        vertex, distance = self._nearest_vertex(level_id, *raw["pos"][0::2])
        idle = config.get("idle_spawn", "")
        idle_preset = {
            "seldom": 345600,
            "medium": 172800,
            "often": 86400,
        }.get(idle)
        return {
            "id": raw.get("id"),
            "spawn_id": raw.get("spawn_id"),
            "graph_id": raw.get("graph_id"),
            "name": raw["name"],
            "level": level_id,
            "level_name": raw["level_name"],
            "pos": raw["pos"],
            "vertex": vertex.id if vertex is not None else None,
            "distance": round(distance, 3) if distance is not None else None,
            "spawns": spawns,
            "max_count": parse_number(config.get("max_count")),
            "min_count": parse_number(config.get("min_count")),
            "max_spawn": parse_number(config.get("max_spawn")),
            "idle_spawn": idle,
            "idle_seconds": idle_preset,
            "respawn_radius": parse_number(config.get("respawn_radius")),
            "conditions": config.get("conditions", ""),
            "spawn_once": config.get("spawn_once", ""),
            "config": source,
            "include": raw.get("include") or self._custom_include(raw.get("custom", "")),
        }

    def _load_section_paths(self) -> dict[str, str]:
        """Build section -> $spawn path from config LTX files.

        This is intentionally independent of any one mod: configs declare
        their own sections, and the path prefix (``outfit``, ``weapons``,
        ``monsters``, ``zones``, ...) is used for classification instead of
        guessing from the object name.
        """
        if self._section_paths is not None:
            return self._section_paths
        paths: dict[str, str] = {}
        parents: dict[str, str] = {}
        section_re = re.compile(r"^\[([^\]]+)\](?::([^\]]+))?\s*$")
        try:
            for config_dir in self.paths.config_dirs:
                files = config_dir.rglob("*.ltx")
                for ltx in files:
                    try:
                        text = ltx.read_bytes().decode("cp1251", "replace")
                    except OSError:
                        continue
                    current = None
                    for raw_line in text.splitlines():
                        line = raw_line.split(";", 1)[0].strip()
                        if not line:
                            continue
                        match = section_re.match(line)
                        if match:
                            current = match.group(1).strip().lower()
                            parent = (match.group(2) or "").strip().lower()
                            if parent:
                                parents.setdefault(current, parent)
                            continue
                        if current is None or "=" not in line:
                            continue
                        key, value = line.split("=", 1)
                        if key.strip().lower() != "$spawn":
                            continue
                        value = value.strip().strip('"').replace("\\", "/")
                        if value:
                            paths.setdefault(current, value)
        except OSError:
            pass

        def resolve(section: str, seen: set[str]) -> str | None:
            if section in paths:
                return paths[section]
            if section in seen:
                return None
            seen.add(section)
            parent = parents.get(section)
            return resolve(parent, seen) if parent else None

        resolved: dict[str, str] = {}
        for section in set(paths) | set(parents):
            path = resolve(section, set())
            if path:
                resolved[section] = path
        self._section_paths = resolved
        return resolved

    @staticmethod
    def _category_from_path(path: str) -> str:
        path = (path or "").lower().replace("\\", "/")
        parts = [part for part in path.split("/") if part]
        first = parts[0] if parts else ""
        if "ammo" in parts:
            return "ammo"
        if first in ("outfit", "outfits"):
            return "outfit"
        if first in ("weapon", "weapons"):
            return "weapon"
        if first in ("monster", "monsters", "creatures"):
            return "monster"
        if first in ("stalker", "stalkers", "respawn"):
            return "stalker"
        if first in ("zone", "zones", "anomaly", "anomalies"):
            return "zone"
        if first in ("physics", "physic", "props"):
            return "prop"
        if first == "lights":
            return "light"
        if first in ("vehicle", "vehicles"):
            return "vehicle"
        if first in ("artefact", "artefacts", "artifact", "artifacts"):
            return "artifact"
        if first in ("items", "item", "misc", "quest"):
            return "item"
        return "other"

    def _classify_spawn(self, section: str) -> str:
        section = (section or "").lower()
        if section == "graph_point":
            return "graph_point"
        if section == "smart_terrain":
            return "smart_terrain"
        if section == "respawn":
            return "respawner"
        if section == "level_changer":
            return "transition"
        if section == "space_restrictor":
            return "restrictor"

        path = self._load_section_paths().get(section)
        if path:
            category = self._category_from_path(path)
            if category != "other":
                return category

        # Fallbacks for sections that have no $spawn in the scanned configs.
        if section.startswith("lights_"):
            return "light"
        if section.startswith("veh_"):
            return "vehicle"
        if (section.startswith("stalker") or section.startswith("staler")
                or "trader" in section):
            return "stalker"
        if (section.startswith("m_")
                or section.startswith("zombie")
                or section.startswith("dog_")
                or section.startswith("flesh_")
                or section.startswith("boar_")
                or section.startswith("bloodsucker")
                or section.startswith("pseudodog")
                or section.startswith("controller")
                or section.startswith("burer")
                or section.startswith("chimera")
                or section.startswith("karlik")
                or section.startswith("poltergeist")
                or section.startswith("giant")
                or section.startswith("fracture")
                or section.startswith("rat")
                or section.startswith("mimicry")
                or section.startswith("corpus")
                or section.startswith("korpus")
                or section.startswith("crow")):
            return "monster"
        if "outfit" in section:
            return "outfit"
        if section.startswith("wpn_"):
            return "weapon"
        if section.startswith("ammo_"):
            return "ammo"
        if section.startswith("af_"):
            return "artifact"
        if section.startswith("zone_") or section.startswith("anomaly"):
            return "zone"
        if section.startswith(("grenade_", "item_", "quest_", "document")):
            return "item"
        if section in ("medkit", "bandage", "bread", "vodka", "conserva",
                       "kolbasa", "water", "antirad", "energy_drink"):
            return "item"
        if section in ("physic_object", "breakable_object",
                       "physic_destroyable_object", "climable_object",
                       "treasure_place_obj"):
            return "prop"
        return "other"

    def spawn_objects(self) -> dict:
        """Return all spawn objects, grouped for map layer toggles."""
        if self._spawn_objects is not None:
            return self._spawn_objects
        records = self._spawn_records()
        counts: dict[str, int] = {}
        objects = []
        for raw in records:
            category = self._classify_spawn(raw["section"])
            counts[category] = counts.get(category, 0) + 1
            objects.append({
                "id": raw.get("id"),
                "spawn_id": raw.get("spawn_id"),
                "graph_id": raw.get("graph_id"),
                "section": raw["section"],
                "name": raw["name"],
                "level": raw["level"],
                "level_name": raw["level_name"],
                "pos": raw["pos"],
                "category": category,
                "custom": raw.get("custom", ""),
                "spawn_flags": raw.get("spawn_flags"),
                "state_flags": raw.get("state_flags"),
                "story_id": raw.get("story_id"),
                "spawn_story_id": raw.get("spawn_story_id"),
            })
        source = self._active_spawn_file()
        payload = {
            "source": str(source) if source is not None else "level.spawn",
            "source_name": source.name if source is not None else "level.spawn",
            "counts": counts,
            "objects": objects,
        }
        self._spawn_objects = payload
        return payload

    def smart_terrains(self) -> dict:
        """Return smart terrains and respawners parsed from all spawns."""
        if self._smart_terrains is not None:
            return self._smart_terrains

        levels = sorted(self.graph.levels.values(), key=lambda item: item.id)
        st_items: list[dict] = []
        respawner_items: list[dict] = []

        if self._active_spawn_file() is not None:
            for raw in self._spawn_records():
                if raw["section"] == "smart_terrain":
                    st_items.append(self._make_smart_terrain(raw))
                elif raw["section"] == "respawn":
                    respawner_items.append(self._make_respawner(raw))
        else:
            for level in levels:
                spawn = self.paths.level_spawn(level.name)
                if not spawn.is_file():
                    continue
                for raw in read_spawn_smart_terrains(spawn):
                    raw["level"] = level.id
                    raw["level_name"] = level.name
                    st_items.append(self._make_smart_terrain(raw))
                for raw in read_spawn_respawners(spawn):
                    raw["level"] = level.id
                    raw["level_name"] = level.name
                    respawner_items.append(self._make_respawner(raw))

        # Smart terrains can reference a respawner by name (for artifact boxes,
        # inventory respawns and similar setups).
        respawner_by_name = {item["name"]: item for item in respawner_items}
        for item in st_items:
            linked = respawner_by_name.get(item["respawn"])
            item["respawn_config"] = linked["config"] if linked else ""

        counts: dict[str, int] = {}
        for item in st_items:
            key = item["type"] or "unknown"
            counts[key] = counts.get(key, 0) + 1

        payload = {
            "smart_terrains": st_items,
            "respawners": respawner_items,
            "counts": {
                "smart_terrains": len(st_items),
                "respawners": len(respawner_items),
                "by_type": counts,
            },
        }
        self._smart_terrains = payload
        return payload

    def simulation(self) -> dict:
        """Return CS/CoP sim-board settlement data (empty for OLR/SoC)."""
        if self._simulation is not None:
            return self._simulation
        records = self._spawn_records() if self._active_spawn_file() is not None else []
        payload = read_simulation(
            self.paths, self.smart_terrains()["smart_terrains"], records)
        self._simulation = payload
        return payload

    def texture(self, kind: str, level_name: str | None = None,
                variant: str | None = None) -> bytes:
        key = (kind, level_name, variant)
        if kind == "global_map":
            global_map = self.maps().get("global_map") or {}
            relative = global_map.get("texture") or "ui/pda/map"
            path = self.paths.texture_file(relative)
            if path is None:
                raise FileNotFoundError("global map texture not found")
            converter = lambda source: dds_to_png_auto(source, max_side=2048)  # noqa: E731
            cache_name = "global_map"
        elif kind == "ai_arrows":
            path = self.paths.ai_arrows_texture
            if path is None:
                raise FileNotFoundError("AI arrows texture not found")
            converter = lambda source: dds_to_png(source)  # noqa: E731
            cache_name = "ai_arrows"
        elif kind == "level":
            if not level_name:
                raise ValueError("level name is required")
            placement = self.maps().get("levels", {}).get(level_name, {})
            variants = placement.get("texture_variants") or []
            relative = variant or placement.get("texture") or placement.get("texture_mini")
            if variant and variant not in variants:
                raise ValueError(f"unknown texture variant for {level_name}: {variant}")
            path = self.paths.texture_file(relative)
            if path is None:
                raise FileNotFoundError(f"level texture not found for {level_name}")
            converter = lambda source: dds_to_png_auto(source, max_side=1024)  # noqa: E731
            suffix = re.sub(r"[^A-Za-z0-9_.-]+", "_", variant) if variant else "base"
            cache_name = f"level_{level_name}_{suffix}"
        else:
            raise KeyError(kind)

        digest = sha256_file(path)
        cached = self._textures.get(key)
        if cached is not None and cached[0] == digest:
            return cached[1]

        cache_key = (
            f"{self.paths.gamedata.resolve()}::{kind}::{level_name or ''}::"
            f"{variant or ''}"
        )
        data = self._texture_cache.get(
            cache_key, path, converter, digest=digest, name=cache_name)
        self._textures[key] = (digest, data)
        return data

    # ------------------------------------------------------------------ spawn
    def spawn_points(self, name: str) -> dict:
        if name in self._spawn_cache:
            return self._spawn_cache[name]
        level = self.level_by_name(name)
        if level is None:
            raise KeyError(name)
        spawn = self.paths.level_spawn(name)
        if not spawn.is_file():
            result = {"level": name, "points": [], "error": "level.spawn not found"}
            self._spawn_cache[name] = result
            return result
        bbox = None
        ai = self.paths.level_ai(name)
        if ai.is_file():
            try:
                header = read_level_ai_header(ai)
                bbox = (header.min, header.max)
            except Exception:  # noqa: BLE001
                bbox = None
        raw_points = read_spawn_graph_points(spawn, bbox)
        vertices = [vertex for vertex in self.graph.vertices if vertex.level_id == level.id]
        points = []
        for item in raw_points:
            x, y, z = item["pos"]
            best = None
            best_distance = 1.0e9
            for vertex in vertices:
                vx, vy, vz = vertex.local
                distance = (vx - x) ** 2 + (vz - z) ** 2
                if distance < best_distance:
                    best_distance = distance
                    best = vertex
            entry = {
                "name": item["name"],
                "pos": item["pos"],
                "vertex": best.id if best is not None and best_distance <= 25.0 else None,
                "distance": round(best_distance ** 0.5, 3) if best is not None else None,
            }
            points.append(entry)
        result = {"level": name, "points": points}
        self._spawn_cache[name] = result
        return result

    # ------------------------------------------------------------------ raw files
    def level_file(self, name: str, kind: str) -> Path:
        if self.level_by_name(name) is None:
            raise KeyError(name)
        mapping = {
            "ai": self.paths.level_ai(name),
            "gct": self.paths.level_gct(name),
            "spawn": self.paths.level_spawn(name),
        }
        if kind not in mapping:
            raise KeyError(kind)
        path = mapping[kind]
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    def level_gct_bytes(self, name: str) -> bytes:
        """Return level.gct from disk or synthesize it from embedded graph data."""
        level = self.level_by_name(name)
        if level is None:
            raise KeyError(name)
        path = self.paths.level_gct(name)
        if path.is_file():
            return path.read_bytes()
        block = self.graph.cross_tables.get(level.id)
        if block is None:
            raise FileNotFoundError(path)
        return build_level_gct(block)


class ViewerHandler(BaseHTTPRequestHandler):
    server_version = "GraphViewer/1.0"
    state: ViewerState

    def log_message(self, fmt: str, *args) -> None:  # noqa: D401
        # Keep the console readable; uncomment for debugging.
        return

    # ------------------------------------------------------------------ helpers
    def _send(self, status: int, data: bytes, content_type: str,
              cache: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json({"error": message}, status)

    def _file(self, path: Path, content_type: str | None = None) -> None:
        try:
            data = path.read_bytes()
        except OSError as exc:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))
            return
        if content_type is None:
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._send(HTTPStatus.OK, data, content_type)

    # ------------------------------------------------------------------ routing
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if path == "/" or path == "/index.html":
                self._file(WEB_DIR / "index.html", "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                relative = path[len("/static/"):]
                target = (WEB_DIR / relative).resolve()
                if not target.is_relative_to(WEB_DIR.resolve()) or not target.is_file():
                    self._error(HTTPStatus.NOT_FOUND, "not found")
                    return
                self._file(target)
                return
            if path == "/favicon.ico":
                self._send(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
                return
            if path == "/api/meta":
                self._json(self.state.meta())
                return
            if path == "/api/game_graph":
                self._json(self.state.graph_json())
                return
            if path == "/api/presets":
                self._json({"presets": self.state.presets()})
                return
            if path == "/api/maps":
                self._json(self.state.maps())
                return
            if path == "/api/spawns":
                self._json(self.state.spawns())
                return
            if path == "/api/config_text":
                query = parse_qs(parsed.query)
                relative = (query.get("path") or [""])[0]
                self._json(self.state.config_text(relative))
                return
            if path == "/api/gamedata":
                paths = self.state.paths
                self._json({
                    "gamedata": str(paths.gamedata),
                    "game_root": str(paths.game_root) if paths.game_root else str(paths.gamedata),
                    "fsgame": str(paths.fsgame) if paths.fsgame else None,
                })
                return
            if path == "/api/smart_terrains":
                self._json(self.state.smart_terrains())
                return
            if path == "/api/simulation":
                self._json(self.state.simulation())
                return
            if path == "/api/spawn_objects":
                self._json(self.state.spawn_objects())
                return
            if path == "/api/textures/global_map":
                self._send(HTTPStatus.OK, self.state.texture("global_map"),
                           "image/png", "no-cache")
                return
            if path == "/api/textures/ai_arrows":
                self._send(HTTPStatus.OK, self.state.texture("ai_arrows"),
                           "image/png", "no-cache")
                return
            if path.startswith("/api/textures/level/"):
                name = path[len("/api/textures/level/"):]
                query = parse_qs(parsed.query)
                variant = (query.get("variant") or [None])[0]
                self._send(HTTPStatus.OK, self.state.texture("level", name, variant),
                           "image/png", "no-cache")
                return
            if path.startswith("/api/spawn/"):
                name = path[len("/api/spawn/"):]
                self._json(self.state.spawn_points(name))
                return
            if path.startswith("/api/level/"):
                rest = path[len("/api/level/"):].split("/")
                if len(rest) != 2:
                    self._error(HTTPStatus.BAD_REQUEST, "bad level path")
                    return
                name, kind = rest
                if kind == "gct":
                    self._send(HTTPStatus.OK, self.state.level_gct_bytes(name),
                               "application/octet-stream")
                    return
                target = self.state.level_file(name, kind)
                self._file(target, "application/octet-stream")
                return
            self._error(HTTPStatus.NOT_FOUND, "not found")
        except KeyError as exc:
            self._error(HTTPStatus.NOT_FOUND, f"not found: {exc}")
        except FileNotFoundError as exc:
            self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:  # noqa: BLE001
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(exc).__name__}: {exc}")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path not in ("/api/gamedata", "/api/spawns"):
            self._error(HTTPStatus.NOT_FOUND, "not found")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8") or "{}")
            if path == "/api/spawns":
                name = payload.get("name") if isinstance(payload, dict) else None
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("name is required")
                result = self.state.select_spawn(name.strip())
                self._json(result)
                return
            value = payload.get("path") if isinstance(payload, dict) else None
            if not isinstance(value, str) or not value.strip():
                raise ValueError("path is required")
            result = self.state.switch_gamedata(value.strip())
            settings = load_settings(SETTINGS_PATH)
            settings["gamedata"] = result.get("game_root") or result["gamedata"]
            result["saved"] = save_settings(SETTINGS_PATH, settings)
            self._json(result)
        except (ValueError, FileNotFoundError) as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except Exception as exc:  # noqa: BLE001
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(exc).__name__}: {exc}")


def build_server(paths: GamePaths, host: str, port: int) -> ThreadingHTTPServer:
    state = ViewerState(paths)
    handler = type("BoundViewerHandler", (ViewerHandler,), {"state": state})
    server = ThreadingHTTPServer((host, port), handler)
    return server
