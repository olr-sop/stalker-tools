"""Spawn custom-data bridge.

Objects in ``all.spawn`` may carry an inline ``[logic]`` block instead of a
``config/scripts`` LTX file.  The lab treats those blocks as virtual files so
the same validator, graph and trace pipeline can be used on them.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


@dataclass
class SpawnLogic:
    name: str
    section: str
    custom: str
    story_id: int = -1
    graph_id: int = -1
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0)

    @property
    def label(self) -> str:
        return f"@spawn/{self.name}"

    @property
    def inline_states(self) -> int:
        import re

        return len([x for x in re.findall(r"^\s*\[([^\]]+)\]", self.custom, re.M) if x.lower() not in {"logic", "spawner", "smart_terrains"}])


def _spawn_file(gamedata: Path) -> Path | None:
    spawns = gamedata / "spawns"
    if spawns.is_dir():
        preferred = spawns / "olr.spawn"
        if preferred.is_file():
            return preferred
        files = sorted(spawns.glob("*.spawn"))
        if files:
            return files[0]
    files = sorted(gamedata.glob("*.spawn"))
    return files[0] if files else None


@lru_cache(maxsize=4)
def _load_cached(spawn_path: str, spawn_mtime: int, graph_mtime: int) -> tuple[SpawnLogic, ...]:
    del spawn_mtime, graph_mtime
    try:
        from graph_viewer.core.all_spawn import read_all_spawn
        from graph_viewer.core.game_graph import read_game_graph
    except ImportError:
        return tuple()
    spawn = Path(spawn_path)
    gamedata = spawn.parent.parent if spawn.parent.name.lower() == "spawns" else spawn.parent
    graph_path = gamedata / "game.graph"
    try:
        vertex_count = len(read_game_graph(graph_path).vertices) if graph_path.is_file() else 0
        objects = read_all_spawn(spawn, vertex_count)
    except (OSError, ValueError):
        return tuple()
    result: list[SpawnLogic] = []
    for obj in objects:
        if "[logic]" not in obj.custom.lower():
            continue
        result.append(SpawnLogic(
            name=obj.name,
            section=obj.section,
            custom=obj.custom.replace("\r\n", "\n"),
            story_id=obj.story_id,
            graph_id=obj.graph_id,
            pos=obj.pos,
        ))
    result.sort(key=lambda x: (x.name.lower(), x.section.lower()))
    return tuple(result)


def load_spawn_logic(gamedata: Path) -> list[SpawnLogic]:
    spawn = _spawn_file(gamedata)
    if spawn is None:
        return []
    graph = gamedata / "game.graph"
    try:
        sm = spawn.stat().st_mtime_ns
        gm = graph.stat().st_mtime_ns if graph.is_file() else 0
    except OSError:
        return []
    return list(_load_cached(str(spawn), sm, gm))


def find_spawn_logic(gamedata: Path, name: str) -> SpawnLogic | None:
    wanted = name.strip().lower()
    for item in load_spawn_logic(gamedata):
        if item.name.lower() == wanted:
            return item
    return None
