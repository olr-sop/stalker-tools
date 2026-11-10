"""Spawn/ltx parsing for OLR smart terrains and respawners.

The viewer needs two things the game graph does not contain:

* smart-terrain positions and their configuration (type/capacity/community);
* respawner positions and their respawn configuration.

Both are stored as ordinary server objects in ``level.spawn``.  A spawn is a
sequence of ``[u32 object_id][u32 size][payload]`` records.  The payload starts
with ``[u16 version][zero-terminated section][zero-terminated name]`` followed
by the object position/direction.  Smart terrains additionally carry custom
data with either a ``#include`` of a config file or an inline ``[smart_terrain]``
section.  This module keeps the parser deliberately small and read-only.
"""
from __future__ import annotations

import math
import re
import struct
from pathlib import Path
from typing import Iterable, Iterator


_SPAWN_POSITION_MARKER = b"\x00\xfe"
_INCLUDE_RE = re.compile(r'#include\s+"([^"]+)"', re.IGNORECASE)
_SECTION_START_RE = re.compile(r"\[([^\]]+)\]")
_INLINE_START_RE = re.compile(r"\[(smart_terrain|gulag1|respawn)\]", re.IGNORECASE)


def _cstring(data: bytes, pos: int) -> tuple[str, int]:
    end = data.find(b"\x00", pos)
    if end < 0:
        return "", len(data)
    return data[pos:end].decode("ascii", "replace"), end + 1


def iter_spawn_objects(spawn_path: str | Path) -> Iterator[dict]:
    """Yield compact records for every object in a level.spawn file."""
    data = Path(spawn_path).read_bytes()
    pos = 0
    while pos + 8 <= len(data):
        object_id, size = struct.unpack_from("<II", data, pos)
        payload_start = pos + 8
        payload_end = payload_start + size
        if size < 3 or payload_end > len(data):
            break
        payload = data[payload_start:payload_end]
        section, name_pos = _cstring(payload, 2)
        name, after_name = _cstring(payload, name_pos)
        marker = payload.find(_SPAWN_POSITION_MARKER, after_name, after_name + 8)
        if marker < 0:
            pos = payload_end
            continue
        pos_offset = marker + len(_SPAWN_POSITION_MARKER)
        if pos_offset + 12 > len(payload):
            pos = payload_end
            continue
        x, y, z = struct.unpack_from("<fff", payload, pos_offset)
        if not all(math.isfinite(value) for value in (x, y, z)):
            pos = payload_end
            continue
        yield {
            "id": int(object_id),
            "section": section,
            "name": name,
            "pos": [round(x, 4), round(y, 4), round(z, 4)],
            "payload": payload,
            "custom_start": pos_offset + 24,
        }
        pos = payload_end


def _custom_text(payload: bytes, start: int) -> str:
    """Return printable custom data after position/direction."""
    if start >= len(payload):
        return ""
    chunk = payload[start:]
    # Custom data is plain text in CP1251.  Drop binary prefix before the
    # first include/section marker so callers only see useful text.
    begin = len(chunk)
    for marker in (b"#include", b"[smart_terrain]", b"[gulag1]", b"[respawn]"):
        found = chunk.lower().find(marker.lower())
        if found >= 0:
            begin = min(begin, found)
    if begin >= len(chunk):
        return ""
    end = chunk.find(b"\x00", begin)
    if end < 0:
        end = len(chunk)
    return chunk[begin:end].decode("cp1251", "replace").strip()


def object_custom_text(item: dict) -> str:
    """Public helper for a record produced by :func:`iter_spawn_objects`."""
    return _custom_text(item.get("payload", b""), int(item.get("custom_start", 0)))


def _bbox_filter(x: float, z: float, bbox, margin: float) -> bool:
    if bbox is None:
        return True
    (min_x, _min_y, min_z), (max_x, _max_y, max_z) = bbox
    return (min_x - margin <= x <= max_x + margin
            and min_z - margin <= z <= max_z + margin)


def read_spawn_smart_terrains(spawn_path: str | Path,
                              bbox=None,
                              margin: float = 2.0) -> list[dict]:
    """Extract smart terrains (name/position/config text) from a spawn."""
    result: list[dict] = []
    for item in iter_spawn_objects(spawn_path):
        if item["section"] != "smart_terrain":
            continue
        x, y, z = item["pos"]
        if not _bbox_filter(x, z, bbox, margin):
            continue
        custom = _custom_text(item["payload"], item["custom_start"])
        includes = _INCLUDE_RE.findall(custom)
        result.append({
            "id": item["id"],
            "name": item["name"],
            "pos": item["pos"],
            "include": includes[0] if includes else "",
            "includes": includes,
            "inline": custom,
        })
    result.sort(key=lambda entry: entry["name"])
    return result


def read_spawn_respawners(spawn_path: str | Path,
                          bbox=None,
                          margin: float = 2.0) -> list[dict]:
    """Extract respawner objects from a spawn."""
    result: list[dict] = []
    for item in iter_spawn_objects(spawn_path):
        if item["section"] != "respawn":
            continue
        x, y, z = item["pos"]
        if not _bbox_filter(x, z, bbox, margin):
            continue
        custom = _custom_text(item["payload"], item["custom_start"])
        includes = _INCLUDE_RE.findall(custom)
        result.append({
            "id": item["id"],
            "name": item["name"],
            "pos": item["pos"],
            "include": includes[0] if includes else "",
            "includes": includes,
            "inline": custom,
        })
    result.sort(key=lambda entry: entry["name"])
    return result


# --------------------------------------------------------------------------- ltx

def _iter_ltx_lines(text: str) -> Iterable[str]:
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("--"):
            continue
        yield line


def parse_ltx_sections(text: str) -> dict[str, dict[str, str]]:
    """Parse a flat LTX text into ``{section: {key: value}}``.

    Smart-terrain and respawn configs are flat; duplicate keys are not needed
    by the viewer, so the last value wins.
    """
    sections: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in _iter_ltx_lines(text):
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip().lower()
            sections.setdefault(current, {})
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        sections[current][key.strip().lower()] = value.strip()
    return sections


def resolve_scripts_include(gamedata: Path, include: str,
                            config_dir: Path | None = None) -> Path | None:
    """Resolve ``scripts\\...`` custom-data includes against ``config``."""
    if not include:
        return None
    relative = include.replace("\\", "/").strip().lstrip("/")
    while relative.lower().startswith(("config/", "configs/")):
        relative = relative.split("/", 1)[1] if "/" in relative else ""
    if not relative.lower().startswith("scripts/"):
        return None
    config_root = (config_dir or (gamedata / "config")).resolve()
    candidate = (config_root / relative).resolve()
    if config_root not in candidate.parents and candidate != config_root:
        return None
    return candidate


def read_config_sections(gamedata: Path, include: str,
                         inline: str = "",
                         config_dir: Path | None = None,
                         fallback_config_dir: Path | None = None
                         ) -> tuple[dict[str, dict[str, str]], str]:
    """Read config sections from an include and then overlay inline spawn data."""
    sections: dict[str, dict[str, str]] = {}
    config_root = (config_dir or (gamedata / "config")).resolve()
    source = resolve_scripts_include(gamedata, include, config_root)
    if (source is None or not source.is_file()) and fallback_config_dir is not None:
        source = resolve_scripts_include(
            gamedata, include, fallback_config_dir.resolve())
    if (source is None or not source.is_file()) and fallback_config_dir is not None:
        # Includes such as misc\... live relative to the config root too.
        relative = include.replace("\\", "/").strip().lstrip("/")
        while relative.lower().startswith(("config/", "configs/")):
            relative = relative.split("/", 1)[1] if "/" in relative else ""
        candidate = (fallback_config_dir / relative).resolve()
        if candidate.is_file():
            source = candidate
    source_name = ""
    if source is not None and source.is_file():
        sections.update(parse_ltx_sections(source.read_text(encoding="cp1251", errors="replace")))
        try:
            source_name = str(source.relative_to(gamedata)).replace("\\", "/")
        except ValueError:
            try:
                source_name = "config/" + str(source.relative_to(config_root)).replace("\\", "/")
            except ValueError:
                source_name = source.name
    if inline:
        # Inline custom data may contain a #include line plus [section] data.
        inline_body = "\n".join(
            line for line in inline.splitlines()
            if not line.strip().lower().startswith("#include")
        )
        for section, values in parse_ltx_sections(inline_body).items():
            sections.setdefault(section, {}).update(values)
    return sections, source_name


def first_section(sections: dict[str, dict[str, str]],
                  names: Iterable[str]) -> dict[str, str]:
    for name in names:
        if name in sections:
            return sections[name]
    return {}


def parse_respawn_sections(value: str) -> list[dict]:
    """Split ``respawn_section`` into ``section/probability`` pairs."""
    tokens = [token for token in re.split(r"[\s,]+", value.strip()) if token]
    result: list[dict] = []
    index = 0
    while index < len(tokens):
        section = tokens[index]
        probability = 1.0
        if index + 1 < len(tokens):
            try:
                probability = float(tokens[index + 1])
                index += 1
            except ValueError:
                pass
        result.append({"section": section, "prob": probability})
        index += 1
    return result


def parse_number(value: str | None, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
