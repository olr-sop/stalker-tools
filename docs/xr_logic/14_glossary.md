# 14. Глоссарий

**Версия 1.0 — 2026-11-28.**
Термины в том значении, в котором они используются в OLR/X-Ray и в этой документации.

---

## A

**Action (оператор)** — узел планировщика `CActionPlanner`. Имеет предусловия, эффекты и методы `initialize/execute/finalize`. В Lua — класс, унаследованный от `action_base`.

**Activate (`activate_scheme`)** — событие, которое `xr_logic` шлёт схеме при активации секции для `stype_stalker`. Для остальных типов шлётся `reset_scheme`.

**`active`** — поле секции `[logic]`, задающее стартовую секцию. Может быть condlist-ом; обязана иметь else-ветку.

**`active_section`** — имя текущей активной секции в `db.storage[id]`.

**`active_scheme`** — имя текущей схемы (префикс секции до `@`, без цифр).

**`add_to_binder`** — функция схемы, которая создаёт evaluator/action и подписывает их на события. Вызывается один раз через `assign_storage_and_bind`.

**`assign_storage_and_bind`** — функция `xr_logic`, создающая `db.storage[id][scheme]` и вызывающая `add_to_binder`.

**`abort`** — Lua-функция OLR, которая логирует диагностику и вызывает `error()`. В editor-режиме — заглушка. В игре — жёсткая остановка.

---

## B

**Binder (биндер)** — C++/Lua-объект, привязанный к `game_object`. Получает `reload/reinit/load/net_spawn/update/save/load/net_destroy`. В OLR: `xr_motivator`, `bind_monster`, `bind_physic_object`, `bind_restrictor`, `bind_heli`, `bind_car`, `bind_stalker`.

**`bind_object`** — метод `game_object`, привязывающий Lua-биндер. Повторная привязка запрещена.

---

## C

**Callback** — функция, зарегистрированная через `set_callback(type, fn, self)`. Типы — `callback.hit`, `callback.death`, `callback.use_object`, `callback.patrol_path_in_point`, `callback.sound`, и др.

**`cfg`** — поле секции `[logic]`, путь к внешнему LTX. `configure_schemes` рекурсивно переходит на него.

**`cfg_get_*`** — семейство функций чтения LTX с кэшем, обязательностью и `gulag_name`. В `utils.script` и `xr_logic.script`.

**Condlist** — строка вида `{+infop} section %+effect%`, описывающая условия, эффекты и цель перехода. Парсится `xr_logic.parse_condlist`.

**`configure_schemes`** — функция `xr_logic`, которая выбирает ini, сбрасывает/включает generic-схемы и сохраняет метаданные объекта.

---

## D

**`db.storage`** — глобальная таблица `[object_id] = storage`. Хранит активную схему, подхранилища схем, pstor, overrides.

**`deactivate`** — событие, которое шлётся старой схеме перед переключением.

**`disable_generic_schemes`** — снимает общие схемы (`combat`, `use`, `hit`, `meet`, ...) перед включением новой.

---

## E

**`enable_generic_schemes`** — включает общие схемы на основе полей `[logic]` (`on_combat`, `on_use`, `on_hit`, `on_death`, `meet`, `actor_dialogs`, `wounded`, ...).

**Evaluator (property evaluator)** — узел планировщика, возвращающий `bool`. В Lua — класс от `property_evaluator` с методом `evaluate()`.

---

## G

**Generic-схема** — схема, которая включается не через `active`, а через поле `[logic]`/`reset_generic_schemes_on_scheme_switch`. Примеры: `danger`, `combat`, `combat_ignore`, `meet`, `death`, `wounded`.

**Gulag** — система работ/поведения NPC в смарт-террейне. `xr_gulag` хранит jobs, назначает их объектам и вызывает `xr_logic.configure_schemes`/`activate_by_section` с LTX смарта.

---

## I

**Infoportion (инфопорция)** — флаг в ALife, который проверяется через `has_alife_info` и меняется через `actor:give_info_portion`/`disable_info_portion`. В condlist: `+name`, `-name`.

**`initialize_obj`** — функция `xr_logic`, которая при первом спавне читает `[logic]` и активирует секцию, а при загрузке восстанавливает `loaded_*`.

**`issue_event`** — рассылает событие всем action-объектам, подписанным на storage схемы.

---

## L

**`loading`** — параметр `activate_by_section`: `false` — новая активация (сбросить таймеры), `true` — восстановление из сейва (не сбрасывать).

**`logic`** — корневая секция LTX, в которой лежат `active` и общие поля (`on_combat`, `trade`, ...).

---

## M

**`modules.script`** — реестр схем: `load_scheme(file, scheme, stype)`.

**`motivation_action_manager`** — планировщик NPC/монстра (`CActionPlanner`).

---

## N

**`net_spawn`** — метод биндера, вызываемый после `reload/reinit/load`. Здесь ставятся callback-и и активируется логика.

**`never`** — специальная цель condlist: применить эффекты и вернуть `nil` (остаться в текущей секции).

---

## O

**`on_*`** — поля переходов: `on_info`, `on_signal`, `on_timer`, `on_game_timer`, `on_actor_dist_le`, `on_actor_in_zone`, и т.д. Читаются `cfg_get_switch_conditions`.

**Overrides** — общие поля активной секции (`combat_ignore_cond`, `on_combat`, `no_loot`, ...), читаемые `cfg_get_overrides`. Не путать с полями `[logic]`.

---

## P

**Planner (action planner)** — см. `CActionPlanner`. Решает, какой action выполнять, по предусловиям/эффектам/весам.

**`pstor`** — сохраняемые пары ключ-значение в `db.storage[id].pstor`. Типы: number/string/boolean.

**`pick_section_from_condlist`** — выбирает ветку condlist, применяет эффекты, возвращает цель.

---

## R

**`reset_scheme`** — событие активации для mobile/item/restrictor/heli. Также метод action-а, который сбрасывает состояние схемы.

**`reinit`** — метод биндера, вызываемый при спавне до `load`; создаёт `db.storage` и общие менеджеры.

**`reload`** — метод биндера, вызываемый первым; читает `script_binding` и создаёт биндер.

---

## S

**`set_scheme`** — функция схемы, которая читает LTX-поля и заполняет storage. Вызывается `activate_by_section`.

**`stype_*`** — тип схемы: stalker, mobile, item, heli, restrictor. Влияет на lifecycle и generic-схемы.

**`switch_to_section`** — переключает активную секцию: `deactivate` старой, очистка, `activate_by_section` новой.

---

## T

**`try_switch_to_another_section`** — проверяет все `on_*` активной схемы и, если условие сработало, вызывает `switch_to_section`.

---

## W

**`world_property`** — свойство мира `(id, value)`, которое action проверяет/меняет в планировщике.

---

## X

**XR Logic** — система скриптовых схем поведения: `xr_logic` + схемы + LTX + биндеры.

**`xr_logic`** — ядро: парсер, storage, активация, переключение, события, pstor, save/load.

**`xr_motivator`** — биндер сталкеров; связывает движок, гулаг и схемы.

**`xr_gulag`** — менеджер работ/смарт-террейнов; активирует логику объектов в гулаге.

---

## Сокращения

| Сокращение | Значение |
|---|---|
| LTX | формат конфигов X-Ray (секции/ключи) |
| CP1251 | Windows-1251, кодировка gamedata |
| P0/P1/P2 | severity диагностик |
| UI | интерфейс стенда |
| API | HTTP-интерфейс стенда |
| AI | artificial intelligence (здесь — планировщик/поведение) |
| ALife | offline-симуляция мира |
