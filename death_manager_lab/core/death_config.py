"""Parsed death_manager configuration (death_generic.ltx + includes)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .item_db import ItemDB
from .xray_ini import XRayIni, IniSection, OwnValue, read_text_file

DIFFICULTY_NAMES = {0: "novice", 1: "stalker", 2: "veteran", 3: "master"}
RANK_CATEGORIES = ("novice", "experienced", "veteran", "master")

# Fallback only; normally parsed from death_manager.script.
DEFAULT_COMMUNITY_LIST = [
    "stalker", "trader", "dolg", "freedom", "bandit", "military", "zombied",
    "ecolog", "killer", "monolith", "actor_dolg", "sky", "sin", "sliznyaki",
    "lastday", "iskateli", "neutral", "deads", "actor_killer", "voenstals",
    "stranger",
]


@dataclass
class CountRange:
    min: float
    max: float


@dataclass
class DeathConfig:
    ini: XRayIni
    communities: dict[str, dict[str, float]] = field(default_factory=dict)
    levels: dict[str, dict[str, float]] = field(default_factory=dict)
    counts: dict[int, dict[str, CountRange]] = field(default_factory=dict)
    keep_items: list[str] = field(default_factory=list)
    ammo_sections: list[str] = field(default_factory=list)
    ammo_exclude: list[str] = field(default_factory=list)
    food_sections: list[str] = field(default_factory=list)
    item_condition: dict[str, tuple[float, float]] = field(default_factory=dict)
    ammo_base: dict[str, float] = field(default_factory=dict)
    ammo_drop: dict[str, float] = field(default_factory=dict)
    difficulty: dict[str, float] = field(default_factory=dict)
    rank_mults: dict[tuple[str, str], float] = field(default_factory=dict)
    capsule: dict[str, dict[str, float]] = field(default_factory=dict)
    capsule_arts: list[str] = field(default_factory=list)
    community_list: list[str] = field(default_factory=list)
    all_sections: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------ lookup
    def community_table(self, community: str) -> dict[str, float]:
        return self.communities.get(community.lower(), {})

    def level_table(self, level: str) -> dict[str, float]:
        level = level.lower()
        if level in self.levels:
            return self.levels[level]
        return self.levels.get("default", {})

    def count_range(self, difficulty: int, section: str) -> CountRange | None:
        return self.counts.get(difficulty, {}).get(section.lower())

    def level_multiplier(self, level: str, section: str) -> float:
        table = self.level_table(level)
        return table.get(section.lower(), 0.0)

    def difficulty_multiplier(self, difficulty: int) -> float:
        name = DIFFICULTY_NAMES.get(difficulty, "novice")
        return self.difficulty.get(name, 1.0)

    def rank_multiplier(self, rank_category: str, ammo_section: str) -> float:
        return self.rank_mults.get((rank_category, ammo_section.lower()), 1.0)

    def source_for(self, section: str, key: str) -> str:
        """File that should receive an override for section/key."""
        sec = self.ini.section(section)
        if sec is None:
            return ""
        own = sec.own.get(key.lower())
        if own is not None:
            return own.file
        return sec.file


def _parse_community_list(script_path: Path) -> list[str]:
    try:
        text, _ = read_text_file(script_path)
    except OSError:
        return list(DEFAULT_COMMUNITY_LIST)
    m = re.search(r"local\s+community_list\s*=\s*\{", text)
    if not m:
        return list(DEFAULT_COMMUNITY_LIST)
    end = text.find("}", m.end())
    if end < 0:
        return list(DEFAULT_COMMUNITY_LIST)
    names = re.findall(r'"([^"]+)"', text[m.end():end])
    return names or list(DEFAULT_COMMUNITY_LIST)


def _parse_names(raw: str) -> list[str]:
    return [tok for tok in re.findall(r"[A-Za-z0-9_.\-]+", raw or "") if tok]


def _to_float(raw: str | None, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _populate_from_ini(cfg: DeathConfig, ini: XRayIni) -> None:
    """(Re)build the typed tables from the current in-memory INI sections."""
    cfg.communities.clear()
    cfg.levels.clear()
    cfg.counts.clear()
    cfg.keep_items = []
    cfg.ammo_sections = []
    cfg.ammo_exclude = []
    cfg.food_sections = []
    cfg.item_condition = {}
    cfg.ammo_base = {}
    cfg.ammo_drop = {}
    cfg.difficulty = {}
    cfg.rank_mults.clear()
    cfg.capsule.clear()

    # communities
    for community in cfg.community_list:
        sec = ini.section(community)
        table: dict[str, float] = {}
        if sec is not None:
            for key, raw in sec.values.items():
                table[key] = _to_float(raw)
        cfg.communities[community] = table

    # level multiplier tables: all sections that are neither globals nor communities
    # nor item_count, and whose values are all numeric.
    globals_names = {
        "capsule_novice", "capsule_experienced", "capsule_veteran", "capsule_master",
        "item_dependence", "ammo_drop", "ammo_drop_exclude", "ammo_base_multiplier",
        "difficulty_multiplier", "rank_novice", "rank_experienced", "rank_veteran",
        "rank_master", "keep_items", "ammo_sections", "food_sections", "item_condition",
    }
    for name, sec in ini.sections.items():
        if name in globals_names or name in cfg.communities:
            continue
        if name.startswith("item_count_"):
            continue
        table: dict[str, float] = {}
        numeric = True
        for key, raw in sec.values.items():
            val = _to_float(raw, float("nan"))
            if val != val:  # NaN
                numeric = False
                break
            table[key] = val
        if numeric and table:
            cfg.levels[name] = table

    # item counts
    for difficulty in range(4):
        sec = ini.section(f"item_count_{difficulty}")
        table: dict[str, CountRange] = {}
        if sec is not None:
            for key, raw in sec.values.items():
                parts = [p.strip() for p in raw.split(",") if p.strip()]
                if not parts:
                    continue
                lo = _to_float(parts[0])
                hi = _to_float(parts[1]) if len(parts) > 1 else lo
                table[key] = CountRange(lo, hi)
        cfg.counts[difficulty] = table

    # lists
    keep = ini.section("keep_items")
    if keep:
        cfg.keep_items = [k for k, v in keep.values.items() if v.strip().lower() == "true"]
    ammo = ini.section("ammo_sections")
    if ammo:
        cfg.ammo_sections = list(ammo.values.keys())
    exclude = ini.section("ammo_drop_exclude")
    if exclude:
        cfg.ammo_exclude = list(exclude.values.keys())
    food = ini.section("food_sections")
    if food:
        cfg.food_sections = list(food.values.keys())
    cond = ini.section("item_condition")
    if cond:
        for key, raw in cond.values.items():
            parts = [p.strip() for p in raw.split(",") if p.strip()]
            if len(parts) >= 2:
                cfg.item_condition[key] = (_to_float(parts[0]), _to_float(parts[1]))

    base = ini.section("ammo_base_multiplier")
    if base:
        cfg.ammo_base = {k: _to_float(v, 0.5) for k, v in base.values.items()}

    drop = ini.section("ammo_drop")
    if drop:
        cfg.ammo_drop = {k: _to_float(v) for k, v in drop.values.items()}

    diff = ini.section("difficulty_multiplier")
    if diff:
        cfg.difficulty = {k: _to_float(v, 1.0) for k, v in diff.values.items()}
    else:
        cfg.difficulty = {name: 1.0 for name in DIFFICULTY_NAMES.values()}

    for rank in RANK_CATEGORIES:
        sec = ini.section(f"rank_{rank}")
        if sec:
            for ammo_section, raw in sec.values.items():
                cfg.rank_mults[(rank, ammo_section)] = _to_float(raw, 1.0)

    for rank in RANK_CATEGORIES:
        sec = ini.section(f"capsule_{rank}")
        if sec:
            cfg.capsule[rank] = {
                "chance": _to_float(sec.get("chance"), 0.0),
                "max_artefacts": _to_float(sec.get("max_artefacts"), 0.0),
            }

    cfg.all_sections = set(ini.sections)


def _has_ancestor(ini: XRayIni, section: str, ancestor: str) -> bool:
    sec = ini.section(section)
    if sec is None:
        return False
    seen: set[str] = set()
    stack = list(sec.parents)
    while stack:
        parent = stack.pop()
        if parent in seen:
            continue
        seen.add(parent)
        if parent == ancestor.lower():
            return True
        parent_sec = ini.section(parent)
        if parent_sec is not None:
            stack.extend(parent_sec.parents)
    return False


def apply_overrides(cfg: DeathConfig, overrides) -> None:
    """Apply sandbox overrides to cfg.ini and rebuild the typed tables.

    Overrides are duck-typed: objects with .file, .section, .key, .value.
    Values are propagated to descendant sections that did not define the key
    themselves, so editing [stalker] is visible in [bandit]:stalker as well.
    """
    for ov in overrides:
        section_name = ov.section.lower()
        key = ov.key.lower()
        sec = cfg.ini.sections.get(section_name)
        if sec is None:
            sec = IniSection(name=section_name, file=ov.file)
            cfg.ini.sections[section_name] = sec
        sec.values[key] = ov.value
        sec.own[key] = OwnValue(value=ov.value, file=ov.file, line=0, section=section_name)
        for other in cfg.ini.sections.values():
            if other is sec or key in other.own:
                continue
            if _has_ancestor(cfg.ini, other.name, section_name):
                other.values[key] = ov.value
    _populate_from_ini(cfg, cfg.ini)


def load_death_config(
    config_dir: str | Path | None = None,
    item_db: ItemDB | None = None,
    script_path: str | Path | None = None,
) -> DeathConfig:
    config_dir = Path(config_dir) if config_dir else paths.CONFIG_DIR
    generic = config_dir / "misc" / "death_generic.ltx"
    ini = XRayIni(config_dir).load_abs(generic)
    db = item_db or ItemDB(config_dir)

    community_list = _parse_community_list(
        Path(script_path) if script_path else paths.DEATH_SCRIPT
    )

    cfg = DeathConfig(ini=ini, community_list=community_list)
    cfg.warnings.extend(ini.warnings)
    _populate_from_ini(cfg, ini)

    capsule = db.ini.section("capsule_rone")
    if capsule and capsule.has("suitable_arts"):
        cfg.capsule_arts = _parse_names(capsule.get("suitable_arts") or "")

    return cfg
