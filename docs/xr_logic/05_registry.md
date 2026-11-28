# 05. Реестр схем: `modules.script`, `stype` и имена секций

**Версия 1.0 — 2026-11-28.**
**Файлы:** `gamedata/scripts/_g.script`, `gamedata/scripts/modules.script`, `gamedata/scripts/utils.script`.
**Область:** как схема попадает в реестр, как определяется её тип и как имя секции превращается в имя схемы.

---

## 1. `load_scheme`: реестр, а не загрузка

`_g.script:7-17`:

```lua
schemes = {} -- соответствие схем модулям
stypes = {}  -- типы схем

function load_scheme(filename, scheme, stype)
    schemes[scheme] = filename
    stypes[scheme] = stype
end
```

`load_scheme` **не открывает файл**. Она только заполняет две таблицы:

- `schemes[scheme] = filename` — какой `.script` реализует схему;
- `stypes[scheme] = stype` — к какому типу относится.

Сам файл загрузится позже, когда `xr_logic` обратится к `_G[filename]`. Это работает благодаря метатаблице `_G.__index` (`xrGame/script_engine.cpp:435-458`): первое чтение глобального имени `xr_walker` загружает `xr_walker.script`.

### 1.1. Почему порядок регистрации важен

`modules.script` должен быть выполнен до первого `configure_schemes`. На практике:

1. Биндер вызывает `xr_logic.initialize_obj(..., modules.stype_stalker)`.
2. Чтение `modules` запускает `modules.script` через автозагрузку.
3. `modules.script` вызывает `load_scheme` для всех схем.
4. Только потом `activate_by_section` ищет `schemes[scheme]`.

Если `modules.script` не загрузился (например, `modules` уже прочитан как `nil` до регистрации), `schemes[scheme]` будет `nil` → `abort("scheme is not registered")`.

Этот инвариант зафиксирован в `refactor-explicit-scheme-wiring/design.md:63-66`.

---

## 2. Типы схем (`stype`)

`modules.script:3-7`:

```lua
stype_stalker    = 0
stype_mobile     = 1
stype_item       = 2
stype_heli       = 3
stype_restrictor = 4
```

| Тип | Кто активирует | Основной биндер | Особенность |
|---|---|---|---|
| `stype_stalker` | `xr_motivator:net_spawn` → `xr_gulag` → `initialize_obj` | `xr_motivator.script` | planner action-ы; `activate_scheme`; `send_to_nearest_accessible_vertex` |
| `stype_mobile` | `bind_monster:net_spawn` → `xr_gulag` | `bind_monster.script` | `reset_scheme`; `mob_capture/release`; `update` из биндера |
| `stype_item` | первый `update` физического объекта/машины | `bind_physic_object`, `bind_car` | `reset_scheme`; `use_object`; отложенная инициализация |
| `stype_heli` | первый `update` вертолёта | `bind_heli` | `reset_scheme`; `heli_combat` |
| `stype_restrictor` | `actor_update` актора | `bind_restrictor` | `reset_scheme`; обновление по таймеру актора, не каждый кадр |

`stype` влияет на:

- какое событие послать при активации (`activate_scheme` vs `reset_scheme`);
- какие generic-схемы включить (`enable_generic_schemes`);
- какие поля сбросить (`reset_generic_schemes_on_scheme_switch`);
- как сохранять/загружать (некоторые биндеры добавляют свои поля).

---

## 3. Имя секции → имя схемы

`utils.get_scheme_by_section` (`utils.script:516-523`):

```lua
function get_scheme_by_section(section)
    local scheme = string.gsub(section, "%d", "")
    local at, to = string.find(scheme, "@", 1, true)
    if at and to then
        scheme = string.sub(scheme, 1, at - 1)
    end
    return scheme
end
```

Правила:

1. Удаляются **все цифры** в любом месте имени.
2. Всё после первого `@` отбрасывается.

Примеры:

| Секция | Схема |
|---|---|
| `walker` | `walker` |
| `walker2` | `walker` |
| `mob_trader@new_idle1` | `mob_trader` |
| `ph_door@locked` | `ph_door` |
| `sr_idle@wait_2` | `sr_idle` |
| `danger_condition@scout` | `danger_condition` (не зарегистрирована как активная) |
| `xr_walker2` | `xr_walker` (если бы была такая секция) |

Следствия:

- нельзя делать две разные схемы, имена которых отличаются только цифрами (`foo2` и `foo3` — одна схема `foo`);
- суффикс `@...` — это состояние, а не часть схемы;
- секция `danger_condition@scout` не является активной схемой, это подсекция для поля `danger` (её читает `xr_danger.reset_danger`).

---

## 4. Полный список регистраций

В `modules.script` 91 вызов `load_scheme`. Четыре ссылаются на отсутствующие файлы:

| Схема | Файл | Тип | Статус |
|---|---|---|---|
| `ph_camera` | `ph_camera.script` | `stype_item` | файла нет |
| `heli_attack` | `heli_attack.script` | `stype_heli` | файла нет |
| `sr_blow_hide` | `sr_blow_hide.script` | `stype_restrictor` | файла нет |
| `reactions` | `xr_reactions.script` | `stype_stalker` | регистрация закомментирована, файл есть |

`reactions` в `modules.script:27` закомментирован (`--load_scheme`), поэтому схема не работает, хотя файл существует.

### 4.1. Схемы без `set_scheme`

Это не «сломанные» схемы, а generic/add-on, которые включаются не через `active`, а через поля `[logic]`:

| Схема | Функция включения | Поле/условие |
|---|---|---|
| `danger` | `xr_danger.set_danger` | всегда для stalker |
| `combat` | `xr_combat.set_combat_checker` | `on_combat` |
| `combat_ignore` | `xr_combat_ignore.set_combat_ignore_checker` | `combat_ignore` |
| `use` | `xr_use.set_use_checker` | `on_use` |
| `hit` | `xr_hit.set_hit_checker` | `on_hit` |
| `death` | `xr_death.set_death` | `on_death` |
| `meet` | `xr_meet.set_meet` | `meet` |
| `actor_dialogs` | `xr_meet.set_actor_dialogs` | `actor_dialogs` |
| `wounded` | `xr_wounded.set_wounded` | `wounded` |
| `help_wounded` | `xr_help_wounded.set_help_wounded` | всегда для stalker |
| `abuse` | `xr_abuse.set_abuse` | всегда для stalker |
| `heli_hunter` | `xr_heli_hunter.set_scheme` | `heli_hunter` |
| `follower_agree` | `olr_ai_follower_agree` (generic) | диалоги компаньона |
| `trade_agree` | `olr_ai_trade_agree` (generic) | диалоги торговли |

У этих схем может быть `add_to_binder`, но нет `set_scheme`: их storage создаётся не через `activate_by_section`, а через `assign_storage_and_bind` внутри соответствующего `set_*`.

### 4.2. Схемы с `set_scheme`, но без `add_to_binder`

Практически все активные схемы имеют и то, и другое. Исключения нужно проверять по таблице в приложении; если `set_scheme` есть, а `add_to_binder` нет, схема, скорее всего, не добавляет action в planner и работает через `issue_event`/`update`.

---

## 5. Группы схем

### 5.1. Stalker

- Движение/поведение: `walker`, `remark`, `sleeper`, `kamp`, `camper`, `patrol`, `rest`, `follower`, `heli_hunter`, `test`.
- Социальное: `meet`, `actor_dialogs`, `abuse`, `wounded`, `help_wounded`, `follower_agree`, `trade_agree`, `trader`, `ai_tradings`.
- Бой/опасность: `danger`, `combat`, `combat_ignore`, `hit`, `death`, `heli_hunter`.
- Интерактив: `use`.
- OLR: `ai_corpse_detection`, `ai_gather_items`, `olr_hideout`, `ai_ladders`.

### 5.2. Mobile

- `mob_walker`, `mob_remark`, `mob_camp`, `mob_home`, `mob_jump`, `mob_kicker`, `mob_eluder`, `mob_fake_death`, `mob_panic`.
- `mob_combat`, `mob_death`, `mob_trade`, `mob_trader`.

### 5.3. Item

- `ph_idle`, `ph_door`, `ph_gate`, `ph_button`, `ph_code`, `ph_sound`, `ph_hit`, `ph_on_hit`, `ph_impulse`, `ph_force`, `ph_on_death`, `ph_oscillate`, `ph_car`, `fx_sound`.
- `ph_camera` — файла нет.

### 5.4. Restrictor

- `sr_idle`, `sr_no_weapon`, `sr_tip`, `sr_subtitle`, `sr_teleport`, `sr_sound`, `sr_sound_act`, `sr_territory`, `sr_danger`, `sr_light`, `sr_particle`, `sr_mapspot`, `sr_timer`, `sr_psy_antenna`, `sr_postprocess`, `sr_aes_deadzone`, `sr_sleep`, `sr_cutscene`, `sr_deadrad`, `sr_deadpsy`, `sr_deadspori`, `sr_water`, `sr_zone_dead`.
- `sr_blow_hide` — файла нет.

### 5.5. Heli

- `heli_move`.
- `heli_attack` — файла нет.

---

## 6. Что означает «схема работает»

Схема считается рабочей, если одновременно:

1. `load_scheme` не закомментирован;
2. файл `gamedata/scripts/<file>.script` существует;
3. файл содержит `set_scheme` (для активных) или `set_*` (для generic);
4. схема зарегистрирована до первого `configure_schemes`;
5. в LTX есть `[logic] active`, который ссылается на её секцию;
6. секция содержит обязательные поля;
7. все цели переходов существуют;
8. биндер соответствующего `stype` реально вызывает `initialize_obj`.

По корпусу `config/scripts` активно используются только 31 схема. Остальные могут быть:

- **редкими** — включаются из спавна/гулага/другого LTX, которого нет в `config/scripts`;
- **мёртвыми** — зарегистрированы, но нигде не активируются;
- **generic** — включаются не через `active`, а через поля `[logic]`;
- **историческими** — файла нет или регистрация закомментирована.

---

## 7. Ошибки реестра

| Ошибка | Последствие | Проверка |
|---|---|---|
| `load_scheme` на несуществующий файл | `_G[filename] == nil` → `abort` при активации | XL001 |
| Дублирующийся `scheme` | последняя регистрация перезаписывает | XL002 |
| `scheme` не совпадает с префиксом секции | `schemes[scheme] == nil` → `abort` | XL004 |
| `stype` не тот | не включатся нужные generic-схемы; не тот lifecycle | XL004 |
| `modules.script` не загружен | `schemes` пуст | XL001/XL017 |
| `set_scheme` отсутствует | вызов `nil` | XL017 |
| `add_to_binder` отсутствует | нет action/evaluator, схема не работает через planner | XL017 |

---

## 8. Ссылки

- `_g.script:7-17` — `schemes`, `stypes`, `load_scheme`.
- `modules.script:1-121` — все регистрации.
- `utils.script:516-523` — `get_scheme_by_section`.
- `xr_logic.script:372-441` — использование `schemes[scheme]`.
- `xr_logic.script:501-523` — `assign_storage_and_bind`.
- `xrGame/script_engine.cpp:435-458` — автозагрузка.
- `refactor-explicit-scheme-wiring/design.md:45-96` — инвариант регистрации.

---

## 9. Открытые вопросы

- `reactions` — файл есть, регистрация закомментирована. Включить или удалить файл?
- `ph_camera`, `heli_attack`, `sr_blow_hide` — удалить регистрации или восстановить файлы?
- `xrs_medic` — удалён в рабочем дереве; в исторических сейвах мог быть `scheme`? Проверить.
- `olr_ai_hideout` вызывается в `enable_generic_schemes` дважды; это осознанно или дубль?
- `ai_tradings`/`trader`/`trade_agree` — пересечение функций; нужна карта, кто чем владеет.

---

## Обновление 1 — 2026-11-28 — исправление количества регистраций

В тексте выше указано «91 регистрация» и «4 схемы без файла». Это **неверно**.

Точный пересчёт по текущему `modules.script`:

- `load_scheme` — **84** вызова;
- уникальных схем — **84**;
- уникальных файлов — **83** (`meet` и `actor_dialogs` делят `xr_meet.script`);
- схем с существующим файлом — **81**;
- схем без файла — **3**: `ph_camera`, `heli_attack`, `sr_blow_hide`;
- `reactions` — файл `xr_reactions.script` существует, но регистрация закомментирована, поэтому в 84 не входит;
- `sr_deadnight` — только комментарий, файла нет, регистрации нет.

По типам (все регистрации / с существующим файлом):

| Тип | Регистраций | С файлом |
|---|---:|---:|
| `stype_stalker` | 30 | 30 |
| `stype_mobile` | 13 | 13 |
| `stype_item` | 15 | 14 |
| `stype_heli` | 2 | 1 |
| `stype_restrictor` | 24 | 23 |
| **Итого** | **84** | **81** |

Причина ошибки: первичный подсчет смешал закомментированные строки, отсутствующие файлы и уникальные схемы. Исправленный источник — `docs/xr_logic/tools/scan_corpus.py` (поле `registry_total`).

---

## Обновление 2 — 2026-11-28 — окончательный пересчёт реестра

Обновление 1 всё ещё считало закомментированные `load_scheme` активными. Точный пересчёт по строкам:

- **80** активных `load_scheme` (все файлы существуют);
- **79** уникальных файлов (`meet` и `actor_dialogs` делят `xr_meet.script`);
- **4** закомментированные регистрации:
  - `reactions` — файл есть, регистрация закомментирована;
  - `ph_camera`, `heli_attack`, `sr_blow_hide` — файлов нет.
- `sr_deadnight` — только комментарий, файла и регистрации нет.

По типам (активные):

| Тип | Схем |
|---|---:|
| `stype_stalker` | 29 |
| `stype_mobile` | 13 |
| `stype_item` | 14 |
| `stype_heli` | 1 |
| `stype_restrictor` | 23 |
| **Итого** | **80** |

Причина: `LOAD_SCHEME_RE` искал `load_scheme(` по всему тексту и не проверял, что строка не начинается с `--`. Исправлено в `xr_logic_lab/core/registry.py` и `tools/scan_corpus.py`: теперь реестр строится построчно с пропуском комментариев.
