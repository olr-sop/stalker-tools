# XR Logic Lab

Локальный анализатор схем XR Logic. Не запускает игру; gamedata читается автоматически, запись — только по явной кнопке «Сохранить».

## Что уже умеет

- читает `modules.script` и строит реестр схем (80 активных регистраций; 4 закомментированы);
- извлекает из схем поля `utils.cfg_get_*` (обязательные/опциональные);
- разбирает LTX (CP1251, секции, `key=value`, комментарии, наследование);
- проверяет `[logic] active`, цели переходов, обязательные поля, нумерацию `on_*`, condlist;
- проверяет функции `xr_conditions`/`xr_effects`;
- выводит диагностики P0/P1/P2 с rule ID;
- `summary` — сводка по rule/severity/file;
- `simulate` — детерминированный симулятор переходов (infos, signals, timers, dist, zones, `~N`, эффекты);
- `graph` — граф состояний LTX (узлы, рёбра, missing, unreachable);
- проверки форматов схем: `meet`/`wounded` (`dist|state@sound`), `sr_timer`, `sr_teleport`, `mob_camp`, `camper`, `ph_*`, `sr_sound`, `sr_psy_antenna`;
- `#include` и `[logic] cfg` разворот;
- `examples` — поиск реальных LTX по схеме;
- `lua` — вспомогательная проверка Lua-модуля (не основной сценарий).

## Запуск

```powershell
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata registry
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata validate --file Q:\OLRDev\OLR\gamedata\config\scripts\levels\military\mil_toad.ltx
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata validate
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata summary
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata gulag --list
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata gulag --job logic@esc_blockpost_patrol1
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata simulate --file <ltx> --infos foo,bar --dist 10 --steps 5 --dt 1000
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata graph --file <ltx>
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata examples walker --limit 5
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata serve --port 8765
```

Web UI: `http://127.0.0.1:8765/` — редактор LTX, диагностика, трассировка, список схем и полей.

`validate` без `--file` проходит по всем `config/scripts/**/*.ltx`.

## Тесты

```powershell
python -m unittest discover -s xr_logic_lab\tests -v
```

53 теста: condlist, registry, validator, simulator, graph, scheme rules, resolve, golden.

## Статус

Это первый вертикальный срез. Пока нет:

- веб-UI;
- симулятора переходов;
- графа состояний;
- полного набора правил (см. `docs/xr_logic/11_validation.md`).

План и правила: `docs/xr_logic/12_interactive_lab.md`, `docs/xr_logic/11_validation.md`.

## Известные ложные срабатывания

- `[logic]` с `info_enable`/`no_bind` — это лампы/машины, не XR Logic; пропускаются.
- Секции без признаков state-секции не считаются схемами.
- `cfg`/`#include`/динамические LTX пока не разворачиваются; цели могут быть ложными P1.


---

## Обновление 11 — 2026-11-28

Актуальное состояние (раздел «Статус» выше устарел: веб-UI, симулятор и граф уже есть).

- 80/80 схем с карточками; 73 теста.
- `summary` автоматически использует 1679 AI-путей из `all.spawn` и индексы звуков/анимаций/диалогов.
- 90 диагностик корпуса: 67 P1, 23 P2, 0 P0.
- `spawn` — проверка custom data из `all.spawn` (1658 объектов, 1067 уникальных блоков).
- XL026/XL027, XL059 (реальные пути), XL060 (`ignore_types`), XL061 (звук/диалог), XL062 (анимация).
- Web UI: вкладки Файлы/Схемы/Spawn, кнопки Проверить всё/Корпус/Редактор/Аудит/XL-коды,
  подсветка LTX, SVG-граф, трассировка, ручной редактор состояний с diff.
- `validate --no-paths` / `--no-resources` отключают соответствующие проверки.


---

## Обновление 12 — 2026-11-28

- `python -m xr_logic_lab serve --port 8765` без `--gamedata`: путь выбирается в UI.
- `POST /api/gamedata` — подключить/сменить gamedata.
- `POST /api/load` / `POST /api/save` — загрузка и сохранение `.ltx` по явной команде.
- `GET /api/symbol` — исходник функции `xr_conditions`/`xr_effects` или инфопорции.
- UI: вкладка **Ошибки**, кнопки Новый/Загрузить/Сохранить/Проверить, свободный граф, cfg-preview.
- 204 поля с описаниями, 73 теста.
- Аудит в UI удалён.


---

## Обновление 16 — 2026-11-29 — GULAG

- `gulag` CLI: `--list`, `--job`, `--include-templates`, `--json`.
- static `gulag_*.ltx`: 138 работ, 117 referenced, 21 template; synthetic `[logic]` per job.
- UI: вкладка **Gulag** с фильтром и graph/trace.
- 8 P2 на gulag (0 P0/P1); 73 теста.
- Dynamic LTX (`general_*`, `agr_u_bandits`) пока не генерируется.
