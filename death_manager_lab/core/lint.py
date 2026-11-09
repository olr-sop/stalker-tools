"""Static checks for death_manager configs and olr_newnpc_eqp tables."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import paths
from .death_config import DeathConfig, DIFFICULTY_NAMES, RANK_CATEGORIES
from .equipment import EquipmentModel
from .item_db import ItemDB
from .lua_tables import LuaTable
from .profiles import ProfileDB


@dataclass
class Issue:
    severity: str          # error / warning / info
    category: str
    message: str
    file: str = ""
    section: str = ""
    key: str = ""


SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


def _level_sections() -> set[str]:
    try:
        names = {p.name for p in (paths.GAMEDATA_DIR / "levels").iterdir() if p.is_dir()}
    except OSError:
        names = set()
    # game_levels.ltx
    try:
        from .xray_ini import XRayIni
        ini = XRayIni(paths.CONFIG_DIR).load_abs(paths.GAME_LEVELS_LTX)
        for sec_name in ini.sections:
            if sec_name.startswith("level"):
                val = ini.get(sec_name, "name")
                if val:
                    names.add(val)
    except Exception:  # noqa: BLE001
        pass
    return names


def _yield_weapon_list(table_name: str, faction: str, rank: str, rank_table: LuaTable):
    for list_name in ("first", "second", "knife"):
        raw = rank_table.get(list_name)
        if not isinstance(raw, LuaTable):
            continue
        for entry in raw.array:
            if not isinstance(entry, LuaTable):
                continue
            section = entry.get("section")
            prob = entry.get("prob", 0.0)
            if section:
                yield table_name, faction, rank, list_name, str(section), prob


def _iter_weapon_entries(eqp: EquipmentModel):
    """Yield (table_name, faction, rank, list_name, section, prob)."""
    for table_name, table in (
        ("weapon_tables", eqp.weapon_tables),
        ("weapon_tables_sniper", eqp.sniper),
        ("weapon_tables_specnaz", eqp.specnaz),
    ):
        if not isinstance(table, LuaTable):
            continue
        if table_name == "weapon_tables":
            for faction, faction_table in table.map.items():
                if not isinstance(faction_table, LuaTable):
                    continue
                for rank, rank_table in faction_table.map.items():
                    if isinstance(rank_table, LuaTable):
                        yield from _yield_weapon_list(table_name, faction, rank, rank_table)
        else:
            for rank, rank_table in table.map.items():
                if isinstance(rank_table, LuaTable):
                    yield from _yield_weapon_list(table_name, table_name, rank, rank_table)


def lint_all(
    cfg: DeathConfig,
    db: ItemDB,
    eqp: EquipmentModel,
    profile_db: ProfileDB | None = None,
) -> list[Issue]:
    issues: list[Issue] = []

    def add(severity: str, category: str, message: str, **kwargs) -> None:
        issues.append(Issue(severity=severity, category=category, message=message, **kwargs))

    # ---------------------------------------------------------------- sections
    count_sections = set()
    for difficulty in range(4):
        count_sections.update(cfg.counts.get(difficulty, {}).keys())

    for section in sorted(count_sections):
        if not db.exists(section):
            add(
                "error", "missing_section",
                f"секция '{section}' есть в item_count_*, но отсутствует в system.ltx",
                file="misc/death_items_count.ltx", section=section,
            )

    for community, table in cfg.communities.items():
        if not table:
            if community == "trader":
                add("info", "empty_community",
                    "у торговца намеренно пустая таблица: лут не генерируется",
                    file="misc/death_items_by_communities.ltx", section=community)
            else:
                add("warning", "empty_community",
                    f"у фракции '{community}' нет таблицы лута",
                    file="misc/death_items_by_communities.ltx", section=community)
            continue
        for section in sorted(table):
            if not db.exists(section):
                add(
                    "error", "missing_section",
                    f"секция '{section}' из таблицы фракции '{community}' отсутствует в system.ltx",
                    file="misc/death_items_by_communities.ltx", section=community, key=section,
                )
            if section not in count_sections:
                add(
                    "warning", "no_count",
                    f"'{section}' есть в таблице '{community}', но нет в item_count_*",
                    file="misc/death_items_by_communities.ltx", section=community, key=section,
                )
            try:
                prob = float(table[section])
            except ValueError:
                add("error", "bad_value", f"'{section}' = '{table[section]}' — не число",
                    file="misc/death_items_by_communities.ltx", section=community, key=section)
                continue
            if prob < 0 or prob > 1:
                add("warning", "bad_chance",
                    f"'{community}': '{section}' = {prob} вне диапазона 0..1",
                    file="misc/death_items_by_communities.ltx", section=community, key=section)
            elif 0 < prob < 0.001:
                sec = cfg.ini.section(community)
                if sec is not None and section in sec.own:
                    add("error", "chance_below_tick",
                        f"'{community}': '{section}' = {prob} — меньше 0.001; "
                        f"math.random(1000) никогда не сработает (эффективный шанс 0)",
                        file="misc/death_items_by_communities.ltx", section=community, key=section)

    # ---------------------------------------------------------------- levels
    default_table = cfg.levels.get("default", {})
    for section in sorted(count_sections):
        if section not in default_table and db.exists(section):
            add(
                "error", "zero_level_multiplier",
                f"'{section}' есть в item_count_*, но отсутствует в [default] — множитель 0, предмет никогда не выпадет",
                file="misc/death_items_by_levels.ltx", section="default", key=section,
            )
    for level, table in cfg.levels.items():
        if level == "default":
            continue
        for section, value in table.items():
            if value not in (0.0, 1.0):
                add(
                    "info", "fractional_multiplier",
                    f"[{level}] '{section}' = {value}; дробный множитель даёт дробное количество (for i=1,n выполнится floor(n) раз)",
                    file="misc/death_items_by_levels.ltx", section=level, key=section,
                )

    known_levels = _level_sections()
    for level in cfg.levels:
        if level != "default" and known_levels and level not in known_levels:
            add(
                "info", "unknown_level",
                f"секция уровня '[{level}]' не найдена среди gamedata/levels или game_levels.ltx",
                file="misc/death_items_by_levels.ltx", section=level,
            )

    # ---------------------------------------------------------------- lists
    for section in cfg.keep_items:
        if not db.exists(section):
            add("error", "missing_section", f"keep_items: секции '{section}' нет в system.ltx",
                file="misc/death_generic.ltx", section="keep_items", key=section)
    for section in cfg.ammo_sections:
        if not db.exists(section):
            add("error", "missing_section", f"ammo_sections: секции '{section}' нет в system.ltx",
                file="misc/death_generic.ltx", section="ammo_sections", key=section)
        elif db.box_size(section, default=0) <= 0:
            add("warning", "no_box_size", f"ammo_sections: у '{section}' нет box_size",
                file="misc/death_generic.ltx", section="ammo_sections", key=section)
    for section in cfg.ammo_exclude:
        if not db.exists(section):
            add("warning", "missing_section", f"ammo_drop_exclude: секции '{section}' нет в system.ltx",
                file="misc/death_generic.ltx", section="ammo_drop_exclude", key=section)

    # keep_items that are ammo sections never get the ammo respawn logic
    for section in sorted(set(cfg.keep_items) & set(cfg.ammo_sections)):
        add("warning", "keep_and_ammo",
            f"'{section}' одновременно в keep_items и ammo_sections: патроны не будут удалены/пересозданы",
            file="misc/death_generic.ltx", section="keep_items", key=section)

    # ---------------------------------------------------------------- food / condition
    stalker_table = cfg.communities.get("stalker", {})
    for section in cfg.food_sections:
        if not db.exists(section):
            add("error", "missing_section", f"food_sections: секции '{section}' нет в system.ltx",
                file="misc/death_generic.ltx", section="food_sections", key=section)
        if section not in count_sections:
            add("warning", "no_count", f"'{section}' есть в food_sections, но нет в item_count_*",
                file="misc/death_generic.ltx", section="food_sections", key=section)
        if section not in default_table:
            add("error", "zero_level_multiplier",
                f"'{section}' есть в food_sections, но нет в [default] — не выпадет",
                file="misc/death_items_by_levels.ltx", section="default", key=section)
        if section not in stalker_table:
            add("warning", "no_stalker_chance",
                f"'{section}' есть в food_sections, но нет в [stalker] — не выпадет",
                file="misc/death_items_by_communities.ltx", section="stalker", key=section)
        if section in cfg.keep_items:
            add("warning", "food_and_keep",
                f"'{section}' одновременно в food_sections и keep_items: удаление не сработает",
                file="misc/death_generic.ltx", section="food_sections", key=section)

    for section, (lo, hi) in cfg.item_condition.items():
        if not db.exists(section):
            add("error", "missing_section", f"item_condition: секции '{section}' нет в system.ltx",
                file="misc/death_generic.ltx", section="item_condition", key=section)
        if lo < 0 or hi > 100 or lo > hi:
            add("warning", "bad_condition",
                f"item_condition: '{section}' = {lo:g},{hi:g} вне 0..100 или min > max",
                file="misc/death_generic.ltx", section="item_condition", key=section)

    # Unique ammo that is deliberately never spawned from corpses.
    ammo_no_spawn_allowed = {"ammo_7.62x54_7h14_anom", "ammo_psy"}
    for section in cfg.ammo_sections:
        if section in ammo_no_spawn_allowed:
            continue
        if section not in count_sections:
            add("warning", "no_count",
                f"ammo_sections: '{section}' нет в item_count_* — count_by_level пуст",
                file="misc/death_generic.ltx", section="ammo_sections", key=section)
        if section not in default_table:
            add("warning", "zero_level_multiplier",
                f"ammo_sections: '{section}' нет в [default] — множитель 0",
                file="misc/death_items_by_levels.ltx", section="default", key=section)
        if section not in stalker_table:
            add("warning", "no_stalker_chance",
                f"ammo_sections: '{section}' нет в [stalker] — не будет кандидатом",
                file="misc/death_items_by_communities.ltx", section="stalker", key=section)

    # Detectors are deleted and respawned via [item_condition]; they must be reachable.
    if "detector_elite" in cfg.keep_items:
        add("warning", "detector_in_keep",
            "detector_elite в keep_items: удаление и спавн с износом не будут работать",
            file="misc/death_generic.ltx", section="keep_items", key="detector_elite")
    for section in ("detector_simple", "detector_advances", "detector_elite"):
        if section in count_sections and section not in default_table:
            add("warning", "zero_level_multiplier",
                f"'{section}' есть в item_count_*, но нет в [default] — не выпадет",
                file="misc/death_items_by_levels.ltx", section="default", key=section)
        if section in count_sections and section not in stalker_table:
            add("warning", "no_stalker_chance",
                f"'{section}' есть в item_count_*, но нет в [stalker] — не выпадет",
                file="misc/death_items_by_communities.ltx", section="stalker", key=section)

    # ---------------------------------------------------------------- ammo
    for section, value in cfg.ammo_base.items():
        if not (0.0 <= value <= 1.0):
            add("warning", "bad_chance", f"ammo_base_multiplier: '{section}' = {value} вне 0..1",
                file="misc/death_generic.ltx", section="ammo_base_multiplier", key=section)
    for rank in RANK_CATEGORIES:
        for (rc, section), value in cfg.rank_mults.items():
            if rc == rank and not (0.0 <= value <= 2.0):
                add("info", "bad_chance", f"rank_{rank}: '{section}' = {value}",
                    file="misc/death_generic.ltx", section=f"rank_{rank}", key=section)

    # Zero weight now means "never spawns": select_ammo_type_for_weapon filters
    # zero-weight candidates and returns nil when no positive weight remains.
    for (rank, sec), val in cfg.rank_mults.items():
        if val == 0.0:
            add("info", "zero_rank_weight",
                f"ammo '{sec}' имеет вес 0 у {rank}: не выпадает ни основным, ни вторым типом",
                file="misc/death_generic.ltx", section=f"rank_{rank}", key=sec)

    # ---------------------------------------------------------------- weapons
    seen_weapons: set[str] = set()
    for table_name, faction, rank, list_name, section, prob in _iter_weapon_entries(eqp):
        seen_weapons.add(section)
        if not db.exists(section):
            add("error", "weapon_missing",
                f"{table_name}.{faction}.{rank}.{list_name}: секции '{section}' нет в system.ltx",
                file="scripts/olr_newnpc_eqp.script", section=section)
            continue
        if db.ammo_mag_size(section) <= 0 and section not in cfg.ammo_exclude:
            add("warning", "weapon_no_mag",
                f"'{section}' в {table_name}.{faction}.{rank}.{list_name}: нет ammo_mag_size",
                file="scripts/olr_newnpc_eqp.script", section=section)
        if not db.ammo_class(section) and section not in cfg.ammo_exclude:
            add("warning", "weapon_no_ammo", f"'{section}': нет ammo_class",
                file="scripts/olr_newnpc_eqp.script", section=section)
        ammo_classes = db.ammo_class(section)
        if ammo_classes and section not in cfg.ammo_exclude:
            if ammo_classes[0] not in cfg.ammo_sections:
                add("warning", "start_ammo_kept",
                    f"'{section}': первый ammo_class '{ammo_classes[0]}' не в ammo_sections — "
                    f"стартовые патроны останутся в трупе и не будут пересозданы",
                    file="scripts/olr_newnpc_eqp.script", section=section)
            if not any(ammo in cfg.ammo_sections for ammo in ammo_classes):
                add("warning", "no_respawn_ammo",
                    f"'{section}': ни один ammo_class не в ammo_sections — death_manager не даст патронов",
                    file="scripts/olr_newnpc_eqp.script", section=section)
        try:
            prob_f = float(prob)
        except (TypeError, ValueError):
            add("error", "bad_value", f"'{section}': prob = '{prob}' — не число",
                file="scripts/olr_newnpc_eqp.script", section=section)
        else:
            if prob_f < 0:
                add("warning", "bad_chance", f"'{section}': отрицательный prob {prob_f}",
                    file="scripts/olr_newnpc_eqp.script", section=section)

    # second_chance sanity
    for table_name, table in (
        ("weapon_tables", eqp.weapon_tables),
        ("weapon_tables_sniper", eqp.sniper),
        ("weapon_tables_specnaz", eqp.specnaz),
    ):
        if not isinstance(table, LuaTable):
            continue
        if table_name == "weapon_tables":
            rank_tables = [
                (faction, rank, rt)
                for faction, ft in table.map.items() if isinstance(ft, LuaTable)
                for rank, rt in ft.map.items() if isinstance(rt, LuaTable)
            ]
        else:
            rank_tables = [(table_name, rank, rt) for rank, rt in table.map.items() if isinstance(rt, LuaTable)]
        for faction, rank, rank_table in rank_tables:
            sc = rank_table.get("second_chance", 1.0)
            try:
                scf = float(sc)
            except (TypeError, ValueError):
                add("error", "bad_value", f"{table_name}.{faction}.{rank}.second_chance = {sc!r}",
                    file="scripts/olr_newnpc_eqp.script")
                continue
            if not (0.0 <= scf <= 1.0):
                add("warning", "bad_chance",
                    f"{table_name}.{faction}.{rank}.second_chance = {scf} вне 0..1",
                    file="scripts/olr_newnpc_eqp.script")

    # duplicate entries per faction/rank/list
    from collections import Counter
    dup_counter = Counter(
        (table_name, faction, rank, list_name, section)
        for table_name, faction, rank, list_name, section, _prob in _iter_weapon_entries(eqp)
    )
    for (table_name, faction, rank, list_name, section), count in dup_counter.items():
        if count > 1:
            add("warning", "duplicate_weapon",
                f"{table_name}.{faction}.{rank}.{list_name}: '{section}' встречается {count} раза — веса суммируются",
                file="scripts/olr_newnpc_eqp.script", section=section)

    # faction groups
    for community, faction in eqp.faction_groups.items():
        if not isinstance(eqp.weapon_tables.get(faction), LuaTable):
            add("error", "bad_faction",
                f"faction_groups['{community}'] = '{faction}', но такой таблицы в weapon_tables нет",
                file="scripts/olr_newnpc_eqp.script", section=community)

    # ---------------------------------------------------------------- capsules
    if not db.exists("capsule_rone"):
        add("error", "missing_section", "нет секции capsule_rone", file="misc/devices.ltx", section="capsule_rone")
    if not cfg.capsule_arts:
        add("error", "capsule_arts", "capsule_rone: пустой или отсутствующий suitable_arts",
            file="misc/devices.ltx", section="capsule_rone", key="suitable_arts")
    for rank in RANK_CATEGORIES:
        if rank not in cfg.capsule:
            add("warning", "capsule_rank", f"нет секции capsule_{rank}", file="misc/death_generic.ltx")
            continue
        chance = cfg.capsule[rank].get("chance", 0.0)
        if not (0.0 <= chance <= 1.0):
            add("warning", "bad_chance", f"capsule_{rank}.chance = {chance} вне 0..1",
                file="misc/death_generic.ltx", section=f"capsule_{rank}")

    # ---------------------------------------------------------------- profiles
    if profile_db is not None:
        for prof in profile_db.all_profiles():
            for entry in prof.supplies:
                if entry.section and not db.exists(entry.section):
                    add("warning", "supply_missing",
                        f"профиль '{prof.id}': секции '{entry.section}' нет в system.ltx",
                        file=prof.source_file, section=prof.id)
                if entry.prob <= 0:
                    add("info", "supply_zero_prob",
                        f"профиль '{prof.id}': '{entry.section}' prob=0 в C++ превращается в 1.0",
                        file=prof.source_file, section=prof.id)

    # ---------------------------------------------------------------- global notes
    # Indented #include in <supplies>: XML preprocessor only handles column-0 lines,
    # while CInifile ignores files without a [spawn] section.
    from .xray_ini import read_text_file
    gameplay = paths.CONFIG_DIR / "gameplay"
    if gameplay.exists():
        for xml_path in sorted(gameplay.rglob("*.xml")):
            try:
                xml_text, _enc = read_text_file(xml_path)
            except OSError:
                continue
            rel = str(xml_path.relative_to(paths.CONFIG_DIR)).replace("\\", "/")
            inside_supplies = False
            for idx, line in enumerate(xml_text.splitlines(), start=1):
                low = line.strip().lower()
                if "<supplies" in low:
                    inside_supplies = True
                if "</supplies" in low:
                    inside_supplies = False
                if re.match(r"^\s+#include", line):
                    add("warning", "indented_include",
                        "#include с отступом не разворачивается XML-парсером; все #include должны быть в первой колонке",
                        file=rel, section="", key=f"line {idx}")
                if inside_supplies and re.search(r"<actor_dialog\b", line, re.I):
                    add("warning", "actor_dialog_in_supplies",
                        "<actor_dialog> внутри <supplies> теряется; вынести после </supplies>",
                        file=rel, section="", key=f"line {idx}")

    add("info", "item_dependence_unused",
        "секция [item_dependence] не читается death_manager (только amk_offline_alife)",
        file="misc/death_generic.ltx", section="item_dependence")
    add("info", "ammo_table_prob_unused",
        "числа ammo_* в таблицах фракций — только фильтр 'секция разрешена', не вероятность",
        file="misc/death_items_by_communities.ltx")
    add("info", "keep_item_return_false",
        "keep_item возвращает false, но IterateInventory (functor<void>) возврат не проверяет; удаляются только schedule_release()",
        file="scripts/death_manager.script")

    issues.sort(key=lambda i: (SEVERITY_ORDER.get(i.severity, 9), i.category, i.section, i.message))
    return issues
