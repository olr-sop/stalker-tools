# 04. Отношения, динамические запреты и ассортимент

## 1. Формула отношения (`RELATION_REGISTRY::GetAttitude`)

`relation_registry_inline.h`:

```cpp
CHARACTER_GOODWILL attitude =
      personal_goodwill
    + reputation_goodwill
    + rank_goodwill
    + community_goodwill
    + community_to_community;
```

| Компонент | Где хранится | Диапазон | Комментарий |
|---|---|---|---|
| `personal_goodwill` | `RELATION_REGISTRY::GetGoodwill(from_id, to_id)` | −1000..1000 | личное отношение NPC к актору |
| `community_goodwill` | `GetCommunityGoodwill(from_community, to_id)` | −3000..1000 | как группировка NPC относится лично к актору |
| `community_to_community` | `game_relations.ltx [communities_relations]` | −5000..5000 | матрица «группировка NPC → группировка актора» |
| `rank_goodwill` | `[rank_relations]` | в OLR **все 0** | влияние ранга |
| `reputation_goodwill` | `[reputation_relations]` | в OLR **все 0** | влияние репутации |

В OLR `GetAttitude` фактически = личное + группировка + матрица.

### 1.1. Пороги

`GetRelationType` (`relation_registry_inline.h:48`):

```cpp
attitude < -400  -> enemy
attitude <  500  -> neutral
иначе            -> friend
```

Это пороги **диалогов/отношения**, а не цены. Цена использует
`relation_factor = clamp((attitude+1000)/2000, 0, 1)`, то есть:

* `attitude = -1000` → 0.0 (враг);
* `attitude = 0` → 0.5 (нейтрал);
* `attitude = +1000` → 1.0 (друг).

Значения за пределами ±1000 насыщаются.

### 1.2. Матрица `communities_relations`

Строка — группировка **NPC**, столбец — группировка **актора**.
Актор по умолчанию `actor` (community index 0). Примеры (из
`game_relations.ltx`):

| NPC \ actor | `actor` | `actor_dolg` | `actor_freedom` |
|---|---:|---:|---:|
| `trader` | 0 | 0 | 0 |
| `dolg` | 0 | 600 | 0 |
| `freedom` | 0 | −5000 | 600 |
| `ecolog` | 0 | 5000 | −1500 |
| `monolith` | −5000 | −5000 | 0 |
| `bandit` | −5000 | −5000 | 0 |

Следствия:

* нейтральный актор (`actor`) для большинства торговцев имеет attitude 0 →
  `relation_factor = 0.5`;
* вступление в Долг (`actor_dolg`) даёт +600 у Долга (relation 0.8) и
  −5000 у Свободы (relation 0) — цены меняются очень сильно;
* монолитовец/бандит враждебен уже по матрице, даже без личных действий.

### 1.3. Как меняется goodwill

`relation_registry_actions.cpp` обрабатывает действия актора:

* `RELATION_REGISTRY::ATTACK` — атака персонажа;
* `KILL` — убийство;
* `FIGHT_HELP_HUMAN` / `FIGHT_HELP_MONSTER` — помощь в драке;
* `SOS_HELP` — приход на помощь.

Значения задаются в `[action_points]` (`game_relations.ltx`):

```ini
personal_goodwill_limits  = -1000, 1000
community_goodwill_limits = -3000, 1000

free_friend_attack_goodwill  = -2500
free_neutral_attack_goodwill = -1000
free_enemy_attack_goodwill   = 0
danger_friend_attack_goodwill = -200
...
friend_kill_goodwill = -1000
neutral_kill_goodwill = -1000
enemy_kill_goodwill = 0
community_member_kill_goodwill = -1000
```

`community_member_kill_goodwill` умножается на `communities_sympathy`
(например, `ecolog 0.1`, `dolg 0.1`, `freedom 0.1`), то есть убийство члена
группировки меняет отношение группировки к актору с коэффициентом.

Скрипты могут менять отношение напрямую:

```lua
npc:set_goodwill(value, actor)        -- личное
npc:change_goodwill(delta, actor)
npc:set_relation(game_object.friend, actor)
npc:general_goodwill(actor)           -- прочитать итоговое attitude
```

`set_relation` ставит личный goodwill в `goodwill_enemy = -1000`,
`goodwill_neutal = 0`, `goodwill_friend = 1000` и **не трогает** community
составляющие. Поэтому даже после `set_relation(friend)` итоговый attitude
может быть ниже 500, если матрица/группировка против.

## 2. Динамические запреты на торговлю

Цена — не единственный фильтр. Торговля может быть недоступна вообще.

### 2.1. Ночь

* `olr.script:check_time()` выдаёт `olr_traders_day` или `olr_traders_night`.
* `xr_conditions.is_day()`: `>= 6` и `< 21`.
* `bind_monster` для `script_trader`: ночью `disable_trade()`, днём
  `enable_trade()`.
* `xr_motivator` для community `trader` — то же.
* Диалоги Бармена/Сидоровича/военного торговца проверяют
  `olr_traders_night`; `olr_pda.script` блокирует ПДА-торговлю.
* Обычные сталкеры (не `script_trader`) ночью не обязательно закрыты,
  но их бартер может быть выключен скриптом.

### 2.2. Спавн-рандом обычных сталкеров

`xr_motivator.script:85`:

```lua
if profile == "bar_duty_medic" or community == "trader" then
    enable_trade()
elseif community in {deads, sin, zombied, monolith, sliznyaki, neutral} then
    disable_trade()
elseif act_rank <= stk_rank then
    if math.random(1,2) == 1 then disable_trade() else enable_trade() end
end
```

То есть:

* торговцы и бармен-медик всегда открыты;
* мёртвые/грешники/зомби/монолит/слизняки/нейтралы никогда не торгуют;
* если ранг актора ≤ ранга сталкера, с шансом 50% торговля выключается.

Это не конфиг `trade_*.ltx`, а скриптовый гейт; редактор его не меняет.

### 2.3. Раненые

`xr_wounded.script:112` — `disable_trade()` при ранении,
`xr_wounded.script:212` — `enable_trade()` при восстановлении.

### 2.4. Согласие на бартер

`olr_ai_trade_agree.script`:

* `enable_trade()` после согласия NPC;
* `disable_trade()` после таймера/отказа;
* схема `trade_agree` живёт в `db.storage[npc:id()].trade_agree`.

### 2.5. `IsTradeEnabled` в UI

`UITalkWnd` показывает кнопку торговли только если
`m_pOthersInvOwner->IsTradeEnabled()` и объект не монстр. Поэтому
`disable_trade()` = кнопки нет, даже если `trade_*.ltx` идеален.

## 3. Что продаёт обычный сталкер (не `CAI_Trader`)

Это отдельная логика `CAI_Stalker::update_sell_info` и
`CAI_Stalker::AllowItemToTrade` (`ai_stalker_alife.cpp`).

### 3.1. `tradable_item`

```cpp
if (!inventory_item->useful_for_NPC()) return false;
if (PDA && pda->GetOriginalOwnerID() == current_owner_id) return false;
return trade_parameters().enabled(action_sell, section);
```

То есть `generic_sell` (или другой `sell_condition` сталкера) **фильтрует
список его товаров**. Если предмет помечен `;NO TRADE` в `generic_sell`,
сталкер его не продаст, даже если он у него есть.

### 3.2. `update_sell_info`

1. `m_temp_items` очищается.
2. `fill_items(inventory, this, -1)` собирает все `tradable_item` и
   складывает их стоимость в `m_total_money`.
3. `select_items()`:
   * `choose_food()` — заглушка (сталкер не меняет еду);
   * `choose_weapon(Knife/Secondary/Primary/Grenade)` — выбирает лучшее
     оружие по `ef_weapon_type`/`ItemValue` и «покупает» его виртуально
     (`buy_item_virtual` ставит `m_new_owner_id = ID()`);
   * `attach_available_ammo` — до 10 коробок патронов к выбранному оружию;
   * `choose_medikit`/`choose_equipment` — заглушки;
   * `choose_detector` — лучший детектор.
4. Все не-`tradable_item` предметы добавляются с `m_new_owner_id = ID()`.
5. `can_sell(item)` возвращает `m_new_owner_id != ID()`.

Итог: живой сталкер продаёт **всё, кроме**:

* предметов, помеченных `NO TRADE` в его `sell_condition` (обычно
  `generic_sell`);
* лучшего оружия/патронов к нему/детектора, которые он «оставил себе»;
* еды (она не выбирается, значит остаётся продаваемой? — `choose_food`
  заглушка, поэтому еда не получает `ID()` и продаётся);
* квестовых/`can_trade=false`.

### 3.3. Мёртвый сталкер

`AllowItemToTrade` для мёртвого:

```cpp
return trade_parameters().enabled(action_show, section);
```

`show_condition` в OLR не вызывается, поэтому `m_show` пуст → всё разрешено.
Но `UICarBodyWnd` для трупа использует `AddAvailableItems(..., false)`,
то есть `CanTrade()` вообще не вызывается. `show_condition` — мёртвый код
в текущей сборке.

## 4. NPC-to-NPC бартер: `xrs_trade.script`

Это не торговля с актором, а сцена, где два сталкера встречаются и один
передаёт другому хабар.

* Пары создаются событиями (`on_item_drop`, `on_sms_trade_otvet`,
  `on_random_trade_request`) с кулдауном и лимитом `max_pairs = 2`.
* Исключённые community: `zombied`, `sin`, `military`, `bandit`,
  `voenstals`, `trader`, `monolith`, `killer`.
* `celling_habar_svoi(npc, target)`:

```lua
npc:iterate_inventory(function(_, item)
    if item:is_artefact() or item:is_ammo()
       or (item:is_weapon() and npc:is_in_ruck(item)) then
        npc:transfer_item(item, target)
        npc:give_money(item:cost())
    end
end)
```

То есть NPC передаёт артефакты/патроны/оружие из рюкзака и получает
**полную `cost`**, без condition и отношения. Это пополняет инвентарь
торговца (если target — торговец) и влияет на ассортимент до следующего
рестока.

## 5. `olr_ai_trade.script` — NPC идёт к торговцу

Схема `ai_tradings` (не путать с `xrs_trade`):

* очередь 1–3 NPC у торговой точки;
* `economy_mode = abstract | real` (`[olr_ai_trade_settings]`);
* `sell_k = 0.4` — NPC получает `floor(item:cost() * condition * sell_k)`;
* `buy_reserve_k = 0.7` — NPC тратит не более 70% денег на закупку;
* `trader_pays = true` — в real-режиме торговец реально платит;
* NPC продаёт оружие/артефакты/патроны/еду/расходники, кроме
  `dont_sell_items` (`device_pda`, `bolt`);
* затем покупает по фиксированному списку (`medkit`, `bandage`, `antirad`,
  `battery_change`, `stalker_outfit`, `wpn_toz34`, `ecolog_outfit`,
  `wpn_lr300`, `scientific_outfit`, `wpn_vintorez`).

Это ещё один источник пополнения ассортимента торговца (в real-режиме)
и денег NPC. Цены здесь **не** используют `trade_*.ltx`; это отдельная
экономика.

## 6. Оффлайн-экономика: `amk_offline_alife.script`

При обновлении оффлайн-таблиц (`update_npc_tables` → `process_trade`):

```lua
local sini = ini_file("misc\\trade_generic.ltx")
cfg_sell = sini:r_string("trader", "sell_condition")   -- ПЛОСКОЕ имя секции!
if sini:section_exist(cfg_sell) then
    for each line with non-empty value:
        sell_table[id] = true
end
```

Далее NPC продаёт/покупает предметы по `sell_table`, `item_dependence`,
`always_keep_item`; это меняет их инвентарь и деньги в оффлайне.

Важно: `amk_offline_alife` **не умеет** condlist в `sell_condition`. Если
в `trade_generic.ltx` заменить `sell_condition = generic_sell` на
`{+info} generic_sell, ...`, `section_exist(cfg_sell)` вернёт false, и
`sell_table` будет пустым → оффлайн-торговля сломается. Это причина, по
которой `trade_generic.ltx` должен оставаться простым.

## 7. Прочие источники ассортимента

| Механизм | Что делает | Влияние |
|---|---|---|
| `buy_supplies` | ресток раз в 24 ч | полная замена инвентаря |
| игрок продаёт вещи | предметы остаются у торговца | до следующего рестока |
| `xrs_trade` | NPC-бартер | добавляет артефакты/патроны/оружие |
| `olr_ai_trade` | NPC приходит к торговцу | продаёт хабар, покупает снаряжение |
| `amk_offline_alife` | оффлайн-симуляция | меняет инвентарь/деньги NPC |
| `olr_trade_manager.trading_start` | при открытии торговли переносит содержимое тайников Бармена/Профессора | пополняет инвентарь перед сделкой |
| `olr_ofl_trade` | оффлайн-события Профессора/Бара | артефакты, деньги, новая броня |

`olr_trade_manager.trading_start`:

* если `obj:name() == "bar_barman"` — переносит предметы из
  `lvl5_bar_box_barmena` в Бармена (часть патронов может удаляться);
* если `obj:name() == "yan_scientist_gorbovsky"` — переносит всё из
  `lvl7_yantar_arts_box_profa` в Профессора.

Это происходит **до** открытия окна торговли, поэтому влияет на текущий
ассортимент.

## 8. Практическая модель «почему цена такая»

1. Взять `cost` предмета.
2. Умножить на condition-фактор.
3. Определить активную buy/sell-секцию по инфопорциям/функциям.
4. Найти в ней предмет:
   * нет строки → defaults `[trade]` (1/1);
   * пустая строка → торговля запрещена (цена 0, предмет не в списке);
   * два числа → friend/enemy.
5. Посчитать `attitude` NPC→актор (личное + группировка + матрица).
6. Интерполировать `enemy → friend` по `attitude`.
7. `floor(...)`.
8. Проверить скриптовые гейты (ночь, ранение, ранг, community) и деньги.
