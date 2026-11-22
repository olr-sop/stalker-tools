# OLR Trade Editor

Интерактивный редактор `trade_*.ltx` для OLR (X-Ray). Визуальная витрина
торговли: слева — что торговец покупает у игрока, справа — что он предлагает.
Цены пересчитываются по точной формуле `trade2.cpp::GetItemPrice`.

## Запуск

Из корня `stalker_tools`:

```bat
pip install -r requirements.txt
run_trade_editor.cmd
```

Либо напрямую:

```bat
python trade_editor\main.py
```

Зависимости:

* Python 3.10+ (Tkinter входит в стандартную сборку Python для Windows);
* Pillow — для иконок и конвертации атласа:
  `requirements.txt` лежит в корне `stalker_tools`.

## Первый запуск и настройки

Инструмент **не привязан к путям разработчика**.

* При первом запуске появляется диалог «Укажите папку gamedata». Нужна папка,
  в которой есть `config/system.ltx` и `scripts`; можно выбрать и корень
  воркспейса — программа найдёт `OLR/gamedata`.
* Путь сохраняется в `stalker_tools/trade_editor/settings.json` и читается при
  следующих запусках.
* Сменить путь: **Настройки → Путь к gamedata…** (перечитывает конфиги).
* `settings.json` не хранится в git (см. `.gitignore`).

CLI:

```bat
python trade_editor\main.py --gamedata D:\Games\OLR\gamedata
python trade_editor\main.py --check --gamedata D:\Games\OLR\gamedata
```

`--check` проверяет все `trade_*.ltx` без GUI и возвращает 1, если есть ошибки.

## Иконки

Общий атлас лежит в `shared/assets/icons_equipment.png` (сетка 50×50, как в игре).

* Обновить: **Настройки → Обновить иконки…**, выбрать `icons_equipment.dds`
  или PNG — программа сконвертирует его в общий PNG.
* Исходный путь сохраняется в `settings.json` (`icon_source`).
* Если PNG нет, карточки показывают заглушки.

## Документация

Локальная копия — `stalker_tools/trade_editor/docs/`.

* **Инструменты → Открыть папку docs**
* **Справка → Документация** (открывает `docs/README.md`)

Полный ресёрч торговой системы также может лежать в общей папке `docs/trade`
воркспейса, но инструмент всегда использует свою локальную копию в
`stalker_tools/trade_editor/docs`.

## Что умеет

* **Витрина** — визуальная имитация окна торговли:
  * слева «Игрок → торговец»: зелёные карточки — торговец покупает,
    красные `NO TRADE`/`нельзя` — не покупает, жёлтые — предмет не указан
    в секции (движок включит с defaults `1/1`);
  * справа «Торговец → игрок»: цены `−X ₽` — столько заплатит игрок,
    `S` — предмет есть в поставке;
  * клик по карточке: состояние 0–100%, количество, `friend`/`enemy`,
    `NO TRADE`, правка поставки, разложение цены, сравнение всех секций.
* Верхние переключатели: пресет, buy/sell/supplies-секция, attitude
  (−1000..1000, кнопки Враг/Нейтрал/Друг), состояние по умолчанию,
  «Авто по условиям», поиск/категория.
* Кнопка **«Скрыть дерево»** (меню «Вид») разворачивает витрину на всё окно.
* Условия `buy_condition`/`sell_condition`/`buy_supplies`: condlist-симулятор
  с инфопорциями, community, днём/ночью, уровнем, рангом, функциями
  `xr_conditions`.
* Табличный редактор секций, массовые операции, копирование секций.
* Калькулятор цены с сеткой condition × attitude.
* Поставки: `count`, `probability`, ожидаемое количество, `P(≥1)`, симуляция
  рестока.
* Аудит: битые значения, отсутствующие секции, отсутствие else-клаузы,
  десятичные запятые, `can_trade=false`, `quest_item`, `cost`.
* Экспорт JSON/CSV, undo/redo.

## Горячие клавиши

| Клавиши | Действие |
|---|---|
| `Ctrl+S` | сохранить изменённые файлы |
| `Ctrl+Z` / `Ctrl+Y` | отменить / повторить |
| `F5` | перечитать конфиги |
| `Ctrl+F` | фокус в поиск текущей вкладки |

## Структура

```
stalker_tools/
  requirements.txt   — общие зависимости pip
  run_trade_editor.cmd
  shared/
    paths.py         — поиск gamedata и общие пути
    settings.py      — settings.json, валидация gamedata
    icons.py         — конвертация DDS/PNG → локальный PNG
    style.py         — общий light-стиль Tk (как в death_manager_lab)
    assets/icons_equipment.png — общий атлас иконок (сетка 50×50)
  trade_editor/
    main.py          — entry point
    trade_editor.py  — совместимый запуск (обёртка)
    settings.json    — создаётся локально, не в git
    docs/            — локальная документация
    core/
      paths.py
      trade_core.py
    ui/
      app.py
    tests/
      test_trade_core.py
```

Тесты из корня `stalker_tools`:

```bat
python -m unittest discover -s trade_editor\tests -p "test_*.py" -v
```

## Важно про `trade_*.ltx`

* Первое число — **friend_factor**, второе — **enemy_factor**.
* Пустое значение (`ключ ;NO TRADE`) — запрет.
* **Отсутствие строки — не запрет**: предмет включается с defaults `1/1`.
* Нет безусловной else-клаузы в `buy_supplies` — гарантированный `nil` и
  ошибка при рестоке.
* Дробный `count` в поставках (`0.7, 0.6`) движок читает через `atoi()` —
  получается 0; `count` должен быть целым ≥ 1.
