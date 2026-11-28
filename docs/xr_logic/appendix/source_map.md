# Приложение B. Карта исходников

**Версия 1.0 — 2026-11-28.**
**Назначение:** быстрый переход от вопроса к файлу/строке. Ссылки даны на снимок:
`OLR` HEAD `29a551c23` + рабочее дерево, `olr_engine` HEAD `55fbe766`.

---

## 1. Движок

| Вопрос | Файл | Строки |
|---|---|---:|
| Порядок `reload/reinit/load/net_spawn` | `xrGame/gameobject.cpp` | 331–353, 360–367, 430–439 |
| `net_Save` / `net_Load` | `xrGame/gameobject.cpp` | 451–509 |
| `shedule_Update` → binder | `xrGame/gameobject.cpp` | 958–980 |
| `CScriptBinder` | `xrGame/script_binder.cpp` | 48–84, 90–160, 162–233, 246–329 |
| `object_binder` экспорт | `xrGame/script_binder_object_script.cpp` | 20–38 |
| Вызовы Lua-методов биндера | `xrGame/script_binder_object_wrapper.cpp` | 77–211 |
| `CActionPlanner::update` | `xrGame/action_planner_inline.h` | 65–121 |
| `action_base` | `xrGame/action_base_inline.h` | 1–200 |
| Lua action wrapper | `xrGame/script_action_wrapper.cpp` | 1–80 |
| Lua evaluator wrapper | `xrGame/script_property_evaluator_wrapper.cpp` | 1–140 |
| Автозагрузка `_G.__index` | `xrGame/script_engine.cpp` | 435–458, 649–688 |
| `callback` таблица | `xrGame/script_game_object_script.cpp` | 62–130 |
| `ECallbackType` | `xrGame/game_object_space.h` | 4–124 |
| `motivation_action_manager` | `xrGame/script_game_object_script2.cpp` | 200 |
| `ini_file` / `system_ini` | `xrGame/script_ini_file_script.cpp` | 90–108 |
| `time_global` | `xrGame/script_engine_script.cpp` | 273–319 |

---

## 2. Ядро gamedata

| Вопрос | Файл | Строки |
|---|---|---:|
| `schemes`, `stypes`, `load_scheme` | `gamedata/scripts/_g.script` | 7–17 |
| `abort` | `_g.script` | 373–485 |
| `distance_between` | `_g.script` | 838–846 |
| `has_alife_info` | `_g.script` | 848–855 |
| `db.storage` | `gamedata/scripts/db.script` | 1–81 |
| `get_scheme_by_section` | `gamedata/scripts/utils.script` | 516–523 |
| `parse_params` | `utils.script` | 526–536 |
| `cfg_get_*` | `utils.script` | 113–199 |
| `modules.script` | `gamedata/scripts/modules.script` | 1–121 |
| `configure_schemes` | `xr_logic.script` | 130–206 |
| `determine_section_to_activate` | `xr_logic.script` | 209–227 |
| `disable_generic_schemes` | `xr_logic.script` | 232–260 |
| `enable_generic_schemes` | `xr_logic.script` | 263–367 |
| `activate_by_section` | `xr_logic.script` | 372–441 |
| `reset_generic_schemes_on_scheme_switch` | `xr_logic.script` | 451–499 |
| `assign_storage_and_bind` | `xr_logic.script` | 501–523 |
| `issue_event` | `xr_logic.script` | 544–577 |
| `pick_section_from_condlist` | `xr_logic.script` | 580–682 |
| `switch_to_section` | `xr_logic.script` | 689–707 |
| `try_switch_to_another_section` | `xr_logic.script` | 717–816 |
| `is_active` | `xr_logic.script` | 818–828 |
| `parse_infop` | `xr_logic.script` | 876–918 |
| `parse_condlist` | `xr_logic.script` | 934–1005 |
| `cfg_get_switch_conditions` | `xr_logic.script` | 1100–1134 |
| `cfg_get_overrides` | `xr_logic.script` | 1136–1169 |
| `pstor_*` | `xr_logic.script` | 1253–1385 |
| `save_obj` / `load_obj` | `xr_logic.script` | 1387–1492 |
| `get_customdata_or_ini_file` | `xr_logic.script` | 1495–1512 |
| `initialize_obj` | `xr_logic.script` | 1514–1546 |

---

## 3. Биндеры

| Вопрос | Файл | Строки |
|---|---|---:|
| Stalker lifecycle | `gamedata/scripts/xr_motivator.script` | 39–195, 243–369, 391–607, 617–652 |
| Mobile lifecycle | `bind_monster.script` | 43–83, 88–434, 691–758 |
| Physics item lifecycle | `bind_physic_object.script` | 30–125, 129–183 |
| Car lifecycle | `bind_car.script` | 71–75, 191–225, 492–536 |
| Restrictor lifecycle | `bind_restrictor.script` | 18–69, 91–168 |
| Heli lifecycle | `bind_heli.script` | 38–132 |
| Actor update restrictors | `bind_stalker.script` | 748–752 |
| Gulag setup | `xr_gulag.script` | 1017–1026, 1348–1402 |

---

## 4. Схемы (верхний уровень)

| Схема | Файл | Ключевые строки |
|---|---|---:|
| `walker` | `xr_walker.script` | 103–162 |
| `remark` | `xr_remark.script` | 198–308 |
| `sleeper` | `xr_sleeper.script` | 145–189 |
| `kamp` | `xr_kamp.script` | 1197–1304 |
| `camper` | `xr_camper.script` | 512–589 |
| `patrol` | `xr_patrol.script` | 661–744 |
| `danger` | `xr_danger.script` | 257–302 |
| `combat` | `xr_combat.script` | 83–139 |
| `combat_ignore` | `xr_combat_ignore.script` | 82–111 |
| `use` | `xr_use.script` | 112–128 |
| `hit` | `xr_hit.script` | 31–56 |
| `death` | `xr_death.script` | 36–62 |
| `wounded` | `xr_wounded.script` | 1–727 |
| `mob_walker` | `mob_walker.script` | 264–288 |
| `mob_home` | `mob_home.script` | 86–109 |
| `mob_remark` | `mob_remark.script` | 139–166 |
| `mob_trader` | `mob_trader.script` | 136–183 |
| `mob_camp` | `mob_camp.script` | 304–344 |
| `ph_door` | `ph_door.script` | 251–285 |
| `ph_idle` | `ph_idle.script` | 57–77 |
| `ph_button` | `ph_button.script` | 52–80 |
| `ph_code` | `ph_code.script` | 50–85 |
| `ph_sound` | `ph_sound.script` | 134–155 |
| `ph_car` | `ph_car.script` | 1195–1234 |
| `sr_idle` | `sr_idle.script` | 41–45 |
| `sr_timer` | `sr_timer.script` | 66–121 |
| `sr_teleport` | `sr_teleport.script` | 69–99 |
| `sr_sound` | `sr_sound.script` | 268–328 |
| `sr_psy_antenna` | `sr_psy_antenna.script` | 328–353 |
| `sr_territory` | `sr_territory.script` | 39–82 |
| `sr_cutscene` | `sr_cutscene.script` | 137–167 |
| `heli_move` | `heli_move.script` | 368–397 |

---

## 5. Документы и спеки

| Документ | Что даёт |
|---|---|
| `OLR/AGENTS.md` | правила кодировок, структура, конвенции |
| `OLR/openspec/changes/refactor-explicit-scheme-wiring/*` | текущий рефакторинг проводки схем |
| `OLR/tools/scripts_audit/README.md` | существующий аудит скриптов |
| `OLR/tools/scripts_audit/audit_ltx.py` | проверка `active`/хендлеров |
| `docs/xr_logic/PLAN.md` | план и этапы |
| `docs/xr_logic/JOURNAL.md` | журнал изучения |
| `docs/xr_logic/11_validation.md` | правила XL* |
| `docs/xr_logic/12_interactive_lab.md` | ТЗ стенда |
