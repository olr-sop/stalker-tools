# 10. Корпус LTX: что реально используется

**Версия 1.0 — 2026-11-28.**
**Корпус:** `gamedata/config/scripts/**`, 1192 `.ltx`, Windows-1251.
**Метод:** одноразовый Python-скрипт: рекурсивный разбор секций/ключей, `[logic] active`, префикс схемы по `utils.get_scheme_by_section`, подсчёт состояний и ключей.
**Ограничения:** без `#include`, без наследования, без динамических `gulag_tasks`; см. раздел 8.

---

## 1. Общие цифры

| Метрика | Значение |
|---|---:|
| LTX-файлов | 1192 |
| Файлов с `[logic]` и непустым `active` | 1072 |
| `active` → отсутствующая секция в том же файле | 0 |
| `active = nil` | 3 |
| Уникальных схем, выбранных через `active` | 31 |
| Зарегистрированных схем в `modules.script` | 91 |
| Схем с существующим файлом | 87 |
| Схем без файла | 4 (`ph_camera`, `heli_attack`, `sr_blow_hide`; `reactions` закомментирован) |

---

## 2. Частота использования схем

| Схема | `active` | Состояний | Комментарий |
|---|---:|---:|---|
| `sr_idle` | 408 | 612 | доминирует; рестрикторы-пустышки/триггеры |
| `walker` | 179 | 306 | основная схема движения сталкеров |
| `remark` | 121 | 185 | стоячие сцены/анимации |
| `ph_idle` | 62 | 62 | физические объекты без поведения |
| `mob_walker` | 48 | 53 | движение монстров |
| `ph_door` | 47 | 144 | двери |
| `sr_psy_antenna` | 36 | 63 | пси-антенны |
| `camper` | 22 | 22 | стрелки на позиции |
| `mob_home` | 21 | 21 | дом монстра |
| `ph_button` | 21 | 42 | кнопки |
| `kamp` | 17 | 17 | лагерь |
| `ph_sound` | 15 | 27 | звуковые объекты |
| `ph_oscillate` | 13 | 13 | качающиеся объекты |
| `ph_code` | 11 | 11 | кодовые замки |
| `mob_fake_death` | 7 | 7 | фальшивая смерть |
| `ph_on_death` | 7 | 7 | реакция на смерть |
| `heli_move` | 5 | 17 | вертолёт |
| `ph_car` | 5 | 5 | машины |
| `sr_particle` | 5 | 5 | партиклы |
| `mob_remark` | 4 | 7 | анимации монстров |
| `sr_territory` | 3 | 4 | территория |
| `sr_light` | 2 | 2 | свет |
| `mob_trader` | 2 | 65 | торговец-монстр (много состояний) |
| `sr_deadrad` | 1 | 1 | радиация |
| `sr_no_weapon` | 1 | 1 | запрет оружия |
| `sr_water` | 1 | 1 | вода |
| `sr_zone_dead` | 1 | 1 | мёртвая зона |
| `mob_eluder` | 1 | 1 | уклонение |
| `sr_deadpsy` | 1 | 1 | пси-зона |
| `sr_deadspori` | 1 | 1 | споры |
| `ph_force` | 1 | 1 | сила |

Все остальные зарегистрированные схемы в этом корпусе не встречаются как `active`. Это не доказывает, что они мертвы: они могут включаться из спавна, смарт-террейнов, других LTX или быть generic-схемами.

---

## 3. Поля `[logic]`

| Поле | Встречается | Кто читает |
|---|---:|---|
| `active` | 1069 | `determine_section_to_activate` |
| `combat_ignore` | 136 | `enable_generic_schemes` |
| `danger` | 124 | `enable_generic_schemes` / `xr_danger` |
| `on_death` | 93 | `enable_generic_schemes` |
| `on_hit` | 41 | `enable_generic_schemes` |
| `combat_ignore_cond` | 21 | `cfg_get_overrides` (но только из активной секции!) |
| `combat_ignore_keep_when_attacked` | 20 | `cfg_get_overrides` |
| `trade` | 7 | `configure_schemes` |
| `meet` | 6 | `enable_generic_schemes` |
| `inv_max_weight` | 4 | `trade_manager`/инвентарь |
| `no_bind` | 3 | биндеры/спавн |
| `on_trade` | 2 | `enable_generic_schemes` (mobile) |
| `on_info` | 1 | **никто** из `xr_logic`; потенциально мёртвое поле |

### 3.1. Важное несоответствие

`combat_ignore_cond` и `combat_ignore_keep_when_attacked` в 21/20 файлах лежат в `[logic]`, но `cfg_get_overrides` читает их из **активной секции**, а не из `[logic]`. Если они действительно нужны, они не применяются. Нужно проверить конкретные файлы и либо перенести поля в активную секцию, либо изменить `cfg_get_overrides`.

Это кандидат в правило валидатора: «поле overrides в `[logic]`, но читается только из state-секции».

---

## 4. Наблюдаемые ключи по схемам

По корпусу чаще всего встречаются:

| Ключ | Схемы/контекст |
|---|---|
| `path_walk`, `path_look` | walker, camper, patrol, mob_walker |
| `on_info`, `on_info2`, ... | почти все |
| `on_signal` | remark, ph_*, sr_*, mob_* |
| `on_timer` | sr_*, ph_*, kamp |
| `danger` | walker, camper, remark |
| `meet` | walker, kamp |
| `combat_ignore_cond` | walker, camper |
| `snd`, `anim`, `anim_global`, `anim_head` | remark, mob_remark, mob_trader |
| `closed`, `locked` | ph_door, ph_gate |
| `code` | ph_code |
| `point`, `look` | sr_teleport, sr_cutscene |
| `start_value`, `on_value`, `timer_id` | sr_timer |
| `eff_intensity`, `hit_intensity` | sr_psy_antenna |

Полная матрица «схема × поле» — в `appendix/scheme_matrix.md` (декларируемые поля) и будет дополнена наблюдаемыми в следующей итерации.

---

## 5. Аномалии и интересные случаи

### 5.1. `active = nil`

Три файла:

- `dummy.ltx`;
- `levels/escape/esc_sr_start_game.ltx`;
- `levels/generators/gen_philosophical_rat.ltx`.

`nil` — легальное отключение логики. В `xr_gulag:setup_logic` `nil` запрещён (`abort("don't use section 'nil'!")`), но это только для гулага.

### 5.2. `sr_idle` — 408 активаций

Больше трети корпуса — `sr_idle`. Это рестрикторы, которые ничего не делают, пока не сработает `on_info`/`on_timer`. При валидации они дают много «пустых» состояний; не считать их ошибкой.

### 5.3. `mob_trader` — 2 активации, 65 состояний

Один торговец-монстр (`mil_toad`) содержит 65 состояний. Это самый большой конечный автомат в корпусе. Хороший тест для графа/симулятора.

### 5.4. `on_info` в `[logic]`

Один файл. `xr_logic` не читает `on_info` из `[logic]`; `enable_generic_schemes` тоже. Скорее всего, поле мёртвое или должно быть в активной секции. Нужно найти файл и проверить.

### 5.5. Нумерация `on_info`

В корпусе есть `on_info2`, `on_info3`, `on_actor_dist_ge_nvis2` и т.д. Если номер 2 есть, а 1 нет — поле не прочитается. Это нужно проверить по всем файлам.

### 5.6. `cfg` и внешние файлы

Корпус `config/scripts` — это не все LTX. Многие `[logic]` лежат в spawn custom data и ссылаются на `cfg = scripts\...`. Их не видно в этом подсчёте. Поэтому «схема не используется» может быть ложным.

---

## 6. Что это значит для энциклопедии

1. Приоритет документации: `sr_idle`, `walker`, `remark`, `ph_idle`, `mob_walker`, `ph_door`, `sr_psy_antenna`, `camper`, `mob_home`, `ph_button`, `kamp`, `ph_sound`, `ph_oscillate`, `ph_code`.
2. Второй приоритет: редкие, но сложные — `mob_trader`, `heli_move`, `ph_car`, `sr_territory`.
3. Третий приоритет: зарегистрированные, но не встречающиеся — нужны карточки «как включить» и «почему может не работать».
4. Валидатор должен уметь режим «только реально используемые» и «все зарегистрированные».

---

## 7. Команды исследования

Скрипт-инвентаризация (одноразовый, не в репозитории):

```python
# псевдокод
for path in rglob("config/scripts/**/*.ltx"):
    text = path.read_bytes().decode("cp1251")
    sections = parse_sections(text)
    logic = sections.get("logic")
    active = logic.get("active")
    scheme = re.sub(r"\d", "", active).split("@")[0]
    usage[scheme] += 1
```

Полный код будет в `xr_logic_lab/core/ltx.py` и `xr_logic_lab/core/corpus.py`.

---

## 8. Ограничения и следующие шаги

- [ ] Развернуть `#include` и наследование секций.
- [ ] Учесть `cfg` и spawn custom data.
- [ ] Проверить цели `on_*` по всем файлам.
- [ ] Проверить обязательные поля по схемам.
- [ ] Построить граф состояний для `walker`, `sr_idle`, `mob_trader`.
- [ ] Найти недостижимые состояния.
- [ ] Сравнить с `tools/scripts_audit/data/ltx_audit.json`.

---

## 9. Ссылки

- `gamedata/config/scripts/**` — корпус.
- `gamedata/scripts/modules.script` — реестр.
- `gamedata/scripts/utils.script:516-523` — `get_scheme_by_section`.
- `gamedata/scripts/xr_logic.script:209-227` — `determine_section_to_activate`.
- `gamedata/scripts/xr_logic.script:1136-1169` — `cfg_get_overrides`.
- `OLR/tools/scripts_audit/audit_ltx.py` — существующий аудит.

---

## Обновление 1 — 2026-11-28 — исправление количества схем

Таблица в разделе 1 содержит неверные значения «91 зарегистрированная схема» и «87 с существующим файлом». Точный пересчёт:

- зарегистрированных схем — **84**;
- с существующим файлом — **81**;
- без файла — **3** (`ph_camera`, `heli_attack`, `sr_blow_hide`);
- `reactions` — файл есть, регистрация закомментирована (в 84 не входит).

Остальные цифры корпуса (1192 файла, 1072 `active`, 31 используемая схема) подтверждены повторным прогоном `docs/xr_logic/tools/scan_corpus.py` и не изменились.

---

## Обновление 2 — 2026-11-28 — первый прогон валидатора

Запущен `xr_logic_lab` (первый вертикальный срез) по всему `config/scripts`:

```powershell
python -m xr_logic_lab --gamedata Q:\OLRDev\OLR\gamedata validate
```

Результат: **45 диагностик** на 1192 файла.

| Rule | Severity | Кол-во | Что значит |
|---|---|---:|---|
| XL009 | P1 | 41 | `combat_ignore_cond` / `combat_ignore_keep_when_attacked` лежат в `[logic]`, но `cfg_get_overrides` читает их из активной секции → не применяются |
| XL018 | P1 | 3 | `on_info2` без `on_info` → поле не читается |
| XL009 | P2 | 1 | `on_info` в `[logic]` → не читается `xr_logic` |

### 2.1. XL009: 41 файл

Почти все — `combat_ignore_cond` и/или `combat_ignore_keep_when_attacked` в `[logic]`. Это реальная ошибка: `cfg_get_overrides` вызывается с `section` (активная секция), а не с `logic`. Поля игнорируются.

Пример:

```ini
[logic]
active = remark
combat_ignore = combat_ignore
combat_ignore_cond = always
combat_ignore_keep_when_attacked = true
```

Должно быть в `[remark]` (или в той секции, которая активна).

### 2.2. XL018: 3 реальных бага

- `deadcity/cit_sr_psy_zone_intelligent_bog_2.ltx:10` — `[sr_psy_antenna@good_psy_helmet]` содержит только `on_info2`; переход в `nil` не сработает.
- `escape/esc_rupor.ltx:13` — `[ph_idle@wait]` только `on_info2`.
- `escape/esc_rupor.ltx:25` — `[ph_idle@wait2]` только `on_info2`.

### 2.3. Что это доказывает

Валидатор уже находит ошибки, которые не видны при чтении одного файла: несогласованность полей между `[logic]` и state-секцией, пропуски нумерации. Это хороший первый срез для интерактивного стенда.

---

## Обновление 3 — 2026-11-28 — уточнение счёта XL009

В разделе 2.1 написано «XL009: 41 файл». Это неточно.

- 41 — это **количество диагностик** (в одном файле могут быть два поля: `combat_ignore_cond` и `combat_ignore_keep_when_attacked`);
- уникальных файлов — **21**;
- 3 диагностики XL018 — в 3 файлах.

Таблица в разделе 2 считает диагностики, а не файлы.

---

## Обновление 4 — 2026-11-28 — окончательный реестр: 80 схем

После исправления парсера реестра (пропуск закомментированных `load_scheme`):

- активных схем — **80**;
- уникальных файлов — **79**;
- все 80 файлов существуют;
- 4 закомментированные регистрации: `reactions` (файл есть), `ph_camera`, `heli_attack`, `sr_blow_hide` (файлов нет).

Таблица в разделе 1 («91 зарегистрированная», «87 с файлом», «4 без файла») и `Обновление 1` («84/81/3») — исторические; правильные числа — 80/79/0 активных.

По типам: stalker 29, mobile 13, item 14, heli 1, restrictor 23.
