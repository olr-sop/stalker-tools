"""Workspace and shared asset locations used by OLR desktop tools."""
from __future__ import annotations

from pathlib import Path

SHARED_DIR = Path(__file__).resolve().parent
STALKER_TOOLS_DIR = SHARED_DIR.parent
SHARED_ASSETS_DIR = SHARED_DIR / "assets"
ICONS_PNG = SHARED_ASSETS_DIR / "icons_equipment.png"


def is_valid_gamedata(path: str | Path | None) -> bool:
    """True when *path* is a gamedata folder with config/configs and scripts."""
    if not path:
        return False
    root = Path(path).expanduser()
    has_config = (
        (root / "config" / "system.ltx").exists()
        or (root / "configs" / "system.ltx").exists()
    )
    return has_config and (root / "scripts").is_dir()


def coerce_gamedata(path: str | Path | None) -> Path | None:
    """Accept gamedata itself, a workspace root or a folder containing gamedata."""
    if not path:
        return None
    root = Path(path).expanduser()
    candidates = [
        root,
        root / "gamedata",
        root / "OLR" / "gamedata",
    ]
    for candidate in candidates:
        if is_valid_gamedata(candidate):
            return candidate.resolve()
    return None


def find_workspace(start: str | Path | None = None) -> Path:
    """Return the nearest folder that contains OLR/gamedata or gamedata."""
    start_path = Path(start or STALKER_TOOLS_DIR).expanduser().resolve()
    for parent in (start_path, *start_path.parents):
        if is_valid_gamedata(parent / "OLR" / "gamedata"):
            return parent
        if is_valid_gamedata(parent / "gamedata"):
            return parent
    return start_path
