"""Exact-enough model of death_manager.script.

The model mirrors the Lua code:
  * ordinary items are rolled per unit with p = community_value;
  * ammo is chosen from the weapon's ammo_class, filtered by ammo_sections
    and by the presence of the section in the community table;
  * ammo counts use ammo_count_base (no level multiplier) and difficulty;
  * the capsule is an ordinary item whose contents are rolled per rank.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .death_config import DeathConfig, CountRange, DIFFICULTY_NAMES, RANK_CATEGORIES
from .item_db import ItemDB

# keep_item: sections that are explicitly deleted
PDA_REMOVE = {
    "device_pda", "guitar_a", "yad", "hand_radio", "harmonica_a", "kruglov_flash",
}

# Medkit item class in system.ltx (bandage is a different class).
MEDKIT_CLASSES = {"ii_medki", "medkit"}
OUTFIT_CLASSES = {"e_stlk", "equ_stalker_s", "outfit"}
DETECTOR_CLASSES = {"d_afcont", "detector"}


def rank_category_death(rank: float) -> str:
    """death_manager.get_rank_category: >=900 master, >=600 veteran, >=300 experienced."""
    if rank >= 900:
        return "master"
    if rank >= 600:
        return "veteran"
    if rank >= 300:
        return "experienced"
    return "novice"


def rank_category_eqp(rank: float) -> str:
    """olr_newnpc_eqp uses ranks.get_obj_rank_name (game_relations rating):
    300/600/900 are the lower bounds of experienced/veteran/master."""
    if rank >= 900:
        return "master"
    if rank >= 600:
        return "veteran"
    if rank >= 300:
        return "experienced"
    return "novice"


def count_distribution(min_c: float, max_c: float) -> dict[int, float]:
    """Distribution of floor(math.random(min, max)).

    LuaJIT's math.random(m, n) returns m + floor(r * (n - m + 1)) for r in [0, 1).
    With integer bounds this is a uniform integer distribution.
    """
    if max_c < min_c:
        return {}
    if max_c < 0:
        return {}
    lo = float(min_c)
    hi = float(max_c) + 1.0
    span = hi - lo
    if span <= 0:
        k = int(math.floor(lo))
        return {k: 1.0}
    k_start = int(math.floor(lo))
    k_end = int(math.floor(hi - 1e-12))
    dist: dict[int, float] = {}
    for k in range(k_start, k_end + 1):
        a = max(lo, float(k))
        b = min(hi, float(k + 1))
        if b > a:
            dist[k] = (b - a) / span
    return dist


def _expected_rolls(dist: dict[int, float]) -> float:
    return sum(k * p for k, p in dist.items() if k > 0)


def _rounds_distribution(raw: dict[int, float], count_mult: float, difficulty: float) -> dict[int, float]:
    """n1 = max(1, floor(u * count_mult)); n2 = max(1, floor(n1 * difficulty))."""
    out: dict[int, float] = {}
    for u, p in raw.items():
        if u <= 0:
            continue
        n1 = math.floor(u * count_mult)
        if n1 < 1:
            n1 = 1
        n2 = math.floor(n1 * difficulty)
        if n2 < 1:
            n2 = 1
        out[n2] = out.get(n2, 0.0) + p
    return out


@dataclass
class OrdinaryRoll:
    section: str
    chance: float                 # effective per-unit probability (floor(1000*p)/1000)
    raw_chance: float             # value from the community table
    count_min: float
    count_max: float
    level_multiplier: float
    expected_count: float
    p_at_least_one: float
    count_dist: dict[int, float] = field(default_factory=dict)


@dataclass
class AmmoTypeRoll:
    section: str
    p_primary: float              # conditional on the weapon being processed
    p_second: float               # conditional on the weapon being processed
    p_any: float                  # after p_call
    count_min: int
    count_max: int
    second_count_min: int
    second_count_max: int
    expected_rounds: float
    expected_boxes: float
    box_size: int


@dataclass
class WeaponAmmoRoll:
    weapon: str
    source: str                   # slot1 / slot2 / backpack
    p_call: float
    mag_size: float
    candidates: list[AmmoTypeRoll] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class CapsuleRoll:
    section: str
    p_spawn: float
    rank_category: str
    artefact_chance: float
    max_artefacts: int
    p_at_least_one_artefact: float
    expected_artefacts: float
    artefacts: list[str] = field(default_factory=list)


@dataclass
class LootReport:
    community: str
    rank: float
    level: str
    difficulty: int
    ordinary: list[OrdinaryRoll] = field(default_factory=list)
    ammo: list[WeaponAmmoRoll] = field(default_factory=list)
    capsule: CapsuleRoll | None = None
    zeroed: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    expected_value: float = 0.0
    expected_weight: float = 0.0

    @property
    def rank_category(self) -> str:
        return rank_category_death(self.rank)


@dataclass
class Loadout:
    slot1: str | None = None
    slot2: str | None = None
    backpack: list[str] = field(default_factory=list)

    def weapons(self) -> list[tuple[str, str]]:
        """Return unique (source, section) pairs, slots first."""
        result: list[tuple[str, str]] = []
        seen: set[str] = set()
        for source, section in (("slot1", self.slot1), ("slot2", self.slot2)):
            if section and section not in seen:
                seen.add(section)
                result.append((source, section))
        for section in self.backpack:
            if section and section not in seen:
                seen.add(section)
                result.append(("backpack", section))
        return result


def _prob_at_least_one(chance: float, dist: dict[int, float]) -> float:
    if chance <= 0:
        return 0.0
    if chance >= 1:
        return 1.0
    result = 0.0
    for rolls, p in dist.items():
        if rolls <= 0:
            continue
        result += p * (1.0 - (1.0 - chance) ** rolls)
    return result


def _expected_count(chance: float, dist: dict[int, float]) -> float:
    if chance <= 0:
        return 0.0
    return sum(p * max(0, rolls) * min(1.0, chance) for rolls, p in dist.items())


def compute_ordinary(
    cfg: DeathConfig,
    db: ItemDB,
    community: str,
    level: str,
    difficulty: int,
    report: LootReport,
) -> None:
    table = cfg.community_table(community)
    for section, raw_chance in table.items():
        if section in cfg.ammo_sections:
            continue
        counts = cfg.count_range(difficulty, section)
        if counts is None:
            report.zeroed.append((section, "нет записи в item_count_*"))
            continue
        mult = cfg.level_multiplier(level, section)
        if mult <= 0:
            report.zeroed.append((section, "множитель уровня = 0"))
            continue
        if mult == 1.0:
            dist = count_distribution(counts.min, counts.max)
        else:
            # level multipliers in the config are 0/1, but keep the general path
            dist = count_distribution(counts.min * mult, counts.max * mult)
        chance = max(0.0, raw_chance)
        # create_items uses math.random(1000) <= (1000 * value).
        # math.random(1000) returns 1..1000, so a value below 0.001 never triggers.
        effective = min(1.0, math.floor(chance * 1000.0) / 1000.0)
        roll = OrdinaryRoll(
            section=section,
            chance=effective,
            raw_chance=chance,
            count_min=counts.min * mult,
            count_max=counts.max * mult,
            level_multiplier=mult,
            expected_count=_expected_count(effective, dist),
            p_at_least_one=_prob_at_least_one(effective, dist),
            count_dist=dist,
        )
        report.ordinary.append(roll)

    report.ordinary.sort(key=lambda r: (-r.p_at_least_one, r.section))


def _ammo_count_dist(cfg: DeathConfig, difficulty: int, section: str) -> dict[int, float] | None:
    counts = cfg.count_range(difficulty, section)
    if counts is None:
        return None
    return count_distribution(counts.min, counts.max)


def _ammo_type_roll(
    cfg: DeathConfig,
    db: ItemDB,
    section: str,
    p_primary: float,
    p_second: float,
    p_call: float,
    difficulty: int,
    count_mult: float,
    second_mult: float,
) -> AmmoTypeRoll | None:
    raw = _ammo_count_dist(cfg, difficulty, section)
    if raw is None:
        return None
    diff = cfg.difficulty_multiplier(difficulty)
    boxes = db.box_size(section)
    d_primary = _rounds_distribution(raw, count_mult, diff)
    d_second = _rounds_distribution(raw, count_mult * second_mult, diff)
    e_primary_rounds = _expected_rolls(d_primary)
    e_second_rounds = _expected_rolls(d_second)
    e_primary_boxes = sum(p * math.ceil(n / boxes) for n, p in d_primary.items())
    e_second_boxes = sum(p * math.ceil(n / boxes) for n, p in d_second.items())
    p_any = p_call * (p_primary + p_second)
    e_rounds = p_call * (p_primary * e_primary_rounds + p_second * e_second_rounds)
    e_boxes = p_call * (p_primary * e_primary_boxes + p_second * e_second_boxes)
    primary_counts = list(d_primary)
    second_counts = list(d_second)
    return AmmoTypeRoll(
        section=section,
        p_primary=p_primary,
        p_second=p_second,
        p_any=p_any,
        count_min=min(primary_counts) if primary_counts else 0,
        count_max=max(primary_counts) if primary_counts else 0,
        second_count_min=min(second_counts) if second_counts else 0,
        second_count_max=max(second_counts) if second_counts else 0,
        expected_rounds=e_rounds,
        expected_boxes=e_boxes,
        box_size=boxes,
    )


def compute_ammo(
    cfg: DeathConfig,
    db: ItemDB,
    community: str,
    rank: float,
    difficulty: int,
    loadout: Loadout,
    report: LootReport,
) -> None:
    table = cfg.community_table(community)
    rank_cat = rank_category_death(rank)
    second_chance = cfg.ammo_drop.get("second_type_chance", 0.25)
    second_mult = cfg.ammo_drop.get("second_type_count_mult", 0.5)
    inv_chance = cfg.ammo_drop.get("inventory_weapon_ammo_chance", 0.2)
    inv_mult = cfg.ammo_drop.get("inventory_ammo_count_mult", 0.5)

    for source, weapon in loadout.weapons():
        p_call = inv_chance if source == "backpack" else 1.0
        count_mult = inv_mult if source == "backpack" else 1.0
        roll = WeaponAmmoRoll(weapon=weapon, source=source, p_call=p_call,
                              mag_size=db.ammo_mag_size(weapon))
        if weapon in cfg.ammo_exclude:
            roll.warnings.append("ствол в ammo_drop_exclude (нож/бинокль)")
            report.ammo.append(roll)
            continue
        if roll.mag_size <= 0:
            roll.warnings.append("нет ammo_mag_size")
            report.ammo.append(roll)
            continue
        ammo_class = []
        for sec in db.ammo_class(weapon):
            if sec not in ammo_class:
                ammo_class.append(sec)
        candidates = [sec for sec in ammo_class if sec in cfg.ammo_sections and sec in table]
        if not candidates:
            roll.warnings.append("нет кандидатов ammo_class ∩ ammo_sections ∩ таблица фракции")
            report.ammo.append(roll)
            continue

        weights = []
        for sec in candidates:
            base = cfg.ammo_base.get(sec, 0.5)
            rank_mod = cfg.rank_multiplier(rank_cat, sec)
            weights.append(base * rank_mod)
        total = sum(weights)
        if total <= 0:
            roll.warnings.append("суммарный вес патронов = 0; используется равномерный выбор")
            weights = [1.0] * len(candidates)
            total = float(len(candidates))
        p_primary = [w / total for w in weights]

        # second type: 25% chance, chosen from the remaining candidates
        p_second = [0.0] * len(candidates)
        if len(candidates) > 1:
            for i in range(len(candidates)):
                others = [j for j in range(len(candidates)) if j != i]
                for j in others:
                    if len(others) == 1:
                        p_j = 1.0
                    else:
                        wsum = sum(weights[k] for k in others)
                        p_j = weights[j] / wsum if wsum > 0 else 1.0 / len(others)
                    p_second[j] += second_chance * p_primary[i] * p_j

        for i, sec in enumerate(candidates):
            type_roll = _ammo_type_roll(
                cfg, db, sec, p_primary[i], p_second[i], p_call,
                difficulty, count_mult, second_mult,
            )
            if type_roll is None:
                roll.warnings.append(f"нет item_count_* для {sec}")
                continue
            roll.candidates.append(type_roll)
        roll.candidates.sort(key=lambda t: (-t.p_any, t.section))
        report.ammo.append(roll)


def compute_capsule(
    cfg: DeathConfig,
    community: str,
    rank: float,
    report: LootReport,
) -> None:
    capsule_roll = next((r for r in report.ordinary if r.section == "capsule_rone"), None)
    if capsule_roll is None:
        return
    rank_cat = rank_category_death(rank)
    settings = cfg.capsule.get(rank_cat)
    if not settings:
        return
    chance = float(settings.get("chance", 0.0))
    max_arts = int(settings.get("max_artefacts", 0.0))
    if chance <= 0 or max_arts <= 0:
        return
    p_item = capsule_roll.chance
    expected = sum(
        prob * n * p_item * max_arts * chance
        for n, prob in capsule_roll.count_dist.items()
        if n > 0
    )
    p_none = 0.0
    for n, prob in capsule_roll.count_dist.items():
        if n <= 0:
            p_none += prob
            continue
        for k in range(n + 1):
            pk = math.comb(n, k) * (p_item ** k) * ((1.0 - p_item) ** (n - k))
            p_none += prob * pk * ((1.0 - chance) ** (max_arts * k))
    p_at_least_one = 1.0 - p_none
    report.capsule = CapsuleRoll(
        section="capsule_rone",
        p_spawn=capsule_roll.p_at_least_one,
        rank_category=rank_cat,
        artefact_chance=chance,
        max_artefacts=max_arts,
        p_at_least_one_artefact=p_at_least_one,
        expected_artefacts=expected,
        artefacts=list(cfg.capsule_arts),
    )


def _average_artefact_value(db: ItemDB, cfg: DeathConfig) -> tuple[float, float]:
    if not cfg.capsule_arts:
        return 0.0, 0.0
    costs = [db.cost(s) for s in cfg.capsule_arts]
    weights = [db.weight(s) for s in cfg.capsule_arts]
    return sum(costs) / len(costs), sum(weights) / len(weights)


def compute_totals(cfg: DeathConfig, db: ItemDB, report: LootReport) -> None:
    value = 0.0
    weight = 0.0
    for roll in report.ordinary:
        value += roll.expected_count * db.cost(roll.section)
        weight += roll.expected_count * db.weight(roll.section)
    for weapon in report.ammo:
        for ammo in weapon.candidates:
            value += ammo.expected_boxes * db.cost(ammo.section)
            weight += ammo.expected_boxes * db.weight(ammo.section)
    if report.capsule:
        avg_cost, avg_weight = _average_artefact_value(db, cfg)
        value += report.capsule.expected_artefacts * avg_cost
        weight += report.capsule.expected_artefacts * avg_weight
    report.expected_value = value
    report.expected_weight = weight


def build_report(
    cfg: DeathConfig,
    db: ItemDB,
    community: str,
    rank: float,
    level: str,
    difficulty: int,
    loadout: Loadout,
) -> LootReport:
    report = LootReport(community=community, rank=rank, level=level, difficulty=difficulty)
    compute_ordinary(cfg, db, community, level, difficulty, report)
    compute_ammo(cfg, db, community, rank, difficulty, loadout, report)
    compute_capsule(cfg, community, rank, report)
    compute_totals(cfg, db, report)
    if community not in cfg.communities or not cfg.communities[community]:
        report.warnings.append(f"у фракции '{community}' нет таблицы лута")
    if level not in cfg.levels:
        report.warnings.append(f"у уровня '{level}' нет секции множителей; используется [default]")
    return report


# ---------------------------------------------------------------------------
# starting inventory / keep_item statuses
# ---------------------------------------------------------------------------
@dataclass
class InventoryEntry:
    section: str
    source: str                  # profile / pda / weapon / quest
    count: int = 1
    chance: float = 1.0
    condition: float = 1.0
    status: str = "kept"         # kept / kept_condition / removed_deferred / respawned
    note: str = ""


def classify_keep_status(
    section: str,
    community: str,
    db: ItemDB,
    cfg: DeathConfig,
    intended: bool = False,
) -> tuple[str, str]:
    """Return (status, note) for an item present in the NPC inventory at death."""
    if section in cfg.keep_items:
        return "kept", "always_keep_item"
    if section in cfg.ammo_sections:
        if community.lower() == "trader":
            return "removed_deferred", "патроны удаляются; у торговца не пересоздаются"
        return "removed_deferred", "патроны удаляются и спавнятся заново"
    if section in cfg.food_sections:
        return "removed_deferred", "еда/части монстров удаляются и спавнятся заново"
    if section in PDA_REMOVE:
        return "removed_deferred", "явное удаление в keep_item"
    cls = db.class_name(section)
    if cls in MEDKIT_CLASSES or section.startswith("medkit"):
        return ("removed_deferred", "медицина: 80% удаляется") if not intended else ("removed_deferred", "80%")
    if community.lower() == "trader":
        return "removed_deferred", "у торговца удаляется всё"
    if section == "device_torch":
        return "kept_condition", "condition 36–60%; 2.5% — 88–100%"
    if section.startswith("detector_"):
        return "removed_deferred", "детекторы удаляются и спавнятся заново с condition 6–85%"
    if cls in OUTFIT_CLASSES or section.endswith("_outfit"):
        return "kept_condition", "condition 36–50%; exo 16–20%; olr_npc_eqp может заменить visual и удалить предмет"
    if db.ammo_mag_size(section) > 0 or cls.startswith("wp_"):
        return "kept_condition", "оружие: condition 56–70% (2% — 89–100%)"
    if intended:
        return "removed_deferred", "return false (в движке не удаляется)"
    return "kept", "остаётся (return false игнорируется)"
