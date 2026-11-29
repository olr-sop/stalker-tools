"""Practical notes for scheme cards, checked against the OLR scripts.

The unofficial SDK tutorials are useful as a writing model, but they describe
other engine versions.  These blocks only contain behaviour confirmed in the
current OLR `gamedata/scripts`, with tutorial-only claims marked as such.
"""

from __future__ import annotations

WALKER = r"""
### Пути и флаги

`path_walk` и `path_look` связываются не по именам, а по **одинаковым флагам**
в именах waypoint-ов. Например, `wp00|0` в walk и `look00|0` в look — это
одна остановка. Если у точки walk нет флага, NPC проходит её не
останавливаясь.

Флаги `path_walk`, которые разбирает OLR `move_mgr.script`:

| Флаг | Что делает |
|---|---|
| `a=state` | состояние движения (только ходячие состояния) |
| `p=0..100` | вероятность остановки в точке, по умолчанию 100 |
| `s=theme` | звуковая тема на этом участке |
| `sig=name` | сигнал после прибытия в точку |
| `t=ms` | время взгляда для соответствующей look-точки |
| `syn` | ждать остальных из `team`; требует `sig` |
| `sigtm=name` | сигнал по time-callback state manager |

`t` имеет смысл в диапазоне 1000–30000 мс; для конечной точки с одной
look-точкой время обычно бесконечно. `syn` работает только на терминальной
точке и требует `sig`.

`team` — произвольная строка; все walker-ы с одной `team` синхронизируются.
`path_look` можно не задавать, если NPC только ходит.

`path_end` из старых туториалов в текущих OLR-скриптах не найден; не
рассчитывайте на него без проверки.
"""

CAMPER = r"""
### Поведение

Кемпер стоит/двигается по путям и сам выбирает момент боя. `radius`
(по умолчанию 20 м в OLR) — дистанция, ближе которой он переходит в
универсальный комбат. `no_retreat = true` заставляет сразу атаковать, не
отходя на точку пути.

`shoot` принимает `always`, `none` или `terminal`. `attack_sound`
переопределяет звук атаки; пустое значение отключает его.

`def_state_moving`, `def_state_moving_fire`, `def_state_campering`,
`def_state_campering_fire` задают состояния движения/стрельбы/ожидания.
`def_state_standing` используется, когда кемпер стоит.

### Снайпер

`sniper` — не отдельная схема, а флаг кемпера: `sniper = true`. В этом
режиме нужны две look-точки; стрельба идёт одиночными, а сканирование
пространства — между точками.
"""

REMARK = r"""
### Сцена

`remark` проигрывает анимацию/звук и может использоваться как связка между
схемами. Основные поля: `anim` (по умолчанию wait), `snd`, `snd_anim_sync`,
`target`.

`target` принимает `actor`, `story_id`, `path,point`, `job,smart` или `nil`.
Если `target` не задан, OLR использует `nil` и разворачивает NPC силами AI.

Сигналы: `sound_end`, `anim_end`, `action_end`. При
`snd_anim_sync = true` звук синхронизируется с анимацией; `anim_reset`
управляет сбросом анимации перед сменой состояния.

Поля `no_move`/`no_rotate` из старых туториалов в OLR-схеме не являются
основным способом управления — проверяйте конкретную сцену.
"""

MOB_WALKER = r"""
### Мутант на пути

`mob_walker` — аналог walker для мутантов. `path_walk` обязателен,
`path_look` необязателен. OLR использует `move_mgr` и `mob_state_mgr`, а
`waypoint_callback` передаёт звук из флага `s=`.

`no_reset = true` сохраняет action предыдущей схемы (например, звук).
Флаги `s=`, `r`, `b=` из туториалов относятся к конкретному монстру и
версии скриптов; в текущем OLR проверяйте поддержку в `mob_walker.script` и
`mob_state_mgr.script`.
"""

MOB_CAMP = r"""
### Лагерь мутанта

`mob_camp` держит мутанта на позиции и переключает точки:

| Поле | По умолчанию | Что делает |
|---|---:|---|
| `path_look` | — | куда смотреть; обязателен |
| `path_home` | позиция спавна | точки лагеря |
| `time_change_point` | 10000 мс | время смены точки |
| `home_min_radius` | 30 м | ближе — атаковать |
| `home_max_radius` | 40 м | дальше — вернуться |
| `skip_transfer_enemy` | false | не принимать врага от другого монстра |

Индексы `path_home` и `path_look` должны совпадать. `home_min_radius`
должен быть меньше `home_max_radius`.
"""

MOB_HOME = r"""
### Дом мутанта

`mob_home` держит мутанта вокруг `path_home` (обязателен). Радиусы:
`home_min_radius` (по умолчанию 20 м) и `home_max_radius` (40 м). Радиусы
можно задать флагами `minr`/`maxr` в первой точке пути; значения из секции
имеют приоритет.

`aggressive_home` заставляет мутанта бежать к домашней точке, а не идти.
`min_radius` должен быть меньше `max_radius`, иначе abort.
"""

MOB_JUMP = r"""
### Прыжок

`mob_jump` — разовое действие, а не постоянное состояние. `offset` —
три числа `x,y,z` (обязательно), `path_jump` — путь с целевой точкой,
`ph_jump_factor` — кривизна/скорость прыжка (по умолчанию 1.8).

Схема обязана иметь `on_signal`; без него OLR завершится abort. Обычно:

```ini
[mob_jump]
path_jump = jump_path
offset = 0,0,2
on_signal = jumped| mob_walker
```
"""

SR_SOUND = r"""
### Звук в зоне

`sr_sound` собирает список звуков из `snd` и/или `type` (темы из
`sound_theme.script`). При входе актора играет случайный звук.

| Поле | Что делает |
|---|---|
| `position` | `random`, имя пути или имя объекта |
| `delay` | задержка, секунды |
| `idle` | пауза повторного входа, секунды игрового времени |
| `rnd` | вероятность проигрывания, 0..100 |
| `slide_velocity` | скорость скольжения по пути, м/с |
| `slide_sound_once` | играть звук только один раз |
| `play_at_actor` | звук всегда у актора (2D) |

Нужно задать `snd` или `type`. `play_at_actor` вместе с `position`-путём
может привести к ошибке.
"""

SR_TIMER = r"""
### Счётчик

`sr_timer` — таймер/счётчик с HUD. `type` — `inc` (по умолчанию) или `dec`.
`start_value` задаётся в миллисекундах; для `dec` обязателен, для `inc`
по умолчанию 0.

`on_value` — специальное условие: `значение|condlist`, можно несколько
порогов. `timer_id`/`string` управляют отображением. Схема поддерживает
обычные `on_info`/`on_timer` и снимает HUD при deactivate.
"""

SR_TELEPORT = r"""
### Телепорт

`sr_teleport` переносит актора при входе. `timeout` — задержка в мс
(по умолчанию 900 в OLR). Точки задаются тройками:

```ini
point1 = tp_a
look1 = tp_a_look
prob1 = 100
```

До 10 точек; `probN` — вес, а не процент. `lookN` задаёт направление
взгляда. Для визуального эффекта используется `blink.ppe`.
"""

SR_PARTICLE = r"""
### Партиклы

`name`, `path` и `mode` обязательны. `mode = 1` — путь камеры `.anm`,
`mode = 2` — обычный patrol path. `mode = 0` не является рабочим режимом.

`looped = true` зацикливает партиклы; сигнал `particle_end` при этом не
выдаётся. В waypoint-ах можно задавать `s=тема` и `d=задержка_мс`.
Выход из секции автоматически останавливает партиклы и звук.
"""

PH_GATE = r"""
### Ворота

`ph_gate` — двустворчатые ворота. `state`: `open`, `closed` или `none`.
`locking`: `none`, `stick`, `soft` или `hard`. `left_limit`/`right_limit`
задают углы створок (по умолчанию 100°), `breakable` — можно ли сломать.

Звуки и подсказки аналогичны `ph_door`:
`snd_init`, `snd_open_start`, `snd_close_start`, `snd_close_stop`,
`tip_open`, `tip_close`. `on_use` может переключать секции.
"""

PH_DOOR = r"""
### Дверь

`ph_door` управляет обычной дверью. `closed` (по умолчанию true) и `locked`
(по умолчанию false) задают состояние. `tip_open`/`tip_close` показывают
подсказки, `tip_locked` — подсказку запертой двери.

Звуки: `snd_open_start`, `snd_close_start`, `snd_close_stop`. `snd_init`
в текущем OLR-скрипте закомментирован и не читается. `on_use`,
`hit_on_bone`, `no_force`, `show_tips` управляют реакцией на использование и
удар. Схема хорошо работает в паре с `ph_door@...` секциями для разных
состояний.
"""

SCHEME_GUIDES: dict[str, dict] = {
    "walker": {"details": WALKER},
    "camper": {"details": CAMPER},
    "remark": {"details": REMARK},
    "mob_walker": {"details": MOB_WALKER},
    "mob_camp": {"details": MOB_CAMP},
    "mob_home": {"details": MOB_HOME},
    "mob_jump": {"details": MOB_JUMP},
    "sr_sound": {"details": SR_SOUND},
    "sr_timer": {"details": SR_TIMER},
    "sr_teleport": {"details": SR_TELEPORT},
    "sr_particle": {"details": SR_PARTICLE},
    "ph_gate": {"details": PH_GATE},
    "ph_door": {"details": PH_DOOR},
}
