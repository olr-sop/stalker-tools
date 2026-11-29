# 12. Интерактивный стенд: ТЗ и архитектура

**Версия 1.0 — 2026-11-28.**
**Статус:** спецификация; реализация — следующий этап.
**Рабочее имя:** `xr_logic_lab`.

---

## 1. Задача

Дать скриптеру/конфигуратору локальный инструмент, в который можно:

1. вставить LTX-схему (или выбрать файл из `config/scripts`);
2. вставить Lua-модуль схемы (или выбрать из `gamedata/scripts`);
3. увидеть:
   - синтаксические и семантические ошибки;
   - обязательные/опциональные поля;
   - граф состояний и переходов;
   - какой action/evaluator создаётся;
   - в каком порядке будут вызваны `set_scheme`, `add_to_binder`, `activate_scheme`, `update`, `deactivate`;
   - что произойдёт при заданных infoportions/дистанции/таймере.

Инструмент **не запускает игру** и **не пишет в gamedata**. Это статический анализатор + детерминированный симулятор + учебник.

---

## 2. Пользовательские сценарии

### 2.1. «Проверить новую схему»

1. Пользователь открывает `LTX`-редактор.
2. Вставляет:

   ```ini
   [logic]
   active = walker

   [walker]
   path_walk = test_walk
   on_info = {+foo} walker2
   ```

3. Нажимает «Проверить».
4. Стенд показывает:
   - `walker` — зарегистрирована, `set_scheme`/`add_to_binder` есть;
   - `path_walk` — обязательное, задано;
   - `on_info` — цель `walker2` не найдена (P1);
   - `walker2` — нет секции;
   - трассировка: `activate walker` → `update` → `on_info` → `switch_to_section` → abort.

### 2.2. «Почему не работает on_timer»

1. Пользователь вставляет секцию с `on_timer = 5000|...`.
2. Стенд проверяет:
   - первый параметр — число;
   - `on_timer` не пропущен по номеру;
   - таймер считается от `activation_time`, а не от загрузки;
   - для restrictor `update` приходит раз в ~200 мс.
3. Показывает предупреждение о granularity.

### 2.3. «Смоделировать переход»

1. Задать infoportions: `foo`.
2. Задать дистанцию: 10.
3. Нажать «Шаг».
4. Увидеть:
   - какая ветка condlist сработала;
   - какие infoports добавлены/убраны;
   - какая секция стала активной;
   - какое событие ушло (`deactivate`/`activate_scheme`/`reset_scheme`).

### 2.4. «Сравнить с реальным корпусом»

1. Выбрать `mil_toad.ltx`.
2. Увидеть граф 65 состояний, все переходы, ошибки.
3. Переключиться на «Поля» — какие поля реально используются.

---

## 3. UX

### 3.1. Layout

```text
┌────────────────────────────────────────────────────────────────────┐
│ XR Logic Lab        [Проверить] [Шаг] [Сброс] [Пример ▾]  статус  │
├──────────────┬───────────────────────────────┬─────────────────────┤
│ Дерево       │ Редактор                      │ Вкладки             │
│ - схемы      │ ┌───────────────────────────┐ │ [Ошибки]            │
│ - файлы      │ │ LTX / Lua                 │ │ [Трассировка]       │
│ - примеры    │ │                           │ │ [Граф]              │
│              │ │                           │ │ [Поля]              │
│              │ └───────────────────────────┘ │ [Документация]      │
├──────────────┴───────────────────────────────┴─────────────────────┤
│ Что произойдёт: timeline                                            │
└────────────────────────────────────────────────────────────────────┘
```

### 3.2. Вкладки

- **Ошибки** — список диагностик с severity, rule ID, строкой, объяснением, snippet, fix hint.
- **Трассировка** — пошаговый timeline: `activate`, `set_scheme`, `add_to_binder`, `planner.initialize`, `execute`, `condlist`, `switch`, `deactivate`.
- **Граф** — состояния и переходы; красные рёбра — битые цели; пунктир — вероятностные.
- **Поля** — таблица «поле / обязательное / где прочитано / пример / статус».
- **Документация** — встроенная глава по схеме/движку.

### 3.3. Редакторы

- LTX: подсветка секций/ключей, сворачивание, номера строк.
- Lua: подсветка Lua 5.1, номера строк, поиск.
- Без CDN: CodeMirror/Monaco можно положить локально, но проще собственный `<textarea>` + подсветка через `<pre>`; для v1 достаточно textarea + line numbers.
- Кнопка «Загрузить из gamedata» (read-only) и «Загрузить пример».

### 3.4. Доступность

- Работает в браузере по `127.0.0.1`.
- Тёмная тема по умолчанию (как остальные инструменты).
- Горячие клавиши: `Ctrl+Enter` — проверить, `F8` — шаг.

---

## 4. Архитектура

```text
xr_logic_lab/
├── main.py                 — CLI: serve, validate, corpus, export
├── server.py               — HTTP API (stdlib http.server)
├── settings.json           — путь к gamedata (как у других инструментов)
├── core/
│   ├── encoding.py         — cp1251/utf-8 detect/read
│   ├── ltx.py              — парсер LTX (секции, include, inheritance)
│   ├── lua_ast.py          — luaparser + fallback scanner
│   ├── registry.py         — modules.script, stype, SchemeRegistry
│   ├── scheme_model.py     — SchemeSpec, поля, события, ID
│   ├── condlist.py         — парсер/симулятор condlist
│   ├── logic_model.py      — LogicModel, State, Edge
│   ├── validator.py        — правила XL*
│   ├── lifecycle.py        — модель вызовов по stype
│   ├── trace.py            — timeline
│   ├── corpus.py           — обход config/scripts
│   └── docs.py             — поиск/чтение глав
├── ui/
│   ├── index.html
│   ├── app.js
│   ├── style.css
│   └── vendor/             — локальные библиотеки, если нужны
├── examples/
│   ├── walker_min.ltx
│   ├── walker_broken.ltx
│   ├── door.ltx
│   ├── timer.ltx
│   └── mob_trader.ltx
└── tests/
    ├── test_ltx.py
    ├── test_condlist.py
    ├── test_registry.py
    ├── test_validator.py
    └── test_simulator.py
```

### 4.1. Поток данных

```text
gamedata (read-only)
  -> encoding
  -> ltx/parser + lua_ast
  -> registry/scheme_model
  -> logic_model
  -> validator -> diagnostics
  -> simulator -> trace
  -> API -> UI
```

### 4.2. Зависимости

- Python 3.10+.
- Стандартная библиотека: `http.server`, `json`, `dataclasses`, `unittest`.
- `luaparser` — для AST Lua; если не установлен, fallback на сбалансированный сканер и `parse: partial`.
- `lupa` — опционально, для «живого» выполнения Lua-сниппета; не обязателен.
- `Pillow` не нужен.

Файл зависимостей: `requirements-xr_logic_lab.txt`:

```text
luaparser>=4.0
# optional:
# lupa>=2.0
```

---

## 5. Модель данных

### 5.1. `SchemeSpec`

```python
@dataclass
class SchemeSpec:
    scheme: str
    file: str
    stype: str
    registered_at: int | None
    has_set_scheme: bool
    has_add_to_binder: bool
    required_fields: dict[str, FieldSpec]
    optional_fields: dict[str, FieldSpec]
    transition_fields: list[str]
    events: set[str]
    action_ids: set[str]
    evaluator_ids: set[str]
    parse_status: str  # ok / partial / failed
```

### 5.2. `FieldSpec`

```python
@dataclass
class FieldSpec:
    name: str
    kind: str          # string / number / bool / condlist / any
    mandatory: bool
    source_line: int
    read_by: str       # set_scheme / reset_scheme / generic
```

### 5.3. `LogicModel`

```python
@dataclass
class LogicModel:
    file: str
    ini: LtxModel
    logic_section: Section | None
    active: Clause | None
    states: dict[str, State]
    diagnostics: list[Diagnostic]
```

### 5.4. `State`

```python
@dataclass
class State:
    name: str
    scheme: str
    fields: dict[str, str]
    transitions: list[Transition]
    line: int
```

### 5.5. `Transition`

```python
@dataclass
class Transition:
    key: str            # on_info / on_timer / ...
    raw: str
    clauses: list[Clause]
    line: int
```

### 5.6. `Diagnostic`

См. `11_validation.md`, раздел 8.2.

---

## 6. Анализ Lua

### 6.1. Что нужно извлечь

1. `function set_scheme(npc, ini, scheme, section, gulag_name)`.
2. `function add_to_binder(npc, ini, scheme, section, storage)`.
3. Вызовы `utils.cfg_get_string/bool/number/float`, `xr_logic.cfg_get_*`.
4. `xr_logic.subscribe_action_for_events`.
5. `class "..."` и методы `initialize/execute/finalize/activate_scheme/reset_scheme/deactivate/update/...`.
6. `manager:add_action(id, ...)`, `manager:add_evaluator(id, ...)`.
7. `xr_actions_id.*`, `xr_evaluators_id.*`.
8. `issue_event`/`xr_logic.issue_event` (кто шлёт).
9. `pstor_store/retrieve`.
10. `set_callback`.

### 6.2. Как

- `luaparser` — для функций/границ/аргументов.
- Fallback: сбалансированный сканер вызовов (как в исследовании) + regex для полей.
- Если файл не парсится (`mob_alife_control.script` — известная синтаксическая ошибка), `parse_status = failed`, но поля всё равно извлечь сканером.

### 6.3. Ограничения

- Динамические имена (`_G[name]`, `loadstring`) не видны.
- Арность функций может быть неявной (`...`).
- Метатаблицы/наследование Lua-классов не моделируются полностью.

---

## 7. Симулятор

### 7.1. Состояние

```python
@dataclass
class SimState:
    active_section: str | None
    infos: set[str]
    dist_to_actor: float
    see_actor: bool
    game_time_sec: int
    activation_time_sec: int
    signals: set[str]
    rng_seed: int
```

### 7.2. Шаг

```text
1. Если active_section == nil -> стоп.
2. Взять State для active_section.
3. Для каждого on_* в порядке полей:
   - проверить условие (см. 03);
   - если сработало -> выбрать ветку condlist;
   - применить infop_set к infos;
   - если target != active_section -> switch.
4. Если switch:
   - deactivate old;
   - activate new (set_scheme/add_to_binder/activate_scheme).
5. Записать шаг в trace.
```

### 7.3. Вероятности

- `~N` — с seed; для UI показывать «N%».
- Режим «все исходы» — построить дерево до глубины K, агрегировать.

### 7.4. Таймеры

- `on_timer`: `elapsed = now - activation_time`.
- `on_game_timer`: `elapsed_game = game_time - activation_game_time`.
- Для restrictor учитывать «раз в ~200 мс» как предупреждение, не как точную модель.

### 7.5. Что не моделируется

- AI-решения (planner выбирает action по весам).
- Физика/движение.
- Реальные `xr_conditions`, зависящие от мира (видимость, зоны, группы).
- Сейв/загрузка как процесс (только проверка симметрии полей).

---

## 8. API

```text
GET  /api/health
GET  /api/registry                 -> схемы, типы, файлы
GET  /api/schemes                  -> список SchemeSpec
GET  /api/scheme/<id>              -> карточка
GET  /api/corpus                   -> статистика
GET  /api/docs/<path>              -> markdown/HTML

POST /api/validate/ltx
  { "text": "...", "scheme": "walker", "filename": "..." }
  -> { diagnostics: [...], model: {...} }

POST /api/validate/lua
  { "text": "...", "filename": "..." }
  -> { diagnostics: [...], spec: {...} }

POST /api/simulate
  { "text": "...", "state": {...}, "steps": 10 }
  -> { trace: [...], final_state: {...} }

POST /api/explain
  { "rule": "XL019", "context": {...} }
  -> { explanation, source, example }
```

Все ответы — JSON; ошибки — `{error, detail}` с HTTP 400/500.

---

## 9. Безопасность и ограничения

- Только `127.0.0.1`.
- Нет выполнения произвольного Lua на сервере (если не включён `lupa` явно).
- Нет записи в `gamedata`.
- Нет сетевых запросов из UI.
- Путь к gamedata — из `settings.json`, как у остальных инструментов.
- Файлы читаются как байты + decode; UTF-8 вывод.

---

## 10. Тесты

### 10.1. Юнит-тесты

- `test_ltx`: секции, наследование, include, CP1251, duplicate.
- `test_condlist`: все знаки, параметры, запятые, жадные блоки, `never`.
- `test_registry`: 91 регистрация, 4 missing, stype.
- `test_validator`: каждый XL* на минимальном примере (плохо/хорошо).
- `test_simulator`: переход по `+info`, `-info`, `~`, `on_timer`, смена схемы.

### 10.2. Golden-тесты

- `mil_toad.ltx` — 65 состояний, нет падений.
- `swa_stalker_bullfrog.ltx` — walker + danger + meet.
- `ros_code_door_1.ltx` — ph_door.
- `yan_scientist_professor.ltx` — walker + combat_ignore.
- Синтетические: active без else, on_info2 без on_info, target missing.

### 10.3. Регрессии

- При изменении `modules.script`/`xr_logic.script` — перегенерировать registry и прогнать тесты.
- При изменении корпуса — обновить статистику, но не ломать golden.

---

## 11. Этапы реализации

| Этап | Что | Результат |
|---|---|---|
| L0 | `encoding.py`, `ltx.py`, `registry.py` | чтение gamedata, реестр |
| L1 | `condlist.py` | парсер/симулятор |
| L2 | `scheme_model.py` | карточки схем |
| L3 | `logic_model.py`, `validator.py` | диагностика |
| L4 | `lifecycle.py`, `trace.py` | таймлайн |
| L5 | `server.py`, `ui/` | web UI |
| L6 | `examples/`, `tests/` | обучение/регрессии |
| L7 | `README`, `requirements` | передача |

---

## 12. Критерии приёмки

1. `python xr_logic_lab/main.py --help` работает.
2. `python xr_logic_lab/main.py serve` открывает UI на `127.0.0.1`.
3. `validate ltx` на `mil_toad.ltx` возвращает 0 P0 и осмысленные P1/P2.
4. `validate lua` на `xr_walker.script` находит `set_scheme`, `add_to_binder`, поля, ID.
5. `simulate` на примере `walker` показывает переход по `+info`.
6. Все тесты проходят.
7. Никаких записей в `gamedata`.

---

## 13. Связь с существующими инструментами

- `OLR/tools/scripts_audit` — остаётся аудитом скриптов; `xr_logic_lab` не дублирует, а добавляет семантику схем.
- `stalker_tools/shared` — можно переиспользовать `paths.py`, `settings.py`, `style.py`.
- `graph_viewer` — можно переиспользовать подход к локальному HTTP-серверу и web-UI.
- `trade_editor` — можно переиспользовать парсер LTX/condlist, но с осторожностью: там свои quirks.

---

## 14. Открытые вопросы

- Нужен ли Monaco/CodeMirror или достаточно textarea + line numbers?
- Нужен ли `lupa` для живого выполнения, или статики достаточно?
- Как показывать planner (граф action/evaluator) — отдельная вкладка или часть «Граф»?
- Нужен ли импорт `scripts_audit/data/*.json`?
- Как хранить пользовательские примеры — в `examples/` или localStorage?

---

## Обновление 1 — 2026-11-28 — актуальные числа реестра

В разделе 10.1 указано «91 регистрация, 4 missing». Это исторические числа; правильные для текущего `modules.script`:

- **80** активных регистраций;
- **79** уникальных файлов;
- **0** missing среди активных;
- **4** закомментированные: `reactions` (файл есть), `ph_camera`, `heli_attack`, `sr_blow_hide` (файлов нет).

Тест `test_registry` должен проверять 80 схем, отсутствие missing и отсутствие `reactions` в реестре.

---

## Обновление 2 — 2026-11-28 — UI и симулятор реализованы

Раздел 1 (ТЗ) частично закрыт:

- `serve` — локальный HTTP-сервер;
- `ui/` — LTX-редактор, диагностика, трассировка, список схем;
- `simulate` — детерминированный симулятор;
- `summary` — сводка.

Ещё не сделано:

- Lua-редактор и анализ AST;
- граф состояний (визуальный);
- импорт `scripts_audit`;
- сохранение пользовательских примеров на сервере.

UI не пишет в gamedata и слушает только `127.0.0.1`.

---

## Обновление 3 — 2026-11-28 — фокус на config/scripts и `scripts_audit`

### 3.1. Главный объект — LTX-схемы, не Lua

Уточнение: интерактивный стенд должен проверять и эмулировать **`gamedata/config/scripts/**/*.ltx`** — секции состояний, `active`, `on_*`, `%...%`, переходы. Lua-скрипты схем нужны как источник метаданных (поля, события, action/evaluator), но не как основной редактор.

Поэтому приоритеты:

1. LTX-редактор и диагностика (есть).
2. Симулятор переходов (есть).
3. Граф состояний (есть, текстовый; визуальный SVG — следующий шаг).
4. Проверка всех полей/форматов схем (`meet`, `wounded`, `sr_timer`, `ph_*`).
5. Lua-проверка — вспомогательная, не развивается как основной сценарий.

### 3.2. Нужен ли импорт `scripts_audit`?

Короткий ответ: **нет, не как зависимость ядра.** Причины:

- `scripts_audit` — отдельный аудит Lua-скриптов; его `audit_ltx.py` проверяет только `active` и `module.func` в хендлерах. Наш валидатор уже делает это и глубже.
- Форматы данных разные: `scripts_audit` заточен под отчёты `docs/internal/scripts`, у нас — модель `LtxModel`/`Graph`.
- Импорт притащит ложные срабатывания и привязку к пути `OLR/tools/scripts_audit`.
- Его `inventory.json` полезен для метаданных функций, но у нас уже есть AST/сканер.

Что можно сделать позже, если понадобится:

- адаптер `--external-findings scripts_audit/data/ltx_audit.json`, который показывает находки в отдельной вкладке «Внешний аудит», не влияя на P0/P1;
- использовать `findings.json` для регрессионного сравнения, а не для core-правил.

Пока это не стоит затрат: лучше вложить время в LTX-модель, граф и проверку форматов `meet`/`wounded`.

### 3.3. Что уже добавлено

- `graph` CLI и `/api/graph`;
- вкладка «Граф» в UI (узлы, рёбра, missing, unreachable);
- XL035 — недостижимое состояние (P2, с оговоркой про Lua/cfg);
- `lua` CLI/API — вспомогательная проверка модуля, не основной сценарий.

---

## Обновление 4 — 2026-11-28 — SVG-граф и форматы схем

- Вкладка «Граф» теперь рисует SVG: слои по BFS от `[logic]`, цветовые классы `logic/reachable/unreachable/missing`, подписи рёбер.
- Добавлены схемные проверки XL040–XL054 для `meet`/`wounded`, `sr_timer`, `sr_teleport`, `mob_camp`, `camper`, `ph_*`, `sr_sound`, `sr_psy_antenna`.
- 40 тестов; 57 диагностик.
- `scripts_audit` остаётся отдельным инструментом; импорт в ядро не делаем.

---

## Обновление 5 — 2026-11-28 — реальные файлы в UI

- `GET /api/files` — список 1192 LTX.
- `GET /api/file?path=...` — read-only чтение, CP1251→UTF-8.
- UI: селектор файла; открытая схема сразу доступна для проверки, графа и симуляции.
- Проверено на `levels/military/mil_toad.ltx`.


---

## Обновление 6 — 2026-11-29 — Интерактивный граф

- Карточка графа раскрывается на всё окно кнопкой **Развернуть**, закрывается **Свернуть** или `Esc`.
- Колесо мыши и кнопки `−` / `+` меняют масштаб; **По размеру** вписывает все узлы, **Сброс** возвращает исходный вид.
- Фон можно перетаскивать, узлы — двигать мышью; позиции сохраняются при повторной отрисовке.
- `danger_condition`, `wounded` и другие helper-секции без исходящих рёбер размещаются справа от всех ссылающихся состояний.
- Клик по узлу подсвечивает связанные рёбра; в деталях видны входящие источники и поля.

![Интерактивный граф](../assets/screenshots/xr_logic_lab_graph.jpg)


---

## Обновление 7 — 2026-11-29 — Перетаскивание узлов

- Узел можно поднимать выше исходного `viewBox` — он не исчезает.
- SVG имеет `overflow: visible`; видимая граница — только карточка графа.
- Кнопка **По размеру** учитывает ручные смещения узлов.


---

## Обновление 8 — 2026-11-29 — вложенные схемы

- В списке **Схемы** появился пункт **Вложенные схемы** — открывает
  [16_nested_schemes.md](16_nested_schemes.md).
- Карточки `danger`, `meet`, `wounded`, `combat_ignore`, `death`, `combat`,
  `use`, `hit`, `actor_dialogs`, `mob_*`, `ph_on_hit` получили блок
  **Подробно**.
- `stype_mobile` отображается как **мутанты**.
- 77 тестов.


---

## Обновление 9 — 2026-11-29 — туториалы и сверка

- В списке **Схемы** появился пункт **Туториалы и сверка** — открывает
  [17_tutorial_crosscheck.md](17_tutorial_crosscheck.md).
- Карточки `walker`, `camper`, `remark`, `mob_*`, `sr_sound`, `sr_timer`,
  `sr_teleport`, `ph_door`, `ph_gate` получили подробные блоки.
- Сканер реестра учитывает прямые `ini:r_string`/`ini:line_exist`.
- 82 теста.


---

## Обновление 10 — 2026-11-29 — все карточки

- `details` есть у всех 80 схем.
- Добавлены блоки для stalker-движения, OLR-сервисов, `mob_*`, `ph_*`,
  `fx_sound`, `heli_move`, `sr_*`.
- 82 теста.


---

## Обновление 11 — 2026-11-29 — картинки документации

- Добавлены маршруты `/assets/` и `/docs/assets/` для `docs/assets`.
- Изображения в документации и карточках снова отображаются.
- 82 теста.


---

## Обновление 12 — 2026-11-29 — tutorial-style карточки

- Все 80 схем имеют подробный текст: назначение, механика, поля, пример,
  ограничения.
- Блок **Подробно** показывается сразу после шапки.
- 82 теста.


---

## Обновление 13 — 2026-11-29 — управляемая трассировка

- В панели **Трассировка** кнопки **Начать** и **Сбросить**.
- Симуляция запускается вручную; изменение параметров сбрасывает результат.
- Понятные подписи, группировка `no-match`, секции и эффекты.
- 82 теста.
