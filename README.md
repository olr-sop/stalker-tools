# OLR Stalker Tools

Три программы для OLR/X-Ray в одной папке:

| Программа | Назначение | Запуск |
|---|---|---|
| **death_manager lab** | просмотр и редактирование лута `death_manager` (спавн NPC, лут после смерти, симуляция, lint) | `run_death_manager.cmd` |
| **trade editor** | просмотр и редактирование `trade_*.ltx`, витрина торговли, условия, цены, аудит | `run_trade_editor.cmd` |
| **graph viewer** | браузерный визуализатор гейм-графа, AI-сетки, карты мира, смарт-террейнов и респавнеров | `run_graph_viewer.cmd` |

Первые две программы используют общий пакет `shared/` и общий атлас иконок
`shared/assets/icons_equipment.png`. Graph viewer работает на стандартной
библиотеке Python и открывает локальную страницу в браузере.

## Требования

* Windows;
* Python 3.10+ (64-bit или 32-bit — без разницы);
* Tkinter (входит в стандартную сборку Python для Windows);
* Pillow — для иконок и конвертации DDS/PNG.

Установка зависимостей из корня `stalker_tools`:

```bat
pip install -r requirements.txt
```

## Запуск

```bat
run_death_manager.cmd
run_trade_editor.cmd
run_graph_viewer.cmd
```

Либо напрямую:

```bat
python death_manager_lab\main.py
python trade_editor\main.py
python graph_viewer\main.py
```

При первом запуске каждая программа попросит указать папку `gamedata`
(внутри должны быть `config\system.ltx` и `scripts`). Можно выбрать и корень
воркспейса — программа сама найдёт `OLR\gamedata`. Путь сохраняется в
`settings.json` рядом с `main.py` соответствующей программы.

`graph_viewer` дополнительно принимает папку игры с `fsgame.ltx`: пути
`$game_data$`, `$game_config$`, `$game_levels$`, `$game_spawn$` и
`$game_textures$` разрешаются из этого файла, а при их отсутствии —
по стандартной раскладке `gamedata/config`, `gamedata/levels` и т.д.

## Структура

```
stalker_tools/
├── README.md                  — этот файл
├── requirements.txt           — зависимости pip
├── run_death_manager.cmd      — запуск death_manager lab
├── run_trade_editor.cmd       — запуск trade editor
├── run_graph_viewer.cmd       — запуск graph viewer
├── .gitignore
├── shared/
│   ├── paths.py               — поиск воркспейса/gamedata, общие пути
│   ├── settings.py            — чтение/запись settings.json
│   ├── icons.py               — конвертация DDS/PNG → PNG
│   ├── style.py               — общий Tk-стиль и палитра карточек
│   └── assets/
│       └── icons_equipment.png — единый атлас иконок (50×50)
├── death_manager_lab/
│   ├── main.py                — точка входа + CLI
│   ├── core/                  — парсеры LTX/Lua/XML, модель лута
│   ├── ui/                    — Tkinter-интерфейс
│   ├── docs/                  — документация по death_manager
│   ├── tests/
│   └── settings.json          — создаётся при первом запуске
└── trade_editor/
    ├── main.py                — точка входа + CLI
    ├── trade_editor.py        — совместимая обёртка запуска
    ├── core/                  — парсеры trade_*.ltx и модель цен
    ├── ui/                    — Tkinter-интерфейс
    ├── docs/                  — ресёрч торговой системы
    ├── tests/
    └── settings.json          — создаётся при первом запуске
```

Graph viewer лежит в `graph_viewer/` (`main.py`, `server.py`, `core/`,
`web/`, `tests/`, `docs` — см. `graph_viewer/README.md`).

Папку `stalker_tools` можно копировать целиком. Не разделяйте программы и
`shared/`: обе программы импортируют общие модули и общий атлас иконок.
Перед передачей другому пользователю можно удалить `settings.json` внутри
`death_manager_lab` и `trade_editor` — тогда программы заново спросят путь к
gamedata.

## Иконки

Атлас лежит в `shared/assets/icons_equipment.png` и используется обеими
программами. Обновить его можно в любой из них:

* **death_manager lab:** Настройки → Обновить иконки…;
* **trade editor:** Настройки → Обновить иконки… .

Выбирается исходный `.dds` или `.png`, программа конвертирует его в общий PNG.
Путь к исходнику сохраняется в `settings.json` (`icon_source`).

## CLI

death_manager lab:

```bat
python death_manager_lab\main.py --cli --community stalker --rank 450 --level l01_escape --difficulty 1 --slot1 wpn_pm --slot2 wpn_ak74
python death_manager_lab\main.py --lint
python death_manager_lab\main.py --spawn-profile sim_stalker_novice_default1
python death_manager_lab\main.py --character sim_stalker_novice
python death_manager_lab\main.py --sim --runs 5000 --seed 1 --community stalker --rank 450
```

trade editor:

```bat
python trade_editor\main.py --gamedata D:\Games\OLR\gamedata
python trade_editor\main.py --check --gamedata D:\Games\OLR\gamedata
```

`--check` проверяет все `trade_*.ltx` без GUI и возвращает 1, если есть ошибки.

## Документация

* `death_manager_lab/docs/tool_readme.md` — руководство по death_manager lab;
* `death_manager_lab/docs/death_manager.md` — как работает система лута;
* `death_manager_lab/docs/death_manager_issues.md` — найденные проблемы и мёртвые записи;
* `trade_editor/docs/README.md` — индекс ресёрча торговли;
* `trade_editor/docs/05_editor_manual.md` — руководство по trade editor;
* `graph_viewer/README.md` — graph viewer, слои карты, ST/респавнеры;
* `shared/README.md` — описание общих модулей.

## Тесты

Из корня `stalker_tools`:

```bat
python -m unittest discover -s death_manager_lab\tests -p "test_*.py" -v
python -m unittest discover -s trade_editor\tests -p "test_*.py" -v
python -m unittest discover -s graph_viewer\tests -p "test_*.py" -v
```

## Важно

* Программы не запускают игру, не компилируют движок и не вызывают `luac`.
* death_manager lab пишет `.ltx` только по явной команде «Сохранить в конфиги»,
  предварительно создавая бэкап в `death_manager_lab/backups/<timestamp>/`;
  кодировка исходных файлов сохраняется (CP1251).
* trade editor пишет `trade_*.ltx` только по явной команде сохранения.
* Файлы `settings.json`, `cache/`, `backups/` и `out/` являются локальным
  состоянием и исключены из git.
