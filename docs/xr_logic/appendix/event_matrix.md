# Приложение C. Матрица событий схем

**Сгенерировано:** 2026-11-28 из `gamedata/scripts/*.script` (методы классов).

Показаны только методы, совпадающие с известными событиями/фазами. Наличие метода не гарантирует, что биндер его вызывает.

| Схема | Тип | Методы-события |
|---|---|---|
| `ai_corpse_detection` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `ai_gather_items` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `abuse` | `stype_stalker` | `execute`, `finalize`, `initialize`, `update` |
| `walker` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme` |
| `remark` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `update` |
| `sleeper` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme` |
| `kamp` | `stype_stalker` | `activate_scheme`, `deactivate`, `death_callback`, `execute`, `finalize`, `initialize`, `net_destroy` |
| `camper` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme` |
| `meet` | `stype_stalker` | `execute`, `finalize`, `initialize`, `update` |
| `test` | `stype_stalker` | `execute`, `finalize`, `initialize`, `reset_scheme` |
| `heli_hunter` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `follower` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme` |
| `death` | `stype_stalker` | `death_callback` |
| `use` | `stype_stalker` | `use_callback` |
| `hit` | `stype_stalker` | `hit_callback` |
| `wounded` | `stype_stalker` | `execute`, `finalize`, `hit_callback`, `initialize`, `update` |
| `help_wounded` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `rest` | `stype_stalker` | `activate_scheme`, `execute`, `finalize`, `initialize`, `reset_scheme` |
| `actor_dialogs` | `stype_stalker` | `execute`, `finalize`, `initialize`, `update` |
| `combat_ignore` | `stype_stalker` | `enemy_callback`, `hit_callback` |
| `patrol` | `stype_stalker` | `activate_scheme`, `deactivate`, `death_callback`, `execute`, `finalize`, `initialize`, `net_destroy`, `update` |
| `follower_agree` | `stype_stalker` | `deactivate`, `execute`, `finalize`, `initialize` |
| `ai_tradings` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `olr_hideout` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `trade_agree` | `stype_stalker` | `deactivate`, `execute`, `finalize`, `initialize` |
| `ai_ladders` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `trader` | `stype_stalker` | `execute`, `finalize`, `initialize` |
| `mob_remark` | `stype_mobile` | `reset_scheme`, `update` |
| `mob_walker` | `stype_mobile` | `reset_scheme`, `update`, `waypoint_callback` |
| `mob_combat` | `stype_mobile` | `combat_callback` |
| `mob_death` | `stype_mobile` | `death_callback` |
| `mob_trade` | `stype_mobile` | `reset_scheme`, `update` |
| `mob_kicker` | `stype_mobile` | `initialize`, `reset_scheme`, `update` |
| `mob_eluder` | `stype_mobile` | `reset_scheme`, `update` |
| `mob_jump` | `stype_mobile` | `reset_scheme`, `update` |
| `mob_camp` | `stype_mobile` | `deactivate`, `net_destroy`, `reset_scheme`, `update` |
| `mob_home` | `stype_mobile` | `deactivate`, `reset_scheme`, `update` |
| `mob_fake_death` | `stype_mobile` | `deactivate`, `reset_scheme`, `update` |
| `mob_trader` | `stype_mobile` | `deactivate`, `on_global_anim_request`, `on_head_anim_request`, `on_sound_end`, `reset_scheme`, `update` |
| `ph_door` | `stype_item` | `deactivate`, `hit_callback`, `reset_scheme`, `update`, `use_callback` |
| `ph_gate` | `stype_item` | `hit_callback`, `initialize`, `reset_scheme`, `update`, `use_callback` |
| `ph_idle` | `stype_item` | `deactivate`, `hit_callback`, `reset_scheme`, `update`, `use_callback` |
| `ph_hit` | `stype_item` | `hit_callback`, `reset_scheme`, `update` |
| `ph_on_hit` | `stype_item` | `deactivate`, `hit_callback`, `reset_scheme`, `update` |
| `ph_impulse` | `stype_item` | `reset_scheme`, `update` |
| `ph_car` | `stype_item` | `net_destroy`, `reset_scheme`, `save`, `update` |
| `ph_button` | `stype_item` | `hit_callback`, `reset_scheme`, `update`, `use_callback` |
| `ph_code` | `stype_item` | `deactivate`, `reset_scheme`, `update`, `use_callback` |
| `ph_sound` | `stype_item` | `deactivate`, `hit_callback`, `reset_scheme`, `save`, `update` |
| `ph_force` | `stype_item` | `reset_scheme`, `update` |
| `ph_on_death` | `stype_item` | `death_callback`, `reset_scheme`, `update` |
| `ph_oscillate` | `stype_item` | `reset_scheme`, `update` |
| `fx_sound` | `stype_item` | `reset_scheme`, `update` |
| `heli_move` | `stype_heli` | `reset_scheme`, `save`, `update`, `waypoint_callback` |
| `sr_no_weapon` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_tip` | `stype_restrictor` | `reset_scheme`, `update` |
| `sr_subtitle` | `stype_restrictor` | `reset_scheme`, `update` |
| `sr_teleport` | `stype_restrictor` | `update` |
| `sr_sound` | `stype_restrictor` | `deactivate`, `reset_scheme`, `update` |
| `sr_idle` | `stype_restrictor` | `reset_scheme`, `update` |
| `sr_territory` | `stype_restrictor` | `death_callback`, `hit_callback`, `update` |
| `sr_danger` | `stype_restrictor` | `deactivate`, `update` |
| `sr_light` | `stype_restrictor` | `reset_scheme`, `update` |
| `sr_particle` | `stype_restrictor` | `deactivate`, `reset_scheme`, `update` |
| `sr_mapspot` | `stype_restrictor` | `reset_scheme`, `update` |
| `sr_sound_act` | `stype_restrictor` | `deactivate`, `reset_scheme`, `update` |
| `sr_timer` | `stype_restrictor` | `deactivate`, `update` |
| `sr_psy_antenna` | `stype_restrictor` | `deactivate`, `load`, `reset_scheme`, `save`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_postprocess` | `stype_restrictor` | `deactivate`, `reset_scheme`, `update` |
| `sr_aes_deadzone` | `stype_restrictor` | `deactivate`, `reset_scheme`, `update` |
| `sr_sleep` | `stype_restrictor` | `deactivate`, `reset_scheme`, `switch_state`, `update` |
| `sr_cutscene` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_deadrad` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_deadpsy` | `stype_restrictor` | `deactivate`, `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_deadspori` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_water` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |
| `sr_zone_dead` | `stype_restrictor` | `reset_scheme`, `switch_state`, `update`, `zone_enter`, `zone_leave` |

## Примечания

- `activate_scheme` — только stalker (через planner/action).
- `reset_scheme` — mobile/item/restrictor/heli и action-ы.
- `update` — mobile/item/restrictor/heli из биндера; у stalker обычно `execute`.
- `execute/initialize/finalize` — planner action, не события `xr_logic`.
- `zone_enter/zone_leave` — внутренние методы рестрикторов, не callback-и движка.
- Методы, унаследованные/добавленные динамически, не видны.
