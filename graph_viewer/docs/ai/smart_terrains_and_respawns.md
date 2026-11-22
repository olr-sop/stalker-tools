# OLR: смарт-террейны, гулаги и респавнеры

**Статус:** разбор на 2026-11-09. Проверено по `gamedata` и исходникам
`engine/xray/xrGame`. Инструмент: `graph_viewer`.
В CS/CoP поверх ST работает `sim_board` (`sim_faction`/`simulation_objects`),
а не гулаги; отличия и поддержка в просмотрщике — `original_trilogy.md`.

## 0. Коротко

Смарт-террейн (ST) — это не «точка спавна», а **менеджер населения и работ**.
Он держит список NPC/монстров, выдаёт им job-секции из гулага, следит за
временем пребывания и снимает с довольствия. Респавнер — отдельный
`cse_alife_smart_zone` (`se_respawn`), который создаёт NPC/монстров и отдаёт
их на воспитание смарт-террейну. Если ST не может принять объект, респавнер
удаляет только что созданного NPC.

Ключевая цепочка:

```text
level.spawn (smart_terrain / respawn)
        │
        ├─ bind_smart_terrain → se_smart_terrain:read_params()
        │        → gulag:load_jobs() → gulag_tasks.loadJob(level-модули)
        │        → gulag:updateJob() → NPC получает job
        │        → xr_logic.configure_schemes() → walker/camper/patrol/...
        │
        └─ bind_respawn → se_respawn:execute()
                 → alife():create() → brain():update()
                 → CALifeMonsterBrain::select_task() выбирает ST
                 → ST регистрирует NPC и выдаёт job

ST:task() → CALifeSmartTerrainTask(path) → C++ movement
        → game path (межлевельный) → level path (внутри уровня)
```

Терминология: в OLR **«гулаг»** — это Lua-менеджер работ и населения
конкретного ST (`xr_gulag.script`), а не лагерь заключённых. Секция
`[gulag1]` — устаревшее имя той же конфигурации; сейчас чаще используется
`[smart_terrain]`.

## 1. Данные и масштаб

Проверено парсером инструмента (`graph_viewer`):

| Показатель | Значение |
|---|---:|
| Уровней со смарт-террейнами | 13 |
| Смарт-террейнов | **261** |
| — `general_lair` (логова монстров) | 189 |
| — `general_lager` (лагеря людей) | 62 |
| — специальные (`esc_blokpost`, `bar_*`, `agr_*`, `yantar_*`) | 10 |
| Суммарная `capacity` ST | **1049** мест |
| — лагеря людей | 194 |
| — логова монстров | 789 |
| Респавнеров (`respawn`) | **97** |
| Респавнеров с `medium` | 90 |
| Респавнеров с `seldom` | 3 |
| Респавнеров с `often` | 2 |
| Суммарный `max_count` респавнеров | 743 |
| Суммарный `max_spawn` за один тик | 338 |
| Объектов в глобальном `*.spawn` | **≈23 700** (без граф-поинтов) |
| Секций в глобальном спавне | 268 |

По уровням:

| Уровень | ST | lair | lager | special | respawn |
|---|---:|---:|---:|---:|---:|
| `l01_escape` | 34 | 27 | 6 | 1 | 2 |
| `l02_garbage` | 27 | 17 | 9 | 1 | 1 |
| `l03_agroprom` | 29 | 23 | 5 | 1 | 7 |
| `l04_darkvalley` | 18 | 6 | 12 | 0 | 0 |
| `l04u_warlab` | 1 | 1 | 0 | 0 | 0 |
| `l05_bar` | 45 | 26 | 13 | 6 | 5 |
| `l06_rostok` | 5 | 4 | 1 | 0 | 0 |
| `l07_yantar` | 23 | 14 | 8 | 1 | 6 |
| `l09_military` | 19 | 17 | 2 | 0 | 6 |
| `l10_radar` | 11 | 9 | 2 | 0 | 0 |
| `l11_deadcity` | 37 | 35 | 2 | 0 | 0 |
| `l12_barrow_downs` | 5 | 4 | 1 | 0 | 0 |
| `l13_pripyat` | 7 | 6 | 1 | 0 | 70 |

Вывод: большая часть мира — **логова монстров** (189 из 261), а основная
масса респавнеров сосредоточена в Припяти (70). Это важно для баланса:
респавнеры Припяти — основной источник «живого» населения на поздней
локации, при этом смарт-террейнов там всего 7.

## 2. `*.spawn`: формат и A-Life со стороны движка

Глобальный спавн — это не один `level.spawn`, а контейнер `IReader` с
несколькими чанками (`CALifeSpawnRegistry::load`):

| Чанк | Содержимое |
|---:|---|
| 0 | `CALifeSpawnHeader`: version, GUID спавна, GUID графа, число объектов, число уровней |
| 1 | граф спавна `SPAWN_GRAPH` |
| 2 | позиции артефактов |
| 3 | patrol paths |
| 4 | game graph (в OLR используется отдельный `game.graph`, но формат движка это допускает) |

Граф спавна (`CGraphAbstractSerialize<CServerEntityWrapper*, float,
_SPAWN_ID>`) сериализуется так:

```text
chunk 0: u32 vertex_count
chunk 1: vertex chunks
  chunk <i>:
    chunk 0: u16 spawn_id
    chunk 1: CServerEntityWrapper
      chunk 0: u16 packet_size + M_SPAWN packet
      chunk 1: u16 packet_size + M_UPDATE packet
chunk 2: edges (spawn_id, count, [target spawn_id, weight]...)
```

`M_SPAWN`-пакет (`CSE_Abstract::Spawn_Write`) содержит:

```text
u16 M_SPAWN (=1)
cstring section            // stalker, m_flesh_e, smart_terrain, ...
cstring name_replace       // имя объекта
u8 gameid, u8 RP
vec3 position, vec3 angle
u16 respawn_time, u16 ID, u16 parent, u16 phantom
u16 flags
u16 version                // если flags & M_SPAWN_VERSION
u16 script_version         // если version > 69
u16 client_data_size       // если version > 70; u8 для version <= 93
... client data ...
u16 m_tSpawnID             // если version > 79
u16 state_size
... STATE ...
```

`STATE` для обычного `CSE_ALifeObject` начинается с:

```text
u16 graph_id               // вершина game.graph -> уровень
float distance
u32 direct_control
u32 node_id
u32 flags
cstring custom_ini         // [smart_terrains], #include и т.п.
u16 story_id
u32 spawn_story_id
```

У сталкеров `CSE_ALifeHumanAbstract::STATE_Write` сначала пишет
`CSE_ALifeTraderAbstract` (деньги, профиль, сообщество, ранг, репутацию,
имя), и только потом базовый `CSE_ALifeObject`. Поэтому парсер инструмента
сначала пробует прочитать `graph_id` напрямую, а если он невалиден —
пропускает trader-префикс и читает состояние заново. Именно так
`all.spawn` даёт корректный уровень для сталкеров (сейчас около 970
объектов) и 97 респавнеров.

### 2.1. Как движок «оживляет» спавн

`CALifeSpawnRegistry::fill_new_spawns()` берёт корневые вершины графа
спавна и рекурсивно раскрывает вложенные группы с учётом:

- `flSpawnEnabled` — объект разрешён к спавну;
- `flSpawnInfiniteCount` — нет ограничения по числу;
- `flSpawnIfDestroyedOnly` — спавнить только если предыдущий экземпляр
  уничтожен;
- `flSpawnOnSurgeOnly` — только после выброса;
- весов рёбер и вероятностей групп.

После создания объектов ALife переключает их online/offline. В
`config/alife.ltx`:

```ini
schedule_min = 1
schedule_max = 1
process_time = 900          ; микросекунды на обработку
time_factor = 10
switch_distance = 150       ; метров до перехода online/offline
objects_per_update = 10
```

То есть симуляция живёт в офлайне, а при приближении игрока ближе ~150 м
объекты переходят в онлайн. Респавнеры и ST используют это же переключение:
`se_respawn:update()` работает офлайн, а `update_online()` при
`respawn_radius = -1` (значение по умолчанию в текущих конфигах) не спавнит
рядом с игроком.

### 2.2. Полный таймлайн жизни NPC

1. Респавнер (или стартовый spawn) создаёт объект.
2. `brain():update()` выбирает ST: `enabled()` + `suitable()`.
3. ST регистрирует NPC и ставит `stay_end`:
   - `quick` — **2–5 часов**;
   - `medium` — **6–8 часов**;
   - `long` — **12–14 часов**;
   - `default` — **18–22 часа**.
4. Гулаг назначает job по приоритету/расстоянию; `beginJob()` включает
   схему, restrictors и `on_online`-условия.
5. NPC идёт по `CALifeSmartTerrainTask` (game path между уровнями, level
   path внутри уровня).
6. По истечении `stay_end` или при провале `cond` NPC снимается со ST;
   если население 0 — гулаг удаляется.
7. При зачистке ST получает elimination-блокировку на **2–4 часа**
   (`elimination_idle`); когда население снова набирает >= 50% capacity,
   блокировка снимается.
8. `duration_end` вычисляется, но в `update()` не проверяется — это
   неиспользуемая заготовка.

### 2.3. Что читает инструмент

Graph viewer:

- пути `gamedata`, `spawns`, `levels`, `config` и `textures` разрешаются
  через `fsgame.ltx` (`$game_data$`, `$game_spawn$`, `$game_levels$`,
  `$game_config$`, `$game_textures$`); если записи нет — используются
  стандартные папки;
- если есть `spawns/*.spawn` — читает глобальный
  спавн и берёт уровень из `graph_id`;
- иначе читает `levels/<level>/level.spawn` по каждому уровню;
- из `STATE`/custom data достаёт `[smart_terrain]`/`[gulag1]` и
  `[respawn]` для ST и респавнеров;
- остальные объекты складывает в слои «сталкеры, монстры, предметы, зоны,
  рестрикторы, переходы, декор, свет, техника, прочее».

## 3. Как это лежит в spawn

`level.spawn` — последовательность записей:

```text
u32 object_id
u32 payload_size
payload:
  u16 version
  cstring section          // "smart_terrain" или "respawn"
  cstring name             // имя объекта
  u8 00, u8 FE             // маркер перед позицией
  float x, y, z            // позиция
  float dir_x, dir_y, dir_z
  ... остальные поля ...
  custom data (текст CP1251), например:
    #include "scripts\smart\escape\esc_smart_military_chekpoint.ltx"
    или
    [smart_terrain]
    type = bar_dolg_bunker
    capacity = 4
```

Парсер инструмента (`core/smart_terrain.py`, `iter_spawn_objects`) читает
записи по `object_id/size`, достаёт section/name/позицию и custom data.
Позиции ST сопоставляются с ближайшим граф-поинтом уровня: максимальное
расхождение по всем 261 ST — около **51 м**, в среднем заметно меньше.
Это позволяет строить маршрут ST → ST по гейм-графу.

Базовые секции: `config/misc/smart_terrain.ltx` (`SMRTTRRN`,
`script_binding = bind_smart_terrain.bind`) и `config/misc/respawn.ltx`
(`RE_SPAWN`, `script_binding = bind_respawn.bind`). Сами параметры конкретного
ST лежат **не в этих файлах**, а в custom data объекта и в
`config/scripts/smart/**`.

## 4. Параметры смарт-террейна

`se_smart_terrain:read_params()` (`smart_terrain.script`) читает либо
`[smart_terrain]`, либо устаревший `[gulag1]`. Основные ключи:

| Ключ | Смысл | Значение по умолчанию / пример |
|---|---|---|
| `type` | тип гулага | `general_lager`, `general_lair`, `esc_blokpost`, `bar_dolg_bunker`, ... |
| `capacity` | максимум мест | `3`, `4`, `10`; `100` если не задан |
| `communities` | разрешённые сообщества | `stalker`, `dog`, `boar, flesh` |
| `groups` | группы для job | `0, 10` |
| `preset` | пресет рангов | по умолчанию имя уровня (`l01_escape`) |
| `stay` | время пребывания | `quick`, `medium`, `long`, `default` |
| `respawn` | имя связанного респавнера | `bar_respawn_inventory_box_0000` |
| `cond` | условие доступности ST | condlist |
| `idle` | пауза после снятия гулага | `0` по умолчанию |
| `duration` | задуманное время жизни гулага | `10000..10001` (фактически не проверяется) |
| `elimination_idle` | блокировка после зачистки | минуты, по умолчанию 2–4 часа |

`smart_terrain_params.script` подгружает `[smart_terrain_stay_time]` из
`misc/smart_terrain.ltx`:

| Пресет | Часы |
|---|---|
| `quick` | 2–5 |
| `medium` | 6–8 |
| `long` | 12–14 |
| `default` | 18–22 |

`stay_end` — это игровое время, после которого NPC снимается со ST. Это не
«время жизни объекта»: NPC уходит, а ST продолжает работать.

### 3.1. Пресеты рангов

`smart_terrain_params.script:read_preset()` читает
`config/misc/smart_terrain_presets.ltx`. Если ключ `preset` не задан,
`se_smart_terrain:register_if_needed()` подставляет имя уровня. Поэтому для
Escape действует секция `[l01_escape]`:

```ini
[l01_escape]
stalker = novice, experienced
dog     = weak, normal
...
```

`check_preset()` сравнивает ранг NPC с диапазоном рангов сообщества. Если
секции пресета нет, ограничение не применяется. Ключ `preset` в реальных
ST-конфигах практически не используется — работает именно пресет по имени
уровня.

## 5. Жизненный цикл ST

### 4.1. Регистрация

`bind_smart_terrain.script` биндит объект `clsid.smart_terrain`:
`db.add_smart_terrain()`, затем `se_smart_terrain:on_register()`
(`smart_terrain.script`). В `register_if_needed()`:

1. заполняются классы монстров (`fill_monster_classes`);
2. определяется уровень через `game_graph():vertex(m_game_vertex_id)`;
3. ST добавляется в `smart_terrains[level_name]` и
   `smart_terrains_by_name`;
4. если задан `respawn`, ST регистрируется в `db.strn_by_respawn`;
5. вызывается `gulag:load_jobs()`.

`read_params()` создаёт объект `gulag` и читает параметры. `gulag` — это
Lua-класс из `xr_gulag.script`, а не C++-гулаг.

### 4.2. Выбор ST для NPC

Каждый NPC/монстр имеет `m_smart_terrain_id` (по умолчанию `0xffff`).
`CALifeMonsterBrain::select_task()` (`alife_monster_brain.cpp`) раз в
`smart_terrain_choose_interval` перебирает **все** зарегистрированные ST:

- `stalker` — **6 минут** (`m_stalker.ltx`);
- монстры — **15 минут** (`m_boar.ltx`, `m_dog.ltx`, ...).

Для каждого ST:

1. `enabled(obj)` — ST не отключён, не в elimination, доступен по `cond`,
   не `population_locked`, объект принимается по сообществу/рангу/job;
2. `suitable(obj)` — оценка: `+100000` за эксклюзивное разрешение,
   `capacity - population`, плюс случайные `0..0.99`;
3. побеждает максимальная оценка; вызывается `register_npc()`.

`register_npc()`:

- заполняет `npc_info` (community, rank, group/squad, имя, se_obj);
- ставит `stay_end` на случайные часы из `stay`;
- создаёт гулаг, если его ещё нет;
- `gulag:addObject()`, `gulag:update()`.

### 4.3. Эксклюзивность и условия

В custom data NPC может быть секция `[smart_terrains]`:

```ini
[smart_terrains]
none = true                 ; не привязываться ни к одному ST
esc_blokpost = {+info}     ; разрешён только этот ST
```

`se_smart_terrain:obj_accepts_smart_terrain()` возвращает:

- `disagreed` — `none` или условие конкретного ST не выполнено;
- `agreed_exclusive` — условие конкретного ST выполнено;
- `agreed` — обычный вариант.

Эксклюзивные NPC не вытесняются и учитываются отдельно
(`capacity_non_exclusive`). `preserve_exclusives()` при загрузке уменьшает
доступную неэксклюзивную вместимость.

### 4.4. Задача и движение

`se_smart_terrain:task(obj)`:

- если у сталкера есть задача `olr_ai_tasks.has_task(obj)` — возвращает
  `CALifeSmartTerrainTask(get_task_walk(obj))` (сюжетная задача перекрывает
  работу гулага);
- иначе берёт `gulag:get_obj_job_path_name(obj.id)` и возвращает
  `CALifeSmartTerrainTask(path_name)`.

`CStalkerActionSmartTerrain::execute()` (`stalker_alife_task_actions.cpp`):

```cpp
if (object().ai_location().game_vertex_id() != task->game_vertex_id()) {
    movement().set_path_type(ePathTypeGamePath);
    movement().set_game_dest_vertex(task->game_vertex_id());
    return;
}
movement().set_path_type(ePathTypeLevelPath);
... set_level_dest_vertex(task->level_vertex_id());
```

То есть межлевельный переход — **по гейм-графу**, а внутри уровня — по
level graph. Это ровно та модель, которую повторяет кнопка
«Маршрут ST → ST» в граф-вьювере (но без job-логики и без AI-сетки шагов).

### 4.5. Уход и снятие

`se_smart_terrain:update()` вызывается биндером. Раз в ~50 игровых секунд
проверяется:

- `stay_end < game.get_game_time()` — NPC уходит;
- `npc_info.cond` не выполняется — NPC уходит;
- если население стало 0 — `remove_gulag()`;
- если `remove_gulag` и `idle_max > 0` — ставится `idle_end`, и ST временно
  блокируется (`is_elimination_active`).

`on_death()` вызывается из `smart_terrain.script`: если у объекта есть
`smart_terrain_id`, вызывается `gulag:clear_dead()`. Умерший NPC снимается,
а job получает `idle_after_death` (по умолчанию 100 секунд).

### 4.6. Elimination

`gulag:clear_dead()` при первом убитом проверяет `check_elimination(1)`:
если «пришедшее» население <= 1 и все неэксклюзивные мертвы, ST получает
`set_elimination()` — блокировку на 2–4 часа (или `elimination_idle`).
Когда население снова набирает >= 50% `capacity`, `beginJob()` вызывает
`clear_elimination()`.

Это защита от бесконечного спавна на только что зачищенной точке.

## 6. Гулаги и работы

### 5.1. Откуда берутся job

`gulag:load_jobs()` вызывает `gulag_tasks.loadJob(Job, name, type, squad,
groups, gulag)`. `gulag_tasks` перебирает зарегистрированные level-модули
(`gulag_general`, `gulag_escape`, `gulag_garbage`, `gulag_bar`, ...).

- `general_lager` — динамические job из patrol-путей:
  `<ST>_kamp_N`, `<ST>_sleep_N`, `<ST>_walker_N_walk`, `<ST>_patrol_N`,
  `<ST>_guard_N`, `<ST>_sniper_N`, `<ST>_raid_N`.
- `general_lair` — `<ST>_home_N`, `<ST>_raid_N` (мобы).
- специальные типы (`esc_blokpost`, `bar_dolg_*`, `yantar_zombies`, ...) —
  статические job из `gulag_*.script`.

Каждая job содержит:

```lua
{
  section = "logic@...",      -- LTX-секция с active = схема
  prior = 0..100,             -- приоритет
  state = {0,1,2},            -- в каких состояниях гулага доступна
  idle = seconds,             -- пауза перед повторной выдачей
  timeout = seconds,          -- ограничение удержания
  position_threshold = 20/50/70/100/120,
  predicate = function(npc_info) ... end,
  in_rest, out_rest, info_rest,
  online = true / condlist,
  fill_idle = idle_once / idle_none,
}
```

`loadLtx()` умеет собирать динамический LTX из строк, которые генерирует
`gulag_general.script`; поэтому job-секции `logic@<ST>_...` могут не лежать
в `config/scripts/` отдельными файлами.

Приоритеты и состояния, которые создаёт `gulag_general.script`:

| Тип | Job | Приоритет | Состояние |
|---|---|---:|---|
| `general_lager` | `kamp` (у костра) | `8 - i` | 0, 1 |
| `general_lager` | `guard` (часовой, camper) | 7 | 0, 1 |
| `general_lager` | `patrol` | 6 | 0, 1 |
| `general_lager` | `walker` / `walker2` | 5 | 0, 1 |
| `general_lager` | `sleep` (sleeper) | 4 | 0, 1 |
| `general_lager` | `sniper` (если `is_sniper`) | 10 | 0, 1 |
| `general_lager` | `raid` (рейд) | 10 | 1, `fill_idle = once` |
| `general_lair` | `home` (mob_home) | 5 | 0, 1 |
| `general_lair` | `raid` (агрессивный выход) | 10 | 1, `fill_idle = once` |

`prior` сортирует job по убыванию: сначала снайперы/рейды, затем стража,
патрули, ходоки, сон. Если NPC не подходит под `predicate`, job ему не
достаётся.

### 5.2. Назначение job

`gulag:updateJob()`:

1. `prepare_available_jobs()` — фильтр по `state`, `idle`, `timeout`,
   `idle_after_death`, `fill_idle`;
2. `get_available_objs()` — NPC без job;
3. идёт по блокам приоритетов:
   - `calc_distance_table()` считает расстояние до точки job;
   - сортировка по расстоянию;
   - `assign_jobs_using_distance_table()` выдаёт job;
   - `try_to_fill_free_high_prior_jobs()` может снять NPC с низкой job и
     посадить на высокую;
4. `setJob()` записывает `ObjectJob`, `ObjectJobPathName`, squad/group.

`beginJob()`:

- ставит `Object_begin_job = true`, `job.begin = game.time_sec()`;
- `setup_job_online()` — сохраняет online-условие на se_obj;
- `set_restrictions()` — in/out restrictors;
- `setup_logic()` — `xr_logic.configure_schemes()` и
  `activate_by_section()`;
- мобильным монстрам — `smart_terrain_task_activate()`;
- при первом старте job вызывает `smrttrn:call_respawn()`;
- при населении >= 50% capacity снимает elimination.

`can_obj_begin_job()` проверяет близость: `distance_to_job_location <
position_threshold` либо, если `position_threshold = "graph"`, совпадение
`level_vertex_id`. Порог по умолчанию — 120 м.

### 5.3. Состояния

`gulag:changeState(state)` переключает `Job_avail_in_state` и снимает
NPC с job, которые недоступны в новом состоянии.

Примеры:

- `general_lager` / `general_lair` — `load_states()` возвращает 0/1 по
  `state_switch_0/1`, но в реальных smart-конфигах эти ключи не заданы,
  поэтому состояние остаётся 0;
- `esc_blokpost` — 0 = день (6–22), 1 = ночь, 2 = тревога (враг в
  пределах `distance_to_sqr <= 10`, т.е. около 3.2 м, или
  `esc_blockpost_alarm`); тревога сбрасывается через 300 секунд;
- `esc_lager` — 0 = день (5–22), 1 = ночь;
- `bar_*` — состояния и приоритеты задаются в `gulag_bar.script`.

Состояние — это не «глобальная погода», а режим конкретного гулага.
Именно поэтому на одном уровне одновременно могут быть спящие, патрули и
дежурные.

## 7. Респавнеры

### 6.1. Что это

`se_respawn` (`se_respawn.script`) наследует `cse_alife_smart_zone`, но это
**не смарт-террейн**: у него нет `enabled/suitable/task` для NPC. Он живёт
по своему расписанию и создаёт объекты в своей точке.

Конфиг — секция `[respawn]`:

```ini
[respawn]
respawn_section = dog_weak
max_count = 5
min_count = 2
max_spawn = 5
idle_spawn = medium
; spawn_once = true
; parent = <story_id>
; item_spawn = true
; respawn_radius = 80
; conditions = {+info} 100, {-info} 0
```

`respawn_section` — список `section` + вероятность. `se_respawn:create()`
выбирает секцию взвешенно; `prob` — целое число, сумма нормируется.

### 6.2. Расписание

- `idle_spawn` — пауза между тиками: `seldom` = 3 дня, `medium` = 2 дня,
  `often` = 1 день; можно задать число секунд.
- `max_spawn` — сколько объектов создаётся за один тик.
- `max_count` — предел живых объектов данного респавнера.
- `conditions` — вероятность/условие через condlist (0 = не спавнить).
- `spawn_once` — одноразовый респавн.
- `parent` — создать объект рядом с story-объектом (parent_id).
- `item_spawn` — не запускать brain/ST-проверку (предметы, ящики).
- `respawn_radius` — при онлайне спавнить только если игрок дальше радиуса.
  В текущих конфигах ключ не задан, поэтому действует `-1` — «только
  офлайн».

`execute()` сравнивает `respawn_time` с игровым временем, ставит следующий
таймер и вызывает `spawn()`. `update()` работает в офлайне; `update_online()`
вызывается биндером и при `respawn_radius = -1` сразу выходит. То есть
**респавн происходит вне зоны видимости игрока** (switch_distance = 150 м),
что и создаёт ощущение живого мира без « popping» перед глазами.

### 6.3. Связь с ST

`create()`:

1. выбирает spawn section;
2. `alife():create(section, position, level_vertex, game_vertex[, parent])`;
3. `news_main.on_spawn(obj)`;
4. если `item_spawn == false` и `tt.check == true`:
   - `obj:brain():update()` — brain выбирает ST;
   - если `smart_terrain_id != 65535` — объект добавляется в
     `spawned_obj`, `olr_offline_walk.tabst`, для сталкеров —
     `olr_ai_tasks.on_spawn_npc(obj)`;
   - если ST не найден — `sim:release(obj, true)` (объект удаляется).

Поэтому респавнер не гарантирует появление NPC: он появляется только если
ST готов принять его по community/rank/preset/job. Это главный предохранитель
от перенаселения.

### 6.4. Связанные респавнеры ST

У трёх ST в custom data есть `respawn = ...`:

- `gar_dolg_blokpost` → `gar_respawn_inventory_box_0003`;
- `bar_dolg_bunker` → `bar_respawn_inventory_box_0000`;
- `bar_dolg_veterans` → `bar_respawn_inventory_box_0001`.

Когда NPC впервые начинает job, `se_smart_terrain:call_respawn()` вызывает
`se_respawn.spawn(name)`; так появляются инвентарные ящики/предметы,
привязанные к точке, а не к общему таймеру.

## 8. Кто от кого зависит

```text
community / rank / preset
          │
          ▼
level.spawn ST ──► se_smart_terrain ──► gulag (capacity, state, jobs)
          │                                   │
          │                                   ├─ job.prior / state / idle
          │                                   ├─ patrol path / active scheme
          │                                   └─ restrictions / online cond
          ▼
NPC m_smart_terrain_id ◄── brain.select_task() ◄── enabled/suitable
          │
          ├─ job assignment (distance, priority)
          ├─ task path (CALifeSmartTerrainTask)
          └─ stay_end / death / elimination → unregister → new ST later

respawner ──create──► NPC ──brain.update──► ST (или release)
```

- **Сообщество/ранг** ограничивают, какой ST вообще может принять NPC.
- **capacity** ограничивает число одновременно занятых мест.
- **job.prior** определяет, кто получит работу первым.
- **state** определяет, какие работы вообще доступны (день/ночь/тревога).
- **patrol paths** определяют, куда NPC пойдёт и что будет делать.
- **restrictors** не дают выйти за пределы зоны job.
- **stay_end** заставляет NPC менять дислокацию, даже если job не закончена.
- **death/elimination** временно блокируют ST, чтобы мир не спавнился мгновенно.

## 9. Что делает мир живым

1. **Респавн вне зоны видимости** — игрок не видит появления NPC.
2. **Смена ST по stay_end** — группы переходят между лагерями/логовaми.
3. **Приоритеты job** — в лагере одновременно есть кашевары, патрули,
   часовые, спящие; состав меняется.
4. **Состояния** — день/ночь/тревога меняют набор job (Escape blockpost,
   bar).
5. **Эксклюзивные NPC** — сюжетные персонажи не вытесняются обычными.
6. **Смерть и elimination** — после зачистки точка «остывает» 2–4 часа,
   затем снова оживает.
7. **Респавнеры предметов** — ящики/нычки привязаны к ST и появляются при
   первом job.
8. **Сюжетные задачи `olr_ai_tasks`** — перекрывают обычную job: NPC может
   уйти по сюжетному пути, а не сидеть в лагере.

## 10. Что есть, но используется слабо / не используется

| Механизм | Состояние |
|---|---|
| `duration` / `duration_end` | читается и сохраняется, но в `update()` не проверяется; фактически не ограничивает жизнь гулага |
| `min_count` у респавнера | валидируется, но цикл доспавна до `min_count` закомментирован; на runtime не влияет |
| `simMaxCount` (глобальные лимиты популяции) | таблица есть, проверки в `se_respawn:create()` закомментированы |
| `respawn_radius` | в текущих конфигах не задан; все респавнеры работают только офлайн |
| `population_locked` | флаг и `lock_population()` есть, но вызовов в игровых скриптах нет |
| `state_switch_0/1` для general_lager/lair | ключи не заданы, состояние всегда 0 |
| `preset` в ST-конфигах | не задан; работает пресет по имени уровня |
| `ENABLE_SPOTS_STALKERS/MUTANTS/SMARTS/RESPAWN` | все `false` по умолчанию; debug-метки на карте выключены |
| `ENABLE_SOME_SPOTS_FROM_SMARTS` | `false`; обновление меток NPC от ST отключено |
| `smart_covers.script` | набор старых cover-описаний; в текущей ST-логике не является обязательным |
| `smart_terrain` map spots (`alife_presentation_smart_on/off`) | включаются только при `sim_statistic.show_smart_spot = true`; по умолчанию выключены |

Это не «баги»: часть механик оставлена как заготовка/диагностика. Но при
балансировке полезно знать, что `duration` и `min_count` не дают того
эффекта, который можно ожидать по названию.

## 11. Диагностика в игре

В консоли/скриптах доступны:

- `smart_terrain.stat()` — сводка по всем ST: jobs, available jobs, occupied;
- `smart_terrain.log_smart_spots()` — текстовый лог точек ST;
- `sim_statistic.log_npc_spots()` — лог NPC-метк;
- `sim_statistic.log_respawn_spots()` — лог респавнеров;
- `sim_statistic.log_all_spots()` — всё сразу;
- `sim_statistic.set_all_smarts(true)` / `false` — включить/выключить
  map spots смарт-террейнов;
- `sim_statistic.set_all_stalkers(true)`, `set_all_monsters(true)`,
  `set_all_respawns(true)` — аналогично для NPC/монстров/респавнеров.

По умолчанию все `ENABLE_SPOTS_*` выключены (`_g.script`), поэтому метки не
создают лишнюю нагрузку. Для отладки конкретного ST полезно посмотреть
`se_smart.idle_end`, `gulag.state`, `gulag.population`, `gulag.capacity`.

## 12. Как добавить или изменить ST

1. Поставить Smart Terrain в Level Editor, задать имя и custom data.
2. В custom data указать `#include` на конфиг в `config/scripts/smart/` или
   прописать `[smart_terrain]` inline.
3. Задать `type`, `capacity`, `communities`, `stay`; при необходимости —
   `respawn`, `cond`, `preset`.
4. Создать patrol-пути с префиксом имени ST:
   `<ST>_kamp_1`, `<ST>_sleep_1`, `<ST>_walker_1_walk`, `<ST>_patrol_1_walk`,
   `<ST>_guard_1_walk`, `<ST>_home_1`, `<ST>_raid_1` — какие есть, те и
   попадут в job.
5. Проверить, что `type` известен в `gulag_tasks.loadStates()` и в одном из
   `gulag_*.script`; иначе будет `abort("unrecognized gulag's type")`.
6. Пересобрать `level.spawn` и проверить `smart_terrain.stat()` в игре.
7. Если ST должен доспавнивать предметы/ящики, создать отдельный `respawn`
   и указать его имя в `respawn = ...`; он вызовется при первом job.

## 13. Что показывает graph_viewer

### 13.1. Архитектура «базиса»

Инструмент разбит на независимые слои, чтобы новый формат можно было
добавить, не переписывая UI. Если `game.graph` отсутствует, он читается из
chunk 4 глобального спавна (`CALifeSpawnRegistry::load`), как в оригинальной
игре и модах, где граф зашит в all.spawn.

| Слой | Файл | Ответственность |
|---|---|---|
| пути | `core/paths.py` | поиск gamedata, `game.graph`, `level.ai`, `level.spawn`, `spawns/*.spawn` |
| гейм-граф | `core/game_graph.py` | вершины/рёбра, уровни, AI-заголовки |
| глобальный спавн | `core/all_spawn.py` | *.spawn: чанки, M_SPAWN, STATE, graph_id, встроенный game graph (chunk 4) |
| level.spawn | `core/smart_terrain.py` | fallback-парсер объектов, ST/респавнеры, LTX-секции |
| API | `server.py` | `/api/*`, классификация спавн-объектов, кэш текстур |
| UI | `web/` | вкладки, слои, маршруты, tooltip |

`_spawn_records()` в `server.py` — точка расширения: любой новый формат
спавна должен вернуть записи с полями `section`, `name`, `pos`, `level`,
`custom`; после этого ST/респавнеры и слои спавн-объектов работают без
изменений. `_classify_spawn()` сначала ищет секцию в конфигах и смотрит на
`$spawn`-путь (`outfit/...`, `weapons/...`, `monsters/...`, `zones/...`),
а префиксы имён использует только как fallback. Поэтому костюм
`novice_outfit` попадает в «костюмы», а не в «прочее»; для нестандартного
мода достаточно добавить/поправить `$spawn`-путь или расширить fallback.

### 13.2. Что показывает UI

Инструмент (`graph_viewer`) добавляет слой ST поверх
общей карты и просмотра уровня:

- стартовый режим — **«Общая карта»** без выбранного уровня; клик по
  подписи уровня открывает **«Просмотр уровня»**;
- вкладки: **Общая карта**, **Просмотр уровня**, **Все графы**,
  **Карта уровней** (топология), без отдельной вкладки AI-сетки;
- все переключатели собраны в панели **«Слои»** с раскрывающимися
  подразделами: «Уровень», «Карта», «Гейм-граф», «AI-сетка»,
  «Смарт-террейны», «Респавнеры», «Спавн-объекты». Рядом с названием
  показывается состояние вкл/выкл;
- AI-сетка доступна только в подробном просмотре уровня;
- 261 точка ST: круг — лагерь, ромб — логово, фиолетовый — особый ST;
  легенда рисуется в правом верхнем углу и включает также граф/spawn;
- ST и респавнеры показываются и на общей карте, и в просмотре уровня;
  по умолчанию оба слоя выключены;
- 97 точек респавнеров, отдельный переключатель подписей; при наведении
  краткая карточка (имя, уровень), полные данные и прочитанный
  `config/...ltx` — в инспекторе;
- при включённых подписях вершин на общей карте показываются переходные
  граф-поинты с именем и целевой локацией, а при отсутствии имени — `v<ID>`;
  на близком масштабе выводятся и обычные вершины. Если гейм-граф выключен,
  наведение и клик по скрытым вершинам не перехватываются;
- специальные ST («янтарные зомби», блокпосты и т.п.) сведены в одну
  категорию **«особый смарт-террейн»**;
- панель **«Геймдата»** — смена пути без перезапуска, с перечитыванием
  `game.graph`, конфигов и текстур;
- панель **«Смарт-террейны»** находится внутри **«Симуляции и маски»**:
  маска нужна только для маршрута, ST-маршрут тоже относится к симуляции;
- слой **«Спавн-объекты»** читает выбранный файл `gamedata/spawns/*.spawn`
  (fallback — `level.spawn`) и показывает предметы, сталкеров, монстров,
  костюмы, оружие, патроны, артефакты, зоны, рестрикторы, переходы, декор,
  свет и технику; классификация по `$spawn`-пути секции;
- «миникарты» накладывают подробные текстуры локаций поверх глобальной
  карты, «подземные» показывают indoor-уровни отдельной колонкой;
- миникарта уровня включена по умолчанию; гейм-граф, ST, респавнеры и
  спавн-объекты — выключены;
- инспектор вынесен наверх и показывает не только вершину, но и ST,
  респавнер и spawn-объект; для ST и респавнера он также читает
  `config/...ltx` и показывает содержимое под именем файла;
- подписи уровней/ST/респавнеров/spawn-объектов включаются отдельно,
  размер общий (панель «Размеры элементов»);
- маршрут строится по гейм-графу от ближайшего граф-поинта стартового ST
  до ближайшего граф-поинта цели; маска существ учитывается;
- слой можно отключить вместе с глобальной картой и миникартами, чтобы
  остались только графы.

Для spawn-объектов при наведении показывается краткая карточка:
категория, секция и имя. Полные данные — в инспекторе: все 13 флагов
состояния `CSE_ALifeObject` с пометкой `true`/`false` и пояснением,
`flOfflineNoMove` (`true` — объект не перемещается в оффлайне),
story id и custom data в самом конце. Выбранный объект подсвечивается на
карте. Флаги пакета `M_SPAWN` не выводятся. Если в custom data есть
`cfg = <path>`, файл читается относительно `gamedata/config` (выход за
пределы запрещён) и показывается под своим именем.

Пример: `esc2_st_fox_place` → `esc_farm_lager` (Escape) — 22 вершины,
≈750 м, оба ST — `general_lager`. Для межлевельного перехода выберите,
например, ST на Escape и ST на Dead City: путь пройдёт через переходы
гейм-графа.

Ограничения модели:

- это маршрут по **гейм-графу**, а не по AI-сетке шагов;
- не моделируются job-приоритеты, `stay_end`, restrictors и состояния
  гулага;
- точки ST сопоставлены с ближайшим граф-поинтом (до ~51 м), поэтому
  начало/конец маршрута — приближение;
- респавнеры показаны как точки, но их таймеры и вероятности не
  симулируются.

## 14. Проверка

```bat
python -m unittest discover -s graph_viewer\tests -p "test_*.py" -v
```

Тесты проверяют:

- 261 ST и 97 респавнеров;
- `esc_blokpost`: `type = esc_blokpost`, `capacity = 10`;
- `esc2_blockpost_soldier_respawn`: `max_count = 10`,
  `sim_respawn_soldier_regular`;
- распределение `general_lair` / `general_lager`;
- что у каждого ST есть ближайший граф-поинт, а у каждого респавнера —
  непустой список spawn-секций.

## 15. Ссылки на код

| Файл | Что смотреть |
|---|---|
| `gamedata/scripts/smart_terrain.script` | `read_params`, `enabled`, `suitable`, `register_npc`, `task`, `update`, `on_death` |
| `gamedata/scripts/bind_smart_terrain.script` | биндер ST, blowout kill monsters |
| `gamedata/scripts/xr_gulag.script` | `gulag:load_jobs`, `updateJob`, `setJob`, `beginJob`, `set_restrictions`, `check_elimination` |
| `gamedata/scripts/gulag_tasks.script` | `loadJob`, `loadStates`, `loadLtx` |
| `gamedata/scripts/gulag_general.script` | динамические job лагерей/логов, `load_states`, `checkStalker/Monster` |
| `gamedata/scripts/gulag_escape.script` | день/ночь/тревога, статические job Escape |
| `gamedata/scripts/gulag_bar.script` | баровские гулаги, состояния/приоритеты |
| `gamedata/scripts/se_respawn.script` | `se_respawn:create/spawn/execute/update`, `idle_spawn` |
| `gamedata/scripts/bind_respawn.script` | биндер респавнера |
| `gamedata/scripts/smart_terrain_params.script` | stay-интервалы, пресеты |
| `gamedata/scripts/olr_ai_tasks.script` | сюжетные задачи, перекрывающие job |
| `gamedata/scripts/olr_offline_walk.script` | список офлайн-ходящих NPC |
| `gamedata/config/misc/smart_terrain.ltx` | базовый класс ST и stay-времена |
| `gamedata/config/misc/respawn.ltx` | базовый класс респавнера |
| `gamedata/config/misc/gulag_tasks.ltx` | include-корень гулагов |
| `gamedata/config/misc/smart_terrain_presets.ltx` | пресеты рангов по уровням |
| `engine/xray/xrGame/alife_monster_brain.cpp` | `select_task`, `process_task`, интервал выбора |
| `engine/xray/xrGame/stalker_alife_task_actions.cpp` | переход по game path, затем level path |
| `engine/xray/xrGame/alife_smart_terrain_task_inline.h` | `CALifeSmartTerrainTask` |
| `engine/xray/xrGame/xrServer_Objects_ALife.h` | `CSE_ALifeSmartZone` и виртуальные `enabled/suitable/task` |
| `engine/xray/xrGame/alife_spawn_registry.cpp` | загрузка all.spawn: header/spawn graph/artefacts/patrol/game graph |
| `engine/xray/xrGame/graph_abstract_inline.h` | сериализация spawn graph |
| `engine/xray/xrGame/server_entity_wrapper.cpp` | M_SPAWN/M_UPDATE пакеты в графе спавна |
| `engine/xray/xrGame/xrServer_Object_Base.cpp` | `CSE_Abstract::Spawn_Write/Read` |
| `engine/xray/xrGame/xrServer_Objects_ALife.cpp` | `CSE_ALifeObject::STATE_Write/Read`, graph id, custom data |
| `engine/xray/xrGame/xrServer_Objects_ALife_Monsters.cpp` | trader-префикс состояния сталкеров |
| `gamedata/config/alife.ltx` | `switch_distance`, `time_factor`, `objects_per_update` |
