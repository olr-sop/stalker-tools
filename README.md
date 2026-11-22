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
