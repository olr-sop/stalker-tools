# 03. Справочник `trade_*.ltx`

## 1. Где лежат и кто использует

Каталог: `OLR/gamedata/config/misc/`.

| Файл | Прямые пользователи (`[logic] trade = …`) | `need_restore_money` |
|---|---|---|
| `trade_barman.ltx` | `levels/bar/bar_barman.ltx` | да |
| `trade_dolg.ltx` | `levels/bar/bar_duty_trader.ltx` | да |
| `trade_duty_medic.ltx` | `levels/bar/bar_duty_medic.ltx` | да |
| `trade_ecolog.ltx` | `levels/yantar/yan_scientist_professor.ltx` | нет |
| `trade_freedom.ltx` | `levels/deadcity/cit_freedom_trader.ltx` | нет |
| `trade_generic.ltx` | по умолчанию **для всех сталкеров** без `trade = …` | нет |
| `trade_trader.ltx` | `levels/escape/esc_toad.ltx`, `levels/military/mil_toad.ltx` | да |
| `trade_empty.ltx` | нигде; нет `[trader]` → непригоден | — |

Сидорович (`escape_trader_0000`) и военный торговец (`lvl9_military_m_trader`)
в текущем OLR, судя по конфигам, получают пресет через спавн/логику, а не
через `trade =` в `levels/*.ltx`; проверяйте `all.spawn`, если нужно точно
знать их пресет.

## 2. Структура файла

### 2.1. Секция `[trader]`

```ini
[trader]
buy_condition  = {+info} section_a, section_else
sell_condition = {+info} section_b, section_else
buy_supplies   = {+info} supplies_a, supplies_else
need_restore_money = true
```

| Ключ | Обяз. | Смысл |
|---|---|---|
| `buy_condition` | да | condlist секций, по которым NPC **покупает у игрока** |
| `sell_condition` | да | condlist секций, по которым NPC **продаёт игроку** |
| `buy_supplies` | нет | condlist секций рестока; если нет — торговец не получает товар |
| `need_restore_money` | нет | при рестоке перезаписать деньги случайным min..max |

`show_condition` в `[trader]` **не читается** `trade_manager`; это отдельный
метод C++, который в OLR не вызывается.

### 2.2. Секции предметов

```ini
[trader_generic_buy]
af_mercury_ball        = 0.5, 0.4
ammo_9x18_fmj          = 0.3, 0.1
af_magnet_drop_q1      ;NO TRADE
wpn_knife_m1           ;NO TRADE
```

* Ключ — **точное имя предметной секции** (`cNameSect()`), без шаблонов.
* `= friend, enemy` — включить с факторами.
* Пустое значение / отсутствие `=` — **NO TRADE** (disable).
* Отсутствие строки — **включено с defaults** (обычно 1/1).
* Комментарии после `;` и `//` не считаются частью значения.

### 2.3. Секции поставок

```ini
[supplies_start]
ammo_9x18_fmj   = 3, 0.7
wpn_pm          = 1, 0.5
medkit          = 1, 0.6
```

* `count` — целое ≥ 1; движок читает `atoi()`, дробная часть усекается.
* `probability` — 0..1; на каждую из `count` попыток `randF() > p` → пропуск.
* Ожидаемое количество = `count * p`.
* `P(≥1) = 1 − (1−p)^count`.
* Движок **не** суммирует поставки: каждый ресток заменяет инвентарь.

## 3. Роли и направления

| Роль | Кто действует | Что означает `friend/enemy` |
|---|---|---|
| `buy_condition` | NPC покупает у актора | сколько NPC **платит** (доля от cost). Друг обычно получает больше |
| `sell_condition` | NPC продаёт актору | во сколько раз NPC **наценивает** cost. Друг обычно платит меньше |
| `buy_supplies` | ресток | count, probability |

Порядок чисел в файле — **friend, enemy**. Это подтверждается
`CTradeParameters::process`, который создаёт
`CTradeFactors(atof(item0), atof(item1))`, и конструктором
`CTradeFactors(friend_factor, enemy_factor)`.

## 4. Текущие пресеты: секции

> В таблицах ниже — количество **эффективных ключей** после схлопывания
> дубликатов `CInifile` (последняя строка побеждает), а не число строк файла.

### 4.1. `trade_trader.ltx` (Сидорович/военный)

| Секция | Роль | Строк |
|---|---|---:|
| `trader_generic_buy` | buy | 200 |
| `trader_after_agroprom_buy` | buy | 200 |
| `trader_after_destroyedsin_buy` | buy | 200 |
| `trader_start_sell` | sell | 163 |
| `trader_after_fabric_sell` | sell | 163 |
| `trader_after_agroprom_sell` | sell | 163 |
| `trader_after_military_sell` | sell | 162 |
| `supplies_start` | supplies | 22 |
| `supplies_after_fabric` | supplies | 38 |
| `supplies_after_agroprom` | supplies | 57 |
| `supplies_after_military` | supplies | 25 |
| `supplies_after_destroyedsin` | supplies | 75 |

Условия:

```ini
buy_condition = {+bar_2_done} trader_after_destroyedsin_buy,
                {+olr_agro_1_start} trader_after_agroprom_buy,
                trader_generic_buy
sell_condition = {+kvest_bar_2_dialog_start} trader_after_military_sell,
                 {+olr_agro_1_start} trader_after_agroprom_sell,
                 {+kv_4_prisel} trader_after_fabric_sell,
                 trader_start_sell
buy_supplies = {+bar_2_done} supplies_after_destroyedsin,
               {+kvest_bar_2_dialog_start} supplies_after_military,
               {+olr_agro_1_start} supplies_after_agroprom,
               {+kv_4_prisel} supplies_after_fabric,
               supplies_start
```

### 4.2. `trade_barman.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `barman_generic_buy` | buy | 202 |
| `barman_after_brain_sell` | sell | 163 |
| `barman_after_darkvalley_sell` | sell | 163 |
| `barman_start_sell` | sell | 163 |
| `supplies_after_brain` | supplies | 70 |
| `supplies_after_darkvalley` | supplies | 62 |
| `supplies_start` | supplies | 55 |

### 4.3. `trade_dolg.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `dolg_generic_buy` | buy | 193 |
| `duty_buy_after_join` | buy | 200 |
| `dolg_start_sell` | sell | 163 |
| `dolg_after_rg6_sell` | sell | 163 |
| `duty_after_join_sell` | sell | 163 |
| `supplies_start` | supplies | 45 |
| `supplies_after_rg6` | supplies | 57 |
| `supplies_after_join` | supplies | 59 |

### 4.4. `trade_duty_medic.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `dolg_generic_buy` | buy | 192 |
| `duty_buy_after_join` | buy | 192 |
| `dolg_start_sell` | sell | 12 |
| `duty_after_join_sell` | sell | 12 |
| `supplies_start` | supplies | 6 |

### 4.5. `trade_ecolog.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `ecolog_generic_buy` | buy | 199 |
| `ecolog_start_sell` | sell | 169 |
| `ecolog_after_brain_sell` | sell | 169 |
| `supplies_start` | supplies | 29 |
| `supplies_after_brain` | supplies | 31 |

### 4.6. `trade_freedom.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `freedom_generic_buy` | buy | 200 |
| `freedom_sell_start` | sell | 163 |
| `freedom_sell_after_dolg` | sell | 163 |
| `freedom_sell_after_pavlik` | sell | 163 |
| `supplies_start` | supplies | 43 |
| `supplies_after_dolg` | supplies | 50 |
| `supplies_after_pavlik` | supplies | 54 |

### 4.7. `trade_generic.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `generic_buy` | buy | 200 |
| `generic_sell` | sell | 171 |

Поставок нет. Это пресет **всех обычных сталкеров** и основа
оффлайн-таблицы `amk_offline_alife`.

### 4.8. `trade_empty.ltx`

| Секция | Роль | Строк |
|---|---|---:|
| `empty_generic_buy` | — | 240 |
| `empty_supplies_start` | — | 237 |

Есть только `[empty_generic_buy]` и `[empty_supplies_start]`, нет `[trader]`.
`trade_manager.trade_init` на нём упадёт. Использовать нельзя без добавления
`[trader]`.

## 5. Покрытие предметов и «невидимые» строки

В каждом buy/sell-файле перечислены почти все предметы игры, включая
`;NO TRADE`. Это сделано потому, что **отсутствие строки включает предмет**
с дефолтными факторами. Если добавить новый предмет в игру и не добавить его
в `trade_*.ltx`, он автоматически станет торгуемым по 1/1 — обычно это не то,
что нужно.

Редактор умеет показывать «отсутствующие» предметы (`Показывать отсутствующие`)
и их состояние «по умолчанию». Это ключевой инструмент для аудита.

## 6. Поставки и ассортимент

`buy_supplies` → `CInventoryOwner::buy_supplies` →
`CPurchaseList::process` (`purchase_list.cpp`):

```cpp
owner.sell_useless_items();      // уничтожить всё, кроме болта и своего ПДА
for each line in section:
    THROW3(_GetItemCount(value) == 2, ...);
    count = atoi(item0);
    probability = atof(item1);
    for (i = 0; i < count; ++i) {
        if (random.randF() > probability) continue;
        Level().spawn_item(section, owner.Position(), ...);
    }
    m_deficits[section] = count*probability / max(j, 0.3);
```

* `m_deficits` считается, но `GetItemPrice` его не использует (`#if 0`).
* `sell_useless_items` уничтожает **все** предметы, кроме
  `CLSID_IITEM_BOLT` и ПДА, у которого `GetOriginalOwnerID() == owner.ID()`.
  Поэтому вещи, проданные игроком, исчезают при следующем рестоке.
* Ресток происходит при `resuply_time < game.get_game_time()`, не чаще 24 ч.
* При первом `update` после спавна `resuply_time` нет → ресток сразу.

## 7. Деньги и профили

`need_restore_money` и `min/max`:

* `min_money`, `max_money`, `infinitive` берутся из XML-профиля
  (`character_desc_*.xml`, тег `<money>`);
* при `infinitive=1` `set_money` не уменьшает сумму;
* `trade_manager` при рестоке, если `need_restore_money`, а денег меньше
  `max_money`, ставит случайное `min..max` (не добавляет, а перезаписывает).

Приблизительные диапазоны (по XML):

| Профиль/торговец | min | max |
|---|---:|---:|
| `escape_trader` | 10 000 | 25 000 |
| `bar_barman` | 5 000 | 14 000 |
| `bar_duty_medic` | 600 | 6 000 |
| `yan_scientist_professor` | 30 000 | 70 000 |
| обычный сталкер | 200–2 000 | 600–6 000 |

Точный профиль конкретного NPC смотрите в `character_desc_*.xml` или в
редакторе: «Инструменты → Денежные профили».

## 8. Ограничения и подводные камни

1. **`trade_*.ltx` не входит в `system.ltx`.** Это отдельные файлы,
   загружаемые `ini_file()` по требованию. Поэтому их секции не обязаны
   быть в основном дереве include-ов.
2. **Имена секций чувствительны к регистру?** `CInifile` приводит имена
   секций к нижнему регистру, ключи — к нижнему/без учёта регистра. В файлах
   всё в нижнем регистре; не используйте CamelCase.
3. **Пробелы после имени секции** в condlist станут частью имени
   (`section_exist("foo ")` → false).
4. **Запятая — разделитель параметров.** Десятичная запятая (`0,6`) —
   синтаксическая ошибка, а не «русский формат».
5. **`trade_generic.ltx` влияет на оффлайн.** `amk_offline_alife` читает
   `[trader] sell_condition` как **плоское имя секции**, поэтому не заменяйте
   его на condlist без правки скрипта.
6. **Ночью торговцы закрыты**, а обычные сталкеры могут быть закрыты
   скриптовым рандомом по рангу (см. doc 04).
7. **`trade_empty.ltx`** не имеет `[trader]` — не использовать.
