# 08. Схемы физических объектов (`stype_item`)

**Версия 1.0 — 2026-11-28.**
**Область:** 15 зарегистрированных item-схем (14 файлов + `ph_camera` без файла).
**Особенность типа:** биндер `bind_physic_object` / `bind_car`; `initialize_obj` вызывается на первом `update`, а не в `net_spawn`; активация шлёт `reset_scheme`.

---

## 1. Обзор

| Схема | Файл | `active` | Ключевые поля | События |
|---|---|---:|---|---|
| `ph_idle` | `ph_idle.script` | 62 | `hit_on_bone`, `nonscript_usable`, `on_use`, `tips` | `update`, `hit_callback`, `use_callback`, `deactivate` |
| `ph_door` | `ph_door.script` | 47 | `closed`, `locked`, `no_force`, `show_tips`, `snd_*`, `on_use` | `reset_scheme`, `update`, `use_callback`, `hit_callback`, `deactivate` |
| `ph_button` | `ph_button.script` | 21 | `anim`, `anim_blend`, `tooltip`, `on_press` | `update`, `use_callback`, `hit_callback` |
| `ph_sound` | `ph_sound.script` | 15 | `snd`, `subtitles`, `looped`, `random`, `no_hit`, `min_idle`, `max_idle` | `reset_scheme`, `update`, `hit_callback`, `deactivate` |
| `ph_oscillate` | `ph_oscillate.script` | 13 | `joint*`, `period*`, `force*`, `correct_angle` | `reset_scheme`, `update` |
| `ph_code` | `ph_code.script` | 11 | `code`, `on_code`, `on_check_code`, `tips` | `update`, `use_callback`, `deactivate` |
| `ph_on_death` | `ph_death.script` | 7 | — | `death_callback`, `update` |
| `ph_car` | `ph_car.script` | 5 | `usable`, `path_walk`, `path_fire`, `auto_fire`, `fire_*`, `headlights`, `invulnerable` | `reset_scheme`, `update`, `fastcall`, `net_destroy` |
| `ph_force` | `ph_appforce.script` | 1 | `point*`, `force*`, `time*`, `point_index`, `delay` | `reset_scheme`, `update` |
| `ph_gate` | `ph_gate.script` | 0 | `state`, `locking`, `left_limit`, `right_limit`, `breakable`, `snd_*`, `on_use` | `reset_scheme`, `update`, `use_callback`, `hit_callback` |
| `ph_hit` | `ph_hit.script` | 0 | `bone*`, `dir_path*`, `power`, `impulse` | `reset_scheme`, `update`, `hit_callback` |
| `ph_on_hit` | `ph_on_hit.script` | 0 | — | `hit_callback`, `deactivate` |
| `ph_impulse` | `ph_impulse.script` | 0 | `bone`, `force`, `force_min/max`, `velocity*`, `duration`, `interval` | `reset_scheme`, `update` |
| `fx_sound` | `fx_sound.script` | 0 | `path`, `sound`, `velocity` | `reset_scheme`, `update` |
| `ph_camera` | — | 0 | — | файла нет |

`*` — обязательное поле.

---

## 2. `ph_door`

### Назначение

Дверь с состояниями `closed/locked`, звуками, подсказками, `on_use` и ударом.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `closed` | нет | true | закрыта |
| `locked` | нет | false | заперта |
| `no_force` | нет | false | нельзя выбить |
| `show_tips` | нет | true | показывать подсказки |
| `tip_open` | нет | `tip_door_open` | подсказка открытия |
| `tip_locked` | нет | `tip_door_locked` | подсказка замка |
| `tip_close` | нет | `tip_door_close` | подсказка закрытия |
| `snd_open_start` | нет | `trader_door_open_start` | звук открытия |
| `snd_close_start` | нет | `trader_door_close_start` | звук закрытия |
| `snd_close_stop` | нет | `trader_door_close_stop` | звук остановки |
| `on_use` | нет | — | condlist использования |
| `hit_on_bone` | нет | — | удар по кости |

### Механика

- `action_door:reset_scheme` применяет `closed/locked`, звуки, подсказки.
- `update` следит за состоянием и `try_switch`.
- `use_callback` → `try_switch`; если `on_use` задан, выбирает condlist и переключает.
- `hit_callback` обрабатывает выбивание/удар.
- `deactivate` сбрасывает подсказки/звук.

### Ошибки

- `on_use` цель не существует → `abort`;
- `closed`/`locked` не bool → `XL012`;
- `snd_*` не существует → тишина/лог;
- `no_force=true`, но `hit_on_bone` задан — противоречие.

---

## 3. `ph_idle`

### Назначение

Пассивный физический объект: подсказка, `on_use`, реакция на удар, без собственного движения.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `hit_on_bone` | нет | — | удар по кости |
| `nonscript_usable` | нет | false | использовать без скрипта |
| `on_use` | нет | — | condlist использования |
| `tips` | нет | `""` | подсказка |

### Механика

- `reset_scheme` ставит tip, callback-и.
- `update` вызывает `try_switch`.
- `use_callback` выбирает `on_use` и переключает.
- `hit_callback` реагирует на удар.
- `deactivate` снимает tip.

### Ошибки

- `on_use` без цели → `abort`;
- `nonscript_usable=true` и `on_use` одновременно — конфликт поведения.

---

## 4. `ph_button`

### Назначение

Кнопка: анимация нажатия, `on_press`, подсказка.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `anim` | да | — | анимация |
| `anim_blend` | нет | true | блендинг |
| `tooltip` | нет | `""` | подсказка |
| `on_press` | нет | — | condlist нажатия |

### Механика

- `reset_scheme` проигрывает `anim`.
- `update` ждёт завершения, затем `try_switch`.
- `use_callback`/`hit_callback` вызывают `try_switch`.
- `on_press` — condlist, а не поле `on_info`.

### Ошибки

- нет `anim` → `abort`;
- `on_press` цель не существует → `abort`;
- `anim` не существует → кнопка не нажмётся.

---

## 5. `ph_code`

### Назначение

Кодовый замок: фиксированный `code` или набор `on_check_codeN` с проверкой введённого кода.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `code` | нет | — | правильный код |
| `on_code` | нет | — | condlist при верном коде |
| `on_check_codeN` | нет | — | `code|condlist` для проверки |
| `tips` | нет | `st_codelock` | подсказка |

### Механика

- Если `code` задан: `on_code` читается как condlist.
- Иначе: `on_check_code1..N` читаются как `string_and_condlist`, ключ — код.
- `use_callback` открывает окно ввода; `OnNumberReceive` проверяет.
- `deactivate` закрывает окно.

### Ошибки

- ни `code`, ни `on_check_code` → замок не работает;
- `on_code` цель не существует → `abort`;
- `on_check_code` с нечисловым кодом → не сработает.

---

## 6. `ph_sound`

### Назначение

Звуковой источник: проигрывает `snd`/темы, может реагировать на удар, позиционироваться.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `snd` | нет | `""` | звук/тема |
| `subtitles` | нет | `""` | субтитры |
| `looped` | нет | false | цикл |
| `random` | нет | true | случайный |
| `no_hit` | нет | true | игнорировать удар |
| `min_idle` | нет | 0 | мин. пауза |
| `max_idle` | нет | 0 | макс. пауза |

### Механика

- `reset_scheme` выбирает звук, ставит таймеры.
- `update` проигрывает, выставляет `theme_end`/`sound_end`.
- `hit_callback` может остановить/переключить.
- `deactivate` останавливает.

### Ошибки

- `min_idle > max_idle` → `abort`;
- `snd` не существует → тишина;
- `no_hit=true` и `hit_callback` с логикой — конфликт.

---

## 7. `ph_oscillate`

### Назначение

Качание/вращение физического объекта (дверь, лампа, проектор) через joint.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `joint` | да | — | имя joint |
| `period` | да | 0 | период |
| `force` | да | 0 | сила |
| `correct_angle` | нет | 0 | коррекция угла |

### Механика

- `reset_scheme` находит joint, задаёт параметры.
- `update` применяет силу/угол.

### Ошибки

- нет joint/period/force → `abort`;
- joint не существует → `abort`.

---

## 8. `ph_force` (`ph_appforce`)

### Назначение

Прикладывает силу к объекту в точке path.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `point` | да | — | путь |
| `force` | да | 0 | сила |
| `time` | да | 0 | время |
| `point_index` | нет | 0 | индекс точки |
| `delay` | нет | 0 | задержка |

### Механика

- `reset_scheme` находит path/точку.
- `update` применяет силу по таймеру.

### Ошибки

- `force <= 0`/`time <= 0` → `abort`;
- path/point_index вне диапазона → `abort`.

---

## 9. `ph_hit`, `ph_on_hit`, `ph_impulse`, `ph_on_death`

### 9.1. `ph_hit`

- `bone` (обяз.), `dir_path` (обяз.), `power` (0), `impulse` (1000).
- `reset_scheme`/`update`/`hit_callback`.
- Ошибки: нет bone/dir_path → `abort`.

### 9.2. `ph_on_hit`

- Полей нет; `set_scheme` подписывает `st.action` на события.
- `hit_callback` → `try_switch`.
- `disable_scheme` отписывает.
- Ошибки: `st.action` может быть nil, если `add_to_binder` не создал action.

### 9.3. `ph_impulse`

- `force` или `force_min/max`; `velocity` или `velocity_x/y/z`; `bone`, `duration`, `interval`.
- `reset_scheme`/`update`/`perform_impulse`.
- Ошибки: force и force_min/max одновременно; нулевая скорость; нет bone.

### 9.4. `ph_on_death`

- Полей нет; `death_callback` → `try_switch`.
- `disable_scheme` — заглушка (callback не снимается).
- Ошибки: `death_callback` может сработать несколько раз.

---

## 10. `ph_gate`

### Назначение

Ворота: `state`, `locking`, лимиты, звуки, `on_use`, удар.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `state` | нет | `"none"` | состояние |
| `locking` | нет | `"none"` | `soft`/`hard` |
| `left_limit` | нет | def | левый лимит |
| `right_limit` | нет | def | правый лимит |
| `breakable` | нет | true | ломаемость |
| `tip_open` | нет | `tip_gate_open`/`tip_gate_locked` | подсказка |
| `tip_close` | нет | `tip_gate_close` | подсказка |
| `snd_*` | нет | — | звуки |
| `on_use` | нет | — | condlist |

### Механика

- `action_gate:initialize/reset_scheme` применяет состояние, лимиты, звук.
- `update`/`fastcall`/`try_switch`.
- `use_callback`/`hit_callback`.

### Ошибки

- `locking` не `soft/hard/none` — трактуется как none;
- `on_use` цель не существует;
- лимиты вне диапазона.

---

## 11. `ph_car`

### Назначение

Машина: движение по пути, стрельба, двери, багажник, свет, взрыв.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `usable` | нет | — | condlist использования |
| `path_walk` | нет | — | путь |
| `path_fire` | нет | nil | путь стрельбы |
| `auto_fire` | нет | false | автоогонь |
| `fire_time` | нет | def | время огня |
| `fire_repeat` | нет | nil | повтор |
| `fire_range` | нет | def | радиус |
| `target` | нет | `"points"` | цель |
| `track_target` | нет | false | следить |
| `on_target_vis/nvis` | нет | — | condlist |
| `invulnerable` | нет | false | неуязвимость |
| `headlights` | нет | `"off"` | свет |
| `on_death_info` | нет | nil | инфопорция смерти |
| `show_tips`, `tip_use`, `tip_locked` | нет | — | подсказки |

### Механика

- `set_scheme` выбирает режим: `usable` (интерактивная) или движение/стрельба.
- `action_car:reset_scheme` настраивает пути, двери, стрельбу.
- `update`/`fast_update`/`fastcall` управляют.
- `net_destroy`/`destroy_car`/`car_explode`.

### Ошибки

- `usable` и `path_walk` одновременно — конфликт;
- путь не существует → `abort`;
- `fire_repeat` без `path_fire` — стрельба не работает.

---

## 12. `fx_sound`

### Назначение

Звук, движущийся по пути.

### Поля

- `path`, `sound`, `velocity` (3).

### Механика

- `reset_scheme`/`update`/`next_point`/`set_positions`.

### Ошибки

- нет path/sound → тишина;
- velocity <= 0 → звук стоит.

---

## 13. Жизненный цикл item

```text
bind_physic_object.init
  if not [logic] and not [drop_box] and not projector -> return
  db.storage[id] = {}
  bind_object(generic_physics_binder)

reinit
  db.storage[id] = {}
  self.st = ...

net_spawn
  object_binder.net_spawn
  projector/drop_box

update
  if not initialized and db.actor:
    initialize_obj(..., stype_item)
  if active_section or drop_box:
    issue_event(update)
    set callbacks once

use/hit/death callbacks
  -> issue_event(...)
```

Для машин — свой `car_binder` с инициализацией на первом `update` и `bLoaded`.

---

## 14. Ссылки

- `ph_door.script:251-285`.
- `ph_idle.script:57-77`.
- `ph_button.script:52-80`.
- `ph_code.script:50-85`.
- `ph_sound.script:134-155`.
- `ph_oscillate.script:55-81`.
- `ph_appforce.script:42-76`.
- `ph_hit.script:75-93`, `ph_on_hit.script:41-62`, `ph_impulse.script:120-155`, `ph_death.script:29-46`.
- `ph_gate.script:565-606`.
- `ph_car.script:1195-1234`.
- `fx_sound.script:79-98`.
- `bind_physic_object.script:30-183`.
- `bind_car.script:191-225`, `:492-536`.

---

## 15. Открытые вопросы

- `ph_on_hit` подписывает `st.action`, но где он создаётся? Проверить `add_to_binder`.
- `ph_on_death` не снимает callback в `disable_scheme`; возможен повторный вызов.
- `ph_gate` `state`/`locking` — какие значения реально поддерживаются?
- `ph_car` — как выбирается `usable` vs движение; что при обоих?
- `ph_camera` — файла нет; восстановить или удалить регистрацию?
