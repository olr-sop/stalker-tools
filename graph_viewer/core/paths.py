"""Filesystem layout for the graph viewer."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

TOOL_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = TOOL_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from shared.paths import coerce_gamedata, find_workspace

WEB_DIR = TOOL_DIR / "web"


@dataclass
class GamePaths:
    gamedata: Path

    @classmethod
    def from_gamedata(cls, value: str | Path) -> "GamePaths":
        gamedata = coerce_gamedata(value)
        if gamedata is None:
            raise ValueError(f"not a gamedata folder: {value}")
        return cls(gamedata)

    @classmethod
    def discover(cls, value: Optional[str | Path] = None) -> "GamePaths":
        if value:
            return cls.from_gamedata(value)
        workspace = find_workspace(TOOL_DIR)
        for candidate in (workspace / "OLR" / "gamedata", workspace / "gamedata", workspace):
            gamedata = coerce_gamedata(candidate)
            if gamedata is not None:
                return cls(gamedata)
        raise ValueError(
            "gamedata not found; pass --gamedata <path to gamedata>"
        )

    @property
    def game_graph(self) -> Path:
        return self.gamedata / "game.graph"

    @property
    def levels_dir(self) -> Path:
        return self.gamedata / "levels"

    @property
    def config_dir(self) -> Path:
        return self.gamedata / "config"

    @property
    def creatures_dir(self) -> Path:
        return self.config_dir / "creatures"

    @property
    def texture_roots(self) -> list[Path]:
        workspace = find_workspace(TOOL_DIR)
        candidates = [
            self.gamedata / "textures",
            workspace / "gamedata_unpack_patch4" / "textures",
            workspace / "textures",
        ]
        return [candidate for candidate in candidates if candidate.is_dir()]

    @property
    def textures_dir(self) -> Path | None:
        roots = self.texture_roots
        return roots[0] if roots else None

    def texture_file(self, relative: str | None) -> Path | None:
        if not relative:
            return None
        name = relative.replace("\\", "/").strip()
        if not name.lower().endswith(".dds"):
            name += ".dds"
        for root in self.texture_roots:
            path = root / name
            if path.is_file():
                return path
        return None

    @property
    def global_map_texture(self) -> Path | None:
        return self.texture_file("ui/pda/map")

    @property
    def ai_arrows_texture(self) -> Path | None:
        return self.texture_file("ed/ed_ai_arrows_01")

    @property
    def spawn_files(self) -> list[Path]:
        """Return every global spawn file available in gamedata."""
        result: list[Path] = []
        seen: set[Path] = set()
        for directory in (self.gamedata / "spawns", self.gamedata):
            if not directory.is_dir():
                continue
            for path in sorted(directory.glob("*.spawn")):
                resolved = path.resolve()
                if resolved in seen or not path.is_file():
                    continue
                seen.add(resolved)
                result.append(path)
        return result

    @property
    def spawn_file(self) -> Path | None:
        """Return the preferred global spawn (all.spawn/olr.spawn/largest)."""
        files = self.spawn_files
        if not files:
            return None
        preferred = [self.gamedata / "spawns" / "all.spawn",
                     self.gamedata / "spawns" / "olr.spawn",
                     self.gamedata / "all.spawn"]
        for candidate in preferred:
            if candidate in files:
                return candidate
        return max(files, key=lambda path: path.stat().st_size)

    def level_dir(self, level_name: str) -> Path:
        return self.levels_dir / level_name

    def level_ai(self, level_name: str) -> Path:
        return self.level_dir(level_name) / "level.ai"

    def level_gct(self, level_name: str) -> Path:
        return self.level_dir(level_name) / "level.gct"

    def level_spawn(self, level_name: str) -> Path:
        return self.level_dir(level_name) / "level.spawn"
