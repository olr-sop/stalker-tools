"""Entry point for the OLR death_manager lab."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Make `core`/`ui` (this tool) and `shared` (stalker_tools/shared) importable.
TOOL_DIR = Path(__file__).resolve().parent
STALKER_TOOLS_DIR = TOOL_DIR.parent
for _path in (TOOL_DIR, STALKER_TOOLS_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core import paths  # noqa: E402
from core.death_config import load_death_config  # noqa: E402
from core.death_model import Loadout, build_report  # noqa: E402
from core.equipment import EquipmentModel  # noqa: E402
from core.item_db import ItemDB  # noqa: E402
from core.lint import lint_all  # noqa: E402
from core.profiles import ProfileDB  # noqa: E402
from core.simulate import simulate  # noqa: E402
from shared.settings import load_settings  # noqa: E402


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def cmd_loot(args) -> None:
    db = ItemDB(args.config_dir)
    cfg = load_death_config(args.config_dir, item_db=db)
    loadout = Loadout(slot1=args.slot1, slot2=args.slot2, backpack=args.weapon or [])
    report = build_report(cfg, db, args.community, args.rank, args.level, args.difficulty, loadout)
    print(f"\n=== {report.community} / rank {report.rank:g} ({report.rank_category}) / "
          f"{report.level} / difficulty {report.difficulty} ===")
    print("\n-- обычный лут --")
    for roll in report.ordinary:
        print(f"{roll.section:28} raw={roll.raw_chance:.5f}  eff={roll.chance:.5f}  "
              f"n={roll.count_min:g}..{roll.count_max:g}  E={roll.expected_count:.3f}  "
              f"P>=1={roll.p_at_least_one * 100:6.2f}%")
    if report.zeroed:
        print("\n-- не спавнится --")
        for section, reason in report.zeroed:
            print(f"{section:28} {reason}")
    print("\n-- патроны --")
    for weapon in report.ammo:
        print(f"{weapon.source:8} {weapon.weapon:22} p_call={weapon.p_call:.2f}")
        for ammo in weapon.candidates:
            print(f"    {ammo.section:22} P(primary)={ammo.p_primary * 100:6.2f}%  "
                  f"P(second)={ammo.p_second * 100:6.2f}%  P(any)={ammo.p_any * 100:6.2f}%  "
                  f"count={ammo.count_min}..{ammo.count_max} "
                  f"(2nd {ammo.second_count_min}..{ammo.second_count_max})  "
                  f"rounds={ammo.expected_rounds:6.1f}  boxes={ammo.expected_boxes:5.2f}")
        for warning in weapon.warnings:
            print(f"    ! {warning}")
    if report.capsule:
        cap = report.capsule
        print("\n-- капсула --")
        print(f"{cap.section}: P(spawn)={cap.p_spawn * 100:.2f}%  rank={cap.rank_category}  "
              f"chance={cap.artefact_chance:.2f}  max={cap.max_artefacts}  "
              f"P(>=1 артефакт)={cap.p_at_least_one_artefact * 100:.3f}%  "
              f"E[артефактов]={cap.expected_artefacts:.4f}")
    print(f"\nОжидаемая стоимость: {report.expected_value:.1f}")
    print(f"Ожидаемый вес: {report.expected_weight:.2f} кг")
    for warning in report.warnings:
        print(f"! {warning}")


def cmd_lint(args) -> None:
    db = ItemDB(args.config_dir)
    cfg = load_death_config(args.config_dir, item_db=db)
    eqp = EquipmentModel(args.equipment_script)
    profiles = ProfileDB(db, args.config_dir)
    issues = lint_all(cfg, db, eqp, profiles)
    counts = {"error": 0, "warning": 0, "info": 0}
    for issue in issues:
        counts[issue.severity] = counts.get(issue.severity, 0) + 1
        print(f"[{issue.severity:7}] {issue.category:24} {issue.section:28} {issue.message}")
    print(f"\nВсего: {len(issues)}  (error={counts['error']}, warning={counts['warning']}, info={counts['info']})")


def cmd_spawn(args) -> None:
    db = ItemDB(args.config_dir)
    cfg = load_death_config(args.config_dir, item_db=db)
    eqp = EquipmentModel(args.equipment_script)
    profiles = ProfileDB(db, args.config_dir)
    if args.character:
        pool = profiles.pool_for_character(args.character)
        print(f"character '{args.character}': {len(pool)} профилей")
    else:
        pool = [profiles.profile(args.spawn_profile)] if args.spawn_profile else profiles.all_profiles()
        pool = [p for p in pool if p]
    for profile in pool:
        print(f"\n=== {profile.id} / {profile.community} / rank {profile.rank:g} ===")
        rank_weapons = eqp.rank_weapons(profile.community, profile.rank, profile.id)
        if rank_weapons:
            weapon_sections = []
            for list_name, choices in (
                ("first", rank_weapons.first),
                ("second", rank_weapons.second),
                ("knife", rank_weapons.knife),
            ):
                for choice in choices:
                    if choice.section not in weapon_sections:
                        weapon_sections.append(choice.section)
                    print(f"  {list_name:7} {choice.section:24} {choice.probability * 100:6.2f}%")
            print(f"  second_chance = {rank_weapons.second_chance * 100:.0f}%")
            shown_ammo: set[str] = set()
            for section in weapon_sections:
                if section in cfg.ammo_exclude:
                    continue
                ammo = eqp.start_ammo(section, db)
                if ammo and ammo.section not in shown_ammo:
                    shown_ammo.add(ammo.section)
                    print(f"  стартовые патроны {ammo.section}: {ammo.boxes_min}..{ammo.boxes_max} коробок "
                          f"({ammo.rounds_min}..{ammo.rounds_max} патронов)")
        print("  supplies:")
        for entry in profile.supplies:
            print(f"    {entry.section:24} count={entry.count} prob={entry.prob:.3f} "
                  f"P>=1={entry.p_at_least_one * 100:5.1f}%")


def cmd_sim(args) -> None:
    db = ItemDB(args.config_dir)
    cfg = load_death_config(args.config_dir, item_db=db)
    loadout = Loadout(slot1=args.slot1, slot2=args.slot2, backpack=args.weapon or [])
    result = simulate(cfg, db, args.community, args.rank, args.level, args.difficulty,
                      loadout, n=args.runs, seed=args.seed)
    print(f"{result.n} прогонов за {result.elapsed:.3f} c")
    for section in sorted(result.runs_with, key=lambda s: -result.runs_with[s]):
        print(f"{section:28} p={result.empirical_chance(section) * 100:6.2f}%  "
              f"mean={result.mean_count(section):6.3f}  max={result.max_count.get(section, 0)}")
    if result.total_value:
        print(f"средняя стоимость {sum(result.total_value) / len(result.total_value):.2f}")
        print(f"средний вес {sum(result.total_weight) / len(result.total_weight):.2f}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OLR death_manager lab")
    parser.add_argument("--config-dir", help="альтернативная папка gamedata/config")
    parser.add_argument("--icon-atlas", help="альтернативный DDS-атлас иконок")
    parser.add_argument("--equipment-script", help="альтернативный olr_newnpc_eqp.script")
    parser.add_argument("--cli", action="store_true", help="вывести таблицу лута в консоль")
    parser.add_argument("--lint", action="store_true", help="проверить конфиги и вывести замечания")
    parser.add_argument("--spawn-profile", help="показать supplies/оружие профиля")
    parser.add_argument("--character", help="показать пул профилей для character id")
    parser.add_argument("--sim", action="store_true", help="запустить Monte-Carlo")
    parser.add_argument("--runs", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--community", default="stalker")
    parser.add_argument("--rank", type=int, default=300)
    parser.add_argument("--level", default="l01_escape")
    parser.add_argument("--difficulty", type=int, default=1, choices=[0, 1, 2, 3])
    parser.add_argument("--slot1", default=None)
    parser.add_argument("--slot2", default=None)
    parser.add_argument("--weapon", action="append", default=[], help="оружие в рюкзаке (можно повторять)")
    return parser


def main() -> int:
    _reconfigure_stdout()
    parser = build_parser()
    args = parser.parse_args()
    if args.config_dir:
        paths.override_paths(config_dir=args.config_dir)
        os.environ["DMLAB_GAMEDATA"] = str(Path(args.config_dir).resolve().parent)
    else:
        settings_path = paths.TOOL_DIR / "settings.json"
        if settings_path.exists():
            try:
                data = load_settings(settings_path)
                gamedata = data.get("gamedata")
                if gamedata and (Path(gamedata) / "config" / "system.ltx").exists():
                    paths.override_paths(config_dir=Path(gamedata) / "config")
                    os.environ["DMLAB_GAMEDATA"] = str(gamedata)
            except (OSError, ValueError, TypeError):
                pass
    if args.icon_atlas:
        paths.override_paths(icon_atlas=args.icon_atlas)
    try:
        if args.lint:
            cmd_lint(args)
            return 0
        if args.spawn_profile or args.character:
            cmd_spawn(args)
            return 0
        if args.sim:
            cmd_sim(args)
            return 0
        if args.cli:
            cmd_loot(args)
            return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Ошибка: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1

    from ui.app import run
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
