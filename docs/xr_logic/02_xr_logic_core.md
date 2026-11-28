# 02. Ядро `xr_logic`: контракты, storage, активация, переключение

**Версия 1.0 — 2026-11-28.**
**Файл:** `gamedata/scripts/xr_logic.script`, 1546 строк, SHA-256 `6602d830c7d02eee6a576c17f2edd766b1fc669fba192bbc0df640ba5e05b2aa`.
**Область:** только Lua-ядро; движковые вызовы — в `01_engine_runtime.md`, схемы — в `06`–`09`.

---

## 1. Роль файла

`xr_logic` — это:

- реестр активной схемы и её состояния в `db.storage`;
- парсер LTX-полей и condlist;
- диспетчер активации/деактивации схем;
- диспетчер событий (`activate_scheme`, `reset_scheme`, `deactivate`, `update`, `hit_callback`, ...);
- сериализация логики и `pstor` в сейв.

Он **не** содержит логики конкретных схем. Схема — это отдельный файл, зарегистрированный в `modules.script`; `xr_logic` вызывает у неё `set_scheme`, `add_to_binder` и события.

---

## 2. Важное предупреждение о «контракте» в шапке

Строки 7–105 файла — это большой комментарий `--[[ ... --]]`, а не код. В нём перечислены «функции, которые разрешено вызывать из других скриптов», в том числе:

```lua
function gulag_activate(npc, ini, section, gulag_name, death, combat, actor_dialogs, trade, hit)
```

**В OLR `gulag_activate` не реализован.** Поиск по всем `gamedata/scripts/*.script` не находит определения вне комментария и не находит вызовов. Это исторический контракт из vanilla/старой ветки; активацией через гулаг теперь занимается `xr_gulag.script` (`gulag:setup_logic` → `xr_logic.configure_schemes` → `activate_by_section`).

Практический вывод: не считать шапку API-справочником. Реальные функции начинаются с `local ini_file_cache` (строка 119) и `configure_schemes` (строка 130).

---

## 3. `db.storage`: две уровни хранения

`db.storage` — обычная Lua-таблица `[object_id] = storage`. У одного объекта есть **корневой storage** и **подхранилища схем**.

### 3.1. Корневой storage

Создаётся биндером в `reinit` (например, `xr_motivator.script:47-51`):

```lua
db.storage[self.object:id()] = { followers = {} }
self.st = db.storage[self.object:id()]
```

Поля, которые добавляет `xr_logic` и биндеры:

| Поле | Кто пишет | Смысл |
|---|---|---|
| `object` | `db.add_obj` | ссылка на `game_object` |
| `followers` | `xr_motivator:reinit` | список компаньонов |
| `state_mgr` | `xr_motivator:reinit` | менеджер состояний тела |
| `move_mgr` | `xr_motivator:reinit` | менеджер движения |
| `active_section` | `xr_logic` | имя активной секции или `nil` |
| `active_scheme` | `xr_logic` | имя схемы (префикс) |
| `gulag_name` | `xr_logic` | имя гулага или `""` |
| `stype` | `xr_logic` | `modules.stype_*` |
| `ini` | `xr_logic` | фактический `ini_file` |
| `ini_filename` | `xr_logic` | путь к LTX |
| `section_logic` | `xr_logic` | имя корневой секции `[logic]` |
| `activation_time` | `xr_logic` | `time_global()` активации |
| `activation_game_time` | `xr_logic` | игровое время активации |
| `overrides` | `xr_logic` | общие переопределения |
| `pstor` | `xr_logic` | сохраняемые пары ключ-значение |
| `loaded_*` | `xr_logic` | прочитанные из сейва значения до активации |
| `inventory_box` и др. | биндеры | служебные поля |

### 3.2. Подхранилище схемы

`assign_storage_and_bind` создаёт `db.storage[id][scheme]`:

```lua
db.storage[npc_id][scheme] = {}
st = db.storage[npc_id][scheme]
st.npc = npc
_G[schemes[scheme]].add_to_binder(npc, ini, scheme, section, st)
st.scheme = scheme
st.section = section
st.ini = ini
```

Дальше схема сама добавляет поля: `logic`, `actions`, `signals`, `path_walk`, `path_look`, и т.д. `assign_storage_and_bind` **не очищает** старое подхранилище; схема обязана сделать это в `reset_scheme`/`activate_scheme`.

Типичная структура:

```text
db.storage[id]
├── object
├── active_section = "walker2"
├── active_scheme  = "walker"
├── stype          = modules.stype_stalker
├── ini            = ini_file
├── ini_filename   = "scripts\\levels\\...ltx"
├── section_logic  = "logic"
├── pstor          = { ... }
├── walker         = { npc, scheme="walker", section="walker2", ini, logic, actions, signals, path_walk, ... }
├── danger         = { ... }
├── combat         = { ... }
├── combat_ignore  = { ... }
└── meet           = { ... }
```

---

## 4. Инициализация: `initialize_obj`

`xr_logic.script:1514-1546`:

```lua
function initialize_obj(obj, st, loaded, actor, stype)
    if not loaded then
        local ini_filename = "<customdata>"
        local ini = get_customdata_or_ini_file(obj, ini_filename)
        ini = xr_logic.configure_schemes(obj, ini, ini_filename, stype, "logic", nil)
        local sect = xr_logic.determine_section_to_activate(obj, ini, "logic", actor)
        xr_logic.activate_by_section(obj, ini, sect, false)
    else
        local ini_filename = st.loaded_ini_filename
        if ini_filename then
            local ini = get_customdata_or_ini_file(obj, ini_filename)
            ini = xr_logic.configure_schemes(obj, ini, ini_filename, stype, st.loaded_section_logic, st.loaded_gulag_name)
            xr_logic.activate_by_section(obj, ini, st.loaded_active_section, true)
        else
            -- восстановление, если в spawn custom data есть [logic]
        end
    end
end
```

### 4.1. Новая игра / первый онлайн

1. `ini_filename = "<customdata>"`.
2. `get_customdata_or_ini_file` берёт `obj:spawn_ini()`; если его нет — `scripts\dummy.ltx`.
3. `configure_schemes(..., "logic", nil)`.
4. `determine_section_to_activate(..., "logic", actor)` читает `[logic] active`.
5. `activate_by_section(..., loading=false)`.

### 4.2. Загрузка сейва

1. `st.loaded_ini_filename` уже прочитан в `load_obj`.
2. `get_customdata_or_ini_file` открывает сохранённый LTX (или `<customdata>`).
3. `configure_schemes(..., st.loaded_section_logic, st.loaded_gulag_name)`.
4. `activate_by_section(..., st.loaded_active_section, loading=true)`.

`loading=true` важно: `activate_by_section` не перезаписывает `activation_time`/`activation_game_time` (они восстановлены `load_logic`), и схемы могут выбрать «загруженную» ветку поведения.

### 4.3. Восстановление без `loaded_ini_filename`

Если сейв старый/битый и `loaded_ini_filename == nil`, но у объекта `clsid() == 86` и в `spawn_ini` есть `[logic]`, логика восстанавливается как новая. `clsid() == 86` нужно проверить по таблице классов; в OLR это, вероятно, `script_stalker`/`actor` — уточнить в `appendix/source_map.md`.

---

## 5. `configure_schemes`

`xr_logic.script:130-206`.

### 5.1. Алгоритм

1. Взять/создать `db.storage[npc:id()]`.
2. Если уже есть `st.active_section` — послать старой схеме `deactivate`.
3. Если `section_logic` не существует:
   - без `gulag_name` — использовать исходный `ini` (объект без логики);
   - с `gulag_name` — `abort`, потому что гулаг обязан иметь секцию.
4. Прочитать `cfg` из `section_logic`:
   - если задан — открыть внешний LTX и **рекурсивно** вызвать `configure_schemes` с тем же `section_logic`;
   - иначе — использовать текущий `ini`.
5. `disable_generic_schemes(npc, stype)`.
6. `enable_generic_schemes(actual_ini, npc, stype, section_logic)`.
7. Для `stype_stalker` или `clsid.script_trader` — `trade_manager.trade_init(npc, trade_ini)`.
8. Сбросить `active_section/active_scheme`, записать `gulag_name`, `stype`, `ini`, `ini_filename`, `section_logic`.
9. Вернуть `st.ini`.

### 5.2. `cfg`

`cfg` — это путь к другому LTX относительно `gamedata` (например, `scripts\levels\...\npc.ltx`). Он позволяет:

- держать в spawn custom data только `[logic]` с `cfg = ...`;
- хранить состояния в `config/scripts/...`;
- переиспользовать один файл для нескольких объектов.

`get_ini` кэширует `ini_file` по имени файла. Один и тот же файл — один объект; не мутируйте его из схем.

### 5.3. Почему `configure_schemes` вызывает `disable/enable generic`

Generic-схемы (`danger`, `combat`, `combat_ignore`, `meet`, `death`, ...) зависят от активной секции: они читают поля из `section_logic` и подсекций. При смене секции их нужно пересобрать. `disable_generic_schemes` снимает старые обработчики, `enable_generic_schemes` ставит новые.

---

## 6. `determine_section_to_activate`

`xr_logic.script:209-227`.

```lua
if not ini:section_exist(section_logic) then return "nil" end

local active_section_cond = cfg_get_condlist(ini, section_logic, "active", npc)
if not active_section_cond then
    abort("... unable to find field 'active'")
end
local active_section = pick_section_from_condlist(actor, npc, active_section_cond.condlist)
if not active_section then
    abort("... section 'active' has no conditionless else clause")
end
return active_section
```

Следствия:

- `active` обязателен, если секция `logic` существует.
- `active` — полноценный condlist, а не просто имя секции.
- Последняя ветка должна быть без условий (else), иначе при невыполнении всех условий — `abort`.
- `active = nil` — легальное отключение: `activate_by_section` увидит `"nil"` и очистит активную схему.
- Если `section_logic` нет, возвращается `"nil"`; `activate_by_section` корректно отключит логику.

---

## 7. Generic-схемы: `disable` и `enable`

### 7.1. `disable_generic_schemes` (`:232-260`)

Для `stype_stalker`:

```lua
xr_combat.disable_scheme(npc, "combat")
if xrs_ladder then xrs_ladder.disable_scheme(npc, "ai_ladders") end
if xrs_trade then xrs_trade.disable_scheme(npc, "trader") end
if olr_ai_hideout then olr_ai_hideout.disable_scheme(npc, "olr_hideout") end
xr_use.disable_scheme(npc, "use")
xr_hit.disable_scheme(npc, "hit")
xr_meet.disable_scheme(npc, "actor_dialogs")
xr_heli_hunter.disable_scheme(npc, "heli_hunter")
xr_combat_ignore.disable_scheme(npc, "combat_ignore")
if olr_ai_trade then olr_ai_trade.disable_scheme(npc, "ai_tradings") end
```

Для `stype_mobile`: `mob_combat`, `mob_trade`.
Для `stype_item`: `ph_on_hit`.
Для `stype_heli`: `xr_hit`.

### 7.2. `enable_generic_schemes` (`:263-367`)

Для `stype_stalker`:

- `xr_danger.set_danger(npc, ini, "danger", "danger")` — всегда;
- `xrs_ladder.set_scheme(..., "ai_ladders", "ai_ladders")` — если модуль есть;
- `xrs_trade.set_scheme(..., "trader", "trader")` — если модуль есть;
- `olr_ai_hideout.set_scheme(..., "olr_hideout", "olr_hideout")` — если модуль есть (в текущем рабочем дереве вызывается дважды: до и после `combat_ignore`; это отдельный баг/порядок, см. `JOURNAL`);
- `on_combat` → `xr_combat.set_combat_checker`;
- `stalker_generic.reset_invulnerability`;
- `on_use` → `xr_use.set_use_checker`;
- `info` → `stalker_generic.set_npc_info`;
- `on_hit` → `xr_hit.set_hit_checker`;
- `actor_dialogs` → `xr_meet.set_actor_dialogs`;
- `wounded` → `xr_wounded.set_wounded`;
- `xr_help_wounded.set_help_wounded`;
- `xr_abuse.set_abuse`;
- `meet` → `xr_meet.set_meet`;
- `on_death` → `xr_death.set_death`;
- снова `reset_invulnerability`;
- `heli_hunter` → `xr_heli_hunter.set_scheme`;
- `combat_ignore` → `xr_combat_ignore.set_combat_ignore_checker`;
- OLR-схемы: `olr_ai_corpse_detection`, `olr_ai_gather_items`, `olr_ai_trade` (если модули есть).

Для `stype_mobile`:

- `on_combat` → `mob_combat.set_scheme`;
- `on_death` → `mob_death.set_scheme`;
- `on_trade` → `mob_trade.set_scheme`;
- `on_hit` → `xr_hit.set_hit_checker`;
- `mob_panic.set_scheme`.

Для `stype_item`: `on_hit` → `ph_on_hit.set_scheme`.
Для `stype_heli`: `on_hit` → `xr_hit.set_hit_checker`.

### 7.3. Важное следствие

`enable_generic_schemes` вызывается **до** `activate_by_section`. Значит, generic-схемы читают поля из `section_logic` (корневой `[logic]`), а не из активной секции. Схемные поля (`danger`, `meet`, `combat_ignore` и т.д.) читаются позже, в `reset_generic_schemes_on_scheme_switch`, уже из активной секции.

---

## 8. `reset_generic_schemes_on_scheme_switch`

`xr_logic.script:451-499`.

Для `stype_stalker`:

```lua
xr_meet.dialog_manager_reset(npc, st.stype)
xr_meet.reset_meet(npc, scheme, st, section)
xr_abuse.reset_abuse(npc, scheme, st, section)
xr_wounded.reset_wounded(npc, scheme, st, section)
xr_help_wounded.reset_help_wounded(npc, scheme, st, section)
xr_death.reset_death(npc, scheme, st, section)
xr_danger.reset_danger(npc, scheme, st, section)
stalker_generic.reset_threshold(npc, scheme, st, section)
stalker_generic.reset_invulnerability(npc, st.ini, section)
stalker_generic.reset_show_spot(npc, scheme, st, section)
```

Для mobile: `dialog_manager_reset`, `mob_release`, bloodsucker visibility, `mob_panic.reset_panic`, `reset_invulnerability`.
Для item: снять `use_object`, `set_nonscript_usable(true)`, для `clsid.car` — `destroy_car` + `mob_release`.

Этот вызов происходит **после** `assign_storage_and_bind` новой схемы? Нет: порядок в `activate_by_section`:

1. `cfg_get_overrides`;
2. `reset_generic_schemes_on_scheme_switch`;
3. `set_scheme` новой схемы.

То есть generic-схемы сбрасываются **до** того, как новая схема создаст своё подхранилище. Это важно: `reset_*` читают `st.ini`, `schema`, `section`, но не `st[scheme]`.

---

## 9. `activate_by_section`

`xr_logic.script:372-441`.

### 9.1. Проверки

```lua
if loading == nil then abort("loading field is nil") end
if db.storage[id].active_section then
    abort("trying to activate more than one schemes at once")
end
```

### 9.2. Таймеры

Если `not loading`:

```lua
db.storage[id].activation_time = time_global()
db.storage[id].activation_game_time = game.get_game_time()
```

### 9.3. `section == "nil"`

```lua
db.storage[id].overrides = nil
reset_generic_schemes_on_scheme_switch(npc, "nil", "nil")
db.storage[id].active_section = nil
db.storage[id].active_scheme = nil
return
```

### 9.4. Обычная секция

```lua
if ini:section_exist(section) then
    local scheme = utils.get_scheme_by_section(section)
    if scheme == nil then abort(...) end
    db.storage[id].overrides = cfg_get_overrides(ini, section, npc)
    reset_generic_schemes_on_scheme_switch(npc, scheme, section)
    local filename = schemes[scheme]
    if filename == nil then abort("scheme is not registered") end
    if not _G[filename] then abort("can't call ...set_scheme() - nil") end
    _G[filename].set_scheme(npc, ini, scheme, section, storage.gulag_name)
    db.storage[id].active_section = section
    db.storage[id].active_scheme = scheme
    if stype == stype_stalker then
        utils.send_to_nearest_accessible_vertex(npc, npc:level_vertex_id())
        issue_event(npc, storage[scheme], "activate_scheme", loading, npc)
    else
        issue_event(npc, storage[scheme], "reset_scheme", loading, npc)
    end
else
    abort("section does not exist")
end
```

Порядок критичен:

1. `overrides` — до сброса generic;
2. `reset_generic_schemes_on_scheme_switch` — до `set_scheme`;
3. `set_scheme` — создаёт/настраивает storage схемы и action-ы;
4. `active_section/active_scheme` — только после успешного `set_scheme`;
5. `send_to_nearest_accessible_vertex` — только stalker;
6. `activate_scheme` (stalker) или `reset_scheme` (остальные).

### 9.5. Почему `active_section` ставится после `set_scheme`

Потому что `set_scheme` может вызвать `xr_logic.is_active`/`try_switch` и не должен видеть новую секцию как уже активную. Если поставить раньше, схемы могут повести себя неправильно.

---

## 10. `assign_storage_and_bind`

`xr_logic.script:501-523`.

```lua
local st
if not db.storage[id][scheme] then
    db.storage[id][scheme] = {}
    st = db.storage[id][scheme]
    st.npc = npc
    _G[schemes[scheme]].add_to_binder(npc, ini, scheme, section, st)
else
    st = db.storage[id][scheme]
end
st.scheme = scheme
st.section = section
st.ini = ini
return st
```

Особенности:

- `add_to_binder` вызывается **один раз** на объект/схему. При повторной активации той же схемы action-ы не пересоздаются, только обновляются поля.
- Старые поля не удаляются. Если схема не очистит их в `reset_scheme`, они останутся.
- `st.npc` ставится только при первом создании.
- Если `schemes[scheme]` нет — `_G[nil]` → ошибка; но `activate_by_section` уже проверил `filename`.

---

## 11. События: `subscribe_action_for_events` и `issue_event`

### 11.1. Подписка

`xr_logic.script:525-541`:

```lua
function subscribe_action_for_events(npc, storage, new_action)
    if not storage.actions then storage.actions = {} end
    storage.actions[new_action] = true
end
```

`storage` — подхранилище конкретной схемы. `new_action` — Lua-объект action.

### 11.2. Рассылка

`xr_logic.script:544-577`:

```lua
function issue_event(npc, st, event_fn, ...)
    if not st or not st.actions then return end
    ...
    for action_ptr, is_active in pairs(st.actions) do
        if is_active and action_ptr[event_fn] then
            action_ptr[event_fn](action_ptr, ...)
            activation_count = activation_count + 1
        end
    end
end
```

Особенности:

- Если метод не определён — молча пропускается.
- Порядок обхода `pairs` не гарантирован; не полагайтесь на порядок нескольких action-ов.
- `issue_event` не проверяет, что схема активна; это делают вызывающие.
- `tracy`-зоны включаются всегда, даже если `event_fn` — `save`.

---

## 12. Переключение секций

### 12.1. `switch_to_section` (`:689-707`)

```lua
if section == nil or section == "" then return false end
local active_section = db.storage[id].active_section
if active_section == section then return false end

if active_section then
    issue_event(npc, db.storage[id][db.storage[id].active_scheme], "deactivate", npc)
end

db.storage[id].active_section = nil
db.storage[id].active_scheme = nil
activate_by_section(npc, st.ini, section, false)
return true
```

- Переход в ту же секцию — `false`, **но** `pick_section_from_condlist` уже применил `infop_set` до этого. Побочные эффекты повторяются.
- `deactivate` шлётся старой схеме до очистки.
- `activate_by_section` вызывается с `loading=false`, поэтому таймеры сбрасываются.
- Если `activate_by_section` упадёт, `active_section` останется `nil` — объект без схемы.

### 12.2. `try_switch_to_another_section` (`:717-816`)

Перебирает `st.logic` (таблица условий, собранная `cfg_get_switch_conditions`) и для каждого условия:

| `cname` | Проверка | Особенность |
|---|---|---|
| `on_actor_dist_le` | `see_actor(npc) and distance <= v1` | нужна видимость |
| `on_actor_dist_le_nvis` | `distance <= v1` | без видимости |
| `on_actor_dist_ge` | `see_actor(npc) and distance > v1` | строго `>`, чтобы не пересекаться с `le` |
| `on_actor_dist_ge_nvis` | `distance > v1` | без видимости |
| `on_signal` | `st.signals[v1]` | сигнал не сбрасывается здесь |
| `on_info` | всегда вызывает `pick_section_from_condlist` | условия внутри condlist |
| `on_timer` | `time_global() >= activation_time + v1` | от активации секции |
| `on_game_timer` | `game_time:diffSec(activation_game_time) >= v1` | игровое время |
| `on_actor_in_zone` | `utils.npc_in_zone(actor, db.zone_by_name[v1])` | зона по имени |
| `on_actor_not_in_zone` | инверсия | |
| `on_npc_in_zone` | `utils.npc_in_zone(level.object_by_id(c.npc_id), db.zone_by_name[v2])` | `npc_id` из story_id |
| `on_npc_not_in_zone` | инверсия | |
| `on_actor_inside` | `utils.npc_in_zone(actor, npc)` | актор внутри NPC-зоны |
| `on_actor_outside` | инверсия | |

Если условие сработало и `pick_section_from_condlist` вернул секцию, вызывается `switch_to_section`; если он вернул `true`, цикл прерывается.

Если имя условия неизвестно — `abort("unknown condition ...")`.

### 12.3. `cfg_get_switch_conditions` и нумерация

`xr_logic.script:1100-1134`:

```lua
add_conditions(cfg_get_number_and_condlist, "on_actor_dist_le")
...
add_conditions(cfg_get_condlist, "on_info")
...
```

`add_conditions` читает `cond`, `cond..2`, `cond..3`, ... и останавливается на первом `nil`.

Следствие: **нельзя пропускать номера**. Если есть `on_info2`, но нет `on_info`, `on_info2` не будет прочитан. Если есть `on_info` и `on_info3`, но нет `on_info2`, `on_info3` потеряется. Это частая ошибка.

### 12.4. `is_active` (`:818-828`)

```lua
if st.section == nil then abort(...) end
return st.section == db.storage[id].active_section
```

Используется в evaluator-ах и в схемах, чтобы понять, активна ли их секция. Если `st.section` не задан — `abort`.

---

## 13. Condlist: парсер и `pick_section_from_condlist`

Подробно — в `03_condlist.md`. Здесь только контракт:

- `parse_condlist(npc, section, field, src)` возвращает таблицу веток или `nil`.
- Кэш `condlist_cache[src]` общий; таблица read-only.
- `pick_section_from_condlist(actor, npc, condlist)` возвращает имя секции или `nil`.
- `nil` означает «ни одна ветка не подошла»; вызывающий должен решить, что делать.
- `never` возвращает `nil` после применения `infop_set`.

---

## 14. `cfg_get_*` и оверрайды

### 14.1. Чтение полей

`cfg_get_string`/`cfg_get_bool`/`cfg_get_number` в `utils.script`:

- проверяют `section_exist` и `line_exist`;
- кэшируют значение в `cfg_cache` (по `ini`, секции, полю);
- при `mandatory == true` и отсутствии — `abort`;
- `cfg_get_string` умеет `gulag_name`: возвращает `gulag_name .. "_" .. value`.

`xr_logic.cfg_get_*_and_condlist`:

- `cfg_get_number_and_condlist` — `number|condlist`;
- `cfg_get_string_and_condlist` — `string|condlist`;
- `cfg_get_two_strings_and_condlist` — `string1|string2|condlist`;
- `cfg_get_condlist` — `condlist`;
- `base_name` — имя поля без завершающих цифр;
- `v1/v2` — параметры;
- `condlist` — разобранная таблица.

### 14.2. `cfg_get_overrides` (`:1136-1169`)

Читает из активной секции:

- `heli_hunter` — condlist;
- `combat_ignore_cond` — condlist;
- `combat_ignore_keep_when_attacked` — bool;
- `combat_type` — condlist;
- `on_combat` — condlist;
- `companion_enabled` — bool;
- `no_loot` — bool (OLR);
- `soundgroup` или `center_point` для `kamp`.

Это поля, которые действуют поверх схемы и читаются generic-схемами. Если поле задано в `[logic]`, а не в активной секции, `cfg_get_overrides` его не увидит (он смотрит `section`).

### 14.3. `generic_scheme_overrides`

```lua
function generic_scheme_overrides(npc)
    return db.storage[npc:id()].overrides
end
```

Возвращает таблицу или `nil`. Используется схемами/модулями, которым нужно знать общие переопределения.

---

## 15. `pstor`: сохраняемые пары ключ-значение

`xr_logic.script:1253-1385`.

Типы:

| Тип | Код | Запись | Чтение |
|---|---|---|---|
| number | 0 | `w_u8`, `w_float` | `r_u8`, `r_float` |
| string | 1 | `w_u8`, `w_stringZ` | `r_u8`, `r_stringZ` |
| boolean | 2 | `w_u8`, `w_bool` | `r_u8`, `r_bool` |

`pstor_store(obj, varname, val)`:

- принимает только `number`, `string`, `boolean`;
- иначе `log1` + `abort`;
- `nil` не сохраняется (нельзя «удалить» через store).

`pstor_retrieve(obj, varname, defval)` — возвращает значение или `defval`.

`pstor_clear(obj, varname)` — удаляет ключ.

`pstor_save_all`:

- если `pstor` нет — создаёт пустой;
- пишет количество;
- для каждого ключа — имя, тип, значение.

`pstor_load_all`:

- читает количество;
- если `> 20` и объект не `single_player`/actor — пытается восстановить, читая только 20;
- читает ключи; неизвестный тип — `pstor[varname] = nil` (не падает).

Практика: `pstor` — единственный безопасный способ добавить новое сохраняемое поле без изменения бинарного формата `save_obj`. Но и он требует, чтобы тип был стабилен.

---

## 16. `save_obj` / `load_obj`

### 16.1. `save_obj` (`:1387-1438`)

Порядок:

1. `set_save_marker(packet, "save", false, "object"..name)`;
2. `ini_filename` (`""` если nil);
3. `section_logic` (`""` если nil);
4. `active_section` (`""` если nil);
5. `gulag_name` (`""` если nil);
6. `save_logic` — `activation_time - time_global()` (s32) и `activation_game_time` (CTime);
7. если есть `active_scheme` — `issue_event(..., "save")`;
8. `pstor_save_all`;
9. закрывающий маркер.

### 16.2. `load_obj` (`:1441-1492`)

1. `set_save_marker(reader, "load", false, ...)`;
2. `ini_filename` → `loaded_ini_filename` (`""` → nil);
3. `section_logic` → `loaded_section_logic`;
4. `active_section` → `loaded_active_section` (`""` → `"nil"`);
5. `gulag_name` → `loaded_gulag_name`;
6. `load_logic` — восстанавливает `activation_time` относительно текущего `time_global()`;
7. `pstor_load_all`;
8. закрывающий маркер.

`loaded_*` не активируют схему; это делает `initialize_obj` в `net_spawn` биндера.

---

## 17. Гулаг и динамические LTX

### 17.1. `get_customdata_or_ini_file` (`:1495-1512`)

- `filename == "<customdata>"` → `npc:spawn_ini()` или `scripts\dummy.ltx`;
- `filename` начинается с `*` → `gulag_tasks.loadLtx(prefix, suffix)` — динамический LTX;
- иначе → `get_ini(filename)`.

### 17.2. `xr_gulag`

`xr_gulag.script:1348-1402` — `setup_gulag_and_logic_on_spawn`:

- определяет `smart_terrain_id`;
- если смарт-террейн есть:
  - `strn:initialize_if_needed()`;
  - `strn.gulag:object_setup_online(...)`;
  - если `need_setup_logic` — гулаг сам вызовет `setup_logic`;
  - иначе — `xr_logic.initialize_obj` с `pcall`;
- если смарта нет — `initialize_obj` с `pcall`.

`gulag:setup_logic` (`:1017-1026`):

```lua
xr_logic.configure_schemes(obj, self.ltx, self.ltx_name, self:get_stype(obj:id()), section, self.name)
local sect = xr_logic.determine_section_to_activate(obj, self.ltx, section, db.actor)
if utils.get_scheme_by_section(section) == "nil" then
    abort("don't use section 'nil'!")
end
xr_logic.activate_by_section(obj, self.ltx, sect, false)
```

То есть для объектов в гулаге LTX берётся из смарт-террейна (`self.ltx`), а не из spawn custom data. `gulag_name` добавляется к именам путей/секций.

---

## 18. Инварианты и типовые ошибки

1. **Одна активная схема.** `activate_by_section` делает `abort`, если `active_section` уже задан. Нельзя активировать две схемы вручную.
2. **`loading` обязателен.** `nil` → `abort`.
3. **`active` без else → `abort`.**
4. **`section` должна существовать в `ini`.** Иначе `abort`.
5. **Схема должна быть зарегистрирована.** `schemes[scheme] == nil` → `abort`.
6. **Файл схемы должен загрузиться.** `_G[filename] == nil` → `abort`.
7. **`set_scheme` должен существовать.** Иначе вызов `nil` → ошибка.
8. **`on_*` с пропущенным номером не читается.**
9. **`on_info` срабатывает каждый `update`, пока условия выполнены.** Если цель — та же секция, `switch_to_section` вернёт `false`, но `infop_set` уже применится.
10. **`on_signal` не сбрасывает сигнал.** Сброс — на активации схемы (`st.signals = {}`).
11. **`pstor` не принимает `nil`/таблицы.** Только number/string/boolean.
12. **`cfg_get_overrides` не смотрит в `[logic]`.** Только в активную секцию.
13. **Generic-схемы читают `[logic]`, схемные — активную секцию.** Не путать.
14. **`reset_danger` предполагает, что `set_danger` уже создал `st.danger`.** Если generic-схема отключена, возможен `nil`.
15. **`gulag_activate` из шапки не существует.** Не вызывать.

---

## 19. Справочник функций

| Функция | Строка | Назначение |
|---|---:|---|
| `configure_schemes` | 130 | Выбрать ini, сбросить/включить generic, сохранить метаданные |
| `determine_section_to_activate` | 209 | Прочитать `active` и выбрать секцию |
| `disable_generic_schemes` | 232 | Снять общие схемы |
| `enable_generic_schemes` | 263 | Включить общие схемы |
| `activate_by_section` | 372 | Активировать секцию |
| `reset_generic_schemes_on_scheme_switch` | 451 | Сбросить общие схемы под новую секцию |
| `assign_storage_and_bind` | 501 | Создать storage схемы и вызвать `add_to_binder` |
| `subscribe_action_for_events` | 525 | Подписать action на события |
| `unsubscribe_action_from_events` | 535 | Отписать action |
| `issue_event` | 544 | Разослать событие |
| `pick_section_from_condlist` | 580 | Выбрать ветку condlist |
| `switch_to_section` | 689 | Переключить секцию |
| `try_switch_to_another_section` | 717 | Проверить условия перехода |
| `is_active` | 818 | Активна ли секция схемы |
| `parse_infop` | 876 | Разобрать `+/-/~/=/!` |
| `parse_condlist` | 934 | Разобрать condlist |
| `cfg_get_switch_conditions` | 1100 | Собрать все `on_*` |
| `cfg_get_overrides` | 1136 | Прочитать общие переопределения |
| `generic_scheme_overrides` | 1197 | Вернуть overrides |
| `mob_release` | 1201 | Отпустить монстра из скрипта |
| `mob_capture` | 1207 | Захватить монстра |
| `mob_captured` | 1221 | Проверить захват |
| `save_logic` | 1225 | Сохранить таймеры |
| `load_logic` | 1239 | Загрузить таймеры |
| `pstor_store` | 1260 | Записать pstor |
| `pstor_retrieve` | 1282 | Прочитать pstor |
| `pstor_clear` | 1306 | Удалить ключ |
| `pstor_save_all` | 1313 | Сохранить pstor |
| `pstor_load_all` | 1347 | Загрузить pstor |
| `save_obj` | 1387 | Сохранить логику |
| `load_obj` | 1441 | Загрузить логику |
| `get_customdata_or_ini_file` | 1495 | Получить ini |
| `initialize_obj` | 1514 | Инициализировать логику |

---

## 20. Открытые вопросы

- `gulag_activate` — удалить из шапки или реализовать? Сейчас это мёртвый контракт.
- `olr_ai_hideout` вызывается дважды в `enable_generic_schemes`; проверить, не дублирует ли `add_to_binder`/callback.
- `on_info` в `[logic]` (1 файл) — кто его читает? Похоже, никто; проверить.
- `clsid() == 86` — уточнить класс.
- `pstor` при смене схемы: очищается ли? В коде сброс закомментирован; проверить на практике.
