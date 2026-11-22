# OLR: AI и навигация

| Документ | О чём |
|---|---|
| [graph_point_masks.md](graph_point_masks.md) | Маски граф-поинтов, A\* по гейм-графу, односторонние связи, разбор Припять→Dead City и варианты фикса |
| [level_map_layout.md](level_map_layout.md) | Раскладка уровней на карте PDA: `game_maps_single.ltx`, `bound_rect`/`global_rect`, DDS-текстуры, атлас стрелок AI-сетки |
| [smart_terrains_and_respawns.md](smart_terrains_and_respawns.md) | Смарт-террейны, гулаги, job-приоритеты, респавнеры, день/ночь/тревога, связь с гейм-графом и моделью мира |
| [original_trilogy.md](original_trilogy.md) | Поддержка SoC/CS/CoP: fsgame, встроенный game.graph, all.spawn версий 118/124/128, level.ltx, имена граф-поинтов, отличия ST и заселение через sim_board |
| [mod_compatibility.md](mod_compatibility.md) | Проверка модов на тестовых копиях: только собственные данные мода, без подмешивания базовой игры; результаты и ограничения |

## Инструмент

`graph_viewer` — визуализация гейм-графа и AI-сетки,
пресеты масок, симуляция пути и разбор `one-way cut`, слой смарт-террейнов
и респавнеров на карте мира, маршрут ST → ST, спавн-объекты из
`*.spawn`/`level.spawn`. Поддерживает моды и оригинальную
трилогию SoC/CS/CoP (см. `original_trilogy.md`).
Запуск: `python graph_viewer\main.py`.

## Правило обновления

При изменении `terrain`-секций существ, логики `CGamePathManager` /
`CGameLocationSelector`, AI-сетки уровней или формата `game.graph`
обновляйте `graph_point_masks.md`. При изменении ST/гулагов/респавнеров
(`smart_terrain.script`, `xr_gulag.script`, `se_respawn.script`,
`gulag_*.script`, `config/scripts/smart/**`) обновляйте
`smart_terrains_and_respawns.md`. Указывайте имена вершин, граф-поинтов и
функций, а не только номера строк: номера быстро устаревают.
