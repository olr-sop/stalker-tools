# 01. Движковый конвейер торговли

## 1. Классы и файлы

| Класс / функция | Файл | Роль |
|---|---|---|
| `CInventoryOwner` | `InventoryOwner.cpp/.h` | владелец инвентаря и денег; создаёт `CTrade` и `CTradeParameters` |
| `CTrade` | `trade.cpp`, `trade2.cpp`, `trade.h` | сессия сделки, `GetItemPrice`, `TransferItem`, партнёр |
| `CTradeParameters` | `trade_parameters*` | набор `buy`/`sell`/`show` параметров конкретного владельца |
| `CTradeActionParameters` | `trade_action_parameters*` | `m_enabled`, `m_disabled`, `m_default` для одного действия |
| `CTradeFactorParameters` | `trade_factor_parameters*` | точный map `section → CTradeFactors` |
| `CTradeBoolParameters` | `trade_bool_parameters*` | список запрещённых секций (`NO TRADE`) |
| `CTradeFactors` | `trade_factors*` | пара `friend_factor`, `enemy_factor` |
| `CPurchaseList` | `purchase_list*` | ресток `buy_supplies`, `sell_useless_items`, `deficit` |
| `CUITradeWnd` | `ui/UITradeWnd.cpp` | окно обмена, списки, цены, `PerformTrade` |
| `RELATION_REGISTRY` | `relation_registry*` | `GetAttitude`, goodwill, community relations |
| `CAI_Trader` | `ai/trader/ai_trader.cpp` | торговец: `AllowItemToTrade`, `ArtefactPrice`, анимации |
| `CAI_Stalker` | `ai_stalker_alife.cpp` | бартер обычного сталкера: `can_sell`, `update_sell_info` |

## 2. Инициализация параметров торговли

### 2.1. Секция `trade_section`

При `net_Spawn` каждого `CInventoryOwner`:

```cpp
m_trade_parameters = xr_new<CTradeParameters>(trade_section());
```

`CInventoryOwner::trade_section()` (`InventoryOwner.cpp:571`):

```cpp
return READ_IF_EXISTS(pSettings, r_string,
                      game_object->cNameSect(), "trade_section", "trade");
```

То есть по умолчанию берётся секция `[trade]` из `system.ltx`. В OLR это:

```ini
[trade]
buy_price_factor_hostile  = 1
buy_price_factor_friendly = 1
sell_price_factor_hostile = 1
sell_price_factor_friendly= 1
```

Это **факторы по умолчанию** для предметов, которых нет в активной секции.

> **Важная инверсия.** Конструктор `CTradeParameters` передаёт в
> `CTradeFactors(friend, enemy)` сначала **hostile**, затем **friendly**:
>
> ```cpp
> m_buy(CTradeFactors(
>     pSettings->r_float(section,"buy_price_factor_hostile"),
>     pSettings->r_float(section,"buy_price_factor_friendly")))
> ```
>
> То есть эффективные defaults: `friend = hostile`, `enemy = friendly`.
> В OLR все четыре значения равны 1, поэтому незаметно. Если менять
> `[trade]`, помните об этом.

### 2.2. Выбор файла пресета у NPC

`xr_logic.configure_schemes()` (`xr_logic.script:178`):

```lua
local trade_ini = utils.cfg_get_string(actual_ini, section_logic, "trade",
                     npc, false, "", "misc\\trade_generic.ltx")
trade_manager.trade_init(npc, trade_ini)
```

Условие входа: `stype == modules.stype_stalker` **или**
`npc:clsid() == clsid.script_trader`.

Следствия:

* любой сталкер получает торговый пресет; если в его логике нет `trade = …`,
  используется `misc\trade_generic.ltx`;
* `script_trader` (Сидорович, Бармен и т.п.) тоже инициализируется, даже если
  это не `stype_stalker`;
* файл загружается через `ini_file(cfg)`, то есть путь относителен
  `gamedata/config` и использует обратные слэши (`misc\trade_barman.ltx`).

## 3. Формула цены (`trade2.cpp::CTrade::GetItemPrice`)

### 3.1. Код

Упрощённо, с сохранением порядка операций:

```cpp
float base_cost;
if (pArtefact && pThis.type == TT_ACTOR && pPartner.type == TT_TRADER)
    base_cost = pTrader->ArtefactPrice(pArtefact);   // тоже Cost()
else
    base_cost = pItem->Cost();                       // u32 из [section] cost

float condition_factor = powf(pItem->GetCondition()*0.9f + .1f, 0.75f);

CHARACTER_GOODWILL attitude =
    RELATION_REGISTRY().GetAttitude(pPartner.inv_owner, pThis.inv_owner);

float relation_factor;
if (attitude == NO_GOODWILL)
    relation_factor = 0.f;
else
    relation_factor = float(attitude + 1000.f) / 2000.f;
clamp(relation_factor, 0.f, 1.f);

// pThis — владелец CTrade, на котором считают цену.
// В UI это NPC: m_pOthersTrade = pOur->GetTrade()->GetPartnerTrade().
if (buying) {
    if (!pThis.inv_owner->trade_parameters()
             .enabled(action_buy, pItem->object().cNameSect()))
        return 0;
    factors = pThis.inv_owner->trade_parameters()
             .factors(action_buy, pItem->object().cNameSect());
} else {
    if (!pThis.inv_owner->trade_parameters()
             .enabled(action_sell, pItem->object().cNameSect()))
        return 0;
    factors = pThis.inv_owner->trade_parameters()
             .factors(action_sell, pItem->object().cNameSect());
}

float action_factor;
if (friend <= enemy)
    action_factor = friend + (enemy - friend) * (1 - relation_factor);
else
    action_factor = enemy + (friend - enemy) * relation_factor;
clamp(action_factor, min(friend,enemy), max(friend,enemy));

float deficit_factor = 1.f;          // #if 0 — реальный deficit отключён

u32 result = iFloor(base_cost * condition_factor *
                    action_factor * deficit_factor);
return result;
```

### 3.2. Что это значит

* **Обе ветки `action_factor` — одна и та же линейная интерполяция**:
  при `relation_factor = 0` получается `enemy`, при `1` — `friend`.
  Первая ветка написана «от friend», вторая «от enemy», но математически
  это `enemy + (friend − enemy) · relation`.
* `condition_factor` при 100% = 1.0; при 0% = `0.1^0.75 ≈ 0.1778`.
  Комментарий в коде «10% от цены» врёт: реальный минимум ≈17.8%.
* `deficit_factor` всегда 1; `CPurchaseList::deficit()` считается, но не
  используется.
* Результат — `u32`; при отрицательных факторах будет переполнение.
* Цена за один предмет; UI суммирует по всем ячейкам и дочерним стекам
  (`CUITradeWnd::CalcItemsPrice`).

### 3.3. Переменные и их источники

| Переменная | Источник | Влияние |
|---|---|---|
| `base_cost` | `cost` предметной секции | линейно |
| `condition` | `CInventoryItem::GetCondition()` (0..1) | степенно, `(0.9c+0.1)^0.75` |
| `attitude` | `RELATION_REGISTRY::GetAttitude(NPC, actor)` | линейно через `relation_factor` |
| `friend_factor` | активная секция `buy`/`sell` | верхняя граница при relation=1 |
| `enemy_factor` | активная секция `buy`/`sell` | нижняя граница при relation=0 |
| `deficit_factor` | — | всегда 1 в OLR |
| `quantity` | UI | умножает итог, не цену за штуку |

### 3.4. Пример: АК-74

`wpn_ak74`, `cost = 170`, `trader_start_sell` содержит `wpn_ak74 = 4.5, 6.5`.

| attitude | relation | action (sell) | Цена |
|---:|---:|---:|---:|
| −1000 (враг) | 0.00 | 6.5 | 1105 |
| −400 (порог врага) | 0.30 | 5.9 | 1003 |
| 0 (нейтрал) | 0.50 | 5.5 | 935 |
| 500 (порог друга) | 0.75 | 5.0 | 850 |
| 1000 (друг) | 1.00 | 4.5 | 765 |

Для закупки `trader_generic_buy` содержит `wpn_ak74 = 0.2, 0.1`:

| attitude | relation | action (buy) | Цена |
|---:|---:|---:|---:|
| −1000 | 0.00 | 0.10 | 17 |
| 0 | 0.50 | 0.15 | 25 |
| 1000 | 1.00 | 0.20 | 34 |

При condition 50% цена умножается на `(0.55)^0.75 ≈ 0.6389`:
например, продажа 935 → 597.

## 4. Семантика `CTradeParameters`

### 4.1. `enabled()`

```cpp
if (action(type).disabled(section))          return false;
if (default_trade_parameters().action(type).disabled(section)) return false;
return true;
```

То есть:

* **явный пустой ключ** в активной секции → `disabled` → `false`;
* **явный пустой ключ** в глобальных default-параметрах → `false`;
* иначе `true`.

### 4.2. `factors()`

```cpp
if (action(type).enabled(section))          return action(type).factors(section);
if (default_trade_parameters().action(type).enabled(section))
                                            return default...factors(section);
return action(type).default_factors();
```

То есть:

1. явные два числа в активной секции;
2. явные два числа в глобальных default-параметрах (в OLR не используются);
3. `default_factors()` из `[trade]` (обычно 1/1).

### 4.3. `process()`

```cpp
_action.clear();
for each line in section:
    if (value empty) { _action.disable(key); continue; }
    THROW3(_GetItemCount(value) == 2, "Invalid parameters in section", section);
    _action.enable(key, CTradeFactors(atof(item0), atof(item1)));
```

Ключевые следствия:

* `clear()` **полностью заменяет** набор при каждой смене секции; слоёв нет.
* `_GetItemCount` считает **запятые**, а не пробелы:
  * `1, 0.6` → 2 — ок;
  * `1, 0,6` → 3 — `THROW3`;
  * `2\t\t0.8` → 1 — `THROW3`.
* `atof` парсит ведущее число, поэтому `0.5abc` станет `0.5`.
* Дубликаты ключей в файле `CInifile` схлопывает: остаётся последняя строка.

## 5. UI: как формируются списки и цены

### 5.1. Кто чей `CTrade`

`CUITradeWnd::InitTrade(actor, npc)`:

```cpp
m_pTrade        = pOur->GetTrade();                       // CTrade актора
m_pOthersTrade  = pOur->GetTrade()->GetPartnerTrade();    // CTrade NPC
```

`UpdatePrices()`:

```cpp
m_iOurTradePrice    = CalcItemsPrice(&UIOurTradeList,   m_pOthersTrade, true);
m_iOthersTradePrice = CalcItemsPrice(&UIOthersTradeList, m_pOthersTrade, false);
```

То есть **обе цены считает CTrade торговца** (`pThis = NPC`, `pPartner = actor`).
`bBuying = true` — NPC покупает у актора; `false` — NPC продаёт актору.

### 5.2. Фильтрация списков

`UpdateLists()`:

```cpp
m_pInv->AddAvailableItems(ruck_list, true);          // вещи актора
m_pOthersInv->AddAvailableItems(ruck_list, true);    // вещи NPC
```

`for_trade=true` → `CInventoryItem::CanTrade()`:

```cpp
return AllowItemToTrade(this, place) && FCanTrade && !IsQuestItem();
```

`AllowItemToTrade` зависит от класса владельца:

* **`CAI_Trader`** → `CInventoryOwner::AllowItemToTrade` →
  `trade_parameters().enabled(action_sell, section)`.
  Значит список товаров торговца фильтруется его **`sell_condition`**:
  `NO TRADE`-строки не попадут в окно.
* **живой `CAI_Stalker`** → `can_sell(item)` из `update_sell_info()`:
  сложный алгоритм выбора, что сталкер оставит себе (см. doc 04).
* **мёртвый `CAI_Stalker`** → `trade_parameters().enabled(action_show, …)`.
  `show_condition` в OLR нигде не вызывается, поэтому список пуст →
  всё разрешено. Но трупы в `UICarBodyWnd` используют `for_trade=false`,
  так что `show_condition` фактически мёртв.

`CanMoveToOther()` (перетаскивание вещи актора торговцу):

```cpp
if (!m_pOthersInvOwner->trade_parameters()
         .enabled(action_buy, section)) return false;
if (otherInvWeight - r2 + r1 + itmWeight > otherMaxWeight) return false;
```

То есть **закупка** фильтруется `buy_condition`, а **продажа** — через
`AddAvailableItems` и `CanTrade()` (для торговца — `sell_condition`).

### 5.3. `PerformTrade`

```cpp
int delta = m_iOurTradePrice - m_iOthersTradePrice;
our_money    += delta;
others_money -= delta;
if (our_money >= 0 && others_money >= 0 &&
    (m_iOurTradePrice >= 0 || m_iOthersTradePrice > 0))
{
    m_pOthersTrade->OnPerformTrade(...);
    TransferItems(&UIOurTradeList,   &UIOthersBagList, m_pOthersTrade, true);
    TransferItems(&UIOthersTradeList,&UIOurBagList,    m_pOthersTrade, false);
}
```

Проверка кошельков: **у обеих сторон должно хватить денег**. Если у торговца
нет денег, сделку провести нельзя, даже если он готов купить предмет.

`TransferItem` (`trade.cpp`/`trade2.cpp`):

* `bBuying=true` — актор продаёт, NPC покупает: NPC получает предмет,
  актор получает деньги;
* `bBuying=false` — NPC продаёт, актор покупает;
* для артефактов у `CAI_Trader` вызывается `BuyArtefact` (в OLR всегда
  `false`) и `m_bNeedToUpdateArtefactTasks` (не используется);
* при участии актора вызывается Lua-callback
  `GameObject::eTradeSellBuyItem` (см. `bind_stalker.script:on_trade`,
  только для статистики).

## 6. Деньги

### 6.1. Кошелёк

`CInventoryOwner::set_money`:

```cpp
if (InfinitiveMoney())
    m_money = _max(m_money, amount);
else
    m_money = amount;
```

* `InfinitiveMoney()` — флаг `infinitive` из `<money ...>` профиля персонажа.
* При бесконечных деньгах `set_money` **не уменьшает** сумму: торговец
  может платить сколько угодно. UI показывает `---` вместо суммы.
* Обычный торговец при покупке теряет деньги; при продаже — получает.

### 6.2. Стартовые деньги

`CSE_ALifeTraderAbstract` при инициализации профиля:

```cpp
u32 min_m = selected_char.MoneyDef().min_money;
u32 max_m = selected_char.MoneyDef().max_money;
if (min_m != 0 && max_m != 0) {
    m_dwMoney = min_m;
    if (min_m != max_m) m_dwMoney += Random.randI(max_m - min_m);
}
```

XML-профили лежат в `OLR/gamedata/config/gameplay/npc_levels/character_desc_*.xml`
(и `npc_simulation/`). Пример:

```xml
<money min="600" max="6000" infinitive="0"/>
```

### 6.3. `need_restore_money`

`trade_manager.update` при каждом рестоке:

```lua
local min_money = npc:get_min_money()
local max_money = npc:get_max_money()
if npc:get_money_restore() then
    if npc:money() < max_money then
        npc:set_money(math.random(min_money, max_money))
    end
end
```

То есть при `need_restore_money = true` деньги **не добавляются**, а
**перезаписываются** случайным значением из диапазона, если текущая сумма
ниже максимума. Если денег больше максимума, ничего не происходит.

## 7. Что ещё важно

* `CTrade::CanTrade()` (`trade2.cpp:17`) проверяет дистанцию 0.5–4.5 м и
  взаимный разворот 165–195°; в текущем UI это не основной путь, но
  исторический код остался.
* `CTrade::GetTradeInv()` возвращает обычный `inventory()`; закомментированный
  вариант с `m_trade_storage` не используется.
* `trade_manager` вызывает C++ `npc:buy_condition(ini, section)` и
  `npc:sell_condition(ini, section)`; это методы `CScriptGameObject`
  (`script_game_object3.cpp:785+`), которые делают
  `inventory_owner->trade_parameters().process(...)`.
* Глобальные `buy_condition(float,float)` / `sell_condition(float,float)`
  меняют `default_trade_parameters()` — в OLR скрипты их не вызывают.
* `show_condition(ini, section)` экспортирован, но вызовов в скриптах нет.
