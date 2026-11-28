# Spawn custom data и AI-пути

**Версия 1.0 — 2026-11-28.**

## 1. Зачем это нужно

Не все схемы лежат в `config/scripts`. У части объектов `[logic]` записан прямо в
spawn custom data, а пути `path_walk`/`path_look`/`path_home` хранятся не в LTX,
а в `all.spawn`.

XR Logic Lab теперь читает оба источника:

- **spawn custom data** — вкладка **Spawn**, CLI `spawn`;
- **AI-пути** — `all.spawn` chunk 3, автоматически для `validate`/`summary`/UI.

`gamedata` при этом не изменяется.

## 2. Где лежат данные

| Данные | Файл | Как читаются |
|---|---|---|
| spawn-объекты | `gamedata/spawns/olr.spawn` | `graph_viewer.core.all_spawn.read_all_spawn` |
| graph id | `gamedata/game.graph` | `graph_viewer.core.game_graph.read_game_graph` |
| patrol paths | `gamedata/spawns/*.spawn`, chunk 3 | `xr_logic_lab.core.paths.read_spawn_paths` |
| spawn cfg | `gamedata/config/scripts/...` | `xr_logic_lab.core.resolve.cfg_target` |

## 3. Формат patrol-path storage

Упрощённо:

```text
chunk 3
  chunk 0: u32 path_count
  chunk 1: container
    chunk 0: name "alpha_walk\0" + points
    chunk 1: name "beta_look\0" + points
    ...
```

Лаборатория читает только имена. Этого достаточно для XL059.

## 4. Gulag-префиксы

`xr_gulag.script` строит имя пути так:

```lua
local path_name = self.name .. "_" .. self.ltx:r_string(active_section, path_field)
```

Поэтому LTX может ссылаться на `camp_center_task`, а в spawn лежать
`esc_lager_camp_center_task`. XL059 считает такой путь существующим, если
находится суффикс `_<имя>`.

## 5. CLI

```powershell
# все объекты с [logic]
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata spawn --list --limit 50

# проверка уникальных logic-блоков
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata spawn --limit 40

# один объект
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata spawn --name bar_bar_room_area

# без проверки путей/ресурсов
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata spawn --no-paths --no-resources
```

## 6. UI

- вкладка **Spawn** — поиск по имени/секции;
- выбор объекта загружает custom data в LTX-редактор;
- автоматически выполняются `validate`, `graph`, `trace`, карточка схемы;
- объекты с `cfg` показывают путь к внешнему LTX и его диагностику;
- вкладка не смешивается с деревом `config/scripts`.

## 7. Ограничения

- `gulag_tasks.loadLtx` (`*`-файлы) пока не разворачивается: такие задания
  видны как обычные LTX, но их runtime-подстановки не моделируются.
- Динамические секции, создаваемые Lua, могут давать ложные P1/P2.
- 23 spawn P0 в текущем OLR — отсутствующие `cfg`; часть может быть
  runtime-сгенерированной, нужна ручная проверка.
- Чтение 9 МБ `olr.spawn` кэшируется по mtime; первый запрос ~0.2 с.


## 8. Обновление — показ cfg

Если объект содержит `[logic] cfg = ...`, вкладка Spawn загружает custom data в
редактор и **ниже** показывает содержимое cfg-файла с подсветкой LTX. Это тот
файл, который реально содержит state-секции; диагностика и граф строятся уже
по нему.
