# 15. Справочник всех зарегистрированных схем

**Сгенерировано:** 2026-11-28.
**Источники:** `gamedata/scripts/modules.script`, `gamedata/scripts/*.script`, `gamedata/config/scripts/**`.
**Правило:** файл можно перегенерировать; смысловые уточнения добавляются отдельными `Обновление`.

Для каждой схемы: тип, файл, наличие `set_scheme`/`add_to_binder`, поля, методы, использование в корпусе и примеры.

## `ai_corpse_detection`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_corpse_detection.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ai_gather_items`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_gather_items.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `danger`

- **Тип:** `stype_stalker`
- **Файл:** `xr_danger.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `danger`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `abuse`

- **Тип:** `stype_stalker`
- **Файл:** `xr_abuse.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `walker`

- **Тип:** `stype_stalker`
- **Файл:** `xr_walker.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 179; state-секций — 355
- **Обязательные поля:** `path_walk`
- **Опциональные поля:** `def_state_moving1`, `def_state_moving2`, `def_state_moving3`, `def_state_standing`, `path_look`, `sound_idle`, `team`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:**
  - `levels/agroprom/agr_bandit_tourist_guard.ltx:2` — `active = walker1`
  - `levels/agroprom/agr_bandit_tourist_patrol.ltx:2` — `active = walker1`
  - `levels/agroprom/agr_military_stalker_group.ltx:2` — `active = walker1`
  - `levels/agroprom/agr_scientist_shtoklov.ltx:2` — `active = walker`
  - `levels/agroprom/agr_scientist_unknown.ltx:2` — `active = walker`

## `remark`

- **Тип:** `stype_stalker`
- **Файл:** `xr_remark.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 121; state-секций — 242
- **Опциональные поля:** `anim`, `anim_reset`, `snd`, `snd_anim_sync`, `target`, `tips`, `tips_sender`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `update`
- **Примеры:**
  - `levels/agroprom/agr_csky_group.ltx:2` — `active = remark`
  - `levels/agroprom/agr_csky_group_special.ltx:2` — `active = remark`
  - `levels/agroprom/agr_stalker_killer_quest.ltx:2` — `active = remark`
  - `levels/bar/bar_barman_lone_wolf_scene.ltx:2` — `active = remark`
  - `levels/bar/bar_duty_backroom.ltx:2` — `active = remark`

## `sleeper`

- **Тип:** `stype_stalker`
- **Файл:** `xr_sleeper.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 22
- **Обязательные поля:** `path_main`
- **Опциональные поля:** `wakeable`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `kamp`

- **Тип:** `stype_stalker`
- **Файл:** `xr_kamp.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 17; state-секций — 28
- **Обязательные поля:** `center_point`
- **Опциональные поля:** `avoid_pos`, `def_state_moving`, `radius`
- **События/фазы:** `activate_scheme`, `deactivate`, `death_callback`, `execute`, `finalize`, `initialize`, `net_destroy`
- **Примеры:**
  - `levels/agroprom/agr_bandit_tourist_camp.ltx:2` — `active = kamp1`
  - `levels/agroprom/agr_bandit_tourist_leader.ltx:2` — `active = kamp1`
  - `levels/bar/bar_bandit_rippers_1.ltx:2` — `active = kamp1`
  - `levels/bar/bar_bandit_rippers_2.ltx:2` — `active = kamp1`
  - `levels/bar/bar_bandit_rippers_leader.ltx:2` — `active = kamp1`

## `camper`

- **Тип:** `stype_stalker`
- **Файл:** `xr_camper.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 22; state-секций — 22
- **Обязательные поля:** `path_look`, `path_walk`
- **Опциональные поля:** `attack_sound`, `def_state_campering`, `def_state_campering_fire`, `def_state_moving`, `def_state_moving_fire`, `def_state_standing`, `enemy_idle`, `no_retreat`, `radius`, `scantime_free`, `shoot`, `sniper`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:**
  - `levels/agroprom/agr_zombie_killer_1.ltx:2` — `active = camper`
  - `levels/agroprom/agr_zombie_killer_2.ltx:2` — `active = camper`
  - `levels/deadcity/cit_freedom_sniper_2.ltx:2` — `active = camper`
  - `levels/deadcity/cit_freedom_sniper_4.ltx:2` — `active = camper`
  - `levels/deadcity/cit_freedom_sniper_5.ltx:2` — `active = camper`

## `meet`

- **Тип:** `stype_stalker`
- **Файл:** `xr_meet.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 57
- **Опциональные поля:** `abuse`, `init_meet`, `meet`, `meet_dialog`, `meet_state`, `meet_state_wpn`, `precond`, `synpairs`, `use`, `use_wpn`, `victim`, `victim_wpn`, `zone`
- **События/фазы:** `execute`, `finalize`, `initialize`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `test`

- **Тип:** `stype_stalker`
- **Файл:** `xr_test.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `path_walk`
- **Опциональные поля:** `path_look`, `team`
- **События/фазы:** `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `heli_hunter`

- **Тип:** `stype_stalker`
- **Файл:** `xr_heli_hunter.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `actor_dist`, `dist`
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `follower`

- **Тип:** `stype_stalker`
- **Файл:** `xr_attendant.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 6
- **Опциональные поля:** `anim_run`, `anim_sprint`, `anim_walk`, `distance`, `dont_change_job`, `formation_line`, `leader`, `snd`, `state_if_leader_in_meet`, `stub_for_corpse`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `combat`

- **Тип:** `stype_stalker`
- **Файл:** `xr_combat.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `combat_type`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `death`

- **Тип:** `stype_stalker`
- **Файл:** `xr_death.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 62
- **События/фазы:** `death_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `use`

- **Тип:** `stype_stalker`
- **Файл:** `xr_use.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `use_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `hit`

- **Тип:** `stype_stalker`
- **Файл:** `xr_hit.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 13
- **События/фазы:** `hit_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `wounded`

- **Тип:** `stype_stalker`
- **Файл:** `xr_wounded.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 1
- **Опциональные поля:** `help_dialog`, `help_start_dialog`, `hp_cover`, `hp_fight`, `hp_state`, `hp_state_see`, `hp_victim`, `psy_state`, `syndata`, `use_medkit`, `wounded`
- **События/фазы:** `execute`, `finalize`, `hit_callback`, `initialize`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `help_wounded`

- **Тип:** `stype_stalker`
- **Файл:** `xr_help_wounded.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `help_wounded_enabled`
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `rest`

- **Тип:** `stype_stalker`
- **Файл:** `xr_rest.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `path_rest`
- **События/фазы:** `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `actor_dialogs`

- **Тип:** `stype_stalker`
- **Файл:** `xr_meet.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `abuse`, `init_meet`, `meet`, `meet_dialog`, `meet_state`, `meet_state_wpn`, `precond`, `synpairs`, `use`, `use_wpn`, `victim`, `victim_wpn`, `zone`
- **События/фазы:** `execute`, `finalize`, `initialize`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `combat_ignore`

- **Тип:** `stype_stalker`
- **Файл:** `xr_combat_ignore.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 127
- **События/фазы:** `enemy_callback`, `hit_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `patrol`

- **Тип:** `stype_stalker`
- **Файл:** `xr_patrol.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `path_walk`
- **Опциональные поля:** `animation`, `commander`, `def_state_moving1`, `def_state_moving2`, `def_state_moving3`, `def_state_standing`, `formation`, `move_type`, `path_look`
- **События/фазы:** `activate_scheme`, `deactivate`, `death_callback`, `execute`, `finalize`, `initialize`, `net_destroy`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `follower_agree`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_follower_agree.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `deactivate`, `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ai_tradings`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_trade.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `olr_hideout`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_hideout.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `trade_agree`

- **Тип:** `stype_stalker`
- **Файл:** `olr_ai_trade_agree.script`
- **set_scheme:** —; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `deactivate`, `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ai_ladders`

- **Тип:** `stype_stalker`
- **Файл:** `xrs_ladder.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `trader`

- **Тип:** `stype_stalker`
- **Файл:** `xrs_trade.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `execute`, `finalize`, `initialize`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_remark`

- **Тип:** `stype_mobile`
- **Файл:** `mob_remark.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 4; state-секций — 11
- **Опциональные поля:** `anim`, `anim_head`, `dialog_cond`, `no_reset`, `snd`, `time`, `tip`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `levels/escape/esc_flesh_quest.ltx:2` — `active = mob_remark1`
  - `levels/radar/rad_pseudohuman.ltx:2` — `active = mob_remark1`
  - `levels/rostok/ros_bloodsucker_6.ltx:2` — `active = mob_remark`
  - `levels/swamp/swa_pseudodog_doctor.ltx:2` — `active = mob_remark1`

## `mob_walker`

- **Тип:** `stype_mobile`
- **Файл:** `mob_walker.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 48; state-секций — 55
- **Обязательные поля:** `path_walk`
- **Опциональные поля:** `no_reset`, `path_look`
- **События/фазы:** `reset_scheme`, `update`, `waypoint_callback`
- **Примеры:**
  - `levels/bar/bar_bloodsucker_witcher.ltx:2` — `active = mob_walker`
  - `levels/bar/bar_fracture.ltx:2` — `active = mob_walker`
  - `levels/bar/bar_korpus_monster_quest_1.ltx:2` — `active = mob_walker`
  - `levels/bar/bar_korpus_monster_quest_2.ltx:2` — `active = mob_walker`
  - `levels/bar/bar_korpus_monster_quest_3.ltx:2` — `active = mob_walker`

## `mob_combat`

- **Тип:** `stype_mobile`
- **Файл:** `mob_combat.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `combat_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_death`

- **Тип:** `stype_mobile`
- **Файл:** `mob_death.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 29
- **События/фазы:** `death_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_trade`

- **Тип:** `stype_mobile`
- **Файл:** `mob_trade.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 2
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_kicker`

- **Тип:** `stype_mobile`
- **Файл:** `mob_kicker.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `initialize`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_eluder`

- **Тип:** `stype_mobile`
- **Файл:** `mob_eluder.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **Опциональные поля:** `max_dist`, `min_dist`, `path`, `time_capture`, `time_release`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `levels/darkvalley/val_rats_factory.ltx:2` — `active = mob_eluder@process`

## `mob_jump`

- **Тип:** `stype_mobile`
- **Файл:** `mob_jump.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `offset`
- **Опциональные поля:** `path_jump`, `ph_jump_factor`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_camp`

- **Тип:** `stype_mobile`
- **Файл:** `mob_camp.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `home_max_radius`, `home_min_radius`, `path_home`, `path_look`, `time_change_point`
- **События/фазы:** `deactivate`, `net_destroy`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_home`

- **Тип:** `stype_mobile`
- **Файл:** `mob_home.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 21; state-секций — 21
- **Обязательные поля:** `path_home`
- **Опциональные поля:** `home_max_radius`, `home_min_radius`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:**
  - `levels/bar/bar_boar.ltx:2` — `active = mob_home`
  - `levels/bar/bar_flesh_1.ltx:2` — `active = mob_home`
  - `levels/bar/bar_flesh_2.ltx:2` — `active = mob_home`
  - `levels/deadcity/cit_intelligent_bog.ltx:2` — `active = mob_home`
  - `levels/escape/esc_bloodsucker.ltx:2` — `active = mob_home`

## `mob_fake_death`

- **Тип:** `stype_mobile`
- **Файл:** `mob_fake_death.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 7; state-секций — 7
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:**
  - `levels/bar/bar_zombie_fake_death.ltx:2` — `active = mob_fake_death`
  - `levels/darkvalley/val_zombie_fake_death.ltx:2` — `active = mob_fake_death`
  - `levels/escape/esc_zombie_fake_death.ltx:2` — `active = mob_fake_death`
  - `levels/rostok/ros_zombie_fake_death.ltx:2` — `active = mob_fake_death`
  - `levels/rostok/ros_zombie_fake_death_2.ltx:2` — `active = mob_fake_death`

## `mob_panic`

- **Тип:** `stype_mobile`
- **Файл:** `mob_panic.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `panic`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `mob_trader`

- **Тип:** `stype_mobile`
- **Файл:** `mob_trader.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 2; state-секций — 65
- **Обязательные поля:** `anim_global`
- **Опциональные поля:** `anim_head`, `can_talk`, `on_signal`, `sound_phrase`, `tip_text`
- **События/фазы:** `deactivate`, `on_global_anim_request`, `on_head_anim_request`, `on_sound_end`, `reset_scheme`, `update`
- **Примеры:**
  - `levels/escape/esc_toad.ltx:2` — `active = mob_trader@new_start_wait`
  - `levels/military/mil_toad.ltx:2` — `active = mob_trader@new_start_wait`

## `ph_door`

- **Тип:** `stype_item`
- **Файл:** `ph_door.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 47; state-секций — 144
- **Опциональные поля:** `closed`, `hit_on_bone`, `locked`, `no_force`, `on_use`, `show_tips`, `snd_close_start`, `snd_close_stop`, `snd_init`, `snd_open_start`, `tip_close`, `tip_locked`, `tip_open`
- **События/фазы:** `deactivate`, `hit_callback`, `reset_scheme`, `update`, `use_callback`
- **Примеры:**
  - `general/door_metal_large.ltx:2` — `active = ph_door@close`
  - `general/door_wood_large.ltx:2` — `active = ph_door@close`
  - `levels/agroprom/agr_doors_factory.ltx:2` — `active = ph_door@closed`
  - `levels/bar/bar_code_door_1.ltx:2` — `active = ph_door@locked`
  - `levels/bar/bar_door_back_room_exit.ltx:2` — `active = ph_door@locked`

## `ph_gate`

- **Тип:** `stype_item`
- **Файл:** `ph_gate.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `breakable`, `closed`, `left_limit`, `locked`, `locking`, `on_use`, `right_limit`, `snd_close_start`, `snd_close_stop`, `snd_init`, `snd_open_start`, `state`, `tip_close`, `tip_open`
- **События/фазы:** `hit_callback`, `initialize`, `reset_scheme`, `update`, `use_callback`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ph_idle`

- **Тип:** `stype_item`
- **Файл:** `ph_idle.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 62; state-секций — 68
- **Опциональные поля:** `hit_on_bone`, `nonscript_usable`, `on_use`, `tips`
- **События/фазы:** `deactivate`, `hit_callback`, `reset_scheme`, `update`, `use_callback`
- **Примеры:**
  - `levels/agroprom/agr_annihilator.ltx:2` — `active = ph_idle`
  - `levels/agroprom/agr_book.ltx:2` — `active = ph_idle`
  - `levels/agroprom/agr_door_basement.ltx:2` — `active = ph_idle`
  - `levels/agroprom/agr_hammer.ltx:2` — `active = ph_idle`
  - `levels/agroprom/agr_item_force.ltx:2` — `active = ph_idle`

## `ph_hit`

- **Тип:** `stype_item`
- **Файл:** `ph_hit.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `bone`, `dir_path`
- **Опциональные поля:** `impulse`, `power`
- **События/фазы:** `hit_callback`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ph_on_hit`

- **Тип:** `stype_item`
- **Файл:** `ph_on_hit.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `deactivate`, `hit_callback`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ph_impulse`

- **Тип:** `stype_item`
- **Файл:** `ph_impulse.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `bone`, `duration`, `force`, `force_max`, `force_min`, `interval`, `velocity`, `velocity_x`, `velocity_y`, `velocity_z`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `ph_car`

- **Тип:** `stype_item`
- **Файл:** `ph_car.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 5; state-секций — 8
- **Опциональные поля:** `auto_fire`, `fire_range`, `fire_repeat`, `fire_time`, `headlights`, `invulnerable`, `on_death_info`, `on_target_nvis`, `on_target_vis`, `path_fire`, `path_walk`, `show_tips`, `target`, `tip_locked`, `tip_use`, `track_target`, `usable`
- **События/фазы:** `net_destroy`, `reset_scheme`, `save`, `update`
- **Примеры:**
  - `levels/deadcity/cit_niva.ltx:2` — `active = ph_car`
  - `levels/escape/esc_btr.ltx:3` — `active = ph_car`
  - `levels/escape/esc_kamaz.ltx:2` — `active = ph_car1`
  - `levels/yantar/yan_niva_after_sin.ltx:2` — `active = ph_car`
  - `levels/yantar/yan_raf.ltx:2` — `active = ph_car`

## `ph_button`

- **Тип:** `stype_item`
- **Файл:** `ph_button.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 21; state-секций — 42
- **Обязательные поля:** `anim`
- **Опциональные поля:** `anim_blend`, `on_press`, `tooltip`
- **События/фазы:** `hit_callback`, `reset_scheme`, `update`, `use_callback`
- **Примеры:**
  - `levels/bar/bar_button_school.ltx:2` — `active = ph_button@locked`
  - `levels/bar/bar_button_to_scientist.ltx:2` — `active = ph_button@locked`
  - `levels/deadcity/cit_button_psy_zone.ltx:2` — `active = ph_button@rad_on`
  - `levels/generators/gen_generator_1.ltx:2` — `active = ph_button@control2`
  - `levels/generators/gen_generator_2.ltx:2` — `active = ph_button@control2`

## `ph_code`

- **Тип:** `stype_item`
- **Файл:** `ph_code.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 11; state-секций — 11
- **Опциональные поля:** `code`, `on_code`, `tips`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`, `use_callback`
- **Примеры:**
  - `levels/bar/bar_code_door_code_1.ltx:2` — `active = ph_code`
  - `levels/generators/gen_code_door_secret_code.ltx:2` — `active = ph_code`
  - `levels/labn9/ln9_code_door_code_1.ltx:2` — `active = ph_code`
  - `levels/labn9/ln9_code_door_code_2.ltx:2` — `active = ph_code`
  - `levels/labn9/ln9_code_door_code_3.ltx:2` — `active = ph_code`

## `ph_sound`

- **Тип:** `stype_item`
- **Файл:** `ph_sound.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 15; state-секций — 27
- **Опциональные поля:** `looped`, `max_idle`, `min_idle`, `no_hit`, `random`, `snd`, `subtitles`
- **События/фазы:** `deactivate`, `hit_callback`, `reset_scheme`, `save`, `update`
- **Примеры:**
  - `levels/bar/bar_antenna.ltx:2` — `active = ph_sound1`
  - `levels/bar/bar_receiver.ltx:2` — `active = ph_sound1`
  - `levels/bar/bar_receiver_house.ltx:2` — `active = ph_sound1`
  - `levels/bar/bar_visitor_drunk_1.ltx:3` — `active = ph_sound`
  - `levels/bar/bar_visitor_drunk_2.ltx:2` — `active = ph_sound1`

## `ph_force`

- **Тип:** `stype_item`
- **Файл:** `ph_appforce.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 20
- **Обязательные поля:** `force`, `point`, `time`
- **Опциональные поля:** `delay`, `point_index`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `levels/rostok/ros_stalker_corpse_force.ltx:2` — `active = ph_force`

## `ph_on_death`

- **Тип:** `stype_item`
- **Файл:** `ph_death.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 7; state-секций — 7
- **События/фазы:** `death_callback`, `reset_scheme`, `update`
- **Примеры:**
  - `levels/deadcity/cit_destroyable_object_generator.ltx:2` — `active = ph_on_death`
  - `levels/generators/gen_destroyable_generator_1.ltx:2` — `active = ph_on_death`
  - `levels/generators/gen_destroyable_generator_2.ltx:2` — `active = ph_on_death`
  - `levels/generators/gen_destroyable_generator_3.ltx:2` — `active = ph_on_death`
  - `levels/generators/gen_destroyable_generator_4.ltx:2` — `active = ph_on_death`

## `ph_oscillate`

- **Тип:** `stype_item`
- **Файл:** `ph_oscillate.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 13; state-секций — 13
- **Обязательные поля:** `force`, `joint`, `period`
- **Опциональные поля:** `correct_angle`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `levels/bar/bar_body_oscillate.ltx:2` — `active = ph_oscillate`
  - `levels/bar/bar_screen_oscillate.ltx:2` — `active = ph_oscillate`
  - `levels/deadcity/cit_corpse_oscillate.ltx:2` — `active = ph_oscillate`
  - `levels/deadcity/cit_light_oscillate.ltx:2` — `active = ph_oscillate`
  - `levels/escape/esc_body_oscillate.ltx:2` — `active = ph_oscillate`

## `fx_sound`

- **Тип:** `stype_item`
- **Файл:** `fx_sound.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `path`, `sound`, `velocity`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `heli_move`

- **Тип:** `stype_heli`
- **Файл:** `heli_move.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 5; state-секций — 17
- **Обязательные поля:** `path_move`
- **Опциональные поля:** `default_velocity`, `engine_sound`, `immortal`, `invulnerable`, `mute`, `path_look`, `rocket_delay`
- **События/фазы:** `reset_scheme`, `save`, `update`, `waypoint_callback`
- **Примеры:**
  - `levels/barrow/brw_helicopter.ltx:2` — `active = heli_move@idle`
  - `levels/escape/esc_helicopter.ltx:2` — `active = heli_move@idle`
  - `levels/escape/esc_helicopter_scientific_group.ltx:2` — `active = heli_move@idle`
  - `levels/yantar/yan_helicopter_1.ltx:2` — `active = heli_move@idle`
  - `levels/yantar/yan_helicopter_2.ltx:2` — `active = heli_move@idle`

## `sr_no_weapon`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_no_weapon.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `general/sr_no_weapon.ltx:2` — `active = sr_no_weapon`

## `sr_tip`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_tip.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 49
- **Обязательные поля:** `name`
- **Опциональные поля:** `cond`, `sender`, `sender_name`, `showtime`, `single`, `timeout`, `type`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_subtitle`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_subtitle.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 4
- **Обязательные поля:** `name`
- **Опциональные поля:** `cond`, `from_actor`, `showtime`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_teleport`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_teleport.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `timeout`
- **События/фазы:** `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_sound`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_sound.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 2
- **Опциональные поля:** `delay`, `idle`, `play_at_actor`, `position`, `rnd`, `slide_sound_once`, `slide_velocity`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_idle`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_idle.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 408; state-секций — 613
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `general/sr_sound_floor_wooden.ltx:2` — `active = sr_idle`
  - `levels/agroprom/agr_sr_actor_check_companion.ltx:2` — `active = sr_idle@1`
  - `levels/agroprom/agr_sr_agroprom.ltx:3` — `active = sr_idle@1`
  - `levels/agroprom/agr_sr_checking_blockage.ltx:2` — `active = sr_idle`
  - `levels/agroprom/agr_sr_csky_quest_spawn_mutants.ltx:3` — `active = sr_idle@1`

## `sr_territory`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_territory.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 3; state-секций — 4
- **Опциональные поля:** `territory_death`, `territory_hit`
- **События/фазы:** `death_callback`, `hit_callback`, `update`
- **Примеры:**
  - `levels/bar/bar_sr_bar_firing.ltx:2` — `active = sr_territory@1`
  - `levels/bar/bar_sr_duty_base_firing.ltx:2` — `active = sr_territory@1`
  - `levels/bar/bar_territory_zone.ltx:2` — `active = sr_territory@outside`

## `sr_danger`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_danger.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **События/фазы:** `deactivate`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_light`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_light.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 2; state-секций — 2
- **Опциональные поля:** `light_on`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:**
  - `levels/bar/bar_sr_light.ltx:2` — `active = sr_light`
  - `levels/rostok/ros_sr_light_bloodsucker_lair.ltx:2` — `active = sr_light`

## `sr_particle`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_particle.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 5; state-секций — 13
- **Обязательные поля:** `mode`, `name`, `path`
- **Опциональные поля:** `looped`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:**
  - `levels/deadcity/cit_sr_dead_spores_particle.ltx:2` — `active = sr_particle`
  - `levels/radar/rad_sr_psy_antenna_particle_1.ltx:2` — `active = sr_particle`
  - `levels/radar/rad_sr_psy_antenna_particle_2.ltx:2` — `active = sr_particle`
  - `levels/radar/rad_sr_psy_antenna_particle_3.ltx:2` — `active = sr_particle`
  - `levels/yantar/yan_sr_particle_brain.ltx:2` — `active = sr_particle`

## `sr_mapspot`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_mapspot.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `hint`
- **Опциональные поля:** `location`
- **События/фазы:** `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_sound_act`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_sound2d.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 1
- **Опциональные поля:** `delay`, `delay_max`, `snd`, `stereo`, `theme`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_timer`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_timer.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `start_value`
- **Опциональные поля:** `on_value`, `string`, `timer_id`, `type`
- **События/фазы:** `deactivate`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_psy_antenna`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_psy_antenna.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 36; state-секций — 63
- **Обязательные поля:** `eff_intensity`, `hit_intensity`
- **Опциональные поля:** `mute_sound_threshold`, `phantom_prob`, `postprocess`
- **События/фазы:** `deactivate`, `load`, `reset_scheme`, `save`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `levels/barrow/brw_sr_phantom.ltx:2` — `active = sr_psy_antenna@phantom`
  - `levels/barrow/brw_sr_psy_antenna.ltx:2` — `active = sr_psy_antenna`
  - `levels/deadcity/cit_sr_psy_zone.ltx:2` — `active = sr_psy_antenna`
  - `levels/deadcity/cit_sr_psy_zone_intelligent_bog_1.ltx:2` — `active = sr_psy_antenna`
  - `levels/deadcity/cit_sr_psy_zone_intelligent_bog_2.ltx:2` — `active = sr_psy_antenna@no_helmet`

## `sr_postprocess`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_postprocess.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `hit_intensity`, `intensity`, `intensity_speed`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_aes_deadzone`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_aes_deadzone.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Обязательные поля:** `hit_intensity`, `intensity`, `intensity_speed`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_sleep`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_sleep.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 0
- **Опциональные поля:** `cond`, `dream_prob`, `type`
- **События/фазы:** `deactivate`, `reset_scheme`, `update`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_cutscene`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_cutscene.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 0; state-секций — 15
- **Обязательные поля:** `cam_effector`, `look`, `point`
- **Опциональные поля:** `pp_effector`
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.

## `sr_deadrad`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_deadrad.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `general/sr_deadrad.ltx:2` — `active = sr_deadrad`

## `sr_deadpsy`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_deadpsy.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `deactivate`, `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `levels/darkvalley/val_sr_deadpsy.ltx:2` — `active = sr_deadpsy`

## `sr_deadspori`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_deadspori.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `levels/deadcity/cit_sr_dead_spores.ltx:2` — `active = sr_deadspori`

## `sr_water`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_water.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `general/sr_underwater.ltx:2` — `active = sr_water`

## `sr_zone_dead`

- **Тип:** `stype_restrictor`
- **Файл:** `sr_zone_dead.script`
- **set_scheme:** да; **add_to_binder:** да
- **Порядок:** net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load.
- **Использование:** `active` — 1; state-секций — 1
- **События/фазы:** `reset_scheme`, `update`, `zone_enter`, `zone_leave`
- **Примеры:**
  - `general/sr_zone_dead.ltx:2` — `active = sr_zone_dead`

## Ограничения

- Примеры — только `config/scripts`; spawn custom data и динамические LTX не учтены.
- `methods` — объявления функций; наличие метода не гарантирует вызов биндером.
- Поля извлечены сканером `cfg_get_*`; динамические имена не раскрыты.
- Для глубокой семантики смотрите `06`–`09` и `JOURNAL.md`.
