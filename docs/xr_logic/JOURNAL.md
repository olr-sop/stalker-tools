# Журнал исследования XR Logic

Формат: один шаг = один блок. Блоки только добавляются в конец. Внутри — команды, факты, ссылки, выводы и открытые вопросы.

---

## Шаг 0 — 2026-11-28 — снимок и инвентаризация

### Что сделано

- Найдены рабочие деревья:
  - `Q:\OLRDev\OLR` — gamedata и данные OLR;
  - `Q:\OLRDev\olr_engine` — исходники движка;
  - `Q:\OLRDev\tools\stalker_tools` — репозиторий документации/инструментов.
- Зафиксированы HEAD:
  - `OLR` — `29a551c23`, рабочее дерево изменено;
  - `olr_engine` — `55fbe766`.
- Зафиксированы хеши ключевых файлов:
  - `xr_logic.script` — 54 390 байт, 1546 строк, SHA-256 `6602d830c7d02eee6a576c17f2edd766b1fc669fba192bbc0df640ba5e05b2aa`;
  - `modules.script` — SHA-256 `7b06a3c6766404c569d8ec0ce4b0e001a4e57f738df781e0db1073b5dbc7f504`;
  - `xr_motivator.script` — SHA-256 `9a33dc4f16497dd814717f9042eb4083f440134a12448911a12d435df7b4de26`.
- Подтверждена кодировка: `gamedata/scripts/*.script` и `config/scripts/*.ltx` — Windows-1251. Чтение через Python `decode('cp1251')`, вывод в UTF-8.
- Подсчитано:
  - `gamedata/scripts` — 326 файлов;
  - `gamedata/config/scripts` — 1192 LTX-файла (включая подпапки);
  - `load_scheme` регистраций в `modules.script` — 91 (включая 4 записи без файла).

### Наблюдения

- В `modules.script` есть записи для `ph_camera`, `heli_attack`, `sr_blow_hide` — файлов нет. Это не «работающие» схемы, но их нужно описать как исторические/мёртвые.
- `config/scripts` — это не Lua, а LTX-машины состояний; в `AGENTS.md` это зафиксировано отдельно.
- Рабочее дерево `OLR` содержит незакоммиченный рефакторинг `refactor-explicit-scheme-wiring`: удалён `core.script`, добавлены явные `load_scheme` для `olr_hideout`, `trade_agree`, `ai_ladders`, `trader`.
- В `OLR/tools/scripts_audit` уже есть аудит `active` и script-хендлеров (`audit_ltx.py`), но он не моделирует condlist, обязательные поля, события и порядок вызовов.

### Открытые вопросы

- Как учитывать рабочее дерево, которое меняется: фиксировать снимок в каждом обновлении или ждать коммита?
- Нужно ли включать в энциклопедию «мёртвые» схемы (`ph_camera`, `heli_attack`, `sr_blow_hide`) отдельным разделом? Решено: да, с пометкой «не работает / файла нет».
- Нужно ли документировать `scripts_audit` как часть стенда или как отдельный инструмент? Пока — отдельный, со ссылкой.

### Следующий шаг

Прочитать `xr_logic.script` целиком и построить карту функций/контрактов.

---

## Шаг 1 — 2026-11-28 — `xr_logic.script` целиком

### Что сделано

Прочитан файл от начала до конца, 1546 строк. Выделены группы:

- **Публичный контракт в комментарии** (строки 7–105): список функций, которые разрешено вызывать из других скриптов.
- **Конфигурация и активация** (130–441): `configure_schemes`, `determine_section_to_activate`, `disable_generic_schemes`, `enable_generic_schemes`, `activate_by_section`.
- **Сброс generic-схем** (451–499): `reset_generic_schemes_on_scheme_switch`.
- **Storage и события** (501–577): `assign_storage_and_bind`, `subscribe_action_for_events`, `unsubscribe_action_from_events`, `issue_event`.
- **Condlist и переходы** (580–830): `pick_section_from_condlist`, `switch_to_section`, `try_switch_to_another_section`, `is_active`.
- **Парсер condlist** (830–1135): `parse_infop`, `parse_func_params`, `parse_condlist`, `cfg_get_*`.
- **Overrides** (1136–1199): `cfg_get_overrides`, `generic_scheme_overrides`.
- **Monster capture** (1201–1223): `mob_release`, `mob_capture`, `mob_captured`.
- **Save/load и pstor** (1225–1493): `save_logic`, `load_logic`, `pstor_*`, `save_obj`, `load_obj`.
- **Инициализация** (1495–1546): `get_customdata_or_ini_file`, `initialize_obj`.

### Ключевые факты

- `configure_schemes` читает `cfg` из секции `logic`; если `cfg` задан, рекурсивно переходит на внешний LTX. Это позволяет держать `[logic]` в spawn custom data, а состояния — в `config/scripts/...`.
- `disable_generic_schemes` и `enable_generic_schemes` — это не «выключить всё», а пересобрать общие схемы вокруг новой активной секции.
- `activate_by_section` требует `loading ~= nil`; при `loading == nil` — `abort`.
- `activate_by_section` запрещает две активные схемы одновременно: если `db.storage[id].active_section` уже задан — `abort`.
- `activate_by_section` для `stype_stalker` шлёт `activate_scheme`, для остальных — `reset_scheme`.
- `switch_to_section` сначала шлёт `deactivate` старой схеме, затем обнуляет `active_section/active_scheme` и вызывает `activate_by_section`.
- `issue_event` вызывает только те action-объекты, которые подписались через `subscribe_action_for_events` и имеют метод с именем события.
- `pick_section_from_condlist` сначала проверяет условия, затем применяет `infop_set`, затем возвращает секцию. Побочные эффекты применяются даже если целевая секция совпадает с текущей.
- `try_switch_to_another_section` перебирает `st.logic` в `pairs`; поддерживает:
  `on_actor_dist_le`, `on_actor_dist_le_nvis`, `on_actor_dist_ge`, `on_actor_dist_ge_nvis`, `on_signal`, `on_info`, `on_timer`, `on_game_timer`, `on_actor_in_zone`, `on_actor_not_in_zone`, `on_npc_in_zone`, `on_npc_not_in_zone`, `on_actor_inside`, `on_actor_outside`.
- Неизвестное имя условия — `abort`.
- `on_actor_dist_ge` использует строго `>` (не `>=`), чтобы образовать пару с `on_actor_dist_le` (`<=`).
- `on_timer` считается от `db.storage[id].activation_time`, которое ставится при активации секции; `on_game_timer` — от `activation_game_time`.
- `parse_condlist` кэширует результат по строке `src`; кэш общий, таблица только читается.
- `parse_infop`: `+name` — required, `-name` — forbidden, `~N` — вероятность, `=func(params)` — ожидается true, `!func(params)` — ожидается false.
- `parse_func_params` разделяет параметры по `:`, а не по `,` (запятая — разделитель веток condlist).
- `pick_section_from_condlist`: `~N` проверяется как `prob < math.random(100)`, то есть проходит с вероятностью N%; random берётся один раз на весь вызов, а не на каждую ветку.
- `infop_set` умеет `+`, `-`, `=func`, `!func`; для `+` вызывает `actor:give_info_portion`, для `-` — `actor:disable_info_portion`.
- `cfg_get_overrides` читает общие поля, которые могут переопределять поведение на уровне активной секции: `heli_hunter`, `combat_ignore_cond`, `combat_ignore_keep_when_attacked`, `combat_type`, `on_combat`, `companion_enabled`, `no_loot`, `soundgroup`/`center_point`.
- `save_obj` сохраняет `ini_filename`, `section_logic`, `active_section`, `gulag_name`, время активации, затем шлёт активной схеме `save`, затем `pstor_save_all`.
- `load_obj` читает те же поля в `loaded_*`, затем `load_logic` и `pstor_load_all`; `active_section == ""` превращается в строку `"nil"`.
- `initialize_obj` при `loaded == false` читает `<customdata>`, конфигурирует `logic` и активирует секцию из `active`; при `loaded == true` восстанавливает `loaded_*`.
- Если `loaded_ini_filename` пуст, но в spawn custom data есть `[logic]`, `initialize_obj` восстанавливает логику (ветка для `clsid() == 86`, скорее всего `script_stalker`/actor? — требует уточнения).

### Ссылки

- `gamedata/scripts/xr_logic.script:130` — `configure_schemes`.
- `:209` — `determine_section_to_activate`.
- `:232` — `disable_generic_schemes`.
- `:263` — `enable_generic_schemes`.
- `:372` — `activate_by_section`.
- `:451` — `reset_generic_schemes_on_scheme_switch`.
- `:501` — `assign_storage_and_bind`.
- `:544` — `issue_event`.
- `:580` — `pick_section_from_condlist`.
- `:689` — `switch_to_section`.
- `:717` — `try_switch_to_another_section`.
- `:934` — `parse_condlist`.
- `:1136` — `cfg_get_overrides`.
- `:1387` — `save_obj`.
- `:1441` — `load_obj`.
- `:1514` — `initialize_obj`.

### Открытые вопросы

- `clsid() == 86` — какой именно класс? Проверить `clsid` таблицу/`class_registrator`.
- Почему `activate_by_section` делает `utils.send_to_nearest_accessible_vertex` именно для stalker? Проверить историю/влияние на пути.
- Что происходит с `pstor` при смене схемы? В коде есть закомментированный сброс; нужно проверить фактическое поведение.

### Следующий шаг

Прочитать движковые `CGameObject::net_Spawn`, `CScriptBinder`, `CActionPlanner` и сопоставить с `initialize_obj`.

---

## Шаг 2 — 2026-11-28 — порядок вызовов движка

### Что сделано

Прочитаны:

- `olr_engine/xray/xrGame/gameobject.cpp` — `net_Spawn`, `net_Save`, `net_Load`, `shedule_Update`;
- `olr_engine/xray/xrGame/script_binder.cpp` — `CScriptBinder`;
- `olr_engine/xray/xrGame/script_binder_object_wrapper.cpp` — вызовы Lua-методов;
- `olr_engine/xray/xrGame/action_planner_inline.h`, `action_base_inline.h`, `script_action_wrapper.cpp`, `script_property_evaluator_wrapper.cpp`;
- `olr_engine/xray/xrGame/script_engine.cpp` — автозагрузка namespace;
- `olr_engine/xray/xrGame/script_game_object_script.cpp` — таблица `callback`.

### Ключевые факты

- В `CGameObject::net_Spawn` порядок:
  1. `reload(*cNameSect())` — C++ и `CScriptBinder::reload`;
  2. `reinit()` — C++ и `CScriptBinder::reinit`;
  3. если есть `client_data` — `net_Load(ireader)` → `CScriptBinder::load`;
  4. `CScriptBinder::net_Spawn(DC)` → Lua `net_spawn`.
- Это ровно тот порядок, который записан в шапке `xr_motivator.script`: `reload → reinit → load → net_spawn`.
- `CScriptBinderObjectWrapper` вызывает Lua-методы по именам: `reload`, `reinit`, `net_spawn`, `net_destroy`, `update`, `save`, `load`, `net_save_relevant`, `net_Relcase`.
- `CActionPlanner::update()`:
  1. `solve()` — пересчитать план;
  2. если текущее действие изменилось — `finalize()` старого, `initialize()` нового;
  3. если план впервые — `initialize()`;
  4. `execute()` текущего.
- `action_base` даёт методы `initialize`, `execute`, `finalize`, `add_precondition`, `add_effect`, `remove_precondition`; `world_property(id,value)` — свойство мира.
- `property_evaluator:evaluate()` обязан вернуть `bool`; обёртка ловит ошибки и возвращает `false`.
- `CScriptActionWrapper` вызывает Lua `setup`, `initialize`, `execute`, `finalize`, `weight`, `save`, `load`.
- Автозагрузка скриптов: у `_G` есть метатаблица `XRAY_AutoLoadMetaTable`, `__index` вызывает `process_file_if_exists(name)`. Поэтому первое обращение к глобальному `modules` загружает `modules.script`, `xrs_ladder` — `xrs_ladder.script`, и т.д.
- `ECallbackType` — большой enum; в Lua доступен как `callback.<name>` (`hit`, `death`, `use_object`, `patrol_path_in_point`, `sound`, ...). `set_callback(type, fn, self)` регистрирует метод; `nil` снимает.
- `CGameObject::net_Save` вызывает `save(packet)` и `CScriptBinder::save`; `net_Load` — `load(reader)` и `CScriptBinder::load`. `set_save_marker` в Lua проверяет порядок/целостность.

### Ссылки

- `xrGame/gameobject.cpp:331-353` — `reload`, `reinit`.
- `xrGame/gameobject.cpp:360-367` — `net_Load` при `client_data`.
- `xrGame/gameobject.cpp:430-439` — `CScriptBinder::net_Spawn`.
- `xrGame/gameobject.cpp:451-509` — `net_Save`/`net_Load`.
- `xrGame/script_binder.cpp:48-84`, `:90-160`, `:162-233`, `:246-329` — биндер.
- `xrGame/script_binder_object_wrapper.cpp:77-211` — Lua-методы.
- `xrGame/action_planner_inline.h:70-135` — planner update.
- `xrGame/action_base_inline.h` — initialize/execute/finalize.
- `xrGame/script_engine.cpp:435-458`, `:649-688` — автозагрузка.
- `xrGame/script_game_object_script.cpp:62-130` — `callback`.

### Вывод

Жизненный цикл схемы нельзя описывать только по `xr_logic`: половина порядка задана биндером и planner-ом. Для каждого `stype` нужна отдельная трасса.

### Следующий шаг

Сопоставить биндеры OLR (`xr_motivator`, `bind_monster`, `bind_physic_object`, `bind_restrictor`, `bind_heli`) и точки `initialize_obj`.

---

## Шаг 3 — 2026-11-28 — реестр схем

### Что сделано

- Прочитан `modules.script` целиком.
- Извлечены все `load_scheme(filename, scheme, stype)`.
- Проверено наличие файлов.
- Посчитаны типы:
  - `stype_stalker` — 36 регистраций;
  - `stype_mobile` — 13;
  - `stype_item` — 14 (+ `ph_camera` без файла);
  - `stype_heli` — 1 (+ `heli_attack` без файла);
  - `stype_restrictor` — 25 (+ `sr_blow_hide` без файла).
- Итого 91 регистрация, 87 файлов существуют, 4 — нет.

### Ключевые факты

- `load_scheme` не загружает файл, а только заполняет `schemes[scheme] = filename` и `stypes[scheme] = stype` в `_g.script`.
- Файл схемы загрузится лениво при первом обращении к `_G[filename]` (автозагрузка namespace).
- `utils.get_scheme_by_section(section)` убирает все цифры и всё после `@`: `walker2` → `walker`, `mob_trader@new_idle1` → `mob_trader`.
- `ph_force` — файл `ph_appforce.script`, а `ph_on_death` — `ph_death.script`; имя схемы и имя файла не всегда совпадают.
- `sr_sound_act` — файл `sr_sound2d.script`.
- `follower` — файл `xr_attendant.script`.
- `actor_dialogs` — тот же `xr_meet.script`, что и `meet`.
- Часть схем не имеет `set_scheme`: `danger`, `abuse`, `meet`, `combat`, `death`, `use`, `hit`, `wounded`, `help_wounded`, `combat_ignore`, `actor_dialogs`, `follower_agree`, `trade_agree`. Они включаются generic-функциями `enable_generic_schemes` / `reset_generic_schemes_on_scheme_switch`.
- `olr_hideout`, `trade_agree`, `ai_ladders`, `trader` только что перенесены в `modules.script` в рамках `refactor-explicit-scheme-wiring`; до этого регистрировались через `core.tc("load_scheme")`.

### Ссылки

- `gamedata/scripts/_g.script:7-17` — `schemes`, `stypes`, `load_scheme`.
- `gamedata/scripts/modules.script:1-121` — реестр.
- `gamedata/scripts/utils.script:516-523` — `get_scheme_by_section`.
- `gamedata/scripts/xr_logic.script:232-367` — generic enable/disable.

### Открытые вопросы

- Считать ли `ph_camera`, `heli_attack`, `sr_blow_hide` «схемами»? Решено: да, в приложении с пометкой `missing file`.
- Что делать с `xrs_medic` (удалён в рабочем дереве)? Описать в историческом разделе.

### Следующий шаг

Собрать корпусную статистику по `config/scripts`: какие схемы реально активны, какие поля встречаются, какие цели переходов не существуют.

---

## Шаг 4 — 2026-11-28 — первичная статистика LTX-корпуса

### Что сделано

Написан одноразовый Python-скрипт (UTF-8 output), который:

- рекурсивно читает 1192 LTX в `config/scripts`;
- разбирает секции и ключи (CP1251);
- считает `[logic] active` и префикс схемы;
- считает состояния и ключи по схемам;
- проверяет, что `active` указывает на существующую секцию в том же файле.

### Результаты

- LTX-файлов: **1192**.
- Файлов с `[logic] active`: **1072**.
- `active` → несуществующая секция: **0** (в пределах того же файла; include не учитывался).
- Неизвестные `active`: 3, все — `nil` (`dummy.ltx`, `esc_sr_start_game.ltx`, `gen_philosophical_rat.ltx`). `nil` — легальное отключение логики.
- Активно используются только **31** схема из 87+. Топ:
  - `sr_idle` — 408 активаций, 612 состояний;
  - `walker` — 179 / 306;
  - `remark` — 121 / 185;
  - `ph_idle` — 62 / 62;
  - `mob_walker` — 48 / 53;
  - `ph_door` — 47 / 144;
  - `sr_psy_antenna` — 36 / 63;
  - `camper` — 22 / 22;
  - `mob_home` — 21 / 21;
  - `ph_button` — 21 / 42.
- Многие зарегистрированные схемы в корпусе не встречаются: `follower`, `patrol`, `rest`, `heli_hunter`, `test`, `abuse`, `wounded`, `help_wounded`, `trade_agree`, `ai_ladders`, `trader` и др. Это не значит «мертвы»: они могут включаться из других мест/спавна/гулага.
- В `[logic]` кроме `active` встречаются:
  - `combat_ignore` — 136;
  - `danger` — 124;
  - `on_death` — 93;
  - `on_hit` — 41;
  - `combat_ignore_cond` — 21;
  - `combat_ignore_keep_when_attacked` — 20;
  - `trade` — 7;
  - `meet` — 6;
  - `inv_max_weight` — 4;
  - `no_bind` — 3;
  - `on_trade` — 2;
  - `on_info` — 1.
- `on_info` в `[logic]` — потенциально мёртвое поле: `enable_generic_schemes` его не читает. Нужно проверить, не ошибка ли это.

### Ограничения

- Скрипт не разворачивал `#include`; цели переходов проверялись только в пределах файла.
- Секции, генерируемые динамически (`gulag_tasks`, `*`), не учитывались.
- `active` может ссылаться на секцию в другом файле через `cfg`, это не проверялось.
- Подсчёт «используется» — только по `active`; generic-поля и вызовы из Lua не учитывались.

### Ссылки

- `gamedata/config/scripts/**` — корпус.
- `gamedata/scripts/modules.script` — реестр.
- `gamedata/scripts/xr_logic.script:209-227` — `determine_section_to_activate`.

### Следующий шаг

Расширить парсер: `#include`, наследование, `cfg`, цели `on_*`, обязательные поля. Затем — rulebook.

---

## Шаг 5 — 2026-11-28 — контекст активного рефакторинга

### Что сделано

Прочитаны:

- `OLR/openspec/changes/refactor-explicit-scheme-wiring/{proposal,design,tasks}.md`;
- `OLR/tools/scripts_audit/README.md`;
- `OLR/tools/scripts_audit/audit_ltx.py`;
- diff `xr_logic.script` и `modules.script`.

### Ключевые факты

- Причина рефакторинга: `core.script` был неявной шиной событий; порядок включения схем был скрыт, из-за чего `olr_ai_hideout` мог перезаписать callback `xr_combat_ignore`.
- Сейчас в рабочем дереве:
  - `core.script` удалён;
  - `xrs_medic.script` удалён;
  - 4 OLR-схемы зарегистрированы статически в `modules.script`;
  - `enable_generic_schemes`/`disable_generic_schemes` вызывают `xrs_ladder`, `xrs_trade`, `olr_ai_hideout` напрямую.
- `scripts_audit/audit_ltx.py` проверяет только:
  - `active` → существующая секция;
  - `on_info/on_hit/on_use/on_signal/on_death/on_game_load/on_game_start/on_timer/action/condlist/combo/on_before_hit` → `mod.func` существует.
- Он не проверяет:
  - обязательные поля схем;
  - condlist-грамматику и параметры;
  - достижимость состояний;
  - события `activate_scheme`/`reset_scheme`/`deactivate`;
  - ID action/evaluator;
  - порядок вызовов.
- Это подтверждает нишу для нового стенда: не заменять `scripts_audit`, а дать семантическую модель XR Logic.

### Ссылки

- `OLR/openspec/changes/refactor-explicit-scheme-wiring/proposal.md:5-34`.
- `OLR/openspec/changes/refactor-explicit-scheme-wiring/design.md:5-96`.
- `OLR/tools/scripts_audit/audit_ltx.py:1-127`.

### Открытые вопросы

- Должен ли стенд читать `OLR` напрямую (read-only) или работать с копией/импортом? Решено: читать `gamedata` read-only, путь выбирается в настройках, как у остальных инструментов.
- Нужно ли поддерживать `scripts_audit` JSON как вход? Позже, опционально.

### Следующий шаг

Писать главы `01`–`05`, затем реализовывать парсер/валидатор.

---

## Шаг 6 — 2026-11-28 — исправление реестра и первый воспроизводимый скрипт

### Что сделано

- Написан `docs/xr_logic/tools/scan_corpus.py` — read-only инвентаризация LTX и реестра, без сторонних зависимостей.
- Повторный прогон на `Q:\OLRDev\OLR\gamedata` дал:
  - 1192 LTX;
  - 1072 `active`;
  - **84** регистрации `load_scheme`;
  - **81** схема с существующим файлом;
  - **3** схемы без файла.

### Исправление предыдущих записей

В шаге 0 и в главах `05`, `10` было указано 91/87/4. Это ошибка первичного подсчёта: смешались закомментированные строки, отсутствующие файлы и уникальные схемы. Правильные числа — 84/81/3. Исправления добавлены в `05_registry.md` и `10_ltx_corpus.md` блоками `Обновление 1`; старые цифры оставлены как история.

### Почему это важно

- `modules.script` — единственный источник истины для реестра; любые таблицы должны генерироваться из него, а не считаться вручную.
- `scan_corpus.py` теперь можно использовать как воспроизводимый baseline для стенда.

### Следующий шаг

Добавить в `scan_corpus.py` разворот `#include`/наследования и проверку целей переходов; затем — `scan_schemes.py` для карточек схем.

---

## Шаг 7 — 2026-11-28 — каркас энциклопедии и первые главы

### Что сделано

Созданы документы:

- `README.md` — вход и навигация;
- `PLAN.md` — цели, структура, этапы, правило append-only;
- `JOURNAL.md` — этот журнал;
- `01_engine_runtime.md` — движок, биндеры, planner, callbacks, save/load;
- `02_xr_logic_core.md` — API, storage, activation, switching, pstor, gulag;
- `03_condlist.md` — грамматика, парсер, семантика, примеры, ловушки;
- `04_lifecycle.md` — последовательности по stype;
- `05_registry.md` — реестр и типы;
- `06_schemes_stalker.md` — обзор и карточки stalker-схем;
- `07_schemes_mobile.md` — mobile;
- `08_schemes_item.md` — item;
- `09_schemes_restrictor_heli.md` — restrictor/heli;
- `10_ltx_corpus.md` — статистика корпуса;
- `11_validation.md` — rulebook XL001–XL034;
- `12_interactive_lab.md` — ТЗ стенда;
- `13_examples.md` — сквозные примеры;
- `14_glossary.md` — глоссарий;
- `appendix/scheme_matrix.md` — сгенерированная матрица;
- `appendix/source_map.md` — карта исходников;
- `tools/scan_corpus.py` — воспроизводимый инвентарь;
- `tools/README.md` — как запускать.

### Новые факты, найденные при написании

- `gulag_activate` из шапки `xr_logic.script` — **не реализован** и не вызывается. Это исторический контракт.
- `sr_sleep` фактически отключён: `set_scheme` читает только `logic`, поля `type/dream_prob/cond` закомментированы.
- `mob_camp` требует `path_look` вручную, хотя `mandatory=false`.
- `mob_jump` требует `on_signal` вручную, иначе `abort`.
- `ph_on_death` не снимает callback в `disable_scheme`.
- `ph_car:net_destroy` вызывает `issue_event` после `db.storage[id] = nil`, но сохраняет `st` локально; потенциально `st[st.active_scheme]` может быть nil.
- `bind_heli:net_destroy` не шлёт `net_destroy` активной схеме.
- `xr_motivator:update` не шлёт `update` активной схеме; stalker-схемы обновляются через planner action.
- `mobile` может дважды вызвать `update` при surge (строки 212 и 431).
- `on_info` в `[logic]` (1 файл) не читается `xr_logic` — кандидат в мёртвые поля.
- `combat_ignore_cond` в `[logic]` (21 файл) не читается `cfg_get_overrides` (он смотрит активную секцию).

### Следующий шаг

1. Добавить `appendix/event_matrix.md` и `appendix/condlist_functions.md`.
2. Развернуть `#include`/наследование в `scan_corpus.py`.
3. Начать `xr_logic_lab/core` (LTX, registry, condlist, validator).
4. Углубить карточки `wounded`, `meet`, `follower`, OLR-схем.

---

## Шаг 8 — 2026-11-28 — проверка полноты и ссылок

### Что сделано

- Проверены относительные ссылки в `docs/xr_logic`: битых ссылок нет (кроме ложных срабатываний на код `[actor, npc]`).
- Проверено отсутствие CJK-символов в русских документах.
- Проверены размеры файлов и структура.
- `scan_corpus.py` повторно запущен: 1192 LTX, 1072 `active`, 84 регистрации, 81 файл, 3 missing.

### Вывод

Каркас глав готов. Документация уже отвечает на вопросы «как работает`, «в каком порядке», «что проверять», но глубина по отдельным схемам (`wounded`, `meet`, OLR) ещё недостаточна. Это следующие обновления.

### Следующий шаг

Реализовать первый вертикальный срез стенда: `core/ltx.py` + `core/registry.py` + `core/condlist.py` + CLI `validate`, без UI. Затем — UI.

---

## Шаг 9 — 2026-11-28 — первый рабочий валидатор

### Что сделано

Создан пакет `xr_logic_lab`:

- `core/ltx.py` — парсер LTX (CP1251, секции, ключи, комментарии, наследование);
- `core/registry.py` — `modules.script` → 84 схемы, извлечение полей `cfg_get_*`, методов, ID;
- `core/condlist.py` — парсер condlist (запятые, `{...}`, `%...%`, `:` в параметрах);
- `core/validator.py` — 14 правил;
- `main.py` — CLI `registry` / `validate`;
- `tests/test_core.py` — 13 тестов.

### Результаты прогона

`python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata validate`:

- 1192 файла;
- 45 диагностик: 41 XL009 P1, 3 XL018 P1, 1 XL009 P2;
- P0 — 0.

### Найденные реальные ошибки

- 41 файл: `combat_ignore_cond` / `combat_ignore_keep_when_attacked` в `[logic]` игнорируются, потому что `cfg_get_overrides` читает активную секцию.
- 3 файла: `on_info2` без `on_info` — поле не читается:
  - `cit_sr_psy_zone_intelligent_bog_2.ltx`;
  - `esc_rupor.ltx` (два места).
- 1 файл: `on_info` в `[logic]` — мёртвое поле.

### Ложные срабатывания, которые исправлены

- `heli_move` `velocity` больше не считается обязательным: глобальный `ini_sys, "helicopter", "velocity"` не относится к секции схемы.
- `[logic]` с `info_enable`/`no_bind` — не XR Logic (лампы/машины).
- `[on_hit]`, `[on_death]`, `[danger_condition@...]` — не схемы.
- Пустая цель condlist (`%...%` без секции) — легальный effects-only clause.

### Тесты

```powershell
python -m unittest discover -s xr_logic_lab\tests -v
```

13 тестов — OK.

### Следующий шаг

1. Добавить правила XL008/XL010/XL021/XL025–XL027.
2. Сделать `simulate` (переходы/эффекты).
3. Сделать web UI (редактор + диагностика + граф).
4. Углубить карточки `wounded`, `meet`, OLR-схем.

---

## Шаг 10 — 2026-11-28 — уточнение: 41 диагностика, 21 файл

В шаге 9 написано «41 файл». Это ошибка счёта: 41 — количество диагностик XL009, уникальных файлов — 21 (в части файлов оба поля `combat_ignore_cond` и `combat_ignore_keep_when_attacked`). XL018 — 3 диагностики в 3 файлах. Исправления добавлены в `10_ltx_corpus.md` (`Обновление 3`) и `11_validation.md` (`Обновление 2`).

### Следующий шаг

Не менять цифры вручную: добавить в CLI команду `summary` с группировкой по rule/file, чтобы такие расхождения не повторялись.

---

## Шаг 11 — 2026-11-28 — реестр: 80 активных схем

### Что найдено

Предыдущие подсчёты (91, затем 84) включали закомментированные `load_scheme`. Построчный разбор `modules.script`:

- 80 активных регистраций, все файлы существуют;
- 79 уникальных файлов (`meet`/`actor_dialogs` делят `xr_meet.script`);
- 4 закомментированные: `reactions` (файл есть), `ph_camera`, `heli_attack`, `sr_blow_hide` (файлов нет).

### Что исправлено

- `xr_logic_lab/core/registry.py` — реестр строится построчно, комментарии пропускаются.
- `docs/xr_logic/tools/scan_corpus.py` — то же.
- Тесты обновлены: 80 схем, `missing == []`, `reactions` отсутствует.
- `appendix/scheme_matrix.md` перегенерирован на 80 схем.

### Урок

Любая статистика реестра должна идти через один парсер, а не через regex по всему файлу. Это ровно тот класс ошибок, который должен ловить валидатор.

### Следующий шаг

Добавить `summary` в CLI и перейти к симулятору переходов.

---

## Шаг 12 — 2026-11-28 — актуальная сводка и финальная сверка

### Что сделано

- Добавлен `STATUS.md` — актуальные числа, статус валидатора, найденные проблемы, следующие шаги.
- `README.md` ссылается на `STATUS.md`.
- Реестр исправлен на 80 активных схем; `appendix/scheme_matrix.md` перегенерирован.
- Тесты: 15 OK.
- Валидатор: 45 диагностик, 0 P0.
- `compileall` — OK.

### Актуальные числа

- 80 активных схем, 79 уникальных файлов, 0 missing.
- 4 закомментированные регистрации.
- 1192 LTX, 1072 `active`, 31 используемая схема.
- 41 диагностика XL009 (21 файл), 3 XL018, 1 P2 XL009.

### Следующий шаг

Симулятор переходов и web UI; затем — дополнительные правила.

---

## Шаг 13 — 2026-11-28 — симулятор, summary, XL010/XL021

### Что сделано

- `core/simulator.py`:
  - `SimState` (section, infos, signals, dist, see_actor, zones, counters, timers);
  - `Simulator` с `initial_section`, `transitions`, `step`, `run`;
  - поддержка `on_info`, `on_signal`, `on_timer`, `on_game_timer`, `on_actor_dist_*`, `on_actor_*zone`, `on_actor_inside/outside`;
  - `~N` с одним `rval` на вызов `pick`;
  - эффекты `+/-`, `inc_counter`, `dec_counter`, `give_item`; остальные помечаются;
  - неизвестные условия → warning + no-match (не молчаливый false).
- CLI: `simulate`, `summary`.
- Rulebook: XL010 (duplicate keys), XL021 (self-target with effects).
- 27 тестов.

### Проверки

- `mil_toad.ltx`: `on_timer=5000` → переход на 5000 мс.
- `swa_stalker_bullfrog.ltx`: `on_info={+pogo_medzalupa_start}` → `walker2`.

### Новые находки

- 4 дубликата ключей:
  - `bar_stalker_snitch.ltx` — `no_rotate`;
  - `esc_military_commander_controller.ltx` — `danger`;
  - `pri_monolith_unknown.ltx` — `combat_ignore_cond` (2 секции).

### Следующий шаг

Web UI и правила XL025–XL027 (события/ID).

---

## Шаг 14 — 2026-11-28 — web UI

### Что сделано

- `server.py` — stdlib HTTP-сервер, API:
  - `GET /api/health`
  - `GET /api/registry`
  - `POST /api/validate`
  - `POST /api/simulate`
- `ui/index.html`, `ui/style.css`, `ui/app.js`:
  - LTX-редактор + localStorage;
  - диагностика по severity;
  - трассировка;
  - список 80 схем и полей;
  - Ctrl+Enter / F8.
- `serve` в CLI.

### Проверка

- `/api/health` — OK;
- `/` — 200;
- `POST /api/validate` — находит XL013;
- `POST /api/simulate` — переходит `walker → walker2` по `+foo`.

### Следующий шаг

- Lua-редактор/AST;
- визуальный граф состояний;
- XL025–XL027;
- больше правил для `wounded`/`meet` (формат `dist|state@sound`).

---

## Шаг 15 — 2026-11-28 — граф LTX и уточнение фокуса

### Уточнение от пользователя

Основной объект — **LTX-схемы в `config/scripts`**, а не Lua-скрипты. Lua остаётся источником метаданных и вспомогательной проверкой.

### Что сделано

- `core/graph.py` — граф состояний:
  - `[logic]` + секции зарегистрированных схем;
  - рёбра из `active`, generic-полей `[logic]`, `on_*`, `meet/combat_ignore/...` в state-секциях;
  - missing-узлы/рёбра, BFS-достижимость;
  - XL035 для недостижимых состояний (P2).
- CLI `graph`, API `/api/graph`, вкладка «Граф».
- 30 тестов.
- 56 диагностик: XL009 42, XL018 3, XL010 4, XL035 7.

### `scripts_audit`

Импорт в ядро не делаем: другой формат, пересечение с нашим `active`-чеком, привязка к пути. Возможен позже как отдельная вкладка внешних находок.

### Следующий шаг

- Визуальный SVG-граф вместо текстового.
- Проверки форматов `meet` (`dist|state@sound`), `wounded`, `sr_timer`, `ph_*`.
- XL025–XL027.
- Разворот `cfg`/`#include` (если появятся).

---

## Шаг 16 — 2026-11-28 — проверки форматов LTX-схем

### Что сделано

- `core/scheme_rules.py` — схемные проверки:
  - XL040: `meet`/`wounded`/`sr_timer` malformed `dist|state@sound`;
  - XL041: порядок порогов (far→near);
  - XL042: `sr_timer type/start_value`;
  - XL043: `sr_teleport` point/look chain;
  - XL044: `mob_camp` path_look/radii;
  - XL045: `camper` sniper+no_retreat;
  - XL046: `ph_sound` idle range;
  - XL047: `ph_force` force/time/point;
  - XL048: `ph_code` code/on_check_code;
  - XL049: `sr_sound` sounds/play_at_actor;
  - XL050: `ph_door` bool;
  - XL051: `ph_gate` locking;
  - XL052: `ph_oscillate` period/force;
  - XL053: `ph_car` usable+path;
  - XL054: `sr_psy_antenna` 0..10000.
- 10 новых тестов (всего 40).
- 57 диагностик, 0 P0.

### Важная поправка

`get_key_from_distance` в `xr_meet`/`xr_wounded` ожидает **убывающие** пороги (far→near), а не возрастающие. Первая версия XL041 ругалась на правильные файлы; исправлено.

`sr_psy_antenna` умножает интенсивность на 0.01, поэтому допустимый диапазон в LTX — 0..10000, а не 0..100.

### Следующий шаг

- SVG-граф.
- Проверки `danger_condition`, `sr_*` полей, `ph_*` путей (если появятся данные AI-сетки).
- XL025–XL027.

---

## Шаг 17 — 2026-11-28 — открытие реальных LTX в UI

### Что сделано

- `GET /api/files` — 1192 пути из `config/scripts`.
- `GET /api/file?path=...` — чтение `.ltx` с проверкой, что путь внутри `config/scripts`; CP1251→UTF-8.
- UI: `select` с файлами, загрузка в редактор, сброс trace/graph/diags.
- Проверено: `levels/military/mil_toad.ltx` (8485 символов, `cp1251`).

### Зачем

Это ключевой сценарий: открыть реальную схему из `config/scripts`, проверить её, построить граф, прогнать симуляцию — без копипаста.

### Следующий шаг

- Кнопка «Загрузить выбранную схему» из карточки схемы.
- SVG-граф: клик по узлу → показать поля/переходы.
- XL025–XL027.

---

## Шаг 18 — 2026-11-28 — примеры схем и danger-проверки

### Что сделано

- `core/corpus.py` + `examples` CLI/API: найти реальные LTX по схеме.
- UI: у выбранной схемы показываются примеры и кнопка «Открыть» (загружает файл в редактор).
- XL017: активная схема без `set_scheme`/`add_to_binder`.
- XL055: нечисловые `danger_condition`-поля.
- XL056: `danger` ссылается на отсутствующую секцию.
- 43 теста.

### Новые находки

- `gar_stalker_artifact_scene.ltx`: `danger = danger_condition@scout`, секции в файле нет.
- `yan_scientist_junior_assistant.ltx`: `danger = danger_ignore`, секции нет (6 состояний).
- Оба — P2: `xr_danger` не падает, а берёт дефолты.

### Следующий шаг

- XL025–XL027 (события/ID).
- Проверки `sr_*`/`ph_*` числовых полей.
- Финальный отчёт.

---

## Шаг 19 — 2026-11-28 — все схемы, include/cfg, типы

### Что сделано

- `15_scheme_reference.md` — карточки всех **80** схем: тип, файл, `set_scheme`/`add_to_binder`, поля, события, использование, примеры.
- `tools/build_scheme_reference.py` — генератор.
- `ltx.parse_file` разворачивает `#include` (рекурсивно, с защитой от циклов).
- `core/resolve.py` — разворот `[logic] cfg`.
- XL057 — bool/number типы; XL058 — отсутствующий `cfg`.
- 47 тестов.
- На корпусе новых срабатываний нет: include/cfg в `config/scripts` не встречаются; типы полей валидны.

### Что осталось

- XL025–XL027 (события/ID).
- AI-пути.
- Визуальный редактор состояний.
- Финальный отчёт.

---

## Шаг 20 — 2026-11-28 — завершение P1/P2/P3 и отчёт

### Сделано

- `15_scheme_reference.md` — все 80 схем.
- `#include`, `cfg`, XL057/XL058/XL059.
- `examples`, `diff`, `external`, `check_xr_logic_lab.cmd`, `run_xr_logic_lab.cmd`.
- UI: загрузка файлов, примеры схем, SVG-граф с кликом, экспорт JSON.
- 48 тестов.
- 64 диагностики (44 P1, 20 P2).

### Отчёт

[REPORT.md](REPORT.md) — итог, находки, ограничения, что ещё можно сделать.

### Осталось

- Глубокие смысловые карточки оставшихся схем.
- AI-пути по реальным данным уровня.
- Spawn custom data / `gulag_tasks`.
- Визуальный редактор состояний.
- XL026/XL027.
- Вкладка внешнего аудита.
- Ссылки на звуки/анимации/диалоги.
- `danger_condition.ignore_types`.

---

## Шаг 21 — 2026-11-28 — новый UX: дерево + авто-анализ

### Что сделано

- UI перестроен под сценарий:
  - слева дерево `config/scripts` (папки/файлы);
  - выбор файла → `POST /api/analyze` → ошибки + трассировка + SVG-граф + описание;
  - вкладка «Схемы» — отдельный каталог 80 схем;
  - выбор схемы показывает описание, поля, события, примеры.
- Добавлены `core/descriptions.py` (curated summary/how/usage + fallback) и `/api/analyze`, `/api/tree`, `/api/scheme/<name>`.
- Экспорт JSON из UI.
- 48 тестов.

### Планы

Создан `ROADMAP.md` с планами по deep cards, AI-путям, spawn, редактору, XL026/XL027, внешнему аудиту, ссылкам, ignore_types, golden-тестам.

### Следующий шаг

- Проверить UI в браузере.
- Deep cards и golden-тесты.
- AI-пути / spawn.

---

## Шаг 22 — 2026-11-28 — подсветка LTX, мануал, трассировка

### Сделано

- LTX-редактор: overlay-подсветка (`editor-highlight`), цвета секций/ключей/значений/condlist; строки с P0/P1/P2 подсвечиваются.
- Клик по диагностике или узлу графа → `focusLine(line)`.
- «Схемы» теперь отдельный manual-mode: Markdown из `15_scheme_reference.md` + curated summary/usage, рендер Markdown/Pygments.
- `/api/manual/<name>`, `/api/docs/<path>`.
- Кнопка «XL-коды» + `XL_CODES.md`.
- Контролы симуляции перенесены в панель «Трассировка».
- «Экспорт» удалён.
- `TRACE.md` — что такое трассировка и как читать.

### Проверки

- Browser: дерево, каталог, manual, подсветка, ошибки, граф, XL-коды.
- 48 тестов, 64 диагностики.

### Следующий шаг

Deep cards, golden-тесты, AI-пути, spawn, визуальный редактор.


---

## Шаг 23 — 2026-11-28 — AI-пути, spawn, редактор, аудит

### Сделано

- `core/paths.py`: чтение patrol-path storage из `all.spawn` chunk 3, кэш по mtime, gulag-суффиксы.
- `core/resources.py`: индексы звуков/анимаций/диалогов, правила XL061/XL062.
- `core/spawn_data.py`: 1658 объектов с `[logic]` из `spawns/olr.spawn`.
- `core/editor_model.py`: add/delete/rename section, add transition, set field, diff.
- XL026 (generic event vs stype), XL027 (undefined action/evaluator ID).
- `resolve.cfg_target` теперь сначала ищет `config/<cfg>` — spawn custom data ссылается на `scripts\levels\...`.
- CLI: `spawn`, `--no-paths`, `--no-resources`; summary/validate автоматически используют all.spawn.
- Сервер: `/api/corpus`, `/api/spawn`, `/api/spawn/object`, `/api/edit`, `/api/external`, `/api/paths`.
- UI: вкладка Spawn, кнопки Проверить всё / Редактор / Аудит, показ количества AI-путей и индексов ресурсов.
- 80/80 схем получили смысловые карточки (36 curated + 44 deep cards).
- 10 новых тестов (63 всего).

### Проверки

- `summary`: 90 диагностик (67 P1, 23 P2, 0 P0), XL059 — 22, XL061 — 3, XL026 — 1.
- `spawn`: 1658 объектов, 1067 уникальных блоков, 93 диагностики.
- Browser: Spawn, Corpus, Editor preview/apply, Audit JSON, XL-коды, подсветка, граф.

### Следующий шаг

- Разобрать 22 XL059 и 3 XL061 вручную.
- Решить судьбу 23 spawn P0 (отсутствующие cfg).
- Добавить drag-соединения в редактор и сохранение файла по явной кнопке.


---

## Шаг 24 — 2026-11-28 — gamedata, файлы, подсказки, UX

- Сервер стартует без gamedata; путь выбирается в UI (`POST /api/gamedata`).
- Добавлены `/api/load`, `/api/save`, `/api/knowledge`, `/api/symbol`; `POST /api/save` пишет только по явной команде.
- Вкладка **Ошибки** вместо модального корпуса; клик открывает файл и строку.
- Кнопки редактора: Новый/Загрузить/Сохранить/Проверить.
- 204 поля с описаниями; типы объяснены.
- Граф: transform-pan, Ctrl+wheel zoom, кнопки масштаба; клик по узлу выделяет секцию.
- Подсветка infop/effect; hover/click для функций и инфопорций.
- Spawn cfg preview; OLR custom badge; исправлены карточки OLR-схем.
- UI-аудит удалён; trace/XL — модальные окна.
- 73 теста.


---

## Шаг 25 — 2026-11-29 — строки, секции, русский UI

- Line numbers + отдельная подсветка выбранной секции.
- Graph hover/active node; detail panel expand; drag без text selection.
- `cfg` path token clickable; spawn cfg diagnostics routing.
- `analysis_target` в `/api/analyze`: ошибки spawn-cfg относятся к cfg.
- Русские diagnostics (`messages_ru.py`) и полный `rulebook.py` (58 кодов) + `/api/xl_codes`.
- Symbol modal: заголовок «Инфопорция/Функция», «Скопировать», «Вставить в трассировку».
- Сохранение не перезагружает дерево.
- 73 теста.


---

## Шаг 26 — 2026-11-29 — scheme references in editor

- sectionNames set из заголовков LTX;
- sectionTokenAt + showSectionTooltip + highlightSectionToken;
- click по `walker`/`walker2`/`meet@x` подсвечивает блок секции;
- graph active node синхронизируется.


---

## Шаг 27 — 2026-11-29 — ресёрч GULAG LTX (без реализации)

- Разобраны static/dynamic gulag LTX и полный путь job → `setup_logic`.
- Зафиксированы `logic@` roots, helper-секции, path-префиксы, `center_point`.
- Собраны цифры: 319 секций, 138 работ, 10 схем, 117 referenced, 21 шаблон.
- Найдены 8 path-заглушек и 7 текущих P2 (включая `danger_condition@gar_angar_seryi`).
- Написан `GULAG_LTX.md` и план этапов; код не менялся.


---

## Шаг 28 — 2026-11-29 — GULAG LTX: первый срез

- `core/gulag.py`: jobs, source/line, referenced roots, synthetic `[logic]`,
  job-scoped sections, `job_text` с сохранением source line numbers.
- `validate_gulag_job`: 0 P0/P1 на referenced; 8 P2 на корпусе.
- `gulag` CLI: list/job/summary.
- UI: вкладка Gulag, 138 работ, фильтр, synthetic editor.
- `center_point` и короткий suffix; `meet_enabled` не включались.
- 73 теста.


---

## Шаг 29 — 2026-11-29 — GULAG UX fixes

- `renderGulagList` grouped by source file with `<details>`.
- `job_text` keeps `[logic@...]` header; `analyze` transforms only the request text.
- `sectionTokenAt` ignores section header lines.
- Gulag screenshot updated; 73 tests.


---

## Шаг 30 — 2026-11-29 — Интерактивный граф

- `renderGraphSvg` переписан: SVG без минимальной ширины 640 px, начальный `fit` по контейнеру.
- `graph-expanded` — fixed-оверлей под топбаром; клик по узлу больше не меняет класс карточки.
- Колесо и кнопки меняют `scale`; `fit` учитывает ручные смещения узлов; `Сброс` возвращает масштаб 1.
- Перетаскивание узла делит дельту на текущий масштаб; фон — панорама.
- Sink-секции (`danger_condition`, `wounded`, …) сдвигаются вправо от всех родителей; barycenter-сортировка уменьшает пересечения.
- `setEdgeHighlight` подсвечивает рёбра выбранного узла; в деталях видны входящие источники.
- 74 теста; основной корпус 90 диагностик; GULAG 8 P2.


---

## Шаг 31 — 2026-11-29 — Перетаскивание узлов за viewBox

- Причина исчезновения: SVG по умолчанию клипует содержимое по `viewBox`; узел с отрицательным `y` пропадал.
- Добавлено `.graph-svg { overflow: visible; }`; клип работает только по `graph-wrap`.
- Проверено перетаскиванием `death` выше первой колонки: узел остаётся видимым.
- 74 теста.


---

## Шаг 32 — 2026-11-29 — вложенные схемы и danger_condition

- `xr_danger.script`: разобраны defaults, `^2` для дистанций, инерция,
  `ignore_types`, порядок фильтрации evaluator.
- Найдено: `ignore_distance_danger_hit` не читается, рабочее поле —
  `ignore_distance_hit`; `combat_ignore_cond` в `[combat_ignore]` тоже
  игнорируется, условия читаются из state-секции.
- `descriptions.py`: поле `details`, карточки generic-схем, `stype_label`.
- Новый `core/generic_schemes.py` и `docs/xr_logic/16_nested_schemes.md`.
- UI: пункт «Вложенные схемы», тип `мутанты` вместо `mobile`.
- 77 тестов.


---

## Шаг 33 — 2026-11-29 — туториалы и path flags

- Собраны 63 ссылки на неофициальные туториалы; оформлены как примеры,
  не как источник истины.
- Сверка с OLR: `move_mgr.script` подтверждает `a/p/s/sig/t/syn/sigtm`;
  `path_end` не найден.
- `danger`: расхождение defaults (150/150 против 50/50 в туториалах),
  отсутствие generic expiration/inertion.
- `registry.py`: добавлен разбор прямых `ini:r_string`/`ini:line_exist`;
  `sr_sound`, `mob_camp`, `mob_home`, `mob_jump` получили новые поля.
- `scheme_guides.py`: подробные блоки для walker/camper/remark, mob_*,
  sr_sound/sr_timer/sr_teleport, ph_door/ph_gate.
- 82 теста.


---

## Шаг 34 — 2026-11-29 — добиты все карточки

- `scheme_guides_extra.py`: 50 подробных блоков для оставшихся схем.
- 80/80 схем имеют `details`; тест `test_every_registered_scheme_has_details`.
- Проверены `sr_*` (свет, карта, таймер, телепорт, пси, вода, радиация,
  deadzone), `ph_*`, `heli_move`, `mob_*`, stalker-движение и OLR-сервис.
- Исправлены `sr_subtitle.showtime` (секунды), `sr_zone_dead` (не убивает,
  а отключает карту/ПДА и сажает батареи), `sr_particle.mode`.
- 82 теста.


---

## Шаг 35 — 2026-11-29 — маршрут assets

- Причина 404: `../assets/...` из отрендеренного Markdown резолвился в
  `/assets/...`, а сервер отдавал только `/ui/` и API.
- Добавлен `ASSETS_DIR` и маршруты `/assets/` + `/docs/assets/`.
- Content-Type берётся через `mimetypes`; проверено `image/jpeg`, 170830 байт.
- 82 теста.


---

## Шаг 36 — 2026-11-29 — tutorial-style карточки

- Все 80 `details` переписаны/расширены по образцу внешних туториалов:
  назначение, механика, поля, пример, ошибки.
- Добавлены модули `scheme_tutorials_sr/ph/stalker/olr/mob/misc`.
- Сервер показывает **Подробно** сразу после шапки; при наличии `details`
  короткий список «Как работает» не дублируется.
- Тест `test_details_are_substantial` требует минимум 600 символов.
- 82 теста.


---

## Шаг 37 — 2026-11-29 — ручная трассировка

- `analyze` больше не показывает trace; добавлены `startSimulation` и
  `resetSimulation` через `/api/simulate`.
- `invalidateSimulation` очищает результат при изменении текста/параметров.
- UI: инфопорции отдельно, advanced-параметры в `<details>`, кнопки
  «Начать»/«Сбросить», компактная сетка под узкую панель.
- `renderTrace`: русские подписи, статусы, группировка подряд идущих
  `no-match`, диапазоны времени, секции и эффекты.
- 82 теста.
