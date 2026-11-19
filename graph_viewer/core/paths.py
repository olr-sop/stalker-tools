"""Filesystem layout for the graph viewer.

The viewer can be pointed at either a game root (a folder containing
``fsgame.ltx``) or directly at ``gamedata``.  X-Ray's ``fsgame.ltx`` maps
virtual roots such as ``$game_data$`` and ``$game_config$`` to real folders;
when those entries are missing or invalid we fall back to the conventional
``gamedata/config``, ``gamedata/levels`` and ``gamedata/spawns`` layout.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

TOOL_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = TOOL_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from shared.paths import is_valid_gamedata

WEB_DIR = TOOL_DIR / "web"

_FSGAME_NAMES = {"fsgame.ltx"}
_FS_ROOT = "$fs_root$"
_CONFIG_NAMES = ("config", "configs")


def _read_fsgame(path: Path) -> dict[str, tuple[str, str]]:
    """Parse ``fsgame.ltx`` into ``$name$ -> (root, relative)`` entries."""
    try:
        data = path.read_bytes()
    except OSError:
        return {}
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", "replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1251", "replace")
    entries: dict[str, tuple[str, str]] = {}
    for raw_line in text.splitlines():
        line = raw_line.split(";", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        if not (key.startswith("$") and key.endswith("$")):
            continue
        parts = [part.strip() for part in value.split("|")]
        if len(parts) < 3:
            continue
        root = parts[2] or _FS_ROOT
        destination = parts[3] if len(parts) > 3 else ""
        entries[key] = (root, destination)
    return entries


def _resolve_fs_paths(entries: dict[str, tuple[str, str]],
                      game_root: Path) -> dict[str, Path]:
    """Resolve every virtual root in *entries* against ``$fs_root$``."""
    resolved: dict[str, Path] = {_FS_ROOT: game_root.resolve()}
    resolving: set[str] = set()

    def resolve(name: str) -> Path | None:
        name = (name or "").strip().lower()
        if not name:
            return None
        if name in resolved:
            return resolved[name]
        if name in resolving or name not in entries:
            return None
        resolving.add(name)
        root, destination = entries[name]
        base = resolve(root) if root.startswith("$") else Path(root).expanduser()
        if base is None:
            resolving.discard(name)
            return None
        relative = destination.replace("\\", "/").strip()
        path = (base / relative).resolve() if relative else base.resolve()
        resolved[name] = path
        resolving.discard(name)
        return path

    for key in entries:
        resolve(key)
    return resolved


def _has_gamedata_layout(path: Path | None) -> bool:
    """True when *path* looks like a usable gamedata folder."""
    if path is None or not path.is_dir():
        return False
    if is_valid_gamedata(path):
        return True
    for name in _CONFIG_NAMES:
        if (path / name / "system.ltx").is_file():
            return True
    return (path / "game.graph").is_file() and (path / "levels").is_dir()


def _usable_gamedata(gamedata: Path | None,
                     fs_paths: dict[str, Path] | None = None) -> bool:
    if gamedata is None or not gamedata.is_dir():
        return False
    if _has_gamedata_layout(gamedata):
        return True
    if fs_paths:
        config = fs_paths.get("$game_config$")
        if config is not None and (config / "system.ltx").is_file():
            return True
        scripts = fs_paths.get("$game_scripts$")
        if scripts is not None and scripts.is_dir():
            return True
    return False


def _resolve_texture_roots(values: Iterable[str | Path]) -> list[Path]:
    """Validate explicitly selected texture folders."""
    result: list[Path] = []
    seen: set[Path] = set()
    for value in values:
        candidate = Path(value).expanduser()
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if not resolved.is_dir():
            raise ValueError(f"texture folder not found: {resolved}")
        if resolved not in seen:
            seen.add(resolved)
            result.append(resolved)
    return result


def _expand_texture_root(root: Path) -> list[Path]:
    """Expand a user-selected folder into plausible ``textures`` roots."""
    candidates: list[Path] = []
    if root.name.lower() == "textures":
        candidates.append(root)
    else:
        candidates.extend((
            root / "textures",
            root / "gamedata" / "textures",
            root,
        ))
    result: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_dir():
            continue
        seen.add(resolved)
        result.append(resolved)
    return result


def _paths_from_fsgame(fsgame: Path, extra_texture_roots: list[Path],
                       source: Path) -> "GamePaths":
    """Build paths from an explicitly selected ``fsgame.ltx``."""
    entries = _read_fsgame(fsgame)
    if not entries:
        raise ValueError(f"fsgame.ltx is empty or unreadable: {fsgame}")

    game_root = fsgame.parent.resolve()
    fs_paths = _resolve_fs_paths(entries, game_root)
    gamedata = fs_paths.get("$game_data$")
    if gamedata is None:
        config = fs_paths.get("$game_config$")
        if config is not None:
            gamedata = config.parent
    if not _usable_gamedata(gamedata, fs_paths):
        direct = game_root / "gamedata"
        if direct != gamedata and _usable_gamedata(direct, fs_paths):
            gamedata = direct
    if not _usable_gamedata(gamedata, fs_paths):
        found = gamedata.resolve() if gamedata is not None else "not set"
        raise ValueError(
            f"fsgame.ltx does not point to a usable gamedata: {fsgame}\n"
            f"$game_data$ = {found}"
        )
    return GamePaths(
        gamedata=gamedata.resolve(),
        game_root=game_root,
        fsgame=fsgame.resolve(),
        fs_paths=fs_paths,
        extra_texture_roots=extra_texture_roots,
        source=source.resolve(),
    )


@dataclass
class GamePaths:
    gamedata: Path
    game_root: Path | None = None
    fsgame: Path | None = None
    fs_paths: dict[str, Path] = field(default_factory=dict)
    extra_texture_roots: list[Path] = field(default_factory=list)
    source: Path | None = None

    @classmethod
    def from_value(
        cls,
        value: str | Path,
        *,
        extra_texture_roots: Iterable[str | Path] = (),
    ) -> "GamePaths":
        """Resolve an explicitly selected game folder or gamedata.

        Only the selected folder is inspected (plus its direct ``gamedata``
        child, so a distribution root can be selected).  Parent folders and
        unrelated ``gamedata*`` siblings are never guessed: selecting a
        random folder is an error instead of silently loading a neighbouring
        game.
        """
        selected = Path(value).expanduser()
        try:
            selected = selected.resolve()
        except OSError:
            pass
        textures = _resolve_texture_roots(extra_texture_roots)

        if selected.is_file():
            if selected.name.lower() not in _FSGAME_NAMES:
                raise ValueError(
                    f"expected fsgame.ltx or a game folder, got file: {selected}")
            return _paths_from_fsgame(selected, textures, selected)
        if not selected.is_dir():
            raise ValueError(f"path not found: {selected}")

        fsgame = selected / "fsgame.ltx"
        if fsgame.is_file():
            return _paths_from_fsgame(fsgame, textures, selected)

        if _has_gamedata_layout(selected):
            return cls(
                gamedata=selected,
                game_root=selected.parent,
                extra_texture_roots=textures,
                source=selected,
            )

        candidate = selected / "gamedata"
        if _has_gamedata_layout(candidate):
            return cls(
                gamedata=candidate.resolve(),
                game_root=selected,
                extra_texture_roots=textures,
                source=selected,
            )

        raise ValueError(
            f"game folder or gamedata not found in: {selected}\n"
            "Expected fsgame.ltx, a gamedata folder "
            "(config[/configs]/system.ltx + scripts), "
            "or a folder containing gamedata/."
        )

    @classmethod
    def from_gamedata(cls, value: str | Path) -> "GamePaths":
        """Backward-compatible alias for :meth:`from_value`."""
        return cls.from_value(value)

    def fs_path(self, name: str) -> Path | None:
        return self.fs_paths.get(name.lower())

    def _unique(self, candidates: Iterable[Path | None]) -> list[Path]:
        result: list[Path] = []
        seen: set[Path] = set()
        for candidate in candidates:
            if candidate is None:
                continue
            try:
                resolved = candidate.resolve()
            except OSError:
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            result.append(resolved)
        return result

    def _first_dir(self, candidates: Iterable[Path | None],
                   fallback: Path) -> Path:
        paths = self._unique(candidates)
        for path in paths:
            if path.is_dir():
                return path
        return fallback

    @property
    def game_graph(self) -> Path:
        return self.gamedata / "game.graph"

    @property
    def config_dir(self) -> Path:
        candidates = [
            self.fs_path("$game_config$"),
            self.gamedata / "config",
            self.gamedata / "configs",
        ]
        if self.gamedata.is_dir():
            try:
                for child in self.gamedata.iterdir():
                    if child.is_dir() and child.name.lower() in ("config", "configs"):
                        candidates.append(child)
            except OSError:
                pass
        paths = self._unique(candidates)
        for path in paths:
            if path.is_dir() and (path / "system.ltx").is_file():
                return path
        for path in paths:
            if path.is_dir():
                return path
        return self.gamedata / "config"

    @property
    def config_dirs(self) -> list[Path]:
        return self._unique([self.config_dir])

    @property
    def map_configs(self) -> list[Path]:
        result: list[Path] = []
        for config in self.config_dirs:
            candidate = config / "game_maps_single.ltx"
            if candidate.is_file():
                result.append(candidate)
        return self._unique(result)

    @property
    def map_config(self) -> Path | None:
        configs = self.map_configs
        return configs[0] if configs else None

    @property
    def creatures_dir(self) -> Path:
        return self.config_dir / "creatures"

    @property
    def levels_dirs(self) -> list[Path]:
        return [path for path in [self.levels_dir] if path.is_dir()]

    @property
    def levels_dir(self) -> Path:
        candidates = [
            self.fs_path("$game_levels$"),
            self.gamedata / "levels",
            self.gamedata / "level",
        ]
        return self._first_dir(candidates, self.gamedata / "levels")

    @property
    def spawns_dir(self) -> Path:
        candidates = [
            self.fs_path("$game_spawn$"),
            self.gamedata / "spawns",
            self.gamedata / "spawn",
        ]
        return self._first_dir(candidates, self.gamedata / "spawns")

    @property
    def texture_roots(self) -> list[Path]:
        """Texture folders derived from the selected game, plus overrides.

        Explicitly selected texture folders are searched first.  There is no
        hardcoded workspace/unpack path: if textures live outside gamedata,
        the caller must pass them via ``extra_texture_roots``.
        """
        candidates: list[Path | None] = []
        for root in self.extra_texture_roots:
            candidates.extend(_expand_texture_root(root))
        candidates.extend((
            self.fs_path("$game_textures$"),
            self.gamedata / "textures",
            self.game_root / "textures" if self.game_root else None,
        ))
        return [path for path in self._unique(candidates) if path.is_dir()]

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
        """Return every global spawn file available near gamedata."""
        result: list[Path] = []
        seen: set[Path] = set()
        directories = self._unique([self.spawns_dir, self.gamedata])
        for directory in directories:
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
        """Return the preferred global spawn (all.spawn, else the largest)."""
        files = self.spawn_files
        if not files:
            return None
        preferred = [
            self.spawns_dir / "all.spawn",
            self.gamedata / "all.spawn",
        ]
        for candidate in preferred:
            if candidate in files:
                return candidate
        return max(files, key=lambda path: path.stat().st_size)

    def level_dir(self, level_name: str) -> Path:
        return self.levels_dir / level_name

    def _level_file(self, level_name: str, filename: str) -> Path:
        for levels_dir in self.levels_dirs:
            candidate = levels_dir / level_name / filename
            if candidate.is_file():
                return candidate
        return self.level_dir(level_name) / filename

    def level_ai(self, level_name: str) -> Path:
        return self._level_file(level_name, "level.ai")

    def level_gct(self, level_name: str) -> Path:
        return self._level_file(level_name, "level.gct")

    def level_spawn(self, level_name: str) -> Path:
        return self._level_file(level_name, "level.spawn")
