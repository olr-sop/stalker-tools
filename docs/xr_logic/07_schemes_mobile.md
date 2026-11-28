# 07. Схемы монстров (`stype_mobile`)

**Версия 1.0 — 2026-11-28.**
**Область:** 13 зарегистрированных mobile-схем.
**Особенность типа:** `bind_monster` вызывает `reset_scheme`, а не `activate_scheme`; `update` приходит из `bind_monster:update`, а не из planner.

---

## 1. Обзор

| Схема | Файл | `active` | Обязательные поля | Опциональные | События |
|---|---|---:|---|---|---|
| `mob_walker` | `mob_walker.script` | 48 | `path_walk` | `path_look`, `no_reset` | `reset_scheme`, `update`, `waypoint_callback` |
| `mob_home` | `mob_home.script` | 21 | `path_home` | `home_min_radius`, `home_max_radius`, `aggressive_home` | `reset_scheme`, `update`, `deactivate` |
| `mob_remark` | `mob_remark.script` | 4 | — | `anim`, `anim_head`, `tip`, `snd`, `time`, `dialog_cond` | `reset_scheme`, `update` |
| `mob_trader` | `mob_trader.script` | 2 | `anim_global` | `anim_head`, `sound_phrase`, `on_signal`, `can_talk`, `tip_text` | `reset_scheme`, `update`, `on_global_anim_request`, `on_head_anim_request`, `on_sound_end`, `deactivate` |
| `mob_camp` | `mob_camp.script` | 0 | — | `path_look`, `path_home`, `time_change_point`, `home_min_radius`, `home_max_radius`, `skip_transfer_enemy` | `reset_scheme`, `update`, `deactivate`, `net_destroy` |
| `mob_fake_death` | `mob_fake_death.script` | 7 | — | — | `reset_scheme`, `update`, `deactivate` |
| `mob_eluder` | `mob_eluder.script` | 1 | — | `path`, `time_capture`, `time_release`, `min_dist`, `max_dist` | `reset_scheme`, `update` |
| `mob_jump` | `mob_jump.script` | 0 | `offset` | `path_jump`, `ph_jump_factor` | `reset_scheme`, `update` |
| `mob_kicker` | `mob_kicker.script` | 0 | — | — | `reset_scheme`, `update` |
| `mob_panic` | `mob_panic.script` | 0 | — | `panic` | `reset_scheme` |
| `mob_combat` | `mob_combat.script` | 0 | — | — | `combat_callback` |
| `mob_death` | `mob_death.script` | 0 | — | — | `death_callback` |
| `mob_trade` | `mob_trade.script` | 0 | — | — | `trade_start/stop/perform` |

---

## 2. `mob_walker`

### Назначение

Движение монстра по пути с возможностью смотреть в `path_look`, реагировать на waypoint-callback и переключаться по условиям.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_walk` | да | — | путь |
| `path_look` | нет | — | взгляд |
| `no_reset` | нет | false | не сбрасывать состояние при активации |

Дополнительно читаются `alife_mode` и `state` через `mob_alife_mgr.cfg_get_mode` и `mob_state_mgr.get_state`.

### Механика

- `add_to_binder` создаёт объект `mob_walker` и подписывает его на события.
- `reset_scheme` парсит пути, настраивает `move_mgr`, состояние.
- `update` обновляет движение; `arrived_to_first_waypoint` → `try_switch`.
- `waypoint_callback` обрабатывает точки и может выставлять сигналы.

### Ошибки

- нет `path_walk` → `abort`;
- путь не существует → `abort`;
- `no_reset` скрывает сброс, из-за чего старое состояние может «протечь» в новую секцию.

---

## 3. `mob_home`

### Назначение

Монстр возвращается домой/держит радиус; может быть агрессивным.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_home` | да | — | дом |
| `home_min_radius` | нет | — | минимальный радиус |
| `home_max_radius` | нет | — | максимальный радиус |
| `aggressive_home` | нет | наличие строки | агрессивность |

### Механика

- `reset_scheme` настраивает движение к дому.
- `update` проверяет расстояние, возвращает домой.
- `deactivate` сбрасывает состояние.

### Ошибки

- нет `path_home` → `abort`;
- `home_min_radius > home_max_radius` → логическая ошибка (проверить).

---

## 4. `mob_remark`

### Назначение

Анимационная сцена монстра: проиграть анимацию/звук/подсказку, затем перейти.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `anim` | нет | `""` | анимация |
| `anim_head` | нет | `""` | анимация головы |
| `tip` | нет | `""` | подсказка |
| `snd` | нет | `""` | звук |
| `time` | нет | `""` | время |
| `dialog_cond` | нет | — | condlist диалога |

### Механика

- `reset_scheme` ставит состояние и анимацию.
- `update` проигрывает и проверяет завершение.
- `no_reset` принудительно `true` (в коде), потому что монстр при смене схемы всегда уходит из-под скрипта.

### Ошибки

- `anim` не существует → монстр может замереть;
- `dialog_cond` с неизвестной функцией → `abort`;
- `time` не число → таймер не сработает.

---

## 5. `mob_trader`

### Назначение

Торговец-монстр (например, `mil_toad`): глобальная/голова анимация, звуковая фраза, сигнал `animation_end`/`sound_phrase_end`, диалог.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `anim_global` | да | — | глобальная анимация |
| `anim_head` | нет | — | анимация головы |
| `sound_phrase` | нет | — | звуковая фраза |
| `on_signal` | нет | — | сигнал; `animation_end` включает `play_once` |
| `can_talk` | нет | true | разрешить разговор |
| `tip_text` | нет | `"character_use"` | подсказка |

### Механика

- `set_scheme` читает поля, вызывает `enable_talk`/`disable_talk`, ставит tip.
- Если `on_signal` начинается с `animation_end`, `play_once = true`.
- `on_global_anim_request`, `on_head_anim_request`, `on_sound_end` — callback-и движка.
- `deactivate` сбрасывает анимации/звук.

### Ошибки

- нет `anim_global` → `abort`;
- `can_talk=true`, но нет диалога → NPC «говорит», но ничего не открывает;
- `sound_phrase` без `anim_head` — звук может не синхронизироваться;
- 65 состояний в `mil_toad` — легко получить недостижимую ветку.

---

## 6. `mob_camp`

### Назначение

Монстр держит «дом»/точку, меняет состояние, смотрит на `path_look`, может реагировать на врага.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_look` | да (проверяется) | — | точка взгляда |
| `path_home` | нет | — | дом |
| `time_change_point` | нет | 10000 | время смены точки |
| `home_min_radius` | нет | 30 | мин. радиус |
| `home_max_radius` | нет | 40 | макс. радиус |
| `skip_transfer_enemy` | нет | наличие строки | не передавать врага |

### Механика

- `set_scheme` проверяет `path_look` и радиусы; `path_look` обязателен, иначе `abort`.
- `reset_scheme`/`update`/`select_state`/`execute_state` управляют поведением.
- `deactivate`/`net_destroy` сбрасывают состояние.

### Ошибки

- нет `path_look` → `abort`;
- `home_min_radius > home_max_radius` → `abort`;
- `path_look` не существует → `abort`.

---

## 7. Остальные mobile-схемы

### 7.1. `mob_fake_death`

- Полей нет.
- `reset_scheme` имитирует смерть; `update` ждёт; `deactivate` возвращает.
- Используется для зомби/сцен.
- Ошибки: нет проверки, что монстр действительно может «умереть»; состояние может залипнуть.

### 7.2. `mob_eluder`

- `path` — путь отхода; `time_capture`/`time_release` — время под скриптом/в унисхеме; `min_dist`/`max_dist` — пороги.
- `update_distances` управляет передачей управления.
- Ошибки: `min_dist > max_dist`; путь не существует.

### 7.3. `mob_jump`

- `offset` — обязательный вектор `x,y,z` (через `parse_names`).
- `path_jump` — путь; `ph_jump_factor` — физический коэффициент.
- Требуется `on_signal` в секции, иначе `abort`.
- Ошибки: `offset` не из 3 чисел; нет `on_signal`.

### 7.4. `mob_kicker`

- Полей нет; `reset_scheme`/`update`/`move_and_kick`/`move_to_start`/`select_point`.
- Ошибки: нет пути/точки — монстр может застрять.

### 7.5. `mob_panic`

- `panic` — порог паники; `reset_panic` ставит `set_custom_panic_threshold` или default.
- `add_to_binder` пустой; `set_scheme` только storage.
- Ошибки: `panic` не число.

### 7.6. `mob_combat`

- `set_scheme` ставит `enabled=true`; `disable_scheme` — false.
- `combat_callback` проверяет `enabled` и вызывает `try_switch`.
- Ошибки: `enabled` не сбрасывается при повторной активации? Проверить.

### 7.7. `mob_death`

- `death_callback` вызывает `try_switch`.
- Полей нет.
- Ошибки: цель перехода может быть недостижима.

### 7.8. `mob_trade`

- Только для `clsid.script_trader`, иначе `abort`.
- Ставит callback-и `trade_start/stop/perform`.
- `disable_scheme` снимает их.
- Ошибки: использовать на неторговце; не снять callback при удалении.

---

## 8. Жизненный цикл mobile

```text
bind_monster:reinit
  db.storage[id] = {}
  callbacks (patrol, hit, death) если жив

bind_monster:net_spawn
  xr_gulag.setup_gulag_and_logic_on_spawn
    initialize_obj
      configure_schemes
      determine_section_to_activate
      activate_by_section
        set_scheme
        issue_event(reset_scheme)

bind_monster:update
  issue_event(update)
    mob_<scheme>:update
      try_switch_to_another_section
        switch_to_section
          deactivate old
          activate_by_section new
            reset_scheme
```

---

## 9. Ссылки

- `mob_walker.script:264-288`.
- `mob_home.script:86-109`.
- `mob_remark.script:139-166`.
- `mob_trader.script:136-183`.
- `mob_camp.script:304-344`.
- `mob_fake_death.script:45-61`.
- `mob_eluder.script:174-204`.
- `mob_jump.script:88-121`.
- `mob_panic.script:7-25`.
- `mob_combat.script:26-47`.
- `mob_death.script:35-43`.
- `mob_trade.script:64-92`.

---

## 10. Открытые вопросы

- `mob_camp` `path_look` обязателен, но в сканере поле помечено опциональным — потому что проверка идёт вручную, а не через `mandatory=true`. Валидатор должен учитывать такие «ручные» обязательные поля.
- `mob_jump` требует `on_signal` вручную; сканер этого не видит.
- `mob_combat` `enabled` не сбрасывается в `reset_scheme`; проверить повторную активацию.
- `mob_trade` callback-и не снимаются в `net_destroy`, только в `disable_scheme`.
- Двойной `update` при surge (см. `04_lifecycle.md`).
