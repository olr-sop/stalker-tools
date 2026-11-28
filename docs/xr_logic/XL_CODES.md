# XL-коды: как читать диагностику

**Версия 1.0 — 2026-11-28.**
`XL` — это внутренний префикс правил XR Logic Lab. Он не является частью движка или игры.

## 1. Формат диагностики

```text
P1 XL009  levels/agroprom/agr_stalker_killer_quest.ltx:5
         [logic.combat_ignore_cond]
         'combat_ignore_cond' is in [logic], but cfg_get_overrides reads it
         from the active state section
```

- **P0/P1/P2** — важность:
  - `P0` — гарантированный `abort`/незапуск схемы;
  - `P1` — почти наверняка ошибка поведения;
  - `P2` — подозрительно/мёртвый код/возможная ошибка.
- **XL009** — ID правила; расшифровка ниже и в `11_validation.md`.
- **файл:строка** — место в LTX.
- **`[секция.поле]`** — где именно.
- **message** — что не так.
- **explanation** — почему это ошибка (со ссылкой на код).
- **snippet** — фрагмент строки.
- **fix_hint** — как исправить.

## 2. Группы кодов

| Диапазон | Тема |
|---|---|
| XL001–XL006 | реестр схем (`modules.script`, файлы, типы) |
| XL007–XL012 | поля секций: обязательные, дубликаты, overrides |
| XL013–XL024 | condlist и переходы |
| XL025–XL034 | жизненный цикл, события, ID, save/load |
| XL035 | недостижимые состояния |
| XL040–XL054 | форматы конкретных схем (`meet`, `wounded`, `sr_*`, `ph_*`) |
| XL055–XL059 | `danger`, типы, `cfg`, AI-пути |
| XL060+ | зарезервировано под ссылки/ресурсы |

## 3. Самые важные коды

| Код | Severity | Что значит |
|---|---|---|
| XL001 | P0 | `load_scheme` на отсутствующий файл |
| XL003 | P0 | `active` на отсутствующую секцию |
| XL004 | P0/P2 | секция не соответствует зарегистрированной схеме |
| XL007 | P1 | нет обязательного поля |
| XL009 | P1 | поле overrides лежит в `[logic]`, а читается из state-секции |
| XL010 | P2 | дубликат ключа |
| XL013 | P1 | цель перехода не существует |
| XL014 | P1 | неизвестная функция условия/эффекта |
| XL017 | P0/P1 | у активной схемы нет `set_scheme`/`add_to_binder` |
| XL018 | P1 | `on_info2` без `on_info` — поле не читается |
| XL019 | P0 | в `active` нет else-ветки |
| XL021 | P2 | переход в себя с эффектами (повтор каждый update) |
| XL035 | P2 | состояние недостижимо из `[logic]` |
| XL040 | P1 | malformed `dist|state@sound` |
| XL041 | P2 | пороги `meet`/`wounded` не по убыванию |
| XL043 | P0/P1 | `sr_teleport` без точек/с разрывом |
| XL044 | P0 | `mob_camp` без `path_look`/плохие радиусы |
| XL045 | P0 | `camper`: sniper+no_retreat |
| XL046 | P0/P1 | `ph_sound`: min_idle > max_idle |
| XL047 | P0 | `ph_force`: force/time <= 0 |
| XL048 | P1 | `ph_code` без code/on_check_code |
| XL049 | P0 | `sr_sound`: нет звука/play_at_actor+path |
| XL054 | P2 | `sr_psy_antenna` вне 0..10000 |
| XL055 | P1 | `danger`-поле не число |
| XL056 | P2 | `danger`-секция отсутствует |
| XL057 | P1 | тип поля не соответствует `cfg_get_*` |
| XL058 | P0 | `cfg`-файл отсутствует |
| XL059 | P1 | AI-путь не найден в переданном списке |
| XL060 | P2 | неизвестное значение `danger_condition.ignore_types` |

## 4. Где читать

- Полный rulebook: [11_validation.md](11_validation.md).
- Реализация: `xr_logic_lab/core/validator.py`, `core/scheme_rules.py`.
- Тесты: `xr_logic_lab/tests/`.

## 5. Как пользоваться

1. Выберите LTX в дереве.
2. Посмотрите P0/P1 — это то, что почти наверняка сломает схему.
3. Клик по диагностике переводит редактор к строке.
4. P2 — проверьте, не является ли это мёртвым кодом.
5. Если правило кажется ложным — откройте `11_validation.md` и проверьте ограничения (cfg/include/динамические секции).


---

## Обновление 1 — 2026-11-28 — новые правила

| Код | Severity | Что значит |
|---|---|---|
| XL026 | P1 | generic-событие (`on_death`, `on_use`, `on_trade` …) не поддерживается типом объекта; `enable_generic_schemes` его не читает |
| XL027 | P1 | схема ссылается на `xr_actions_id.*`/`xr_evaluators_id.*`, которого нет в соответствующем script-файле |
| XL059 | P1 | `path_*`/`point*` не найден в patrol-path storage `all.spawn` (chunk 3); допускается gulag-префикс `<smart_terrain>_<path>` |
| XL060 | P2 | неизвестное значение `danger_condition.ignore_types` |
| XL061 | P2 | `snd`/`sound_phrase`/`meet_dialog` ссылается на несуществующий звук/диалог |
| XL062 | P2 | `anim` схемы `remark` ссылается на состояние, которого нет в `state_lib.script` |

### Откуда берутся индексы

- звуки: `scripts/sound_theme.script`, `scripts/sr_sound.script`, `scripts/mob_sound.script`, `scripts/xr_reactions.script`, `config/misc/script_sound.ltx`, `config/misc/olr_sound_events.ltx`;
- анимации: `scripts/state_lib.script`, `scripts/state_mgr_animation_list.script`;
- диалоги: `config/gameplay/dialogs/*.xml`;
- пути: `gamedata/spawns/*.spawn`, chunk 3.

### Как читать XL059

Сообщение `patrol path 'med_patrol' is not in all.spawn...` означает, что имя не найдено ни точным совпадением, ни как суффикс после `<smart_terrain>_`. Если путь создаётся динамически, проверку можно отключить: `--no-paths` (CLI) или не передавать `known_paths` в API.


---

## Обновление 2 — 2026-11-29 — полный список в UI

Кнопка **XL-коды** больше не уводит в документ. Она открывает окно с полным
списком **58 кодов**: код, уровень, группа, что значит и краткое исправление.
Есть фильтр по коду/тексту и пояснение P0/P1/P2.
