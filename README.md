# OLR Stalker Tools

Локальные утилиты для OLR/X-Ray. Игра не запускается, движок не компилируется,
`luac` не вызывается.

| Инструмент | Для чего | Запуск |
|---|---|---|
| [Death Manager Lab](docs/death_manager_lab.md) | лут при спавне и смерти, профили NPC, патроны, lint, Monte-Carlo | `run_death_manager.cmd` |
| [Trade Editor](docs/trade_editor.md) | `trade_*.ltx`: витрина, условия, цены, поставки | `run_trade_editor.cmd` |
| [Graph Viewer](docs/graph_viewer.md) | гейм-граф, AI-сетки, карты, смарт-террейны, спавн | `run_graph_viewer.cmd` |
| [XR Logic Lab](xr_logic_lab/README.md) | проверка XR Logic, граф, трассировка, GULAG | `run_xr_logic_lab.cmd` |

![XR Logic Lab: граф состояний](docs/assets/screenshots/xr_logic_lab_graph.jpg)

## Быстрый старт

Нужны Windows 10/11 и Python 3.10+.

```bat
py -3.10 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-xr_logic_lab.txt
```

Запустите нужный `.cmd` из корня репозитория. При первом запуске инструмент
попросит указать папку `gamedata`; путь сохраняется в `settings.json`.

CLI: `python -m xr_logic_lab --help`, `python death_manager_lab/main.py --help`
и аналогично для остальных инструментов.

## XR Logic Lab

```bat
run_xr_logic_lab.cmd D:\Games\OLR\gamedata
check_xr_logic_lab.cmd D:\Games\OLR\gamedata
```

- 80 схем, 1192 LTX, 81 тестов.
- 90 диагностик корпуса: 67 P1, 23 P2, 0 P0.
- GULAG: 138 статических работ, 8 P2.
- Вкладки: Файлы, Схемы, Spawn, Gulag, Ошибки.
- Подробные карточки всех 80 схем и справочник «Схемы внутри схем».
- Справочник **Схемы внутри схем**: `danger_condition`, `meet`, `wounded`, `combat_ignore` и generic-схемы.
- Web UI: `http://127.0.0.1:8765/`.

Запись в `gamedata` — только по явной кнопке **Сохранить**.

## Документация

- [Установка](docs/installation.md)
- [Архитектура](docs/architecture.md)
- [XR Logic](docs/xr_logic/README.md)
- [Схемы внутри схем](docs/xr_logic/16_nested_schemes.md)
- [Неофициальные туториалы и сверка](docs/xr_logic/17_tutorial_crosscheck.md)
- [Ошибки и решения](docs/troubleshooting.md)

Тесты XR Logic Lab:

```bat
python -m unittest discover -s xr_logic_lab\tests
```
