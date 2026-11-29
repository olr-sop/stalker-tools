# GULAG LTX: полный ресёрч перед реализацией

**Дата:** 2026-11-29.
**Статус:** исследование + первый срез поддержки (core/CLI/UI). Динамические LTX пока только помечаются.
**Источники:** `gamedata/config/misc/gulag_*.ltx`, `gamedata/scripts/gulag_*.script`,
`gamedata/scripts/xr_gulag.script`, `gamedata/scripts/gulag_tasks.script`,
`gamedata/scripts/smart_terrain.script`, `gamedata/config/scripts/smart/**`.

---

## 1. Короткий вывод

`gulag_*.ltx` — это **не обычные spawn-логики** и не файлы с `[logic]`.
Это библиотеки работ (jobs) для smart terrain:

- `[logic@<job>]` — входная секция работы;
- `active = <scheme>@<job>` — активная state-секция;
- `<scheme>@<job>` — обычные state-секции схемы;
- `[meet@...]`, `[danger@...]`, `[combat_ignore@...]`, `[on_hit@...]`,
  `[death@...]`, `[actor_dialogs]` — helper-секции.

Сама игра при выборе работы вызывает:

```text
xr_gulag:setup_logic
  → configure_schemes(obj, self.ltx, ..., section = "logic@job", self.name)
  → determine_section_to_activate(..., "logic@job")
  → activate_by_section(obj, self.ltx, sect)
```

То есть `logic@job` играет роль `[logic]`, но называется иначе и может быть
нескольких видов: `logic@...`, `logic1@...`, `logic2@...`.

**Следствие для лаборатории:** для каждого `logic@job` нужно строить отдельную
виртуальную модель `[logic]` и отдельный граф. Нельзя просто добавить
`gulag_*.ltx` в текущий обход `config/scripts`.

---

## 2. Файлы и объёмы

Статические файлы:

| Файл | Строк | Секций | `logic@` работ |
|---|---:|---:|---:|
| `config/misc/gulag_escape.ltx` | 396 | 80 | 35 |
| `config/misc/gulag_garbage.ltx` | 220 | 42 | 18 |
| `config/misc/gulag_bar.ltx` | 456 | 77 | 32 |
| `config/misc/gulag_yantar.ltx` | 35 | 10 | 5 |
| `config/misc/gulag_agroprom.ltx` | 35 | 10 | 5 |
| `config/misc/gulag_military.ltx` | 255 | 56 | 22 |
| `config/misc/gulag_tasks.ltx` (с include) | 319 секций | 319 | **138** |

`gulag_tasks.ltx` содержит:

```ini
#include "gulag_escape.ltx"
#include "gulag_garbage.ltx"
#include "gulag_bar.ltx"
#include "gulag_yantar.ltx"
#include "gulag_agroprom.ltx"
#include "gulag_military.ltx"
```

Плюс собственные тестовые шаблоны (`logic@walker1`, `logic@test1_sleeper1`,
`logic@campers_camper1`, ...).

После include:

- **319 секций**;
- **138 работ** (`logic@`, `logic1@`, ...);
- **138 уникальных `active`-целей**;
- дубликатов имён секций между файлами нет;
- все `active`-цели существуют;
- все схемы из `active` зарегистрированы в `modules.script`.

### 138 работ по схемам

| Схема | Работ |
|---|---:|
| `walker` | 79 |
| `kamp` | 18 |
| `sleeper` | 13 |
| `remark` | 11 |
| `camper` | 7 |
| `patrol` | 4 |
| `mob_walker` | 2 |
| `mob_home` | 2 |
| `rest` | 1 |
| `follower` | 1 |

### 21 статическая работа не упоминается в Lua

Поиск `section = "logic@..."` в `gulag_*.script` даёт **117** статических
работ. Ещё **21** секция существует в LTX, но не встречается в скриптах
(шаблоны/старый запас/динамические варианты):

- `logic@agr_military_stalkers_smart_kamp1`;
- `logic@bar_dolg_zastava1_walker1..3`;
- `logic@bar_dolg_zastava2_walker1..3`;
- `logic@campers_camper1..3`;
- `logic@esc_lager_sleeper3`, `logic@esc_lager_sleeper6`;
- `logic@esc_lager_walker1`, `logic@esc_lager_walker2`;
- `logic@gar_dolg_blokpost_raid1`;
- `logic@rest_rest`, `logic@search_walker`;
- `logic@test_mob1_mob_home`;
- `logic@walkers_walker1..3`.

Их нельзя автоматически считать ошибками: часть — шаблоны для динамических
гулагов, часть — старые тестовые сцены.

---

## 3. Полная цепочка загрузки

### 3.1. Smart terrain

Объект `smart_terrain` в spawn custom data содержит `#include` на
`config/scripts/smart/...`:

```ini
[smart_terrain]
type = esc_blokpost
capacity = 10
groups = 0, 10
```

`type` — ключ к `load_job`/`load_ltx` соответствующего `gulag_<level>.script`.
`capacity` ограничивает число работ.

### 3.2. `xr_gulag`

`xr_gulag.gulag:load_jobs`:

```text
gulag_tasks.loadJob(self.Job, self.name, self.type, ...)
self:init_ltx(self.name, self.type)
```

`gulag_tasks.loadJob`:

1. Добавляет тестовые работы для типов `test`, `test1`, `test2`,
   `test_restr_changer`, `test_out`, `test_mob`, `test_mob1`.
2. Проходит `level_gulags` (список `gulag_general`, `gulag_escape`, ...)
   и вызывает `v.load_job(...)`.
3. Для каждой добавленной работы записывает `loaded_by` и `loaded_by_line`
   (имя скрипта и строка определения).

`xr_gulag:init_ltx`:

```lua
local ltx, ltx_name = gulag_tasks.loadLtx(name, type)
if ltx then
  self.ltx = ltx; self.ltx_name = ltx_name; self.ltx_is_dynamic = true
else
  self.ltx = gulag_tasks_ltx; self.ltx_name = "misc\\gulag_tasks.ltx"; self.ltx_is_dynamic = false
end
```

То есть возможны два режима:

- **dynamic LTX** — строка, собранная `load_ltx(gname, type)` в скрипте;
- **static fallback** — общий `gulag_tasks.ltx` со всеми includes.

### 3.3. `get_job_path_name`

Для каждой работы:

```lua
local section = job.section                    -- например logic@esc_blokpost_patrol1
local active_section = ltx:r_string(section, "active")
local path_field = первый из path_walk/path_main/path_home/center_point
local path_name = self.name .. "_" .. ltx:r_string(active_section, path_field)
if path_field == "center_point" and patrol_path_exists(path_name.."_task") then
  path_name = path_name .. "_task"
end
```

Следствия:

- путь в LTX **относительный**, к нему добавляется имя smart terrain;
- `path_look` не входит в `path_fields` для выбора работы, но используется схемами;
- `center_point` может получить суффикс `_task`;
- без имени smart terrain точное имя пути неизвестно, нужен suffix-match.

### 3.4. Активация схемы

`xr_gulag:setup_logic(obj, job.section)`:

```lua
xr_logic.configure_schemes(obj, self.ltx, self.ltx_name, stype, section, self.name)
local sect = xr_logic.determine_section_to_activate(obj, self.ltx, section, db.actor)
xr_logic.activate_by_section(obj, self.ltx, sect, false)
```

`section` — это `logic@job`. Внутри `configure_schemes` он используется как
`section_logic`; `enable_generic_schemes` читает из него `meet`, `danger`,
`combat_ignore`, `on_hit`, `on_death`, `actor_dialogs` и т.д.

---

## 4. Классификация секций

### 4.1. Входные работы (`logic roots`)

Пример:

```ini
[logic@esc_blockpost_patrol1]
active = patrol@esc_blokpost_day_patrol_commander
combat_ignore = combat_ignore@esc_blockpost_patrol
on_hit = on_hit@esc_blokppost_hit
on_death = death@esc_blokppost_death
```

- имя: `logic@...`, `logic1@...`, `logic2@...`;
- `scheme_of(name)` после удаления цифр и `@` даёт `logic`;
- `logic` **не зарегистрированная схема**, а корень работы;
- в одном файле много работ; каждая должна валидироваться отдельно.

### 4.2. State-секции

`active` указывает на секцию с префиксом схемы:

```ini
[patrol@esc_blokpost_day_patrol_commander]
path_walk = day_patrol_walk
formation = back
commander = true
on_signal = patrol_bridge | %+...% patrol2@...
```

Это обычные state-секции XR Logic, к ним применимы:

- `set_scheme`-поля;
- обязательные поля;
- `on_*` переходы;
- проверки схем (`XL040+`);
- path/rересурсные проверки.

### 4.3. Helper-секции

Встречаются:

| Helper | Кол-во | Пример |
|---|---:|---|
| `meet@...` | 15 | `meet@bar_visitors_walker` |
| `death@...` | 8 | `death@esc_blokppost_death` |
| `danger@...` | 2 | `danger@bar_inside` |
| `danger_condition@...` | 5 | `danger_condition@mil_sin_duel` |
| `combat_ignore@...` | 3 | `combat_ignore@esc_blockpost_patrol` |
| `on_hit@...` | 1 | `on_hit@esc_blokppost_hit` |
| `actor_dialogs` | 1 | `actor_dialogs` |

Их нельзя считать активными схемами и требовать от них `set_scheme`/`active`.
Но их содержимое надо проверять:

- `meet_state` / `meet_state_wpn` — формат `dist|state@sound`, порядок;
- `danger_condition` — числа;
- `on_info`/`on_info2` — condlist;
- `actor_dialogs` — `id` и `disable`.

### 4.4. Тестовые шаблоны

`gulag_tasks.ltx` содержит собственные работы:

```ini
[logic@walker1]
active = walker1

[walker1]
path_walk = pw1
path_look = pl1
```

Пути `pw1`, `pl1` — заглушки и в `all.spawn` отсутствуют.
Их нельзя выдавать как реальные ошибки без пометки `test/template`.
То же для `logic@test2_kamp1` (`kamp1`), `logic@test_mob*` (`home1`).

### 4.5. Устаревшие поля

В gulag-шаблонах встречаются:

- `meet_enabled` — 8 раз;
- `meet_talk_enabled` — 1 раз.

В текущем OLR они **закомментированы** в `xr_logic.cfg_get_overrides`
(`xr_logic.script:1139-1140`), то есть не читаются. Это legacy/no-op;
не надо делать их обязательными или считать ошибкой без пометки.

---

## 5. Схемы и шаблоны

### 5.1. Статические схемы

Используются 10 зарегистрированных схем:

`walker`, `kamp`, `sleeper`, `remark`, `camper`, `patrol`, `mob_walker`,
`mob_home`, `rest`, `follower`.

Все 10 есть в `modules.script`; ни одной неизвестной схемы в
`gulag_tasks.ltx` нет.

### 5.2. Динамические генераторы

`gulag_general.script` (`load_ltx`) создаёт LTX для типов:

- `general_lager`;
- `general_lair`.

`gulag_bar.script` — для `agr_u_bandits`
(`load_ltx_agr_u_bandits`).

Остальные `gulag_<level>.script` возвращают `nil`, то есть используют
статический `gulag_tasks.ltx`.

Динамический LTX генерируется из:

- реально существующих patrol paths (`level.patrol_path_exists`);
- шаблонов `[logic@...]`, `[walker@...]`, `[kamp@...]`, `[camper@...]`,
  `[patrol@...]`, `[mob_home@...]`;
- пути имеют вид `<gname>_...`.

Его нельзя полностью проверить статически без эмуляции
`patrol_path_exists`/`parse_waypoint_data`; в первой итерации его надо
помечать `dynamic`, а не ругаться на отсутствующие секции.

### 5.3. Какие шаблоны подходят

Для статического `gulag_tasks.ltx` уже подходят:

- все 10 схем;
- их обязательные/опциональные поля;
- helper-секции `meet`, `danger`, `combat_ignore`, `on_hit`, `death`;
- condlist-переходы;
- ресурсные проверки.

Не подходят без адаптации:

- `[logic@job]` как `[logic]`;
- `logic1@...`/`logic2@...` как отдельные схемы;
- helper-секции как state-секции;
- префикс пути `<gname>_`;
- короткие `center_point` (`kamp`, `camp`) и `_task`;
- динамический LTX;
- тестовые пути-заглушки.

---

## 6. Пути: результаты проверки

Если проверять только работы, на которые ссылаются скрипты (117 работ),
и разрешать gulag-суффикс `_<value>` (включая короткие значения):

- проверено **164** поля пути;
- не найдено **8** путей, и все они — тестовые заглушки:
  - `pw1`, `pl1`, `pw2`, `pl2`, `pw3`, `pl3`;
  - `kamp1` (`logic@test2_kamp1`);
  - `home1` (`logic@test_mob_mob_home`).

Без разрешения коротких суффиксов появляются ложные срабатывания на
`center_point = kamp`: реальный путь — `esc_blokpost_kamp` (суффикс `_kamp`),
но текущая эвристика не рассматривает значения короче 5 символов.

Без фильтра по referenced-работам дополнительно появляются шаблонные
`logic@campers/walkers/search/rest` и старые `logic@...zastava...`, которых
нет в текущем Lua.

`center_point` **отсутствует** в `xr_logic_lab/core/paths.py:PATH_FIELDS`;
это надо исправить перед включением gulag.

---

## 7. Что уже находит текущий валидатор

Запуск текущего `validate` на `gulag_tasks.ltx` (без gulag-режима,
`--no-paths --no-resources`) даёт **7 P2**:

- `XL010` — дубликат `meet` в `remark@mil_sin_duel`;
- `XL041` — `meet_state`/`meet_state_wpn` не по убыванию в
  `meet@bar_visitors_walker`;
- `XL056` ×4 — `danger_condition@gar_angar_seryi` отсутствует
  (ссылки в `gulag_garbage.ltx`).

Это значит:

- текущие scheme-specific проверки уже частично работают;
- но `logic@`-работы, их `active`, generic-поля и path-префиксы
  **не проверяются**;
- `danger_condition@gar_angar_seryi` — отдельная реальная находка,
  требует ручной проверки (возможно, динамическая секция).

---

## 8. Модель для реализации

### 8.1. Источник и происхождение

Нужен парсер, который сохраняет **источник каждой секции**:

```text
GulagJob:
  root: "logic@esc_blockpost_patrol1"
  source: "config/misc/gulag_escape.ltx"
  line: 16
  active: "patrol@esc_blokpost_day_patrol_commander"
  scheme: "patrol"
  referenced_by: ["gulag_escape.script:10"]
  flags: static | dynamic | test | unreferenced
```

Для included-секций нельзя показывать `gulag_tasks.ltx:17`: это строка
включённого файла. Нужен источник и локальная строка.

### 8.2. Виртуальная модель работы

Для каждого `logic@job`:

1. Взять все секции merged `gulag_tasks.ltx`.
2. Создать синтетическую `[logic]` из `[logic@job]` (те же entries/line).
3. Оставить state-секции и helper-секции.
4. Вызвать существующий `validate_model` с флагами:
   - `check_reachability = false` (иначе шаблоны и общие helper дадут шум);
   - `gulag_paths = true` (suffix + короткие значения);
   - `section_source = source`.
5. Для каждой работы строить отдельный graph с корнем `[logic]`,
   а не общий graph файла.

### 8.3. Классификация

- `logic roots`: `scheme_of(name) == "logic"` (после удаления цифр/`@`).
- `state`: `active`-цель и цели `on_*` (кроме `nil`/`never`).
- `helpers`: `meet`, `danger`, `danger_condition`, `combat_ignore`,
  `on_hit`, `on_death`, `death`, `actor_dialogs`, `abuse`, `wounded`
  (если не являются `active`-целью).
- `test/template`: работа не входит в `referenced_roots` или
  находится в `gulag_tasks.ltx` test-блоке.

### 8.4. Проверки

Обязательные:

- `active` существует и его цель существует;
- scheme target зарегистрирован;
- `set_scheme`/`add_to_binder`/`update` — как для обычных схем;
- обязательные поля активной state-секции;
- generic helper-цели (`meet`, `danger`, `combat_ignore`, `on_hit`,
  `on_death`, `actor_dialogs`) существуют;
- path-поля с gulag-суффиксом и `center_point`;
- condlist-функции/эффекты/инфопорции;
- `meet`/`wounded`/`ph_*`/`sr_*` scheme rules;
- ресурсы (звуки/анимации/диалоги).

Не проверять как ошибки:

- `logic@...` как схему;
- helper-секции как активные state;
- unreachable для unreferenced/template;
- отсутствие `set_scheme` у helper;
- `meet_enabled`/`meet_talk_enabled` как обязательные;
- динамические пути без runtime.

### 8.5. Планируемые коды

| Код | Что значит |
|---|---|
| XL063 | `logic@job`: нет `active` |
| XL064 | `active` цели работы не существует |
| XL065 | generic helper-секция (`meet`, `danger`, ...) не существует |
| XL066 | работа не referenced в Lua (P2, template) |
| XL067 | gulag path не найден с учётом `<gname>_`/`_task` |
| XL068 | `meet_enabled`/`meet_talk_enabled` — legacy no-op (P2) |

Коды 063+ зарезервированы; текущие XL061/062 заняты ресурсами.

---

## 9. План реализации

### Этап 1 — парсер и модель

- `core/gulag.py`:
  - разбор `gulag_tasks.ltx` с include и source/line;
  - `GulagJob`, `GulagCorpus`;
  - `referenced_roots` из `gulag_*.script` (regex `section = "logic@..."`);
  - `render_job_as_logic(job)` для существующего валидатора.
- `validators`:
  - `validate_gulag_job(job, merged)` через synthetic `[logic]`;
  - флаг `gulag_paths`, `check_reachability=False`;
  - `center_point` в `PATH_FIELDS`; короткий suffix.
- Тесты:
  - 319 секций/138 работ;
  - 10 схем/0 missing;
  - sample job без P0;
  - helper/danger/meet;
  - короткий `kamp`;
  - test/template не считается P0.

### Этап 2 — CLI

```powershell
python -m xr_logic_lab --gamedata ... gulag --list
python -m xr_logic_lab --gamedata ... gulag --job logic@esc_blockpost_patrol1
python -m xr_logic_lab --gamedata ... gulag --summary
```

- `--include-templates` / `--referenced-only`;
- `--json`;
- source/line/referenced flag.

### Этап 3 — UI

- вкладка **Gulag** рядом с Files/Schemes/Spawn/Ошибки;
- фильтр по source/job/scheme;
- выбор работы загружает synthetic `[logic]` в редактор;
- graph с корнем работы;
- badge `static`/`dynamic`/`test`/`template`;
- клик по ошибке показывает source file/line;
- не смешивать gulag diagnostics с корпусом `config/scripts`.

### Этап 4 — динамика

- `gulag_general`/`gulag_bar` dynamic LTX:
  - сгенерировать шаблон из all.spawn path names;
  - либо пометить `dynamic` и не валидировать полностью;
  - path checks только там, где можно восстановить gname.
- `gulag_tasks.loadLtx` cache key `*<gname>*<type>`.

### Этап 5 — golden

- `logic@esc_blockpost_patrol1`;
- `logic@bar_visitors_walker`;
- `logic@mil_sin_9` (follower);
- `logic@test2_kamp1` (short center_point);
- `logic@campers_camper1` (template);
- negative: missing active/helper/path.

---

## 10. Риски и решения

- **Несколько работ в одном файле** — валидировать по одной, не одной моделью.
- **Include line numbers** — source/line на секцию, иначе диагностика врёт.
- **Шаблоны** — referenced-only для ошибок; unreferenced помечать P2/инфо.
- **Динамические LTX** — не выдавать ложные P0; помечать `dynamic`.
- **Короткие center_point** — suffix-правило, но только в gulag-режиме,
  чтобы не ослабить обычный корпус.
- **`danger_condition@gar_angar_seryi`** — реальная находка; не «исправлять»
  автоматически, проверить, не создаётся ли секция в runtime.
- **`meet_enabled`** — legacy; P2, не P1.
- **gamedata write** — gulag-файлы только читаются; сохранение остаётся
  отдельной явной функцией.

---

## 11. Итог

GULAG-файлы действительно используют те же схемы и большинство правил
`xr_logic_lab` к ним применимо. Но их нельзя просто добавить в текущий
обход: нужен отдельный слой «работа → synthetic `[logic]`» с source/line,
gulag-путями и фильтром шаблонов.

После этого документа можно переходить к этапу 1; до него код поддержки
не менялся.


---

## 12. Уточнение после первого прохода реализации

При валидации **по работам** (117 referenced jobs, synthetic `[logic]`) текущий
набор P2 расширяется с 7 до **8**:

- добавляется `XL062` для `remark@mil_sin_trans_5`: `anim = trans_5`
  отсутствует в `state_lib.script`;
- остальные 7 — те же `XL041` (2), `XL056` (4), `XL010` (1).

Это ожидаемо: per-job проверка включает state-секции, которые общий
`validate gulag_tasks.ltx` не связывал с конкретной работой.


---

## 13. Обновление UI — 2026-11-29

- Работы в UI сгруппированы по исходному файлу.
- В редакторе показывается оригинальный `[logic@job]`; для существующего
  валидатора/графа root подменяется на `[logic]` только в тексте запроса.
- Заголовки секций больше не считаются ссылками: hover/click работает только
  на ссылках внутри значений LTX.
