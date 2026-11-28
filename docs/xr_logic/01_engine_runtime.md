# 01. Движок и рантайм: как Lua-схема превращается в поведение

**Версия 1.0 — 2026-11-28.**
**Снимок:** `olr_engine` HEAD `55fbe766`, `OLR` HEAD `29a551c23` + рабочее дерево.
**Область:** только те части X-Ray 1.6 OLR, которые участвуют в XR Logic: объект, биндер, planner, evaluator/action, callbacks, автозагрузка скриптов, save/load.

---

## 1. Зачем вообще движок

`xr_logic.script` — это Lua-диспетчер. Он не получает управление сам по себе: его вызывают биндеры, которые движок создаёт и вызывает в строго определённые моменты. Если не знать этот контур, легко решить, что схема «сама» активируется из LTX, хотя на самом деле её активирует `net_spawn` биндера через `xr_gulag`/`initialize_obj`.

Упрощённая цепочка:

```text
CGameObject::net_Spawn
  -> CScriptBinder::reload       -> Lua binder:reload
  -> CScriptBinder::reinit       -> Lua binder:reinit
  -> CScriptBinder::load         -> Lua binder:load        (если есть client_data)
  -> CScriptBinder::net_Spawn    -> Lua binder:net_spawn
       -> xr_gulag.setup_gulag_and_logic_on_spawn
            -> xr_logic.initialize_obj
                 -> configure_schemes
                 -> determine_section_to_activate
                 -> activate_by_section
                      -> scheme.set_scheme
                      -> scheme.add_to_binder
                      -> issue_event("activate_scheme"/"reset_scheme")
```

Дальше каждый кадр/тик:

```text
CGameObject::shedule_Update
  -> CScriptBinder::shedule_Update -> Lua binder:update
       -> xr_logic.issue_event(active_scheme_storage, "update", delta)
            -> action_<scheme>:execute()
                 -> move_mgr / state_mgr / ...
                 -> xr_logic.try_switch_to_another_section()
```

И планировщик:

```text
CActionPlanner::update
  -> solve()
  -> finalize() старого action (если сменился)
  -> initialize() нового action
  -> execute()
```

---

## 2. `CGameObject` и `CScriptBinder`

### 2.1. Точка входа `net_Spawn`

`CGameObject::net_Spawn` в `xrGame/gameobject.cpp` делает несколько вещей подряд. Для нас важны строки 331–353 и 360–439:

```cpp
// gameobject.cpp:331-353 (упрощено)
reload(*cNameSect());
CScriptBinder::reload(*cNameSect());

reinit();
CScriptBinder::reinit();

// gameobject.cpp:360-367
if (!E->client_data.empty()) {
    IReader ireader(&*E->client_data.begin(), E->client_data.size());
    net_Load(ireader);
}

// gameobject.cpp:430-439
spawn_supplies();
ret = CScriptBinder::net_Spawn(DC);
```

Отсюда точный порядок для Lua-биндера:

1. `reload(section)` — движок читает `script_binding` из секции и вызывает функцию, которая создаёт биндер (`bind_object`).
2. `reinit()` — биндер создаёт `db.storage[id]`, ставит базовые callback-и.
3. `load(reader)` — только если в spawn-объекте есть `client_data` (обычно при загрузке сейва).
4. `net_spawn(sobject)` — биндер получает серверный объект, регистрирует объект в `db`, вызывает `xr_gulag.setup_gulag_and_logic_on_spawn` (для сталкеров/монстров) или откладывает `initialize_obj` до первого `update` (для физических объектов/рестрикторов).

Это совпадает с комментарием в шапке `xr_motivator.script:4-8`:

```text
порядок вызова методов биндера:
reload
reinit
load
net_spawn
```

### 2.2. `CScriptBinder` — мост C++ → Lua

`CScriptBinder` хранит `CScriptBinderObject *m_object`. Каждый метод обёрнут в `try/catch`; при ошибке Lua движок пишет traceback, вызывает `_g.binder_error_msg()` и делает `clear()` — биндер отваливается.

Ключевые методы (`xrGame/script_binder.cpp`):

| C++ | Lua-метод | Когда |
|---|---|---|
| `reload(section)` | `reload(section)` | при спавне, после чтения `script_binding` |
| `reinit()` | `reinit()` | при спавне, после `reload` |
| `net_Spawn(DC)` | `net_spawn(sobject)` | при спавне, после `load` |
| `net_Destroy()` | `net_destroy()` | при удалении объекта |
| `shedule_Update(dt)` | `update(delta)` | каждый тик объекта |
| `save(packet)` | `save(packet)` | при сохранении |
| `load(reader)` | `load(reader)` | при загрузке |
| `net_SaveRelevant()` | `net_save_relevant()` | решает, сохранять ли объект |
| `net_Relcase(obj)` | `net_Relcase(obj)` | при удалении связанного объекта |

`CScriptBinderObjectWrapper` (`xrGame/script_binder_object_wrapper.cpp`) вызывает Lua по имени. Например:

```cpp
// script_binder_object_wrapper.cpp:97-106
bool CScriptBinderObjectWrapper::net_Spawn(SpawnType DC)
{
    bool result;
    result = (luabind::call_member<bool>(this, "net_spawn", DC));
    return result;
}
```

Важно: если Lua-метод не определён, Luabind обычно падает/логирует ошибку; базовые методы `CScriptBinderObject` — пустые заглушки. Поэтому `net_save_relevant` должен быть определён, если биндер хочет сохраняться.

### 2.3. `script_binding` и создание биндера

`CScriptBinder::reload` (`script_binder.cpp:90-160`) ищет в секции объекта строку `script_binding`:

```cpp
if (!pSettings->line_exist(section,"script_binding"))
    return;

luabind::functor<void> lua_function;
if (!ai().script_engine().functor(pSettings->r_string(section,"script_binding"), lua_function)) {
    ...
}
lua_function(game_object ? game_object->lua_game_object() : 0);
```

Типичные значения в OLR:

| `script_binding` | Что создаёт |
|---|---|
| `xr_motivator.AddToMotivator` | `motivator_binder` для сталкеров |
| `bind_monster.bind` | `generic_object_binder` для монстров |
| `bind_physic_object.init` | `generic_physics_binder` для физических объектов |
| `bind_restrictor.bind` | `restrictor_binder` для рестрикторов |
| `bind_heli.bind` | `heli_binder` |
| `bind_car.init` | `car_binder` |
| `bind_stalker.actor_init` | `actor_binder` для актора |

Функция биндинга вызывает `obj:bind_object(binder)`, что в C++ приводит к `CScriptBinder::set_object` (`script_binder.cpp:235-244`). Повторный `bind_object` запрещён (`VERIFY2(!m_object, "Cannot bind to the object twice!")`).

---

## 3. `object_binder` API

В Lua базовый класс — `object_binder`. Его методы переопределяются в `bind_*`/`xr_motivator`:

```lua
class "motivator_binder" (object_binder)

function motivator_binder:__init(obj) super(obj) ... end
function motivator_binder:reload(section) object_binder.reload(self, section) end
function motivator_binder:reinit() ... end
function motivator_binder:net_spawn(sobject) ... end
function motivator_binder:net_destroy() ... end
function motivator_binder:update(delta) ... end
function motivator_binder:save(packet) ... end
function motivator_binder:load(reader) ... end
function motivator_binder:net_save_relevant() return true end
```

Контракты:

- `__init(obj)` — конструктор; `self.object` уже указывает на `game_object`.
- `reinit()` — **не** читает сейв; используется для сброса рантайм-состояния и создания `db.storage[id]`.
- `load(reader)` — вызывается **до** `net_spawn`; здесь читаются `loaded_*`, `pstor`, флаги.
- `net_spawn(sobject)` — здесь объект впервые «живой»; можно ставить callback-и, регистрировать в `db`, вызывать `initialize_obj`.
- `update(delta)` — вызывается каждый тик; внутри биндера обычно `issue_event(active_scheme, "update", delta)`.
- `save(packet)` / `load(reader)` — должны быть симметричны; порядок полей критичен.
- `net_destroy()` — снять callback-и, удалить `db.storage[id]`, вызвать `net_destroy` активной схемы.

---

## 4. Планировщик действий (`CActionPlanner`)

### 4.1. Где он живёт

У каждого NPC/монстра есть `motivation_action_manager()` — Lua-объект `action_planner` (`script_game_object_script2.cpp:200`). Схемы добавляют в него:

- `evaluator` — узел-условие, возвращает `bool`;
- `action` — оператор, который может выполняться, если его предусловия выполнены;
- `world_property(id, value)` — свойство мира, которое action проверяет/меняет.

Пример из `xr_walker.script`:

```lua
local properties = {}
local operators  = {}
local manager = npc:motivation_action_manager()

properties["need_walker"] = xr_evaluators_id.zmey_walker_base + 1
operators["action_walker"] = xr_actions_id.zmey_walker_base + 1

manager:add_evaluator(properties["need_walker"], this.evaluator_need_walker(storage, "walker_need"))

local new_action = this.action_walker_activity(npc, "action_walker_activity", storage)
new_action:add_precondition(world_property(stalker_ids.property_alive, true))
new_action:add_precondition(world_property(properties["need_walker"], true))
new_action:add_effect(world_property(properties["need_walker"], false))
manager:add_action(operators["action_walker"], new_action)
```

### 4.2. `CActionPlanner::update`

`xrGame/action_planner_inline.h:65-121`:

```cpp
solve();
...
if (initialized()) {
    if (current_action_id() != solution().front()) {
        current_action().finalize();
        m_current_action_id = solution().front();
        current_action().initialize();
    }
}
else {
    m_initialized = true;
    m_current_action_id = solution().front();
    current_action().initialize();
}
current_action().execute();
```

Следствия:

1. `initialize()` вызывается только при **смене** action или в первый раз.
2. `execute()` вызывается каждый тик, даже если action тот же.
3. `finalize()` — только при смене action, не при каждом тике.
4. Если planner не может построить путь, `THROW(!solution().empty())` — это аварийная ситуация.

### 4.3. `property_evaluator`

`CPropertyEvaluator` — базовый класс. В Lua:

```lua
class "evaluator_need_walker" (property_evaluator)

function evaluator_need_walker:evaluate()
    return xr_logic.is_active(self.object, self.st)
end
```

Обёртка `CScriptPropertyEvaluatorWrapper::evaluate` (`script_property_evaluator_wrapper.cpp`) вызывает Lua-метод и приводит результат к `bool`. Если Lua вернул не `bool`, в debug-сборке пишется ошибка, в release — `false`. Поэтому `evaluate()` должен возвращать строго `true`/`false`, а не `nil`/число.

### 4.4. `action_base`

`CActionBase` даёт:

- `initialize()` — вызывается при входе в action;
- `execute()` — каждый тик;
- `finalize()` — при выходе;
- `add_precondition(world_property)` — условие применимости;
- `add_effect(world_property)` — что action меняет;
- `remove_precondition(id)` — снять условие;
- `set_inertia_time(ms)` / `completed()` — таймер завершения;
- `weight` — стоимость перехода (по умолчанию 1).

В Lua action обычно переопределяет `initialize`, `execute`, `finalize`, иногда `activate_scheme`, `reset_scheme`, `deactivate`, `save`, `load`.

### 4.5. Как схемы получают события

`xr_logic.subscribe_action_for_events(npc, storage, new_action)` складывает action в `storage.actions`. `issue_event` перебирает `storage.actions` и вызывает `action_ptr[event_fn](action_ptr, ...)`, если метод существует.

Пример: `xr_walker` подписывает `action_walker_activity`; при активации схемы `activate_by_section` шлёт `activate_scheme`, и вызывается `action_walker_activity:activate_scheme(loading, npc)`, который сбрасывает `signals` и вызывает `reset_scheme`.

Это важное разделение:

- `initialize/execute/finalize` — lifecycle **планировщика**;
- `activate_scheme/reset_scheme/deactivate` — lifecycle **схемы** (её шлёт `xr_logic`);
- `update` — обычно `execute()` action, но некоторые схемы реализуют `update` как отдельный метод (например, `mob_*`).

---

## 5. Callback-и движка

`ECallbackType` объявлен в `xrGame/game_object_space.h:4-124`, а в Lua экспортируется как таблица `callback` (`script_game_object_script.cpp:62-130`).

Основные для XR Logic:

| Lua | C++ | Аргументы (фактические) |
|---|---|---|
| `callback.hit` | `eHit` | `obj, amount, local_direction, who, bone_index` |
| `callback.death` | `eDeath` | `victim, who` |
| `callback.use_object` | `eUseObject` | `obj, who` |
| `callback.patrol_path_in_point` | `ePatrolPathInPoint` | `obj, action_type, index` |
| `callback.sound` | `eSound` | `self, who, sound_type, sound_position, sound_power` |
| `callback.helicopter_on_point` | `eHelicopterOnPoint` | вертолётные |
| `callback.helicopter_on_hit` | `eHelicopterOnHit` | вертолётные |

Регистрация:

```lua
self.object:set_callback(callback.hit, motivator_binder.hit_callback, self)
```

Снятие:

```lua
self.object:set_callback(callback.hit, nil)
```

`set_callback` с третьим аргументом `self` важен: иначе Lua-функция потеряет `self` и не сможет обратиться к `db.storage`.

---

## 6. Автозагрузка namespace

В `xrGame/script_engine.cpp:435-458`:

```cpp
int auto_load(lua_State *L)
{
    if ((lua_gettop(L) < 2) || !lua_istable(L,1) || !lua_isstring(L,2)) { ... }
    ai().script_engine().process_file_if_exists(lua_tostring(L,2),false);
    lua_rawget(L,1);
    return 1;
}

void CScriptEngine::setup_auto_load()
{
    ...
    luaL_newmetatable(lua(),"XRAY_AutoLoadMetaTable");
    lua_pushstring(lua(),"__index");
    lua_pushcfunction(lua(), auto_load);
    lua_settable(lua(),-3);
    lua_setmetatable(lua(), value_index);
}
```

Это значит:

- `modules` — не «уже загруженный модуль», а глобальная таблица, которая загрузится при первом обращении;
- `if xrs_ladder then ... end` — не просто проверка, а **ленивая автозагрузка** `xrs_ladder.script`;
- если файла нет, `__index` вернёт `nil`, и `if` не сработает (с записью warning в лог);
- порядок загрузки зависит от порядка обращений, а не от порядка файлов на диске.

Именно поэтому в `modules.script` важно, что `load_scheme` вызывается до первого `configure_schemes`: `modules` загружается при чтении `modules.stype_*` в биндере, а `schemes`/`stypes` должны быть заполнены к моменту `activate_by_section`.

---

## 7. Save/load

### 7.1. C++

`CGameObject::net_Save` (`gameobject.cpp:451-478`):

```cpp
net_packet.w_chunk_open16(position);
save(net_packet);
CScriptBinder::save(net_packet);
net_packet.w_chunk_close16(position);
```

`CGameObject::net_Load` (`:480-509`):

```cpp
load(ireader);
CScriptBinder::load(ireader);
```

`CScriptBinder::save/load` вызывают Lua `save/load`; ошибки ловятся и приводят к `clear()`.

### 7.2. Lua

`xr_logic.save_obj` (`xr_logic.script:1387`):

1. `set_save_marker(packet, "save", false, "object"..obj:name())`;
2. `ini_filename`, `section_logic`, `active_section`, `gulag_name`;
3. `save_logic` — `activation_time` и `activation_game_time`;
4. `issue_event(active_scheme, "save")`;
5. `pstor_save_all`;
6. закрывающий маркер.

`xr_logic.load_obj` (`:1441`):

1. `set_save_marker(reader, "load", false, ...)`;
2. читает `ini_filename`, `section_logic`, `active_section`, `gulag_name` в `loaded_*`;
3. `load_logic`;
4. `pstor_load_all`;
5. закрывающий маркер.

`pstor_save_all` пишет количество, затем для каждого ключа: `w_stringZ(key)`, тип (`u8`), значение (`float`/`stringZ`/`bool`). `pstor_load_all` читает обратно; при повреждённом количестве (>20) включает эвристику восстановления и читает только 20 записей.

### 7.3. Почему порядок полей нельзя менять

Сейв — это поток байт без схемы. Если в `save_obj` добавить поле в середину, старые сейвы прочитаются неверно. Правило: новые поля — только в конец и с версией/маркером, либо через `pstor` (ключ-значение), который менее чувствителен к порядку, но всё равно требует совместимости типов.

---

## 8. Практические следствия для схем

1. **Схема не запускается из LTX.** Её запускает биндер через `initialize_obj`; LTX только описывает, что именно запускать.
2. **`reinit` и `load` — разные вещи.** В `reinit` нельзя читать сейв; в `load` ещё нет `net_spawn`, но `db.storage` уже создан.
3. **`net_spawn` — точка, где можно ставить callback-и.** Если поставить их в `reinit`, при загрузке они могут быть потеряны/продублированы.
4. **`update` приходит из биндера, а `execute` — из planner.** Схема может использовать оба, но это разные контуры.
5. **`initialize` action не равен `activate_scheme`.** Первый — вход в action, второй — активация секции; порядок зависит от planner.
6. **`set_callback(..., nil)` обязателен в `net_destroy`/`clear_callbacks`.** Иначе висячие вызовы на удалённый объект.
7. **Автозагрузка делает `if module then` опасным.** Это не «проверка наличия», а загрузка; если файл битый, ошибка произойдёт прямо здесь.

---

## 9. Карта исходников

| Файл | Что смотреть |
|---|---|
| `xrGame/gameobject.cpp` | `net_Spawn` (331–439), `net_Save/Load` (451–509), `shedule_Update` (958–980) |
| `xrGame/script_binder.cpp` | `reload` (90–160), `reinit` (48–84), `net_Spawn` (162–203), `save/load` (283–329) |
| `xrGame/script_binder_object_wrapper.cpp` | вызовы Lua-методов (77–211) |
| `xrGame/script_binder_object_script.cpp` | экспорт `object_binder` (20–38) |
| `xrGame/action_planner_inline.h` | `update` (65–121) |
| `xrGame/action_base_inline.h` | `initialize/execute/finalize` |
| `xrGame/script_action_wrapper.cpp` | Lua `setup/initialize/execute/finalize/weight` |
| `xrGame/script_property_evaluator_wrapper.cpp` | Lua `evaluate` и обработка ошибок |
| `xrGame/script_engine.cpp` | автозагрузка (435–458), `process_file_if_exists` (649–688) |
| `xrGame/script_game_object_script.cpp` | таблица `callback` (62–130) |
| `xrGame/game_object_space.h` | `ECallbackType` (4–124) |
| `xr_3da`/`xrSE_Factory` | `ini_file`, `system_ini`, базовые экспорты |

---

## 10. Что ещё нужно проверить

- Точный порядок `CActionPlanner::update` относительно `binder:update`: planner обновляется внутри AI-тика объекта, а биндер — в `shedule_Update`; нужно подтвердить, кто раньше.
- Какие callback-и ставятся в `reinit`, а какие в `net_spawn` у каждого биндера.
- Поведение `net_SaveRelevant` для разных типов: если `false`, объект не сохраняется, и `save_obj` не вызовется.
- Как `client_data` формируется на сервере и почему `load` иногда не вызывается.
- Влияние `g_dedicated_server` на биндеры (в single-player не актуально, но в коде есть ветки).

Эти пункты будут закрыты в `04_lifecycle.md` и `appendix/source_map.md`.
