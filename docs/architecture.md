# Архитектура и разработка

Репозиторий — это набор независимых инструментов, которые делят общий пакет
`shared/`. У каждого инструмента своя точка входа, свой `settings.json` и
свои тесты; общего установщика или пакета нет.

```text
stalker_tools/
├── shared/            — общие пути, настройки, иконки, Tk-стиль
├── death_manager_lab/ — лут NPC: парсеры, модель, Tk-GUI, CLI
├── trade_editor/      — торговля: парсер LTX, модель цен, Tk-GUI, CLI
├── graph_viewer/      — графы: парсеры, HTTP-сервер, web-UI
└── docs/              — установка, туториалы, эта страница
```

## 1. Поток данных

```mermaid
flowchart LR
    G[(gamedata)] --> DM[death_manager_lab]
    G --> TE[trade_editor]
    G --> GV[graph_viewer]
    S[shared] --> DM
    S --> TE
    S --> GV
    DM --> DMUI[Tkinter GUI / CLI]
    TE --> TEUI[Tkinter GUI / CLI]
    GV --> SRV[HTTP server]
    SRV --> WEB[Browser UI]
```

Все три инструмента читают **локальную копию** `gamedata`. Никаких сетевых
запросов, кроме `graph_viewer`, который слушает только `127.0.0.1`.

### death_manager lab

```mermaid
flowchart LR
    CFG[config/misc/death_*.ltx] --> INI[xray_ini]
    SYS[config/system.ltx] --> DB[item_db]
    INI --> DC[death_config]
    DB --> DC
    SCR[scripts/olr_newnpc_eqp.script] --> LUA[lua_tables]
    LUA --> EQP[equipment]
    XML[config/gameplay/*.xml] --> PROF[profiles]
    DB --> PROF
    DC --> MODEL[death_model]
    EQP --> MODEL
    PROF --> MODEL
    MODEL --> SIM[simulate]
    MODEL --> UI[ui/app.py]
    SIM --> UI
    DC --> PATCH[patch_writer]
    PATCH --> LTX[*.ltx + backups]
```

- `core/xray_ini.py` — чтение `CInifile`-подобных файлов: CP1251/UTF-8,
  `#include`, наследование `[child]:parent`.
- `core/death_config.py` — собирает `death_generic.ltx` и include-файлы в
  модель `DeathConfig`.
- `core/item_db.py` — база предметных секций из `system.ltx` и include-ов.
- `core/profiles.py` — `npc_profile.xml`, `character_desc_*.xml`, supplies.
- `core/equipment.py` + `core/lua_tables.py` — таблицы оружия из
  `olr_newnpc_eqp.script`.
- `core/death_model.py` — точная модель `death_manager.script`.
- `core/simulate.py` — Monte-Carlo.
- `core/lint.py` — статические проверки.
- `core/patch_writer.py` — безопасная запись `.ltx` с бэкапом и diff.
- `core/icons.py` — нарезка атласа по `inv_grid_*`.
- `core/text_db.py` — русские строки из `config/text/rus/*.xml`.

### trade editor

```mermaid
flowchart LR
    LTX[trade_*.ltx] --> DOC[LtxDocument]
    SYS[system.ltx] --> DB[GamedataDatabase]
    DOC --> PRESET[TradePreset]
    DB --> PRESET
    PRESET --> UI[ui/app.py]
    DB --> UI
    PRESET --> CHECK[--check / validate]
```

- `core/trade_core.py` — почти весь бэкенд:
  - `LtxDocument` — round-trip LTX с сохранением CP1251 и CRLF;
  - `TradePreset` — секции, condlist, поставки, валидация;
  - `GamedataDatabase` — предметы, тексты, `cost`, `can_trade`, `quest_item`;
  - `parse_factor_value` / `condlist` — разбор факторов и условий;
  - `compute_price` — формула `trade2.cpp::GetItemPrice`;
  - `find_comma_fixes` — поиск однозначных десятичных запятых.
- `core/paths.py` — `GamePaths`, пути к `config`, `scripts`, `docs`, иконкам.
- `ui/app.py` — витрина, таблицы, калькулятор, аудит, экспорт.
- `tests/test_trade_core.py` — формула, парсеры, round-trip, запятые.

### graph viewer

```mermaid
flowchart LR
    GG[game.graph] --> GP[game_graph]
    AI[level.ai / level.gct] --> GP
    SP[all.spawn / olr.spawn / level.spawn] --> AS[all_spawn / smart_terrain]
    MAP[game_maps_single.ltx] --> GM[game_maps]
    TEX[textures/*.dds] --> DDS[dds / texture_cache]
    GP --> STATE[server.ViewerState]
    AS --> STATE
    GM --> STATE
    DDS --> STATE
    STATE --> HTTP[server.py]
    HTTP --> WEB[web/app.js]
```

- `core/game_graph.py` — `game.graph`, `level.ai`, `level.gct`, имена
  граф-поинтов из `level.spawn`.
- `core/all_spawn.py` — глобальные `all.spawn` / `olr.spawn`, chunk 4.
- `core/smart_terrain.py` — ST, респавнеры и их `config/...ltx`.
- `core/simulation.py` — sim_board CS/CoP.
- `core/game_maps.py` — `game_maps_single.ltx`, `bound_rect`/`global_rect`.
- `core/presets.py` — `terrain`-маски из `config/creatures/*.ltx`.
- `core/spawn_categories.py` — `spawn_categories.json`.
- `core/dds.py` + `core/texture_cache.py` — DDS → PNG и SHA-256-кэш.
- `server.py` — `ThreadingHTTPServer`, JSON-API и раздача `web/`.
- `web/app.js` — Canvas-рендер, слои, инспектор, симуляция.

## 2. Общий пакет `shared/`

| Модуль | Назначение |
|---|---|
| `paths.py` | `find_workspace`, `is_valid_gamedata`, `coerce_gamedata`, путь к атласу |
| `settings.py` | чтение/запись `settings.json`, реэкспорт проверок gamedata |
| `icons.py` | конвертация DDS/PNG → PNG |
| `style.py` | общий Tk-стиль (`clam`, Segoe UI), палитра карточек, DPI-awareness |

Инструменты добавляют корень `stalker_tools` в `sys.path` и импортируют:

```python
from shared.paths import ICONS_PNG, find_workspace
from shared.settings import load_settings, coerce_gamedata
from shared.icons import convert_icon_atlas
from shared.style import apply_style, apply_tool_style, dpi_aware
```

Специфичный код остаётся в `core/` и `ui/` конкретного инструмента.

## 3. Тесты

| Набор | Что проверяет | Нужна gamedata |
|---|---|---|
| `trade_editor/tests/test_trade_core.py` | формула цены, факторы, condlist, LTX round-trip, запятые | нет |
| `graph_viewer/tests/test_graph.py` | `game.graph`, `level.ai/gct`, `all.spawn`, DDS, кэш | частично (иначе skip) |
| `death_manager_lab/tests/test_*.py` | INI/Lua-парсеры, модель лута, профили, overrides | да |

Команды:

```bat
python -m unittest discover -s trade_editor\tests -p "test_*.py" -v
python -m unittest discover -s graph_viewer\tests -p "test_*.py" -v
python -m unittest discover -s death_manager_lab\tests -p "test_*.py" -v
```

`death_manager_lab` ищет gamedata от своей папки вверх по дереву
(`shared.paths.find_workspace`). На чистом клоне без `gamedata` рядом
с репозиторием эти тесты не запустятся — это ограничение текущего дизайна,
а не ошибка установки. `graph_viewer` читает путь для тестов из
`STALKER_GAMEDATA` (или `GAMEDATA`).

## 4. Соглашения

- **Python 3.10+**, стандартная библиотека + Pillow. Новые зависимости —
  только с обоснованием.
- **UTF-8** для кода и документации; **CP1251** и **CRLF** для игровых
  `.ltx`/`.xml` сохраняются как есть.
- **Никаких абсолютных путей** в коде и документации. Путь к игре хранится
  только в локальном `settings.json`.
- **Запись только по явной команде.** `death_manager_lab` делает бэкап,
  `trade_editor` пишет только изменённые файлы, `graph_viewer` не пишет в
  gamedata (только `settings.json` и кэш).
- **Локальное состояние не коммитится:** `settings.json`, `cache/`,
  `backups/`, `out/`, `__pycache__/`.
- **Атлас иконок — часть проекта:** `shared/assets/icons_equipment.png`
  (сетка 50×50).

## 5. Точки расширения

### death_manager lab

- новая проверка — `core/lint.py` (`lint_all`);
- новое поле конфига — `core/death_config.py` + `DeathConfig`;
- новая формула/статус — `core/death_model.py`;
- новая колонка/карточка — `ui/app.py`;
- новый формат ввода — `core/xray_ini.py`.

### trade editor

- новая проверка — `TradePreset.validate`;
- новая функция симулятора — `_eval_func` в `core/trade_core.py`;
- новая колонка — `_populate_section_table` / `_set_section_columns`;
- новый экспорт — `_report_dict`;
- новая команда CLI — `main.py` (`build_parser`).

### graph viewer

- новый формат спавна — `server.py::ViewerState._spawn_records()`; запись
  должна возвращать `section`, `name`, `pos`, `level`, `custom`;
- новые категории спавна — `spawn_categories.json` +
  `core/spawn_categories.py`;
- новый формат графа — отдельный модуль в `core/`, не менять UI;
- новый слой — `web/app.js` + JSON-поле в `server.py`.

## 6. Как добавить новый инструмент

1. Создайте папку `new_tool/` с `main.py`, `core/`, `ui/`, `tests/`,
   `docs/`.
2. В `main.py` добавьте в `sys.path` папку инструмента и корень
   `stalker_tools`, как это делают существующие точки входа.
3. Используйте `shared.settings` для `settings.json` и `shared.paths` для
   поиска gamedata.
4. Добавьте `run_new_tool.cmd` в корень.
5. Добавьте тесты и раздел в `docs/`.
6. Обновите корневой `README.md` и `docs/architecture.md`.

## 7. Сборка

Репозиторий не собирается в `.exe` и не публикуется в PyPI — только запуск
из исходников.
