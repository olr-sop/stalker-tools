# OLR Stalker Tools

Утилиты для работы с файлами OLR/X-Ray. Игра не запускается, движок не
компилируется, `luac` не вызывается.

| Инструмент | Что делает | Запуск |
|---|---|---|
| **[death_manager lab](docs/death_manager_lab.md)** | лут при спавне и смерти, профили NPC, патроны, Monte-Carlo, lint, правка конфигов | `run_death_manager.cmd` |
| **[trade editor](docs/trade_editor.md)** | редактор `trade_*.ltx`: витрина, условия, цены, поставки, аудит | `run_trade_editor.cmd` |
| **[graph viewer](docs/graph_viewer.md)** | гейм-граф, AI-сетки, карты, смарт-террейны, респавнеры и спавн-объекты | `run_graph_viewer.cmd` |

![X-Ray Graph Viewer: уровень l01_escape, гейм-граф и смарт-террейны](docs/assets/screenshots/graph_viewer.png)

## Установка

Нужны Windows 10/11 и Python 3.10+ с Tkinter. Pillow ставится из
`requirements.txt`; `graph_viewer` работает на стандартной библиотеке.

```bat
py -3.10 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Подробнее: [docs/installation.md](docs/installation.md).

## Запуск

```bat
run_death_manager.cmd
run_trade_editor.cmd
run_graph_viewer.cmd
```

При первом запуске инструмент попросит указать папку `gamedata` (внутри —
`config\system.ltx` и `scripts`). Путь сохраняется в `settings.json` рядом с
`main.py`. `graph_viewer` также принимает папку игры с `fsgame.ltx`.

У каждого инструмента есть CLI: `python <инструмент>\main.py --help`.

## Документация

- [docs/installation.md](docs/installation.md) — установка, venv, офлайн-режим
- [docs/death_manager_lab.md](docs/death_manager_lab.md), [docs/trade_editor.md](docs/trade_editor.md), [docs/graph_viewer.md](docs/graph_viewer.md) — туториалы
- [docs/architecture.md](docs/architecture.md) — структура и модули
- [docs/troubleshooting.md](docs/troubleshooting.md) — типовые ошибки
- [docs/xr_logic/README.md](docs/xr_logic/README.md) — энциклопедия XR Logic, проверка схем и план интерактивного стенда
- [xr_logic_lab/README.md](xr_logic_lab/README.md) — CLI и web-UI для проверки и симуляции схем


## Обновление — 2026-11-28 — XR Logic Lab

```bat
run_xr_logic_lab.cmd Q:\OLRDev\OLR\gamedata
check_xr_logic_lab.cmd Q:\OLRDev\OLR\gamedata
```

- 80 схем, 1192 LTX, 67 тестов, 90 диагностик корпуса (67 P1, 23 P2).
- Web UI: дерево `config/scripts`, каталог схем, spawn custom data, проверка схем,
  визуальный редактор состояний, SVG-граф и трассировка.
- Gamedata читается автоматически; запись — только по явной кнопке «Сохранить».
- Запуск без пути: `run_xr_logic_lab.cmd` → выбрать gamedata в окне программы.
- Новые возможности: проверка схем во вкладке «Ошибки», сохранение/загрузка LTX,
  подсказки по функциям/инфопорциям, свободный граф, 204 описания полей.
