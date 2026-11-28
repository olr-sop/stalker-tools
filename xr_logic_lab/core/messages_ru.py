"""Russian presentation layer for diagnostics.

The validator keeps stable English messages (they are useful in tests and logs).
The web UI shows Russian text assembled from the same fields.
"""

from __future__ import annotations

import re
from typing import Any

from .validator import Diagnostic

EXPLANATIONS = {
    "XL001": "Такой файл не загрузится, и схема не сможет активироваться.",
    "XL003": "Ветка active ссылается на секцию, которой нет в файле.",
    "XL004": "Префикс секции не совпадает с зарегистрированной схемой.",
    "XL007": "Поле читается как обязательное; без него set_scheme выполнит abort.",
    "XL009": "Значение не применится, пока оно не продублировано в активной state-секции.",
    "XL010": "Дубликат ключа почти всегда является ошибкой редактирования.",
    "XL013": "Переход не сработает: target-секции не существует.",
    "XL014": "При разборе condlist будет вызван abort, если функции нет.",
    "XL017": "Вероятностный оператор допустим только в условиях, не в эффектах.",
    "XL018": "cfg_get_switch_conditions останавливается на первом пропущенном номере.",
    "XL019": "Без else-ветки active не выберет схему, если условия не совпали.",
    "XL021": "Эффекты будут повторяться на каждом update.",
    "XL025": "Схема может никогда не переключиться без периодического метода.",
    "XL026": "enable_generic_schemes подключает события по типу объекта.",
    "XL027": "ID регистрируется в planner, но отсутствует в ID-файле.",
    "XL035": "Секция не связана с [logic]/state-секциями; она может вызываться из Lua или cfg.",
    "XL040": "Формат должен быть dist|state или dist|state@sound.",
    "XL041": "Пороги должны идти от дальнего к близкому.",
    "XL054": "Допустимый диапазон интенсивности — 0..10000.",
    "XL056": "Без секции danger будут использованы значения по умолчанию.",
    "XL057": "Значение не приводится к типу, который ожидает cfg_get_*.",
    "XL058": "configure_schemes не сможет открыть cfg-файл.",
    "XL059": "Имя проверяется по all.spawn chunk 3 и внешнему списку путей.",
    "XL060": "xr_danger понимает только известные типы danger_object.",
    "XL061": "Имя не найдено в индексах звуков/диалогов.",
    "XL062": "Состояние не найдено в state_lib.script.",
}

FIX_HINTS = {
    "XL001": "Восстановите файл схемы или удалите load_scheme.",
    "XL003": "Создайте секцию или исправьте target в active.",
    "XL007": "Добавьте обязательное поле в state-секцию.",
    "XL009": "Перенесите поле в активную state-секцию.",
    "XL010": "Удалите лишний ключ.",
    "XL013": "Создайте целевую секцию или исправьте имя.",
    "XL014": "Добавьте функцию в xr_conditions/xr_effects или исправьте имя.",
    "XL018": "Сделайте нумерацию on_* непрерывной с 1.",
    "XL019": "Добавьте последнюю безусловную ветку в active.",
    "XL025": "Добавьте execute/update/activate_scheme или проверьте событийную схему.",
    "XL026": "Используйте поддерживаемое событие для этого stype.",
    "XL027": "Добавьте ID в xr_actions_id/xr_evaluators_id или исправьте ссылку.",
    "XL035": "Свяжите секцию с [logic]/state-секцией или удалите её.",
    "XL054": "Приведите intensity к диапазону 0..10000.",
    "XL056": "Создайте danger-секцию или уберите ссылку.",
    "XL057": "Исправьте значение под ожидаемый тип.",
    "XL058": "Восстановите cfg-файл или исправьте путь.",
    "XL059": "Проверьте имя пути в all.spawn; для динамических путей отключите проверку.",
    "XL061": "Добавьте ресурс в sound_theme/script_sound/dialogs или исправьте имя.",
    "XL062": "Добавьте состояние в state_lib.script или исправьте anim.",
}


def _extract(pattern: str, text: str, default: str = "") -> str:
    match = re.search(pattern, text)
    return match.group(1) if match else default


def _message_ru(diag: Diagnostic) -> str:
    msg = diag.message
    rule = diag.rule
    if rule == "XL009":
        return f"«{diag.field}» указан в [logic], но cfg_get_overrides читает его из активной state-секции"
    if rule == "XL010":
        key = _extract(r"duplicate key '([^']+)'", msg, diag.field or "?")
        first = _extract(r"first at line (\d+)", msg)
        return f"дубликат ключа «{key}»" + (f" (первый раз на строке {first})" if first else "")
    if rule == "XL013":
        target = _extract(r"target section '([^']+)'", msg, "?")
        return f"цель перехода «{target}» не существует"
    if rule == "XL018":
        missing = _extract(r"missing \[([^\]]+)\]", msg)
        base = f"непоследовательная нумерация {diag.field or 'on_*'}: пропущен номер"
        return base + (f" {missing}" if missing else "")
    if rule == "XL019":
        return "в active нет безусловной else-ветки"
    if rule == "XL026":
        stype = _extract(r"not wired for (\w+)", msg, "этого типа")
        return f"событие «{diag.field}» не поддерживается для {stype}"
    if rule == "XL035":
        return msg
    if rule == "XL040":
        return "неверный формат dist|state@sound"
    if rule == "XL041":
        return "пороги meet/wounded идут не по убыванию"
    if rule == "XL054":
        return "intensity у sr_psy_antenna вне диапазона 0..10000"
    if rule == "XL056":
        section = _extract(r"danger section '([^']+)'", msg, diag.field or "?")
        return f"секция danger «{section}» не существует"
    if rule == "XL057":
        expected = _extract(r"expected (\w+)", msg, "другой тип")
        return f"поле «{diag.field}»: ожидается {expected}"
    if rule == "XL058":
        target = _extract(r"missing: (.+)$", msg)
        return f"cfg-файл не найден: {target}".strip()
    if rule == "XL059":
        path = _extract(r"patrol path '([^']+)'", msg, diag.field or "?")
        return f"AI-путь «{path}» не найден в all.spawn или списке путей"
    if rule == "XL060":
        value = _extract(r"value '([^']+)'", msg)
        return f"неизвестное значение ignore_types: {value}"
    if rule == "XL061":
        name = _extract(r"(?:reference|dialog) '([^']+)'", msg, "?")
        return f"ресурс «{name}» не найден в индексах"
    if rule == "XL062":
        state = _extract(r"state '([^']+)'", msg, diag.field or "?")
        return f"анимация «{state}» не найдена в state_lib.script"
    return msg


def localize_diagnostic(diag: Diagnostic) -> dict[str, Any]:
    payload = dict(diag.__dict__)
    payload["message"] = _message_ru(diag)
    payload["explanation"] = EXPLANATIONS.get(diag.rule, diag.explanation)
    payload["fix_hint"] = FIX_HINTS.get(diag.rule, diag.fix_hint)
    return payload
