"""Second batch of practical scheme notes for cards.

All statements are based on the OLR scripts; the unofficial tutorials were
used only as a reminder of which details are worth explaining.
"""

from __future__ import annotations

SLEEPER = r"""
### Сон

`path_main` обязателен и должен содержать 1 или 2 waypoint-а. Больше двух —
abort. Первая точка — место сна, вторая — направление взгляда.

`wakeable = true` — NPC спит на корточках, бормочет и может проснуться
быстрее. По умолчанию выключено. Выход из схемы — обычные `on_info`,
`on_signal`, `on_timer` в state-секции.
"""

KAMP = r"""
### Лагерь

`center_point` обязателен: это имя точки/патруля, вокруг которой менеджер
рассаживает NPC. `radius` по умолчанию 2 м (минимум 1.5), `avoid_pos` —
маска запрещённых секторов 1..8, `def_state_moving` по умолчанию walk.

`CKampManager` выбирает место, ведёт NPC к нему и удерживает; при появлении
трупа рядом NPC может сходить к нему. `meet = default_meet` часто ставят в
kamp-секции. Если центр у костра, в пути иногда добавляют
`path_walk = <center>_task`, чтобы NPC не оказался внутри огня.
"""

TEST = r"""
### Отладочная схема

`test` повторяет базовое движение по `path_walk` (и `path_look`) с `team`.
Это заглушка для проверки реестра и простых сцен, не для квестов. Путь
должен существовать в `all.spawn`; иначе NPC не сдвинется.
"""

FOLLOWER = r"""
### Компаньон

`leader` — story_id лидера или работа в гулаге (через dependent).
`distance` по умолчанию 1.5 м, при `formation_line = true` — 5 м.
`anim_walk`/`anim_run`/`anim_sprint` по умолчанию patrol/run/sprint.
`state_if_leader_in_meet` (idle) задаёт состояние, пока лидер в meet.

`stub_for_corpse` и `dont_change_job` — OLR-настройки для сцен и гулагов.
Сигналы `leader_dead` и `leader_section_changed` позволяют переключить
секцию. Это не `follower_agree`: здесь NPC постоянно следует за лидером.
"""

REST = r"""
### Отдых

`path_rest` обязателен: NPC приходит в точку и переходит в состояние отдыха
(сидит/лежит). Своих полей у схемы нет. Без `on_info`/`on_signal`/`on_timer`
NPC останется отдыхать; путь должен существовать в `all.spawn`.
"""

PATROL = r"""
### Патруль группы

`path_walk` обязателен, `path_look` опционален. `formation` принимает
`back` (по умолчанию), `line`, `around`. `commander = true` делает NPC
командиром; при его смерти менеджер выбирает нового.

`move_type` по умолчанию `patrol`; `def_state_moving1..3`,
`def_state_standing`, `animation` задают состояния. Флаг `ret` в точках
пути в текущем OLR закомментирован — не полагайтесь на него.
"""

FOLLOWER_AGREE = r"""
### Вызов помощи

Это аддитивная OLR-схема, не `active`. Включается диалогом/ПДА, хранит
флаг в `db.storage[npc].follower_agree.enabled`. NPC поворачивается к
актору, играет hello/hello_wpn, ставит метку и бежит на помощь.

Останавливается, когда добежал (5 м), увидел врага/опасность, начал
разговор или истёк `assist_timeout` (2 мин); жёсткий предел — 10 мин.
Радиус угрозы: 30 м для сталкеров, 25 м для монстров. Полей в LTX нет.
"""

AI_TRADINGS = r"""
### NPC продаёт хабар торговцу

Схема включается автоматически для сталкеров; в `active` её не пишут.
Настройки — в `config/olr_script_configs.ltx`, секция
`[olr_ai_trade_settings]`: `max_at_point` (1..3), `economy_mode`
(`abstract`/`real`).

NPC строит физическую очередь к торговцу, здоровается, показывает
анимацию, решает yes/no по стоимости хабара, совершает сделку или отказ и
прощается. Это не торговля актора с NPC.
"""

OLR_HIDEOUT = r"""
### Укрытие при выбросе

Включается автоматически после `combat_ignore` и работает только во время
выброса (`olr_blowout_phase_1/2/3`). Список укрытий берётся у
`surge_manager`; лимит NPC в зоне задаётся `max_npc`.

Монолитовцы используют `trans_0`, остальные — случайную позу из
`hold_states`. Не успевшие укрыться получают `psycho_pain`/`trans_1`.
Торговцы и зомбированные не убегают; защищённые NPC исключаются.
"""

TRADE_AGREE = r"""
### Диалог «давай торговать»

Не `active`: включается диалогом и вызывает `enable_talk()` +
`enable_trade()`. Это обходит случайное отключение торговли/разговора в
`xr_motivator` при низком ранге. Держит торговлю 30 минут (`anim_time`),
затем `disable_trade`; разговор остаётся включённым.

Снимается при бое, опасности, диалоге или финализации. Не путать с
`ai_tradings`: там NPC продаёт хабар торговцу.
"""

AI_LADDERS = r"""
### Лестницы

OLR/xStream-схема, включается автоматически для сталкеров. Регистрирует
ladder-объекты и добавляет ограничения/действия в planner. Полей в LTX нет;
на уровне должна быть ladder-геометрия. Без неё схема ничего не делает.
"""

TRADER = r"""
### Бартер NPC ↔ NPC

Автоматически включается для сталкеров. Менеджер собирает пары
«торговец–клиент», максимум 2 пары на уровне, исключая zombied, sin,
military, bandit, monolith и др. Пара подходит, здоровается, обменивается
товаром и расходится.

Случайная попытка — не чаще 180 игровых секунд, шанс 40%. Пары не
сохраняются в сейв; после загрузки evaluator сбрасывает устаревшие ключи.
Это не торговля актора и не `ai_tradings`.
"""

AI_CORPSE_DETECTION = r"""
### Обыск трупов

Автоматическая OLR-схема. Сканирует видимые трупы, берёт один в claim и
строит job на обыск. Труп в аномалии игнорируется; к трупу рядом с
аномалией NPC подходит с безопасной стороны.

`no_loot = true` в state-секции запрещает обыск. Приоритет: трупы важнее
предметов. Полей в LTX у самой схемы нет.
"""

AI_GATHER_ITEMS = r"""
### Подбор предметов

Автоматическая OLR-схема. Сканирует землю в радиусе `max_detect_dist`
(по умолчанию 35 м), берёт предмет в claim и строит job на подбор.
Артефакт в аномалии разрешается брать при достаточном здоровье.

`no_loot = true` в state-секции запрещает лут. Схема может унести
квестовый предмет — проверяйте сцены.
"""

MOB_REMARK = r"""
### Сцена мутанта

`anim` — основная анимация, `anim_head` — анимация головы, `snd` — звук,
`tip` — подсказка, `time` — время сцены, `dialog_cond` — condlist
доступности диалога. `no_reset` в текущем OLR закомментирован.

`mob_trader` построен на этой схеме; для торговца дополнительно задаются
`anim_global`, `sound_phrase`, `can_talk`, `tip_text`.
"""

MOB_KICKER = r"""
### Пинок

У схемы нет полей: менеджер выбирает стартовую точку, подходит к объекту,
наносит удар и возвращается. Нужен рабочий путь/точка и переход
`on_signal`/`on_info`; без выхода монстр может застрять в схеме.
"""

MOB_ELUDER = r"""
### Уклонение

`path` — путь отхода; `time_capture` и `time_release` по 10 секунд;
`min_dist` = 5 м, `max_dist` = 10 м. При сближении монстр уходит под
универсальную схему, при удалении возвращается.

`min_dist` должен быть меньше `max_dist`; путь проверяется в `all.spawn`.
В туториалах схема отмечена как нестабильная — тестируйте на конкретном
монстре.
"""

MOB_FAKE_DEATH = r"""
### Мнимая смерть

Схема без полей: при входе монстр падает, при выходе встаёт. Ждёт
`on_signal`/`on_info` из state-секции. Проверки «монстр действительно может
умереть» нет; без перехода состояние залипнет. Часто используется для
зомби в сценках.
"""

MOB_TRADER = r"""
### Торговец-мутант

`anim_global` обязателен. `can_talk` по умолчанию true, `tip_text` —
`character_use`, `anim_head`/`sound_phrase`/`on_signal` задают сцену.
Схема — визуальный торговец на базе `mob_remark`; ассортимент и логика
торговли настраиваются `script_trader`, а не полями LTX.
"""

PH_IDLE = r"""
### Пассивный объект

Схема для физического объекта без активного поведения. `tips` — подсказка,
`on_use` — condlist использования, `hit_on_bone` — реакция на удар,
`nonscript_usable` разрешает движковое использование. `update` проверяет
`on_*`, use/hit callback переключают секцию.
"""

PH_HIT = r"""
### Импульс от попадания

`bone` и `dir_path` обязательны. При попадании объект получает импульс
`impulse` (по умолчанию 1000) с силой `power` (по умолчанию 0) вдоль
направления из `dir_path`. Без кости/пути — abort.
"""

PH_IMPULSE = r"""
### Периодический импульс

`force` — фиксированная сила; иначе случайная от `force_min` (10) до
`force_max` (20). `velocity` или `velocity_x/y/z` задают направление
(по умолчанию 0.1, 0, 0.1), `bone` по умолчанию provod, `duration` 500 мс,
`interval` 300 мс.

Импульс повторяется с интервалом; `force` и `force_min/max` —
взаимоисключающие режимы.
"""

PH_CAR = r"""
### Машина

Два режима: `usable` (condlist интерактивности) или движение/стрельба.
Для движения: `path_walk`, `path_fire`, `auto_fire` (false),
`fire_time` (0), `fire_repeat`, `fire_range` (50 м), `target` (points),
`track_target`.

`on_target_vis`/`on_target_nvis` — condlist реакций на видимую/невидимую
цель. `show_tips`, `tip_use`, `tip_locked` управляют подсказками;
`invulnerable`, `headlights` (off), `on_death_info` — состояние машины.
`usable` и `path_walk` — разные режимы, не смешивайте.
"""

PH_BUTTON = r"""
### Кнопка

`anim` обязателен, `anim_blend` по умолчанию true. `on_press` — condlist
действий при нажатии, `tooltip` — текст подсказки. Reset/update
проигрывают анимацию; use/hit callback вызывают `try_switch`.
"""

PH_CODE = r"""
### Кодовый замок

Нужен `code` (число) или набор `on_check_codeN` condlist-ов. `on_code` —
действия при верном коде, `tips` — подсказка (по умолчанию st_codelock).
Use открывает окно ввода; код сравнивается в `OnNumberReceive`.
"""

PH_SOUND = r"""
### Звуковой объект

`snd` — тема из `sound_theme.script`, `subtitles` — субтитры,
`looped` = false, `random` = true, `min_idle`/`max_idle` = 0,
`no_hit` = true. Reset/update запускают звук, hit/deactivate останавливают.

Комбинация `looped = true` + `random = true` может работать нестабильно;
для одиночного звука используют `looped = false` и переход по `sound_end`.
"""

PH_FORCE = r"""
### Толчок объекта

`force`, `time` и `point` обязательны. `force` — сила, `time` — время
приложения, `point` — путь-цель, `point_index` — индекс точки (0).
`delay` — задержка перед толчком.

Схема применяет силу к объекту; без существующего пути/точки объект
останется на месте.
"""

PH_ON_DEATH = r"""
### Разрушение объекта

Полей нет: `death_callback` выполняет `on_info`/`on_info2` из секции.
Используется только с разрушаемыми физическими объектами. Callback может
сработать несколько раз, а `disable_scheme` его не снимает — проверяйте
цель перехода.
"""

PH_OSCILLATE = r"""
### Раскачивание

`joint`, `period`, `force` обязательны; `correct_angle` по умолчанию 0.
Сила растёт линейно за `period`, затем пауза `period/2`, затем сила
применяется в обратном направлении. Подходит для ламп, проводов и
висящих объектов.
"""

FX_SOUND = r"""
### Движущийся звук

`path` — путь, `sound` — звук, `velocity` — скорость (по умолчанию 3).
Reset строит точки и запускает звук, update/next_point двигают источник.
Без `path`/`sound` — тишина; `velocity <= 0` оставляет звук на месте.
"""

HELI_MOVE = r"""
### Вертолёт

`path_move` обязателен, `path_look` опционален. `default_velocity` —
скорость по умолчанию, `engine_sound` = true, `rocket_delay` — задержка
ракет, `invulnerable`/`immortal`/`mute` — состояние.

В waypoint-ах path_move: `e` — цель, `w` — оружие (1 пулемёт, 2 ракеты),
`v` — скорость, `dv` — скорость прибытия, `die`/`flame` — эффекты.
В path_look: `e`, `w`, `t` — время взгляда. Универсальный бой вертолёта
настраивается отдельными полями `combat_*`.
"""

SR_NO_WEAPON = r"""
### Запрет оружия

Полей нет. При входе актора схема выдаёт инфопорцию `actor_zone_no_weapon`
и убирает активный слот (`activate_slot(-1)`). При выходе инфопорция
снимается. Это не блокировка стрельбы, а принудительное убирание оружия;
стрельба/логика могут дополнительно проверять инфопорцию.
"""

SR_TIP = r"""
### Подсказка

`name` обязателен. `type` по умолчанию `news`, `sender_name` — `st_tip`,
`sender` — иконка, `timeout` = 0, `showtime` = 5000 мс, `single` = false.
`cond` — condlist показа.

Текст берётся из XML по `name`; `single` показывает один раз. Схема
отправляет сообщение через `news_manager.send_tip_new`.
"""

SR_SUBTITLE = r"""
### Субтитр

`name` обязателен, `showtime` по умолчанию **5 секунд**, `from_actor` =
true, `cond` — condlist. При входе вызывается `olr.hud_tip` с текстом из
XML. Это короткая реплика в HUD, не PDA-новость.
"""

SR_IDLE = r"""
### Триггер

Полей нет. `update` только вызывает `try_switch_to_another_section`;
схема ничего не делает сама. Используется как пустой узел для `on_info`,
`on_actor_inside`, `on_timer` и эффектов. Часто переводит рестриктор в
`nil`, чтобы прекратить проверки.
"""

SR_TERRITORY = r"""
### Территория

`territory_hit` и `territory_death` — condlist-ы, срабатывающие на удар или
смерть актора внутри зоны. Схема отслеживает только актора; update
проверяет обычные `on_*`. Подходит для сцен «не убей NPC в зоне».
"""

SR_DANGER = r"""
### Зона опасности

Полей нет: схема регистрирует рестриктор в `sr_danger.territory`.
`xr_danger.check_danger_position` отбрасывает опасности, попавшие в такую
зону. Размер и форма зоны задаются в SDK; схема не наносит урон.
"""

SR_LIGHT = r"""
### Свет

`light_on` (по умолчанию false) включает или выключает фонарики NPC в зоне.
`check_light` учитывает время суток и принудительные зоны; при выходе
состояние пересчитывается. Свет должен существовать на уровне.
"""

SR_MAPSPOT = r"""
### Метка на карте

`hint` обязателен, `location` по умолчанию `crlc_small`. Когда актор
внутри, схема добавляет объекту map spot с подсказкой. Метка привязана к
рестриктору; при смене схемы/уровня её нужно снимать отдельно.
"""

SR_SOUND_ACT = r"""
### 2D-звук

Нужно задать `snd` **или** `theme`, но не оба одновременно — иначе abort.
`delay`/`delay_max` — задержка и случайный разброс, `stereo` — левый/правый
каналы. Звук играется в голове актора; по `sound_end` можно перейти в
другую секцию.
"""

SR_PSY_ANTENNA = r"""
### Пси-антенна

`eff_intensity` и `hit_intensity` обязательны; значения в LTX 0..10000,
внутри умножаются на 0.01. `postprocess` по умолчанию
`camera_postprocess\psy_antenna.ppe`, `phantom_prob` — вероятность фантома
(тоже 0.01), `mute_sound_threshold` — приглушение звука.

Зона добавляет пси-излучение и урон; фантомы спавнятся в радиусе ~30±15 м.
"""

SR_POSTPROCESS = r"""
### Постобработка

`intensity`, `intensity_speed`, `hit_intensity` обязательны.
`intensity`/`intensity_speed` умножаются на 0.01; `hit_intensity` передаётся
как есть. Зона включает эффект при входе и плавно меняет его в update;
эффект должен быть в `postprocess.ltx`.
"""

SR_AES_DEADZONE = r"""
### Мёртвая зона эффекта

`intensity`, `intensity_speed`, `hit_intensity` обязательны и обрабатываются
так же, как в `sr_postprocess` (intensity/speed ×0.01). Схема включает
постобработку мёртвой зоны при входе и снимает при выходе.
"""

SR_SLEEP = r"""
### Сон (отключён)

В текущем OLR `type`, `dream_prob` и `cond` закомментированы, а
`switch_state` не вызывается из update. Схема практически ничего не делает,
кроме обычных `on_*`-переходов. Не используйте её для новых сцен; оставлена
для совместимости.
"""

SR_CUTSCENE = r"""
### Кат-сцена

`point`, `look`, `cam_effector` обязательны. `pp_effector` по умолчанию
`camera_postprocess\blink`; к именам добавляются `.anm`/`.ppe`.

Схема мгновенно переносит актора в point, направляет взгляд в look,
отключает управление и запускает камеру. Ждёт `cutscene_finished`;
при выходе возвращает управление.
"""

SR_DEADRAD = r"""
### Радиация

Полей нет. Внутри зоны актор получает постоянный радиационный урон
(жёстко зашитый коэффициент), включается эффект `radioactive.ppe`, а хит
повторяется по таймеру. При выходе эффект снимается. Несколько зон могут
складываться.
"""

SR_DEADPSY = r"""
### Пси-зона

Полей нет. Внутри зоны актор теряет пси-здоровье, включается `noise.ppe` и
периодические подсказки. При выходе эффект снимается. Это не
`sr_psy_antenna`: здесь нет настраиваемой интенсивности и фантомов.
"""

SR_DEADSPORI = r"""
### Зона спор

Полей нет. Внутри зоны актор теряет здоровье, включается `noise.ppe` и
периодические сообщения. При выходе эффект снимается. Параметры урона
зашиты в скрипт; не путать с `sr_water`.
"""

SR_WATER = r"""
### Вода

Полей нет. Внутри зоны включается `underwater.ppe`, фактор дыхания и
замедление времени (`ph_timefactor 0.2`), здоровье постепенно падает. При
выходе эффект и timefactor восстанавливаются.
"""

SR_ZONE_DEAD = r"""
### Мёртвая зона

Полей нет. Внутри зоны отключаются миникарта и ПДА, расходуется заряд
экзоскелета и батарей предметов. Это не «убить всё»: схема не наносит
урон напрямую. При выходе миникарта/ПДА включаются снова.
"""

EXTRA_GUIDES: dict[str, dict] = {
    "sleeper": {"details": SLEEPER},
    "kamp": {"details": KAMP},
    "test": {"details": TEST},
    "follower": {"details": FOLLOWER},
    "rest": {"details": REST},
    "patrol": {"details": PATROL},
    "follower_agree": {"details": FOLLOWER_AGREE},
    "ai_tradings": {"details": AI_TRADINGS},
    "olr_hideout": {"details": OLR_HIDEOUT},
    "trade_agree": {"details": TRADE_AGREE},
    "ai_ladders": {"details": AI_LADDERS},
    "trader": {"details": TRADER},
    "ai_corpse_detection": {"details": AI_CORPSE_DETECTION},
    "ai_gather_items": {"details": AI_GATHER_ITEMS},
    "mob_remark": {"details": MOB_REMARK},
    "mob_kicker": {"details": MOB_KICKER},
    "mob_eluder": {"details": MOB_ELUDER},
    "mob_fake_death": {"details": MOB_FAKE_DEATH},
    "mob_trader": {"details": MOB_TRADER},
    "ph_idle": {"details": PH_IDLE},
    "ph_hit": {"details": PH_HIT},
    "ph_impulse": {"details": PH_IMPULSE},
    "ph_car": {"details": PH_CAR},
    "ph_button": {"details": PH_BUTTON},
    "ph_code": {"details": PH_CODE},
    "ph_sound": {"details": PH_SOUND},
    "ph_force": {"details": PH_FORCE},
    "ph_on_death": {"details": PH_ON_DEATH},
    "ph_oscillate": {"details": PH_OSCILLATE},
    "fx_sound": {"details": FX_SOUND},
    "heli_move": {"details": HELI_MOVE},
    "sr_no_weapon": {"details": SR_NO_WEAPON},
    "sr_tip": {"details": SR_TIP},
    "sr_subtitle": {"details": SR_SUBTITLE},
    "sr_idle": {"details": SR_IDLE},
    "sr_territory": {"details": SR_TERRITORY},
    "sr_danger": {"details": SR_DANGER},
    "sr_light": {"details": SR_LIGHT},
    "sr_mapspot": {"details": SR_MAPSPOT},
    "sr_sound_act": {"details": SR_SOUND_ACT},
    "sr_psy_antenna": {"details": SR_PSY_ANTENNA},
    "sr_postprocess": {"details": SR_POSTPROCESS},
    "sr_aes_deadzone": {"details": SR_AES_DEADZONE},
    "sr_sleep": {"details": SR_SLEEP},
    "sr_cutscene": {"details": SR_CUTSCENE},
    "sr_deadrad": {"details": SR_DEADRAD},
    "sr_deadpsy": {"details": SR_DEADPSY},
    "sr_deadspori": {"details": SR_DEADSPORI},
    "sr_water": {"details": SR_WATER},
    "sr_zone_dead": {"details": SR_ZONE_DEAD},
}
