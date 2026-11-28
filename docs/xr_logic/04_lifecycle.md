# 04. Жизненный цикл схем по типам

**Версия 1.0 — 2026-11-28.**
**Область:** точные последовательности вызовов для `stype_stalker`, `stype_mobile`, `stype_item`, `stype_restrictor`, `stype_heli`.
**Основа:** `01_engine_runtime.md` + биндеры OLR.

---

## 1. Общая рамка

Движок вызывает биндер в порядке:

```text
reload → reinit → load (если есть client_data) → net_spawn
```

Дальше:

```text
shedule_Update → binder:update
```

При сохранении:

```text
net_Save → binder:save
```

При загрузке:

```text
net_Spawn → client_data → net_Load → binder:load → binder:net_spawn
```

Разница между типами — **где именно** вызывается `xr_logic.initialize_obj` и **кто** шлёт `update` активной схеме.

| Тип | Где `initialize_obj` | Кто шлёт `update` схеме | Событие активации |
|---|---|---|---|
| stalker | `xr_motivator:net_spawn` → `xr_gulag` | planner action `execute` (не биндер) | `activate_scheme` |
| mobile | `bind_monster:net_spawn` → `xr_gulag` | `bind_monster:update` | `reset_scheme` |
| item (physics) | первый `update` | `generic_physics_binder:update` | `reset_scheme` |
| item (car) | первый `update` | `car_binder:update` | `reset_scheme` |
| restrictor | первый `actor_update` | `restrictor_binder:actor_update` | `reset_scheme` |
| heli | первый `update` | `heli_binder:update` | `reset_scheme` |

---

## 2. Stalker (`stype_stalker`)

### 2.1. Биндер

`xr_motivator.script`, класс `motivator_binder (object_binder)`.

Подключение: `script_binding = xr_motivator.AddToMotivator` в профиле/секции NPC.

### 2.2. `reinit`

```lua
db.storage[self.object:id()] = { followers = {} }
self.st = db.storage[self.object:id()]
self.st.state_mgr = state_mgr.bind_manager(self.object)
self.st.move_mgr = move_mgr.move_mgr(self.object)
self.st.move_mgr:initialize()
```

Здесь ещё нет схемы. `state_mgr` и `move_mgr` — общие менеджеры, которые используют схемы движения.

### 2.3. `net_spawn`

`xr_motivator.script:54-166`:

1. `object_binder.net_spawn(self, sobject)`.
2. `db.add_obj(self.object)` — `db.storage[id].object = obj`.
3. Ставит callback-и:
   - `patrol_path_in_point` → `extrapolate_callback`;
   - `hit` → `hit_callback`;
   - `death` → `death_callback`;
   - `use_object` → `use_callback`;
   - `on_item_ruck` → `ItemToRuck`;
   - `sound` → `hear_callback`.
4. Если `not self.loaded` — `xr_info.loadInfo` (истории/слухи).
5. Если объект мёртв — `return true` (логика не инициализируется).
6. Торговля: включает/выключает в зависимости от community/rank.
7. `news_main.on_spawn`.
8. Удаляет споты для мёртвых.
9. `xr_gulag.setup_gulag_and_logic_on_spawn(self.object, self.st, sobject, modules.stype_stalker, self.loaded)`.

Важно: если объект мёртв, `xr_gulag` не вызывается. Схема не активируется.

### 2.4. `initialize_obj`

Внутри `xr_gulag.setup_gulag_and_logic_on_spawn`:

- если объект в смарт-террейне:
  - `strn:initialize_if_needed()`;
  - `strn.gulag:object_setup_online(...)`;
  - если `need_setup_logic` — `gulag:setup_logic` вызывает `configure_schemes` + `activate_by_section`;
  - иначе — `xr_logic.initialize_obj` с `pcall`;
- если смарта нет — `xr_logic.initialize_obj` с `pcall`.

`pcall` важен: ошибка логики не должна ронять спавн всего уровня; она логируется как `ERROR: XR_GULAG xr_logic.initialize_obj pcall ... FAIL`.

### 2.5. `update`

`xr_motivator:update` **не** вызывает `issue_event(active_scheme, "update")`. Вместо этого:

- `extrapolate_callback` шлёт `extrapolate_callback` активной схеме;
- planner обновляет action-ы, и `action_<scheme>:execute()` вызывает `try_switch_to_another_section` и логику движения.

Это значит:

- для stalker-схемы с action `update` как отдельный метод может не вызываться;
- если схема рассчитывает на `update` из биндера, она не будет работать;
- `action:execute()` — единственная точка регулярного обновления для action-based схем.

### 2.6. `hit_callback`

`xr_motivator.script:243-283`:

1. специальный хит `zone_witches_galantine_dezint`;
2. если `active_section` — `issue_event(active_scheme, "hit_callback", ...)`;
3. если `st.combat_ignore` — `issue_event(combat_ignore, "hit_callback", ...)`;
4. если `st.combat` — `issue_event(combat, "hit_callback", ...)`;
5. если `st.hit` — `issue_event(hit, "hit_callback", ...)`;
6. если `amount > 0`:
   - `sr_territory.issue_event`;
   - `xr_wounded.hit_callback`;
   - `olr_npc_hit.on_hit`;
   - `olr.npc_hit`.

Порядок важен: активная схема получает удар раньше generic `hit`.

### 2.7. `death_callback`

`xr_motivator.script:286-369`:

1. `xr_statistic.addKillCount`.
2. `st.death` → `issue_event(death, "death_callback")`.
3. `active_scheme` → `issue_event(active, "death_callback")`.
4. `sr_territory.issue_event`.
5. `sr_light.check_light`.
6. `smart_terrain.on_death`.
7. `death_manager.drop_manager(...):create_release_item()`.
8. `clear_callbacks`.
9. статистика/ранг/квесты/новости.

### 2.8. `net_destroy`

`xr_motivator.script:168-195`:

1. `amk_offline_alife.process_trade` (если включено);
2. `issue_event(active_scheme, "net_destroy")`;
3. `db.del_obj`;
4. `db.storage[id] = nil`;
5. `clear_callbacks`;
6. `object_binder.net_destroy`.

### 2.9. Save/load

`xr_motivator:save`:

```lua
set_save_marker(packet, "save", false, "motivator_binder")
object_binder.save(self, packet)
packet:w_bool(self.treasure_processed)
xr_logic.save_obj(self.object, packet)
dialog_manager.save(self.object, packet)
trade_manager.save(self.object, packet)
set_save_marker(packet, "save", true, "motivator_binder")
```

`load` — симметрично, с `reader:r_bool()` и `xr_logic.load_obj`.

---

## 3. Mobile (`stype_mobile`)

### 3.1. Биндер

`bind_monster.script`, класс `generic_object_binder (object_binder)`.

Подключение: `script_binding = bind_monster.bind`.

### 3.2. `reinit`

`bind_monster.script:43-62`:

```lua
object_binder.reinit(self)
self.tip = nil
if clsid ~= script_trader then set_patrol_extrapolate_callback(...) end
db.storage[self.object:id()] = {}
self.st = db.storage[self.object:id()]
if self.object:alive() then
    set_callback(patrol_path_in_point, ...)
    set_callback(hit, ...)
    set_callback(death, ...)
end
```

### 3.3. `net_spawn`

`bind_monster.script:691-726`:

1. `object_binder.net_spawn`.
2. `db.controllers` для контроллёров.
3. Настройка торговли/`disable_trade`.
4. `olr.apply_zombie_fake_death` для зомби.
5. `xr_gulag.setup_gulag_and_logic_on_spawn(..., modules.stype_mobile, self.loaded)`.

`db.add_obj` закомментирован (`--db.add_obj`). Поэтому `db.storage[id].object` может быть `nil`; схемы используют `self.st.npc` или `self.object`.

### 3.4. `update`

`bind_monster.script:88-434`:

1. `object_binder.update`.
2. Фикс физики при первом апдейте (`xrs_ladder.rest_monster_ladder_first`).
3. Если мёртв — обновляет tip для обыска и `return`.
4. Если жив:
   - tip;
   - surge/blowout: `mob_capture`/`mob_release`, паника;
   - в ветке `surge_manager` при активной схеме — `issue_event(active, "update", delta)`;
   - прочая логика (торговля, анимации и т.д.);
   - в конце — `if st.active_section then issue_event(active, "update", delta) end`.

**Наблюдение:** при активном surge и активной схеме возможен **двойной** `update` за тик (строка 212 и строка 431). Это нужно проверить в игре; в валидаторе помечать как потенциальный баг.

### 3.5. Callback-и

- `waypoint_callback` → `issue_event(active, "waypoint_callback", ...)`.
- `death_callback`:
  1. `st.mob_death` → `issue_event(mob_death, "death_callback")`;
  2. `active_scheme` → `issue_event(active, "death_callback")`;
  3. `smart_terrain.on_death`;
  4. `news_main.queue_death`;
  5. снимает callback-и.
- `hit_callback`:
  1. `st.hit` → `issue_event(hit, "hit_callback")`;
  2. специальные проверки (lab_burer_elder).

### 3.6. `net_destroy`

`bind_monster.script:65-83`:

1. снять callback-и;
2. `issue_event(active, "net_destroy")`;
3. `db.del_obj`;
4. `db.controllers[id] = nil`;
5. `db.storage[id] = nil`;
6. `object_binder.net_destroy`.

### 3.7. Save/load

`save`: `object_binder.save`, `xr_logic.save_obj`, `trade_manager.save` для trader.
`load`: `object_binder.load`, `xr_logic.load_obj`, `trade_manager.load`.

---

## 4. Item: физические объекты (`stype_item`)

### 4.1. Биндер

`bind_physic_object.script`, класс `generic_physics_binder (object_binder)`.

Подключение: `script_binding = bind_physic_object.init`.

`init(obj)` (`:30-42`):

- если у объекта нет `[logic]`, и нет `[drop_box]`, и это не `projector` — биндер не создаётся;
- иначе `db.storage[id] = {}` и `obj:bind_object(generic_physics_binder(obj))`.

### 4.2. `reinit`

```lua
object_binder.reinit(self)
self.callbacks_set = false
db.storage[self.object:id()] = {}
self.st = db.storage[self.object:id()]
```

### 4.3. `net_spawn`

```lua
object_binder.net_spawn(self, data)
if clsid == projector then db.add_sl(self.object) end
if self.has_drop_box then self.box_items = xr_box.ph_item_box(self.object) end
```

`initialize_obj` здесь **не вызывается**.

### 4.4. `update`

`bind_physic_object.script:69-125`:

1. `object_binder.update`.
2. Специальная метка `treasure_place_metka`.
3. Если `not self.initialized and db.actor`:
   - `self.initialized = true`;
   - `xr_logic.initialize_obj(self.object, self.st, self.loaded, db.actor, modules.stype_item)`;
   - партикл из поля `particle`;
   - `graph_point_marker` — отключить граф-поинт.
4. Если `st.active_section ~= nil` или `has_drop_box`:
   - `issue_event(active, "update", delta)`;
   - если `not callbacks_set` — поставить `hit`, `death`, `use_object` и `callbacks_set = true`.

То есть инициализация отложена до первого `update`, когда есть актор. Это сделано, чтобы не грузить логику всех физических объектов при спавне.

### 4.5. Callback-и

- `use_callback` → `issue_event(active, "use_callback", obj, who)`.
- `hit_callback` → `st.ph_on_hit` и активная схема.
- `death_callback` → `issue_event(active, "death_callback", victim, who)`.

### 4.6. `net_destroy`

1. `issue_event(active, "net_destroy")`;
2. остановить партикл;
3. `db.del_sl`;
4. `db.storage[id] = nil`;
5. `object_binder.net_destroy`.

### 4.7. Save/load

`save`: `object_binder.save` + `xr_logic.save_obj`.
`load`: `object_binder.load` + `xr_logic.load_obj` + `self.loaded = true`.

---

## 5. Item: машины (`stype_item`, `bind_car`)

`bind_car.script`, класс `car_binder`.

### 5.1. `reinit`

```lua
object_binder.reinit(self)
db.storage[self.object:id()] = {}
self.st = db.storage[self.object:id()]
```

### 5.2. `net_spawn`

```lua
object_binder.net_spawn(self, sobject)
if alife():object(id) == nil then return false end
action(self.object, move(move.off, 0), cond(cond.time_end, 10))
return true
```

`initialize_obj` не вызывается.

### 5.3. `update`

`bind_car.script:191-225`:

```lua
if not self.loaded then
    xr_logic.initialize_obj(self.object, self.st, self.bLoaded, db.actor, modules.stype_item)
    self.object:get_physics_shell():apply_force(...)
    ...
    self.loaded = true
end
```

То есть инициализация — на первом `update`, затем `loaded = true`. При загрузке сейва `self.bLoaded = true`, `self.loaded` остаётся `false` до первого `update`? `load` ставит `bLoaded`, но не `loaded`; `initialize_obj` увидит `loaded = self.bLoaded = true` и восстановит сейв. Затем `loaded = true`.

### 5.4. Save/load

`save`: `object_binder.save`, `xr_logic.save_obj`, `left_door_open`, `right_door_open`, `box_id`, `engine_on`.
`load`: симметрично + `bLoaded = true`.

---

## 6. Restrictor (`stype_restrictor`)

### 6.1. Биндер

`bind_restrictor.script`, класс `restrictor_binder (object_binder)`.

Подключение: `script_binding = bind_restrictor.bind`.

### 6.2. `reinit`

```lua
object_binder.reinit(self)
db.storage[self.object:id()] = {}
self.st = db.storage[self.object:id()]
self.restrictor_pos = self.object:position()
```

### 6.3. `net_spawn`

```lua
object_binder.net_spawn(self, data)
db.add_zone(self.object)
self.restrictor_pos = self.object:position()
if xrs_ladder then xrs_ladder.add_ladders(self) end
local char_ini = xr_logic.get_customdata_or_ini_file(self.object, "<customdata>")
if char_ini:section_exist("logic") then
    updatable_binders[self.object:id()] = self
    updatable_list = nil
end
```

Если `[logic]` нет — рестриктор не обновляется и логика не активируется. `db.add_zone` всё равно вызывается.

### 6.4. `actor_update`

`bind_restrictor.script:139-148`:

```lua
if not self.initialized and db.actor then
    self.initialized = true
    xr_logic.initialize_obj(self.object, self.st, self.loaded, db.actor, modules.stype_restrictor)
end
if self.st.active_section ~= nil then
    xr_logic.issue_event(self.object, st[st.active_scheme], "update", delta)
end
```

### 6.5. Кто и когда вызывает `actor_update`

`bind_stalker.script:748-752`:

```lua
if self.next_restrictors_update_time < time_ then
    bind_restrictor.actor_update(delta)
    self.next_restrictors_update_time = time_ + 200
end
```

То есть раз в ~200 мс, не каждый кадр. Внутри `bind_restrictor.actor_update`:

- ближние (<= 60 м) обновляются каждый проход;
- дальние — не более 24 за проход, round-robin.

Следствие: далёкий рестриктор может обновиться с задержкой; тайминги `sr_timer` и `on_timer` могут «плавать» относительно кадров.

### 6.6. `net_destroy`

1. `issue_event(active, "net_destroy")`;
2. `db.del_zone`;
3. удалить из `updatable_binders`;
4. `db.storage[id] = nil`;
5. `object_binder.net_destroy`.

### 6.7. Save/load

`save`: `object_binder.save` + `xr_logic.save_obj`.
`load`: `object_binder.load` + `xr_logic.load_obj` + `self.loaded = true`.

---

## 7. Heli (`stype_heli`)

### 7.1. Биндер

`bind_heli.script`, класс `heli_binder (object_binder)`.

Подключение: `script_binding = bind_heli.bind`.

### 7.2. `reinit`

```lua
object_binder.reinit(self)
db.storage[self.object:id()] = {}
self.st = db.storage[self.object:id()]
self.heliObject = self.object:get_helicopter()
set_callback(helicopter_on_point, self.on_point, self)
set_callback(helicopter_on_hit, self.on_hit, self)
self.st.combat = heli_combat.heli_combat(self.object, self.heliObject)
...
```

### 7.3. `net_spawn`

```lua
object_binder.net_spawn(self, data)
db.add_heli(self.object)
return true
```

`initialize_obj` не вызывается.

### 7.4. `update`

`bind_heli.script:64-86`:

```lua
object_binder.update(self, delta)
if not self.initialized and db.actor then
    self.initialized = true
    xr_logic.initialize_obj(self.object, self.st, self.loaded, db.actor, modules.stype_heli)
end
...
if self.st.active_section ~= nil then
    xr_logic.issue_event(self.object, self.st[self.st.active_scheme], "update", delta)
end
...
self:check_health()
```

### 7.5. Callback-и

- `on_point` → `issue_event(active, "waypoint_callback", ...)`.
- `on_hit` → `issue_event(st.hit, "hit_callback", ...)`.

### 7.6. Save/load

`save`: `object_binder.save`, `xr_logic.save_obj`, `self.st.combat:save`.
`load`: симметрично + `self.st.combat:load`.

---

## 8. Сравнение: кто шлёт какие события

| Событие | Stalker | Mobile | Item (phys) | Item (car) | Restrictor | Heli |
|---|---|---|---|---|---|---|
| `activate_scheme` | да | — | — | — | — | — |
| `reset_scheme` | — | да | да | да | да | да |
| `update` | planner `execute` | да (биндер) | да | да | да | да |
| `hit_callback` | да | да | да | — | — | да (`st.hit`) |
| `death_callback` | да | да | да | — | — | — |
| `use_callback` | да | — | да | — | — | — |
| `waypoint_callback` | — | да | — | — | — | да |
| `net_destroy` | да | да | да | да | да | — |
| `save` | да | да | да | да | да | да |
| `extrapolate_callback` | да | — | — | — | — | — |

---

## 9. Типовые ошибки жизненного цикла

### 9.1. Инициализация в `reinit` вместо `net_spawn`

`reinit` вызывается до `load` и до `net_spawn`. Если в `reinit` читать `self.object:alive()` или `alive()`-зависимые поля, можно получить неверное состояние. Для stalker инициализация специально в `net_spawn`, после `load`.

### 9.2. `update` для stalker-схемы

Если схема ожидает `issue_event(active, "update")`, но это stalker, она не получит его из `xr_motivator`. Нужно либо добавить action `execute`, либо использовать `extrapolate_callback`, либо изменить биндер (осторожно).

### 9.3. Item без `[logic]`

`bind_physic_object.init` не создаёт биндер, если нет `[logic]`, `[drop_box]` и это не projector. Схема не запустится, даже если `active` есть в другом файле.

### 9.4. Restrictor без `[logic]`

`net_spawn` не регистрирует его в `updatable_binders`, если в spawn custom data нет `[logic]`. `actor_update` не вызовется, `initialize_obj` не произойдёт.

### 9.5. Далёкий рестриктор

Обновляется не каждый проход; `sr_timer` может сработать позже, чем ожидается. Не строить на нём точные тайминги.

### 9.6. Мёртвый stalker

`xr_motivator:net_spawn` возвращается до `xr_gulag`, если объект мёртв. Логика не активируется; `active` в LTX не сработает.

### 9.7. Двойной `update` у mobile

При активном surge и активной схеме возможен двойной вызов `update` (строки 212 и 431). Проверить в игре; в валидаторе — предупреждение.

---

## 10. Шаблон трассировки

Для новой схемы заполняйте так:

```text
1. spawn:
   CGameObject::net_Spawn
   -> binder:reload
   -> binder:reinit        (storage)
   -> binder:load          (если сейв)
   -> binder:net_spawn     (callbacks, db.add_obj, gulag)
   -> initialize_obj
   -> configure_schemes
   -> determine_section_to_activate
   -> activate_by_section
   -> set_scheme
   -> add_to_binder
   -> issue_event(activate_scheme|reset_scheme)

2. regular:
   binder:update
   -> issue_event(update)      (кроме stalker)
   -> action:execute()         (stalker/planner)
   -> try_switch_to_another_section
   -> pick_section_from_condlist
   -> switch_to_section
   -> deactivate old
   -> activate_by_section new

3. death:
   binder:hit_callback / death_callback
   -> generic hit/death
   -> active scheme
   -> clear_callbacks

4. save/load:
   binder:save/load
   -> xr_logic.save_obj/load_obj
   -> active scheme save
   -> pstor
```

---

## 11. Ссылки

- `xr_motivator.script:39-195`, `:243-369`, `:391-607`, `:617-652`.
- `bind_monster.script:43-83`, `:88-434`, `:691-758`.
- `bind_physic_object.script:30-125`, `:129-183`.
- `bind_car.script:71-75`, `:191-225`, `:492-536`.
- `bind_restrictor.script:18-69`, `:91-168`.
- `bind_heli.script:38-132`.
- `bind_stalker.script:748-752`.
- `xr_gulag.script:1017-1026`, `:1348-1402`.

---

## 12. Открытые вопросы

- Почему у mobile `db.add_obj` закомментирован? Кто заполняет `db.storage[id].object`?
- Двойной `update` mobile — баг или задумка?
- `xr_motivator:update` не шлёт `update`; все ли stalker-схемы это учитывают?
- `bind_car:net_destroy` вызывает `issue_event` после `db.storage[id] = nil` — не падает ли `st.active_scheme`, если `st` уже nil? В коде `st` сохраняется до обнуления, но `st[st.active_scheme]` может быть nil.
- `bind_heli:net_destroy` не шлёт `net_destroy` активной схеме; проверить, нужно ли.
