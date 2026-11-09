"""Monte-Carlo simulation of death_manager loot generation."""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field

from .death_config import DeathConfig
from .death_model import Loadout, rank_category_death
from .item_db import ItemDB


@dataclass
class SimulationResult:
    n: int = 0
    elapsed: float = 0.0
    runs_with: dict[str, int] = field(default_factory=dict)
    total: dict[str, int] = field(default_factory=dict)
    max_count: dict[str, int] = field(default_factory=dict)
    rounds: dict[str, int] = field(default_factory=dict)
    artefact_runs: int = 0
    artefact_total: int = 0
    total_value: list[float] = field(default_factory=list)
    total_weight: list[float] = field(default_factory=list)
    total_items: list[int] = field(default_factory=list)

    def empirical_chance(self, section: str) -> float:
        return self.runs_with.get(section, 0) / self.n if self.n else 0.0

    def mean_count(self, section: str) -> float:
        return self.total.get(section, 0) / self.n if self.n else 0.0


def _lua_rand_int(rng: random.Random, lo: float, hi: float) -> int:
    """LuaJIT math.random(m, n) -> m + floor(r * (n - m + 1))."""
    if hi < lo:
        return 0
    span = hi - lo + 1.0
    return int(math.floor(lo + rng.random() * span))


def _weighted_choice(rng: random.Random, sections: list[str], weights: list[float]) -> str | None:
    if not sections:
        return None
    total = sum(weights)
    if total <= 0:
        return None
    roll = rng.random() * total
    current = 0.0
    for section, weight in zip(sections, weights):
        current += weight
        if roll < current:
            return section
    return sections[-1]


def simulate(
    cfg: DeathConfig,
    db: ItemDB,
    community: str,
    rank: float,
    level: str,
    difficulty: int,
    loadout: Loadout,
    n: int = 5000,
    seed: int | None = None,
) -> SimulationResult:
    rng = random.Random(seed)
    started = time.perf_counter()
    result = SimulationResult(n=n)
    table = cfg.community_table(community)
    diff_mult = cfg.difficulty_multiplier(difficulty)
    second_chance = cfg.ammo_drop.get("second_type_chance", 0.25)
    second_mult = cfg.ammo_drop.get("second_type_count_mult", 0.5)
    inv_chance = cfg.ammo_drop.get("inventory_weapon_ammo_chance", 0.2)
    inv_mult = cfg.ammo_drop.get("inventory_ammo_count_mult", 0.5)
    rank_cat = rank_category_death(rank)

    ordinary_sections: list[tuple[str, float, float, float]] = []
    for section, raw_chance in table.items():
        if section in cfg.ammo_sections:
            continue
        counts = cfg.count_range(difficulty, section)
        if counts is None:
            continue
        mult = cfg.level_multiplier(level, section)
        if mult <= 0:
            continue
        threshold = int(math.floor(max(0.0, raw_chance) * 1000.0))
        ordinary_sections.append((section, counts.min, counts.max, mult, threshold))  # type: ignore[arg-type]

    weapons = []
    for source, weapon in loadout.weapons():
        if weapon in cfg.ammo_exclude or db.ammo_mag_size(weapon) <= 0:
            continue
        candidate_list = []
        for sec in db.ammo_class(weapon):
            if sec in cfg.ammo_sections and sec in table and sec not in candidate_list:
                candidate_list.append(sec)
        if not candidate_list:
            continue
        weights = [
            cfg.ammo_base.get(sec, 0.5) * cfg.rank_multiplier(rank_cat, sec)
            for sec in candidate_list
        ]
        if sum(weights) <= 0:
            continue
        weapons.append((source, weapon, candidate_list, weights))

    capsule_entries = [e for e in ordinary_sections if e[0] == "capsule_rone"]
    capsule_settings = cfg.capsule.get(rank_cat, {})
    capsule_chance = float(capsule_settings.get("chance", 0.0))
    capsule_max = int(capsule_settings.get("max_artefacts", 0.0))

    for _run in range(n):
        counts: dict[str, int] = {}
        run_rounds: dict[str, int] = {}

        # ordinary items
        for section, lo, hi, mult, threshold in ordinary_sections:
            amount = _lua_rand_int(rng, lo * mult, hi * mult)
            if amount <= 0:
                continue
            hit = 0
            for _i in range(amount):
                if rng.randint(1, 1000) <= threshold:
                    hit += 1
            if hit:
                counts[section] = counts.get(section, 0) + hit

        # capsule contents
        capsules = counts.get("capsule_rone", 0)
        artefacts = 0
        if capsules and capsule_chance > 0 and capsule_max > 0 and cfg.capsule_arts:
            for _c in range(capsules):
                for _i in range(capsule_max):
                    if rng.random() <= capsule_chance:
                        artefacts += 1
                        art = cfg.capsule_arts[rng.randrange(len(cfg.capsule_arts))]
                        counts[art] = counts.get(art, 0) + 1
        if artefacts:
            result.artefact_runs += 1
            result.artefact_total += artefacts

        # ammo
        for source, weapon, candidates, weights in weapons:
            p_call = inv_chance if source == "backpack" else 1.0
            if rng.random() > p_call:
                continue
            count_mult = inv_mult if source == "backpack" else 1.0
            primary = _weighted_choice(rng, candidates, weights)
            if primary is None:
                continue
            raw = cfg.count_range(difficulty, primary)
            if raw is not None:
                base = _lua_rand_int(rng, raw.min, raw.max)
                n1 = max(1, math.floor(base * count_mult))
                n2 = max(1, math.floor(n1 * diff_mult))
                rounds_primary = n2
                run_rounds[primary] = run_rounds.get(primary, 0) + rounds_primary
                boxes = math.ceil(n2 / db.box_size(primary))
                counts[primary] = counts.get(primary, 0) + boxes
            if len(candidates) > 1 and rng.random() <= second_chance:
                remaining = [c for c in candidates if c != primary]
                rem_weights = [w for c, w in zip(candidates, weights) if c != primary]
                second = _weighted_choice(rng, remaining, rem_weights)
                if second:
                    raw2 = cfg.count_range(difficulty, second)
                    if raw2 is not None:
                        base2 = _lua_rand_int(rng, raw2.min, raw2.max)
                        n1 = max(1, math.floor(base2 * count_mult * second_mult))
                        n2 = max(1, math.floor(n1 * diff_mult))
                        run_rounds[second] = run_rounds.get(second, 0) + n2
                        boxes = math.ceil(n2 / db.box_size(second))
                        counts[second] = counts.get(second, 0) + boxes

        # accumulate
        total_items = 0
        value = 0.0
        weight = 0.0
        for section, amount in counts.items():
            total_items += amount
            result.total[section] = result.total.get(section, 0) + amount
            result.runs_with[section] = result.runs_with.get(section, 0) + 1
            result.max_count[section] = max(result.max_count.get(section, 0), amount)
            value += amount * db.cost(section)
            weight += amount * db.weight(section)
        for section, rounds in run_rounds.items():
            result.rounds[section] = result.rounds.get(section, 0) + rounds
        result.total_items.append(total_items)
        result.total_value.append(value)
        result.total_weight.append(weight)

    result.elapsed = time.perf_counter() - started
    return result
