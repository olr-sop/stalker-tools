# Оригинальная трилогия в Graph Viewer

Документ фиксирует отличия SoC / CS / CoP от OLR, которые пришлось учесть
в `graph_viewer`. Ресёрч сделан только по указанным
игровым данным и движкам:

- SoC: `gamedata` установленной игры, движок X-Ray 1.6 (SoC);
- CS: `gamedata_original` установленной игры, движок X-Ray 1.6 (CS);
- CoP: `gamedata_orig` установленной игры, движок X-Ray 1.6 (CoP).

## 1. Пути и fsgame.ltx

Во всех трёх играх `fsgame.ltx` лежит в корне игры и указывает
`$game_data$ = gamedata\`. В проверенных сборках папка называется иначе:

- SoC: `gamedata`;
- CS: `gamedata_original`;
- CoP: `gamedata_orig`.

Поэтому `GamePaths.from_value()`:

- принимает файл `fsgame.ltx`, папку игры с ним, `gamedata` или папку,
  внутри которой лежит `gamedata`;
- не ищет `fsgame.ltx` в родительских папках и типовых подпапках:
  используется только выбранный путь;
- если `$game_data$` из fsgame не существует, пробует прямой
  `<game_root>/gamedata`;
- поддерживает как `config/`, так и `configs/` (CS/CoP используют
  `configs/`).

`$game_config$`, `$game_levels$`, `$game_spawn$`, `$game_textures$`
разрешаются из fsgame; при отсутствии записи используются стандартные
`gamedata/config` или `gamedata/configs`, `gamedata/levels`,
`gamedata/spawns`, `gamedata/textures`.

## 2. game.graph

| Игра | Где лежит | Версия | Вершин | Уровней |
|---|---|---|---:|---:|
| SoC | отдельный `gamedata/game.graph` | 8 | 3512 | 29 |
| CS | встроен в `spawns/all.spawn`, chunk 4 | 10 | 1620 | 12 |
| CoP | встроен в `spawns/all.spawn`, chunk 4 | 10 | 934 | 5 |

Если `game.graph` нет, сервер читает chunk 4 из глобального спавна
(`read_all_spawn_chunk` + `read_game_graph_bytes`).

### Встроенные cross table (CS/CoP)

В движке CS/CoP (`xrGame/game_graph_inline.h`, `set_current_level`) после
вершин, рёбер и death points идёт массив `m_cross_tables`. Каждый блок
начинается с `u32 size`, внутри — `CGameLevelCrossTable::CHeader` (44 байта)
и ячейки `CCell` (`u16 graph index` + `float distance`, 6 байт).

`read_game_graph_bytes()` теперь разбирает эти блоки и складывает их в
`GameGraph.cross_tables` по `level_id`, который находится по `level_guid`
из заголовка блока. Проверено:

| Игра | Блоков | Пример |
|---|---:|---|
| CS | 12 | `marsh` — 528 961 ячейка |
| CoP | 5 | `zaton` — 1 851 251 ячейка |

У SoC/OLR `cross_tables` пуст: там cross table лежит отдельным
`levels/<level>/level.gct`.

Сервер синтезирует обычный `level.gct` из встроенного блока
(`build_level_gct`): chunk 0 = `CHeader` (44 байта), chunk 1 = массив
`CCell`. Поэтому `/api/level/<name>/gct` и клиентский парсер работают
одинаково для отдельного файла и для встроенной таблицы.

## 3. Формат all.spawn

Глобальные спавны лежат в `gamedata/spawns/all.spawn` у всех трёх игр.
Версии `SPAWN_VERSION`:

| Игра | Версия |
|---|---:|
| SoC | 118 |
| CS | 124 |
| CoP | 128 |

Отличия, которые пришлось учесть в `core/all_spawn.py`:

- при версии **> 120** после `m_wVersion` идёт `m_gameType` (`u16`), затем
  `script_server_object_version`; без пропуска этого поля разбор STATE
  съезжал на 2 байта;
- у CoP при версии **> 124** в `CSE_ALifeTraderAbstract` после
  `m_character_name` идут ещё два `u8` (`m_deadbody_can_take`,
  `m_deadbody_closed`);
- `CSE_ALifeTraderAbstract` пишется перед базовым `CSE_ALifeObject`, поэтому
  graph id в начале STATE может быть невалидным. Парсер сначала читает
  базовое состояние, а при невалидном graph id пробует пропустить
  trader-префикс (не только для секций со словом `stalker`).

Проверенные итоги:

| Игра | Объектов | Невалидных graph id |
|---|---:|---:|
| SoC | 8641 | 0 |
| CS | 11568 | 0 |
| CoP | 6464 | 0 |

## 4. Имена граф-поинтов в level.spawn

`read_spawn_graph_points()` ищет маркер `graph_point\0<name>\0...`.
В исходниках обнаружились два варианта:

- SoC: после имени `\x00\xff\xfe`;
- CS/CoP: после имени `\x00\x00\xfe`.

Регулярное выражение теперь принимает оба варианта. Проверенные количества:

| Игра / уровень | Точек |
|---|---:|
| SoC `l01_escape` | 253 |
| CS `marsh` | 245 |
| CoP `zaton` | 317 |

## 5. Карты уровней и глобальная карта

SoC хранит `texture` и `bound_rect` в `config/game_maps_single.ltx`.
CS/CoP в `configs/game_maps_single.ltx` для уровней задают только
`global_rect`; текстура и `bound_rect` лежат в
`levels/<level>/level.ltx`, секция `[level_map]`:

```ini
[level_map]
bound_rect = -445.000000,-445.000000,755.000000,755.000000
texture = map\map_marsh
```

`read_level_maps()` теперь:

- берёт `texture`/`bound_rect` из `game_maps_single.ltx`, если они там есть;
- иначе читает `[level_map]` из `levels/<level>/level.ltx`;
- понимает старый формат SoC `x1/x2/z1/z2` как `(x1, z1, x2, z2)`;
- не применяет `level.ltx` к известным indoor-уровням OLR, чтобы не
  поставить их поверх родительского уровня.

Текстуры уровней находятся в `gamedata/textures/map/map_<name>.dds`
(SoC/CS/CoP), а не в `ui/pda/map`.

Глобальная карта:

- `ui\ui_global_map.dds` у всех трёх игр;
- SoC/CS: 2048×1024;
- CoP: 1024×1024;
- путь берётся из `[global_map] texture`, а не жёстко из `ui/pda/map`.

## 6. AI-сетка

Версии `level.ai` и размер узла:

| Игра | Версия | Размер узла |
|---|---:|---:|
| SoC | 8 | 21 байт |
| CS | 10 | 23 байта |
| CoP | 10 | 23 байта |

У версии 10 между `data[12]` и `NodePosition` добавлены два блока
`SCover` (high/low), поэтому `xz` находится по смещению `+18`, а не `+16`.
Без учёта размера 23 байта парсер читает чужие байты и получает огромное
количество ложных one-way линков.

`level.gct` в проверенных `gamedata_original` / `gamedata_orig` отдельным
файлом отсутствует, но cross table для каждого уровня встроена в chunk 4
`all.spawn` (см. раздел 2). Сервер отдаёт её как обычный `level.gct`,
поэтому:

- SoC: регионы AI-сетки читаются из отдельного `level.gct`;
- CS/CoP: регионы читаются из встроенной cross table, чекбокс «регионы»
  активен;
- если `level.gct` всё же лежит на диске, он имеет приоритет над
  встроенной таблицей.

### 6.1. Что считается переходом

Переход — это вершина гейм-графа, у которой есть ребро на вершину
**другого уровня**. Движок проверяет именно `level_id()` текущей и
следующей вершины (`alife_monster_detail_path_manager.cpp`,
`movement_manager_game.cpp`).

Нельзя считать переходом `tVertexTypes[0] == 0`:

- в CS `tVertexTypes[0]` равен нулю у **всех** 1620 вершин;
- в CoP — у всех 934;
- в OLR/SoC нулевой тип также встречается у обычных special/start-точек,
  а не только у переходов.

Поэтому в просмотрщике переходы теперь определяются только по
межлевельным рёбрам. Проверенные количества:

| Игра | Вершин | Переходов |
|---|---:|---:|
| OLR | 3111 | 50 |
| SoC | 3512 | 43 |
| CS | 1620 | 40 |
| CoP | 934 | 18 |

### 6.2. Почему регионы выглядели как штриховка

Регионы — это не путь и не обход графов. Это растр, где каждая AI-нода
окрашена по `tGraphIndex` из cross table: индекс ближайшего graph point.
Один цвет = один graph point.

Если cross table прочитать со сдвигом, например взять `CHeader` за 40
байт вместо 44, то каждая 6-байтная ячейка `CCell` начинается на 4 байта
раньше. `tGraphIndex` начинает чередоваться, и вместо крупных областей
получается мелкая диагональная штриховка/муар по всей сетке. Это и было
видно на промежуточной версии.

Правильный `CHeader` — 44 байта: `version`, `node_count`,
`graph_point_count` (3×4) + `level_guid` (16) + `game_guid` (16).
После исправления регионы рисуются нормальными пятнами, а не штриховкой.

## 7. Смарт-террейны

В SoC/CS/CoP глобальный спавн использует ту же секцию `smart_terrain`, но
конфигурация устроена иначе:

- **SoC**: inline custom data содержит `[smart_terrain]` с `type = <name>`,
  `capacity`, `squad`, `groups`, `respawn`;
- **CS**: inline `[smart_terrain]` содержит `sim_type`, `squad_capacity`,
  `targets`, `respawn_sector` и т.п.;
- **CoP**: custom data содержит `cfg = scripts\...`; файл читается
  относительно `$game_config$` (`configs/scripts/...`).

`_make_smart_terrain()` теперь:

- читает `cfg =` так же, как spawn custom data;
- берёт `capacity` из `capacity`, `squad_capacity`, `max_population` или
  `max_count`;
- использует `type` или `sim_type` как тип.

В CS/CoP в проверенных `all.spawn` не оказалось секции `respawn`, поэтому
список респавнеров пуст; это не ошибка просмотрщика.

## 8. Заселение CS/CoP: `sim_board` вместо гулагов

В OLR и SoC заселение идёт через `smart_terrain.script` + `xr_gulag.script`:
гулаг выдаёт NPC работы, а респавнеры создают отряды. В CS/CoP поверх
смарт-террейнов работает другая симуляция мира.

### Clear Sky

- `scripts/sim_board.script` — глобальное поле симуляции:
  - `smarts[id] = {smrt, targets, dangers, squads, stayed_squad_quan}`;
  - `players` — фракции, `squads` — отряды;
  - `build_cross_table()` читает `targets` из custom data смарта,
    заполняет прямые цели и обратные `dangers`;
  - `find_path()` ищет путь по графу смартов.
- `scripts/sim_faction.script` — объект фракции (`sim_faction` в
  `all.spawn`). Читает `[faction] name/base_smart/settings`, а
  `fill_start_position()` — секцию `[start_position]` из
  `configs/misc/faction_<name>.ltx`.
- `scripts/smart_terrain.script` — читает `sim_type` (`default`, `base`,
  `resource`, `territory`), `squad_capacity`, `squad_id`,
  `respawn_sector`, `respawn_radius`, `important_point`, `mutant_lair`,
  `no_mutant`, `forbidden_point`, `def_restr`, `att_restr`, `spawn_point`,
  `sim_avail`, `respawn`, `targets`.
- Статические таблицы `sim_board.script`: `squad_by_level`,
  `sim_level_cluster`, `faction_cluster`, `faction_activity`, `sim_fight`.
- `configs/misc/squad_descr.ltx` и `squad_descr_<level>.ltx` — шаблоны
  отрядов: `faction`, `npc`/`npc_random`, `target_smart`, `spawn_point`,
  `active_task`, `relationship`, `sympathy`.
- В `[start_position]` один и тот же смарт может повторяться — это
  создаёт несколько отрядов в одной точке.

### Call of Pripyat

- `scripts/sim_board.script` — реестр смартов и отрядов; стартовые
  отряды берутся из `configs/misc/simulation.ltx`, секции
  `[start_position_<level>]`.
- `scripts/simulation_objects.script` — общий реестр объектов симуляции.
  Объект попадает в реестр, если `sim_avail` (condlist) равен `true` и
  `obj:sim_available()`. Свойства читаются из
  `configs/misc/simulation_objects_props.ltx`; для смарта секция — имя
  смарта, для отряда — имя секции `online_offline_group`.
- `scripts/sim_squad_scripted.script` — поведение отряда из
  `configs/misc/squad_behaviours.ltx`. Приоритет цели:
  `3 + Σ behaviour[k] * target.props[k]`, затем умножается на
  коэффициент расстояния. Игра сортирует цели и случайно выбирает одну
  из верхних 30%.
- `configs/misc/squad_descr.ltx` — шаблоны отрядов: `faction`,
  `behaviour`, `npc`/`npc_random`, `npc_in_squad`.
- Статического графа `targets` у CoP нет: цель выбирается динамически
  по приоритетам и `sim_avail`.

### Что показывает просмотрщик

`core/simulation.py` разбирает эти данные и отдаёт `/api/simulation`.
В инспекторе смарт-террейна появились:

- `sim_type`, `squad_id`, `respawn_sector`, `respawn_radius`;
- флаги `important_point`, `mutant_lair`, `no_mutant`, `forbidden_point`;
- рестрикторы `def_restr`/`att_restr`/`safe_restr`, `spawn_point`,
  `sim_avail`;
- кластер уровня CS;
- цели CS;
- стартовые отряды (с фракцией и количеством);
- приоритеты CoP (`base/resource/surge/lair/territory/actor/squad`).

Слой «цели ST» рисует статические цели CS стрелками. Для CoP он
недоступен: там цели динамические.

Проверенные количества:

| Игра | Фракции | Шаблоны отрядов | Цели ST | ST со стартовыми отрядами |
|---|---:|---:|---:|---:|
| CS | 11 | 271 | 632 | 98 (143 отряда) |
| CoP | — | 369 | — | 49 (160 отрядов) |

В `simulation.ltx` есть ещё стартовые секции тестовых/служебных карт
(`lain_selo`, `corr_*` и т.п.); они не совпадают с ST в `all.spawn` и в
просмотрщик не попадают.

## 9. Что проверено в просмотрщике

- `GamePaths.from_value()` для всех трёх игр и их корней;
- чтение `game.graph` из файла и из chunk 4;
- разбор встроенных cross table CS/CoP и синтез `level.gct`;
- регионы AI-сетки CS `marsh` (528 961) и CoP `zaton` (1 851 251);
- разбор `all.spawn` без невалидных graph id;
- имена граф-поинтов из `level.spawn`;
- `read_level_maps()` и текстуры уровней/глобальной карты;
- `smart_terrains()`: 282 ST + 94 респавнера у SoC, 213 ST у CS,
  153 ST у CoP;
- `spawn_objects()`: 8641 / 11568 / 6464 объектов;
- `simulation()`: CS 11 фракций, 632 цели, 143 стартовых отряда;
  CoP 369 шаблонов, 153 набора приоритетов, 160 стартовых отрядов;
- PNG-конвертация глобальной карты и миникарт.

## 10. Ограничения

- В CS/CoP нет секции `respawn` в проверенных all.spawn — респавнеры не
  отображаются.
- `sim_board` — runtime-состояние: владелец смарта, текущие отряды и их
  маршруты в статическом спавне не хранятся. Просмотрщик показывает
  только объявленные цели CS, стартовые отряды и приоритеты CoP.
- Типы ST в оригинальной трилогии не всегда `general_lager/general_lair`:
  CS использует `sim_type` (`territory`, `resource`, `base`, `default`),
  CoP часто не задаёт тип. В UI такие точки показываются как обычный
  смарт-террейн/территория, а не как «особый».
- Некоторые объекты оригинальных спавнов всё ещё классифицируются как
  `other`, если для их секции нет `$spawn`-пути; это не влияет на чтение
  позиции и уровня.
