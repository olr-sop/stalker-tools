# 02. `trade_manager.script`: условия, таймеры, save/load

Файл: `OLR/gamedata/scripts/trade_manager.script` (217 строк).
Это единственный загрузчик `trade_*.ltx` в рантайме.

## 1. Жизненный цикл

### 1.1. `trade_init(npc, cfg)`

Вызывается из `xr_logic.configure_schemes()` для каждого сталкера и каждого
`script_trader`. Что делает:

1. Кэширует `ini_file(cfg)` в `t_ini[cfg]`.
2. Создаёт/обновляет `t_data[npc:id()]` с полями `cfg_ltx`, `config`.
3. `t.update_time = 0` — первый `update` произойдёт сразу.
4. `t.current_buy_condition = nil`, `t.current_sell_condition = nil` —
   после оффлайн→онлайн коэффициенты будут применены заново (фикс
   `b663dae33`).
5. Читает `[trader] buy_condition` и `sell_condition` (обязательные),
   `buy_supplies` (опционально), парсит их в condlist и кэширует по строке.
6. `need_restore_money` → `npc:set_money_restore(bool)`.
7. **Не применяет** секции сразу — это сделает `update`.

Если `[trader]` нет или нет `buy_condition`/`sell_condition`, `trade_init`
пишет `printf` и передаёт `nil/false` в `parse_condlist1`, что приводит к
Lua-ошибке (`string.gfind(false)`). Поэтому `trade_empty.ltx` в текущем виде
непригоден.

### 1.2. `update(npc)`

Вызывается:

* `xr_motivator.script:564` — для обычных сталкеров, каждый апдейт, но
  внутри throttle;
* `bind_monster.script:214` — для `clsid.script_trader`, каждый апдейт,
  тоже с throttle.

Throttle:

```lua
if (tt.update_time or 0) >= time_global() then return end
tt.update_time = time_global() + 30000 + npc:id()
```

То есть 30 000 мс + `npc:id()` (0–65535) ≈ **30–95 секунд реального времени**
между пересчётами. `trade_init` ставит 0, поэтому после спавна/загрузки
пересчёт происходит на первом же апдейте.

Далее:

```lua
local str = pick_section(actor, npc, tt.buy_condition)
if tt.current_buy_condition ~= str then
    npc:buy_condition(tt.config, str)
    tt.current_buy_condition = str
end

str = pick_section(actor, npc, tt.sell_condition)
if tt.current_sell_condition ~= str then
    npc:sell_condition(tt.config, str)
    tt.current_sell_condition = str
end
```

Важно:

* Секция применяется только если имя **изменилось**. Если condlist вернул
  `nil`, а `current` уже `nil` — вызова нет, остаются старые параметры
  (после спавна — defaults 1/1).
* Если `current` было именем секции, а стало `nil` — вызывается
  `npc:buy_condition(cfg, nil)`; C++ `process` делает
  `R_ASSERT2(ini_file.section_exist(section), ...)` → ошибка/вылет.
* Поэтому **всегда нужна безусловная else-клауза** в конце condlist.

### 1.3. Ресток

```lua
str = pick_section(actor, npc, tt.buy_supplies)
if (not tt.resuply_time) or tt.resuply_time < game.get_game_time() then
    npc:buy_supplies(tt.config, str)
    tt.current_buy_supplies = str
    c_time:setHMS(24, 0, 0)
    tt.resuply_time = game.get_game_time() + c_time
    -- restore money, см. doc 01
end
```

* Проверка `current_buy_supplies ~= str` **убрана** в OLR: смена
  supplies-condlist не вызывает немедленный ресток.
* Ресток не чаще **24 игровых часов**.
* Если `str == nil`, `npc:buy_supplies(cfg, nil)` → `CPurchaseList::process`
  c `r_section(nil)` → ошибка. Для `buy_supplies` else-клауза обязательна
  абсолютно.
* `c_time:setHMS(24,0,0)` — ровно 24 часа; `resuply_time` хранится как
  `CTime` и сравнивается с `game.get_game_time()`.

### 1.4. Save / load

`trade_manager.save(npc, pk)`:

```lua
pk:w_bool(true/false)          -- есть ли t_data
pk:w_stringZ(tt.cfg_ltx)
pk:w_stringZ(tt.current_buy_condition or "")
pk:w_stringZ(tt.current_sell_condition or "")
pk:w_stringZ(tt.current_buy_supplies or "")
pk:w_s32(update_time - time_global())  -- остаток мс, либо -1
pk:w_s32(resuply_time.diffSec(game.get_game_time())) -- остаток сек, либо -1
```

`load`:

* `cfg_ltx` → `ini_file`;
* `buy_condition`/`sell_condition` → сразу `npc:buy_condition/sell_condition`,
  чтобы после загрузки не было «дефолтных» цен;
* `update_time` принимается, если `s < 3600000` мс;
* `resuply_time` принимается, если `s < 86400` сек.

`bind_stalker.script:617` сохраняет для обычных NPC,
`bind_monster.script:718` — для `script_trader`.

### 1.5. Ночной запрет

`bind_monster` для `script_trader`:

```lua
if has_alife_info("olr_traders_night") then
    self.object:disable_trade()
else
    self.object:enable_trade()
end
```

`xr_motivator` для community `trader` делает то же самое. `olr.script:check_time`
выдаёт `olr_traders_day` / `olr_traders_night`; `xr_conditions.is_day()`:

```lua
return level.get_time_hours() >= 6 and level.get_time_hours() < 21
```

То есть день — 06:00–20:59, ночь — 21:00–05:59.

`disable_trade()` скрывает кнопку торговли в `UITalkWnd`; диалоги Бармена
и Сидоровича тоже проверяют `olr_traders_night`.

## 2. Синтаксис condlist

### 2.1. Общий вид

```ini
buy_condition  = {+info1 -info2} section_a, {%+info3%} section_b, section_else
sell_condition = {~50} rare_section, {=is_day} day_section, night_section
buy_supplies   = {+quest_done} late_supplies, early_supplies
```

Клауза:

```
{условия} целевая_секция %эффекты%
```

Порядок важен: **первая совпавшая клауза побеждает**, остальные не
проверяются.

### 2.2. Проверки `{...}`

| Запись | Значение |
|---|---|
| `+info` | у актора есть инфопорция `info` |
| `-info` | у актора **нет** инфопорции `info` |
| `~N` | случайное число 1..100; проходит, если `N >= rand` |
| `=func` | `xr_conditions.func(actor, npc)` истинна |
| `=func(1:2)` | то же с параметрами (разделитель — `:`, не запятая!) |
| `!func` | `xr_conditions.func(...)` ложна |
| `!func(1:2)` | инверсия с параметрами |

Все проверки в одной клаузе объединяются по **И**.

### 2.3. Эффекты `%...%`

```ini
{+quest_done} late_section %+another_info -old_info%
```

При совпадении клаузы `pick_section_from_condlist`:

* `+info` → `actor:give_info_portion(info)`;
* `-info` → `actor:disable_info_portion(info)`;
* `=func(...)`/`!func(...)` → вызов `xr_effects.func(actor, npc, params)`.

Это **побочный эффект пересчёта торговли**: инфопорции меняются не только
при диалоге, но и при каждом 30–95-секундном `trade_manager.update`, если
клауза совпала. В текущих `trade_*.ltx` блоки `%...%` не используются, но
редактор предупреждает о них.

### 2.4. Парсер `trade_manager`

`parse_condlist1()` — **не** `xr_logic.parse_condlist`. Отличия:

1. Строка режется по **каждой запятой**: `src:gfind("%s*([^,]+)")`.
   Поэтому запятая внутри параметров функции невозможна — используйте `:`.
2. Сначала извлекается первый блок `{...}` (regex `([^{]*)%{([^}]+)%}(.*)`).
3. Затем из остатка извлекается первый блок `%...%`.
4. Остаток — имя секции; ведущие пробелы срезаются, **хвостовые остаются**.
   `section_exist("foo ")` не найдёт `foo`.
5. `parse_infop` использует `xr_logic.parse_infop`, который понимает
   `+ - ~ = !` и параметры в скобках.
6. `never` — специальное имя: `pick_section_from_condlist` возвращает `nil`.
   В торговле это опасно (см. nil выше).

### 2.5. `pick_section_from_condlist`

Основной цикл (`xr_logic.script:548`):

```lua
for n, cond in pairs(condlist) do
    ...
    if infop_conditions_met then
        -- применить infop_set
        if cond.section == "never" then return nil
        else return cond.section end
    end
end
return nil
```

`pairs` по массиву обычно идёт 1..N, но формально порядок не гарантирован;
на практике все массивы создаются `t[n] = ...` и идут по порядку.

## 3. Доступные функции условий

`xr_conditions.script` — большой набор. Для торговли наиболее полезны:

| Функция | Параметры | Смысл |
|---|---|---|
| `is_day` | — | 06:00–20:59 |
| `actor_in_dolg` | — | community актора == `actor_dolg` |
| `actor_in_freedom` | — | `actor_freedom` |
| `actor_on_level` | `level_name` | `level.name()` |
| `actor_has_item` | `section` | у актора есть предмет |
| `npc_community` | `community` | community NPC |
| `npc_rank` | `rank_name` | ранг NPC |
| `npc_profile` | `profile` | профиль NPC |
| `dist_to_actor_le` / `ge` | `метры` | дистанция |
| `trade_exchanged` | — | `db.storage[npc:id()].trade.exchanged` |
| `trading` | — | `db.storage[npc:id()].trade.trading` |
| `see_actor`, `has_enemy`, `is_wounded` | — | боевые/медицинские состояния |

`trade_exchanged` и `trading` обращаются к `db.storage[npc:id()].trade`,
который создаёт только схема `mob_trade` (`mob_trade.script`). У обычного
торговца без этой схемы будет `attempt to index a nil value`. Не используйте
их без гарантии, что схема включена.

`xr_conditions` можно расширять своими функциями; редактор читает имена
функций из файла и предупреждает о несуществующих.

## 4. Ошибки и защита

### 4.1. Почему опасен `nil`

| Ситуация | Последствие |
|---|---|
| `buy_condition` не совпал, `current == nil` | вызова нет, остаются defaults 1/1 |
| `buy_condition` не совпал, `current == "old"` | `npc:buy_condition(cfg, nil)` → assert/ошибка |
| `sell_condition` аналогично | то же |
| `buy_supplies` не совпал | `npc:buy_supplies(cfg, nil)` → ошибка сразу |
| целевая секция не существует | `process` → `R_ASSERT2(section_exist)` |
| `never` | возвращает `nil`, см. выше |

### 4.2. Ошибки в значениях

`CTradeParameters::process`:

```cpp
THROW3(_GetItemCount(value) == 2, "Invalid parameters in section", section);
```

`_GetItemCount` (`xr_trims.cpp:114`) считает **запятые**:

* `0.5, 0.4` → 2 — ок;
* `1, 0,6` → 3 — исключение;
* `2\t\t0.8` → 1 — исключение;
* `0.5 0.4` → 1 — исключение.

`CPurchaseList::process` использует тот же `_GetItemCount(value) == 2` и
`atoi()` для count:

* `0.7, 0.6` → count = `atoi("0.7")` = 0 → `VERIFY3(count, ...)` в debug,
  в release 0 попыток спавна;
* `4, 0,95` → 3 параметра → исключение;
* `2   0.8` → 1 параметр → исключение.

## 5. Взаимодействие с другими системами

* `xr_motivator.script` вызывает `trade_manager.update` только когда
  `state_mgr.combat == false` и `state_mgr.alife == false`.
* `bind_monster.script` вызывает для `script_trader` независимо от боя.
* `amk_offline_alife.script:375` читает `trade_generic.ltx [trader]
  sell_condition` **как имя секции** (не condlist!) и строит `sell_table`
  из строк с непустым значением. Если заменить `sell_condition` на
  `{+info} section, ...`, оффлайн-таблица станет пустой.
* `dialogs.script::want_trade` существует, но в конфигах OLR не используется.
* `olr_pda.script` проверяет `olr_traders_night` для Бармена/Сидоровича и
  блокирует ПДА-торговлю ночью.
