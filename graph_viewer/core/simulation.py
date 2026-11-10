"""Settlement layers of the original trilogy (CS/CoP sim boards).

OLR and SoC settle the world through gulags.  Clear Sky and Call of Pripyat
use a different simulation layer:

* CS: ``sim_board.script`` + ``sim_faction.script``.  Every faction owns
  smart terrains, squads travel along the ``targets`` graph declared in the
  smart-terrain custom data, and ``faction_*.ltx`` files contain the starting
  squad layout.
* CoP: ``sim_board.script`` + ``simulation_objects.script``.  Smart terrains
  and squads register in a common registry, their priorities come from
  ``simulation_objects_props.ltx`` and ``squad_behaviours.ltx``, and
  ``simulation.ltx`` contains the starting layout.

The viewer is static: it cannot show runtime owners or squad movement, but it
can show the declared targets, starting squads and priority weights.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .smart_terrain import parse_ltx_sections

_INCLUDE_RE = re.compile(r'^\s*#include\s+"([^"]+)"', re.IGNORECASE)
_HEADER_RE = re.compile(r"^\[([^\]]+)\](?:\s*:\s*([^\]]+))?\s*$")
_NAME_SPLIT_RE = re.compile(r"[\s,]+")
_BEHAVIOUR_KEYS = ("base", "resource", "surge", "lair", "territory",
                   "actor", "squad")


def _read_text(path: Path) -> str:
    return path.read_bytes().decode("cp1251", "replace")


def _clean_value(value: str) -> str:
    value = value.split(";", 1)[0].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value


def _split_names(value: str) -> list[str]:
    return [item for item in _NAME_SPLIT_RE.split(_clean_value(value)) if item]


def _config_roots(paths) -> list[Path]:
    roots = list(getattr(paths, "config_dirs", []) or [])
    if not roots:
        roots = [paths.config_dir]
    return roots


def _script_dirs(paths) -> list[Path]:
    roots = [paths.gamedata / "scripts"]
    fallback = getattr(paths, "fallback_gamedata", None)
    if fallback is not None:
        roots.append(fallback / "scripts")
    return roots


def _find_script(paths, name: str) -> Path | None:
    for root in _script_dirs(paths):
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def _find_config(paths, relative: str) -> Path | None:
    for root in _config_roots(paths):
        candidate = root / relative
        if candidate.is_file():
            return candidate
    return None


def _load_config(paths, relative: str) -> dict[str, Any]:
    path = _find_config(paths, relative)
    if path is None:
        return {"sections": {}, "sources": []}
    return _load_ltx(path, path.parent.parent)


def _resolve_config(paths, relative: str) -> Path | None:
    for root in _config_roots(paths):
        candidate = _resolve_config_in(root, relative)
        if candidate is not None:
            return candidate
    return None


def _resolve_config_in(config_dir: Path, relative: str) -> Path | None:
    relative = relative.replace("\\", "/").strip().lstrip("/")
    if not relative:
        return None
    if relative.lower().startswith(("config/", "configs/")):
        relative = relative.split("/", 1)[1]
    candidates = [config_dir / relative]
    if not relative.lower().startswith("misc/"):
        candidates.append(config_dir / "misc" / relative)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _load_ltx(path: Path, config_dir: Path,
              seen: set[Path] | None = None) -> dict[str, Any]:
    """Load an LTX file and its ``#include`` chain.

    Sections keep their declaration order and every ``key = value`` line, so
    duplicate keys in ``start_position_*`` sections are preserved.
    """
    seen = seen or set()
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    if resolved in seen or not path.is_file():
        return {"sections": {}, "sources": []}
    seen.add(resolved)
    sections: dict[str, Any] = {}
    sources: list[str] = [str(path)]
    current: str | None = None
    for raw_line in _read_text(path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";") or line.startswith("--"):
            continue
        include = _INCLUDE_RE.match(line)
        if include:
            relative = include.group(1).replace("\\", "/")
            candidates = [path.parent / relative, config_dir / relative]
            target = next((item for item in candidates if item.is_file()), None)
            if target is not None:
                child = _load_ltx(target, config_dir, seen)
                for name, entry in child["sections"].items():
                    if name in sections:
                        sections[name]["values"].update(entry["values"])
                        sections[name]["lines"].extend(entry["lines"])
                        if entry.get("parent"):
                            sections[name]["parent"] = entry["parent"]
                    else:
                        sections[name] = entry
                sources.extend(child["sources"])
            continue
        header = _HEADER_RE.match(line)
        if header:
            current = header.group(1).strip().lower()
            parent = (header.group(2) or "").strip().lower() or None
            entry = sections.setdefault(
                current, {"parent": None, "values": {}, "lines": []})
            entry["parent"] = parent or entry.get("parent")
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = _clean_value(value)
        sections[current]["values"][key] = value
        sections[current]["lines"].append((key, value))
    return {"sections": sections, "sources": sources}


def _resolve_section(sections: dict[str, Any], name: str,
                     cache: dict[str, dict[str, str]] | None = None,
                     stack: set[str] | None = None) -> dict[str, str]:
    cache = cache if cache is not None else {}
    if name in cache:
        return cache[name]
    stack = stack or set()
    entry = sections.get(name)
    if entry is None or name in stack:
        return {}
    stack.add(name)
    values: dict[str, str] = {}
    parent = entry.get("parent")
    if parent and parent in sections:
        values.update(_resolve_section(sections, parent, cache, stack))
    values.update(entry.get("values", {}))
    stack.discard(name)
    cache[name] = values
    return values


def _resolve_all(sections: dict[str, Any]) -> dict[str, dict[str, str]]:
    cache: dict[str, dict[str, str]] = {}
    return {
        name: _resolve_section(sections, name, cache)
        for name in sections
    }


def _lua_map(text: str, table_name: str) -> dict[str, str]:
    """Read a flat Lua table such as ``sim_level_cluster = {marsh = 1}``."""
    match = re.search(rf"\b{re.escape(table_name)}\s*=\s*\{{", text)
    if not match:
        return {}
    start = match.end() - 1
    depth = 0
    body = ""
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                body = text[start + 1:index]
                break
    result: dict[str, str] = {}
    for raw_line in body.splitlines():
        code = raw_line.split("--", 1)[0].strip()
        if not code or "=" not in code:
            continue
        key, value = code.split("=", 1)
        key = key.strip().strip("[]").strip()
        value = value.strip().rstrip(",").strip()
        if not key or not value or value.startswith("{"):
            continue
        result[key] = _clean_value(value)
    return result


def _number(value: str | None) -> float | int | str | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() else number


def _smart_props(values: dict[str, str]) -> dict[str, Any]:
    props: dict[str, Any] = {}
    for key in _BEHAVIOUR_KEYS:
        if key in values:
            props[key] = _number(values[key])
    if values.get("sim_avail"):
        props["sim_avail"] = values["sim_avail"]
    return props


def _squad_template(name: str, values: dict[str, str]) -> dict[str, Any]:
    npc = _split_names(values.get("npc", ""))
    npc_random = _split_names(values.get("npc_random", ""))
    return {
        "name": name,
        "faction": values.get("faction", ""),
        "behaviour": values.get("behaviour", ""),
        "target_smart": values.get("target_smart", ""),
        "spawn_point": values.get("spawn_point", ""),
        "active_task": values.get("active_task", ""),
        "relationship": values.get("relationship", ""),
        "sympathy": values.get("sympathy", ""),
        "npc": npc,
        "npc_random": npc_random,
        "npc_in_squad": values.get("npc_in_squad", ""),
    }


def _has_squad_data(values: dict[str, str]) -> bool:
    return any(key in values for key in (
        "faction", "npc", "npc_random", "target_smart", "behaviour",
        "spawn_point", "active_task"))


def _read_cs(paths, smart_items: list[dict],
             spawn_records: list[dict]) -> dict[str, Any]:
    board_path = _find_script(paths, "sim_board.script")
    board_text = _read_text(board_path) if board_path is not None else ""
    level_clusters = _lua_map(board_text, "sim_level_cluster")
    faction_fights = _lua_map(board_text, "sim_fight")
    squad_by_level = _lua_map(board_text, "squad_by_level")

    squad_file = _find_config(paths, "misc/squad_descr.ltx")
    config_root = squad_file.parent.parent if squad_file else paths.config_dir
    loaded = _load_ltx(squad_file, config_root) if squad_file else {
        "sections": {}, "sources": []}
    resolved = _resolve_all(loaded["sections"])
    squad_templates = [
        _squad_template(name, values)
        for name, values in resolved.items() if _has_squad_data(values)
    ]
    squad_templates.sort(key=lambda item: item["name"])
    templates_by_name = {item["name"]: item for item in squad_templates}
    sources = list(loaded["sources"])

    smart_names = {item["name"] for item in smart_items}
    start_positions: dict[str, list[dict]] = {}
    factions: list[dict] = []
    for record in spawn_records:
        if record.get("section") != "sim_faction":
            continue
        custom = parse_ltx_sections(record.get("custom", ""))
        faction = custom.get("faction", {})
        settings = faction.get("settings", "")
        settings_path = _resolve_config(paths, settings)
        starts: list[dict] = []
        if settings_path is not None:
            settings_loaded = _load_ltx(settings_path, settings_path.parent.parent)
            sources.extend(settings_loaded["sources"])
            start_section = settings_loaded["sections"].get("start_position", {})
            for squad_name, value in start_section.get("lines", []):
                template = templates_by_name.get(squad_name, {})
                for smart_name in _split_names(value):
                    entry = {
                        "squad": squad_name,
                        "faction": faction.get("name", ""),
                        "behaviour": template.get("behaviour", ""),
                        "target_smart": template.get("target_smart", ""),
                        "known_smart": smart_name in smart_names,
                    }
                    start_positions.setdefault(smart_name, []).append(entry)
                    starts.append(entry)
        factions.append({
            "name": faction.get("name", record.get("name", "")),
            "base_smart": faction.get("base_smart", ""),
            "settings": settings,
            "level": record.get("level_name", ""),
            "start_squads": len(starts),
        })
    factions.sort(key=lambda item: item["name"])
    start_positions = {
        name: items for name, items in start_positions.items()
        if name in smart_names
    }

    links: list[dict] = []
    for item in smart_items:
        for target in item.get("targets") or []:
            links.append({
                "source": item["name"],
                "target": target,
                "level": item["level_name"],
                "missing": target not in smart_names,
            })

    return {
        "mode": "cs",
        "engine": "Clear Sky",
        "level_clusters": level_clusters,
        "squad_by_level": squad_by_level,
        "faction_fights": faction_fights,
        "factions": factions,
        "squad_templates": squad_templates,
        "start_positions": start_positions,
        "links": links,
        "smart_props": {},
        "behaviour_templates": {},
        "sources": sorted(set(sources)),
    }


def _read_cop(paths, smart_items: list[dict]) -> dict[str, Any]:
    simulation = _load_config(paths, "misc/simulation.ltx")
    props_loaded = _load_config(paths, "misc/simulation_objects_props.ltx")
    behaviour_loaded = _load_config(paths, "misc/squad_behaviours.ltx")
    squad_loaded = _load_config(paths, "misc/squad_descr.ltx")
    sources = sorted(set(
        simulation["sources"] + props_loaded["sources"]
        + behaviour_loaded["sources"] + squad_loaded["sources"]))

    resolved_squads = _resolve_all(squad_loaded["sections"])
    squad_templates = [
        _squad_template(name, values)
        for name, values in resolved_squads.items() if _has_squad_data(values)
    ]
    squad_templates.sort(key=lambda item: item["name"])
    templates_by_name = {item["name"]: item for item in squad_templates}

    start_positions: dict[str, list[dict]] = {}
    smart_names = {item["name"] for item in smart_items}
    for section_name, section in simulation["sections"].items():
        if not section_name.startswith("start_position_"):
            continue
        level = section_name[len("start_position_"):]
        for squad_name, value in section.get("lines", []):
            template = templates_by_name.get(squad_name, {})
            for smart_name in _split_names(value):
                start_positions.setdefault(smart_name, []).append({
                    "squad": squad_name,
                    "faction": template.get("faction", ""),
                    "behaviour": template.get("behaviour", ""),
                    "target_smart": template.get("target_smart", ""),
                    "level": level,
                    "known_smart": smart_name in smart_names,
                })
    start_positions = {
        name: items for name, items in start_positions.items()
        if name in smart_names
    }

    props_resolved = _resolve_all(props_loaded["sections"])
    smart_names_lower = {item.lower() for item in smart_names}
    smart_props = {
        name: _smart_props(values)
        for name, values in props_resolved.items()
        if name in smart_names_lower
    }
    behaviour_resolved = _resolve_all(behaviour_loaded["sections"])
    behaviour_templates = {
        name: _smart_props(values)
        for name, values in behaviour_resolved.items()
    }

    return {
        "mode": "cop",
        "engine": "Call of Pripyat",
        "level_clusters": {},
        "squad_by_level": {},
        "faction_fights": {},
        "factions": [],
        "squad_templates": squad_templates,
        "start_positions": start_positions,
        "links": [],
        "smart_props": smart_props,
        "behaviour_templates": behaviour_templates,
        "sources": sources,
    }


def read_simulation(paths, smart_items: list[dict],
                    spawn_records: list[dict]) -> dict[str, Any]:
    """Return the settlement layer for the active gamedata."""
    if _find_script(paths, "sim_board.script") is None:
        return {
            "mode": "none",
            "engine": "",
            "level_clusters": {},
            "squad_by_level": {},
            "faction_fights": {},
            "factions": [],
            "squad_templates": [],
            "start_positions": {},
            "links": [],
            "smart_props": {},
            "behaviour_templates": {},
            "sources": [],
        }
    if _find_script(paths, "simulation_objects.script") is not None:
        return _read_cop(paths, smart_items)
    if _find_script(paths, "sim_faction.script") is not None:
        return _read_cs(paths, smart_items, spawn_records)
    return {
        "mode": "unknown",
        "engine": "",
        "level_clusters": {},
        "squad_by_level": {},
        "faction_fights": {},
        "factions": [],
        "squad_templates": [],
        "start_positions": {},
        "links": [],
        "smart_props": {},
        "behaviour_templates": {},
        "sources": [],
    }
