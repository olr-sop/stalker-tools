# 13. Сквозные примеры с трассировкой

**Версия 1.0 — 2026-11-28.**
**Назначение:** показать полный путь от LTX до события/перехода. Примеры минимальные, но структурно совпадают с реальными файлами OLR.

---

## 1. Минимальный `walker`

### LTX

```ini
[logic]
active = walker

[walker]
path_walk = test_walk
path_look = test_look
on_info = {+test_done} remark
```

### Что нужно

- `test_walk` и `test_look` — пути в AI-сетке уровня.
- Схема `walker` зарегистрирована (`modules.script`).
- Файл `xr_walker.script` содержит `set_scheme` и `add_to_binder`.

### Трассировка

```text
net_spawn
  configure_schemes(..., "logic", stype_stalker)
  determine_section_to_activate -> "walker"
  activate_by_section("walker", loading=false)
    overrides = cfg_get_overrides(..., "walker")
    reset_generic_schemes_on_scheme_switch(..., "walker")
    set_scheme(npc, ini, "walker", "walker", gulag_name)
      assign_storage_and_bind -> db.storage[id].walker
      add_to_binder -> evaluator_need_walker + action_walker_activity
      st.logic = cfg_get_switch_conditions(..., "walker")
      st.path_walk = "test_walk"
      st.path_look = "test_look"
    active_section = "walker"
    active_scheme = "walker"
    send_to_nearest_accessible_vertex(npc, ...)
    issue_event(activate_scheme)
      action_walker_activity:activate_scheme(loading=false, npc)
        st.signals = {}
        reset_scheme -> move_mgr:reset(...)
```

### Ошибки, которые ловит стенд

- нет `path_walk` → `XL007`;
- нет секции `remark` → `XL013`;
- `on_info2` без `on_info` → `XL018`;
- `active` без else — здесь не нужно, else есть (`active = walker` — одна безусловная ветка).

---

## 2. `active` с условием и else

```ini
[logic]
active = {+quest_started} walker_quest, walker_idle

[walker_quest]
path_walk = quest_walk
on_info = {-quest_started} walker_idle

[walker_idle]
path_walk = idle_walk
on_info = {+quest_started} walker_quest
```

### Трассировка

```text
determine_section_to_activate
  cfg_get_condlist(..., "active")
  pick_section_from_condlist:
    ветка 1: {+quest_started} -> walker_quest, если инфопоршн есть
    ветка 2: else -> walker_idle
```

### Ошибки

- нет `walker_idle` → `XL013` (P0 для `active`);
- нет else → `XL019` (P0);
- `on_info` без условия (`on_info = walker_idle`) — валидно, но сработает всегда; стенд предупредит `XL021`, если цель та же.

---

## 3. `ph_door`

```ini
[logic]
active = ph_door@locked

[ph_door@locked]
locked = true
snd_open_start = trader_door_locked
on_info = {+open_rost_old_door} ph_door@open %=play_snd(device\door\door_servomotor)%

[ph_door@open]
closed = false
locked = false
on_use = ph_door@closed
snd_open_start = trader_door_open_start
snd_close_start = trader_door_close_start
snd_close_stop = trader_door_close_stop

[ph_door@closed]
closed = true
locked = false
on_use = ph_door@open
snd_open_start = trader_door_open_start
snd_close_start = trader_door_close_start
snd_close_stop = trader_door_close_stop
```

### Что делает схема

- `set_scheme` читает `closed`, `locked`, `snd_*`, `tip_*`, `hit_on_bone`, `no_force`, `show_tips`.
- `add_to_binder` создаёт action `action_door` и подписывает его на события.
- `on_use` обрабатывается не condlist-ом, а action-ом двери: `use_callback` → `try_switch_to_another_section`?
  Для `ph_door` `on_use` — это поле, которое читает action, а не `xr_logic.cfg_get_switch_conditions`. Проверить в `ph_door.script`.

### Трассировка

```text
activate_by_section("ph_door@locked", loading=false)
  set_scheme -> st.closed = true, st.locked = true, ...
  add_to_binder -> action_door
  issue_event(reset_scheme)
    action_door:reset_scheme -> применить closed/locked к объекту

use_object
  generic_physics_binder:use_callback
    issue_event(use_callback)
      action_door:use_callback -> try_switch_to_another_section / открыть
```

### Ошибки

- `on_use` указывает на несуществующую секцию → `XL013`;
- `closed`/`locked` не bool → `XL012`;
- дверь без `[logic]` → биндер не создастся.

---

## 4. `sr_timer`

```ini
[logic]
active = sr_timer

[sr_timer]
type = dec
start_value = 10
on_value = 0 | sr_idle@done
timer_id = test_timer

[sr_idle@done]
```

### Что делает

- `sr_timer` — рестриктор; активируется через `actor_update` (раз в ~200 мс).
- `set_scheme` читает `type`, `start_value`, `on_value`, `timer_id`, `string`.
- `add_to_binder` создаёт action/таймер.
- `on_value` — не condlist `on_info`, а поле схемы: при достижении значения вызывается `try_switch_to_another_section` с condlist.

### Трассировка

```text
restrictor:actor_update
  initialize_obj -> activate_by_section("sr_timer", false)
  issue_event(reset_scheme)
  action_timer:reset_scheme -> start_value
  ...
  update (раз в ~200 мс)
    action_timer:execute -> уменьшить значение
    if value == on_value:
      try_switch_to_another_section -> "sr_idle@done"
```

### Ошибки

- `start_value` не число → `XL012`;
- `on_value` без `|` → `XL024`/`XL015`;
- цель `sr_idle@done` не существует → `XL013`;
- рассчитывать на точность 1 мс — ошибка (обновление раз в ~200 мс).

---

## 5. `mob_trader` (фрагмент)

```ini
[logic]
active = mob_trader@new_start_wait
on_trade = mob_trade@new
trade = misc\trade_trader.ltx

[mob_trader@new_start_wait]
anim_global = chair_hack_idle
on_timer = 5000| mob_trader@new_start_intro1
can_talk = true
tip_text =

[mob_trader@new_start_intro1]
anim_global = chair_hack_to_desk
on_signal = animation_end| mob_trader@new_start_intro2 %+esc_trader_hello_played%
can_talk = true
tip_text =
```

### Что делает

- `mob_trader` — mobile-схема; активируется через `bind_monster:net_spawn`.
- `on_timer` считается от `activation_time`; `on_signal` — от `st.signals`.
- `animation_end` выставляет action схемы; сигнал остаётся до активации следующей секции.
- `can_talk`, `tip_text` читаются `set_scheme`/`reset_scheme`.

### Трассировка

```text
bind_monster:net_spawn
  xr_gulag.setup_gulag_and_logic_on_spawn
    initialize_obj -> configure_schemes -> determine_section_to_activate
    activate_by_section("mob_trader@new_start_wait", false)
      set_scheme -> st.anim_global = "chair_hack_idle", st.can_talk = true
      issue_event(reset_scheme)
...
update
  issue_event(update)
    action_mob_trader:update -> проверить on_timer/on_signal
      on_timer 5000 -> switch_to_section("mob_trader@new_start_intro1")
        deactivate old
        activate new
```

### Ошибки

- 65 состояний — легко получить недостижимую секцию (`XL013`/`XL023`);
- `on_signal` без сброса — повторные срабатывания;
- `on_timer` на mobile обновляется из биндера, возможен двойной `update` при surge.

---

## 6. `danger` + `meet` (generic)

```ini
[logic]
active = walker
combat_ignore = combat_ignore

[walker]
path_walk = guard_walk
danger = danger_condition@guard
meet = meet@guard
combat_ignore_cond = always

[danger_condition@guard]
ignore_distance = 10

[meet@guard]
meet_state = 2 | guard_walk@talk
victim = 2 | actor
use = true
```

### Что происходит

1. `configure_schemes` вызывает `disable_generic_schemes`/`enable_generic_schemes`.
2. `xr_danger.set_danger` создаёт `db.storage[id].danger` и заменяет evaluator `property_danger`.
3. `xr_combat_ignore.set_combat_ignore_checker` создаёт `st.combat_ignore` и action.
4. `xr_meet.set_meet` создаёт `st.meet` и action диалога.
5. При активации `walker` `reset_generic_schemes_on_scheme_switch` вызывает `xr_danger.reset_danger`, `xr_meet.reset_meet` и т.д. — они читают `danger`, `meet` из **активной секции**.

### Ошибки

- `danger_condition@guard` не существует → `xr_danger.reset_danger` прочитает nil и использует дефолты (не всегда ошибка, но подозрительно);
- `meet@guard` не существует → `xr_meet.reset_meet` может упасть/не настроиться;
- `combat_ignore_cond` в `[logic]` вместо `walker` → не применится (XL009).

---

## 7. Как читать трассировку

Каждая строка — событие или вызов. Формат:

```text
<источник> <действие> [аргументы] -> <результат>
```

Пример:

```text
bind_monster:update -> issue_event(active, "update")
  action_mob_walker:update -> try_switch_to_another_section
    pick_section_from_condlist -> "mob_walker@point2"
    switch_to_section -> deactivate "mob_walker@point1"
    activate_by_section -> reset_scheme "mob_walker@point2"
```

Если в трассировке нет ожидаемого шага, ищите:

1. тот ли `stype`;
2. тот ли биндер;
3. активна ли схема (`active_section`);
4. реализован ли метод события;
5. не съел ли событие `pcall`/`abort`.

---

## 8. Ссылки

- `mil_toad.ltx` — реальный `mob_trader`.
- `ros_code_door_1.ltx` — реальный `ph_door`.
- `swa_stalker_bullfrog.ltx` — `walker` + `danger`.
- `yan_scientist_professor.ltx` — `walker` + `combat_ignore` + `meet`.
- `xr_walker.script`, `ph_door.script`, `sr_timer.script`, `mob_trader.script`, `xr_danger.script`, `xr_meet.script`.

---

## Обновление 1 — 2026-11-28 — подтверждение по `ph_door.on_use`

В примере 3 было написано «проверить в `ph_door.script`». Проверено:

- `ph_door.set_scheme` читает `st.on_use = xr_logic.cfg_get_condlist(ini, section, "on_use", npc)` (строки 281).
- `action_door:try_switch` (строки 200–209) вызывает `xr_logic.pick_section_from_condlist(db.actor, self.object, self.st.on_use.condlist)` и переключает секцию.
- `action_door:use_callback` (строки 211–228) вызывает `try_switch`.

То есть `on_use` — не поле `cfg_get_switch_conditions`, а отдельный condlist, который обрабатывает action двери. Пример 3 в остальном верен.
