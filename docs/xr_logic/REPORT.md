# Отчёт о работе: XR Logic Encyclopedia + Lab

**Дата:** 2026-11-28.
**Репозиторий:** `Q:\OLRDev\tools\stalker_tools`.
**Источники:** `OLR` HEAD `29a551c23` + рабочее дерево; `olr_engine` HEAD `55fbe766`.
**Правило документа:** append-only; история и старые числа остаются в `JOURNAL.md` и блоках `Обновление`.

> **Актуальные цифры — в разделах 11–12:** 90 диагностик корпуса (67 P1, 23 P2, 0 P0), 73 теста, 80/80 карточек, 1679 AI-путей, 1658 spawn-объектов.

---

## 1. Краткий итог

Сделаны три вещи:

1. **Энциклопедия XR Logic** в `docs/xr_logic/` — движок, `xr_logic`, condlist, жизненный цикл, реестр, каталог схем, корпус LTX, rulebook, примеры, глоссарий, справочник всех 80 схем.
2. **Лаборатория `xr_logic_lab`** — CLI + локальный web UI для проверки, симуляции и графа LTX-схем.
3. **Отчёт и план дальнейших работ** — этот файл.

Основной объект — **`gamedata/config/scripts/**/*.ltx`**, а не Lua-скрипты. Lua используется как источник метаданных; команда `lua` в CLI — вспомогательная.

---

## 2. Что именно изучено

- `CGameObject` / `CScriptBinder`: порядок `reload → reinit → load → net_spawn → update`.
- `CActionPlanner`, `property_evaluator`, `action_base`, `world_property`, callbacks, save/load.
- `xr_logic`: `configure_schemes`, `activate_by_section`, `enable/disable_generic_schemes`, `issue_event`, `try_switch_to_another_section`, `parse_condlist`, `cfg_get_*`, `pstor`, `initialize_obj`.
- `modules.script` и `_g.script`: 80 активных схем, 79 файлов, 4 закомментированные регистрации.
- `config/scripts`: 1192 LTX, 1072 `active`, 31 реально используемая схема.
- Схемы: stalker (walker, remark, kamp, camper, patrol, meet, wounded, …), mobile, item, restrictor, heli.
- Движковые ограничения: stalker `update` идёт через planner `execute`; mobile может дважды вызвать `update` при surge; restrictor обновляется раз в ~200 мс.

---

## 3. Что сделано в коде

```text
xr_logic_lab/
├── main.py          CLI: validate, registry, summary, simulate, graph, examples, diff, external, lua, serve
├── server.py        HTTP API + UI
├── core/
│   ├── ltx.py       CP1251/UTF-8 LTX-парсер + #include
│   ├── registry.py  80 схем, поля, методы, ID
│   ├── condlist.py  парсер condlist
│   ├── validator.py XL001–XL059
│   ├── scheme_rules.py XL040–XL056
│   ├── simulator.py детерминированные переходы
│   ├── graph.py     граф состояний
│   ├── corpus.py    поиск примеров схем + кэш
│   ├── resolve.py   разворот [logic] cfg
│   ├── paths.py     опциональная проверка AI-путей
│   ├── external.py  чтение scripts_audit JSON
│   └── lua_check.py вспомогательная Lua-проверка
├── ui/              LTX-редактор с подсветкой, диагностика, трассировка, SVG-граф, мануал
└── tests/           53 теста
```

### Возможности

- `validate` — одиночный файл или весь `config/scripts`; `--paths-json`.
- `summary` — группировка по rule/severity/file.
- `simulate` — infos, signals, timers, dist, zones, `~N`, эффекты.
- `graph` — узлы/рёбра/missing/unreachable; SVG в UI.
- `examples` — реальные LTX для схемы.
- `diff` — unified diff двух LTX.
- `external` — чтение `scripts_audit/ltx_audit.json` (отдельно от core).
- `serve` — web UI на `127.0.0.1`.
- `lua` — вспомогательная проверка Lua-модуля.

### UI

- слева дерево `config/scripts` (папки/файлы) и отдельная вкладка «Схемы»;
- выбор LTX автоматически запускает проверку, трассировку и граф;
- центр: описание схемы + редактор с подсветкой LTX и ошибочных строк;
- справа: ошибки, трассировка, SVG-граф (всё сразу); клик по ошибке/узлу переводит к строке;
- вкладка «Схемы» — отдельный мануал из Markdown с подсветкой кода;
- кнопка «XL-коды» открывает расшифровку диагностик.

![XR Logic Lab](../assets/screenshots/xr_logic_lab.jpg)

---

## 4. Текущие результаты

### 4.1. Реестр

- 80 активных `load_scheme`;
- 79 уникальных файлов (`meet`/`actor_dialogs` делят `xr_meet.script`);
- 0 missing;
- 4 закомментированные: `reactions`, `ph_camera`, `heli_attack`, `sr_blow_hide`.

### 4.2. Корпус

- 1192 LTX;
- 1072 `[logic] active`;
- 31 схема реально выбирается через `active`;
- топ: `sr_idle` 408, `walker` 179, `remark` 121, `ph_idle` 62, `mob_walker` 48, `ph_door` 47.

### 4.3. Диагностика

**64 диагностики**: 44 P1, 20 P2.

| Rule | Кол-во | Суть |
|---|---:|---|
| XL009 | 42 | `combat_ignore_*` в `[logic]` игнорируются |
| XL035 | 7 | недостижимое состояние |
| XL056 | 7 | `danger` ссылается на отсутствующую секцию |
| XL010 | 4 | дубликат ключа |
| XL018 | 3 | `on_info2` без `on_info` |
| XL054 | 1 | отрицательная `sr_psy_antenna` intensity |

### 4.4. Тесты

```powershell
python -m unittest discover -s xr_logic_lab\tests -v
```

**53 теста — OK.**

### 4.5. Проверки

- `mil_toad.ltx`: симуляция `on_timer=5000` → переход на 5000 мс.
- `swa_stalker_bullfrog.ltx`: `on_info={+pogo_medzalupa_start}` → `walker2`.
- `mil_toad.ltx`: граф 34 узла, 71 ребро, 0 unreachable.
- `mil_toad.ltx`: API-загрузка 8485 символов, `cp1251`.
- `/api/files` — 1192 файла.

---

## 5. Ключевые находки

1. **21 файл** с `combat_ignore_cond`/`combat_ignore_keep_when_attacked` в `[logic]` — поля не применяются, `cfg_get_overrides` читает активную секцию.
2. **3 файла** с `on_info2` без `on_info` — поле не читается:
   - `cit_sr_psy_zone_intelligent_bog_2.ltx`;
   - `esc_rupor.ltx` (2 места).
3. **4 дубликата ключей**:
   - `bar_stalker_snitch.ltx` (`no_rotate`);
   - `esc_military_commander_controller.ltx` (`danger`);
   - `pri_monolith_unknown.ltx` (`combat_ignore_cond`, 2 секции).
4. **7 недостижимых состояний**, например `esc_stalker_toad_guard_1.ltx` (`walker2` — переход закомментирован), `ros_stalker_corpse_force.ltx` (`ph_idle` не используется).
5. **7 `danger`-секций отсутствуют**, например `gar_stalker_artifact_scene.ltx` (`danger_condition@scout`), `yan_scientist_junior_assistant.ltx` (`danger_ignore`).
6. **`gulag_activate`** из шапки `xr_logic.script` — мёртвый контракт, не реализован.
7. **`sr_sleep`** фактически отключён: `type/dream_prob/cond` закомментированы.
8. **`meet`/`wounded`** пороги должны быть убывающими (far→near), иначе `get_key_from_distance` выбирает не то.
9. **`sr_psy_antenna`** диапазон LTX — 0..10000 (умножение на 0.01).

---

## 6. Ограничения

- Нет запуска игры; все выводы статические.
- Нет разворота `cfg`/`#include`/spawn custom data.
- Нет проверки AI-путей (`patrol_path_exists`) — для этого нужны данные уровня.
- Нет полной модели planner/action ID.
- `XL035`/`XL056` — P2, возможны ложные срабатывания из-за Lua/cfg.
- Lua-проверка вспомогательная, не развивалась как основной сценарий.
- UI не сохраняет пользовательские сценарии на сервере (только localStorage).

---

## 7. `scripts_audit`: рекомендация

**Не импортировать в ядро.** Это отдельный аудит Lua-скриптов; его `audit_ltx.py` проверяет только `active` и `module.func`, что уже покрыто. Возможен позже отдельный адаптер `--external-findings` для вкладки «Внешний аудит», но не как P0/P1-правила.

---

## 8. Что ещё можно сделать

Подробные планы по каждому пункту: [ROADMAP.md](ROADMAP.md).

### Уже сделано в этом проходе

- Справочник всех 80 схем (`15_scheme_reference.md`).
- `#include` и `[logic] cfg`.
- XL057/XL058/XL059 (типы, cfg, AI-пути по внешнему JSON).
- `examples`, `diff`, `external`, `run_xr_logic_lab.cmd`, `check_xr_logic_lab.cmd`.
- Экспорт диагностики/трассы/графа из UI удалён по запросу.
- Кэш корпуса для `examples`.

### Осталось

1. Глубокие смысловые карточки всех 80 схем (метаданные уже есть; нужны ручные разборы `follower`, `heli_hunter`, `rest`, `ai_*`, `xrs_*`, `ph_gate`, `sr_*`).
2. Проверка AI-путей по реальным данным уровня: сейчас XL059 работает только с внешним JSON; нужен экспорт из `graph_viewer`/all.spawn.
3. Spawn custom data и динамические `gulag_tasks`.
4. Визуальный редактор состояний (добавить/удалить/перетащить).
5. Сохранение сценариев симуляции на сервере (сейчас только экспорт).
6. XL027 (action/evaluator ID) и XL026 (события).
7. Вкладка «Внешний аудит» в UI (CLI `external` уже есть).
8. Проверка ссылок на звуки/анимации/диалоги.
9. Проверка `danger_condition.ignore_types`.
10. Больше golden-тестов на реальных файлах.

---

## 9. Как проверить

```powershell
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata registry
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata summary
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata validate
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata examples walker --limit 5
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata diff --a <ltx1> --b <ltx2>
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata external --file <scripts_audit>/data/ltx_audit.json
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata simulate --file <ltx> --infos foo --steps 5 --dt 1000
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata graph --file <ltx>
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata serve --port 8765
python -m unittest discover -s xr_logic_lab\tests -v
check_xr_logic_lab.cmd Q:\OLRDev\OLR\gamedata
```

`gamedata` не изменяется: всё чтение read-only.

---

## 10. Итог

Каркас энциклопедии и лаборатории готов. Уже сейчас можно:

- открыть реальную LTX-схему;
- проверить её на 30+ правил;
- увидеть граф состояний;
- прогнать переходы;
- найти мёртвые состояния, дубликаты и игнорируемые поля.

Дальше — смысловая глубина по оставшимся схемам, AI-пути по реальным данным, spawn custom data и визуальный редактор состояний.


---

## 11. Обновление 11 — 2026-11-28 — полный проход по планам

### 11.1. Что сделано

- **AI-пути по реальным данным.** `core/paths.py` читает `all.spawn` chunk 3; загружено **1679** имён. XL059 теперь проверяет реальные пути, а не только внешний JSON. Поддержан gulag-префикс `<smart_terrain>_<path>`.
- **Spawn custom data.** `core/spawn_data.py` разбирает `spawns/olr.spawn`: **1658** объектов с `[logic]`, **1067** уникальных logic-блоков. Добавлены CLI `spawn`, API `/api/spawn` и вкладка **Spawn**.
- **Визуальный редактор.** `core/editor_model.py` + `/api/edit`: добавление/удаление/переименование состояний, добавление переходов, изменение поля, diff до применения. Запись в gamedata не выполняется.
- **XL026/XL027.** XL026 ловит generic-событие, не поддерживаемое stype (на корпусе — 1: `yan_helicopter_1.ltx`, `on_death` у `stype_heli`). XL027 сверяет action/evaluator ID с `xr_actions_id.script`/`xr_evaluators_id.script`.
- **Внешний аудит.** `/api/external` + кнопка **Аудит**; читает `ltx_audit.json`, не смешивает находки с P0/P1.
- **Ссылки на ресурсы.** `core/resources.py` индексирует звуки, анимации и диалоги; XL061/XL062.
- **`ignore_types`.** XL060 проверяет значения `danger_condition.ignore_types`.
- **Deep cards.** Все **80/80** схем имеют summary/how/usage/notes; 36 curated + 44 deep cards.
- **Golden-тесты.** 5 файлов закреплены в `test_golden.py`; всего **63 теста**.

### 11.2. Актуальные результаты

| Проверка | Значение |
|---|---:|
| LTX в `config/scripts` | 1192 |
| Диагностики корпуса | 90 |
| P0 / P1 / P2 | 0 / 67 / 23 |
| XL009 | 42 |
| XL059 | 22 |
| XL035 | 7 |
| XL056 | 7 |
| XL010 | 4 |
| XL018 | 3 |
| XL061 | 3 |
| XL026 | 1 |
| XL054 | 1 |
| Spawn-объекты с `[logic]` | 1658 |
| Уникальные spawn logic | 1067 |
| Spawn-диагностики | 93 (23 P0, 49 P1, 21 P2) |
| AI-пути | 1679 |
| Тесты | 63 OK |

### 11.3. Новые реальные находки

- 22 `path_*` не найдены в `all.spawn` (например `med_patrol`, `sar_camper_walk`, `pri_monolith_sniper_3_walk`).
- 3 `snd`-темы не найдены в индексах: `cit_jail_guard_sneer` (2 файла), `gar_dm_bandit_demand` (1 файл).
- 1 generic-событие не подключено: `on_death` у вертолёта `yan_helicopter_1.ltx`.
- 23 spawn P0 — отсутствующие `cfg`-файлы; это отдельный отчёт, не корпус.

### 11.4. UI

- вкладка **Spawn** — поиск и загрузка custom data;
- кнопка **Проверить всё** (корпус) — все 1192 LTX, таблица диагностик, переход к файлу;
- кнопка **Редактор** — состояния, переходы, diff, применение;
- кнопка **Аудит** — внешний JSON;
- карточка схемы показывает AI-пути и размеры индексов;
- подсветка LTX, клик по ошибке/узлу, SVG-граф с перетаскиванием.

### 11.5. Ограничения

- Редактор пока не пишет файл на диск: только меняет текст в браузере. Это сознательно, gamedata read-only.
- Spawn P0 могут быть runtime-динамическими cfg; нужна ручная проверка.
- XL059 может давать ложные срабатывания для путей, создаваемых Lua; отключается `--no-paths`.
- Индекс анимаций проверяет только `remark`; `mob_remark`/`ph_*` используют другие наборы анимаций.


### 11.6. Скриншоты

![XR Logic Lab](../assets/screenshots/xr_logic_lab.jpg)

![Spawn custom data](../assets/screenshots/xr_logic_lab_spawn_cfg.jpg)

![Редактор состояний](../assets/screenshots/xr_logic_lab_editor.jpg)


---

## 12. Обновление 12 — 2026-11-28 — UX, gamedata, редактор файлов

- добавлен выбор **gamedata** при запуске и кнопка смены пути;
- «Проверка корпуса» переименована в **«Проверка схем»**, результаты — в постоянной вкладке **Ошибки**;
- кнопки **Новый / Загрузить / Сохранить** у редактора; сохранение только по явной команде;
- таблица полей: **204/204** поля с описанием и пояснением типов;
- граф свободно панорамируется, есть зум и сброс; клик по узлу выделяет секцию;
- подсветка `{infop}`/`%effect%`; подсказки и клик по функциям `xr_conditions`/`xr_effects` и инфопорциям;
- spawn: показ cfg-файла под custom data;
- убраны краткие описания из верхней панели, AI-статистика перенесена вниз графа;
- OLR-схемы помечены `OLR custom`; карточки `follower_agree`, `trade_agree`, `ai_tradings`, `trader`, `olr_hideout` переписаны по исходникам;
- UI-аудит удалён;
- трассировка и XL-коды открываются в модальном окне;
- **73 теста**, 90 диагностик корпуса.


### 12.1. Скриншоты UX-прохода

![Проверка схем: постоянная вкладка ошибок](../assets/screenshots/xr_logic_lab_check.jpg)

![Spawn: cfg под custom data](../assets/screenshots/xr_logic_lab_spawn_cfg.jpg)


---

## 13. Обновление 13 — 2026-11-29 — навигация, подсветка, русский UI

- Нумерация строк LTX-редактора.
- Граф: hover-подчёркивание узла, активный узел, подсветка всей секции, увеличенная панель деталей и кнопка «развернуть».
- Защита от выделения текста при перетаскивании графа.
- `cfg = ...` кликабелен; spawn с cfg показывает ошибки в cfg-блоке, а не в custom data.
- Сохранение больше не сбрасывает дерево/позицию просмотра.
- Ошибки в UI на русском; кнопка «XL-коды» показывает полный список 58 кодов с поиском.
- **73 теста**, 90 диагностик корпуса.


---

## 14. Обновление 14 — 2026-11-29 — ссылки на схемы внутри LTX

- Имена секций/схем в значениях и заголовках LTX стали кликабельными.
- Hover: подчёркивание + подсказка «Секция схемы».
- Click: выбор и подсветка всего блока `[section]`; graph node синхронизируется.
- Это работает для `active`, `on_info` target, `meet`, `danger`, произвольных state-секций.


### 16.1. GULAG

![GULAG job](../assets/screenshots/xr_logic_lab_gulag.jpg)


---

## 17. Обновление 17 — 2026-11-29 — GULAG UX

- Gulag jobs grouped by source file, nested inside expandable file groups.
- Original `[logic@job]` header preserved in the editor; analysis uses a hidden `[logic]` alias.
- Section references are clickable only inside LTX values, not on section headers themselves.


---

## 18. Обновление 18 — 2026-11-29 — Интерактивный граф

![Интерактивный граф](../assets/screenshots/xr_logic_lab_graph.jpg)

- **Развернуть** раскрывает граф на всё окно; **Свернуть** / `Esc` возвращают карточку. Клик по узлу не сворачивает граф.
- Масштаб: колесо мыши, `−` / `+`, **По размеру**, **Сброс**. Фон перетаскивается, узлы двигаются вручную.
- Helper-секции без исходящих рёбер (`danger_condition`, `wounded`, `death`) стоят правее всех ссылающихся состояний, поэтому сходящиеся пути видны сразу; barycenter-сортировка уменьшает пересечения.
- Выбранный узел подсвечивает свои рёбра, а панель деталей перечисляет входящие источники и поля.
- 74 теста; 90 диагностик основного корпуса; GULAG — 8 P2, 0 P0/P1.


---

## 19. Обновление 19 — 2026-11-29 — Перетаскивание узлов

- Исправлено исчезновение узла при подъёме выше исходной области SVG: `overflow: visible`.
- Узел обрезается только видимой областью карточки графа, а не старым `viewBox`.
- **По размеру** учитывает перемещённые узлы.
- 74 теста.


---

## 20. Обновление 20 — 2026-11-29 — вложенные схемы

![Карточка danger](../assets/screenshots/xr_logic_lab_danger.jpg)

- Новый справочник [16_nested_schemes.md](16_nested_schemes.md): generic-схемы,
  helper-секции и порядок их подключения.
- `danger_condition` разобран по исходнику `xr_danger.script`: 11 полей,
  defaults, радиусы в метрах, инерция, `ignore_types`, фильтры evaluator.
- В карточках UI появился блок «Подробно»; `danger` показывает таблицу
  `danger_condition`.
- `stype_mobile` — **мутанты**, не «mobile»; исправлены подписи в UI.
- 77 тестов; корпус 90 диагностик, GULAG 8 P2.


---

## 21. Обновление 21 — 2026-11-29 — туториалы и сверка

- Новый [17_tutorial_crosscheck.md](17_tutorial_crosscheck.md): 63 ссылки
  на неофициальные туториалы, правила использования и сверка с OLR.
- Подтверждены флаги путей `a/p/s/sig/t/syn/sigtm`; `path_end` в OLR не
  найден.
- Зафиксированы отличия `danger` (150/150 в OLR) и отсутствие
  `danger_expiration_time`/общего `danger_inertion_time`.
- `sniper` — флаг `camper`; `zoneguard`/`sr_silence`/`sr_robbery`/`ph_heavy`
  в реестре OLR отсутствуют.
- Сканер реестра теперь видит прямые `ini:r_string`/`ini:line_exist`.
- Подробные блоки в карточках `walker`, `camper`, `remark`, `mob_*`,
  `sr_sound`, `sr_timer`, `sr_teleport`, `ph_door`, `ph_gate`.
- 82 теста; 90 диагностик корпуса, GULAG 8 P2.


---

## 22. Обновление 22 — 2026-11-29 — 80/80 карточек

- Все 80 зарегистрированных схем получили подробный блок `details`.
- Добавлены разборы stalker-движения, OLR-сервисов, мутантов, `ph_*`,
  `fx_sound`, `heli_move` и всех `sr_*`.
- Исправлены неточности: `sr_subtitle` (секунды), `sr_zone_dead`
  (миникарта/ПДА/батареи), `sr_particle` (mode 1/2), `sr_sleep` (отключён).
- 82 теста; 90 диагностик корпуса, GULAG 8 P2.


---

## 23. Обновление 23 — 2026-11-29 — картинки документации

- Исправлен 404 для `/assets/screenshots/xr_logic_lab_danger.jpg`.
- Сервер отдаёт `docs/assets` по `/assets/` и `/docs/assets/`.
- Проверено: HTTP 200, `Content-Type: image/jpeg`, 170830 байт.
- 82 теста.


---

## 24. Обновление 24 — 2026-11-29 — подробные карточки

- Все 80 схем получили tutorial-style описание: назначение, механика,
  поля/формат, пример и типичные ошибки.
- Средний размер блока `details` — около 900 символов; у сложных схем —
  несколько тысяч.
- Блок **Подробно** перенесён сразу под шапку карточки; короткие списки
  «Как работает» больше не дублируют его.
- 82 теста; 90 диагностик корпуса, GULAG 8 P2.


---

## 25. Обновление 25 — 2026-11-29 — управляемая трассировка

- Симуляция запускается вручную кнопкой **Начать**; **Сбросить** очищает
  результат.
- Изменение LTX или параметров автоматически сбрасывает устаревшую
  трассировку.
- Параметры разделены на основные (инфопорции) и «Параметры шага»
  (дистанция, шаги, шаг, видимость, зона, seed).
- Вывод понятнее: «Старт → финал», «переход», «без перехода ×N»,
  диапазоны времени, секции, эффекты; подряд идущие `no-match`
  группируются.
- 82 теста; 90 диагностик корпуса, GULAG 8 P2.
