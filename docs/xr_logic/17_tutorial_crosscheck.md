# 17. Неофициальные туториалы и сверка с OLR

**Обновлено:** 2026-11-29.

Этот файл — не «истина в последней инстанции», а рабочий список внешних
туториалов и заметки о том, что из них подтверждается текущими скриптами
OLR. Туториалы полезны как **пример подачи** и как подсказка, какие поля
искать в исходниках. Источник истины для лабы — `gamedata/scripts/*.script`
и `config/scripts/**/*.ltx`.

## 1. Как использовать эти материалы

1. Взять из туториала смысл схемы и список полей.
2. Найти реализацию в `gamedata/scripts`.
3. Проверить, reads ли текущий OLR-скрипт это поле.
4. Записать в карточку только подтверждённое; отличия — в «Важно».
5. Не переносить defaults из другой версии игры без проверки.

Шаблон описания карточки:

- **Что делает** — одно-два предложения.
- **Когда включается** — `active`, generic, helper.
- **Поля** — формат, значения, defaults.
- **Как работает** — порядок вызовов и события.
- **Пример** — минимальный рабочий LTX.
- **Важно** — ограничения, legacy-поля, отличия OLR.

## 2. Что подтверждается OLR-кодом

### 2.1. Флаги путей

В `move_mgr.script` и `utils.script` разбираются:

- `path_walk`: `a=state`, `p=percent`, `s=theme`, `sig=name`;
- `path_look`: `a=state`, `t=ms`, `sig=name`, `syn`, `sigtm=name`;
- `syn` требует `sig` и работает только на терминальной точке;
- `t` обычно 1000–30000 мс, но для конечной точки может быть бесконечным.

Туториалы также упоминают `path_end`; в текущих OLR-скриптах этот сигнал
не найден. Не добавляйте его в правила без проверки.

### 2.2. `danger` и `danger_condition`

- В OLR defaults: `ignore_distance = 150`, `ignore_distance_hit = 150`,
  `ignore_distance_grenade = 15`, `ignore_distance_corpse = 10`,
  `ignore_distance_sound = 50`.
- В туториалах для другой версии встречаются 50/50; это не defaults OLR.
- OLR читает `ignore_distance_hit`; поле `ignore_distance_danger_hit`
  не читается.
- `danger_expiration_time` и общий `danger_inertion_time` из туториалов
  в OLR-скрипте отсутствуют; есть только `danger_inertion_time_*` по типам.
- `danger` применяется через state-секцию, а не через `[logic]`.

### 2.3. `stype_mobile`

`stype_mobile` — **мутанты**, не «mobile». В туториалах их называют
монстрами; это одно и то же. Все `mob_*`-схемы относятся к мутантам.

### 2.4. Схемы, которых нет в OLR

- `sniper` — не отдельная схема, а флаг `camper`: `sniper = true`;
- `zoneguard` в реестре OLR отсутствует (есть только старые id/упоминания);
- `sr_silence`, `sr_robbery`, `ph_heavy` в реестре OLR отсутствуют;
- `sr_heavy` в реестре OLR отсутствует.

Это не значит, что механики нет в модах; это значит, что её нет в текущем
`modules.script` OLR.

### 2.5. Поля, которые читаются напрямую

`sr_sound` читает `snd` и `type` не через `utils.cfg_get_*`, а через
`ini:r_string`/`ini:line_exist`. Поэтому сканер полей теперь учитывает
прямые чтения. То же касается:

- `mob_camp.skip_transfer_enemy`;
- `mob_home.aggressive_home`;
- `mob_jump.on_signal`;
- `mob_trader.sound_phrase`/`on_signal`;
- `sr_sound.slide_velocity`.

Заодно сканер игнорирует закомментированные чтения. Например, `ph_door.snd_init`
в текущем OLR закомментирован и в поля схемы не попадает.

### 2.6. `sr_*`: примеры различий

- `sr_teleport` в OLR имеет `timeout` по умолчанию 900 мс, в туториале — 0;
- `sr_timer.start_value` обязателен только для `dec`; для `inc` может быть 0;
- `sr_psy_antenna` в OLR умножает проценты на 0.01, значения задаются
  как 0..10000 в LTX;
- `sr_particle.mode`: `1` — ANM-путь, `2` — patrol path; `mode = 0`
  в примерах не является рабочим режимом OLR.

### 2.7. `ph_*`: примеры различий

- `ph_gate.state`: `open/closed/none`;
- `ph_gate.locking`: `none/stick/soft/hard`;
- `ph_gate.left_limit`/`right_limit` по умолчанию 100°;
- `ph_gate.breakable` по умолчанию true;
- `ph_heavy` в OLR-реестре нет.

### 2.8. Мутанты

- `mob_camp`: `path_look` обязателен, `path_home` — нет; defaults
  `time_change_point = 10000`, `home_min_radius = 30`, `home_max_radius = 40`;
- `mob_home`: defaults 20/40, `minr/maxr` можно задавать флагами пути;
- `mob_jump`: `offset` — три числа, `on_signal` обязателен, иначе abort;
- `mob_walker`: `path_walk` обязателен, `path_look` опционален.

## 3. Что берём из туториалов в карточки

- структуру «что делает / как использовать / поля / важно»;
- подсказки о форматах (`dist|state@sound`, `HP|state@sound`, `sig`, `syn`);
- типичные ошибки и ограничения;
- идеи примеров.

Не берём:

- defaults других версий игры;
- поля, которых нет в текущем скрипте;
- утверждения «так работает всегда» без проверки.

## 4. Неофициальные туториалы

### 4.1. GSC / Mod Wiki: настройка логики

- [Настройка логики, часть 1](<https://sdk.stalker-game.com/ru/index.php?title=Настройка_логики>
- [Настройка логики, часть 2](<https://sdk.stalker-game.com/ru/index.php?title=Настройка_логики_%28часть_2%29>
- [Настройка логики, часть 3](<https://sdk.stalker-game.com/ru/index.php?title=Настройка_логики_%28часть_3%29>
- [Настройка логики, часть 4](<https://sdk.stalker-game.com/ru/index.php?title=Настройка_логики_%28часть_4%29>

### 4.2. xrWiki: Зов Припяти

- [Настройка логики (Зов Припяти)](<https://xray-engine.org/index.php?title=Настройка_логики_(Зов_Припяти)>
- [Система расстановки путей](<https://xray-engine.org/index.php?title=Настройка_логики_(Зов_Припяти)#.D0.A1.D0.B8.D1.81.D1.82.D0.B5.D0.BC.D0.B0_.D1.80.D0.B0.D1.81.D1.81.D1.82.D0.B0.D0.BD.D0.BE.D0.B2.D0.BA.D0.B8_.D0.BF.D1.83.D1.82.D0.B5.D0.B9>
- [Настройка логики и переключение между схемами](<https://xray-engine.org/index.php?title=Настройка_логики_и_переключение_между_схемами>
- [Настройки логики по событию](<https://xray-engine.org/index.php?title=Настройки_логики_по_событию>
- [Реакция NPC на встречу с актором](<https://xray-engine.org/index.php?title=Реакция_NPC_на_встречу_с_актором>
- [Реакция NPC на звук](<https://xray-engine.org/index.php?title=Реакция_NPC_на_звук>
- [Система отношений](<https://xray-engine.org/index.php?title=Система_отношений>
- [Точки пути (Way Points)](<https://xray-engine.org/index.php?title=Точки_пути_(Way_Points)>
- [Передача параметров в функции](<https://xray-engine.org/index.php?title=Передача_параметров_в_функции>
- [Управление персонажем](<https://xray-engine.org/index.php?title=Управление_персонажем>
- [Система сюжетной информации (инфопорции)](<https://xray-engine.org/index.php?title=Система_сюжетной_информации_(инфопорции)>
- [Принцип расстановки команд, отрядов и групп](<https://xray-engine.org/index.php?title=Принцип_расстановки_команд,_отрядов_и_групп>
- [all.spawn](<https://xray-engine.org/index.php?title=all.spawn>
- [Настройка физических объектов](<https://xray-engine.org/index.php?title=Настройка_физических_объектов>
- [Настройка логики вертолёта](<https://xray-engine.org/index.php?title=Настройка_логики_вертолёта>

### 4.3. Space restrictor

- [Категория: схемы space_restrictor](<https://xray-engine.org/index.php?title=Категория:Схемы_space_restrictor%27ов>
- [Секция sr_light](<https://xray-engine.org/index.php?title=Секция_sr_light>
- [Секция sr_no_weapon](<https://xray-engine.org/index.php?title=Секция_sr_no_weapon>
- [Секция sr_tip](<https://xray-engine.org/index.php?title=Секция_sr_tip>
- [Схема sr_cutscene](<https://xray-engine.org/index.php?title=Схема_sr_cutscene>
- [Схема sr_idle](<https://xray-engine.org/index.php?title=Схема_sr_idle>
- [Схема sr_mapspot](<https://xray-engine.org/index.php?title=Схема_sr_mapspot>
- [Схема sr_particle](<https://xray-engine.org/index.php?title=Схема_sr_particle>
- [Схема sr_psy_antenna](<https://xray-engine.org/index.php?title=Схема_sr_psy_antenna>
- [Схема sr_robbery](<https://xray-engine.org/index.php?title=Схема_sr_robbery_(ограбление_или_блокпост)>
- [Схема sr_silence](<https://xray-engine.org/index.php?title=Схема_sr_silence_(отключение_динамической_музыки)>
- [Схема sr_sleep](<https://xray-engine.org/index.php?title=Схема_sr_sleep_и_настройка_снов_(не_работает)>
- [Схема sr_sound](<https://xray-engine.org/index.php?title=Схема_sr_sound>
- [Схема sr_sound_act](<https://xray-engine.org/index.php?title=Схема_sr_sound_act>
- [Схема sr_teleport](<https://xray-engine.org/index.php?title=Схема_sr_teleport>
- [Схема sr_territory](<https://xray-engine.org/index.php?title=Схема_sr_territory>
- [Схема sr_timer](<https://xray-engine.org/index.php?title=Схема_sr_timer>

### 4.4. Физические объекты

- [Категория: схемы логики физических объектов](<https://xray-engine.org/index.php?title=Категория:Схемы_логики_физических_объектов>
- [Секция ph_force](<https://xray-engine.org/index.php?title=Секция_ph_force>
- [Секция ph_heavy](<https://xray-engine.org/index.php?title=Секция_ph_heavy>
- [Секция ph_oscillate](<https://xray-engine.org/index.php?title=Секция_ph_oscillate>
- [Схема ph_button](<https://xray-engine.org/index.php?title=Схема_ph_button>
- [Схема ph_code](<https://xray-engine.org/index.php?title=Схема_ph_code>
- [Схема ph_door](<https://xray-engine.org/index.php?title=Схема_ph_door>
- [Схема ph_gate](<https://xray-engine.org/index.php?title=Схема_ph_gate>
- [Схема ph_idle](<https://xray-engine.org/index.php?title=Схема_ph_idle>
- [Схема ph_sound](<https://xray-engine.org/index.php?title=Схема_ph_sound>

### 4.5. Мутанты

- [Категория: схемы поведения монстров](<https://xray-engine.org/index.php?title=Категория:Схемы_поведения_монстров>
- [Дополнительные настройки внутри схем поведения монстров](<https://xray-engine.org/index.php?title=Дополнительные_настройки_внутри_схем_поведения_монстров>
- [Схема mob_home](<https://xray-engine.org/index.php?title=Схема_mob_home>
- [Схема mob_jump](<https://xray-engine.org/index.php?title=Схема_mob_jump_(монстр-пружинка)>
- [Схема mob_remark](<https://xray-engine.org/index.php?title=Схема_mob_remark>
- [Схема mob_walker](<https://xray-engine.org/index.php?title=Схема_mob_walker>

### 4.6. Сталкеры

- [Категория: схемы поведения сталкеров](<https://xray-engine.org/index.php?title=Категория:Схемы_поведения_сталкеров>
- [Дополнительные настройки внутри схем поведения сталкеров](<https://xray-engine.org/index.php?title=Дополнительные_настройки_внутри_схем_поведения_сталкеров>
- [Схема camper](<https://xray-engine.org/index.php?title=Схема_camper>
- [Схема kamp](<https://xray-engine.org/index.php?title=Схема_kamp>
- [Схема patrol](<https://xray-engine.org/index.php?title=Схема_patrol>
- [Схема remark](<https://xray-engine.org/index.php?title=Схема_remark>
- [Схема sleeper](<https://xray-engine.org/index.php?title=Схема_sleeper>
- [Схема sniper](<https://xray-engine.org/index.php?title=Схема_sniper>
- [Схема walker](<https://xray-engine.org/index.php?title=Схема_walker>
- [Схема wounded](<https://xray-engine.org/index.php?title=Схема_wounded>
- [Звуковые темы](<https://xray-engine.org/index.php?title=Звуковые_темы>

## 5. Ограничения

- Туториалы писались для разных версий X-Ray/CoP и могут содержать
  нерабочие поля.
- Часть ссылок — переводы/пересказы; формулы и defaults могут отличаться.
- Для OLR истина только в скриптах и LTX; при расхождении побеждает код.
- Список будет пополняться; при добавлении сначала проверяйте поле в
  `gamedata/scripts`, затем пишите карточку.


---

## 6. Результат в карточках

После сверки все 80 карточек переписаны в том же подробном стиле:
«назначение → как работает → поля → пример → важно». Внешние туториалы
использованы как образец подачи, но defaults и поведение проверены по
текущим OLR-скриптам.
