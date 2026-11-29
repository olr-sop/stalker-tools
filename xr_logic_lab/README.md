# XR Logic Lab

Локальный анализатор XR Logic. Читает `gamedata`, проверяет LTX-схемы, строит
граф состояний и показывает всё в браузере. Игра не запускается; запись в
`gamedata` выполняется только по явной кнопке **Сохранить**.

## Что умеет

- реестр схем из `modules.script`: 80 активных регистраций;
- проверки P0/P1/P2 с кодами `XL###`, сводка по корпусу;
- граф состояний: переходы, missing, unreachable, ручное расположение узлов;
- трассировка и симулятор переходов;
- каталог схем и ручной редактор состояний;
- spawn custom data и AI-пути из `all.spawn`;
- GULAG: 138 статических работ из `gulag_*.ltx`;
- подсказки по функциям `xr_conditions`/`xr_effects` и инфопорциям.

## Запуск

Из корня репозитория:

```bat
python -m pip install -r requirements-xr_logic_lab.txt
run_xr_logic_lab.cmd D:\Games\OLR\gamedata
```

Без пути:

```bat
run_xr_logic_lab.cmd
```

Тогда `gamedata` выбирается в окне программы. Web UI: `http://127.0.0.1:8765/`.

## CLI

```bat
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata registry
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata summary
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata validate --file schema.ltx
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata graph --file schema.ltx
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata simulate --file schema.ltx --infos foo,bar
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata gulag --list
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata gulag --job logic@esc_blockpost_patrol1
python -m xr_logic_lab --gamedata D:\Games\OLR\gamedata serve --port 8765
```

`python -m xr_logic_lab --help` — полный список команд.

## Web UI

Вкладки: **Файлы**, **Схемы**, **Spawn**, **Gulag**, **Ошибки**.

- дерево `config/scripts/**/*.ltx` и редактор с подсветкой;
- проверка текущего файла и всего корпуса;
- SVG-граф: зум, панорама, перетаскивание узлов;
- трассировка и симулятор;
- каталог 80 схем и 204 описания полей;
- расшифровка XL-кодов.

## Тесты и проверка корпуса

```bat
python -m unittest discover -s xr_logic_lab\tests
check_xr_logic_lab.cmd D:\Games\OLR\gamedata
```

Сейчас: **81 тестов**, **90 диагностик** корпуса (67 P1, 23 P2, 0 P0),
GULAG — **8 P2**, 0 P0/P1.

## Ограничения

- Lua-проверки вспомогательные, основной сценарий — LTX;
- динамические GULAG LTX (`general_lager`, `general_lair`, `agr_u_bandits`)
  пока не генерируются, поддерживаются статические `gulag_*.ltx`;
- часть предупреждений зависит от развёрнутых `cfg`/`#include` и индексов
  `all.spawn`.

Подробности: [docs/xr_logic/README.md](../docs/xr_logic/README.md),
[Схемы внутри схем](../docs/xr_logic/16_nested_schemes.md),
[Туториалы и сверка](../docs/xr_logic/17_tutorial_crosscheck.md),
[GULAG_LTX.md](../docs/xr_logic/GULAG_LTX.md),
[11_validation.md](../docs/xr_logic/11_validation.md).
