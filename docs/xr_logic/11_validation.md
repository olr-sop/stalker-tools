# 11. Rulebook: статическая проверка схем

**Версия 1.0 — 2026-11-28.**
**Статус:** спецификация; реализация — в `xr_logic_lab/core/validator.py`.
**Принцип:** каждое правило объясняет, **почему** это ошибка, со ссылкой на код и примером.

---

## 1. Severity

| Уровень | Значение | Что делать |
|---|---|---|
| **P0** | Гарантированный `abort`/незапуск схемы | Исправить до запуска |
| **P1** | Почти наверняка ошибка поведения | Исправить или объяснить |
| **P2** | Подозрительно/мёртвый код | Проверить |
| **INFO** | Наблюдение/стиль | Не обязательно |

Правило не должно давать P0, если условие зависит от динамики (спавн, гулаг, `#include`, `cfg`).

---

## 2. Реестр

### XL001 — `load_scheme` ссылается на отсутствующий файл

**Severity:** P0.
**Почему:** `activate_by_section` делает `_G[filename]` и `abort("can't call ... a nil value")`.
**Проверка:** для каждой записи `load_scheme(file, scheme, stype)` проверить `gamedata/scripts/<file>.script`.
**Пример:**

```lua
load_scheme("ph_camera", "ph_camera", stype_item) -- файла нет
```

**Исключение:** запись закомментирована — INFO, не P0.

### XL002 — дублирующийся `scheme`

**Severity:** P0.
**Почему:** `schemes[scheme] = filename` перезаписывает; вторая регистрация может быть с другим файлом/типом.
**Проверка:** собрать все `load_scheme` (включая условные/динамические), найти повторы.
**Пример:** два `load_scheme("xr_walker", "walker", ...)`.

### XL003 — `[logic] active` ссылается на отсутствующую секцию

**Severity:** P0.
**Почему:** `activate_by_section` → `abort("section does not exist")`.
**Проверка:** `active` (последняя else-ветка и все цели) → секция в том же файле/`cfg`/include.
**Ограничение:** секция может быть в другом файле через `cfg`; тогда проверять после разворота.

### XL004 — секция не соответствует зарегистрированной схеме

**Severity:** P0.
**Почему:** `utils.get_scheme_by_section(section)` даёт префикс; `schemes[scheme]` может быть `nil`.
**Проверка:** префикс до `@` и без цифр → `schemes`.
**Пример:** `active = walker_2` → схема `walker_` (с подчёркиванием) → не найдена.

### XL005 — `set_scheme`/`add_to_binder` отсутствует

**Severity:** P0/P1.
**Почему:** `activate_by_section` вызывает `set_scheme`; `assign_storage_and_bind` — `add_to_binder`.
**Проверка:** для активной схемы — оба метода; для generic — соответствующий `set_*`.
**Исключение:** схемы без `set_scheme` (см. `05_registry.md`) — не ошибка, если они generic.

### XL006 — `stype` не соответствует биндеру

**Severity:** P1.
**Почему:** `enable_generic_schemes` и lifecycle зависят от `stype`; неверный тип → не те generic-схемы/не тот `initialize_obj`.
**Проверка:** схема используется в LTX объекта, чей биндер передаёт другой `stype`.
**Пример:** `mob_walker` в `[logic]` сталкера.

---

## 3. Секции и поля

### XL007 — отсутствует обязательное поле

**Severity:** P1.
**Почему:** `utils.cfg_get_*` с `mandatory=true` делает `abort`.
**Проверка:** из `set_scheme` собрать `cfg_get_*` с пятым аргументом `true`; проверить наличие в секции.
**Пример:** `walker` без `path_walk`.

### XL008 — неизвестный ключ в секции схемы

**Severity:** P2.
**Почему:** скорее всего опечатка или мёртвое поле; `cfg_get_*` его не прочитает.
**Проверка:** ключ не входит в набор полей схемы, не `on_*`, не служебный (`danger`, `meet`, `combat_ignore`, ...).
**Осторожно:** схемы могут читать поля динамически/через другие модули; вести whitelist.

### XL009 — полеoverrides в `[logic]`, а читается из state-секции

**Severity:** P1.
**Почему:** `cfg_get_overrides` вызывается с `section` (активная секция), а не `[logic]`; поле в `[logic]` не применяется.
**Пример:** `combat_ignore_cond` в `[logic]` (21 файл).
**Проверка:** ключи `heli_hunter`, `combat_ignore_cond`, `combat_ignore_keep_when_attacked`, `combat_type`, `on_combat`, `companion_enabled`, `no_loot`, `soundgroup` в `[logic]`.

### XL010 — дублирующийся ключ в секции

**Severity:** P2.
**Почему:** LTX-парсер/`CInifile` может вернуть последнее/первое значение; поведение неочевидно.
**Проверка:** одинаковые ключи в одной секции.

### XL011 — наследование затирает обязательное поле

**Severity:** P2.
**Почему:** `[child]:parent` может переопределить `path_walk` пустым/неверным.
**Проверка:** развернуть наследование и проверить итоговое значение.

### XL012 — тип значения не соответствует ожидаемому

**Severity:** P1.
**Почему:** `cfg_get_number` вернёт `nil`/0 при неверном формате; `cfg_get_bool` — `false`.
**Проверка:** `number`, `bool`, `string` по вызову.
**Пример:** `on_timer = abc|...` → `tonumber` = nil.

---

## 4. Переходы и condlist

### XL013 — цель перехода не существует

**Severity:** P1 (P0, если это `active`).
**Почему:** `switch_to_section` → `activate_by_section` → `abort`.
**Проверка:** все цели `on_*`, `active`, `never` (never — валидная цель).
**Осторожно:** цель может быть в `cfg`/include/динамическом LTX.

### XL014 — неизвестная функция условия/эффекта

**Severity:** P1.
**Почему:** `pick_section_from_condlist` делает `abort`, если функции нет в `xr_conditions`/`xr_effects`.
**Проверка:** `=func`/`!func` в `{}` и `%...%` → таблицы функций.
**Осторожно:** функции могут быть добавлены другим модом/динамически.

### XL015 — неверное число/тип параметров функции

**Severity:** P1.
**Почему:** функция может сравнить `nil`/строку с числом; результат — ошибка или ложное условие.
**Проверка:** сигнатура функции (по AST/регэкспу) vs `params`.
**Ограничение:** не все функции имеют явную арность.

### XL016 — `~prob` вне 0..100 или не число

**Severity:** P1.
**Почему:** `tonumber` = nil → `prob` = nil → ветка трактуется как infoportion с `name` = числом? В `parse_infop` `prob = tonumber(infop_name)`; если nil, то `infop.prob` = nil, `infop.name` не задан → далее `has_alife_info(nil)` → ошибка/ложь.
**Проверка:** `~` только с числом 0..100.

### XL017 — `~` в блоке эффектов

**Severity:** P1.
**Почему:** в `infop_set` нет ветки для `prob`; `infop.required == nil` → `disable_info_portion(infop.name)` с `name == nil`.
**Проверка:** `%...%` не содержит `~`.

### XL018 — пропущенный номер `on_*`

**Severity:** P1.
**Почему:** `add_conditions` останавливается на первом `nil`; `on_info2` без `on_info` не читается.
**Проверка:** для каждого базового поля проверить непрерывность 1..N.
**Пример:** `on_info2 = ...` без `on_info`.

### XL019 — нет else в `active`

**Severity:** P0.
**Почему:** `determine_section_to_activate` делает `abort("section 'active' has no conditionless else clause")`, если `pick_section` вернул nil.
**Проверка:** последняя ветка `active` без `{}` и `%...%` (или с пустыми).
**Пример:** `active = {+foo} a, {+bar} b` — нет else.

### XL020 — `never` без эффектов

**Severity:** P2.
**Почему:** `never` возвращает nil, ничего не делая; вероятно, хотели что-то сделать.
**Проверка:** `section == "never"` и `infop_set` пуст.

### XL021 — переход в себя с эффектами

**Severity:** P2.
**Почему:** `switch_to_section` вернёт false, но `infop_set` уже применится; эффект может повторяться каждый тик.
**Проверка:** target == текущая секция и `infop_set` непуст.
**Исключение:** эффект идемпотентен (например, `+flag`, который уже есть).

### XL022 — несколько `{}`/`%%` в одной ветке

**Severity:** P1.
**Почему:** жадный парсер захватит лишнее; ветка развалится.
**Проверка:** в одном clause не более одного `{...}` и одного `%...%`.

### XL023 — запятая внутри параметров функции

**Severity:** P1.
**Почему:** `parse_condlist` делит по запятым; `func(a,b)` разорвётся.
**Проверка:** запятая внутри `(...)`.
**Исключение:** запятая в строковом литерале? Lua-парсер LTX не понимает кавычки; всё равно ошибка.

### XL024 — незакрытая скобка/блок

**Severity:** P0.
**Почему:** `parse_infop` делает `abort("wrong condlist")`.
**Проверка:** баланс `()`, `{}`, `%%`.

---

## 5. Жизненный цикл и события

### XL025 — схема не получит `update`

**Severity:** P1.
**Почему:** для stalker биндер не шлёт `update`; если схема реализует только `update` и не добавляет action — она не обновляется.
**Проверка:** stype == stalker, у схемы есть `update`, нет `add_to_binder`/action.
**Исключение:** схема может обновляться через `extrapolate_callback`.

### XL026 — событие не реализовано

**Severity:** P1.
**Почему:** `issue_event` молча пропускает отсутствующий метод; схема может не работать.
**Проверка:** биндер шлёт `hit_callback`/`death_callback`/`use_callback`, а у схемы нет метода и нет action, который его реализует.
**Осторожно:** методы могут быть унаследованы/добавлены динамически.

### XL027 — коллизия action/evaluator ID

**Severity:** P1.
**Почему:** `manager:add_action(id, ...)`/`add_evaluator` перезапишет существующий; planner будет вести себя непредсказуемо.
**Проверка:** собрать `xr_actions_id.*` + смещения, `xr_evaluators_id.*`; найти пересечения.
**Осторожно:** ID могут быть намеренно общими (общие свойства).

### XL028 — `pstor_store` с неподдерживаемым типом

**Severity:** P1.
**Почему:** `pstor_store` делает `abort` для table/function/userdata.
**Проверка:** аргумент `val` — литерал/переменная с известным типом; если table — P1.
**Осторожно:** тип может быть динамическим.

### XL029 — `pstor` ключ не читается/не пишется

**Severity:** P2.
**Почему:** мёртвые данные/потеря состояния.
**Проверка:** сопоставить `pstor_store` и `pstor_retrieve` по ключам.

### XL030 — `on_timer` без числа

**Severity:** P1.
**Почему:** `cfg_get_number_and_condlist` проверяет `par[1]`, но `tonumber` может дать nil; `activation_time + nil` → ошибка.
**Проверка:** первый параметр — число.

---

## 6. Движок/биндер

### XL031 — `set_callback` без снятия

**Severity:** P2.
**Почему:** висячий callback на удалённый объект/биндер.
**Проверка:** `set_callback(type, fn, self)` без парного `set_callback(type, nil)` в `net_destroy`/`clear_callbacks`.

### XL032 — `initialize_obj` без `db.actor`

**Severity:** P2.
**Почему:** часть схем/эффектов использует `db.actor`; при `nil` — abort.
**Проверка:** вызов `initialize_obj` до `db.actor` (в меню/загрузке).

### XL033 — `net_destroy` без `db.storage[id] = nil`

**Severity:** P2.
**Почему:** утечка/старые данные при повторном спавне.
**Проверка:** биндер удаляет объект, но не storage.

### XL034 — несимметричный save/load

**Severity:** P0.
**Почему:** поток байт читается неверно; сейв ломается.
**Проверка:** сравнить порядок `w_*`/`r_*` в `save`/`load` одного биндера.

---

## 7. Примеры диагностик

### 7.1. `active` без else

```ini
[logic]
active = {+foo} walker
```

Диагностика:

```text
XL019 P0 file.ltx:2
active не имеет else-ветки. Если foo нет, determine_section_to_activate
сделает abort("section 'active' has no conditionless else clause").
Добавьте: active = {+foo} walker, walker
```

### 7.2. `on_info2` без `on_info`

```ini
[walker]
on_info2 = {+foo} walker2
```

```text
XL018 P1 file.ltx:5
on_info2 не будет прочитан: cfg_get_switch_conditions останавливается
на первом отсутствующем on_info. Переименуйте в on_info или добавьте on_info.
```

### 7.3. `~` в эффектах

```ini
on_info = {+foo} bar %~50%
```

```text
XL017 P1 file.ltx:3
~ в блоке %...% не поддерживается. pick_section_from_condlist
не обрабатывает prob в infop_set и может вызвать disable_info_portion(nil).
```

### 7.4. Эффект в себя

```ini
[walker]
on_info = {+foo} walker %=play_snd(device\door\door_servomotor)%
```

```text
XL021 P2 file.ltx:7
Переход в ту же секцию: switch_to_section вернёт false, но эффект
применится снова на следующем update. Добавьте -foo или флаг.
```

---

## 8. Как реализовать

### 8.1. Пайплайн

1. **Registry**: `modules.script` → `SchemeRegistry`.
2. **Scheme Specs**: AST/сканер `*.script` → поля, методы, ID, события.
3. **LTX**: парсер с include/наследованием → `LtxModel`.
4. **Logic**: `[logic]`/state-секции → `LogicModel`.
5. **Condlist**: парсер → `Clause`.
6. **Rules**: каждая правило — функция `(model) -> list[Diagnostic]`.
7. **Report**: JSON + Markdown + UI.

### 8.2. Формат диагностики

```json
{
  "rule": "XL019",
  "severity": "P0",
  "file": "gamedata/config/scripts/.../npc.ltx",
  "line": 12,
  "section": "logic",
  "field": "active",
  "message": "active не имеет else-ветки",
  "explanation": "...",
  "snippet": "active = {+foo} walker",
  "fix_hint": "active = {+foo} walker, walker",
  "source": "xr_logic.script:221-224"
}
```

### 8.3. Приоритет реализации

1. XL001–XL005, XL007, XL013, XL014, XL018–XL020, XL024, XL030, XL034 — самые дешёвые и полезные.
2. XL008, XL009, XL021, XL025–XL027 — требуют модели схем.
3. XL010–XL012, XL015–XL017, XL022–XL023, XL028–XL029, XL031–XL033 — после парсера/сигнатур.

---

## 9. Ложные срабатывания

- Динамические секции `gulag_*`, `*` — не проверять как статические.
- `cfg`/`#include` — разворачивать до проверки целей.
- Схемы, добавляемые модами, — registry должен быть расширяемым.
- `never` — валидная цель.
- `nil` — валидное отключение, кроме `gulag:setup_logic`.
- Одинаковые имена функций в разных модулях — проверять владельца.

---

## 10. Ссылки

- `xr_logic.script:209-227` — `active`/else.
- `xr_logic.script:372-441` — `activate_by_section`.
- `xr_logic.script:580-682` — condlist.
- `xr_logic.script:830-918` — парсер infop.
- `xr_logic.script:934-1005` — `parse_condlist`.
- `xr_logic.script:1100-1134` — `cfg_get_switch_conditions`.
- `xr_logic.script:1136-1169` — overrides.
- `xr_logic.script:1260-1385` — pstor.
- `xr_logic.script:1387-1492` — save/load.
- `xr_logic.script:501-523` — storage/bind.
- `05_registry.md`, `04_lifecycle.md`.

---

## 11. Открытые вопросы

- Как определять арность функций `xr_conditions`/`xr_effects` без полноценного AST? Использовать `luaparser` + fallback.
- Считать ли `on_info` в `[logic]` ошибкой XL009 или просто INFO?
- Как проверять `cfg`-файлы, если путь динамический (`*`)?
- Нужно ли правило «секция не используется»? Оно будет шуметь из-за спавна/гулага.
- Как учитывать `#include` в `CInifile`? Проверить, поддерживает ли OLR `#include` в LTX и как он разворачивается.

---

## Обновление 1 — 2026-11-28 — первые реализованные правила

Реализованы в `xr_logic_lab/core/validator.py`:

- XL001, XL003, XL004, XL007, XL009, XL013, XL014, XL016, XL017, XL018, XL019, XL020, XL024, XL030.

Прогон по корпусу (1192 LTX):

- P0 — 0;
- P1 — 44 (41 XL009 + 3 XL018);
- P2 — 1 (XL009 `on_info` в `[logic]`).

### Что важно для rulebook

1. **XL009 нельзя считать только стилем.** 41 файл с `combat_ignore_cond` в `[logic]` — реальное игнорирование поля.
2. **XL018 — реальный P1**, подтверждён на трёх файлах.
3. **Пустая цель condlist — не ошибка.** Это легальный effects-only clause; правило XL024 не должно её ловить.
4. **`[logic]` с `info_enable`/`no_bind` — не XR Logic.** Это лампы/машины; XL003 не должен срабатывать.
5. **Секции `[on_hit]`, `[on_death]`, `[danger_condition@...]` — не схемы.** Их нужно исключать из XL004.

### Следующие правила

- XL008 (неизвестный ключ) — после того как будут размечены все поля схем.
- XL010 (дубликаты) — легко.
- XL021 (эффект в себя) — нужно знать текущую секцию; в статике можно только предупредить.
- XL025–XL027 (события/ID) — после модели action/evaluator.
- XL031–XL034 (биндеры/save-load) — после AST биндеров.

---

## Обновление 3 — 2026-11-28 — уточнение XL017

В разделе XL017 сказано «может вызвать `disable_info_portion(nil)`». Точнее: у `~N` в `infop_set` нет `func`, `required` и `name`; сначала вызывается `has_alife_info(nil)` (ошибка/undefined), и только при истинном результате — `disable_info_portion(nil)`. Правило XL017 остаётся P1, но объяснение нужно читать с этой поправкой.

---

## Обновление 2 — 2026-11-28 — уточнение по XL009

В обновлении 1 сказано «41 файл с `combat_ignore_cond`». Точнее:

- 41 диагностика;
- 21 уникальный файл (в части файлов оба поля: `combat_ignore_cond` и `combat_ignore_keep_when_attacked`).

Правило считает диагностики по полям, поэтому один файл может дать две записи.

---

## Обновление 4 — 2026-11-28 — XL010, XL021, XL035

Добавлены:

- **XL010** (P2) — дубликат ключа в секции;
- **XL021** (P2) — переход в текущую секцию с эффектами (эффекты повторяются);
- **XL035** (P2) — состояние недостижимо из `[logic]` в статическом графе.

Текущий прогон по корпусу:

- 56 диагностик;
- 44 P1: XL009 42, XL018 3;
- 12 P2: XL010 4, XL035 7, XL009 1.

XL035 — намеренно P2: Lua может переключать секции напрямую, а `cfg`/динамические LTX не разворачиваются. Примеры реальных «мёртвых» состояний: `esc_stalker_toad_guard_1.ltx` (`walker2` — переход закомментирован), `ros_stalker_corpse_force.ltx` (`ph_idle` не используется).

---

## Обновление 5 — 2026-11-28 — XL040–XL054 (форматы схем)

| ID | Severity | Что проверяется |
|---|---|---|
| XL040 | P1 | `meet`/`wounded`/`sr_timer`: malformed `dist|state[@sound]` |
| XL041 | P2 | Порядок порогов должен быть убывающим (far→near) |
| XL042 | P0/P1 | `sr_timer`: `type` не inc/dec; `start_value` не число |
| XL043 | P0/P1 | `sr_teleport`: нет point/look, разрыв цепочки, нечисловой prob/timeout |
| XL044 | P0 | `mob_camp`: нет `path_look`; min_radius > max_radius |
| XL045 | P0 | `camper`: `sniper=true` + `no_retreat=true` |
| XL046 | P0/P1 | `ph_sound`: min_idle > max_idle; нет snd/type |
| XL047 | P0 | `ph_force`: force/time <= 0; нет point |
| XL048 | P1/P2 | `ph_code`: нет code/on_check_code; нечисловой code; on_code без code |
| XL049 | P0 | `sr_sound`: нет snd/type; play_at_actor + path |
| XL050 | P1 | `ph_door`: не bool в closed/locked/no_force/show_tips |
| XL051 | P2 | `ph_gate`: locking не soft/hard/none |
| XL052 | P1 | `ph_oscillate`: period/force <= 0 |
| XL053 | P2 | `ph_car`: usable + path_walk одновременно |
| XL054 | P2 | `sr_psy_antenna`: intensity вне 0..10000 |

### Важные уточнения

1. **XL041:** `get_key_from_distance` (см. `xr_meet`/`xr_wounded`) сохраняет последний порог с `dist >= current`, поэтому правильный порядок — **убывающий** (30, 20, 10), а не возрастающий. Первая версия правила была инвертирована.
2. **XL054:** `sr_psy_antenna` умножает `eff_intensity`/`hit_intensity` на `0.01`; 1000 в LTX — это 10.0, а не ошибка. Диапазон LTX — 0..10000.
3. **XL049:** `play_at_actor=true` нельзя сочетать с `position`-путём; `random` допустим.
4. **XL040:** `victim = nil` и пустые значения — валидные special cases, не ошибка.

Текущий прогон: 57 диагностик (44 P1, 13 P2), 0 P0. Большинство схем используют дефолты, поэтому новые правила почти не шумят на корпусе; они рассчитаны на проверку вставленной схемы в UI.

---

## Обновление 6 — 2026-11-28 — XL017, XL055, XL056

- **XL017** — активная схема без `set_scheme`/`add_to_binder`;
- **XL055** — `danger_condition`-поля должны быть числовыми;
- **XL056** — поле `danger` ссылается на отсутствующую секцию (будут дефолты).

Текущий прогон: **64 диагностики** (44 P1, 20 P2):

- XL009 42;
- XL035 7;
- XL056 7;
- XL010 4;
- XL018 3;
- XL054 1.

Новые XL056-находки:

- `gar_stalker_artifact_scene.ltx` — `danger = danger_condition@scout`, секции нет в файле;
- `yan_scientist_junior_assistant.ltx` — `danger = danger_ignore` (6 состояний), секции нет.

Это P2: `xr_danger.reset_danger` не падает, а использует дефолтные дистанции/инерцию.

---

## Обновление 7 — 2026-11-28 — XL057, XL058, include/cfg

- **XL057** — значение поля не соответствует `cfg_get_bool`/`cfg_get_number`/`cfg_get_float`.
- **XL058** — `[logic] cfg` указывает на отсутствующий файл (P0).
- LTX-парсер разворачивает `#include`; `resolve_logic_file` — `cfg`.

На корпусе `config/scripts` новых срабатываний нет (include/cfg там не встречаются), но правила работают для пользовательских файлов.
