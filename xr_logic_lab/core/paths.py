"""Patrol-path validation helpers.

XR Logic does not store AI paths in LTX; they live in the level/all.spawn
data.  This module can read path names directly from the global spawn file
(chunk 3 is the patrol-path storage) or from an externally produced JSON
list, for example a graph_viewer export.
"""

from __future__ import annotations

import json
import re
import struct
from functools import lru_cache
from pathlib import Path

PATH_FIELDS = {
    "path_walk",
    "path_look",
    "path_main",
    "path_home",
    "path_rest",
    "path_jump",
    "path_move",
    "path_fire",
    "path",
    "point",
    "look",
    "center_point",
}
PATH_RE = re.compile(r"^(path|point|look)\d+$")


def is_path_field(name: str) -> bool:
    return name.lower() in PATH_FIELDS or bool(PATH_RE.match(name.lower()))


def load_paths(path: Path) -> set[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("paths") or data.get("names") or []
    if not isinstance(data, list):
        raise ValueError("paths JSON must be a list or {'paths': [...]}")
    return {str(x).strip().lower() for x in data if str(x).strip()}


def _chunks(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        chunk_id, size = struct.unpack_from("<II", data, pos)
        data_start = pos + 8
        data_end = data_start + size
        if data_end > end:
            return
        yield chunk_id, data_start, data_end
        pos = data_end


def _cstring(data: bytes, start: int, end: int) -> str:
    zero = data.find(b"\x00", start, end)
    raw = data[start:zero if zero >= 0 else end]
    return raw.decode("cp1251", "replace").strip()


def read_spawn_paths(path: str | Path) -> set[str]:
    """Read patrol-path names from an X-Ray ``*.spawn`` file.

    Top-level chunk 3 stores the patrol paths.  It contains a count chunk and
    a container chunk; every path is a chunk whose first sub-chunk is the
    path name.
    """
    data = Path(path).read_bytes()
    top = {chunk_id: (start, end) for chunk_id, start, end in _chunks(data, 0, len(data))}
    if 3 not in top:
        return set()
    subs = {chunk_id: (start, end) for chunk_id, start, end in _chunks(data, *top[3])}
    if 1 not in subs:
        return set()
    names: set[str] = set()
    for _path_id, start, end in _chunks(data, *subs[1]):
        parts = list(_chunks(data, start, end))
        if not parts:
            continue
        _name_id, name_start, name_end = parts[0]
        name = _cstring(data, name_start, name_end)
        if name:
            names.add(name.lower())
    return names


def discover_spawn_files(gamedata: Path) -> list[Path]:
    """Return likely global spawn files, newest/most relevant first."""
    files: list[Path] = []
    spawns = gamedata / "spawns"
    if spawns.is_dir():
        files.extend(sorted(spawns.glob("*.spawn"), key=lambda p: p.name.lower()))
    files.extend(sorted(gamedata.glob("*.spawn"), key=lambda p: p.name.lower()))
    return files


@lru_cache(maxsize=8)
def _paths_cached(path: str, mtime_ns: int) -> frozenset[str]:
    del mtime_ns
    try:
        return frozenset(read_spawn_paths(path))
    except (OSError, ValueError, struct.error):
        return frozenset()


def load_spawn_paths(gamedata: Path) -> set[str]:
    """Merge path names from every global spawn file found in *gamedata*."""
    names: set[str] = set()
    for path in discover_spawn_files(gamedata):
        try:
            stat = path.stat()
        except OSError:
            continue
        names.update(_paths_cached(str(path), stat.st_mtime_ns))
    return names


def path_exists(name: str, known_paths: set[str] | frozenset[str], *, min_suffix: int = 5) -> bool:
    """Return True for an exact path or a gulag-prefixed path.

    ``xr_gulag`` builds patrol names as ``<smart_terrain>_<cfg value>``, so a
    config job may legitimately refer to ``camp_center_task`` while the
    spawn storage contains ``esc_lager_camp_center_task``.  Gulag validation
    may lower *min_suffix* because ``center_point`` values such as ``kamp``
    are valid short suffixes.
    """
    value = name.strip().lower()
    if not value:
        return False
    if value in known_paths:
        return True
    if len(value) < min_suffix:
        return False
    suffix = "_" + value
    return any(item.endswith(suffix) for item in known_paths)
