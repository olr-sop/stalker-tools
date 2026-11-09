# OLR: система лута `death_manager`

Документ описывает, как у NPC формируется инвентарь при создании и что с ним происходит при смерти.
Отдельный список найденных проблем и «мёртвых» записей: `death_manager_issues.md`.

## 0. Быстрая карта

| Что | Где |
|---|---|
| Создание серверного объекта NPC | `se_stalker:on_spawn()` → `olr_newnpc_eqp.on_spawn()` |
| Профильные supplies (C++) | `CSE_ALifeTraderAbstract::spawn_supplies()` |
| Выдача оружия | `OLR/gamedata/scripts/olr_newnpc_eqp.script` |
| Смерть NPC | `xr_motivator:motivator_binder:death_callback()` |
| Оффлайн-смерть | `xr_motivator:motivator_binder:update()` (первый апдейт трупа) |
| Лут | `OLR/gamedata/scripts/death_manager.script` |
| Отложенное удаление | `death_manager.schedule_release()` + `bind_stalker.update()` → `release_deferred_ammo()` |
| Конфиг лута | `OLR/gamedata/config/misc/death_generic.ltx` + 3 include-файла |
| Патроны | `OLR/gamedata/scripts/se_respawn.script` → `create_ammo()` |
| Иконки | `OLR/gamedata/config/ui/textures_descr/icons_equipment.xml`, атлас `textures/ui/icons/icons_equipment.dds` |

---

## 1. Две независимые подсистемы

`death_manager` не создаёт стартовый инвентарь. Он работает уже с тем, что накопилось у NPC к моменту смерти.

1. **Создание NPC** — C++ `spawn_supplies` (профиль) + Lua `olr_newnpc_eqp` (оружие).
2. **Смерть** — `death_manager` (чистка + генерация лута).

По ходу игры инвентарь может пополняться: NPC обчищают трупы и подбирают предметы на земле (`olr_ai_gather_items`, `olr_ai_corpse_detection`, правила `olr_loot.script`).

---

## 2. Создание NPC

### 2.1. C++ `spawn_supplies`

Порядок в `CALifeSimulatorBase::spawn_item()` (`alife_simulator_base.cpp`):

1. `register_object()`
2. `dynamic_object->spawn_supplies()`
3. `dynamic_object->on_spawn()`

То есть профильные предметы создаются **до** `olr_newnpc_eqp.on_spawn`.

`CSE_ALifeObject::spawn_supplies(LPCSTR ini_string)` (`alife_object.cpp`):

- читает секцию `[spawn]` из custom data объекта;
- формат строки: `section = count, prob=0.3, cond=0.8, scope, silencer, launcher`;
- `count` — первый токен до запятой (по умолчанию 1);
- `prob` — шанс на каждый экземпляр (0..1); **если `prob=0`, C++ заменяет его на 1.0** (`fis_zero(p)`);
- `cond` — начальный condition;
- `scope` / `silencer` / `launcher` — включить аддоны, если оружие их поддерживает;
- каждый экземпляр спавнится через `randF(1.f) < p`.

`CSE_ALifeTraderAbstract::spawn_supplies()` (`alife_trader_abstract.cpp`):

- **всегда** создаёт `device_pda`;
- читает `<supplies>` из профиля (`CSpecificCharacter::SupplySpawn()`);
- если в custom data есть `[dont_spawn_character_supplies]` — профильные supplies не спавнятся.

`CSpecificCharacter::Load()` (`specific_character.cpp`) заменяет литералы `\n` в `<supplies>` на переводы строк.

Дальше важна тонкость с `#include`:

1. `CXml::ParseFile` (`xrXMLParser.cpp`) **до** разбора XML разворачивает строки `#include`, которые начинаются с `#` в **первой колонке**. Содержимое включённого файла вставляется прямо в текст `<supplies>`.
2. `CInifile` (`alife_object.cpp` → `spawn_supplies`) разворачивает оставшиеся `#include` относительно `$game_config$`.

Файлы `character_items.xml`, `character_food.xml`, `character_drugs.xml` **не имеют заголовка `[spawn]`**. Поэтому:

- если `#include` стоит в первой колонке — XML-парсер вставляет их строки внутрь уже открытой секции `[spawn]`, и предметы работают;
- если `#include` стоит с отступом (например, `character_desc_simulation.xml`) — XML-парсер его не видит, а `CInifile` открывает файл без секции и **игнорирует** его строки. Такие профили не получают еду/гранаты из include-файлов.

Это лучше проверять инструментом: вкладка «Профиль NPC» и левая панель «Лут при спавне» показывают фактический список supplies.

Стандартные фрагменты:

`config/gameplay/supplies/character_items.xml`:

```ini
[spawn]
harmonica_a = 1, prob = 0.3
guitar_a    = 1, prob = 0.6
device_torch= 1, prob = 1
grenade_f1  = 1, prob = 0.5
grenade_rgd5= 1, prob = 0.5
```

`character_food.xml`:

```ini
bread = 1, prob=0.3
kolbasa = 1, prob=0.3
vodka = 1, prob=0.2
conserva = 1, prob=0.2
energy_drink = 1, prob=0.2
water = 1, prob=0.3
sigaret = 1, prob=0.3
```

`character_drugs.xml` (подключён не у всех профилей):

```ini
medkit = 1, prob=0.7
bandage = 1, prob=0.4
```

Профили лежат в `config/gameplay/npc_simulation/character_desc_*.xml` и `config/gameplay/npc_levels/character_desc_*.xml`.
Список файлов задан в `system.ltx` → `[profiles] specific_characters_files`.

### 2.2. Выбор профиля

`config/gameplay/npc_profile.xml` — это `CCharacterInfo`:

```xml
<character id="sim_stalker_novice">
    <class>sim_stalker_novice</class>
</character>
```

- Если у `<character>` есть `<specific_character>id</specific_character>` — берётся ровно этот профиль.
- Иначе `CSE_ALifeTraderAbstract::specific_character()` ищет все `specific_character`, у которых `<class>` совпадает с классом, и выбирает случайный (с фильтром по `rank`/`reputation`, если они заданы; допуск ±10).
- Занятые профили регистрируются в `specific_characters` registry и повторно не выбираются.

Именно `<rank>` выбранного профиля потом используется и в `olr_newnpc_eqp`, и в `death_manager`.

### 2.3. `olr_newnpc_eqp.on_spawn`

Файл: `OLR/gamedata/scripts/olr_newnpc_eqp.script`.

Алгоритм:

1. Если `obj:name()` в `skip_npc_names` — выйти, оружие не выдаётся.
2. `rank_key = ranks.get_obj_rank_name(obj)` (читает `game_relations.ltx` → `rating`).
3. Если `profile_name`/`name` содержит `_sniper` или `_specnaz` — взять `weapon_tables_sniper` / `weapon_tables_specnaz`.
4. Иначе — `weapon_tables[main_faction]`, где `main_faction = faction_groups[community]` (по умолчанию `stalker`).
5. Выдать:
   - `first` — всегда;
   - `second` — с шансом `second_chance` (по умолчанию 1.0);
   - `knife` — всегда.

Выбор оружия внутри списка:

```text
P(section) = prob(section) / sum(prob)
```

Если сумма 0 — берётся первый элемент.

Порог ранга в `olr_newnpc_eqp` (через `ranks.get_obj_rank_name`, `game_relations.ltx`):

```text
rank < 300   -> novice
rank < 600   -> experienced
rank < 900   -> veteran
иначе        -> master
```

Это те же границы, что в `death_manager.get_rank_category`: 300 → experienced, 600 → veteran, 900 → master.

Дополнительно:

- аддоны (`addon_rules`): оптика/глушитель/подствольник с шансом по рангу, только если у оружия `*_status = 2`;
- подствольник → 2–4 гранаты первого типа из `grenade_class`;
- патроны: `3..6` полных коробок первого типа из `ammo_class` на каждый выданный ствол.

Важно: `alife():create(ammo_section)` создаёт предмет патронов с `a_elapsed = box_size` (`CSE_ALifeItemAmmo` в `xrServer_Objects_ALife_Items.cpp`). То есть 3–6 коробок, а не 3–6 патронов.

### 2.4. Костюмы

Обычные NPC **не получают предмет-костюм**. Броня — это визуал (`<visual>` профиля).
Предмет `outfit` есть только у отдельных сюжетных профилей, например:

- `config/gameplay/npc_levels/character_desc_bar.xml`;
- `config/gameplay/npc_levels/character_desc_darkvalley.xml`.

`olr_npc_eqp.script` со временем «съедает» предмет-костюм у сталкеров/бандитов, подменяя `visual_name`. То есть к моменту смерти этого предмета может уже не быть.

---

## 3. Смерть

### 3.1. Точки входа

Онлайн-смерть:

```lua
-- xr_motivator.script
function motivator_binder:death_callback(victim, who)
    ...
    death_manager.drop_manager(self.object):create_release_item()
    ...
end
```

Оффлайн-смерть обрабатывается на первом апдейте трупа:

```lua
-- xr_motivator.script, motivator_binder:update
if self.first_update == false then
    if self.object:alive() == false then
        ...
        death_manager.drop_manager(self.object):create_release_item()
        olr_corpses.del_corpse(self.object)
    end
    self.first_update = true
end
```

### 3.2. `create_release_item`

Файл: `OLR/gamedata/scripts/death_manager.script`.

```lua
local se_obj = alife():object(self.npc:id())
if se_obj.death_droped == true then return end
se_obj.death_droped = true
```

- `death_droped` — флаг в `se_stalker`, сохраняется в сейв (`script_version >= 6`). Защищает от повторной генерации.
- `[dont_spawn_loot]` в spawn_ini отключает **только генерацию**, но не чистку: `keep_item` вызывается до проверки.
- Если у фракции нет таблицы — генерации не будет, но чистка уже выполнена.

### 3.3. `keep_item`: что удаляется

`keep_item` вызывается для каждого предмета через `iterate_inventory`. **Важно:** в текущем движке `CScriptGameObject::IterateInventory` принимает `luabind::functor<void>` и не проверяет возврат (`script_game_object_inventory_owner.cpp:221`). Поэтому `return false` сам по себе ничего не удаляет. Реально удаляются только предметы, для которых вызван `schedule_release()` / `alife():release()`.

| Условие | Что происходит |
|---|---|
| `always_keep_item[section]` | остаётся |
| `ammo_sections[section]` | `schedule_release()` → удаление на следующем апдейте актёра; затем патроны спавнятся заново |
| `food_sections[section]` | `schedule_release()` → удаление; еда и части монстров спавнятся заново по таблицам |
| `device_pda`, `guitar_a`, `yad`, `hand_radio`, `harmonica_a`, `kruglov_flash` | `schedule_release()` |
| `is_medkit()` и `math.random(1,5) ~= 5` | `schedule_release()` в 80% случаев |
| фракция `trader` | `schedule_release()` для всего остального, включая оружие и броню |
| `device_torch` | condition 36–60% (2.5% — 88–100%), остаётся |
| `detector_simple/advances/elite` | `schedule_release()` → удаление; новый детектор спавнится с condition из `[item_condition]` |
| `is_outfit()` | condition 36–50% (exo 16–20%), остаётся |
| оружие в слотах 1/2 | `unload_magazine(false)`, condition 36–50%, случайный rad-флаг, остаётся |
| обычное оружие | 2% шанс condition 89–100%, иначе 56–70%, остаётся |
| всё остальное | `return false`, но **фактически остаётся** (см. выше) |

`[item_condition]` задаёт диапазон condition для спавнимых детекторов:

```ini
[item_condition]
detector_simple   = 6, 60
detector_advances = 12, 70
detector_elite    = 20, 85
```

Спавн идёт через `create_items` → `alife():create` + `level.client_spawn_manager():add` (condition выставляется на клиентском объекте после спавна).

Отложенное удаление:

```lua
function schedule_release(item)
    if item and item:id() then
        deferred_release[item:id()] = true
    end
end
```

`release_deferred_ammo()` вызывается из `bind_stalker.update()` и делает `alife():release(s_obj, true)`.

Практическое следствие: бинты, антирад, гранаты и прочий лут, не попавший в явные ветки, остаётся в трупе. Еда и части монстров удаляются через `[food_sections]` и спавнятся заново; детекторы — через явную ветку и `[item_condition]`. В `.bak`-версии удаление делалось напрямую через `sim:release(obj, true)`, что подтверждает: возврат `keep_item` не используется.

### 3.4. Генерация обычного лута

Таблица фракции: `death_items_by_communities.ltx`.
`death_manager.init_drop_settings()`:

```lua
item_by_community[v][id] = 1000 * tonum(value)
```

То есть `0.03` → `30` → шанс `30/1000 = 3%`.

Количество: `death_items_count.ltx`, секция `item_count_<difficulty>` (`0..3`).
Множитель уровня: `death_items_by_levels.ltx`, секция `level.name()` или `default`.

```lua
min = math.floor(min * mul_by_level[item] + 0.5)
max = math.floor(max * mul_by_level[item] + 0.5)
if max < min then max = min end
```

Генерация:

```lua
local number = math.random(counts.min, counts.max)
create_items(self.npc, item_section, number, chance)
```

`create_items` для не-патронов:

```lua
for i = 1, number do
    if math.random(1000) <= rnd then
        alife():create(section, ...)
    end
end
```

Для секций из `[item_condition]` (детекторы) после `alife():create` регистрируется `level.client_spawn_manager():add(...)`, который выставляет condition на клиентском объекте — иначе онлайн-спавн сохранит 1.0.

То есть **каждый экземпляр** проходит отдельный ролл. Итоговая вероятность хотя бы одного:

```text
P >= 1 = 1 - E[(1 - p)^n],  p = chance / 1000
E[count] = E[n] * p
```

После округления `n` всегда целое. Если множитель уровня равен 0, предмет не выпадает.

### 3.5. Патроны

Старые патроны удаляются отложенно, новые спавнятся по оружию.

`create_release_item` собирает:

- `slot_weapons` — уникальные секции оружия из слотов 1 и 2;
- `inventory_weapons` — уникальные секции оружия из рюкзака (кроме тех, что в слотах).

Для каждого ствола `spawn_weapon_ammo`:

1. Если ствол в `ammo_drop_exclude` (ножи, бинокли) — выход.
2. `ammo_mag_size <= 0` — выход.
3. `ammo_class` → список типов.
4. Кандидаты = типы, которые есть в `ammo_sections` **и** в таблице фракции.
5. Веса: `weight = ammo_base_multiplier[ammo] * rank_multiplier[rank_category][ammo]`. Кандидаты с весом 0 отбрасываются; если положительных весов нет — патроны не спавнятся вообще.
6. Количество:
   ```lua
   number = floor(math.random(ammo_count_base.min, ammo_count_base.max) * count_mult)
   number = max(1, number)
   ```
   `count_mult`:
   - слот — `1.0`;
   - рюкзак — `0.5`.
7. `create_items` для патронов ещё раз применяет `difficulty_multiplier`:
   ```lua
   final = max(1, floor(number * difficulty_multiplier))
   ```
8. Второй тип — с шансом `second_type_chance` (0.25), количество ×0.5. Нулевые веса не выбираются; если после исключения основного типа положительных кандидатов не осталось — второго типа не будет.
9. `se_respawn.create_ammo()` режет количество на коробки по `box_size`.

Для оружия из рюкзака сначала ещё один ролл: `inventory_weapon_ammo_chance = 0.2`.

Важно:

- `ammo_count_base` берётся из `item_count_<difficulty>` **без** множителя уровня. Множитель уровня к патронам не применяется (так и задумано).
- Табличные «шансы» патронов (`ammo_* = 1`) в `death_manager` не используются как вероятность: только как признак «этот тип вообще разрешён этой фракции».
- `create_items` для патронов игнорирует параметр `rnd` и спавнит безусловно.
- `ammo_9x18_pbp` включён: `rank_novice = 0`, `experienced = 0.05`, `veteran = 0.7`, `master = 1.0`, `ammo_base_multiplier = 0.25`.
- `ammo_7.62x54_7h14_anom` и `ammo_psy` остаются в `ammo_sections` (старые патроны удаляются), но не спавнятся: их нет в `item_count_*`, `[stalker]` и `[default]`.

### 3.6. Капсула с артефактами

`capsule_rone` спавнится как обычный предмет по таблице фракции (у сталкеров 1%).
Затем `fill_capsule_with_artefacts`:

- список артефактов — `system_ini` → `[capsule_rone] suitable_arts` (`config/misc/devices.ltx`);
- по рангу (`get_rank_category`):
  - novice: `chance=0.10`, `max=2`;
  - experienced: `0.15`, `2`;
  - veteran: `0.18`, `3`;
  - master: `0.33`, `5`;
- каждый артефакт — отдельный ролл;
- condition 10–80%, цена/вес ±10%.

### 3.7. Особые случаи

- `[dont_spawn_loot]` — отключает генерацию, но не чистку.
- `trader` — намеренно пустая секция: лут не генерируется, `keep_item` удаляет всё, включая патроны.
- `item_dependence` из `death_generic.ltx` **не используется** `death_manager`; это таблица для оффлайн-торговли (`amk_offline_alife`).
- Фракции без собственных таблиц наследуют: `sky`/`iskateli` → `ecolog`, `lastday` → `bandit`, `actor_killer`/`actor_dolg` → `stalker`.
- Еда и части монстров: удаляются через `[food_sections]` и спавнятся заново по таблицам. В `[stalker]` шансы еды 0.06–0.15, частей монстров 0.004–0.03.
- Детекторы: удаляются и спавнятся заново с condition из `[item_condition]`: simple 6–60%, advances 12–70%, elite 20–85%.
- Сложность влияет только на количество патронов (и выбор секции `item_count_*`).
- Ранг влияет на веса типов патронов, аддоны/оружие при спавне и капсулу.
- Уровень влияет на количество обычного лута (множители 0/1).

---

## 4. Формулы для инструмента

### Обычный предмет

```text
p = chance / 1000
n ~ Uniform{min..max}  (после умножения на mul_by_level)
P(>=1) = 1 - sum_n P(n) * (1 - p)^max(0, n)
E[count] = sum_n P(n) * max(0, n) * p
```

### Патроны

```text
count_mult = 1.0 (слот) | 0.5 (рюкзак)
p_call = 1.0 (слот) | 0.2 (рюкзак)
base = random(ammo_count_base.min, ammo_count_base.max)
n1 = max(1, floor(base * count_mult))
n2 = max(1, floor(n1 * difficulty_multiplier))
boxes = ceil(n2 / box_size)
```

Второй тип:

```text
P(second) = 0.25
count_mult_second = count_mult * 0.5
```

### Капсула

```text
E[artefacts | капсула] = max_artefacts * chance
E[artefacts] = P(capsule) * max_artefacts * chance
P(>=1 artefact) = P(capsule) * (1 - (1 - chance) ^ max_artefacts)
```

---

## 4.4. Матрица зависимостей

| Вход | На что влияет |
|---|---|
| `character_community()` | выбор таблицы фракции; специальный режим `trader` |
| `rank()` | веса типов патронов (`rank_*`), капсула; при спавне — таблица оружия |
| `level.name()` | множители количества обычного лута (`death_items_by_levels.ltx`) |
| `level.get_game_difficulty()` | секция `item_count_*` и множитель количества патронов |
| таблица фракции | список секций и шанс на юнит |
| `item_count_<difficulty>` | min/max количества |
| множитель уровня | min/max обычного лута (0/1); на патроны **не** влияет |
| `ammo_sections` | какие патроны удаляются и могут быть пересозданы |
| `ammo_drop_exclude` | ножи/бинокли не дают патронов |
| `ammo_class` оружия | кандидаты типов патронов |
| `ammo_mag_size` | если 0 — патроны не спавнятся |
| `ammo_base_multiplier` × `rank_*` | веса выбора типа патронов |
| `ammo_drop` | шанс второго типа, множители рюкзака |
| `box_size` | нарезка патронов на коробки |
| `keep_items` | предметы, которые никогда не удаляются |
| `food_sections` | еда/части монстров, которые удаляются и спавнятся заново |
| `item_condition` | condition спавнимых детекторов (percent min,max) |
| `capsule_rone.suitable_arts` | список артефактов для капсулы |
| `capsule_<rank>` | шанс и максимум артефактов |
| `[dont_spawn_loot]` | отключает генерацию, но `keep_item` всё равно выполняется |
| `[dont_spawn_character_supplies]` | отключает профильные supplies |
| `death_droped` | защита от повторной генерации (сохраняется в сейв) |

---

## 5. Что неочевидно

1. `return false` в `keep_item` не удаляет предмет.
2. `prob=0` в `<supplies>` C++ превращает в `1.0` — предмет гарантирован.
3. `detector_geiger` удалён из таблиц (секции не существует). `detector_advances/elite` спавнятся с condition из `[item_condition]`. `ammo_9x18_pbp` включён и загейчен по рангу; `ammo_7.62x54_7h14_anom` и `ammo_psy` не спавнятся.
4. Порог ранга в `death_manager` и `olr_newnpc_eqp` теперь совпадает: 300/600/900 — нижние границы experienced/veteran/master.
5. Нулевой вес патрона означает «не спавнится ни основным, ни вторым типом»: `select_ammo_type_for_weapon` фильтрует нули.
6. Дубликаты в `weapon_tables` удалены; веса сведены к первому вхождению.
7. `set_condition` теперь не превышает 1.0: «хорошие» ветки дают 88–100% (фонарь) и 89–100% (оружие).
8. `device_torch` (фонарь) и `hand_torch` (предмет лута) — разные секции.
9. `sky`/`iskateli` наследуют `ecolog`, `lastday` — `bandit`, `actor_killer`/`actor_dolg` — `stalker`, `trader` — пустая секция.
10. `ITERATE_INVENTORY` возвращает `void`; любые будущие правки `keep_item`, рассчитанные на `return false`, работать не будут.
11. Еда и части монстров удаляются и спавнятся заново: `[food_sections]` + таблицы; в трупе больше нет «двойной» еды из supplies.
12. `#include` в XML должен быть в первой колонке; `<actor_dialog>` — вне `<supplies>`.

---

## 6. Карта функций

| Функция | Файл | Назначение |
|---|---|---|
| `se_stalker:on_spawn` | `se_stalker.script` | запуск выдачи оружия |
| `olr_newnpc_eqp.on_spawn` | `olr_newnpc_eqp.script` | оружие/аддоны/гранаты/стартовые патроны |
| `ranks.get_obj_rank_name` | `ranks.script` | категория ранга (game_relations.ltx) |
| `olr_newnpc_eqp.select_weapon` | `olr_newnpc_eqp.script` | взвешенный выбор ствола |
| `xr_motivator:death_callback` | `xr_motivator.script` | вызов `death_manager` |
| `death_manager.init_drop_settings` | `death_manager.script` | загрузка конфигов, кэшей |
| `death_manager.create_release_item` | `death_manager.script` | чистка + генерация |
| `death_manager.keep_item` | `death_manager.script` | правила «что удалить/оставить» |
| `death_manager.spawn_weapon_ammo` | `death_manager.script` | патроны под ствол |
| `death_manager.select_ammo_type_for_weapon` | `death_manager.script` | взвешенный выбор типа патронов |
| `death_manager.fill_capsule_with_artefacts` | `death_manager.script` | артефакты в капсулу |
| `death_manager.schedule_release` | `death_manager.script` | отложенное удаление |
| `death_manager.release_deferred_ammo` | `death_manager.script` / `bind_stalker.script` | удаление на следующем апдейте |
| `se_respawn.create_ammo` | `se_respawn.script` | нарезка патронов на коробки |
| `CSE_ALifeObject::spawn_supplies` | `alife_object.cpp` | `[spawn]` из профиля |
| `CSE_ALifeTraderAbstract::spawn_supplies` | `alife_trader_abstract.cpp` | `device_pda` + `<supplies>` |
| `CSpecificCharacter::Load` | `specific_character.cpp` | разбор профиля |
| `CScriptGameObject::IterateInventory` | `script_game_object_inventory_owner.cpp` | итератор без возврата |
| `CInventoryItem::ChangeCondition` | `inventory_item.cpp` | кламп condition 0..1 |

---

## 7. Инструмент

Интерактивный просмотрщик/редактор: папка `stalker_tools/death_manager_lab`.
Он повторяет формулы выше, показывает иконки предметов и позволяет править конфиги в песочнице с сохранением по кнопке.

Документы лежат в `death_manager_lab/docs` и дублируются в `Q:\OLRDev\docs\gameplay`.

Запуск из корня `stalker_tools`:

```bat
run_death_manager.cmd
```

CLI-проверка:

```bat
python death_manager_lab\main.py --cli --community stalker --rank 400 --level l01_escape --difficulty 1
python death_manager_lab\main.py --lint
```
