"""Short human descriptions for scheme cards in the UI.

The metadata (fields/events) comes from the registry; this module adds the
'what it does / how to use' layer. Curated entries cover the common schemes;
the fallback still gives a useful card for every registered scheme.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .generic_schemes import GENERIC_CARDS
from .registry import SchemeSpec
from .scheme_guides import SCHEME_GUIDES
from .scheme_guides_extra import EXTRA_GUIDES
from .scheme_tutorials_ph import PH_TUTORIALS
from .scheme_tutorials_sr import SR_TUTORIALS
from .scheme_tutorials_stalker import STALKER_TUTORIALS
from .scheme_tutorials_olr import OLR_TUTORIALS
from .scheme_tutorials_mob import MOB_TUTORIALS
from .scheme_tutorials_misc import MISC_TUTORIALS


@dataclass
class SchemeInfo:
    scheme: str
    stype: str
    file: str
    summary: str
    how: list[str] = field(default_factory=list)
    usage: str = ""
    notes: list[str] = field(default_factory=list)
    details: str = ""
    origin: str = "standard"
    origin_note: str = ""


STYPE_LABELS: dict[str, str] = {
    "stype_stalker": "сталкеры",
    "stype_mobile": "мутанты",
    "stype_item": "предметы",
    "stype_restrictor": "рестрикторы",
    "stype_heli": "вертолёты",
}


def stype_label(stype: str) -> str:
    """Human label for a scheme stype.

    ``stype_mobile`` is X-Ray's mutant type, not "mobile" as in phone/UI.
    """
    return STYPE_LABELS.get(stype, stype.removeprefix("stype_"))


FIELD_HINTS: dict[str, str] = {
    "active": "стартовая секция; обязана иметь else-ветку",
    "path_walk": "основной патрульный путь",
    "path_look": "путь/точка взгляда",
    "path_main": "путь сна/сидения (1–2 waypoint)",
    "path_home": "дом монстра",
    "path_rest": "точка отдыха",
    "center_point": "центр лагеря",
    "radius": "радиус лагеря/поведения",
    "danger": "секция danger_condition",
    "meet": "секция встречи/диалога",
    "combat_ignore": "секция игнорирования боя",
    "wounded": "секция настроек ранения",
    "on_info": "condlist перехода по infoportions/функциям",
    "on_signal": "переход по сигналу: signal|condlist",
    "on_timer": "переход по времени: ms|condlist",
    "on_game_timer": "переход по игровому времени: sec|condlist",
    "on_actor_dist_le": "дистанция <= N и видит: N|condlist",
    "on_actor_dist_ge": "дистанция > N (строго) и видит: N|condlist",
    "on_actor_dist_le_nvis": "дистанция <= N без проверки видимости",
    "on_actor_dist_ge_nvis": "дистанция > N без проверки видимости",
    "on_use": "condlist использования",
    "on_death": "секция/condlist смерти",
    "on_hit": "секция/condlist удара",
    "on_combat": "секция/condlist боя",
    "snd": "звук/тема",
    "anim": "анимация",
    "target": "цель: actor, story_id, path+wp или job",
    "tip_text": "подсказка при наведении",
    "can_talk": "разрешить диалог",
    "closed": "дверь закрыта",
    "locked": "дверь заперта",
    "code": "код замка",
    "start_value": "стартовое значение таймера",
    "on_value": "значение|condlist срабатывания",
    "eff_intensity": "интенсивность пси (0..10000)",
    "hit_intensity": "сила пси-удара (0..10000)",
    "phantom_prob": "вероятность фантома (0..10000)",
    "usable": "condlist интерактивности",
    "trade": "файл ассортимента торговли относительно config, например misc\\trade_generic.ltx; по умолчанию misc\\trade_generic.ltx",
}

# Detailed hints for every field used by the registry. Generic names are
# explained by their role; scheme-specific meaning is in the manual section.
FIELD_HINTS.update({
    "abuse": "секция/поле схемы abuse: реакция NPC на оскорбление или агрессию",
    "actor_dist": "дистанция до актора, на которой срабатывает ветка схемы",
    "anim_blend": "скорость смешивания анимации при переходе",
    "anim_global": "глобальная (верхняя) анимация NPC, например работа за столом",
    "anim_head": "анимация головы/взгляда",
    "anim_reset": "сбросить текущую анимацию перед сменой состояния",
    "anim_run": "анимация бега",
    "anim_sprint": "анимация спринта",
    "anim_walk": "анимация ходьбы",
    "animation": "имя анимации/состояния для проигрывания",
    "attack_sound": "звук атаки/выстрела",
    "auto_fire": "автоматически стрелять по цели",
    "avoid_pos": "позиция/точка, которую нужно обходить",
    "aggressive_home": "мутант бежит к point_home, а не идёт",
    "skip_transfer_enemy": "не принимать врага от другого мутанта, если он его увидел",
    "bone": "кость объекта, к которой применяется импульс/эффект",
    "breakable": "можно ли сломать объект",
    "cam_effector": "имя камерного эффектора",
    "combat_type": "тип боевого поведения (condlist)",
    "commander": "командир группы/отряда",
    "cond": "дополнительное condlist-условие срабатывания",
    "correct_angle": "компенсировать угол при колебании объекта",
    "def_state_campering": "состояние ожидания в режиме camper",
    "def_state_campering_fire": "состояние camper при стрельбе",
    "def_state_moving": "состояние движения по умолчанию",
    "def_state_moving1": "состояние движения для слота 1",
    "def_state_moving2": "состояние движения для слота 2",
    "def_state_moving3": "состояние движения для слота 3",
    "def_state_moving_fire": "состояние движения при стрельбе",
    "def_state_standing": "состояние стояния по умолчанию",
    "default_velocity": "скорость движения по умолчанию",
    "delay": "задержка перед действием, мс",
    "delay_max": "максимальная случайная задержка, мс",
    "dialog_cond": "condlist-условие доступности диалога",
    "dir_path": "путь/направление для импульса",
    "dist": "дистанция/порог расстояния",
    "distance": "дистанция сопровождения или срабатывания",
    "dont_change_job": "запретить смену работы/задания",
    "dream_prob": "вероятность сна/сновидения",
    "duration": "длительность эффекта, мс",
    "enemy_idle": "бездействовать при наличии врага",
    "engine_sound": "включить звук двигателя",
    "fire_range": "радиус/дальность стрельбы",
    "fire_repeat": "интервал повторной стрельбы",
    "fire_time": "длительность стрельбы, мс",
    "force": "сила импульса/воздействия",
    "force_max": "максимальная сила импульса",
    "force_min": "минимальная сила импульса",
    "formation": "строй/формация группы",
    "formation_line": "линия построения компаньонов",
    "from_actor": "показывать субтитр от имени актора",
    "headlights": "режим фар автомобиля (on/off/auto)",
    "help_dialog": "диалог помощи раненому",
    "help_start_dialog": "стартовый диалог помощи",
    "help_wounded_enabled": "разрешить помогать раненым",
    "hint": "текст/идентификатор подсказки",
    "hit_on_bone": "наносить удар в указанную кость",
    "home_max_radius": "максимальный радиус дома монстра",
    "home_min_radius": "минимальный радиус дома монстра",
    "hp_cover": "укрытие при ранении",
    "hp_fight": "может ли раненый драться",
    "hp_state": "порог здоровья|состояние[@звук]",
    "hp_state_see": "порог здоровья|состояние[@звук], когда видит актора",
    "hp_victim": "кому помогает/кого винит раненый",
    "idle": "бездействие/ожидание",
    "immortal": "полная неуязвимость (нельзя убить)",
    "impulse": "величина физического импульса",
    "init_meet": "стартовое состояние встречи",
    "intensity": "интенсивность эффекта (доля/проценты по схеме)",
    "intensity_speed": "скорость нарастания интенсивности",
    "interval": "интервал между импульсами, мс",
    "invulnerable": "не получает урон, но может быть убит скриптом",
    "joint": "имя физического joint/шарнира",
    "leader": "лидер, за которым следует NPC",
    "left_limit": "левый предел открытия/поворота",
    "light_on": "включить свет",
    "location": "имя локации/метки на карте",
    "locking": "тип замка: soft/hard/none",
    "look": "точка/путь взгляда",
    "looped": "зациклить эффект",
    "max_dist": "максимальная дистанция поведения",
    "max_idle": "максимальное время ожидания, мс",
    "meet_dialog": "id диалога или condlist диалогов встречи",
    "meet_state": "порог|состояние[@звук] для встречи",
    "meet_state_wpn": "то же, когда NPC с оружием",
    "min_dist": "минимальная дистанция поведения",
    "min_idle": "минимальное время ожидания, мс",
    "mode": "режим работы схемы/эффекта",
    "move_type": "тип движения (walk/run/sprint)",
    "mute": "отключить звук",
    "mute_sound_threshold": "порог, ниже которого звук отключается",
    "name": "имя ресурса/точки/секции; конкретный смысл зависит от схемы",
    "no_force": "не применять силу",
    "no_hit": "не реагировать на попадания",
    "no_reset": "не сбрасывать состояние при переактивации",
    "no_retreat": "не отступать под огнём",
    "nonscript_usable": "разрешить использование без скрипта",
    "offset": "смещение/вектор (обычно x,y,z)",
    "on_code": "condlist срабатывания на ввод кода",
    "on_death_info": "инфопорция, выдаваемая при смерти",
    "on_press": "condlist нажатия/использования",
    "on_target_nvis": "condlist при наведении на цель без видимости",
    "on_target_vis": "condlist при наведении на видимую цель",
    "panic": "порог паники монстра",
    "path": "имя AI-пути/точки в all.spawn",
    "path_fire": "путь/точка ведения огня",
    "path_jump": "путь прыжка",
    "path_move": "путь движения",
    "period": "период колебания/повтора, мс",
    "ph_jump_factor": "физический коэффициент прыжка",
    "play_at_actor": "проигрывать звук у актора (2D)",
    "point": "точка/индекс точки",
    "point_index": "индекс точки",
    "position": "позиция/точка установки",
    "postprocess": "имя эффекта постобработки",
    "power": "сила воздействия/удара",
    "pp_effector": "имя постпроцесс-эффектора",
    "precond": "предварительное условие/функция",
    "psy_state": "порог пси-здоровья|состояние",
    "random": "случайный выбор/вероятность",
    "right_limit": "правый предел открытия/поворота",
    "rnd": "случайный разброс/вероятность",
    "rocket_delay": "задержка пуска ракет, мс",
    "scantime_free": "интервал сканирования, когда NPC свободен",
    "sender": "отправитель сообщения/подсказки",
    "sender_name": "отображаемое имя отправителя",
    "shoot": "режим стрельбы (always/never/...)",
    "show_tips": "показывать подсказки",
    "showtime": "время показа, мс",
    "single": "показать только один раз",
    "slide_sound_once": "проиграть звук скольжения один раз",
    "slide_velocity": "скорость скольжения",
    "snd_anim_sync": "синхронизировать звук с анимацией",
    "snd_close_start": "звук начала закрытия",
    "snd_close_stop": "звук окончания закрытия",
    "snd_init": "звук инициализации",
    "snd_open_start": "звук начала открытия",
    "sniper": "режим снайпера (не отступать/стоять)",
    "sound": "звук/тема звука",
    "sound_idle": "звук ожидания",
    "sound_phrase": "ключ фразы в mob_sound.script",
    "state": "состояние/режим схемы",
    "state_if_leader_in_meet": "состояние, если лидер на встрече",
    "stereo": "стерео/2D-звук",
    "string": "строковое значение",
    "stub_for_corpse": "заглушка для обыска трупа",
    "subtitles": "показывать субтитры",
    "syndata": "синхропары состояние@звук",
    "synpairs": "синхропары состояние@звук",
    "team": "команда/группа NPC",
    "territory_death": "condlist смерти на территории",
    "territory_hit": "condlist попадания на территории",
    "theme": "тема/набор звуков",
    "time": "время/длительность, мс",
    "time_capture": "время удержания цели",
    "time_change_point": "интервал смены точки",
    "time_release": "время отпускания цели",
    "timeout": "таймаут, мс",
    "timer_id": "id таймера",
    "tip": "текст/идентификатор подсказки",
    "tip_close": "подсказка закрытия",
    "tip_locked": "подсказка запертого объекта",
    "tip_open": "подсказка открытия",
    "tip_use": "подсказка использования",
    "tips": "набор подсказок",
    "tips_sender": "отправитель подсказок",
    "tooltip": "всплывающая подсказка",
    "track_target": "следить за целью",
    "type": "тип/режим поведения",
    "use": "condlist использования",
    "use_medkit": "разрешить использовать аптечку",
    "use_wpn": "использовать оружие при взаимодействии",
    "velocity": "скорость/вектор скорости",
    "velocity_x": "скорость по X",
    "velocity_y": "скорость по Y",
    "velocity_z": "скорость по Z",
    "victim": "цель/жертва взаимодействия",
    "victim_wpn": "цель/жертва, когда NPC с оружием",
    "wakeable": "можно разбудить",
    "zone": "имя зоны/рестриктора",
})

FIELD_TYPE_HINTS: dict[str, str] = {
    "string": "строка; часто имя секции, пути, звука или диалога",
    "number": "число; обычно дистанция, время в мс, вероятность или индекс",
    "float": "дробное число; скорость, интенсивность, коэффициент",
    "bool": "логическое значение: true/false, 1/0, yes/no",
    "condlist": "список условий и переходов: `{+infop} target, {!infop} other`",
    "section": "имя секции LTX, которая должна существовать в этом же файле или cfg",
    "path": "имя AI-пути/точки из all.spawn",
    "enum": "одно из фиксированных строковых значений, перечисленных в описании схемы",
}

# Context-specific overrides: the same key can mean different things in
# different schemes (name, type, sound, state, ...).
SCHEME_FIELD_HINTS: dict[str, dict[str, str]] = {
    "sr_tip": {
        "name": "id текста подсказки из config/text/*; именно этот id показывается игроку",
        "type": "тип/иконка подсказки (например, обычная или важная)",
        "sender": "кто отправил подсказку (story_id/имя NPC)",
        "sender_name": "отображаемое имя отправителя",
        "timeout": "через сколько мс показать подсказку после входа",
        "showtime": "сколько мс держать подсказку на экране",
        "single": "показать только один раз за игру",
        "cond": "condlist: показывать ли подсказку",
    },
    "sr_subtitle": {
        "name": "id текста субтитра из config/text/*",
        "from_actor": "показывать субтитр как реплику актора",
        "showtime": "сколько секунд держать субтитр",
        "cond": "condlist: показывать ли субтитр",
    },
    "sr_mapspot": {
        "hint": "id текста метки/подсказки",
        "location": "имя локации/метки, к которой привязан spot",
    },
    "meet": {
        "meet_state": "порог дистанции|состояние[@звук] для мирной встречи; пороги идут от дальнего к близкому",
        "meet_state_wpn": "то же, когда NPC с оружием",
        "victim": "порог|цель, кому NPC уступает/перед кем останавливается",
        "victim_wpn": "то же, когда NPC с оружием",
        "use": "condlist: разрешено ли использовать NPC/говорить",
        "use_wpn": "condlist: разрешено ли использовать NPC с оружием",
        "syndata": "синхропары состояние@звук для встречи",
        "precond": "функция-предусловие диалога",
        "abuse": "секция/поле реакции на агрессию",
        "zone": "зона, в которой действует встреча",
        "init_meet": "стартовое состояние встречи",
        "meet_dialog": "id диалога или condlist диалогов",
    },
    "wounded": {
        "hp_state": "порог здоровья|состояние[@звук] обычного ранения",
        "hp_state_see": "порог здоровья|состояние[@звук], когда NPC видит актора",
        "psy_state": "порог пси-здоровья|состояние",
        "hp_victim": "кому помогает/кого винит раненый",
        "hp_cover": "секция укрытия раненого",
        "hp_fight": "может ли раненый драться",
        "syndata": "синхропары состояние@звук",
        "help_dialog": "диалог помощи раненому",
        "help_start_dialog": "стартовый диалог помощи",
        "use_medkit": "разрешить использовать аптечку",
    },
    "walker": {
        "path_walk": "основной патрульный путь из all.spawn",
        "path_look": "путь/точка взгляда",
        "def_state_moving1": "состояние движения для слота 1 (обычно walk)",
        "def_state_moving2": "состояние движения для слота 2 (обычно run)",
        "def_state_moving3": "состояние движения для слота 3 (обычно sprint)",
        "def_state_standing": "состояние стояния",
    },
    "remark": {
        "anim": "состояние из state_lib.script (wait, sit_ass, guard_na, …)",
        "snd": "тема звука из sound_theme.script; не путь к файлу",
        "target": "на кого смотреть: actor, story_id, path+wp или job",
        "no_move": "запретить движение",
        "no_rotate": "запретить поворот",
        "tip_text": "id текста подсказки",
    },
    "camper": {
        "path_walk": "путь позиции/camper-точки",
        "path_look": "путь/точка взгляда",
        "radius": "радиус позиции",
        "sniper": "режим снайпера: не отступать, стоять на месте",
        "no_retreat": "не отступать под огнём",
        "shoot": "режим стрельбы: always/never/…",
    },
    "ph_sound": {
        "snd": "тема звука из sound_theme.script/script_sound.ltx",
        "min_idle": "минимальная пауза между звуками",
        "max_idle": "максимальная пауза между звуками",
        "play_at_actor": "проигрывать звук у актора (2D)",
    },
    "ph_gate": {
        "state": "начальное состояние ворот: open/closed",
        "locking": "тип замка: soft/hard/none",
        "left_limit": "левый предел открытия",
        "right_limit": "правый предел открытия",
        "on_use": "condlist использования ворот",
        "snd_open_start": "звук начала открытия",
        "snd_close_start": "звук начала закрытия",
    },
    "sr_sound": {
        "snd": "список звуковых тем через запятую",
        "play_at_actor": "проигрывать звук у актора (2D)",
    },
    "sr_sound_act": {
        "snd": "имя звука/темы",
        "theme": "тема sound_theme",
        "stereo": "стерео/2D-звук",
        "delay": "задержка перед проигрыванием, мс",
        "delay_max": "максимальная случайная задержка, мс",
    },
    "mob_trader": {
        "sound_phrase": "ключ фразы из mob_sound.script",
        "trade": "ассортимент торговца-мутанта (не поле LTX; задаётся script_trader)",
    },
    "heli_move": {
        "path_move": "путь движения вертолёта",
        "path_look": "путь взгляда",
        "velocity": "скорость движения",
        "default_velocity": "скорость по умолчанию",
        "engine_sound": "включить звук двигателя",
        "rocket_delay": "задержка пуска ракет, мс",
    },
}


def field_hint(scheme: str, name: str) -> str:
    return SCHEME_FIELD_HINTS.get(scheme, {}).get(name) or FIELD_HINTS.get(name, "")

CURATED: dict[str, dict] = {
    "walker": {
        "summary": "Движение сталкера по патрульному пути с проверкой условий перехода.",
        "how": [
            "net_spawn → xr_gulag/initialize_obj → activate_by_section.",
            "set_scheme читает path_walk/path_look и создаёт move_mgr.",
            "action execute каждый тик двигает NPC и вызывает try_switch.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\npath_walk = my_walk\npath_look = my_look\non_info = {+quest_done} remark",
        "notes": ["path_walk обязателен; path_look — нет.", "Переходы — on_info/on_signal/on_timer/on_actor_dist_*."],
    },
    "remark": {
        "summary": "Стоячая сцена: поворот к цели, анимация, звук, подсказка, затем переход.",
        "how": [
            "activate_scheme сбрасывает signals и состояние.",
            "get_target разрешает target: actor, story_id, path+wp, job.",
            "update проигрывает сцену; execute проверяет on_*.",
        ],
        "usage": "[logic]\nactive = remark\n\n[remark]\nanim = wait\nsnd = my_sound\ntarget = actor\non_info = {-scene_done} walker",
        "notes": ["anim = idle запрещён.", "target может быть actor/story_id/путь."],
    },
    "sleeper": {
        "summary": "Спящий/сидящий NPC; просыпается по условию или при приближении.",
        "how": ["path_main из 1–2 waypoints.", "move_mgr идёт к точке, затем state_mgr sleep/sit.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = sleeper\n\n[sleeper]\npath_main = sleep_path\nwakeable = false\non_info = {+wake_up} walker",
        "notes": ["path_main обязателен.", "Больше 2 waypoints — abort."],
    },
    "kamp": {
        "summary": "Лагерь: NPC занимает место, ждёт, реагирует на трупы и уходит/возвращается.",
        "how": ["set_scheme добавляет NPC в CKampManager по center_point.", "evaluator/action выбирают wait/go_position/go_to_deadman.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = kamp\n\n[kamp]\ncenter_point = my_camp\nradius = 2\nmeet = default_meet\non_info = {+camp_end} walker",
        "notes": ["center_point обязателен.", "radius/avoid_pos влияют на места."],
    },
    "camper": {
        "summary": "Стрелок на позиции: сканирует, стреляет, отступает или не отступает.",
        "how": ["set_scheme читает path_walk/path_look, sniper/no_retreat, shoot.", "action_patrol сканирует и стреляет.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = camper\n\n[camper]\npath_walk = camp_walk\npath_look = camp_look\nshoot = always\non_info = {+leave} walker",
        "notes": ["sniper и no_retreat взаимоисключающие.", "path_walk/path_look обязательны."],
    },
    "patrol": {
        "summary": "Групповой патруль: командир ведёт группу, остальные держат формацию.",
        "how": ["set_scheme создаёт PatrolManager по path_walk.", "action_commander/action_patrol двигают группу.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = patrol\n\n[patrol]\npath_walk = squad_path\nformation = back\ncommander = true\non_info = {+patrol_end} kamp",
        "notes": ["path_walk обязателен.", "commander влияет на роль."],
    },
    "meet": {
        "summary": "Встреча/диалог: подход, поворот, приветствие, стартовый диалог.",
        "how": ["set_meet создаёт storage; reset_meet читает meet_state/victim/use.", "Cmeet_manager обновляет дистанцию/зону/оружие.", "use/dialog_manager управляют разговором."],
        "usage": "[logic]\nactive = walker\nmeet = meet@guard\n\n[meet@guard]\nmeet_state = 2|wait@wait\nvictim = 2|actor\nuse = true",
        "notes": ["Пороги meet_state — far→near.", "use возвращает true/false/self."],
    },
    "actor_dialogs": {
        "summary": "Список доступных/запрещённых диалогов актора для NPC.",
        "how": ["set_actor_dialogs читает id/disable из секции.", "Хранит actor_dialogs/actor_disable в db.storage.", "dialog_manager_reset сбрасывает стартовый диалог."],
        "usage": "[logic]\nactor_dialogs = dialogs@npc\n\n[dialogs@npc]\nid = my_dialog_1,my_dialog_2\ndisable = my_dialog_3",
        "notes": ["Это generic-схема, не active."],
    },
    "danger": {
        "summary": "Оценка опасностей: гранаты, трупы, звуки, удары; фильтры по дистанции/инерции.",
        "how": ["set_danger заменяет property_danger evaluator.", "reset_danger читает danger-секцию.", "ignore_distance* возводятся в квадрат."],
        "usage": "[logic]\nactive = walker\n\n[walker]\ndanger = danger_condition\n\n[danger_condition]\nignore_distance = 10\nignore_distance_corpse = 0",
        "notes": ["Generic-схема, включается всегда для stalker.", "danger-секция должна быть в том же LTX."],
    },
    "combat": {
        "summary": "Проверка боевого состояния NPC и выбор combat-секции.",
        "how": ["set_combat_checker читает on_combat из [logic].", "evaluator_check_combat/enemy в planner.", "combat_type задаёт поведение."],
        "usage": "[logic]\nactive = walker\non_combat = combat@guard\n\n[combat@guard]\ncombat_type = 1",
        "notes": ["on_combat — секция, не condlist."],
    },
    "combat_ignore": {
        "summary": "Игнорирование врагов по условию; может отключаться при ударе.",
        "how": ["set_combat_ignore_checker ставит enemy_callback.", "reset читает combat_ignore_cond/keep_when_attacked из активной секции.", "hit_callback отключает при атаке."],
        "usage": "[logic]\nactive = walker\ncombat_ignore = combat_ignore\n\n[walker]\ncombat_ignore_cond = always\ncombat_ignore_keep_when_attacked = true",
        "notes": ["Поля должны быть в активной секции, не в [logic]."],
    },
    "wounded": {
        "summary": "Ранение: состояния по HP/PSY, помощь, аптечка, таймеры смерти/самолечения.",
        "how": ["Cwound_manager обновляет hp/psy и выбирает hp_state/psy_state.", "action_wounded управляет анимацией/диалогом/аптечкой.", "pstor хранит wounded_since/self_heal_at/death_at."],
        "usage": "[logic]\nactive = walker\nwounded = wounded@default\n\n[wounded@default]\nhp_state = 10|wounded_heavy@help_heavy\nhp_victim = 10|nil\nuse_medkit = true",
        "notes": ["Пороги — far→near.", "wounded-секция должна существовать."],
    },
    "help_wounded": {
        "summary": "Помощь раненым: NPC может подойти и вылечить.",
        "how": ["set_help_wounded включается всегда для stalker.", "reset_help_wounded читает help_wounded_enabled.", "action обновляется в planner."],
        "usage": "[logic]\nactive = walker\n\n[walker]\nhelp_wounded_enabled = true",
        "notes": ["Generic-схема."],
    },
    "abuse": {
        "summary": "Накопление обиды NPC на действия актора.",
        "how": ["CAbuseManager хранит rate/abuse.", "add_abuse/clear_abuse/disable_abuse.", "Используется диалогами и ударом."],
        "usage": "[logic]\nactive = walker\n\n[walker]\nmeet = meet@guard",
        "notes": ["Generic-схема; включается всегда."],
    },
    "follower": {
        "summary": "Компаньон: следует за лидером, держит формацию, ждёт.",
        "how": ["evaluator_leader/follow выбирают wait/follow.", "action_follow рассчитывает позицию.", "set_scheme читает leader/anim_*/distance."],
        "usage": "[logic]\nactive = follower\n\n[follower]\nleader = actor\ndistance = 3",
        "notes": ["leader обязателен."],
    },
    "heli_hunter": {
        "summary": "Преследование вертолёта/NPC по дистанции.",
        "how": ["set_scheme читает dist/actor_dist.", "action обновляет цель.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = heli_hunter\n\n[heli_hunter]\ndist = 30\nactor_dist = 50",
    },
    "rest": {
        "summary": "Отдых NPC на точке.",
        "how": ["set_scheme читает path_rest.", "action ведёт к точке отдыха.", "execute проверяет on_*."],
        "usage": "[logic]\nactive = rest\n\n[rest]\npath_rest = rest_path",
    },
    "mob_walker": {
        "summary": "Движение монстра по пути, взгляд, waypoint-callback.",
        "how": ["set_scheme читает path_walk/path_look.", "move_mgr обновляет движение.", "update вызывает try_switch."],
        "usage": "[logic]\nactive = mob_walker\n\n[mob_walker]\npath_walk = monster_walk\npath_look = monster_look\non_info = {+done} mob_home",
    },
    "mob_home": {
        "summary": "Монстр возвращается домой/держит радиус.",
        "how": ["set_scheme читает path_home и радиусы.", "update возвращает домой.", "deactivate сбрасывает."],
        "usage": "[logic]\nactive = mob_home\n\n[mob_home]\npath_home = lair\nhome_min_radius = 10\nhome_max_radius = 20",
    },
    "mob_remark": {
        "summary": "Анимационная сцена монстра.",
        "how": ["set_scheme читает anim/anim_head/snd/tip/time.", "update проигрывает сцену.", "try_switch по on_*."],
        "usage": "[logic]\nactive = mob_remark\n\n[mob_remark]\nanim = wait\nsnd = monster_idle",
    },
    "mob_trader": {
        "summary": "Торговец-монстр: анимации, звуковые фразы, диалог.",
        "how": ["set_scheme читает anim_global/anim_head/sound_phrase/can_talk.", "callback-и анимаций/звука.", "update проверяет on_signal/on_info."],
        "usage": "[logic]\nactive = mob_trader@idle\n\n[mob_trader@idle]\nanim_global = idle\ncan_talk = true",
        "notes": ["anim_global обязателен."],
    },
    "mob_camp": {
        "summary": "Монстр держит точку/дом, смотрит на path_look.",
        "how": ["set_scheme требует path_look.", "update/select_state/execute_state.", "deactivate/net_destroy сбрасывают."],
        "usage": "[logic]\nactive = mob_camp\n\n[mob_camp]\npath_look = look_path\npath_home = home_path",
        "notes": ["path_look обязателен (ручная проверка)."],
    },
    "ph_door": {
        "summary": "Дверь: closed/locked, звуки, подсказки, on_use.",
        "how": ["set_scheme читает closed/locked/on_use/snd_*.", "action_door.reset_scheme применяет состояние.", "use/hit callback переключают."],
        "usage": "[logic]\nactive = ph_door@closed\n\n[ph_door@closed]\nclosed = true\nlocked = false\non_use = ph_door@open",
    },
    "ph_idle": {
        "summary": "Пассивный физический объект: подсказка, on_use, удар.",
        "how": ["set_scheme читает tips/on_use/hit_on_bone.", "action_idle.update проверяет on_*.", "use/hit callback."],
        "usage": "[logic]\nactive = ph_idle\n\n[ph_idle]\ntips = tip_use\non_use = ph_idle@used",
    },
    "ph_button": {
        "summary": "Кнопка: анимация, on_press, подсказка.",
        "how": ["set_scheme читает anim/anim_blend/tooltip/on_press.", "reset/update проигрывают анимацию.", "use/hit вызывают try_switch."],
        "usage": "[logic]\nactive = ph_button\n\n[ph_button]\nanim = press\non_press = ph_button@pressed",
        "notes": ["anim обязателен."],
    },
    "ph_code": {
        "summary": "Кодовый замок: code или on_check_codeN.",
        "how": ["set_scheme читает code/on_code/on_check_code.", "use_callback открывает окно ввода.", "OnNumberReceive проверяет код."],
        "usage": "[logic]\nactive = ph_code\n\n[ph_code]\ncode = 1234\non_code = ph_code@open",
        "notes": ["Нужен code или on_check_codeN."],
    },
    "ph_sound": {
        "summary": "Звуковой источник: звук/тема, паузы, удар.",
        "how": ["set_scheme читает snd/subtitles/looped/random/min_idle/max_idle.", "reset/update проигрывают.", "hit/deactivate останавливают."],
        "usage": "[logic]\nactive = ph_sound\n\n[ph_sound]\nsnd = my_sound\nmin_idle = 1000\nmax_idle = 5000",
    },
    "ph_car": {
        "summary": "Машина: движение, стрельба, двери, багажник, свет.",
        "how": ["set_scheme выбирает usable или движение/стрельбу.", "action_car управляет путями/огнём.", "update/fastcall/net_destroy."],
        "usage": "[logic]\nactive = ph_car\n\n[ph_car]\npath_walk = car_walk\npath_fire = car_fire\nauto_fire = true",
        "notes": ["usable и path_walk — разные режимы."],
    },
    "sr_idle": {
        "summary": "Пустой рестриктор-триггер: каждый update проверяет on_*.",
        "how": ["set_scheme создаёт storage и st.logic.", "action_idle.update вызывает try_switch.", "Больше ничего не делает."],
        "usage": "[logic]\nactive = sr_idle\n\n[sr_idle]\non_info = {+trigger} sr_idle@done",
    },
    "sr_timer": {
        "summary": "Таймер/счётчик с HUD; по on_value переключает секцию.",
        "how": ["set_scheme читает type/start_value/on_value/timer_id/string.", "action_timer.update меняет значение.", "deactivate убирает HUD."],
        "usage": "[logic]\nactive = sr_timer\n\n[sr_timer]\ntype = dec\nstart_value = 10\non_value = 0|sr_idle@done",
    },
    "sr_teleport": {
        "summary": "Телепорт актора при входе; выбор точки по весам.",
        "how": ["set_scheme читает pointN/lookN/probN/timeout.", "update ждёт timeout и телепортирует.", "blink.ppe."],
        "usage": "[logic]\nactive = sr_teleport\n\n[sr_teleport]\npoint1 = tp_a\nlook1 = tp_a_look\nprob1 = 100",
    },
    "sr_sound": {
        "summary": "Звук в зоне: фиксированный/по пути/случайный.",
        "how": ["set_scheme собирает sound_names из snd/type.", "position random/путь/объект.", "action_sound.update."],
        "usage": "[logic]\nactive = sr_sound\n\n[sr_sound]\nsnd = ambient_1\nposition = random",
    },
    "sr_psy_antenna": {
        "summary": "Пси-антенна: интенсивность, постобработка, фантомы, звук.",
        "how": ["set_scheme читает eff_intensity/hit_intensity/postprocess/phantom_prob.", "action_psy_antenna.update.", "zone_enter/leave, save/load."],
        "usage": "[logic]\nactive = sr_psy_antenna\n\n[sr_psy_antenna]\neff_intensity = 100\nhit_intensity = 100\npostprocess = camera_postprocess\\psy_antenna.ppe",
        "notes": ["LTX-диапазон 0..10000."],
    },
    "sr_territory": {
        "summary": "Территория: реагирует на удар/смерть актора.",
        "how": ["set_scheme читает territory_hit/death.", "hit/death callback выбирают condlist.", "update проверяет on_*."],
        "usage": "[logic]\nactive = sr_territory\n\n[sr_territory]\nterritory_hit = {+hit} sr_territory@alarm",
    },
    "sr_cutscene": {
        "summary": "Кат-сцена: камера, постобработка, вход/выход актора.",
        "how": ["set_scheme читает point/look/cam_effector/pp_effector.", "update ждёт cutscene_finished.", "zone_enter/leave."],
        "usage": "[logic]\nactive = sr_cutscene\n\n[sr_cutscene]\npoint = cam_point\nlook = cam_look\ncam_effector = my_effector",
    },
    "heli_move": {
        "summary": "Вертолёт: движение по пути, взгляд, стрельба, здоровье.",
        "how": ["set_scheme читает path_move/default_velocity/path_look/flags.", "update/waypoint_callback/check_health_flags.", "save/load."],
        "usage": "[logic]\nactive = heli_move\n\n[heli_move]\npath_move = heli_path\ndefault_velocity = 10\npath_look = heli_look",
        "notes": ["path_move обязателен; default_velocity опционален."],
    },
}


DEEP_CARDS: dict[str, dict] = {
    "follower": {
        "summary": "Компаньон: идёт за лидером, держит строй, реагирует на сигналы и диалоги.",
        "how": [
            "set_scheme читает leader/distance/anim_walk/run/sprint/snd/formation_line.",
            "add_to_binder подписывает update и диалоговые события; execute ведёт NPC к лидеру.",
            "deactivate/reset_scheme снимают компаньонские callback-и и возвращают обычное поведение.",
        ],
        "usage": "[logic]\nactive = follower\n\n[follower]\nleader = actor\ndistance = 5\nanim_walk = walk\nanim_run = run",
        "notes": ["leader обязателен; без него NPC не знает, за кем идти.", "follower_agree — отдельный диалог согласия."],
    },
    "heli_hunter": {
        "summary": "Охотник за вертолётом: преследует цель и переключает состояния по dist/actor_dist.",
        "how": [
            "set_scheme читает dist/actor_dist и другие пороги.",
            "execute/update выбирает ветку on_actor_dist_* и двигает NPC к цели.",
            "Схема обычно живёт в state-секции вертолётного сценария.",
        ],
        "usage": "[logic]\nactive = heli_hunter\n\n[heli_hunter]\ndist = 50\nactor_dist = 100\non_actor_dist_le_nvis = 20| heli_hunter@attack",
        "notes": ["Пороговые поля должны быть числами.", "Не путать с heli_move: это NPC-охотник, а не вертолёт."],
    },
    "rest": {
        "summary": "Отдых: NPC садится/лежит в точке отдыха и ждёт перехода.",
        "how": [
            "set_scheme читает path_rest и параметры состояния.",
            "reset_scheme/update переводят NPC в отдых и проверяют on_*.",
            "Выход — on_info/on_signal/on_timer в state-секции.",
        ],
        "usage": "[logic]\nactive = rest\n\n[rest]\npath_rest = camp_rest\non_info = {+wake_up} walker",
        "notes": ["path_rest должен существовать в all.spawn.", "Без перехода NPC останется отдыхать."],
    },
    "test": {
        "summary": "Отладочная схема-пустышка: повторяет walker-поведение для проверки реестра.",
        "how": [
            "set_scheme читает path_walk/path_look/team.",
            "execute двигает NPC по пути; используется в тестовых сценах.",
            "Не предназначена для продакшена.",
        ],
        "usage": "[logic]\nactive = test\n\n[test]\npath_walk = test_walk\npath_look = test_look",
        "notes": ["Не используйте в квестовых сценах.", "Проверяйте, что путь существует."],
    },
    "ai_corpse_detection": {
        "summary": "OLR: NPC обыскивает трупы, соблюдая приоритеты и запреты.",
        "how": [
            "Включается автоматически для stalker в enable_generic_schemes.",
            "update/enemy_callback сканирует видимые трупы, берёт один труп в claim и строит job на обыск.",
            "Труп в аномалии игнорируется; к трупу рядом с аномалией NPC подходит с безопасной стороны.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\nno_loot = true",
        "notes": ["OLR custom (olr_ai_corpse_detection.script).", "no_loot = true запрещает обыск в этой секции.", "Приоритет: трупы важнее предметов."],
    },
    "ai_gather_items": {
        "summary": "OLR: NPC подбирает предметы и артефакты с земли.",
        "how": [
            "Включается автоматически для stalker.",
            "update сканирует землю, берёт предмет в claim и строит job на подбор.",
            "Артефакт в аномалии разрешается брать при достаточном здоровье.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\nno_loot = true",
        "notes": ["OLR custom (olr_ai_gather_items.script).", "no_loot = true запрещает лут.", "Может унести квестовый предмет."],
    },
    "ai_ladders": {
        "summary": "Имитация лазания по лестницам (xStream), добавленная в OLR.",
        "how": [
            "Включается автоматически для stalker.",
            "Регистрирует ladder-объекты и добавляет ограничения/действия в planner.",
            "Работает только при наличии ladder-геометрии на уровне.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\npath_walk = ladder_walk",
        "notes": ["OLR/community: xrs_ladder.script (автор xStream).", "Не требует поля в LTX.", "На уровнях без ladder-графа ничего не делает."],
    },
    "ai_tradings": {
        "summary": "OLR: NPC идут к торговцу и продают ему хабар. Это не торговля актора с NPC.",
        "how": [
            "Включается автоматически для stalker; отдельных полей в LTX нет.",
            "Строит физическую очередь к точке торговца (max_at_point = 1..3), первый NPC встаёт на точку, остальные ждут рядом.",
            "Сцена: приветствие, случайная анимация, решение yes/no по стоимости хабара, сделка/отказ, прощание; снимок денег/рюкзака в pstor.",
        ],
        "usage": "[logic]\nactive = walker\n; настройки в config/olr_script_configs.ltx -> [olr_ai_trade_settings]\n; trade = misc\\trade_generic.ltx   ; это ассортимент, не схема ai_tradings",
        "notes": ["OLR custom (olr_ai_trade.script).", "Экономика: economy_mode = abstract | real.", "Не включайте в active вручную.", "Не путать с trade_agree и xrs_trade."],
    },
    "trader": {
        "summary": "OLR: бартер между двумя NPC (торговец и клиент), а не торговля актора.",
        "how": [
            "xrs_trade.set_scheme включается автоматически для stalker.",
            "Собирает пары торговец-клиент, максимум 2 пары на уровне; исключает zombied/sin/military/bandit/monolith и др.",
            "Пары не сохраняются в сейв: после загрузки evaluator сбрасывает устаревшие table_key.",
        ],
        "usage": "[logic]\nactive = walker\n; отдельных полей в LTX нет",
        "notes": ["OLR custom (xrs_trade.script).", "Не включайте в active вручную.", "Не путать с ai_tradings: там NPC идёт к торговцу продавать хабар."],
    },
    "follower_agree": {
        "summary": "OLR: вызов помощи через ПДА — NPC бежит к игроку, пока тот в бою.",
        "how": [
            "Не активная схема: включается диалогом/ПДА через enable_scheme, флаг живёт в db.storage[npc].follower_agree.enabled.",
            "shake_hand: NPC поворачивается к актору, проигрывает hello/hello_wpn, ставит метку на карте и бежит к игроку.",
            "Выключается, когда добежал (5 м), увидел врага/опасность, начал разговор или истёк assist_timeout (2 мин); жёсткий предел — 10 мин.",
        ],
        "usage": "[logic]\nactive = walker\n; схема не прописывается в active\n; вызов — диалог/ПДА с precond_not_active",
        "notes": ["OLR custom (olr_ai_follower_agree.script).", "Это не компаньон follower: NPC не следует за игроком постоянно.", "Схема аддитивная: не трогает active_scheme и pstor."],
    },
    "trade_agree": {
        "summary": "OLR: диалог «давай торговать» — включает NPC торговлю и разговор, даже если xr_motivator отключил их по рангу.",
        "how": [
            "Включается диалогом через enable_scheme, не через active.",
            "shake_hand в initialize вызывает npc:enable_talk() и npc:enable_trade(); это обходит случайное отключение торговли/разговора в xr_motivator при act_rank <= stk_rank.",
            "Держит торговлю 30 минут (anim_time), затем disable_trade; разговор остаётся включённым. Снимается при бое/опасности/диалоге/финализации.",
        ],
        "usage": "[logic]\nactive = walker\n; схема не прописывается в active\n; диалог с precond_not_active включает trade_agree",
        "notes": ["OLR custom (olr_ai_trade_agree.script).", "Не путать с ai_tradings (NPC продаёт хабар торговцу).", "trade = misc\\trade_generic.ltx в [logic] задаёт ассортимент, а не эту схему."],
    },
    "olr_hideout": {
        "summary": "OLR: NPC укрывается во время выброса, а не от боя.",
        "how": [
            "Включается автоматически после combat_ignore.",
            "Список укрытий берёт у surge_manager (covers/count/cover_allowed); гейт — olr_blowout_phase_1/2/3.",
            "В укрытии монолитовцы используют trans_0, остальные — случайную позу из hold_states; не добежавшие получают psycho_pain/trans_1.",
        ],
        "usage": "[logic]\nactive = walker\n\n[walker]\ncombat_ignore = combat_ignore",
        "notes": ["OLR custom (olr_ai_hideout.script).", "Торговцы и зомбированные в выброс не убегают.", "Защищённые NPC исключаются динамически."],
    },
    "death": {
        "summary": "Generic-схема смерти: по on_death выбирает секцию и эффекты.",
        "how": [
            "xr_death.set_death читает on_death из [logic].",
            "death_callback вызывает pick_section_from_condlist.",
            "Эффекты выполняются до/после смены секции.",
        ],
        "usage": "[logic]\nactive = walker\non_death = death@default\n\n[death@default]\non_info = %+npc_dead%",
        "notes": ["on_death — generic-поле, не active.", "Для мутантов (stype_mobile) работает через mob_death."],
    },
    "hit": {
        "summary": "Generic-схема попадания: on_hit выбирает реакцию.",
        "how": [
            "xr_hit.set_hit_checker читает on_hit из [logic]/секции.",
            "hit_callback вызывает condlist и переключает состояние.",
            "Может быть перетёрт другим hit-callback.",
        ],
        "usage": "[logic]\nactive = walker\non_hit = hit@default\n\n[hit@default]\non_info = {+angry} combat",
        "notes": ["on_hit — generic-поле.", "Для item/heli тоже поддерживается."],
    },
    "use": {
        "summary": "Generic-схема использования: on_use выбирает диалог/эффект.",
        "how": [
            "xr_use.set_use_checker читает on_use только для stalker.",
            "use_callback вызывает condlist.",
            "Для item используйте ph_use/ph_* схемы.",
        ],
        "usage": "[logic]\nactive = walker\non_use = use@default\n\n[use@default]\non_info = {+talk} meet",
        "notes": ["Не работает на мутантах и предметах.", "Проверяйте, что on_use не перетёрт."],
    },
    "mob_fake_death": {
        "summary": "Монстр имитирует смерть и возвращается в бой/сцену.",
        "how": [
            "reset_scheme переводит монстра в dead-состояние.",
            "update ждёт сигнала/инфопорции.",
            "deactivate возвращает управление.",
        ],
        "usage": "[logic]\nactive = mob_fake_death\n\n[mob_fake_death]\non_signal = wake| mob_walker",
        "notes": ["Нет проверки, что монстр действительно может умереть.", "Без выхода состояние залипнет."],
    },
    "mob_eluder": {
        "summary": "Монстр уходит от актора по path и возвращается по таймеру.",
        "how": [
            "set_scheme читает path/min_dist/max_dist/time_capture/time_release.",
            "update_distances передаёт управление при сближении/удалении.",
            "path — путь отхода.",
        ],
        "usage": "[logic]\nactive = mob_eluder\n\n[mob_eluder]\npath = eluder_path\nmin_dist = 10\nmax_dist = 30",
        "notes": ["min_dist не должен быть больше max_dist.", "path проверяется по all.spawn."],
    },
    "mob_jump": {
        "summary": "Монстр прыгает по пути с физическим импульсом.",
        "how": [
            "set_scheme парсит offset (3 числа), path_jump, ph_jump_factor.",
            "update запускает прыжок и ждёт on_signal.",
            "Без on_signal схема abort-ит.",
        ],
        "usage": "[logic]\nactive = mob_jump\n\n[mob_jump]\noffset = 0,0,2\npath_jump = jump_path\non_signal = landed| mob_walker",
        "notes": ["offset строго из трёх чисел.", "on_signal обязателен."],
    },
    "mob_kicker": {
        "summary": "Монстр пинает объект/актора и возвращается на точку.",
        "how": [
            "reset_scheme выбирает точку старта.",
            "update/move_and_kick выполняет удар.",
            "move_to_start возвращает монстра.",
        ],
        "usage": "[logic]\nactive = mob_kicker\n\n[mob_kicker]\non_signal = done| mob_walker",
        "notes": ["Нет обязательных полей.", "Без пути/точки монстр может застрять."],
    },
    "mob_panic": {
        "summary": "Монстр паникует при снижении здоровья/угрозе.",
        "how": [
            "set_scheme читает panic и ставит custom panic threshold.",
            "reset_panic возвращает default.",
            "add_to_binder пустой — схема только меняет порог.",
        ],
        "usage": "[logic]\nactive = mob_walker\n\n[mob_walker]\npanic = 0.3",
        "notes": ["panic должно быть числом.", "Не путать с mob_combat."],
    },
    "mob_combat": {
        "summary": "Монстр входит в бой и выходит по combat_callback.",
        "how": [
            "set_scheme ставит enabled=true.",
            "combat_callback проверяет enabled и вызывает try_switch.",
            "disable_scheme сбрасывает enabled.",
        ],
        "usage": "[logic]\nactive = mob_walker\n\n[mob_walker]\non_combat = mob_combat",
        "notes": ["Проверяйте сброс enabled при повторной активации.", "Работает только для мутантов (stype_mobile)."],
    },
    "mob_death": {
        "summary": "Монстр переключает секцию по on_death.",
        "how": [
            "death_callback вызывает try_switch.",
            "Полей нет; логика в state-секции.",
            "Может не сработать, если callback перетёрт.",
        ],
        "usage": "[logic]\nactive = mob_walker\non_death = mob_death@default\n\n[mob_death@default]\non_info = %+mob_dead%",
        "notes": ["Цель перехода должна существовать.", "Для item используйте ph_on_death."],
    },
    "mob_trade": {
        "summary": "Торговля монстра-торговца (script_trader).",
        "how": [
            "set_scheme проверяет clsid.script_trader, иначе abort.",
            "Ставит callback-и trade_start/trade_stop/trade_perform_operation.",
            "start_trade/end_trade/on_trade вызывают try_switch по on_trade; disable_scheme снимает callback-и.",
        ],
        "usage": "[logic]\nactive = mob_trader\n\n[mob_trader]\non_trade = mob_trader@trade",
        "notes": ["На неторговце abort.", "Callback-и не снимаются в net_destroy.", "Поля trade в LTX нет: ассортимент — у script_trader."],
    },
    "ph_force": {
        "summary": "Физический объект получает силу в точку/по индексу.",
        "how": [
            "set_scheme читает force/point/time/delay/point_index.",
            "reset_scheme/update применяют силу.",
            "point — имя точки или индекс.",
        ],
        "usage": "[logic]\nactive = ph_force\n\n[ph_force]\nforce = 100\npoint = 0\ntime = 1000",
        "notes": ["force/time должны быть > 0.", "point обязателен."],
    },
    "ph_gate": {
        "summary": "Ворота: открытие/закрытие, лимиты, замок, звуки, on_use.",
        "how": [
            "set_scheme читает state/locking/limits/breakable/on_use/snd_*.",
            "action_gate:initialize применяет состояние и лимиты.",
            "use_callback/hit_callback переключают состояние.",
        ],
        "usage": "[logic]\nactive = ph_gate\n\n[ph_gate]\nstate = closed\nlocking = soft\non_use = {+open_gate} ph_gate@open",
        "notes": ["locking: soft/hard/none.", "Лимиты должны быть в диапазоне."],
    },
    "ph_hit": {
        "summary": "Физический объект реагирует на попадание импульсом.",
        "how": [
            "set_scheme читает bone/dir_path/power/impulse.",
            "hit_callback применяет импульс.",
            "reset_scheme/update поддерживают состояние.",
        ],
        "usage": "[logic]\nactive = ph_hit\n\n[ph_hit]\nbone = bone_name\ndir_path = hit_dir\npower = 100\nimpulse = 1000",
        "notes": ["bone/dir_path обязательны.", "Без них abort."],
    },
    "ph_impulse": {
        "summary": "Периодический физический импульс объекту.",
        "how": [
            "set_scheme читает force/force_min/max, velocity, bone, duration, interval.",
            "reset_scheme/update вызывают perform_impulse.",
            "Можно задать вектор velocity_x/y/z.",
        ],
        "usage": "[logic]\nactive = ph_impulse\n\n[ph_impulse]\nforce = 50\nvelocity = 2\nbone = bone_name\ninterval = 1000",
        "notes": ["force и force_min/max взаимоисключающие.", "Нулевая скорость = нет движения."],
    },
    "ph_on_death": {
        "summary": "Физический объект переключает секцию при смерти.",
        "how": [
            "set_scheme подписывает death_callback.",
            "death_callback вызывает try_switch.",
            "disable_scheme — заглушка, callback не снимается.",
        ],
        "usage": "[logic]\nactive = ph_on_death\n\n[ph_on_death]\non_info = %+object_dead%",
        "notes": ["Может сработать несколько раз.", "Проверяйте цель перехода."],
    },
    "ph_on_hit": {
        "summary": "Физический объект переключает секцию при попадании.",
        "how": [
            "set_scheme подписывает st.action на hit_callback.",
            "hit_callback вызывает try_switch.",
            "disable_scheme отписывает.",
        ],
        "usage": "[logic]\nactive = ph_on_hit\n\n[ph_on_hit]\non_info = {+shot} ph_on_hit@broken",
        "notes": ["st.action может быть nil без add_to_binder.", "Цель должна существовать."],
    },
    "ph_oscillate": {
        "summary": "Физический объект колеблется вокруг joint с периодом.",
        "how": [
            "set_scheme читает joint/period/force/correct_angle.",
            "reset_scheme/update запускают колебание.",
            "correct_angle компенсирует поворот.",
        ],
        "usage": "[logic]\nactive = ph_oscillate\n\n[ph_oscillate]\njoint = hinge\nperiod = 2000\nforce = 10",
        "notes": ["joint/period/force обязательны.", "period <= 0 не имеет смысла."],
    },
    "fx_sound": {
        "summary": "Звук движется по пути с заданной скоростью.",
        "how": [
            "set_scheme читает path/sound/velocity.",
            "reset_scheme строит точки и запускает звук.",
            "update/next_point двигают источник.",
        ],
        "usage": "[logic]\nactive = fx_sound\n\n[fx_sound]\npath = sound_path\nsound = my_sound\nvelocity = 1,0,0",
        "notes": ["Без path/sound — тишина.", "velocity <= 0 — звук стоит."],
    },
    "sr_sleep": {
        "summary": "Сон в рестрикторе; в OLR поля type/dream_prob/cond закомментированы.",
        "how": [
            "set_scheme/update проверяют вход актора.",
            "Схема фактически отключена: параметры не читаются.",
            "Не используйте для новых сцен.",
        ],
        "usage": "[logic]\nactive = sr_sleep\n\n[sr_sleep]\n; type/dream_prob/cond отключены в OLR",
        "notes": ["Мёртвая схема в текущей сборке.", "Оставлена для совместимости."],
    },
    "sr_aes_deadzone": {
        "summary": "Мёртвая зона: интенсивность эффекта и скорость нарастания.",
        "how": [
            "set_scheme читает intensity/intensity_speed/hit_intensity.",
            "zone_enter/leave включают эффект.",
            "update плавно меняет интенсивность.",
        ],
        "usage": "[logic]\nactive = sr_aes_deadzone\n\n[sr_aes_deadzone]\nintensity = 0.5\nintensity_speed = 0.1\nhit_intensity = 1.0",
        "notes": ["Все три поля обязательны.", "Значения — доли/скорости, не проценты."],
    },
    "sr_danger": {
        "summary": "Рестриктор опасности: сообщает AI об угрозе.",
        "how": [
            "set_scheme/update регистрирует danger-объект.",
            "zone_enter/leave управляют областью.",
            "Полей в LTX нет.",
        ],
        "usage": "[logic]\nactive = sr_danger\n\n[sr_danger]\n",
        "notes": ["Нет обязательных полей.", "Проверяйте радиус рестриктора в SDK."],
    },
    "sr_deadpsy": {
        "summary": "Пси-зона: наносит пси-урон/эффект.",
        "how": [
            "set_scheme/update проверяют актора в зоне.",
            "zone_enter/leave включают эффект.",
            "Параметры эффекта — в коде/секции.",
        ],
        "usage": "[logic]\nactive = sr_deadpsy\n\n[sr_deadpsy]\n",
        "notes": ["Нет обязательных полей.", "Не путать с sr_psy_antenna."],
    },
    "sr_deadrad": {
        "summary": "Радиационная зона: наносит радиацию.",
        "how": [
            "set_scheme/update проверяют актора.",
            "zone_enter/leave включают/выключают эффект.",
            "Параметры — в коде.",
        ],
        "usage": "[logic]\nactive = sr_deadrad\n\n[sr_deadrad]\n",
        "notes": ["Нет обязательных полей.", "Проверяйте вложенность рестрикторов."],
    },
    "sr_deadspori": {
        "summary": "Зона спор: наносит эффект спор.",
        "how": [
            "set_scheme/update проверяют актора.",
            "zone_enter/leave управляют эффектом.",
            "Параметры — в коде.",
        ],
        "usage": "[logic]\nactive = sr_deadspori\n\n[sr_deadspori]\n",
        "notes": ["Нет обязательных полей.", "Не путать с sr_water."],
    },
    "sr_water": {
        "summary": "Водная зона: включает эффект воды/плавания.",
        "how": [
            "set_scheme/update проверяют актора.",
            "zone_enter/leave включают эффект.",
            "Полей нет.",
        ],
        "usage": "[logic]\nactive = sr_water\n\n[sr_water]\n",
        "notes": ["Нет обязательных полей.", "Проверяйте геометрию рестриктора."],
    },
    "sr_zone_dead": {
        "summary": "Отключает миникарту/ПДА и сажает батареи и заряд экзоскелета.",
        "how": [
            "set_scheme/update проверяют актора.",
            "zone_enter отключает карту/ПДА и собирает батареи.",
            "zone_leave возвращает карту/ПДА.",
        ],
        "usage": "[logic]\nactive = sr_zone_dead\n\n[sr_zone_dead]\n",
        "notes": ["Нет обязательных полей.", "Не наносит прямой урон."],
    },
    "sr_no_weapon": {
        "summary": "Запрет оружия в зоне.",
        "how": [
            "set_scheme/update проверяют актора.",
            "zone_enter/leave включают запрет.",
            "Полей нет.",
        ],
        "usage": "[logic]\nactive = sr_no_weapon\n\n[sr_no_weapon]\n",
        "notes": ["Нет обязательных полей.", "Не конфликтует с sr_water."],
    },
    "sr_light": {
        "summary": "Принудительно включает/выключает фонарики NPC в зоне.",
        "how": [
            "set_scheme читает light_on.",
            "zone_enter/leave переключают фонарик.",
            "update/check_light учитывают время суток.",
        ],
        "usage": "[logic]\nactive = sr_light\n\n[sr_light]\nlight_on = true",
        "notes": ["light_on — bool.", "Фонарик должен быть у NPC."],
    },
    "sr_mapspot": {
        "summary": "Ставит метку на карту.",
        "how": [
            "set_scheme читает hint/location.",
            "zone_enter добавляет метку.",
            "zone_leave убирает.",
        ],
        "usage": "[logic]\nactive = sr_mapspot\n\n[sr_mapspot]\nhint = my_hint\nlocation = my_location",
        "notes": ["hint обязателен.", "location — имя метки в SDK."],
    },
    "sr_particle": {
        "summary": "Проигрывает партикл в точке/по пути.",
        "how": [
            "set_scheme читает name/path/mode/looped.",
            "zone_enter/leave запускают/останавливают.",
            "update двигает партикл по path.",
        ],
        "usage": "[logic]\nactive = sr_particle\n\n[sr_particle]\nname = my_particle\npath = particle_path\nmode = 2",
        "notes": ["name/path/mode обязательны.", "mode: 1 — ANM, 2 — patrol path.", "looped — bool."],
    },
    "sr_postprocess": {
        "summary": "Постобработка экрана в зоне.",
        "how": [
            "set_scheme читает intensity/intensity_speed/hit_intensity.",
            "zone_enter/leave включают эффект.",
            "update плавно меняет интенсивность.",
        ],
        "usage": "[logic]\nactive = sr_postprocess\n\n[sr_postprocess]\nintensity = 0.5\nintensity_speed = 0.1\nhit_intensity = 1.0",
        "notes": ["Все три поля обязательны.", "Эффект должен быть в postprocess.ltx."],
    },
    "sr_sound_act": {
        "summary": "2D-звук при входе в зону.",
        "how": [
            "set_scheme читает snd/theme/stereo/delay/delay_max.",
            "zone_enter запускает звук.",
            "delay — задержка перед проигрыванием.",
        ],
        "usage": "[logic]\nactive = sr_sound_act\n\n[sr_sound_act]\nsnd = my_sound\ndelay = 0",
        "notes": ["snd/theme должны существовать.", "stereo — bool."],
    },
    "sr_subtitle": {
        "summary": "Показывает субтитр при входе.",
        "how": [
            "set_scheme читает name/from_actor/showtime/cond.",
            "zone_enter показывает субтитр.",
            "zone_leave скрывает.",
        ],
        "usage": "[logic]\nactive = sr_subtitle\n\n[sr_subtitle]\nname = my_subtitle\nshowtime = 5",
        "notes": ["name обязателен.", "showtime — секунды.", "Текст — в текстовых XML."],
    },
    "sr_tip": {
        "summary": "Подсказка при входе в зону.",
        "how": [
            "set_scheme читает name/type/sender/timeout/showtime.",
            "zone_enter показывает tip.",
            "single/timeout управляют повтором.",
        ],
        "usage": "[logic]\nactive = sr_tip\n\n[sr_tip]\nname = my_tip\nshowtime = 5000",
        "notes": ["name обязателен.", "Текст — в текстовых XML."],
    },
}

CURATED.update(DEEP_CARDS)
CURATED.update(GENERIC_CARDS)
for _name, _extra in SCHEME_GUIDES.items():
    CURATED.setdefault(_name, {}).update(_extra)
for _name, _extra in EXTRA_GUIDES.items():
    CURATED.setdefault(_name, {}).update(_extra)
for _name, _text in SR_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text
for _name, _text in PH_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text
for _name, _text in STALKER_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text
for _name, _text in OLR_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text
for _name, _text in MOB_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text
for _name, _text in MISC_TUTORIALS.items():
    CURATED.setdefault(_name, {})["details"] = _text


def scheme_origin(scheme: str, spec: SchemeSpec) -> tuple[str, str]:
    """Return (origin, note) for a scheme implementation."""
    filename = (spec.file or "").lower()
    if filename.startswith("olr_"):
        return "olr", "OLR custom: схема добавлена/переписана в OLR, не входит в стандартный X-Ray."
    if filename.startswith("xrs_"):
        return "xrs", "OLR/community: схема из xStream/OLR-набора, не стандартная X-Ray."
    if scheme in {"ai_tradings", "follower_agree", "trade_agree", "trader"}:
        return "olr", "OLR custom: схема добавлена/переписана в OLR."
    return "standard", "Стандартная схема X-Ray (может быть адаптирована в OLR)."


def get_scheme_info(scheme: str, spec: SchemeSpec | None) -> SchemeInfo:
    if spec is None:
        return SchemeInfo(
            scheme=scheme,
            stype="?",
            file="?",
            summary=f"Схема '{scheme}' не найдена в реестре.",
            how=[],
            usage="",
            notes=["Проверьте modules.script."],
        )
    curated = CURATED.get(scheme, {})
    summary = curated.get("summary") or f"Схема {scheme} ({spec.stype}), реализована в {spec.file}.script."
    how = curated.get("how") or [
        "net_spawn/первый update → initialize_obj → configure_schemes.",
        "activate_by_section → set_scheme → add_to_binder.",
        "События/переходы — через on_* и issue_event.",
    ]
    usage = curated.get("usage") or f"[logic]\nactive = {scheme}\n\n[{scheme}]\n"
    notes = list(curated.get("notes") or [])
    if not spec.has_set_scheme:
        notes.append("Нет set_scheme: это generic-схема или диалоговая схема; она не включается через active.")
    if not spec.required_fields and spec.has_set_scheme:
        notes.append("Обязательных полей нет; проверьте опциональные.")
    origin, origin_note = scheme_origin(scheme, spec)
    return SchemeInfo(
        scheme=scheme,
        stype=spec.stype,
        file=spec.file,
        summary=summary,
        how=how,
        usage=usage,
        notes=notes,
        details=curated.get("details", ""),
        origin=origin,
        origin_note=origin_note,
    )
