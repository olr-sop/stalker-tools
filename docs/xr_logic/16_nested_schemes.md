# 16. Схемы внутри схем

**Обновлено:** 2026-11-29.
**Источники:** `gamedata/scripts/xr_logic.script`, `xr_danger.script`,
`xr_meet.script`, `xr_wounded.script`, `xr_combat*.script`, `xr_death.script`,
`xr_use.script`, `xr_hit.script`, `xr_abuse.script`, `xr_help_wounded.script`,
`mob_*.script`, `config/scripts/**/*.ltx`.

В XR Logic есть три разных вещи, которые в LTX выглядят похоже:

1. **Активная схема** — то, что выбрано через `[logic] active = ...`.
2. **Generic-схема** — общий обработчик, который включается автоматически
   (`danger`, `meet`, `wounded`, `combat`, `hit`, `death`, ...).
3. **Helper-секция** — обычная секция данных, на которую ссылается поле
   (`danger = danger_condition`, `meet = meet@baser`, `wounded = wounded@...`).

`stype_mobile` — это **мутанты**, а не «mobile» в смысле телефона или UI.
Все `mob_*`-схемы относятся к мутантам.

![Карточка danger: таблица danger_condition](../assets/screenshots/xr_logic_lab_danger.jpg)

---

## 1. Как включаются generic-схемы

При первом спавне/загрузке:

```text
net_spawn
  → configure_schemes
      → enable_generic_schemes
          → danger, combat, use, hit, death, wounded, meet, ...
  → activate_by_section(active)
      → cfg_get_overrides(active section)
      → reset_generic_schemes_on_scheme_switch
      → set_scheme(active)
```

Generic-схемы живут **не вместо** активной схемы, а вместе с ней. Они
получают события (hit, death, use, enemy) и могут менять поведение NPC во
время работы `walker`, `remark`, `kamp` и т.д.

### 1.1. Где читаются поля

Это важно: одинаковое поле в `[logic]` и в state-секции может работать
по-разному.

| Поле | Где читается | Когда применяется |
|---|---|---|
| `danger` | state-секция | при каждой активации state через `reset_danger` |
| `meet` | state-секция | при каждой активации state через `reset_meet` |
| `wounded` | state-секция | при каждой активации state через `reset_wounded` |
| `help_wounded_enabled` | state-секция | при каждой активации state |
| `combat_ignore_cond` | state-секция | при каждой активации state |
| `combat_ignore_keep_when_attacked` | state-секция | при каждой активации state |
| `on_combat` | `[logic]` + state override | при старте и при активации state |
| `combat_type` | state override | при активации state |
| `heli_hunter` | `[logic]` + state override | при старте и при активации state |
| `combat_ignore` | `[logic]` | один раз при старте |
| `on_death` | `[logic]` | при смерти, секция не меняется |
| `on_hit` | `[logic]` | один раз при старте |
| `on_use` | `[logic]` | один раз при старте |
| `actor_dialogs` | `[logic]` | один раз при старте |

В текущем OLR-скрипте `danger`, `meet` и `wounded` **не наследуются** из
`[logic]` при переключении state. Если поля нет в state-секции, применяются
значения по умолчанию. Поэтому распространённая запись `danger` только в
`[logic]` может не давать ожидаемого эффекта.

---

## 2. Generic-схемы сталкеров

| Схема | Ключ включения | Секция | Что делает |
|---|---|---|---|
| `danger` | всегда | `danger = <section>` в state | заменяет `property_danger`, оценивает опасности |
| `combat` | `on_combat` | `[combat@...]` | проверяет бой, выбирает `combat_type` |
| `combat_ignore` | `combat_ignore` | `[combat_ignore]` | игнорирует врагов по condlist |
| `use` | `on_use` | `[use@...]` | реакция на использование NPC |
| `hit` | `on_hit` | `[hit@...]` | реакция на попадание |
| `death` | `on_death` | `[death]` | эффекты при смерти |
| `wounded` | всегда | `wounded = <section>` в state | HP/PSY-ранения, помощь, аптечка |
| `help_wounded` | всегда | `help_wounded_enabled` в state | разрешает помогать раненым |
| `abuse` | всегда | — | накопление агрессии/оскорблений |
| `meet` | `meet` | `[meet@...]` в state | встреча, диалог, пороги |
| `actor_dialogs` | `actor_dialogs` | `[dialogs@...]` | наборы диалогов актора |
| `heli_hunter` | `heli_hunter` | `[heli_hunter]` | преследование цели |
| `ai_ladders` | OLR, если есть модуль | — | лестницы |
| `trader` | OLR, если есть модуль | — | торговля |
| `olr_hideout` | OLR, если есть модуль | — | укрытие |
| `ai_corpse_detection` | OLR, если есть модуль | — | обнаружение трупов |
| `ai_gather_items` | OLR, если есть модуль | — | сбор предметов |
| `ai_tradings` | OLR, если есть модуль | — | торговые взаимодействия |

`follower_agree` и `trade_agree` — сервисные диалоговые проверки, а не
состояния поведения.

---

## 3. Мутанты (`stype_mobile`)

`stype_mobile` — мутанты. Это не «мобильные» и не UI-термин.

Для мутантов автоматически включаются:

| Схема | Ключ | Что делает |
|---|---|---|
| `mob_combat` | `on_combat` | вход/выход из боя через `combat_callback` |
| `mob_death` | `on_death` | эффекты смерти мутанта |
| `mob_trade` | `on_trade` | торговля мутанта-торговца (`script_trader`) |
| `mob_panic` | всегда | порог паники `panic` |
| `hit` | `on_hit` | общий обработчик попадания |

Активные схемы мутантов (`mob_walker`, `mob_remark`, `mob_home`,
`mob_fake_death`, `mob_trader`, `mob_eluder`, `mob_jump`, `mob_camp`,
`mob_kicker`) выбираются через `[logic] active` как обычные состояния.

---

## 4. Предметы и вертолёты

- `ph_on_hit` — generic-обработчик попадания для физических объектов.
- `ph_on_death`, `ph_door`, `ph_gate`, `ph_button`, `ph_code`, `ph_sound`,
  `ph_oscillate`, `ph_impulse`, `ph_force`, `ph_car` — активные `ph_*`-схемы.
- `heli_hunter` и `xr_hit` используются вертолётами; `hit` для вертолёта —
  тот же общий обработчик.

---

## 5. `danger` и секция `danger_condition`

### 5.1. Что делает `danger`

`danger` — generic-схема сталкеров. При старте она заменяет стандартный
`property_danger` на `xr_danger.evaluator_danger`. Evaluator периодически
спрашивает у движка `best_danger` и решает, считать ли его опасным.

`danger` не включается через `active` и не является состоянием. Это
постоянный фильтр опасностей.

### 5.2. Где задаются настройки

В активной state-секции:

```ini
[logic]
active = walker

[walker]
danger = danger_condition

[danger_condition]
ignore_distance = 10
ignore_distance_corpse = 0
```

Имя секции может быть любым. `danger_condition` — просто удобное имя.
Секция должна быть в том же ini/LTX, который читает `reset_danger`.

### 5.3. Поля `danger_condition`

| Поле | По умолчанию | Что значит |
|---|---:|---|
| `ignore_distance` | 150 м | общий радиус danger |
| `ignore_distance_grenade` | 15 м | радиус для гранат |
| `ignore_distance_corpse` | 10 м | радиус для трупов |
| `ignore_distance_hit` | 150 м | радиус для попаданий/атак |
| `ignore_distance_sound` | 50 м | радиус для звуков |
| `danger_inertion_time_grenade` | 20000 мс | инерция после гранаты |
| `danger_inertion_time_corpse` | 10000 мс | инерция после трупа |
| `danger_inertion_time_hit` | 60000 мс | инерция после попадания |
| `danger_inertion_time_sound` | 15000 мс | инерция после звука |
| `danger_inertion_time_ricochet` | 30000 мс | инерция после рикошета |
| `ignore_types` | пусто | список: `grenade`, `corpse`, `hit`, `sound` |

### 5.4. Радиусы

`ignore_distance*` задаются в метрах. Внутри `reset_danger` значение
возводится в квадрат, а `check_danger_distance` сравнивает квадрат
расстояния. Поэтому не нужно писать квадраты в LTX.

`0` отключает соответствующий тип: нулевой радиус не пропускает ни один
объект.

`ignore_distance_hit` — рабочее поле. В корпусе встречается
`ignore_distance_danger_hit`; **это поле не читается** текущим
`xr_danger.script`, поэтому настройка игнорируется.

### 5.5. Инерция

`danger_inertion_time_*` — миллисекунды. Пока с момента danger не прошло
указанное время, опасность остаётся активной. `0` завершает её сразу.

Для `zombied`-сталкеров инерция гранаты принудительно равна `0`.

### 5.6. `ignore_types`

Значения:

- `grenade` — гранаты;
- `corpse` — трупы;
- `hit` — попадания/атаки;
- `sound` — звуки выстрелов, смерти, врага.

```ini
ignore_types = corpse,sound
```

### 5.7. Порядок фильтрации

1. `best_danger` от движка.
2. Отбрасываются мёртвые (кроме трупов), свой danger, `m_car`,
   дружественные звуки без врага.
3. `ignore_types`.
4. `combat_ignore`, если его condlist совпал.
5. Радиус и инерция.
6. Зона `sr_danger`, ограничения ГУЛАГа, тяжелораненые/психораненые.
7. `camper` реагирует только на гранаты.

Пока счётчик не превысит `engage_after_update` (5), evaluator возвращает
`false`, чтобы NPC не реагировал мгновенно после спавна.

### 5.8. Пример

```ini
[logic]
active = walker

[walker]
danger = danger_condition

[danger_condition]
ignore_distance = 10
ignore_distance_grenade = 5
ignore_distance_corpse = 0
ignore_distance_hit = 2
ignore_distance_sound = 0
ignore_types = corpse
```

---

## 6. `meet` и `actor_dialogs`

`meet` — generic-схема встречи. Поле `meet = <section>` читается из активной
state-секции. `no_meet` отключает встречу, `default_meet` использует
общинные defaults.

| Поле | Формат | Что значит |
|---|---|---|
| `meet_state` | `dist|state[@sound]` | состояние без оружия |
| `meet_state_wpn` | `dist|state[@sound]` | состояние с оружием |
| `victim` | `dist|target` | кому уступает |
| `victim_wpn` | `dist|target` | то же с оружием |
| `use` | condlist | можно ли использовать |
| `use_wpn` | condlist | то же с оружием |
| `meet_dialog` | id/condlist | диалог |
| `init_meet` | state | стартовое состояние |
| `syndata` | `state@sound` | синхропары |
| `precond` | `visibility`/`usability` | предусловие |
| `abuse` | bool | реакция на агрессию |
| `zone` | имя зоны | ограничение зоной |
| `meet_talk_enabled` | bool | OLR-флаг разговора |

Пороги идут от дальнего к ближнему.

`actor_dialogs` — отдельная схема. В секции используются `id` и `disable`,
а не `meet_state`.

---

## 7. `wounded` и `help_wounded`

`wounded` — generic-схема ранений. `Cwound_manager` сравнивает HP/PSY с
порогами и выбирает состояние, звук и поведение.

| Поле | Что значит |
|---|---|
| `hp_state` | `HP|state[@sound]` — обычное ранение |
| `hp_state_see` | то же, когда NPC видит актора |
| `psy_state` | психоранение |
| `hp_victim` | кому уступает |
| `hp_cover` | укрытие |
| `hp_fight` | может ли драться |
| `syndata` | синхропары |
| `help_dialog` | диалог помощи |
| `help_start_dialog` | стартовый диалог помощи |
| `use_medkit` | использовать аптечку |
| `thanx_snd` | звук благодарности |

Порог — это HP, а не дистанция. Строки задаются от высокого порога к
низкому.

`help_wounded_enabled` — флаг в state-секции, по умолчанию `true`.

---

## 8. `combat` и `combat_ignore`

`combat` включается полем `[logic] on_combat = combat@...`. Секция содержит
`combat_type` (condlist). `cfg_get_overrides` может переопределить
`on_combat`/`combat_type` в state-секции.

`combat_ignore` включается полем `[logic] combat_ignore = combat_ignore`.
Условия задаются в **state-секции**:

```ini
[walker]
combat_ignore_cond = always
combat_ignore_keep_when_attacked = true
```

`combat_ignore_cond` внутри секции `[combat_ignore]` текущим скриптом не
читается — это частая ошибка в корпусе.

---

## 9. `death`, `use`, `hit`

- `on_death` — поле `[logic]`, задаёт секцию с `on_info`/`on_info2`.
  `death_callback` сохраняет killer и выполняет оба condlist.
- `on_use` — поле `[logic]`, задаёт секцию-обработчик использования.
- `on_hit` — поле `[logic]`, задаёт секцию-обработчик попадания.
- Для мутантов: `mob_death`, `mob_combat`, `mob_trade`.
- Для предметов: `ph_on_hit`, `ph_on_death`.

Это не active-схемы, а обработчики событий.

---

## 10. `abuse`

`abuse` включается автоматически для сталкеров и создаёт `CAbuseManager`.
Своих полей в LTX нет. Реакция на агрессию задаётся через `meet`/`abuse` и
функции `add_abuse`, `clear_abuse`, `disable_abuse`, `enable_abuse`.

---

## 11. Helper-секции: шпаргалка

| Поле | Секция | Кто читает | Примечание |
|---|---|---|---|
| `danger` | `danger_condition`, `danger_ignore`, ... | `xr_danger` | настройки в state |
| `meet` | `meet@...` | `xr_meet` | настройки в state |
| `wounded` | `wounded@...` | `xr_wounded` | настройки в state |
| `combat_ignore` | `combat_ignore` | `xr_combat_ignore` | маркер включения |
| `combat_ignore_cond` | state-секция | `xr_logic.cfg_get_overrides` | не в `[combat_ignore]` |
| `on_combat` | `combat@...` | `xr_combat` | секция с `combat_type` |
| `on_death` | `death` | `xr_death` | `on_info`/`on_info2` |
| `on_hit` | `hit@...` | `xr_hit` | обработчик события |
| `on_use` | `use@...` | `xr_use` | обработчик события |
| `actor_dialogs` | `dialogs@...` | `xr_meet` | `id`/`disable` |
| `help_wounded_enabled` | state-секция | `xr_help_wounded` | bool |
| `heli_hunter` | `heli_hunter@...` | `xr_heli_hunter` | `dist`/`actor_dist` |
| `mob_death` | `mob_death@...` | `mob_death` | мутанты |
| `mob_combat` | `on_combat` | `mob_combat` | мутанты |
| `ph_on_hit` | `ph_on_hit` | `ph_on_hit` | предметы |

---

## 12. Частые ошибки

- `danger`/`meet`/`wounded` указаны только в `[logic]`, а state-секция их
  не повторяет;
- `ignore_distance_danger_hit` вместо `ignore_distance_hit`;
- `combat_ignore_cond` положили в `[combat_ignore]`, а не в state;
- `on_death` положили в state, хотя `xr_death` читает его из `[logic]`;
- `on_hit`/`on_use` указали в state, хотя они читаются из `[logic]`;
- `danger_condition` ищут в списке 80 схем — это helper, а не схема;
- `stype_mobile` читают как «mobile»; это мутанты.

---

## 13. Что осталось за рамками

- динамические GULAG LTX (`general_lager`, `general_lair`, `agr_u_bandits`);
- `cfg`/`#include`-разворот в рантайме;
- точные таблицы всех 80 схем — см. `15_scheme_reference.md`;
- проверка legacy-полей (`ignore_distance_danger_hit`, `combat_ignore_cond`
  в helper-секции) пока не оформлена отдельным правилом валидатора.
