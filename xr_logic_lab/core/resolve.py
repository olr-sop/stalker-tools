"""Resolve `[logic] cfg = ...` to the external LTX used by xr_logic."""

from __future__ import annotations

from pathlib import Path

from .ltx import LtxFile, parse_file


def cfg_target(gamedata: Path, ltx: LtxFile) -> Path | None:
    """Resolve the config path used by ``get_ini``.

    X-Ray resolves ``get_ini("scripts\\...")`` under ``$game_config$`` (the
    ``gamedata/config`` folder in this repository).  Older lab fixtures used
    paths relative to gamedata directly, so keep that as a fallback.
    """
    logic = ltx.section("logic")
    if logic is None:
        return None
    cfg = logic.value("cfg")
    if not cfg:
        return None
    rel = cfg.replace("\\", "/").lstrip("/")
    root = gamedata.resolve()
    config_target = (root / "config" / rel).resolve()
    root_target = (root / rel).resolve()
    candidates = [config_target, root_target] if (root / "config").is_dir() else [root_target, config_target]
    for target in candidates:
        if root not in target.parents:
            continue
        if target.is_file():
            return target
    # Prefer the game-config interpretation when reporting a missing file.
    if root in candidates[0].parents:
        return candidates[0]
    return None


def resolve_logic_file(gamedata: Path, ltx: LtxFile) -> tuple[LtxFile, Path | None]:
    """Return the LTX that actually contains the state machine."""
    target = cfg_target(gamedata, ltx)
    if target is None:
        return ltx, None
    if not target.is_file():
        return ltx, target
    return parse_file(target), target
