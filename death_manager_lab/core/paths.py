"""Filesystem layout for the death_manager lab."""
from __future__ import annotations

from pathlib import Path

from shared.paths import ICONS_PNG, find_workspace

TOOL_DIR = Path(__file__).resolve().parents[1]
WORKSPACE = find_workspace(TOOL_DIR)

CONFIG_DIR = WORKSPACE / "OLR" / "gamedata" / "config"
GAMEDATA_DIR = WORKSPACE / "OLR" / "gamedata"
SCRIPTS_DIR = GAMEDATA_DIR / "scripts"
DEFAULT_ICON_DDS = WORKSPACE / "gamedata_unpack_patch4" / "textures" / "ui" / "icons" / "icons_equipment.dds"
ICON_ATLAS = DEFAULT_ICON_DDS

SYSTEM_LTX = CONFIG_DIR / "system.ltx"
DEATH_GENERIC_LTX = CONFIG_DIR / "misc" / "death_generic.ltx"
DEATH_COMMUNITIES_LTX = CONFIG_DIR / "misc" / "death_items_by_communities.ltx"
DEATH_LEVELS_LTX = CONFIG_DIR / "misc" / "death_items_by_levels.ltx"
DEATH_COUNTS_LTX = CONFIG_DIR / "misc" / "death_items_count.ltx"
GAME_RELATIONS_LTX = CONFIG_DIR / "creatures" / "game_relations.ltx"
GAME_LEVELS_LTX = CONFIG_DIR / "game_levels.ltx"
NPC_PROFILE_XML = CONFIG_DIR / "gameplay" / "npc_profile.xml"
TEXT_DIR = CONFIG_DIR / "text" / "rus"
EQUIPMENT_SCRIPT = SCRIPTS_DIR / "olr_newnpc_eqp.script"
DEATH_SCRIPT = SCRIPTS_DIR / "death_manager.script"
ICON_DESCR_XML = CONFIG_DIR / "ui" / "textures_descr" / "icons_equipment.xml"

CACHE_DIR = TOOL_DIR / "cache"
ICON_CACHE_DIR = CACHE_DIR / "icons"
ASSETS_DIR = ICONS_PNG.parent
LOCAL_ICONS = ICONS_PNG


def ensure_cache_dirs() -> None:
    ICON_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def override_paths(
    config_dir: str | Path | None = None,
    icon_atlas: str | Path | None = None,
) -> None:
    """Allow the GUI/CLI to point at another gamedata copy."""
    global CONFIG_DIR, GAMEDATA_DIR, SCRIPTS_DIR, ICON_ATLAS
    global SYSTEM_LTX, DEATH_GENERIC_LTX, DEATH_COMMUNITIES_LTX
    global DEATH_LEVELS_LTX, DEATH_COUNTS_LTX, GAME_RELATIONS_LTX, GAME_LEVELS_LTX
    global NPC_PROFILE_XML, TEXT_DIR, EQUIPMENT_SCRIPT, DEATH_SCRIPT, ICON_DESCR_XML

    if config_dir:
        CONFIG_DIR = Path(config_dir)
        GAMEDATA_DIR = CONFIG_DIR.parent
        SCRIPTS_DIR = GAMEDATA_DIR / "scripts"
        SYSTEM_LTX = CONFIG_DIR / "system.ltx"
        DEATH_GENERIC_LTX = CONFIG_DIR / "misc" / "death_generic.ltx"
        DEATH_COMMUNITIES_LTX = CONFIG_DIR / "misc" / "death_items_by_communities.ltx"
        DEATH_LEVELS_LTX = CONFIG_DIR / "misc" / "death_items_by_levels.ltx"
        DEATH_COUNTS_LTX = CONFIG_DIR / "misc" / "death_items_count.ltx"
        GAME_RELATIONS_LTX = CONFIG_DIR / "creatures" / "game_relations.ltx"
        GAME_LEVELS_LTX = CONFIG_DIR / "game_levels.ltx"
        NPC_PROFILE_XML = CONFIG_DIR / "gameplay" / "npc_profile.xml"
        TEXT_DIR = CONFIG_DIR / "text" / "rus"
        EQUIPMENT_SCRIPT = SCRIPTS_DIR / "olr_newnpc_eqp.script"
        DEATH_SCRIPT = SCRIPTS_DIR / "death_manager.script"
        ICON_DESCR_XML = CONFIG_DIR / "ui" / "textures_descr" / "icons_equipment.xml"
    if icon_atlas:
        ICON_ATLAS = Path(icon_atlas)
