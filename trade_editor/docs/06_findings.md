# 06. Найденные баги и важные нюансы

Валидатор `stalker_tools/trade_editor` проверяет те же условия, что и C++-парсеры
`CTradeParameters::process` / `CPurchaseList::process`. На текущих
`trade_*.ltx` он нашёл **9 битых строк** (7 в `trade_dolg`, 1 в
`trade_trader`, 1 в `trade_ecolog`) и **3 структурные ошибки** в
`trade_empty.ltx`; каждая из них способна прервать обновление торговли
или ресток.

## 1. Сводная таблица

| # | Файл:строка | Строка | Проблема | Последствие |
|---:|---|---|---|---|
| 1 | `trade_dolg.ltx:383` | `stalker_duty_outfit = 1, 0,6` | 3 значения вместо 2 | `THROW3` в `CTradeParameters::process` при активной `duty_buy_after_join` |
| 2 | `trade_dolg.ltx:603` | `ammo_5.45x39_ap = 4, 0,95` | 3 значения | `THROW3` в `CPurchaseList::process` при рестоке `supplies_after_join` |
| 3 | `trade_dolg.ltx:642` | `wpn_tiss = 2, 0,85` | 3 значения | то же |
| 4 | `trade_dolg.ltx:643` | `wpn_groza = 1, 0,9` | 3 значения | то же |
| 5 | `trade_dolg.ltx:644` | `wpn_val = 2, 0,9` | 3 значения | то же |
| 6 | `trade_dolg.ltx:645` | `wpn_vintorez = 2, 0,9` | 3 значения | то же |
| 7 | `trade_dolg.ltx:646` | `wpn_svd = 2, 0,9` | 3 значения | то же |
| 8 | `trade_trader.ltx:1715` | `wpn_addon_silencer = 2 0.8` | 1 значение (нет запятой) | `THROW3` при рестоке `supplies_after_destroyedsin` |
| 9 | `trade_ecolog.ltx:263` | `snotvornoe = 0.7, 0.6` | `atoi("0.7") = 0` | 0 попыток спавна; в debug `VERIFY3(count)` |
| 10 | `trade_empty.ltx` | нет `[trader]` | нет обязательных полей | `trade_manager.trade_init` падает; файл непригоден |
| 11 | `trade_empty.ltx` | нет `buy_condition` | — | то же |
| 12 | `trade_empty.ltx` | нет `sell_condition` | — | то же |

> Строки 10–12 — один и тот же дефект `trade_empty.ltx`; в таблице разбит
> по трём проверкам валидатора.

## 2. Почему это именно ошибки, а не «русский формат»

`_GetItemCount` (`olr_engine/xray/xrCore/xr_trims.cpp:114`) считает
**запятые**, а не пробелы:

```cpp
int _GetItemCount(LPCSTR src, char separator) {
    u32 cnt = 0;
    if (src && src[0]) {
        LPCSTR res = src;
        LPCSTR last_res = res;
        while (0 != (res = strchr(res, separator))) { res++; last_res = res; cnt++; ... }
        if (xr_strlen(last_res)) cnt++;
    }
    return cnt;
}
```

`CTradeParameters::process` (`trade_parameters_inline.h:126`):

```cpp
THROW3(_GetItemCount(*(*I).second) == 2,
       "Invalid parameters in section", *section);
```

`CPurchaseList::process` (`purchase_list.cpp:32`):

```cpp
THROW3(_GetItemCount(*(*I).second) == 2,
       "Invalid parameters in section", section);
```

`THROW3` — это `throw` (в `xrGame/StdAfx.h`), то есть исключение, которое
прерывает `process`; в debug-сборке дополнительно `VERIFY3`. В любом случае
торговля/ресток не обновятся.

`atoi("0.7")` = 0; `atoi("4.9")` = 4. Поэтому дробный `count` — не
«0.7 попытки», а 0 попыток.

## 3. Как исправить

### 3.1. Автоматическое исправление

В редакторе есть кнопка «Исправить 0,X…» (вкладка «Аудит»). Она
находит однозначные случаи `1, 0,6` / `4, 0,95` / `2   0.8` и заменяет их
на `1, 0.6` / `4, 0.95` / `2, 0.8`. Это исправляет 8 из 9 строк; девятая
(`trade_ecolog snotvornoe = 0.7, 0.6`) требует ручного решения, потому что
непонятно, задумывалось ли `1, 0.7` или что-то ещё.

### 3.2. `trade_dolg.ltx`

```ini
; было
stalker_duty_outfit = 1, 0,6
ammo_5.45x39_ap    = 4, 0,95
wpn_tiss           = 2, 0,85
wpn_groza          = 1, 0,9
wpn_val            = 2, 0,9
wpn_vintorez       = 2, 0,9
wpn_svd            = 2, 0,9

; стало
stalker_duty_outfit = 1, 0.6
ammo_5.45x39_ap    = 4, 0.95
wpn_tiss           = 2, 0.85
wpn_groza          = 1, 0.9
wpn_val            = 2, 0.9
wpn_vintorez       = 2, 0.9
wpn_svd            = 2, 0.9
```

Смысл не меняется: `0,6` задумано как `0.6`. Для поставок первое число —
целый count, второе — probability.

### 3.3. `trade_trader.ltx`

```ini
; было
wpn_addon_silencer = 2        0.8
; стало
wpn_addon_silencer = 2,       0.8
```

### 3.4. `trade_ecolog.ltx`

```ini
; было
snotvornoe = 0.7, 0.6
; стало (вероятно, задумано 1 попытка с шансом 0.7)
snotvornoe = 1, 0.7
```

`0.7` как count не имеет смысла: `atoi` даст 0. Если задумывалось
«0.7 штуки», то в движке такого нет — только целое число попыток.

### 3.5. `trade_empty.ltx`

Либо не использовать, либо добавить:

```ini
[trader]
buy_condition  = empty_generic_buy
sell_condition = empty_generic_sell
```

и создать `empty_generic_sell`. Сейчас файл — заготовка без `[trader]`.

## 4. Структурные нюансы (не баги, но важно)

### 4.1. Отсутствие строки включает предмет

Это главный источник «почему он продаёт то, чего нет в конфиге».
`CTradeParameters::enabled` возвращает `true`, если секции нет ни в
`m_disabled`, ни в default. `factors` возвращает `default_factors()` из
`[trade]` (1/1). Поэтому:

* `NO TRADE` — явный запрет;
* удаление строки — снятие запрета и возврат к 1/1;
* новый предмет без строки — автоматически торгуется по 1/1.

Редактор показывает отсутствующие предметы и их defaults.

### 4.2. Инверсия defaults в конструкторе

`CTradeParameters` передаёт `hostile` как `friend_factor`, а `friendly` —
как `enemy_factor`:

```cpp
m_buy(CTradeFactors(
    pSettings->r_float(section,"buy_price_factor_hostile"),
    pSettings->r_float(section,"buy_price_factor_friendly")))
```

В OLR все четыре значения = 1, поэтому незаметно. Если менять `[trade]`,
помните: эффективные defaults перепутаны местами.

### 4.3. `deficit_factor` отключён

`trade2.cpp`:

```cpp
#if 0
    float deficit_factor = partner.inv_owner->deficit_factor(...);
#else
    float deficit_factor = 1.f;
#endif
```

`CPurchaseList` всё равно считает `m_deficits`, но цена их не использует.
Не пытайтесь «настроить дефицит» через `buy_supplies` — он не влияет.

### 4.4. `show_condition` мёртв

`CScriptGameObject::show_condition` экспортирован, но:
* `trade_manager` его не вызывает;
* `UICarBodyWnd` для трупов использует `AddAvailableItems(..., false)`,
  то есть `CanTrade()` не вызывается;
* следовательно, `m_show` всегда пуст, а `CAI_Stalker::AllowItemToTrade`
  для мёртвого возвращает `true` для всего.

### 4.5. `trade_generic.ltx` — глобальный

* используется всеми сталкерами без `trade = ...`;
* `amk_offline_alife` читает `[trader] sell_condition` как **плоское имя
  секции**, поэтому не заменяйте его на condlist;
* `generic_sell` фильтрует, что живой сталкер готов продать
  (`tradable_item`), а `generic_buy` задаёт его закупочные цены.

### 4.6. Ночной и раненый гейты

Даже идеальные коэффициенты не помогут, если:
* ночь (21:00–05:59) и NPC — `script_trader`/community `trader`;
* NPC ранен (`xr_wounded`);
* у обычного сталкера сработал рандом `act_rank <= stk_rank` (50%);
* community — `deads`, `sin`, `zombied`, `monolith`, `sliznyaki`,
  `neutral`;
* `olr_ai_trade_agree` ещё не дал согласие.

### 4.7. Деньги — жёсткий лимит

`PerformTrade` проверяет `others_money >= 0` и `our_money >= 0`.
Если у торговца нет денег, он не купит предмет, даже если `buy_condition`
разрешает. `need_restore_money` помогает только на рестоке (раз в 24 ч).

### 4.8. Вес торговца

`CanMoveToOther`:

```cpp
if (otherInvWeight - r2 + r1 + itmWeight > otherMaxWeight) return false;
```

Максимальный вес NPC задаётся `inv_max_weight` в его логике (например,
`bar_barman.ltx` → 10 000). Если превышен, игрок не сможет передать
предмет торговцу, даже если цена положительная.

## 5. Что стоит проверить в игре

1. `trade_dolg` после вступления в Долг: активна ли `duty_buy_after_join`,
   не прерывается ли обновление на `stalker_duty_outfit`.
2. `trade_dolg` после `supplies_after_join`: ресток не падает на
   `ammo_5.45x39_ap`/`wpn_tiss`/`wpn_groza`/`wpn_val`/`wpn_vintorez`/`wpn_svd`.
3. `trade_trader` после `supplies_after_destroyedsin`: не падает ли на
   `wpn_addon_silencer`.
4. `trade_ecolog`: появляется ли `snotvornoe` в поставках (сейчас 0 попыток).
5. Ночью у Бармена/Сидоровича кнопка торговли действительно скрыта.
6. У обычного сталкера с высоким ранком торговля может быть выключена
   рандомом — это не баг конфига.

## 6. Методика проверки

* Все проверки воспроизводят C++-код, а не «здравый смысл»:
  `_GetItemCount` по запятым, `atoi/atof`, `section_exist`, `enabled`.
* Формула цены сверена с `trade2.cpp` построчно.
* Значения `attitude` сверены с `relation_registry_inline.h` и
  `game_relations.ltx`.
* Поведение списков сверено с `UITradeWnd.cpp` и `Inventory.cpp`.
* Таймеры/сохранение сверены с `trade_manager.script`.
* Найденные баги воспроизводятся на уровне парсера: редактор показывает
  `ОШИБКА` и не даёт сохранить без подтверждения.
