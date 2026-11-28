# 09. Схемы рестрикторов и вертолётов

**Версия 1.0 — 2026-11-28.**
**Область:** `stype_restrictor` (24 регистрации, 23 файла) и `stype_heli` (2 регистрации, 1 файл).
**Особенности:** рестрикторы обновляются не каждый кадр, а через `bind_stalker` раз в ~200 мс; активация шлёт `reset_scheme`; вертолёт инициализируется на первом `update`.

---

## 1. Обзор рестрикторов

| Схема | Файл | `active` | Ключевые поля | События |
|---|---|---:|---|---|
| `sr_idle` | `sr_idle.script` | 408 | — | `update` |
| `sr_psy_antenna` | `sr_psy_antenna.script` | 36 | `eff_intensity*`, `hit_intensity*`, `postprocess`, `phantom_prob`, `mute_sound_threshold` | `update`, `zone_enter/leave`, `save/load` |
| `sr_particle` | `sr_particle.script` | 5 | `name*`, `path*`, `mode*`, `looped` | `update`, `deactivate` |
| `sr_territory` | `sr_territory.script` | 3 | `territory_hit`, `territory_death` | `update`, `hit_callback`, `death_callback` |
| `sr_light` | `sr_light.script` | 2 | `light_on` | `update` |
| `sr_no_weapon` | `sr_no_weapon.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_water` | `sr_water.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_zone_dead` | `sr_zone_dead.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_deadrad` | `sr_deadrad.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_deadpsy` | `sr_deadpsy.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_deadspori` | `sr_deadspori.script` | 1 | — | `update`, `zone_enter/leave` |
| `sr_tip` | `sr_tip.script` | 0 | `name*`, `type`, `sender_name`, `sender`, `single`, `timeout`, `showtime` | `update` |
| `sr_subtitle` | `sr_subtitle.script` | 0 | `name*`, `from_actor`, `showtime` | `update` |
| `sr_teleport` | `sr_teleport.script` | 0 | `point1..10`, `look1..10`, `prob1..10`, `timeout` | `update` |
| `sr_sound` | `sr_sound.script` | 0 | `snd`/`type`, `position`, `delay`, `idle`, `rnd`, `slide_*`, `play_at_actor` | `reset_scheme`, `update`, `deactivate` |
| `sr_sound_act` | `sr_sound2d.script` | 0 | `snd`, `theme`, `stereo`, `delay`, `delay_max` | `update`, `deactivate` |
| `sr_mapspot` | `sr_mapspot.script` | 0 | `hint*`, `location` | `update` |
| `sr_timer` | `sr_timer.script` | 0 | `start_value*`, `type`, `on_value`, `timer_id`, `string` | `update`, `deactivate` |
| `sr_postprocess` | `sr_postprocess.script` | 0 | `intensity*`, `intensity_speed*`, `hit_intensity*` | `update`, `deactivate` |
| `sr_aes_deadzone` | `sr_aes_deadzone.script` | 0 | `intensity*`, `intensity_speed*`, `hit_intensity*` | `update`, `deactivate` |
| `sr_sleep` | `sr_sleep.script` | 0 | `type`, `dream_prob`, `cond` (код закомментирован) | `update` |
| `sr_cutscene` | `sr_cutscene.script` | 0 | `point*`, `look*`, `cam_effector*`, `pp_effector` | `update`, `zone_enter/leave` |
| `sr_danger` | `sr_danger.script` | 0 | — | `update` |
| `sr_blow_hide` | — | 0 | — | файла нет |

`*` — обязательное поле (включая «ручные» проверки).

---

## 2. `sr_idle`

### Назначение

Пустой рестриктор-триггер: активируется, каждый `update` проверяет `on_*` и переключает секцию.

### Поля

Нет собственных; только `logic` и `on_*`.

### Механика

- `set_scheme` создаёт storage и `st.logic`.
- `action_idle:update` вызывает `try_switch_to_another_section`.
- Больше ничего не делает.

### Ошибки

- `active = sr_idle` без `on_*` — вечный «пустой» триггер (P2);
- цель перехода не существует → `abort`;
- `on_info2` без `on_info` → не читается.

---

## 3. `sr_timer`

### Назначение

Таймер/счётчик с HUD-выводом; по достижении `on_value` переключает секцию.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `type` | нет | `"inc"` | `inc`/`dec` |
| `start_value` | да для `dec` | 0 для `inc` | старт |
| `on_value` | нет | `""` | `value|condlist` |
| `timer_id` | нет | `"hud_timer"` | ID HUD-статики |
| `string` | нет | `""` | текст |

### Механика

- Проверяет `type` (`inc`/`dec`), иначе `abort`.
- `on_value` парсится `parse_data`: список `dist|state`, где `state` — condlist.
- Создаёт HUD-статику `timer_id`; если `string` — `hud_timer_text`.
- `action_timer:update` меняет значение; при совпадении `on_value` — `try_switch`.
- `deactivate` убирает HUD.

### Ошибки

- `type` не `inc/dec` → `abort`;
- `start_value` не число → `XL012`;
- `on_value` без `|` → `parse_data` может не разобрать;
- цель не существует → `abort`;
- точность ограничена частотой `actor_update` (~200 мс).

---

## 4. `sr_teleport`

### Назначение

Телепорт актора при входе в рестриктор; выбор точки по весам.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `point1..10` | да (цепочка) | `"none"` | путь телепорта |
| `look1..10` | да (цепочка) | `"none"` | путь взгляда |
| `prob1..10` | нет | 100 | вес |
| `timeout` | нет | 900 | задержка |

### Механика

- `set_scheme` читает `pointN/lookN/probN` до первого `"none"`; если ни одной — `abort`.
- `update`: если актор внутри — запускает таймер и `blink.ppe`; через `timeout` выбирает точку по весам и телепортирует.
- `prob` — вес, не проценты; сумма может быть любой.

### Ошибки

- нет точек → `abort`;
- `prob` отрицательный/нулевой у всех → выбор может уйти в первую;
- путь не существует → `patrol(...)` даст ошибку.

---

## 5. `sr_sound`

### Назначение

Звук в зоне: фиксированный, по пути, случайный; может двигаться (slide).

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `snd` | да (или `type`) | — | список звуков |
| `type` | нет | — | типы звуков |
| `position` | нет | — | `random`, путь или объект |
| `delay` | нет | 0 | задержка |
| `idle` | нет | 0 | пауза |
| `rnd` | нет | 100 | вероятность |
| `slide_velocity` | нет | — | скорость движения |
| `slide_sound_once` | нет | false | один раз |
| `play_at_actor` | нет | false | у актора |

### Механика

- `set_scheme` собирает `sound_names` из `snd`/`type`; если пусто — `abort`.
- `position=random` → случайная точка; путь → `patrol`; иначе — объект.
- `action_sound:reset_scheme`/`update`/`deactivate` управляют.
- `play_at_actor` нельзя с путём → `abort`.

### Ошибки

- нет звуков → `abort`;
- `play_at_actor` + path → `abort`;
- путь не существует → ошибка;
- `slide_*` без `position` — не сработает.

---

## 6. `sr_psy_antenna`

### Назначение

Пси-антенна: интенсивность, постобработка, фантомы, звук, удар.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `eff_intensity` | да | — | интенсивность (умножается на 0.01) |
| `hit_intensity` | да | — | сила удара (0.01) |
| `postprocess` | нет | `camera_postprocess\psy_antenna.ppe` | постобработка |
| `phantom_prob` | нет | 0 | вероятность фантома (0.01) |
| `mute_sound_threshold` | нет | 0 | порог звука |

### Механика

- `set_scheme` создаёт storage, читает поля.
- `action_psy_antenna:reset_scheme`/`update`/`switch_state`/`zone_enter/leave`.
- `PsyAntenna:update_psy_hit`, `generate_phantoms`, `update_sound`, `update_postprocess`.
- `save/load` сохраняют состояние.

### Ошибки

- нет `eff_intensity`/`hit_intensity` → `abort`;
- `postprocess` не существует → визуальный эффект не появится;
- `phantom_prob` вне 0..100 → 0..1 после умножения, проверить.

---

## 7. `sr_territory`

### Назначение

Территория: реагирует на удар/смерть актора или NPC, переключает секцию.

### Поля

- `territory_hit` — condlist.
- `territory_death` — condlist.

### Механика

- `action_territory:update` → `try_switch`.
- `hit_callback`: если ударил актор и объект не враг — `pick_section_from_condlist(territory_hit)`.
- `death_callback`: если убил актор — `pick_section_from_condlist(territory_death)`.
- `subscribe_territory_for_events` — отдельная подписка.

### Ошибки

- `territory_hit/death` цель не существует → `abort` при событии;
- condlist без else — допустимо (может вернуть nil);
- несколько рестрикторов на одной территории — конфликт.

---

## 8. `sr_cutscene`

### Назначение

Кат-сцена: камера, постобработка, вход/выход актора, завершение по `cameff_end`.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `point` | да | — | точка камеры |
| `look` | да | — | точка взгляда |
| `cam_effector` | да | — | эффектор |
| `pp_effector` | нет | — | постобработка |

### Механика

- `reset_scheme` сбрасывает `signals`, `switch_state`.
- `update` ждёт `cutscene_finished`, включает UI, ставит `cameff_end`, вызывает `try_switch`.
- `zone_enter`/`zone_leave` запускают/останавливают сцену.

### Ошибки

- нет point/look/cam_effector → `abort`;
- эффектор не существует → камера не запустится;
- `cameff_end` не выставляется → сцена зависнет.

---

## 9. `sr_sleep` (фактически отключён)

- `set_scheme` читает только `st.logic`; блок с `type`, `dream_prob`, `cond` закомментирован.
- `reset_scheme` тоже закомментирован.
- `update` вызывает `try_switch`.
- Вывод: схема сейчас не управляет сном; поля `type/dream_prob/cond` — мёртвые. Это кандидат в `XL008`/документацию.

---

## 10. `sr_no_weapon`, `sr_water`, `sr_zone_dead`, `sr_deadrad`, `sr_deadpsy`, `sr_deadspori`

Это «зонные» схемы с `zone_enter/zone_leave` и `switch_state`:

- `sr_no_weapon` — запрет оружия;
- `sr_water` — эффект воды;
- `sr_zone_dead` — мёртвая зона;
- `sr_deadrad` — радиация;
- `sr_deadpsy` — пси-эффект;
- `sr_deadspori` — споры.

У них нет обязательных полей (по сканеру), но они читают параметры эффектов из кода/секции. Глубокие карточки — отдельным обновлением.

---

## 11. `sr_tip`, `sr_subtitle`, `sr_mapspot`, `sr_light`, `sr_particle`, `sr_sound_act`, `sr_postprocess`, `sr_aes_deadzone`, `sr_danger`

| Схема | Суть | Основные поля |
|---|---|---|
| `sr_tip` | подсказка при входе | `name*`, `type`, `sender`, `timeout`, `showtime` |
| `sr_subtitle` | субтитр | `name*`, `from_actor`, `showtime` |
| `sr_mapspot` | метка на карте | `hint*`, `location` |
| `sr_light` | свет | `light_on` |
| `sr_particle` | партикл | `name*`, `path*`, `mode*`, `looped` |
| `sr_sound_act` | 2D-звук | `snd`, `theme`, `stereo`, `delay`, `delay_max` |
| `sr_postprocess` | постобработка | `intensity*`, `intensity_speed*`, `hit_intensity*` |
| `sr_aes_deadzone` | мёртвая зона | `intensity*`, `intensity_speed*`, `hit_intensity*` |
| `sr_danger` | опасность | — |

---

## 12. `heli_move` (`stype_heli`)

### Назначение

Движение вертолёта по пути, взгляд, стрельба, здоровье, сигналы.

### Поля

| Поле | Обяз. | По умолчанию | Смысл |
|---|---:|---|---|
| `path_move` | да | — | путь движения |
| `velocity` | да | — | скорость |
| `path_look` | нет | — | путь взгляда |
| `engine_sound` | нет | true | звук двигателя |
| `rocket_delay` | нет | nil | задержка ракет |
| `default_velocity` | нет | def | скорость по умолчанию |
| `invulnerable` | нет | false | неуязвимость |
| `immortal` | нет | false | бессмертие |
| `mute` | нет | false | без звука |

### Механика

- `set_scheme` читает пути, скорость, флаги; `st.combat:read_custom_data`.
- `reset_scheme`/`update`/`waypoint_callback`/`check_signals`/`check_health_flags`.
- `save`/`load` сохраняют состояние.
- `bind_heli` вызывает `initialize_obj` на первом `update`.

### Ошибки

- нет `path_move`/`velocity` → `abort`;
- путь не существует → ошибка;
- `rocket_delay` не число → таймер не сработает;
- `mute=true` и `engine_sound=true` — конфликт.

---

## 13. Жизненный цикл рестриктора

```text
bind_restrictor:net_spawn
  db.add_zone
  if [logic] -> updatable_binders[id] = self

bind_stalker:update (раз в ~200 мс)
  bind_restrictor.actor_update
    initialize_obj(..., stype_restrictor)
    issue_event(update)
```

- Ближние (<= 60 м) — каждый проход;
- дальние — не более 24 за проход, round-robin;
- без `[logic]` — не обновляется.

---

## 14. Ссылки

- `sr_idle.script:41-45`.
- `sr_timer.script:66-121`.
- `sr_teleport.script:69-99`.
- `sr_sound.script:268-328`.
- `sr_psy_antenna.script:328-353`.
- `sr_territory.script:39-82`.
- `sr_cutscene.script:137-167`.
- `sr_sleep.script:78-95`.
- `heli_move.script:368-397`.
- `bind_restrictor.script:18-69`, `:91-168`.
- `bind_stalker.script:748-752`.

---

## 15. Открытые вопросы

- `sr_sleep` — включать поля или удалить как мёртвые?
- `sr_teleport` `prob` — вес или вероятность? В коде сумма весов и `math.random(0,max_rnd)`, значит вес.
- `sr_dead*` — какие параметры читаются из секции, кроме `logic`?
- `sr_blow_hide` — файла нет; удалить регистрацию или восстановить?
- `heli_attack` — файла нет; нужна ли схема?
