# Приложение A. Матрица схем

**Сгенерировано:** 2026-11-28 из `modules.script`, `gamedata/scripts/*.script`, `config/scripts/**`.
**Источники:** `gamedata/scripts/modules.script`, `gamedata/scripts/*.script`, `gamedata/config/scripts/**`.
**Не редактировать вручную:** при изменении реестра/корпуса перегенерировать и добавить `Обновление` с новой датой.

Обозначения:

- `set` — есть `function set_scheme(...)`;
- `bind` — есть `function add_to_binder(...)`;
- `active` — сколько раз схема выбрана через `[logic] active` в корпусе `config/scripts`;
- `states` — сколько секций с префиксом схемы найдено в корпусе.

| Схема | Файл | Тип | set | bind | active | states |
|---|---|---|---:|---:|---:|---:|
| `ai_corpse_detection` | `olr_ai_corpse_detection.script` | `stype_stalker` | да | да | 0 | 0 |
| `ai_gather_items` | `olr_ai_gather_items.script` | `stype_stalker` | да | да | 0 | 0 |
| `danger` | `xr_danger.script` | `stype_stalker` | — | да | 0 | 0 |
| `abuse` | `xr_abuse.script` | `stype_stalker` | — | да | 0 | 0 |
| `walker` | `xr_walker.script` | `stype_stalker` | да | да | 179 | 306 |
| `remark` | `xr_remark.script` | `stype_stalker` | да | да | 121 | 185 |
| `sleeper` | `xr_sleeper.script` | `stype_stalker` | да | да | 0 | 0 |
| `kamp` | `xr_kamp.script` | `stype_stalker` | да | да | 17 | 17 |
| `camper` | `xr_camper.script` | `stype_stalker` | да | да | 22 | 22 |
| `meet` | `xr_meet.script` | `stype_stalker` | — | да | 0 | 0 |
| `test` | `xr_test.script` | `stype_stalker` | да | да | 0 | 0 |
| `heli_hunter` | `xr_heli_hunter.script` | `stype_stalker` | да | да | 0 | 0 |
| `follower` | `xr_attendant.script` | `stype_stalker` | да | да | 0 | 0 |
| `combat` | `xr_combat.script` | `stype_stalker` | — | да | 0 | 0 |
| `death` | `xr_death.script` | `stype_stalker` | — | да | 0 | 0 |
| `use` | `xr_use.script` | `stype_stalker` | — | да | 0 | 0 |
| `hit` | `xr_hit.script` | `stype_stalker` | — | да | 0 | 0 |
| `wounded` | `xr_wounded.script` | `stype_stalker` | — | да | 0 | 0 |
| `help_wounded` | `xr_help_wounded.script` | `stype_stalker` | — | да | 0 | 0 |
| `rest` | `xr_rest.script` | `stype_stalker` | да | да | 0 | 0 |
| `actor_dialogs` | `xr_meet.script` | `stype_stalker` | — | да | 0 | 0 |
| `combat_ignore` | `xr_combat_ignore.script` | `stype_stalker` | — | да | 0 | 0 |
| `patrol` | `xr_patrol.script` | `stype_stalker` | да | да | 0 | 0 |
| `follower_agree` | `olr_ai_follower_agree.script` | `stype_stalker` | — | да | 0 | 0 |
| `ai_tradings` | `olr_ai_trade.script` | `stype_stalker` | да | да | 0 | 0 |
| `olr_hideout` | `olr_ai_hideout.script` | `stype_stalker` | да | да | 0 | 0 |
| `trade_agree` | `olr_ai_trade_agree.script` | `stype_stalker` | — | да | 0 | 0 |
| `ai_ladders` | `xrs_ladder.script` | `stype_stalker` | да | да | 0 | 0 |
| `trader` | `xrs_trade.script` | `stype_stalker` | да | да | 0 | 0 |
| `mob_remark` | `mob_remark.script` | `stype_mobile` | да | да | 4 | 7 |
| `mob_walker` | `mob_walker.script` | `stype_mobile` | да | да | 48 | 53 |
| `mob_combat` | `mob_combat.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_death` | `mob_death.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_trade` | `mob_trade.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_kicker` | `mob_kicker.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_eluder` | `mob_eluder.script` | `stype_mobile` | да | да | 1 | 1 |
| `mob_jump` | `mob_jump.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_camp` | `mob_camp.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_home` | `mob_home.script` | `stype_mobile` | да | да | 21 | 21 |
| `mob_fake_death` | `mob_fake_death.script` | `stype_mobile` | да | да | 7 | 7 |
| `mob_panic` | `mob_panic.script` | `stype_mobile` | да | да | 0 | 0 |
| `mob_trader` | `mob_trader.script` | `stype_mobile` | да | да | 2 | 65 |
| `ph_door` | `ph_door.script` | `stype_item` | да | да | 47 | 144 |
| `ph_gate` | `ph_gate.script` | `stype_item` | да | да | 0 | 0 |
| `ph_idle` | `ph_idle.script` | `stype_item` | да | да | 62 | 62 |
| `ph_hit` | `ph_hit.script` | `stype_item` | да | да | 0 | 0 |
| `ph_on_hit` | `ph_on_hit.script` | `stype_item` | да | да | 0 | 0 |
| `ph_impulse` | `ph_impulse.script` | `stype_item` | да | да | 0 | 0 |
| `ph_car` | `ph_car.script` | `stype_item` | да | да | 5 | 5 |
| `ph_button` | `ph_button.script` | `stype_item` | да | да | 21 | 42 |
| `ph_code` | `ph_code.script` | `stype_item` | да | да | 11 | 11 |
| `ph_sound` | `ph_sound.script` | `stype_item` | да | да | 15 | 27 |
| `ph_force` | `ph_appforce.script` | `stype_item` | да | да | 1 | 1 |
| `ph_on_death` | `ph_death.script` | `stype_item` | да | да | 7 | 7 |
| `ph_oscillate` | `ph_oscillate.script` | `stype_item` | да | да | 13 | 13 |
| `fx_sound` | `fx_sound.script` | `stype_item` | да | да | 0 | 0 |
| `heli_move` | `heli_move.script` | `stype_heli` | да | да | 5 | 17 |
| `sr_no_weapon` | `sr_no_weapon.script` | `stype_restrictor` | да | да | 1 | 1 |
| `sr_tip` | `sr_tip.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_subtitle` | `sr_subtitle.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_teleport` | `sr_teleport.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_sound` | `sr_sound.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_idle` | `sr_idle.script` | `stype_restrictor` | да | да | 408 | 612 |
| `sr_territory` | `sr_territory.script` | `stype_restrictor` | да | да | 3 | 4 |
| `sr_danger` | `sr_danger.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_light` | `sr_light.script` | `stype_restrictor` | да | да | 2 | 2 |
| `sr_particle` | `sr_particle.script` | `stype_restrictor` | да | да | 5 | 5 |
| `sr_mapspot` | `sr_mapspot.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_sound_act` | `sr_sound2d.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_timer` | `sr_timer.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_psy_antenna` | `sr_psy_antenna.script` | `stype_restrictor` | да | да | 36 | 63 |
| `sr_postprocess` | `sr_postprocess.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_aes_deadzone` | `sr_aes_deadzone.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_sleep` | `sr_sleep.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_cutscene` | `sr_cutscene.script` | `stype_restrictor` | да | да | 0 | 0 |
| `sr_deadrad` | `sr_deadrad.script` | `stype_restrictor` | да | да | 1 | 1 |
| `sr_deadpsy` | `sr_deadpsy.script` | `stype_restrictor` | да | да | 1 | 1 |
| `sr_deadspori` | `sr_deadspori.script` | `stype_restrictor` | да | да | 1 | 1 |
| `sr_water` | `sr_water.script` | `stype_restrictor` | да | да | 1 | 1 |
| `sr_zone_dead` | `sr_zone_dead.script` | `stype_restrictor` | да | да | 1 | 1 |

## A.1. Поля, объявленные в скриптах схем

Извлечено сканером сбалансированных вызовов `utils.cfg_get_*` с `(ini, section, "field", ...)`. `*` — обязательное поле (`mandatory=true`). Динамические имена и глобальные вызовы не раскрыты.

| Схема | Обязательные | Опциональные |
|---|---|---|
| `ai_corpse_detection` | — | — |
| `ai_gather_items` | — | — |
| `danger` | — | `danger` |
| `abuse` | — | — |
| `walker` | `path_walk` | `path_look`, `team`, `sound_idle`, `def_state_standing`, `def_state_moving1`, `def_state_moving2`, `def_state_moving3` |
| `remark` | — | `snd_anim_sync`, `snd`, `anim`, `tips`, `tips_sender`, `anim_reset`, `target` |
| `sleeper` | `path_main` | `wakeable` |
| `kamp` | `center_point` | `radius`, `avoid_pos`, `def_state_moving` |
| `camper` | `path_walk`, `path_look` | `sniper`, `no_retreat`, `shoot`, `radius`, `def_state_standing`, `def_state_moving`, `def_state_moving_fire`, `def_state_campering`, `def_state_campering_fire`, `scantime_free`, `attack_sound`, `enemy_idle` |
| `meet` | — | `meet`, `meet_state`, `meet_state_wpn`, `init_meet`, `victim`, `victim_wpn`, `use`, `use_wpn`, `meet_dialog`, `zone`, `synpairs`, `precond`, `abuse` |
| `test` | `path_walk` | `path_look`, `team` |
| `heli_hunter` | — | `dist`, `actor_dist` |
| `follower` | — | `leader`, `anim_walk`, `anim_run`, `anim_sprint`, `formation_line`, `distance`, `snd`, `state_if_leader_in_meet`, `stub_for_corpse`, `dont_change_job` |
| `combat` | — | `combat_type` |
| `death` | — | — |
| `use` | — | — |
| `hit` | — | — |
| `wounded` | — | `wounded`, `hp_state`, `hp_state_see`, `psy_state`, `hp_victim`, `hp_cover`, `hp_fight`, `syndata`, `help_dialog`, `help_start_dialog`, `use_medkit` |
| `help_wounded` | — | `help_wounded_enabled` |
| `rest` | `path_rest` | — |
| `actor_dialogs` | — | `meet`, `meet_state`, `meet_state_wpn`, `init_meet`, `victim`, `victim_wpn`, `use`, `use_wpn`, `meet_dialog`, `zone`, `synpairs`, `precond`, `abuse` |
| `combat_ignore` | — | — |
| `patrol` | `path_walk` | `path_look`, `formation`, `move_type`, `def_state_standing`, `def_state_moving1`, `def_state_moving2`, `def_state_moving3`, `animation`, `commander` |
| `follower_agree` | — | — |
| `ai_tradings` | — | — |
| `olr_hideout` | — | — |
| `trade_agree` | — | — |
| `ai_ladders` | — | — |
| `trader` | — | — |
| `mob_remark` | — | `dialog_cond`, `no_reset`, `anim`, `anim_head`, `tip`, `snd`, `time` |
| `mob_walker` | `path_walk` | `no_reset`, `path_look` |
| `mob_combat` | — | — |
| `mob_death` | — | — |
| `mob_trade` | — | — |
| `mob_kicker` | — | — |
| `mob_eluder` | — | `path`, `time_capture`, `time_release`, `min_dist`, `max_dist` |
| `mob_jump` | `offset` | `path_jump`, `ph_jump_factor` |
| `mob_camp` | — | `path_look`, `path_home`, `time_change_point`, `home_min_radius`, `home_max_radius` |
| `mob_home` | `path_home` | `home_min_radius`, `home_max_radius` |
| `mob_fake_death` | — | — |
| `mob_panic` | — | `panic` |
| `mob_trader` | `anim_global` | `can_talk`, `tip_text`, `anim_head`, `sound_phrase`, `on_signal` |
| `ph_door` | — | `closed`, `locked`, `no_force`, `show_tips`, `tip_open`, `tip_locked`, `tip_close`, `snd_init`, `snd_open_start`, `snd_close_start`, `snd_close_stop`, `on_use`, `hit_on_bone` |
| `ph_gate` | — | `state`, `locking`, `left_limit`, `right_limit`, `breakable`, `closed`, `locked`, `tip_open`, `tip_close`, `snd_init`, `snd_open_start`, `snd_close_start`, `snd_close_stop`, `on_use` |
| `ph_idle` | — | `hit_on_bone`, `nonscript_usable`, `on_use`, `tips` |
| `ph_hit` | `bone`, `dir_path` | `power`, `impulse` |
| `ph_on_hit` | — | — |
| `ph_impulse` | — | `force`, `force_min`, `force_max`, `velocity`, `velocity_x`, `velocity_y`, `velocity_z`, `bone`, `duration`, `interval` |
| `ph_car` | — | `usable`, `path_walk`, `path_fire`, `auto_fire`, `fire_time`, `fire_repeat`, `fire_range`, `target`, `track_target`, `on_target_vis`, `on_target_nvis`, `show_tips`, `tip_use`, `tip_locked`, `invulnerable`, `headlights`, `on_death_info` |
| `ph_button` | `anim` | `on_press`, `tooltip`, `anim_blend` |
| `ph_code` | — | `tips`, `code`, `on_code` |
| `ph_sound` | — | `snd`, `subtitles`, `looped`, `random`, `min_idle`, `max_idle`, `no_hit` |
| `ph_force` | `force`, `time`, `point` | `delay`, `point_index` |
| `ph_on_death` | — | — |
| `ph_oscillate` | `joint`, `period`, `force` | `correct_angle` |
| `fx_sound` | — | `path`, `sound`, `velocity` |
| `heli_move` | `path_move` | `path_look`, `engine_sound`, `rocket_delay`, `default_velocity`, `invulnerable`, `immortal`, `mute` |
| `sr_no_weapon` | — | — |
| `sr_tip` | `name` | `type`, `sender_name`, `sender`, `timeout`, `showtime`, `single`, `cond` |
| `sr_subtitle` | `name` | `showtime`, `from_actor`, `cond` |
| `sr_teleport` | — | `timeout` |
| `sr_sound` | — | `delay`, `idle`, `rnd`, `position`, `slide_velocity`, `slide_sound_once`, `play_at_actor` |
| `sr_idle` | — | — |
| `sr_territory` | — | `territory_hit`, `territory_death` |
| `sr_danger` | — | — |
| `sr_light` | — | `light_on` |
| `sr_particle` | `name`, `path`, `mode` | `looped` |
| `sr_mapspot` | `hint` | `location` |
| `sr_sound_act` | — | `snd`, `theme`, `delay`, `delay_max`, `stereo` |
| `sr_timer` | `start_value` | `type`, `on_value`, `timer_id`, `string` |
| `sr_psy_antenna` | `eff_intensity`, `hit_intensity` | `postprocess`, `phantom_prob`, `mute_sound_threshold` |
| `sr_postprocess` | `intensity`, `intensity_speed`, `hit_intensity` | — |
| `sr_aes_deadzone` | `intensity`, `intensity_speed`, `hit_intensity` | — |
| `sr_sleep` | — | `type`, `dream_prob`, `cond` |
| `sr_cutscene` | `point`, `look`, `cam_effector` | `pp_effector` |
| `sr_deadrad` | — | — |
| `sr_deadpsy` | — | — |
| `sr_deadspori` | — | — |
| `sr_water` | — | — |
| `sr_zone_dead` | — | — |

## A.2. Ограничения

- `active`/`states` считаются только по `config/scripts`; спавн, гулаг и динамические LTX не учтены.
- Сканер полей видит только literal-имена и вызовы с аргументом `section`; поля, собранные конкатенацией, пропущены.
- `required` определяется по пятому аргументу `utils.cfg_get_*`; если он вычисляется, поле считается опциональным.
- Для generic-схем (`danger`, `combat`, ...) поля читаются из других функций; смотрите карточки в главах 06–09.
- Комментированные `load_scheme` (`reactions`, `ph_camera`, `heli_attack`, `sr_blow_hide`) в реестр не входят.
