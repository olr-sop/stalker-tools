"""Curated cards for generic schemes and nested helper sections.

These schemes are not always activated through ``[logic] active``: many are
attached by ``xr_logic.enable_generic_schemes`` and then read their settings
from the current state section.  ``stype_mobile`` means mutants, not "mobile".
"""

from __future__ import annotations

DANGER_DETAILS = r"""
### Где включается

`danger` — generic-схема, а не состояние. Для `stype_stalker` она включается
автоматически в `configure_schemes` и заменяет стандартный
`property_danger` на `xr_danger.evaluator_danger`. Через `active = danger`
её включать не нужно.

При переключении state вызывается `reset_danger`. В текущем OLR-скрипте он
читает `danger = <секция>` из **активной state-секции**. Если в state поля
нет, применяются значения по умолчанию, даже если `danger` был указан в
`[logic]`. Поэтому настройку лучше держать в каждой state-секции, где она
нужна.

### Секция `danger_condition`

`danger_condition` — не зарегистрированная схема, а обычная секция данных.
Имя может быть любым (`danger_ignore`, `danger_condition@scout`, ...), важно
только, чтобы на неё ссылалось поле `danger`. Секция должна находиться в том
же ini/LTX, который читает `reset_danger`.

| Поле | По умолчанию | Что делает |
|---|---:|---|
| `ignore_distance` | 150 м | общий радиус danger; ближе него опасность учитывается |
| `ignore_distance_grenade` | 15 м | радиус для гранат |
| `ignore_distance_corpse` | 10 м | радиус для трупов |
| `ignore_distance_hit` | 150 м | радиус для попаданий/атак |
| `ignore_distance_sound` | 50 м | радиус для звуков |
| `danger_inertion_time_grenade` | 20000 мс | сколько danger остаётся активным после гранаты |
| `danger_inertion_time_corpse` | 10000 мс | то же для трупа |
| `danger_inertion_time_hit` | 60000 мс | то же для попадания |
| `danger_inertion_time_sound` | 15000 мс | то же для звука |
| `danger_inertion_time_ricochet` | 30000 мс | то же для рикошета |
| `ignore_types` | пусто | список типов через запятую: `grenade`, `corpse`, `hit`, `sound` |

Все `ignore_distance*` задаются в метрах. Внутри скрипта значение один раз
возводится в квадрат, а расстояние до объекта сравнивается как квадрат
дистанции. `0` означает «не реагировать на этот тип»: нулевой радиус не
пропускает ни один объект.

`ignore_distance_hit` — именно то поле, которое читает `xr_danger.script`.
В корпусе встречается legacy-поле `ignore_distance_danger_hit`; этот скрипт
его **не читает**, поэтому такие настройки фактически игнорируются.

`danger_inertion_time_*` — время в миллисекундах. Пока с момента danger не
прошло указанное время, evaluator продолжает считать опасность активной.
Для сталкеров сообщества `zombied` инерция гранаты принудительно
устанавливается в `0`.

### Порядок проверки

1. Движок отдаёт `best_danger`.
2. Отбрасываются мёртвые объекты (кроме трупов), свой собственный danger,
   машины `m_car`, дружественные звуки без врага и опасности.
3. Применяется `ignore_types`.
4. Если активен `combat_ignore` и его condlist совпал, danger подавляется.
5. Проверяются радиус и инерция.
6. Дополнительно отбрасываются зона `sr_danger`, информационные
   ограничения ГУЛАГа, тяжелораненые и психораненые.
7. `camper` реагирует только на гранаты; остальные схемы — на все типы.

Первые несколько update-тиков после спавна evaluator возвращает `false`
(`engage_after_update = 5`), чтобы NPC не реагировал мгновенно.

### Пример

```ini
[logic]
active = walker

[walker]
danger = danger_condition

[danger_condition]
ignore_distance = 10
ignore_distance_grenade = 5
ignore_distance_corpse = 0
ignore_distance_hit = 2
ignore_distance_sound = 0
ignore_types = corpse
```

Здесь NPC замечает обычную опасность в 10 м, гранату — в 5 м, попадания —
в 2 м, а трупы и звуки игнорирует полностью.

### Частые ошибки

- `danger` указан только в `[logic]`, а state-секция его не повторяет.
- используется `ignore_distance_danger_hit` вместо `ignore_distance_hit`;
- `ignore_distance = 0` случайно отключает все danger-типы;
- `ignore_types` содержит неизвестное слово — оно молча не сработает;
- секция `danger_condition` лежит в другом файле и не видна из активного ini;
- `danger = no_meet` или другой несуществующий section — скрипт не проверяет
  имя и просто применяет defaults;
- имя `danger_condition` нигде не зарегистрировано: это helper, его не надо
  искать в списке 80 схем.
"""

MEET_DETAILS = r"""
### Как работает

`meet` — generic-схема для `stype_stalker`. Она ставит `enemy_callback`-подобный
`meet_callback` и управляет диалогом/приближением NPC к актору.
`reset_meet` вызывается при смене state и читает `meet` из **активной
state-секции** (не из `[logic]`). Особая строка `no_meet` отключает встречу,
`default_meet` использует общинные значения по умолчанию.

### Поля секции встречи

| Поле | Формат | Что значит |
|---|---|---|
| `meet_state` | `dist|state[@sound]` | состояние встречи без оружия; пороги идут от дальнего к близкому |
| `meet_state_wpn` | `dist|state[@sound]` | то же, когда NPC с оружием |
| `victim` | `dist|target` | кому NPC уступает/перед кем останавливается |
| `victim_wpn` | `dist|target` | то же с оружием |
| `use` | condlist | можно ли использовать/говорить с NPC |
| `use_wpn` | condlist | то же при оружии |
| `meet_dialog` | id/condlist | диалог, который открывается |
| `init_meet` | state | стартовое состояние встречи |
| `syndata` | `state@sound` | синхропары состояния и звука |
| `precond` | `visibility`/`usability` | предусловие встречи |
| `abuse` | bool | реагировать ли на оскорбления |
| `zone` | имя зоны | ограничить встречу зоной |
| `meet_talk_enabled` | bool | OLR-поле: разрешить разговор |

Пороговые строки в `meet_state`/`victim` задаются от дальнего порога к
ближнему; иначе выбор состояния становится непредсказуемым.

### Секция `actor_dialogs`

Это отдельная generic-схема диалогов. Она читается из `[logic]`:
`actor_dialogs = dialogs@npc`. Внутри секции используются `id` (список
диалогов) и `disable` (список отключённых диалогов), а не поля `meet`.
"""

WOUNDED_DETAILS = r"""
### Как работает

`wounded` — generic-схема для `stype_stalker`. `Cwound_manager` периодически
сравнивает HP/PSY NPC с порогами и выбирает состояние ранения, звук и
поведение. `reset_wounded` при смене state читает `wounded` из активной
state-секции; если секции нет — применяются общинные defaults.

Порог в `hp_state` — это **HP**, а не дистанция. Строки задаются с высокого
порога к низкому, формат: `порог|состояние[@звук]`. Для проверки видимости
актора используется `hp_state_see`.

| Поле | Что значит |
|---|---|
| `hp_state` | состояние и звук при обычном ранении |
| `hp_state_see` | то же, когда NPC видит актора |
| `psy_state` | состояние при психоранении |
| `hp_victim` | кому NPC уступает/на кого смотрит |
| `hp_cover` | состояние/флаг укрытия |
| `hp_fight` | может ли NPC драться раненым |
| `syndata` | синхропары состояние@звук |
| `help_dialog` | диалог помощи раненому |
| `help_start_dialog` | стартовый диалог помощи |
| `use_medkit` | использовать аптечку |
| `thanx_snd` | звук благодарности |

Для монолитовцев и зомби в скрипте есть отдельные defaults; для обычных
сталкеров по умолчанию выбирается один из `wounded_heavy*` вариантов.
"""

COMBAT_IGNORE_DETAILS = r"""
### Как работает

`combat_ignore` включается полем `[logic] combat_ignore = combat_ignore`.
`xr_combat_ignore` ставит `enemy_callback`: если condlist совпал, враг
игнорируется и память о нём отключается.

### Где задаются условия

В **активной state-секции**, а не в `[logic]`:

```ini
[logic]
active = walker
combat_ignore = combat_ignore

[walker]
combat_ignore_cond = always
combat_ignore_keep_when_attacked = true
```

`combat_ignore_cond` — condlist (`always`, `{+info}`, ...).
`combat_ignore_keep_when_attacked = true` не даёт отключить игнор после
попадания от актора.

Секция `[combat_ignore]` в LTX — это маркер/хранилище, а не место для
`combat_ignore_cond`. В текущем OLR-скрипте условия читаются из state-секции;
`combat_ignore_cond` внутри `[combat_ignore]` не используется.
"""

DEATH_DETAILS = r"""
### Как работает

`death` — generic-обработчик смерти для `stype_stalker`. Поле `on_death`
читается из `[logic]` и задаёт секцию-обработчик. При смерти
`death_callback` сохраняет `killer` и выполняет condlist `on_info`, затем
`on_info2`.

Секция `[death]` — не state и не active-схема. Внутри неё обычно только
эффекты инфопорций:

```ini
[logic]
active = walker
on_death = death

[death]
on_info = %+npc_dead%
on_info2 = %+another_counter%
```

Для мутантов используется `mob_death`, для физических объектов —
`ph_on_death`.
"""

COMBAT_DETAILS = r"""
### Как работает

`combat` — generic-проверка боя для `stype_stalker`. `on_combat` задаёт
секцию с `combat_type`; `set_combat_checker` создаёт evaluator/checker,
который переключает поведение NPC при входе в бой и выходе из него.

```ini
[logic]
active = walker
on_combat = combat@guard

[combat@guard]
combat_type = 1
```

`on_combat` можно переопределить в активной state-секции: `cfg_get_overrides`
читает это поле при каждой активации. `combat_type` — condlist, а не просто
число; для зомбированных есть отдельный default `zombied`.
"""

USE_DETAILS = r"""
### Как работает

`use` — generic-обработчик использования для `stype_stalker`. Поле
`[logic] on_use = <секция>` задаёт секцию с condlist-переходами. При
использовании NPC `use_callback` выполняет `pick_section_from_condlist` и
переключает состояние.

```ini
[logic]
active = walker
on_use = use@default

[use@default]
on_info = {+talk} meet
```

Секция `[use]` — обработчик события, а не active-схема. Для физических
объектов используются `ph_*`-схемы, для монстров `use` не включается.
"""

HIT_DETAILS = r"""
### Как работает

`hit` — generic-обработчик попадания. `on_hit` задаёт секцию с condlist;
`xr_hit` подписывает action на событие попадания и при срабатывании
переключает состояние. Схема используется и для сталкеров, и для мутантов,
и для вертолётов; для физических объектов есть `ph_on_hit`.

```ini
[logic]
active = walker
on_hit = hit@default

[hit@default]
on_info = {+angry} combat
```

Если другой скрипт перетирает hit-callback, реакция может не сработать.
Проверяйте, что `on_hit` не задан одновременно в `[logic]` и в state с
разными секциями.
"""

HELP_WOUNDED_DETAILS = r"""
### Как работает

`help_wounded` включается автоматически для сталкеров. Поле
`help_wounded_enabled` читается из **активной state-секции** при каждом
переключении; по умолчанию `true`. Оно разрешает/запрещает помогать
раненым.

```ini
[walker]
help_wounded_enabled = false
```

Своей секции-обработчика у схемы нет; это флаг поведения.
"""

ABUSE_DETAILS = r"""
### Как работает

`abuse` включается автоматически для сталкеров и создаёт `CAbuseManager`.
Менеджер накапливает «оскорбления» и позволяет другим схемам (в первую
очередь `meet`) реагировать на агрессию. Полей в LTX у самой схемы нет;
состояние меняется функциями `add_abuse`, `clear_abuse`, `disable_abuse`,
`enable_abuse`.

Секция `[abuse]` не является state-секцией. Реакция на агрессию задаётся
через `abuse` в секции встречи и через поведение диалога.
"""

ACTOR_DIALOGS_DETAILS = r"""
### Как работает

`actor_dialogs` — generic-схема диалогов для сталкеров. Включается из
`[logic]`:

```ini
[logic]
actor_dialogs = dialogs@npc

[dialogs@npc]
id = my_dialog_1,my_dialog_2
disable = my_dialog_3
```

`id` — диалоги, которые нужно включить; `disable` — отключить. Поля
читаются при старте, при смене state диалоги сбрасываются
`dialog_manager_reset`. Это не `meet`: здесь нет порогов и состояний
встречи, только наборы диалогов.
"""

HELI_HUNTER_DETAILS = r"""
### Как работает

`heli_hunter` — generic-схема преследования для сталкеров. Включается
полем `heli_hunter = <секция>`; `cfg_get_overrides` может переопределить
секцию в активном state. Секция задаёт `dist` и `actor_dist` — дистанции
обнаружения цели и актора. Схема ставит action, который ведёт NPC к цели и
проверяет `on_*`-переходы.
"""

MOB_COMBAT_DETAILS = r"""
### Мутанты

`stype_mobile` в X-Ray — это **мутанты**, а не «mobile» в смысле телефона
или UI. Все `mob_*`-схемы относятся к мутантам.

`mob_combat` включается автоматически, если в `[logic]` есть
`on_combat = <секция>`. `combat_callback` проверяет `enabled` и вызывает
`try_switch` по условиям секции. Секция — обработчик боя, не active-схема.
"""

MOB_DEATH_DETAILS = r"""
### Мутанты

`mob_death` включается автоматически для `stype_mobile` (мутантов). Поле
`on_death` задаёт секцию с `on_info`/`on_info2`; `death_callback` выполняет
её при смерти. Для сталкеров используется `death`, для физических объектов —
`ph_on_death`.
"""

MOB_TRADE_DETAILS = r"""
### Мутанты

`mob_trade` включается для мутанта-торговца (`clsid.script_trader`).
`on_trade` задаёт секцию с условиями начала/конца торговли; callback-и
торговли вызывают `try_switch`. На обычном мутанте схема завершится abort,
поэтому её не добавляют всем подряд.
"""

MOB_PANIC_DETAILS = r"""
### Мутанты

`mob_panic` включается автоматически для мутантов. Поле `panic` задаёт
порог паники; `reset_panic` возвращает значение по умолчанию при смене
состояния. Это не бой и не отдельная active-схема — только настройка
поведения мутанта.
"""

PH_ON_HIT_DETAILS = r"""
### Как работает

`ph_on_hit` — generic-обработчик попадания для физических объектов.
Включается полем `on_hit = <секция>`; `hit_callback` выполняет condlist
секции и переключает состояние. Секция — обработчик события, не active-схема.
Для сталкеров/мутантов используется `hit`, для вертолётов — тот же `hit`.
"""

GENERIC_CARDS: dict[str, dict] = {
    "danger": {
        "summary": "Оценка опасностей: гранаты, трупы, звуки, удары и рикошет. Секция danger_condition задаёт радиусы и инерцию.",
        "how": [
            "set_danger заменяет стандартный property_danger на evaluator_danger.",
            "reset_danger при смене state читает danger = <секция> из активной state-секции.",
            "ignore_distance* задаются в метрах и внутри скрипта возводятся в квадрат.",
            "Перед проверкой радиуса evaluator отбрасывает свои/мёртвые/дружественные цели, ignore_types и combat_ignore.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\ndanger = danger_condition\n\n[danger_condition]\nignore_distance = 10\nignore_distance_corpse = 0\nignore_distance_hit = 2\nignore_types = corpse",
        "notes": [
            "Generic-схема: включается автоматически для stalker, не через active.",
            "danger_condition — helper-секция, а не зарегистрированная схема.",
            "ignore_distance_hit — рабочее поле; ignore_distance_danger_hit этим скриптом не читается.",
        ],
        "details": DANGER_DETAILS,
    },
    "meet": {
        "summary": "Встреча и диалог NPC: пороги состояния, жертва, оружие, диалог и зона.",
        "how": [
            "set_meet создаёт storage; reset_meet читает meet из активной state-секции.",
            "meet_state/meet_state_wpn выбирают состояние по дистанции и наличию оружия.",
            "victim/victim_wpn задают, кому уступает NPC; use/use_wpn — condlist использования.",
            "meet_dialog и init_meet управляют диалогом и стартовым состоянием.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\nmeet = meet@baser\n\n[meet@baser]\nmeet_dialog = my_dialog\nuse = true\nuse_wpn = false",
        "notes": [
            "no_meet отключает встречу; default_meet использует defaults сообщества.",
            "meet_state и victim идут от дальнего порога к ближнему.",
            "actor_dialogs — отдельная схема с полями id/disable.",
        ],
        "details": MEET_DETAILS,
    },
    "wounded": {
        "summary": "Ранение: состояния по HP/PSY, помощь, аптечка, таймеры смерти и самолечения.",
        "how": [
            "Cwound_manager сравнивает HP/PSY с порогами hp_state/psy_state.",
            "hp_state_see используется, когда NPC видит актора.",
            "hp_victim/hp_cover/hp_fight задают поведение раненого.",
            "reset_wounded читает wounded из активной state-секции.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\nwounded = wounded@default\n\n[wounded@default]\nhp_state = 10|wounded_heavy@help_heavy\nhp_victim = 10|nil\nuse_medkit = true",
        "notes": [
            "Порог в hp_state — HP, а не дистанция.",
            "Пороги должны идти от высокого к низкому.",
            "help_dialog/help_start_dialog задают диалог помощи.",
        ],
        "details": WOUNDED_DETAILS,
    },
    "combat_ignore": {
        "summary": "Игнорирование врагов по condlist; может отключаться при ударе.",
        "how": [
            "set_combat_ignore_checker ставит enemy_callback.",
            "reset читает combat_ignore_cond и combat_ignore_keep_when_attacked из активной state-секции.",
            "hit_callback отключает игнор при атаке, если keep_when_attacked не задан.",
        ],
        "usage": "[logic]\nactive = walker\ncombat_ignore = combat_ignore\n\n[walker]\ncombat_ignore_cond = always\ncombat_ignore_keep_when_attacked = true",
        "notes": [
            "combat_ignore_cond должен быть в state-секции, не в [combat_ignore].",
            "Секция [combat_ignore] — маркер включения generic-схемы.",
        ],
        "details": COMBAT_IGNORE_DETAILS,
    },
    "death": {
        "summary": "Generic-схема смерти: on_death выбирает секцию с эффектами on_info/on_info2.",
        "how": [
            "xr_death.set_death ставит action и death_callback.",
            "reset_death читает on_death из [logic] и on_info/on_info2 из секции смерти.",
            "death_callback сохраняет killer и выполняет оба condlist.",
        ],
        "usage": "[logic]\nactive = walker\non_death = death\n\n[death]\non_info = %+npc_dead%",
        "notes": [
            "on_death — поле [logic], не active.",
            "Секция death — обработчик, не state-секция.",
            "Для мутантов используется mob_death.",
        ],
        "details": DEATH_DETAILS,
    },
    "combat": {
        "summary": "Проверка боевого состояния NPC и выбор combat-секции.",
        "how": [
            "set_combat_checker читает on_combat из [logic].",
            "cfg_get_overrides может переопределить on_combat в активной state-секции.",
            "combat_type задаёт поведение; для зомби есть default zombied.",
        ],
        "usage": "[logic]\nactive = walker\non_combat = combat@guard\n\n[combat@guard]\ncombat_type = 1",
        "notes": ["on_combat — секция, не condlist.", "combat_type — condlist."],
        "details": COMBAT_DETAILS,
    },
    "use": {
        "summary": "Generic-обработчик использования: on_use выбирает диалог/эффект.",
        "how": [
            "xr_use.set_use_checker читает on_use из [logic].",
            "use_callback выполняет condlist секции.",
            "Для item используются ph_* схемы.",
        ],
        "usage": "[logic]\nactive = walker\non_use = use@default\n\n[use@default]\non_info = {+talk} meet",
        "notes": ["on_use — секция, не active.", "Не работает на мутантах и предметах."],
        "details": USE_DETAILS,
    },
    "hit": {
        "summary": "Generic-обработчик попадания: on_hit выбирает реакцию.",
        "how": [
            "xr_hit.set_hit_checker читает on_hit.",
            "hit_callback выполняет condlist и переключает состояние.",
            "Схема используется для сталкеров, мутантов и вертолётов.",
        ],
        "usage": "[logic]\nactive = walker\non_hit = hit@default\n\n[hit@default]\non_info = {+angry} combat",
        "notes": ["on_hit — секция, не active.", "Для item используется ph_on_hit."],
        "details": HIT_DETAILS,
    },
    "help_wounded": {
        "summary": "Разрешает или запрещает NPC помогать раненым.",
        "how": [
            "xr_help_wounded.set_help_wounded включается автоматически.",
            "reset_help_wounded читает help_wounded_enabled из активной state-секции.",
            "По умолчанию флаг включён.",
        ],
        "usage": "[walker]\nhelp_wounded_enabled = false",
        "notes": ["Это флаг поведения, а не active-схема."],
        "details": HELP_WOUNDED_DETAILS,
    },
    "abuse": {
        "summary": "Накопление агрессии/оскорблений и реакция NPC на них.",
        "how": [
            "set_abuse создаёт CAbuseManager.",
            "add_abuse/clear_abuse/disable_abuse/enable_abuse меняют состояние.",
            "meet и диалоги используют abuse для реакции.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\nmeet = meet@guard",
        "notes": ["Своих полей в LTX нет.", "Реакция задаётся через meet/abuse."],
        "details": ABUSE_DETAILS,
    },
    "actor_dialogs": {
        "summary": "Наборы включённых и отключённых диалогов актора для NPC.",
        "how": [
            "set_actor_dialogs читает id/disable из указанной секции.",
            "id включает диалоги, disable отключает.",
            "dialog_manager_reset сбрасывает наборы при смене state.",
        ],
        "usage": "[logic]\nactor_dialogs = dialogs@npc\n\n[dialogs@npc]\nid = my_dialog_1,my_dialog_2\ndisable = my_dialog_3",
        "notes": ["Это не meet: нет порогов и состояний встречи."],
        "details": ACTOR_DIALOGS_DETAILS,
    },
    "heli_hunter": {
        "summary": "Преследование цели вертолётом/NPC по дистанции.",
        "how": [
            "set_scheme читает dist/actor_dist.",
            "Action обновляет цель и ведёт NPC.",
            "on_* переключает состояние.",
        ],
        "usage": "[logic]\nactive = heli_hunter\n\n[heli_hunter]\ndist = 30\nactor_dist = 50",
        "notes": ["Generic-схема, включается полем heli_hunter."],
        "details": HELI_HUNTER_DETAILS,
    },
    "mob_combat": {
        "summary": "Бой мутанта: вход/выход по combat_callback.",
        "how": [
            "set_scheme ставит enabled=true.",
            "combat_callback проверяет enabled и вызывает try_switch.",
            "disable_scheme сбрасывает enabled.",
        ],
        "usage": "[logic]\nactive = mob_walker\n\n[mob_walker]\non_combat = mob_combat",
        "notes": ["stype_mobile — мутанты.", "Секция on_combat — обработчик, не active."],
        "details": MOB_COMBAT_DETAILS,
    },
    "mob_death": {
        "summary": "Смерть мутанта: on_death выбирает секцию с эффектами.",
        "how": [
            "death_callback вызывает try_switch.",
            "on_death задаёт секцию с on_info/on_info2.",
            "Для предметов используется ph_on_death.",
        ],
        "usage": "[logic]\nactive = mob_walker\non_death = mob_death@default\n\n[mob_death@default]\non_info = %+mob_dead%",
        "notes": ["stype_mobile — мутанты.", "Цель перехода должна существовать."],
        "details": MOB_DEATH_DETAILS,
    },
    "mob_trade": {
        "summary": "Торговля мутанта-торговца (script_trader).",
        "how": [
            "set_scheme проверяет clsid.script_trader.",
            "Ставит callback-и торговли.",
            "on_trade задаёт секцию условий.",
        ],
        "usage": "[logic]\nactive = mob_trader\n\n[mob_trader]\non_trade = mob_trader@trade",
        "notes": ["На обычном мутанте abort.", "stype_mobile — мутанты."],
        "details": MOB_TRADE_DETAILS,
    },
    "mob_panic": {
        "summary": "Порог паники мутанта.",
        "how": [
            "set_scheme читает panic.",
            "reset_panic возвращает default.",
            "add_to_binder пустой: схема только меняет порог.",
        ],
        "usage": "[logic]\nactive = mob_walker\n\n[mob_walker]\npanic = 0.3",
        "notes": ["panic — число.", "stype_mobile — мутанты."],
        "details": MOB_PANIC_DETAILS,
    },
    "ph_on_hit": {
        "summary": "Физический объект переключает секцию при попадании.",
        "how": [
            "set_scheme подписывает action на hit_callback.",
            "hit_callback выполняет condlist.",
            "disable_scheme отписывает.",
        ],
        "usage": "[logic]\nactive = ph_on_hit\n\n[ph_on_hit]\non_info = {+shot} ph_on_hit@broken",
        "notes": ["Для сталкеров/мутантов используется hit.", "Секция — обработчик события."],
        "details": PH_ON_HIT_DETAILS,
    },
}
