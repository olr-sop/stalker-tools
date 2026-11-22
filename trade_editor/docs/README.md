# Торговая система OLR / X-Ray — полный ресёрч

Дата ресёрча: 2026-11-06. База: `OLR` @ `b663dae33`, движок `olr_engine` @ `107bf5b6`.

Этот каталог описывает **всю** цепочку торговли: от `trade_*.ltx` до C++-формулы
цены, от инфопорций и отношения NPC до ассортимента и денег. Материал собран
по реальному коду OLR, а не по ванильному X-Ray, поэтому в ряде мест поведение
отличается от классического ТЧ.

## Быстрый старт

1. `01_engine_trade_pipeline.md` — C++-конвейер, формула цены.
2. `02_trade_manager_and_conditions.md` — `trade_manager.script`,
   condlist, таймеры, save/load.
3. `03_trade_ltx_reference.md` — формат `trade_*.ltx`, семантика
   строк, поставки, пресеты.
4. `04_relationships_and_dynamics.md` — отношение, инфопорции,
   динамические запреты, NPC-бартер, оффлайн-экономика.
5. `05_editor_manual.md` — как пользоваться редактором.
6. `06_findings.md` — найденные баги конфигов и важные нюансы.
7. `07_source_map.md` — карта исходников и функций.

Инструмент: `stalker_tools/trade_editor/` (`main.py`, `core/`, `ui/`, `docs/`).
Главный экран — **«Витрина»**: слева то, что торговец покупает у игрока,
справа — что он предлагает игроку; цены на карточках пересчитываются от
состояния, количества и отношения.

Быстрая проверка всех пресетов без GUI:

```bat
python trade_editor\main.py --check
```

В GUI есть кнопка «Исправить 0,X…», которая безопасно правит однозначные
десятичные запятые (`1, 0,6` → `1, 0.6`) и пропущенные запятые
(`2   0.8` → `2, 0.8`).

## TL;DR — 12 фактов, которые надо знать до правки торговли

1. **`buy_condition` — это «что NPC покупает у игрока»**, а `sell_condition` —
   «что NPC продаёт игроку». Названия написаны от лица торговца, не игрока.
2. **Порядок чисел: `friend_factor, enemy_factor`**. Первое число — для друга,
   второе — для врага. Для закупки друг обычно получает больше, для продажи —
   платит меньше.
3. **Пустое значение — это `NO TRADE`.** Строка `wpn_x ;NO TRADE` (без `=`)
   добавляет секцию в `m_disabled`. Строка с двумя числами — в `m_enabled`.
4. **Отсутствие строки — не запрет.** Если предмета нет в секции, он включён
   с факторами по умолчанию из `[trade]` (`system.ltx`), обычно `1/1`.
   Поэтому «удалить строку» ≠ «запретить».
5. **Точное совпадение секции.** `cNameSect()` сравнивается с ключом целиком;
   шаблонов `wpn_*` нет.
6. **Цена считается в C++ `trade2.cpp::GetItemPrice`:**
   `floor(cost × condition_factor × action_factor × 1.0)`,
   где `condition_factor = (0.9·cond+0.1)^0.75`,
   `action_factor = enemy + (friend−enemy)·relation_factor`,
   `relation_factor = clamp((attitude+1000)/2000, 0, 1)`.
7. **`deficit_factor` в OLR отключён** (`#if 0`), хотя `CPurchaseList` его
   считает. На цену он не влияет.
8. **`attitude` — это отношение NPC к актору**, а не наоборот. Оно складывается
   из личного goodwill, goodwill группировки, отношения группировок и (в OLR
   нулевых) ранга/репутации.
9. **Ассортимент обновляется не чаще раза в 24 игровых часа.** При рестоке
   `CPurchaseList::process` сначала уничтожает **всё** содержимое инвентаря
   торговца (кроме болта и его ПДА), затем спавнит `buy_supplies`.
   Смена `buy_supplies`-condlist не меняет товар до следующего рестока.
10. **Цены обновляются без рестока:** `trade_init` ставит `update_time = 0`,
    поэтому после спавна/загрузки активные секции применяются на первом же
    апдейте; дальше throttle 30–95 секунд (30 000 мс + `npc:id()`).
11. **Ночью скриптовые торговцы закрыты.** `bind_monster` вызывает
    `disable_trade()` при `olr_traders_night`; день — 06:00–20:59
    (`xr_conditions.is_day`).
12. **`trade_generic.ltx` — это не «мусорный» файл.** Он используется всеми
    сталкерами без явного `trade = ...`, а `amk_offline_alife` читает его
    `sell_condition` как плоское имя секции для оффлайн-торговли.

## Карта файлов

| Что | Где |
|---|---|
| Пресеты торговли | `OLR/gamedata/config/misc/trade_*.ltx` |
| Выбор пресета у NPC | `OLR/gamedata/config/scripts/levels/**/*.ltx`, строка `[logic] trade = …` |
| Скриптовый менеджер | `OLR/gamedata/scripts/trade_manager.script` |
| C++-ядро | `olr_engine/xray/xrGame/trade.cpp`, `trade2.cpp`, `trade_parameters*`, `purchase_list.cpp`, `InventoryOwner.cpp` |
| UI торговли | `olr_engine/xray/xrGame/ui/UITradeWnd.cpp`, `UIBagWnd.cpp` |
| Отношения | `relation_registry*`, `game_relations.ltx` |
| NPC-бартер | `xrs_trade.script`, `olr_ai_trade.script`, `amk_offline_alife.script` |
| День/ночь | `bind_monster.script`, `xr_motivator.script`, `olr.script`, `xr_conditions.script` |
| Иконки | `shared/assets/icons_equipment.png` (обновляется из DDS/PNG через меню) |
| Локализация | `OLR/gamedata/config/text/rus/*.xml` (CP1251) |

## Найденные баги (кратко)

На момент ресёрча валидатор редактора нашёл **9 битых строк** в
`trade_dolg.ltx` / `trade_trader.ltx` / `trade_ecolog.ltx` (десятичные
запятые и пропущенные запятые) плюс **3 структурные ошибки** в
`trade_empty.ltx`. Точные числа зависят от версии gamedata — актуальный
список даёт `python trade_editor\main.py --check`. Из-за десятичных запятых
`_GetItemCount()` видит 1 или 3 параметра вместо 2, а `THROW3` прерывает
`CTradeParameters::process` / `CPurchaseList::process`.

Подробный список с номерами строк и последствиями — в
`06_findings.md`.

## Что этот ресёрч **не** покрывает

* Бинарный `all.spawn` и сейвы — редактор работает только с конфигами.
* `gamedata_unpack_patch4` — это распакованный патч, базовая gamedata для
  правок берётся из git-репозитория `OLR/gamedata`.
* Живой рантайм (Lua-консоль, отладчик) — все выводы получены из кода и
  конфигов; проверка в игре остаётся за пользователем.
