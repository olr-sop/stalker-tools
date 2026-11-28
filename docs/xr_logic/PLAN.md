# План: энциклопедия XR Logic и интерактивный проверщик схем

**Статус:** активная разработка. Версия плана 1.0, 2026-11-28.
**Рабочая папка документации:** `docs/xr_logic/`.
**Источники кода:** `Q:\OLRDev\OLR` (gamedata, working tree) и `Q:\OLRDev\olr_engine` (X-Ray 1.6 OLR).
**Правило документа:** уже написанный текст не переписывается. Любое уточнение, исправление или новый результат добавляется ниже отдельным блоком `## Обновление N`. История изучения ведётся в [JOURNAL.md](JOURNAL.md).

---

## 1. Зачем это нужно

Схемы XR Logic — это не отдельный конфиг и не отдельный скрипт, а распределённая система:

- LTX-секции в `gamedata/config/scripts/**` описывают состояния и переходы;
- `gamedata/scripts/xr_logic.script` парсит условия, хранит `db.storage`, переключает секции;
- скрипты схем (`xr_walker`, `xr_kamp`, `ph_door`, `sr_timer`, ...) читают поля, собирают action/evaluator и подписываются на события;
- биндеры (`xr_motivator`, `bind_monster`, `bind_physic_object`, `bind_restrictor`, `bind_heli`) определяют, когда схема активируется и какие колбэки получает;
- движок (`CGameObject`, `CScriptBinder`, `CActionPlanner`) задаёт порядок `reload → reinit → load → net_spawn → update`, работу планировщика и сохранение.

Из-за этого ошибка в одной строке LTX может проявиться только через несколько минут игры, а «неиспользуемая» схема может быть зарегистрирована, но никогда не активирована. Нужна единая энциклопедия, где для каждой схемы видно:

1. кто её регистрирует и в каком типе (`stype_*`);
2. какая секция `[logic] active` её включает;
3. какие поля обязательны, какие опциональны и что они делают;
4. какие условия и эффекты допустимы;
5. какие события и в каком порядке вызывает движок/биндер;
6. что произойдёт при переключении, смерти, сохранении и загрузке;
7. какие ошибки можно найти статически, без запуска игры.

Параллельно нужен интерактивный стенд: вставил LTX-секцию или Lua-фрагмент — получил список ошибок, предупреждений, карту состояний и теоретический порядок вызовов.

---

## 2. Цели и результаты

### 2.1. Обязательные результаты

| № | Результат | Критерий готовности |
|---|---|---|
| R1 | Энциклопедия по движку и рантайму | Все ключевые C++-точки входа имеют ссылки `файл:строка`, описаны порядок вызовов и контракты |
| R2 | Полный справочник `xr_logic` | Разобраны все публичные функции, `db.storage`, `configure_schemes`, `activate_by_section`, `issue_event`, `pstor`, save/load |
| R3 | Справочник condlist | Грамматика, реальный парсер, семантика `+ - ~ = !`, параметры, ошибки, примеры |
| R4 | Каталог всех схем | Для каждой зарегистрированной схемы: файл, тип, поля, события, примеры, статус использования |
| R5 | Карта жизненного цикла | Отдельно для stalker, mobile, item, restrictor, heli; с точными последовательностями |
| R6 | Каталог LTX-корпуса | Сколько файлов/секций, какие схемы реально используются, какие поля встречаются, аномалии |
| R7 | Rulebook валидатора | Правила с ID, severity, примером «плохо/хорошо», ссылкой на код |
| R8 | Интерактивный стенд | Локальный Python-сервер + web UI: LTX/Lua-редакторы, диагностика, граф состояний, таймлайн |
| R9 | Тесты стенда | Golden-тесты на реальных и синтетических примерах, регрессии |
| R10 | Передача | `requirements*.txt`, README запуска, инструкция для другого разработчика |

### 2.2. Не цели

- Не запускать игру, `luac`, редакторы и упаковщики без явной просьбы пользователя.
- Не изменять `gamedata` и не «чинить» схемы в рамках исследования.
- Не писать полноценный Lua-интерпретатор и не эмулировать AI/физику.
- Не заменять игровую проверку: стенд даёт теоретический результат, финальная проверка — в игре.

---

## 3. Источники истины и фиксация снимка

Порядок доверия:

1. **Код движка** — `Q:\OLRDev\olr_engine\xray\xrGame`, `xray\xr_3da`, `xray\xrSE_Factory`.
2. **Код gamedata** — `Q:\OLRDev\OLR\gamedata\scripts`, особенно `_g.script`, `modules.script`, `xr_logic.script`, `xr_motivator.script`, биндеры.
3. **LTX-корпус** — `Q:\OLRDev\OLR\gamedata\config\scripts`.
4. **Существующая документация** — `OLR/AGENTS.md`, `OLR/openspec`, `tools/scripts_audit/README.md`.
5. **Внешние реализации** — vanilla X-Ray, другие моды; только как сравнительный материал, не как истина для OLR.

Снимок на 2026-11-28:

- `OLR` HEAD `29a551c23`, рабочее дерево изменено (активный рефакторинг `refactor-explicit-scheme-wiring`).
- `olr_engine` HEAD `55fbe766`.
- `xr_logic.script`: 54 390 байт, 1546 строк, SHA-256 `6602d830c7d02eee6a576c17f2edd766b1fc669fba192bbc0df640ba5e05b2aa`.
- `modules.script`: SHA-256 `7b06a3c6766404c569d8ec0ce4b0e001a4e57f738df781e0db1073b5dbc7f504`.
- `xr_motivator.script`: SHA-256 `9a33dc4f16497dd814717f9042eb4083f440134a12448911a12d435df7b4de26`.

Рабочее дерево может меняться. Перед каждым большим этапом хеши пересчитываются и записываются в журнал. Если файл изменился, в документации появляется `Обновление` с новой ссылкой и, при необходимости, отдельная пометка «поведение изменилось».

Кодировки:

- `gamedata/**/*.script`, `*.ltx` — Windows-1251;
- `gamedata/config/text/eng/**` и шейдеры — UTF-8;
- документация в `stalker_tools` — UTF-8 без BOM;
- читать gamedata только через декодирование CP1251, не через «сырой» UTF-8.

---

## 4. Правило append-only

Это главное правило проекта документации.

1. Новый документ создаётся один раз и получает `Версия 1.0` + дату.
2. Уже написанные абзацы, таблицы и примеры **не редактируются**.
3. Новый материал добавляется в конец файла:

   ```markdown
   ## Обновление 2 — 2026-11-28 — уточнение по on_timer

   Ниже — новое знание. Предыдущий текст оставлен как исторический снимок.
   ```

4. Если предыдущий текст оказался неверным, это не затирается: добавляется `Обновление N — исправление`, где указано, что именно было неверно и почему.
5. Сгенерированные приложения (`appendix/*.md`) можно перегенерировать, но в шапке фиксируется команда, дата и хеш исходников; старая версия при необходимости сохраняется как `*.snapshot-YYYYMMDD.md`.
6. Журнал `JOURNAL.md` пополняется после каждого шага: что прочитано, какие команды выполнены, какие выводы, какие вопросы остались.

---

## 5. Структура документации

```text
docs/xr_logic/
├── README.md                     — вход, навигация, статус
├── PLAN.md                       — этот план + история выполнения
├── JOURNAL.md                    — пошаговый журнал исследования
├── 01_engine_runtime.md          — C++: объекты, биндеры, planner, callbacks, save/load
├── 02_xr_logic_core.md           — xr_logic: API, storage, activation, switching, pstor
├── 03_condlist.md                — язык условий и эффектов
├── 04_lifecycle.md               — точные последовательности вызовов по типам
├── 05_registry.md                — modules.script, stype, все регистрации
├── 06_schemes_stalker.md         — схемы сталкеров
├── 07_schemes_mobile.md          — схемы монстров
├── 08_schemes_item.md            — физические объекты, двери, машины
├── 09_schemes_restrictor_heli.md — рестрикторы и вертолёты
├── 10_ltx_corpus.md              — эмпирика по 1192 LTX
├── 11_validation.md              — rulebook валидатора
├── 12_interactive_lab.md         — ТЗ и архитектура стенда
├── 13_examples.md                — сквозные примеры с трассировкой
├── 14_glossary.md                — глоссарий
└── appendix/
    ├── scheme_matrix.md          — сводная таблица всех схем
    ├── event_matrix.md           — события схем и точки вызова
    ├── condlist_functions.md     — условия/эффекты
    └── source_map.md             — карта исходников
```

Порядок чтения для нового человека:

1. `README.md` → `01_engine_runtime.md` → `04_lifecycle.md`;
2. `02_xr_logic_core.md` → `03_condlist.md`;
3. `05_registry.md` → нужный раздел схем;
4. `11_validation.md` → `12_interactive_lab.md`;
5. `13_examples.md` для сквозных сценариев.

---

## 6. Методика исследования

### 6.1. Единица знания

Каждое утверждение оформляется как:

- **Факт** — подтверждён кодом, ссылка `путь:строка`.
- **Наблюдение** — подтверждено корпусом LTX/статистикой, указан запрос/скрипт.
- **Гипотеза** — требует проверки в игре; помечается `[HYPOTHESIS]`.
- **Ошибка** — воспроизводимое несоответствие; помечается `[BUG]` с условиями.

### 6.2. Карточка схемы

Для каждой схемы заполняется одинаковая карточка:

```markdown
### <scheme> (<file>.script)

- **Тип:** stype_stalker / mobile / item / heli / restrictor
- **Регистрация:** modules.script:<line>
- **Назначение:** одна фраза
- **Активация:** `[logic] active = <scheme>@state`
- **Обязательные поля:** ...
- **Опциональные поля:** ...
- **Условия перехода:** какие `on_*` реально обрабатываются
- **События:** `activate_scheme`, `reset_scheme`, `deactivate`, `update`, `hit_callback`, ...
- **Планировщик:** action/evaluator IDs, предусловия/эффекты
- **Сохранение:** что попадает в `pstor`/save
- **Пример:** минимальный LTX + ожидаемая трассировка
- **Ошибки:** типовые и найденные
- **Источники:** `file:line`, `file:line`
```

### 6.3. Инструменты исследования

- Python 3.10+.
- Декодирование CP1251 и разбор LTX с наследованием/`#include`.
- `luaparser` для AST Lua, где это возможно; регулярки — только для точечных паттернов.
- Собственный парсер condlist, повторяющий `xr_logic.parse_condlist` (включая quirks).
- Сканер `cfg_get_*` с разбором сбалансированных скобок.
- Сканер `load_scheme` и таблиц `xr_actions_id` / `xr_evaluators_id`.
- Корпусные запросы по 1192 LTX.
- Для стенда: локальный HTTP-сервер, без внешних CDN.

### 6.4. Проверка гипотез

Если поведение неочевидно:

1. найти все вызовы в скриптах;
2. найти C++-реализацию;
3. проверить на реальном LTX из корпуса;
4. сформулировать минимальный сценарий;
5. пометить `[HYPOTHESIS]`, пока пользователь не проверил в игре.

---

## 7. Модель данных будущего стенда

### 7.1. Сущности

```text
SchemeRegistry
  schemes: dict[str, SchemeSpec]
  stypes:  dict[str, str]

SchemeSpec
  scheme, file, stype, registered_at
  has_set_scheme, has_add_to_binder
  required_fields, optional_fields
  transition_keys
  events
  action_ids, evaluator_ids

LtxModel
  files, sections, includes
  section(name) -> Section
  resolve(name) -> Section  # с наследованием

LogicModel
  logic_section
  active_section
  states: dict[str, State]
  edges: list[Edge]

State
  name, scheme, section
  fields: dict[str, FieldValue]
  transitions: list[Transition]

Transition
  key (on_info/on_timer/...), value
  condlist: list[Clause]
  target_section
  effects

Diagnostic
  rule_id, severity, file, line, message, explanation, snippet, fix_hint
```

### 7.2. Правила валидации (черновик)

| ID | Severity | Что проверяется |
|---|---|---|
| XL001 | P0 | `load_scheme` ссылается на отсутствующий `.script` |
| XL002 | P0 | Дублирующийся `scheme` в `modules.script` |
| XL003 | P0 | `[logic] active` ссылается на отсутствующую секцию |
| XL004 | P0 | Секция активной схемы не соответствует зарегистрированному `scheme` |
| XL005 | P1 | В секции нет обязательного поля, которое читает `set_scheme` |
| XL006 | P1 | Неизвестный ключ в секции схемы (опечатка/мёртвое поле) |
| XL007 | P1 | Цель перехода `on_*` не существует |
| XL008 | P1 | В condlist неизвестная функция `=func` / `!func` |
| XL009 | P1 | Неверное число/тип параметров функции условия |
| XL010 | P1 | `~prob` вне диапазона 0..100 или не число |
| XL011 | P1 | Нет `else`-ветки в `active` (runtime abort) |
| XL012 | P1 | `never` без побочных эффектов — вероятная ошибка |
| XL013 | P2 | Недостижимое состояние |
| XL014 | P2 | Переход в самого себя с эффектами (повторное применение) |
| XL015 | P2 | Секция определена, но нигде не используется |
| XL016 | P2 | Поле объявлено в скрипте, но не встречается в корпусе |
| XL017 | P0 | `set_scheme`/`add_to_binder` отсутствует у схемы, которая должна их иметь |
| XL018 | P1 | Коллизия action/evaluator ID между схемами |
| XL019 | P1 | Событие схемы не реализовано, но его шлёт биндер |
| XL020 | P1 | `pstor_store` с несохраняемым типом |
| XL021 | P1 | `on_timer`/`on_game_timer` без числа |
| XL022 | P2 | Дублирующийся ключ в одной секции LTX |
| XL023 | P2 | Наследование секции затирает обязательное поле |
| XL024 | P1 | `active` содержит `nil` в смарт-террейне (запрещено `xr_gulag`) |

Список будет расширяться; каждое правило получает пример и ссылку на реализацию.

### 7.3. Симулятор

На первом этапе — детерминированный:

- вход: LTX + начальный набор infoportions + dist до актора + таймер;
- один шаг = один `update` выбранной схемы;
- выбирается первая подходящая ветка condlist;
- применяются `infop_set`;
- цель сравнивается с текущей секцией;
- при смене фиксируется `deactivate → activate → reset/initialize`;
- выводится трассировка.

Ограничения: без AI, без физики, без реального `math.random`; вероятностные ветки можно прогонять с seed и показывать все возможные исходы.

---

## 8. Интерактивный стенд

### 8.1. Режимы

1. **Проверить LTX-схему** — вставить файл/секции, выбрать схему, получить диагностику и граф.
2. **Проверить Lua-схему** — вставить модуль, проверить наличие `set_scheme`, `add_to_binder`, поля, события, ID.
3. **Симуляция перехода** — задать infoportions/дистанцию/таймер, нажать «шаг», увидеть, какая ветка сработала.
4. **Карта схем** — интерактивный граф состояний и переходов.
5. **Учебник** — пошаговые примеры из `13_examples.md`, кнопка «загрузить в редактор».

### 8.2. UX

- Слева: дерево схем/документов.
- Центр: редактор LTX и/или Lua с подсветкой.
- Справа: вкладки `Ошибки`, `Трассировка`, `Граф`, `Поля`, `Документация`.
- Снизу: «Что произойдёт» — пошаговый timeline.
- Кнопки: `Проверить`, `Симулировать шаг`, `Сбросить`, `Загрузить пример`.
- Всё локально, без отправки данных наружу.

### 8.3. Архитектура

```text
xr_logic_lab/
├── main.py                 — CLI + запуск сервера
├── server.py               — HTTP API
├── core/
│   ├── encoding.py         — CP1251/UTF-8
│   ├── ltx.py              — парсер LTX, include, inheritance
│   ├── lua_ast.py          — luaparser + fallback
│   ├── registry.py         — modules.script, stype
│   ├── scheme_model.py     — карточки схем
│   ├── condlist.py         — парсер и симулятор condlist
│   ├── validator.py        — правила XL*
│   ├── lifecycle.py        — модель вызовов
│   └── trace.py            — трассировка
├── ui/                     — HTML/CSS/JS без CDN
├── examples/               — учебные LTX/Lua
└── tests/                  — unittest
```

Зависимости: стандартная библиотека + `luaparser` (AST). `lupa` — опционально, только для «живого» Lua-сниппета; без неё стенд работает в режиме статического анализа.

### 8.4. API (черновик)

```text
GET  /api/health
GET  /api/registry
GET  /api/schemes
GET  /api/scheme/<id>
POST /api/validate/ltx      {text, scheme?}
POST /api/validate/lua      {text}
POST /api/simulate          {ltx, state, infos, dist, seed}
GET  /api/docs/<path>
```

### 8.5. Критерии готовности стенда

- Открывается по `http://127.0.0.1:<port>`.
- Работает без интернета и без игры.
- На реальном `mil_toad.ltx` не падает и показывает все состояния.
- На синтетических ошибках выдаёт ожидаемые rule ID.
- Трассировка совпадает с ручным разбором минимум на 10 сценариях.
- Никаких записей в `gamedata`.

---

## 9. Этапы

### Этап 0. Инвентаризация и каркас документации

- [x] Найти gamedata и engine sources.
- [x] Зафиксировать HEAD/хеши/кодировки.
- [x] Посчитать файлы, схемы, регистрации.
- [x] Создать `docs/xr_logic/`, `PLAN.md`, `README.md`, `JOURNAL.md`.
- [ ] Согласовать структуру с пользователем (по ходу).

**Выход:** каркас, первая статистика, план.

### Этап 1. Движок и рантайм

- [ ] `CGameObject::net_Spawn` / `reload` / `reinit` / `load` / `net_Spawn` binder.
- [ ] `CScriptBinder` и `CScriptBinderObject`.
- [ ] `CActionPlanner`, `CPropertyStorage`, `CPropertyEvaluator`, `CActionBase`.
- [ ] `ECallbackType` и `set_callback`.
- [ ] Автозагрузка namespace через `_G.__index`.
- [ ] Save/load: `net_Save`, `net_Load`, `set_save_marker`, `pstor`.
- [ ] Точки входа биндеров OLR.

**Выход:** `01_engine_runtime.md` + `appendix/source_map.md`.

### Этап 2. Ядро xr_logic

- [ ] Все публичные функции и их контракты.
- [ ] `configure_schemes`, `determine_section_to_activate`, `activate_by_section`.
- [ ] `disable_generic_schemes` / `enable_generic_schemes`.
- [ ] `reset_generic_schemes_on_scheme_switch`.
- [ ] `assign_storage_and_bind`, `issue_event`, `subscribe_action_for_events`.
- [ ] `try_switch_to_another_section`, `switch_to_section`, `is_active`.
- [ ] `parse_condlist`, `cfg_get_*`.
- [ ] `pstor_*`, `save_obj`/`load_obj`, `initialize_obj`.
- [ ] `gulag_activate`, `get_customdata_or_ini_file`, `xr_gulag.setup_gulag_and_logic_on_spawn`.

**Выход:** `02_xr_logic_core.md`, `04_lifecycle.md`.

### Этап 3. Condlist и функции

- [ ] Грамматика и реальный парсер (включая запятые/скобки/`%`).
- [ ] Семантика `+ - ~ = !`, `required`, `expected`, `params`.
- [ ] `pick_section_from_condlist`: порядок, random, побочные эффекты.
- [ ] `cfg_get_switch_conditions` и все `on_*`.
- [ ] Каталог `xr_conditions` и `xr_effects`.
- [ ] Ошибки и антипаттерны.

**Выход:** `03_condlist.md`, `appendix/condlist_functions.md`.

### Этап 4. Реестр и generic-схемы

- [ ] `modules.script`: все `load_scheme`, включая отсутствующие файлы.
- [ ] `load_scheme` и `_G.__index`.
- [ ] Generic: danger, combat, combat_ignore, use, hit, death, meet, actor_dialogs, wounded, help_wounded, abuse.
- [ ] OLR-схемы: xrs_ladder, xrs_trade, olr_ai_hideout, olr_ai_gather_items, olr_ai_corpse_detection, olr_ai_trade.
- [ ] Порядок enable/disable и текущий рефакторинг.

**Выход:** `05_registry.md`.

### Этап 5. Каталог схем

- [ ] stype_stalker: walker, remark, sleeper, kamp, camper, meet, patrol, rest, follower, heli_hunter, test, ...
- [ ] stype_mobile: mob_*.
- [ ] stype_item: ph_*, fx_sound.
- [ ] stype_restrictor: sr_*.
- [ ] stype_heli: heli_move.
- [ ] Для каждой — карточка по шаблону.

**Выход:** `06`–`09`, `appendix/scheme_matrix.md`.

### Этап 6. Корпус LTX

- [ ] Парсер всех 1192 файлов.
- [ ] `active` и использование схем.
- [ ] Частоты полей, состояния, переходы.
- [ ] Мёртвые/недостижимые секции.
- [ ] Ошибки целей и обязательных полей.
- [ ] Отчёт `10_ltx_corpus.md`.

### Этап 7. Rulebook и валидатор

- [ ] Реализовать XL001–XL024.
- [ ] Severity и объяснения.
- [ ] Golden-тесты.
- [ ] CLI `python -m xr_logic_lab validate ...`.
- [ ] `11_validation.md`.

### Этап 8. Ядро стенда

- [ ] Модель SchemeSpec/LtxModel/StateGraph.
- [ ] Симулятор condlist и переходов.
- [ ] Lifecycle-трейс.
- [ ] API.
- [ ] Тесты.

### Этап 9. UI

- [ ] Редакторы, диагностика, граф, таймлайн.
- [ ] Примеры.
- [ ] Локальный запуск.
- [ ] Скриншоты в `docs/assets/screenshots/` (если нужно).

### Этап 10. Передача

- [ ] `requirements-xr_logic_lab.txt`.
- [ ] README запуска.
- [ ] Инструкция «как добавить правило/схему».
- [ ] Финальная сверка с игрой (пользователь).

---

## 10. Риски и меры

| Риск | Последствие | Мера |
|---|---|---|
| Рабочее дерево меняется во время исследования | Устаревшие ссылки/выводы | Хеши в журнале, `Обновление` при изменении |
| CP1251 и Mojibake | Неверный текст/секции | Читать только с явным decode, проверять `enc.ps1 detect` |
| Динамические секции (`gulag_tasks`, `*`) | Ложные ошибки валидатора | Помечать как dynamic, не считать P0 |
| Схемы меняют storage в `set_scheme` | Сложно предсказать порядок | Моделировать явно, тесты на реальных схемах |
| Lua 5.1 / luaparser | Не всё парсится | Fallback на сбалансированный сканер, помечать `parse: partial` |
| Разные stype | Разный жизненный цикл | Отдельные модели/трейсы для каждого типа |
| Соблазн «починить» gamedata | Конфликт с работой пользователя | Строго read-only, только отчёты |
| Огромный объём | Незаконченная энциклопедия | Итерации, каждая глава самодостаточна, append-only |

---

## 11. Definition of Done

Проект считается готовым, когда:

1. Для каждой зарегистрированной схемы есть карточка с обязательными полями, событиями, примером и статусом использования.
2. Для каждого типа (stalker/mobile/item/restrictor/heli) есть точная последовательность вызовов от `net_spawn` до `update`/`net_destroy`.
3. Для каждой публичной функции `xr_logic` есть контракт и пример.
4. Все правила `XL*` реализованы и покрыты тестами.
5. Стенд открывается локально, проверяет LTX и Lua, строит граф и трассировку.
6. Есть `requirements*.txt` и инструкция запуска.
7. Пользователь может открыть энциклопедию, вставить свою логику и понять, что и в каком порядке произойдёт.

---

## 12. Ход выполнения

### 2026-11-28 — Этап 0 запущен

- Создан каркас `docs/xr_logic/`.
- Зафиксированы источники, хеши, кодировки.
- Начаты главы `01_engine_runtime.md`, `02_xr_logic_core.md`, `03_condlist.md`, `04_lifecycle.md`, `05_registry.md`.
- Начата инвентаризация схем и LTX-корпуса.

Дальнейшие записи — только добавлением ниже.

### 2026-11-28 — создан каркас энциклопедии

- Написаны `README.md`, `01`–`14`, `appendix/scheme_matrix.md`, `appendix/source_map.md`.
- Добавлен `tools/scan_corpus.py` — воспроизводимый инвентарь LTX/реестра.
- Зафиксированы первые находки: `gulag_activate` отсутствует, `sr_sleep` отключён, 84 регистрации/81 файл/3 missing, 31 используемая схема.
- Исправлены первичные числа 91/87/4 через `Обновление 1` в `05` и `10`.

### 2026-11-28 — следующий вертикальный срез

Планируется:

1. `xr_logic_lab/core/ltx.py` — парсер с include/наследованием.
2. `xr_logic_lab/core/registry.py` — 84 схемы и stype.
3. `xr_logic_lab/core/condlist.py` — парсер/симулятор.
4. `xr_logic_lab/core/validator.py` — XL001–XL034 (первые 12 правил).
5. CLI `python -m xr_logic_lab validate --ltx <file>`.
6. Тесты на реальных файлах.

Критерий: на `mil_toad.ltx` и `swa_stalker_bullfrog.ltx` нет P0, на синтетических ошибках — ожидаемые rule ID.

### 2026-11-28 — вертикальный срез готов

- `xr_logic_lab` с `registry` и `validate`.
- 13 тестов.
- Прогон по корпусу: 45 диагностик, 0 P0.
- Найдены 41 файл с игнорируемыми `combat_ignore_*` в `[logic]` и 3 файла с `on_info2` без `on_info`.

Уточнение: 41 — диагностики XL009, уникальных файлов — 21. 3 диагностики XL018 — в 3 файлах.

### 2026-11-28 — окончательный реестр

- Активных схем — 80, все файлы существуют.
- 4 закомментированные регистрации: `reactions`, `ph_camera`, `heli_attack`, `sr_blow_hide`.
- `appendix/scheme_matrix.md` перегенерирован на 80 схем.
- `scan_corpus.py` и `xr_logic_lab/core/registry.py` больше не считают комментарии.

Следующее: simulator + UI, затем дополнительные правила.

### 2026-11-28 — simulator + summary + XL010/XL021

- `simulate`: infos/signals/timers/dist/zones/`~N`/effects.
- `summary`: rule/severity/file.
- 27 тестов.
- 49 диагностик: XL009 42, XL018 3, XL010 4.
- Следующее: web UI, XL025–XL027.

### 2026-11-28 — web UI

- `serve` + `ui/`: редактор, диагностика, трассировка, схемы.
- API `/api/health`, `/api/registry`, `/api/validate`, `/api/simulate`.
- Проверено через HTTP: health, registry, XL013, walker→walker2.
- Следующее: Lua-редактор, граф, XL025–XL027.

### 2026-11-28 — граф LTX, фокус на config/scripts

- `graph` CLI/API/UI, XL035.
- 30 тестов; 56 диагностик.
- Lua-проверка — вспомогательная.
- `scripts_audit` в ядро не импортируем; только возможная внешняя вкладка.
- Следующее: SVG-граф, форматы meet/wounded, XL025–XL027.

### 2026-11-28 — форматы LTX-схем

- XL040–XL054: meet/wounded, sr_timer, sr_teleport, mob_camp, camper, ph_*, sr_sound, sr_psy_antenna.
- 40 тестов; 57 диагностик.
- Исправлен XL041: пороги должны быть убывающими (far→near).
- Следующее: SVG-граф и XL025–XL027.

### 2026-11-28 — открытие реальных LTX

- `/api/files`, `/api/file`, селектор в UI.
- 1192 LTX доступны для проверки/графа/симуляции.
- Следующее: клик по узлу графа, XL025–XL027.

### 2026-11-28 — примеры и danger-проверки

- `examples` CLI/API/UI.
- XL017, XL055, XL056.
- 43 теста; 64 диагностики.
- Следующее: XL025–XL027, финальный отчёт.

### 2026-11-28 — все схемы, include/cfg, типы

- `15_scheme_reference.md` (80 схем) + генератор.
- `#include`/`cfg` разворот.
- XL057/XL058.
- 47 тестов.
- Следующее: XL025–XL027, AI-пути, финальный отчёт.

### 2026-11-28 — финальный проход

- `15_scheme_reference.md` (80 схем) + генератор.
- `#include`/`cfg` разворот.
- XL057/XL058/XL059.
- `examples`, `diff`, `external`, `run_xr_logic_lab.cmd`, `check_xr_logic_lab.cmd`.
- UI: файлы, примеры, SVG-граф с кликом, экспорт.
- 48 тестов; 64 диагностики.
- Итог: `REPORT.md`.
- Осталось: смысловые deep-dive, AI-пути, spawn, визуальный редактор, XL026/XL027.

### 2026-11-28 — дерево + авто-анализ

- UI: дерево config/scripts, авто analyze, описание, SVG, экспорт.
- API: /api/tree, /api/analyze, /api/scheme/<name>.
- `ROADMAP.md` с планами.
- Следующее: deep cards, golden-тесты, AI-пути.

### 2026-11-28 — подсветка/мануал/трассировка

- LTX overlay-подсветка + подсветка ошибок; переход к строке из диагностики/графа.
- Manual-mode для каталога (Markdown/Pygments), `/api/manual`, `/api/docs`.
- XL_CODES.md и TRACE.md.
- Контролы симуляции в панели трассировки; экспорт удалён.
- 48 тестов, 64 диагностики.


### 2026-11-28 — AI-пути / spawn / редактор / аудит

- all.spawn chunk 3 → 1679 путей; XL059 теперь на реальных данных.
- spawn custom data → вкладка Spawn и CLI `spawn` (1658 объектов).
- визуальный редактор состояний + diff (без записи в gamedata).
- XL026/XL027, XL061/XL062, `danger ignore_types`.
- внешний аудит `scripts_audit` в UI.
- deep cards для всех 80 схем.
- 63 теста; корпус 90 диагностик (67 P1, 23 P2).


### 2026-11-28 — UX и gamedata

- выбор gamedata в UI и относительные пути;
- постоянная вкладка ошибок, file new/load/save;
- 204 field hints, symbol hover (functions/infoportions);
- graph pan/zoom, section selection;
- spawn cfg preview, OLR custom badges, corrected trade/follower cards;
- UI audit removed; 73 tests.


### 2026-11-29 — навигация и русский UI

- line numbers, active section overlay, graph node hover/active;
- detail expand, cfg click, spawn cfg diagnostics;
- Russian diagnostics + full XL rulebook (58);
- symbol modal actions; save preserves tree/scroll; 73 tests.


### 2026-11-29 — GULAG LTX research

- `logic@job` ≠ `[logic]`; нужен synthetic root per job.
- static/dynamic LTX; 319 sections / 138 jobs / 10 schemes.
- path prefix `<gname>_`, `center_point` + `_task`, short suffix.
- helper section taxonomy; test/template jobs.
- full doc: `GULAG_LTX.md`; implementation not started.


### 2026-11-29 — GULAG first slice

- `core/gulag.py`: static jobs, source/line, synthetic `[logic]`.
- `gulag` CLI and UI tab Gulag.
- job-scoped graph/validation, short gulag paths, `center_point`.
- 138 jobs / 117 referenced / 8 P2 / 73 tests.
- Next: dynamic LTX, helper-target IDs, golden gulag cases.
