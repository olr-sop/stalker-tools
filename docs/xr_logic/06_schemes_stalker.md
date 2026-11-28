# 06. Схемы сталкеров (`stype_stalker`)

**Версия 1.0 — 2026-11-28.**
**Область:** 30 зарегистрированных stalker-схем. Карточки — по шаблону из `PLAN.md`.
**Статус:** базовые карточки; глубокие разборы добавляются обновлениями.

---

## 1. Обзор

| Схема | Файл | `active` в корпусе | Основные поля | События |
|---|---|---:|---|---|
| `walker` | `xr_walker.script` | 179 | `path_walk*`, `path_look`, `team`, `sound_idle`, `def_state_*` | `activate_scheme`, `execute`, `finalize` |
| `remark` | `xr_remark.script` | 121 | `snd`, `anim`, `tips`, `target` | `activate_scheme`, `update`, `execute`, `finalize` |
| `sleeper` | `xr_sleeper.script` | 0 | `path_main*`, `wakeable` | `activate_scheme`, `execute`, `finalize` |
| `kamp` | `xr_kamp.script` | 17 | `center_point*`, `radius`, `avoid_pos`, `def_state_moving` | `activate_scheme`, `deactivate`, `death_callback`, `net_destroy` |
| `camper` | `xr_camper.script` | 22 | `path_walk*`, `path_look*`, `sniper`, `no_retreat`, `shoot`, `radius` | `activate_scheme`, `execute`, `finalize` |
| `patrol` | `xr_patrol.script` | 0 | `path_walk*`, `path_look`, `formation`, `move_type`, `commander` | `activate_scheme`, `deactivate`, `death_callback`, `net_destroy`, `callback` |
| `meet` | `xr_meet.script` | 0 (generic) | `meet_state`, `victim`, `use`, `meet_dialog`, `zone` | `update`, `use_callback`, диалоги |
| `actor_dialogs` | `xr_meet.script` | 0 (generic) | `meet`, `meet_state`, `victim`, `use`, `disable` | диалоги |
| `danger` | `xr_danger.script` | 0 (generic) | `danger`, `ignore_distance*`, `danger_inertion_time*` | evaluator |
| `combat` | `xr_combat.script` | 0 (generic) | `on_combat`, `combat_type` | evaluator/checker |
| `combat_ignore` | `xr_combat_ignore.script` | 0 (generic) | `combat_ignore`, `combat_ignore_cond`, `keep_when_attacked` | `enemy_callback`, `hit_callback` |
| `use` | `xr_use.script` | 0 (generic) | `on_use` | `use_callback` |
| `hit` | `xr_hit.script` | 0 (generic) | `on_hit` | `hit_callback` |
| `death` | `xr_death.script` | 0 (generic) | `on_death`, `on_info*` | `death_callback` |
| `wounded` | `xr_wounded.script` | 0 (generic) | `wounded`, `hp_*`, `psy_state`, `help_*` | `update`, `hit_callback` |
| `help_wounded` | `xr_help_wounded.script` | 0 (generic) | `help_wounded_enabled` | `update` |
| `abuse` | `xr_abuse.script` | 0 (generic) | — | evaluator/action |
| `follower` | `xr_attendant.script` | 0 | `leader`, `anim_*`, `snd`, `formation_line`, `distance` | `update`, `death_callback`, `net_destroy` |
| `heli_hunter` | `xr_heli_hunter.script` | 0 | `dist`, `actor_dist` | `update` |
| `rest` | `xr_rest.script` | 0 | `path_rest*` | `update` |
| `test` | `xr_test.script` | 0 | `path_walk*`, `path_look`, `team` | как walker |
| `ai_corpse_detection` | `olr_ai_corpse_detection.script` | 0 | `enable`, `detect_dist`, `search_time`, ... | action |
| `ai_gather_items` | `olr_ai_gather_items.script` | 0 | `enable`, `max_detect_dist`, ... | action |
| `olr_hideout` | `olr_ai_hideout.script` | 0 | — | action/callbacks |
| `ai_ladders` | `xrs_ladder.script` | 0 | — | hooks |
| `ai_tradings` | `olr_ai_trade.script` | 0 | `economy_mode`, `trader_pays`, ... | action |
| `trader` | `xrs_trade.script` | 0 | — | trade |
| `follower_agree` | `olr_ai_follower_agree.script` | 0 (generic) | — | диалоги |
| `trade_agree` | `olr_ai_trade_agree.script` | 0 (generic) | — | диалоги |
| `reactions` | `xr_reactions.script` | 0 (не зарегистрирован) | `reactions` | — |

`*` — обязательное поле.

---

## 2. `walker`

### Назначение

Основная схема движения сталкера по патрульному пути с периодической проверкой условий перехода.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_walk` | да | — | основной путь |
| `path_look` | нет | — | путь взгляда |
| `team` | нет | — | команда синхронизации |
| `sound_idle` | нет | `""` | звук простоя |
| `def_state_standing` | нет | `""` | состояние стоя |
| `def_state_moving1..3` | нет | `""` | состояния движения |

### Механика

- `add_to_binder` создаёт `evaluator_need_walker` и `action_walker_activity`, добавляет предусловия (`alive`, `danger=false`, `enemy=false`, `anomaly=false`, `need_walker=true`) и эффект `need_walker=false`.
- `action_walker_activity:reset_scheme` проверяет `path_walk`/`path_look`, парсит waypoints и вызывает `move_mgr:reset`.
- `activate_scheme` сбрасывает `signals` и вызывает `reset_scheme`.
- `execute` обновляет `move_mgr` и вызывает `try_switch_to_another_section`.
- `finalize` вызывает `move_mgr:finalize` и сбрасывает звук.

### Переходы

Поддерживаются все `on_*` из `cfg_get_switch_conditions`; чаще всего `on_info`, `on_actor_dist_*`, `on_signal`, `on_timer`.

### Ошибки

- нет `path_walk` → `abort`;
- путь не существует → `abort`;
- `path_look` задан, но пути нет → `abort`;
- `on_info2` без `on_info` → не читается;
- `def_state_*` с несуществующим состоянием → `state_mgr` может не найти анимацию.

---

## 3. `remark`

### Назначение

Стоячая сцена: поворот к цели, анимация, звук, подсказка; затем переход по условиям.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `snd` | нет | `""` | звук |
| `anim` | нет | `"wait"` | анимация; `idle` запрещён |
| `tips` | нет | `""` | подсказка |
| `tips_sender` | нет | `""` | отправитель подсказки |
| `snd_anim_sync` | нет | `false` | синхронизировать звук с анимацией |
| `anim_reset` | нет | `true` | сбрасывать анимацию |
| `target` | нет | `"nil"` | `actor`, story_id, `path,wp`, job name |

### Механика

- `action_remark_activity:activate_scheme` сбрасывает сигналы и флаги, инициализирует состояние.
- `get_target` разрешает цель: `actor`, story_id, патрульный путь+waypoint, работа гулага.
- `update` проигрывает поворот/анимацию/звук; по завершении выставляет сигналы `sound_end`, `action_end`, `anim_end`.
- `execute` вызывает `try_switch_to_another_section`.
- `finalize` сбрасывает состояние/звук.

### Ошибки

- `anim = idle` → `abort`;
- `target` — несуществующий story_id/путь → цель не инициализируется, сцена зависает;
- `tips` без `tips_sender` → подсказка может не показаться;
- `snd_anim_sync` и `snd` без анимации — звук может не проиграться.

---

## 4. `sleeper`

### Назначение

Спящий/сидящий сталкер; просыпается при приближении/условии.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_main` | да | — | путь из 1 или 2 waypoints |
| `wakeable` | нет | `false` | сидеть вместо сна |

### Механика

- `reset_scheme` проверяет `path_main`: 1 waypoint → walk + look = path; 2 waypoints → walk/look по точкам.
- `move_mgr:reset` с отключённой валидацией путей.
- `callback` переключает состояние в `sleep`/`sit`.
- `execute` в `walking` ждёт `arrived_to_first_waypoint`, затем `try_switch`; в `sleeping` — `try_switch` + звук сна.

### Ошибки

- `path_main` с 0 или >2 waypoints → `abort`;
- нет `path_main` → `abort`;
- `wakeable` не bool → false.

---

## 5. `kamp`

### Назначение

Лагерь: NPC занимает место у костра/центра, ждёт, реагирует на трупы, может уходить/возвращаться.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `center_point` | да | — | имя лагеря/точки |
| `radius` | нет | 2 | радиус мест |
| `avoid_pos` | нет | 0 | избегать позиции |
| `def_state_moving` | нет | `"walk"` | состояние движения |

### Механика

- `set_scheme` создаёт/берёт `kamps[center_point]` (`CKampManager`) и добавляет NPC.
- `add_to_binder` создаёт evaluator-ы `kamp_end`, `on_position`, `see_deadman`, `can_move_deadman` и action-ы `wait`, `go_position`, `go_to_deadman`, `move_deadman`.
- `action_wait:deactivate/death_callback/net_destroy` уменьшают population.
- `CKampManager` управляет местами, ролями, состояниями.

### Ошибки

- нет `center_point` → `abort`;
- `center_point` не существует в AI-сетке → лагерь не соберётся;
- `radius` меньше числа NPC → часть не найдёт место;
- `see_deadman` для зомби/торговцев принудительно false.

---

## 6. `camper`

### Назначение

Стрелок на позиции: сканирует, стреляет, отступает/не отступает, переходит в ближний бой.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_walk` | да | — | позиция/путь |
| `path_look` | да | — | направление |
| `sniper` | нет | false | снайпер |
| `no_retreat` | нет | false | не отступать; запрещено со `sniper` |
| `shoot` | нет | `"always"` | режим стрельбы |
| `radius` | нет | 20 | радиус |
| `def_state_*` | нет | `""` | состояния |
| `scantime_free` | нет | 60000 | время свободного сканирования |
| `attack_sound` | нет | `"fight_attack"` | звук атаки |
| `enemy_idle` | нет | 60000 | время забывания врага |

### Механика

- `add_to_binder` создаёт `evaluator_end`, `evaluator_close_combat`, `action_patrol`.
- `action_patrol` сканирует, выбирает точку, стреляет, обрабатывает danger, переходит в ближний бой.
- `execute` вызывает `try_switch_to_another_section`.

### Ошибки

- `sniper=true` и `no_retreat=true` → `abort`;
- нет `path_walk`/`path_look` → `abort`;
- `attack_sound=false` → nil (отключено);
- `enemy_idle` меньше времени анимации → враг «забывается» раньше.

---

## 7. `patrol`

### Назначение

Групповой патруль: командир ведёт группу, остальные держат формацию.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_walk` | да | — | путь |
| `path_look` | нет | — | взгляд |
| `formation` | нет | `"back"` | формация |
| `move_type` | нет | `"patrol"` | тип движения |
| `commander` | нет | false | командир |
| `def_state_*` | нет | `""` | состояния |
| `animation` | нет | `""` | анимация |

### Механика

- `set_scheme` создаёт/берёт `patrols[path_name]` (`PatrolManager`) и добавляет NPC.
- `add_to_binder` создаёт `action_commander` (если командир) и `action_patrol`.
- `action_patrol` запрашивает команду у менеджера, двигается, вызывает `try_switch`.
- `PatrolManager` хранит позиции, формации, командира.

### Ошибки

- нет `path_walk` → `abort`;
- несколько командиров на путь → конфликт;
- `formation` неизвестна → менеджер может не найти позицию;
- `move_type` неизвестен → движение не начнётся.

---

## 8. `meet` и `actor_dialogs`

### Назначение

Диалоги/встречи: NPC подходит, поворачивается, проигрывает приветствие, открывает диалог.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `meet` | нет | — | секция встречи |
| `meet_state` | нет | — | состояние встречи |
| `meet_state_wpn` | нет | — | состояние с оружием |
| `init_meet` | нет | — | начальная встреча |
| `victim` | нет | — | кто жертва |
| `victim_wpn` | нет | — | жертва с оружием |
| `use` | нет | — | использовать |
| `use_wpn` | нет | — | использовать оружие |
| `meet_dialog` | нет | — | диалог |
| `zone` | нет | — | зона |
| `synpairs` | нет | — | синхропары |
| `precond` | нет | — | предусловие |
| `abuse` | нет | — | abuse |
| `id` | нет | — | id |
| `disable` | нет | — | отключить |

### Механика

- `xr_meet.set_meet`/`set_actor_dialogs` создают storage и action.
- `dialog_manager` управляет диалогами; `reset_meet` сбрасывает состояние при смене секции.
- `use_callback` обрабатывает использование NPC.

### Ошибки

- `meet_state` с несуществующей анимацией → NPC не подойдёт;
- `meet_dialog` с несуществующим диалогом → диалог не откроется;
- `disable` без условия → встреча отключена всегда.

> Глубокая карточка `xr_meet` будет добавлена отдельным обновлением: там сложный `dialog_manager`, `synpairs`, `abuse`, `zone`.

---

## 9. Generic-схемы

### 9.1. `danger`

- `xr_danger.set_danger` всегда для stalker.
- Заменяет `stalker_ids.property_danger` на `evaluator_danger`.
- `reset_danger` читает `danger` из активной секции: `ignore_types`, `ignore_distance*`, `danger_inertion_time*`.
- `ignore_distance*` возводятся в квадрат (`^2`), потому что сравнение с `distance_to_sqr`.
- По умолчанию: 150/15/10/150/50 м; инерция 20/10/60/15/30 сек.

### 9.2. `combat`

- `xr_combat.set_combat_checker` читает `on_combat` (секция) из `[logic]`.
- `add_to_binder` создаёт `evaluator_check_combat`, `evaluator_enemy`.
- `set_combat_type` вызывается при входе в бой.
- `disable_scheme` снимает checker.

### 9.3. `combat_ignore`

- `set_combat_ignore_checker` читает `combat_ignore` (секция) из `[logic]`.
- `add_to_binder` создаёт `action_process_enemy`; `enemy_callback` и `hit_callback`.
- `reset_combat_ignore` читает `combat_ignore_cond` и `combat_ignore_keep_when_attacked` из **активной секции**.
- `is_enemy` учитывает `keep_when_attacked`, отношение, врага.

### 9.4. `use`, `hit`, `death`

- `use` — `on_use` (секция) → `set_use_checker`, action `action_process_use`, `use_callback`.
- `hit` — `on_hit` → `set_hit_checker`, action `action_process_hit`, `hit_callback`.
- `death` — `on_death` → `set_death`, action `action_process_death`, `death_callback`.
- Все три — простые event-actions, без собственного `update`.

### 9.5. `wounded` / `help_wounded`

- `wounded` — сложная схема: `hp_state`, `hp_state_see`, `psy_state`, `hp_victim`, `hp_cover`, `hp_fight`, `syndata`, `help_dialog`, `help_start_dialog`, `stop_bleeding`, `use_medkit`, `decision_delay_*`.
- `help_wounded` — `help_wounded_enabled`.
- Обе работают через `update`/`hit_callback`; глубокая карточка — отдельно.

### 9.6. `abuse`

- `set_abuse` всегда для stalker; создаёт `CAbuseManager`.
- `add_abuse`, `clear_abuse`, `disable_abuse`, `enable_abuse`, `is_abuse`.
- Используется диалогами/ударом.

---

## 10. Остальные stalker-схемы

| Схема | Карточка | Статус |
|---|---|---|
| `follower` | `xr_attendant`: `leader`, `anim_walk/run/sprint`, `snd`, `formation_line`, `stub_for_corpse`, `dont_change_job`, `distance` | нужна глубокая карточка |
| `heli_hunter` | `dist`, `actor_dist`; преследует вертолёт | нужна глубокая карточка |
| `rest` | `path_rest`; отдых | нужна глубокая карточка |
| `test` | отладочная, как walker | не для продакшена |
| `ai_corpse_detection` | OLR: обнаружение трупов | нужна глубокая карточка |
| `ai_gather_items` | OLR: сбор предметов | нужна глубокая карточка |
| `olr_hideout` | OLR: укрытие | нужна глубокая карточка |
| `ai_ladders` | OLR: лестницы | нужна глубокая карточка |
| `ai_tradings` | OLR: торговля | нужна глубокая карточка |
| `trader` | OLR: торговец | нужна глубокая карточка |
| `follower_agree` | диалог согласия компаньона | нужна глубокая карточка |
| `trade_agree` | диалог согласия торговли | нужна глубокая карточка |
| `reactions` | не зарегистрирован | мёртвая |

---

## 11. Ссылки

- `xr_walker.script:103-162`.
- `xr_remark.script:198-308`.
- `xr_sleeper.script:145-189`.
- `xr_kamp.script:1197-1304`.
- `xr_camper.script:512-589`.
- `xr_patrol.script:661-744`.
- `xr_danger.script:257-302`.
- `xr_combat.script:83-139`.
- `xr_combat_ignore.script:82-111`.
- `xr_use.script:112-128`, `xr_hit.script:31-56`, `xr_death.script:36-62`.
- `xr_meet.script`, `xr_wounded.script`, `xr_help_wounded.script`, `xr_abuse.script`.

---

## 12. Открытые вопросы

- `follower`/`follower_agree`/`trade_agree` — кто и когда включает, какие диалоги обязательны?
- `olr_hideout` вызывается дважды в `enable_generic_schemes`; как это влияет на callback order?
- `ai_tradings` и `trader` — пересечение; кто в итоге владеет торговлей?
- `wounded` — приоритеты состояний и взаимодействие с `help_wounded`.
- `patrol` — как выбирается командир, что при его смерти.

---

## Обновление 1 — 2026-11-28 — глубокие карточки `wounded` и `meet`

### `wounded` (`xr_wounded.script`)

**Тип:** generic, `stype_stalker`.
**Включение:** поле `wounded` в `[logic]` или активной секции.
**Файл:** 727 строк; `set_wounded` (559), `reset_wounded` (568), `init_wounded` (587).

#### Поля

| Поле | Где | Смысл |
|---|---|---|
| `wounded` | `[logic]`/секция | имя секции настроек |
| `hp_state` | секция | `dist|state@sound` для обычного ранения |
| `hp_state_see` | секция | то же, когда NPC видит актора |
| `psy_state` | секция | пси-ранение |
| `hp_victim` | секция | кому помогать/кого винит |
| `hp_cover` | секция | укрытие |
| `hp_fight` | секция | может ли драться |
| `syndata` | секция | синхропары state@sound |
| `help_dialog` | секция | диалог помощи |
| `help_start_dialog` | секция | стартовый диалог |
| `stop_bleeding` | `[xr_wounded]` в `olr_script_configs.ltx` | лечить раны |
| `use_medkit` | секция | может ли есть аптечку |
| `decision_delay_min/max_minutes` | `[xr_wounded]` | окно решения |

#### Формат `parse_data`

`hp_state = "10|wounded_heavy@help_heavy"`:

- `10` — порог здоровья (проценты);
- `wounded_heavy` — состояние;
- `help_heavy` — звук/тема (опционально).

`get_key_from_distance` перебирает пороги; выбирается первый, где `dist >= health`. Поэтому порядок порогов в строке важен.

#### Логика `Cwound_manager:update`

1. `hp = 100 * health`, `psy = 100 * psy_health`.
2. `process_psy_wound(psy)` → `state, sound`.
3. Если psy не сработал:
   - `process_fight(hp)`, `process_victim(hp)`;
   - `process_hp_wound(hp)` → `state, sound` (с `hp_state_see`, если видит актора).
4. `pstor_store`: `wounded_state`, `wounded_sound`, `wounded_fight`, `wounded_victim`.
5. `process_timers()`:
   - `wounded_since`;
   - `wounded_self_heal_at = since + random(min,max)`;
   - `wounded_death_at = since + 2h`;
   - `wounded_hp0`, `wounded_last_drain_sec`;
   - `wounded_sos_done`.
6. Если `stop_bleeding` и state != nil — `heal_wounds(100)`.

#### `action_wounded`

- `initialize`: `movement_enabled(false)`, `disable_trade`, `wounded(true)`, стартовый диалог.
- `execute`:
  - определяет victim (`actor`, story_id);
  - `enable_talk`/`disable_talk` в зависимости от отношения;
  - `state_mgr.set_state(state, ..., look_object=victim)`;
  - ест аптечку, если `use_medkit`;
  - звук;
  - `try_switch_to_another_section`.
- `finalize`: вернуть движение/торговлю, снять `wounded`, убрать спот, очистить pstor-таймеры.

#### API

- `is_wounded(npc)` — state != nil;
- `is_heavy_wounded_by_id(id)`;
- `is_psy_wounded_by_id(id)` — `psy_pain`, `psy_armed`, `psy_shoot`, `psycho_pain`, `psycho_shoot`;
- `unlock_medkit(npc)` — разрешить внешнее лечение;
- `hit_callback(npc_id)` — пересчитать при ударе.

#### Ошибки

- нет `hp_state` → дефолт по community; для нестандартного NPC может быть неожиданно;
- `hp_state_see` без ключа, который есть в `hp_state` → `nil` state;
- `wounded` в `[logic]`, а настройки в state-секции — `reset_wounded` читает `section`; проверять;
- `use_medkit=true`, но у NPC нет аптечки — лечение не произойдёт;
- `stop_bleeding` кэшируется при старте (`settings_loaded`), правка конфига требует рестарта.

---

### `meet` (`xr_meet.script`)

**Тип:** generic, `stype_stalker`.
**Включение:** поле `meet` в `[logic]` или активной секции.
**Файл:** 768 строк; `set_meet` (429), `reset_meet` (433), `init_meet` (452).

#### Поля

| Поле | Смысл |
|---|---|
| `meet_state` | `dist|state@sound` для обычной встречи |
| `meet_state_wpn` | то же, если у актора оружие |
| `init_meet` | начальное состояние |
| `victim` | кому смотрит/кого видит |
| `victim_wpn` | то же с оружием |
| `use` | condlist: можно ли использовать (`true`/`false`/`self`) |
| `use_wpn` | то же с оружием |
| `meet_dialog` | condlist стартового диалога |
| `zone` | `zone|state@sound` |
| `synpairs` | `state@sound` синхропары |
| `precond` | `usability`/`visibility` |
| `abuse` | `true`/`false` — включить abuse |
| `id` | для `actor_dialogs`: список диалогов |
| `disable` | для `actor_dialogs`: список запрещённых |

#### Формат `parse_data`

`meet_state = "2|wait@wait"`:

- `2` — дистанция;
- `wait` — состояние;
- `wait` — звук.

`get_key_from_distance` возвращает первый ключ, где `dist >= self.dist`; порядок важен.

#### `Cmeet_manager:update`

1. `meet_dialog` — выбрать стартовый диалог, `set_start_dialog`/`restore_default_start_dialog`.
2. `process_use(talking, npc_pos, actor_pos)`:
   - спящих нельзя использовать;
   - если у актора оружие — `use_wpn`, иначе `use`;
   - `true` → `enable_talk`; `false` → `disable_talk`/`stop_talk`; `self` → `run_talk_dialog`;
   - если говорит и дистанция > 3 м — `stop_talk`.
3. `precond`:
   - `usability` и не говорит → state/sound = nil;
   - `visibility` и не видит и не говорит → nil.
4. `dist` — 0, если говорит, иначе расстояние.
5. `process_victim` — `victim`/`victim_wpn`.
6. `process_zone` — если зона совпала, state/sound из `zone`, victim = actor.
7. Иначе `process_meet(talking)`:
   - оружие и не друг → `meet_state_wpn`;
   - иначе `meet_state`;
   - если говорит — звук не играет.

#### `actor_dialogs`

- Отдельная generic-схема, тот же файл.
- `set_actor_dialogs` читает `id` и `disable` из секции диалогов и кладёт в `db.storage[id].actor_dialogs`/`actor_disable`.
- `dialog_manager_reset` для mobile сбрасывает стартовый диалог.
- `disable_scheme` очищает оба поля.

#### Ошибки

- `meet_state` с порогами не по возрастанию → неверный выбор;
- `use` condlist возвращает не `true/false/self` → ничего не произойдёт;
- `precond=usability` без `use` → NPC может не заговорить;
- `meet_dialog` с несуществующим диалогом → `set_start_dialog` не сработает;
- `abuse=true` и агрессивный NPC → NPC может обижаться на использование;
- `victim` story_id не существует → `story_object` вернёт nil.

---

### Что это дало для валидатора

- `wounded` и `meet` читают поля через свои парсеры (`parse_data`, `parse_zone_data`, `parse_syn_data`), а не только `cfg_get_*`. Сканер полей видит имена, но не формат `dist|state@sound`.
- Для правил XL008/XL015 нужно добавить схемные парсеры, иначе будут ложные срабатывания.
- `wounded`/`meet` — главные кандидаты на отдельные проверки формата порогов и ссылок на состояния/звуки.

---

## Обновление 2 — 2026-11-28 — порядок порогов `meet`/`wounded`

В карточках выше сказано «порядок важен», но не указано направление. Уточнение:

- `get_key_from_distance` в `xr_meet` и `xr_wounded` идёт по массиву и **запоминает последний** элемент, у которого `dist >= current`, а возвращает его при первом `dist < current`.
- Поэтому правильный порядок — **убывающий** (far → near), например `30|hello|20|wait`, а не `20|...|30|...`.
- Валидатор: XL041 (P2) ругается на возрастающий/немонотонный порядок.
- `victim = nil`, `victim = true/false` — валидные special cases, не ошибка XL040.

Это исправляет первую версию правила, которая ошибочно требовала возрастания.
