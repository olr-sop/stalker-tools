"""Model of olr_newnpc_eqp.script: weapons/addons/starting ammo."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .death_model import rank_category_eqp
from .item_db import ItemDB
from .lua_tables import LuaTable, load_equipment_tables


@dataclass
class WeaponChoice:
    section: str
    weight: float
    probability: float


@dataclass
class RankWeapons:
    table_name: str
    rank_category: str
    second_chance: float = 1.0
    first: list[WeaponChoice] = field(default_factory=list)
    second: list[WeaponChoice] = field(default_factory=list)
    knife: list[WeaponChoice] = field(default_factory=list)


@dataclass
class StartAmmo:
    section: str
    boxes_min: int = 3
    boxes_max: int = 6
    box_size: int = 1
    rounds_min: int = 0
    rounds_max: int = 0


@dataclass
class AddonInfo:
    kind: str
    chance: float
    supported: bool


def _normalize(raw_list: LuaTable | None) -> list[WeaponChoice]:
    if raw_list is None:
        return []
    weights: dict[str, float] = {}
    order: list[str] = []
    duplicates: dict[str, int] = {}
    for entry in raw_list.array:
        if not isinstance(entry, LuaTable):
            continue
        section = entry.get("section")
        prob = entry.get("prob", 0.0)
        if not section:
            continue
        section = str(section)
        try:
            weight = float(prob)
        except (TypeError, ValueError):
            weight = 0.0
        if section not in weights:
            weights[section] = 0.0
            order.append(section)
            duplicates[section] = 0
        weights[section] += weight
        duplicates[section] += 1
    total = sum(weights.values())
    if total <= 0:
        if not order:
            return []
        return [WeaponChoice(section=order[0], weight=1.0, probability=1.0)]
    result = [
        WeaponChoice(section=s, weight=weights[s], probability=weights[s] / total)
        for s in order
    ]
    result.sort(key=lambda w: (-w.probability, w.section))
    return result


def duplicate_entries(raw_list: LuaTable | None) -> dict[str, int]:
    result: dict[str, int] = {}
    if raw_list is None:
        return result
    for entry in raw_list.array:
        if not isinstance(entry, LuaTable):
            continue
        section = entry.get("section")
        if not section:
            continue
        result[str(section)] = result.get(str(section), 0) + 1
    return {k: v for k, v in result.items() if v > 1}


class EquipmentModel:
    def __init__(self, script_path: str | Path | None = None):
        self.script_path = Path(script_path) if script_path else paths.EQUIPMENT_SCRIPT
        self.tables = load_equipment_tables(self.script_path)
        self.weapon_tables: LuaTable = self.tables.get("weapon_tables", LuaTable())
        self.sniper: LuaTable = self.tables.get("weapon_tables_sniper", LuaTable())
        self.specnaz: LuaTable = self.tables.get("weapon_tables_specnaz", LuaTable())
        self.class_tables: LuaTable = self.tables.get("class_tables", LuaTable())
        self.skip_npc_names: set[str] = set(self.tables.get("skip_npc_names", LuaTable()).map)
        self.faction_groups: dict[str, str] = {
            k: str(v) for k, v in self.tables.get("faction_groups", LuaTable()).map.items()
        }
        self.addon_rules: LuaTable = self.tables.get("addon_rules", LuaTable())

    # ------------------------------------------------------------------ tables
    def main_faction(self, community: str) -> str:
        return self.faction_groups.get(community.lower(), "stalker")

    def class_table_for(self, profile_name: str | None, npc_name: str | None) -> tuple[str, LuaTable] | None:
        haystack = (profile_name or npc_name or "").lower()
        if not haystack:
            return None
        for entry in self.class_tables.array:
            if not isinstance(entry, LuaTable):
                continue
            pattern = str(entry.get("pattern", ""))
            table = entry.get("table")
            if pattern and pattern in haystack and isinstance(table, LuaTable):
                return pattern, table
        return None

    def rank_weapons(
        self,
        community: str,
        rank: float,
        profile_name: str | None = None,
        npc_name: str | None = None,
    ) -> RankWeapons | None:
        if npc_name and npc_name in self.skip_npc_names:
            return None
        category = rank_category_eqp(rank)
        class_table = self.class_table_for(profile_name, npc_name)
        if class_table:
            table_name, table = class_table
            rank_table = table.get(category)
        else:
            faction = self.main_faction(community)
            table = self.weapon_tables.get(faction)
            table_name = faction
            rank_table = table.get(category) if isinstance(table, LuaTable) else None
        if not isinstance(rank_table, LuaTable):
            return None
        second_chance = rank_table.get("second_chance", 1.0)
        try:
            second_chance = float(second_chance)
        except (TypeError, ValueError):
            second_chance = 1.0
        return RankWeapons(
            table_name=table_name,
            rank_category=category,
            second_chance=second_chance,
            first=_normalize(rank_table.get("first")),
            second=_normalize(rank_table.get("second")),
            knife=_normalize(rank_table.get("knife")),
        )

    def duplicate_weapons(self, community: str, rank: float) -> list[tuple[str, str, int]]:
        """Return (table, list_name, duplicate_count) for a community/rank."""
        category = rank_category_eqp(rank)
        faction = self.main_faction(community)
        table = self.weapon_tables.get(faction)
        result: list[tuple[str, str, int]] = []
        if not isinstance(table, LuaTable):
            return result
        rank_table = table.get(category)
        if not isinstance(rank_table, LuaTable):
            return result
        for list_name in ("first", "second", "knife"):
            for section, count in duplicate_entries(rank_table.get(list_name)).items():
                result.append((faction, list_name, count))
        return result

    # ------------------------------------------------------------------ extras
    def addon_chances(self, weapon: str, rank: float, db: ItemDB) -> list[AddonInfo]:
        category = rank_category_eqp(rank)
        rules = self.addon_rules.get(category)
        result: list[AddonInfo] = []
        if not isinstance(rules, LuaTable):
            return result
        status_keys = {
            "scope": ("scope_status", db.scope_status(weapon)),
            "silencer": ("silencer_status", db.silencer_status(weapon)),
            "launcher": ("grenade_launcher_status", db.grenade_launcher_status(weapon)),
        }
        for kind, (_status_key, status) in status_keys.items():
            chance = rules.get(kind)
            if chance is None:
                continue
            try:
                chance_f = float(chance)
            except (TypeError, ValueError):
                continue
            result.append(AddonInfo(kind=kind, chance=chance_f, supported=status == 2))
        return result

    def start_ammo(self, weapon: str, db: ItemDB) -> StartAmmo | None:
        ammo = db.ammo_class(weapon)
        if not ammo:
            return None
        section = ammo[0]
        box = db.box_size(section)
        return StartAmmo(
            section=section,
            boxes_min=3,
            boxes_max=6,
            box_size=box,
            rounds_min=3 * box,
            rounds_max=6 * box,
        )

    def grenade_ammo(self, weapon: str, db: ItemDB) -> list[str]:
        return db.grenade_class(weapon)

    # ------------------------------------------------------------------ sampling
    @staticmethod
    def sample_choice(choices: list[WeaponChoice], rng: random.Random | None = None) -> str | None:
        if not choices:
            return None
        rng = rng or random
        total = sum(c.weight for c in choices)
        if total <= 0:
            return choices[0].section
        roll = rng.random() * total
        current = 0.0
        for choice in choices:
            current += choice.weight
            if roll < current:
                return choice.section
        return choices[-1].section

    def sample_loadout(
        self,
        community: str,
        rank: float,
        profile_name: str | None = None,
        npc_name: str | None = None,
        rng: random.Random | None = None,
    ) -> tuple[str | None, str | None, str | None]:
        rank_weapons = self.rank_weapons(community, rank, profile_name, npc_name)
        if rank_weapons is None:
            return None, None, None
        rng = rng or random
        first = self.sample_choice(rank_weapons.first, rng)
        second = None
        if rng.random() <= rank_weapons.second_chance:
            second = self.sample_choice(rank_weapons.second, rng)
        knife = self.sample_choice(rank_weapons.knife, rng)
        return first, second, knife
