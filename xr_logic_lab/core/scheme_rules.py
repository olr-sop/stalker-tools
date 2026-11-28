"""Scheme-specific LTX checks.

These rules cover formats that are parsed by individual scheme scripts
(`xr_meet.parse_data`, `sr_timer.parse_data`, `sr_teleport`, `ph_*`, ...),
so the generic validator cannot see them from `cfg_get_*` alone.

The functions return `RuleHit` values; the validator converts them into its
`Diagnostic` model. Rules are deliberately conservative: they only flag
values that make the scheme abort or are provably malformed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .ltx import LtxFile, Section
from .registry import Registry


@dataclass
class RuleHit:
    rule: str
    severity: str
    message: str
    section: str
    field: str
    line: int
    snippet: str = ""
    explanation: str = ""
    fix_hint: str = ""


def scheme_of(name: str) -> str:
    value = re.sub(r"\d", "", name)
    return value.split("@", 1)[0]


def _value(section: Section | None, key: str) -> str | None:
    return section.value(key) if section else None


def _bool(value: str | None) -> bool | None:
    if value is None:
        return None
    v = value.strip().lower()
    if v in ("true", "1", "yes"):
        return True
    if v in ("false", "0", "no"):
        return False
    return None


def _num(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value.strip().replace(",", "."))
    except ValueError:
        return None


def _is_num(value: str | None) -> bool:
    return _num(value) is not None


def parse_pairs(raw: str | None) -> tuple[list[tuple[int, str, str]], list[str]]:
    """Parse `dist|state@sound|dist|state@sound` into pairs."""
    errors: list[str] = []
    if raw is None or not raw.strip():
        return [], errors
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) % 2 != 0:
        errors.append("odd number of '|' parts; expected dist|state[@sound] pairs")
        return [], errors
    pairs: list[tuple[int, str, str]] = []
    for i in range(0, len(parts), 2):
        dist_raw, state_raw = parts[i], parts[i + 1]
        if not re.fullmatch(r"\d+", dist_raw):
            errors.append(f"distance '{dist_raw}' is not an integer")
            continue
        dist = int(dist_raw)
        state, sep, sound = state_raw.partition("@")
        state = state.strip()
        sound = sound.strip()
        if not state:
            errors.append(f"empty state for distance {dist}")
            continue
        if sep and not sound:
            errors.append(f"empty sound after '@' for distance {dist}")
        pairs.append((dist, state, sound))
    return pairs, errors


def _descending(pairs: list[tuple[int, str, str]]) -> bool:
    distances = [p[0] for p in pairs]
    return all(a >= b for a, b in zip(distances, distances[1:]))


def validate_scheme_sections(ltx: LtxFile, registry: Registry) -> list[RuleHit]:
    hits: list[RuleHit] = []
    logic = ltx.section("logic")
    active_raw = logic.value("active") if logic else None
    active_scheme = None
    if active_raw:
        from .condlist import parse_condlist

        clauses = parse_condlist(active_raw)
        if clauses:
            active_scheme = scheme_of(clauses[-1].target)

    for section in ltx.sections:
        scheme = scheme_of(section.name)
        if scheme == "logic":
            continue

        # danger_condition numeric fields.
        for field in (
            "ignore_distance",
            "ignore_distance_grenade",
            "ignore_distance_corpse",
            "ignore_distance_hit",
            "ignore_distance_sound",
            "danger_inertion_time_grenade",
            "danger_inertion_time_corpse",
            "danger_inertion_time_hit",
            "danger_inertion_time_sound",
            "danger_inertion_time_ricochet",
        ):
            raw = _value(section, field)
            if raw is not None and not _is_num(raw):
                hits.append(RuleHit(
                    rule="XL055", severity="P1",
                    message=f"{field} must be numeric, got '{raw}'",
                    section=section.name, field=field, line=section.line_of(field),
                    explanation="xr_danger.reset_danger reads it with cfg_get_number and squares it; non-numeric values fall back or break.",
                ))
        danger_target = _value(section, "danger")
        if danger_target and not ltx.has_section(danger_target):
            hits.append(RuleHit(
                rule="XL056", severity="P2",
                message=f"danger section '{danger_target}' does not exist in this file; defaults will be used",
                section=section.name, field="danger", line=section.line_of("danger"),
            ))
        ignore_types = _value(section, "ignore_types")
        if ignore_types:
            known = {"grenade", "corpse", "hit", "sound"}
            for token in re.findall(r"[%w_\\-]+", ignore_types):
                if token not in known:
                    hits.append(RuleHit(
                        rule="XL060", severity="P2",
                        message=f"unknown ignore_types value '{token}'",
                        section=section.name, field="ignore_types", line=section.line_of("ignore_types"),
                        explanation="xr_danger understands grenade, corpse, hit, sound.",
                    ))

        # meet: dist|state@sound lists.
        if scheme == "meet":
            for field in ("meet_state", "meet_state_wpn", "victim", "victim_wpn"):
                raw = _value(section, field)
                if raw is not None and raw.strip().lower() in ("nil", "true", "false", ""):
                    continue
                pairs, errors = parse_pairs(raw)
                if errors:
                    hits.append(RuleHit(
                        rule="XL040", severity="P1",
                        message=f"{field}: malformed list: " + "; ".join(errors),
                        section=section.name, field=field, line=section.line_of(field), snippet=raw or "",
                        explanation="xr_meet.parse_data expects dist|state[@sound] pairs separated by '|'.",
                    ))
                elif pairs and not _descending(pairs):
                    hits.append(RuleHit(
                        rule="XL041", severity="P2",
                        message=f"{field}: distances are not non-increasing; get_key_from_distance expects far-to-near order",
                        section=section.name, field=field, line=section.line_of(field), snippet=raw or "",
                        explanation="get_key_from_distance keeps the last threshold with dist >= current, so entries must go from far to near.",
                    ))

        # wounded: same parse_data format.
        if scheme == "wounded":
            for field in ("hp_state", "hp_state_see", "psy_state", "hp_victim", "hp_cover", "hp_fight"):
                raw = _value(section, field)
                pairs, errors = parse_pairs(raw)
                if errors:
                    hits.append(RuleHit(
                        rule="XL040", severity="P1",
                        message=f"{field}: malformed list: " + "; ".join(errors),
                        section=section.name, field=field, line=section.line_of(field), snippet=raw or "",
                        explanation="xr_meet.parse_data expects dist|state[@sound] pairs separated by '|'.",
                    ))
                elif pairs and not _descending(pairs):
                    hits.append(RuleHit(
                        rule="XL041", severity="P2",
                        message=f"{field}: distances are not non-increasing; get_key_from_distance expects far-to-near order",
                        section=section.name, field=field, line=section.line_of(field), snippet=raw or "",
                    ))

        # sr_timer.
        if scheme == "sr_timer":
            type_value = (_value(section, "type") or "inc").strip()
            if type_value not in ("inc", "dec"):
                hits.append(RuleHit(
                    rule="XL042", severity="P0",
                    message=f"sr_timer type must be inc or dec, got '{type_value}'",
                    section=section.name, field="type", line=section.line_of("type"),
                    explanation="sr_timer.set_scheme aborts on any other value.",
                ))
            start = _value(section, "start_value")
            if type_value == "dec" and start is None:
                hits.append(RuleHit(
                    rule="XL007", severity="P1",
                    message="start_value is required for type=dec",
                    section=section.name, field="start_value", line=section.line,
                ))
            elif start is not None and not _is_num(start):
                hits.append(RuleHit(
                    rule="XL042", severity="P1",
                    message=f"start_value must be numeric, got '{start}'",
                    section=section.name, field="start_value", line=section.line_of("start_value"),
                ))
            on_value = _value(section, "on_value")
            if on_value:
                _pairs, errors = parse_pairs(on_value)
                if errors:
                    hits.append(RuleHit(
                        rule="XL040", severity="P1",
                        message="on_value: malformed list: " + "; ".join(errors),
                        section=section.name, field="on_value", line=section.line_of("on_value"), snippet=on_value,
                    ))

        # sr_teleport.
        if scheme == "sr_teleport":
            pairs = []
            for i in range(1, 11):
                point = _value(section, f"point{i}")
                look = _value(section, f"look{i}")
                prob = _value(section, f"prob{i}")
                if point is None or look is None:
                    break
                pairs.append((i, point, look, prob))
            if not pairs:
                hits.append(RuleHit(
                    rule="XL043", severity="P0",
                    message="sr_teleport has no point1/look1 pair; set_scheme aborts",
                    section=section.name, field="point1", line=section.line,
                ))
            else:
                last = pairs[-1][0]
                for i in range(1, last + 2):
                    if _value(section, f"point{i}") is not None and i > last:
                        hits.append(RuleHit(
                            rule="XL043", severity="P1",
                            message=f"point{i} is ignored: point/look chain stops at {last}",
                            section=section.name, field=f"point{i}", line=section.line_of(f"point{i}"),
                        ))
                        break
                for i, _point, _look, prob in pairs:
                    if prob is not None and not _is_num(prob):
                        hits.append(RuleHit(
                            rule="XL043", severity="P1",
                            message=f"prob{i} must be numeric, got '{prob}'",
                            section=section.name, field=f"prob{i}", line=section.line_of(f"prob{i}"),
                        ))
            timeout = _value(section, "timeout")
            if timeout is not None and not _is_num(timeout):
                hits.append(RuleHit(
                    rule="XL043", severity="P1",
                    message=f"timeout must be numeric, got '{timeout}'",
                    section=section.name, field="timeout", line=section.line_of("timeout"),
                ))

        # mob_camp.
        if scheme == "mob_camp":
            look = _value(section, "path_look")
            if not look:
                hits.append(RuleHit(
                    rule="XL044", severity="P0",
                    message="mob_camp requires path_look; set_scheme aborts without it",
                    section=section.name, field="path_look", line=section.line,
                ))
            min_r = _num(_value(section, "home_min_radius"))
            max_r = _num(_value(section, "home_max_radius"))
            if min_r is not None and max_r is not None and min_r > max_r:
                hits.append(RuleHit(
                    rule="XL044", severity="P0",
                    message=f"home_min_radius ({min_r:g}) > home_max_radius ({max_r:g})",
                    section=section.name, field="home_min_radius", line=section.line_of("home_min_radius"),
                    explanation="mob_camp.set_scheme aborts on this.",
                ))

        # camper.
        if scheme == "camper":
            sniper = _bool(_value(section, "sniper"))
            no_retreat = _bool(_value(section, "no_retreat"))
            if sniper and no_retreat:
                hits.append(RuleHit(
                    rule="XL045", severity="P0",
                    message="sniper=true and no_retreat=true are mutually exclusive",
                    section=section.name, field="no_retreat", line=section.line_of("no_retreat"),
                    explanation="xr_camper.set_scheme aborts with 'No_retreat not available for SNIPER'.",
                ))

        # ph_sound.
        if scheme == "ph_sound":
            min_idle = _num(_value(section, "min_idle"))
            max_idle = _num(_value(section, "max_idle"))
            if min_idle is not None and max_idle is not None and min_idle > max_idle:
                hits.append(RuleHit(
                    rule="XL046", severity="P0",
                    message=f"min_idle ({min_idle:g}) > max_idle ({max_idle:g})",
                    section=section.name, field="min_idle", line=section.line_of("min_idle"),
                    explanation="ph_sound.set_scheme aborts with 'invalid time range'.",
                ))
            if not _value(section, "snd") and not _value(section, "type"):
                hits.append(RuleHit(
                    rule="XL046", severity="P1",
                    message="ph_sound has no snd/type; the source will be silent",
                    section=section.name, field="snd", line=section.line,
                ))

        # ph_force.
        if scheme == "ph_force":
            force = _num(_value(section, "force"))
            time = _num(_value(section, "time"))
            if force is not None and force <= 0:
                hits.append(RuleHit(
                    rule="XL047", severity="P0",
                    message=f"force must be > 0, got {force:g}",
                    section=section.name, field="force", line=section.line_of("force"),
                    explanation="ph_appforce.set_scheme aborts on invalid force.",
                ))
            if time is not None and time <= 0:
                hits.append(RuleHit(
                    rule="XL047", severity="P0",
                    message=f"time must be > 0, got {time:g}",
                    section=section.name, field="time", line=section.line_of("time"),
                    explanation="ph_appforce.set_scheme aborts on invalid time.",
                ))
            if not _value(section, "point"):
                hits.append(RuleHit(
                    rule="XL047", severity="P0",
                    message="ph_force requires a non-empty point path",
                    section=section.name, field="point", line=section.line,
                ))

        # ph_code.
        if scheme == "ph_code":
            code = _value(section, "code")
            checks = [e for e in section.entries if e.key_lower.startswith("on_check_code")]
            if not code and not checks:
                hits.append(RuleHit(
                    rule="XL048", severity="P1",
                    message="ph_code has neither code nor on_check_codeN",
                    section=section.name, field="code", line=section.line,
                ))
            if code is not None and _num(code) is None and not checks:
                hits.append(RuleHit(
                    rule="XL048", severity="P1",
                    message=f"code must be numeric, got '{code}'",
                    section=section.name, field="code", line=section.line_of("code"),
                ))
            if _value(section, "on_code") and not code:
                hits.append(RuleHit(
                    rule="XL048", severity="P2",
                    message="on_code is ignored without code",
                    section=section.name, field="on_code", line=section.line_of("on_code"),
                ))

        # sr_sound.
        if scheme == "sr_sound":
            if not _value(section, "snd") and not _value(section, "type"):
                hits.append(RuleHit(
                    rule="XL049", severity="P0",
                    message="sr_sound requires snd or type; set_scheme aborts with no sounds",
                    section=section.name, field="snd", line=section.line,
                ))
            play_at_actor = _bool(_value(section, "play_at_actor"))
            position = (_value(section, "position") or "").strip()
            if play_at_actor and position and position.lower() != "random":
                hits.append(RuleHit(
                    rule="XL049", severity="P0",
                    message="play_at_actor=true cannot be combined with a position path",
                    section=section.name, field="position", line=section.line_of("position"),
                    explanation="sr_sound.set_scheme aborts with 'Can't define play sound at actor and path'.",
                ))

        # ph_door bool fields.
        if scheme == "ph_door":
            for field in ("closed", "locked", "no_force", "show_tips"):
                value = _value(section, field)
                if value is not None and _bool(value) is None:
                    hits.append(RuleHit(
                        rule="XL050", severity="P1",
                        message=f"{field} must be boolean, got '{value}'",
                        section=section.name, field=field, line=section.line_of(field),
                    ))

        # ph_gate locking.
        if scheme == "ph_gate":
            locking = (_value(section, "locking") or "none").strip()
            if locking not in ("soft", "hard", "none"):
                hits.append(RuleHit(
                    rule="XL051", severity="P2",
                    message=f"locking '{locking}' is not soft/hard/none; treated as none",
                    section=section.name, field="locking", line=section.line_of("locking"),
                ))

        # ph_oscillate numeric sanity.
        if scheme == "ph_oscillate":
            for field in ("period", "force"):
                value = _num(_value(section, field))
                if value is not None and value <= 0:
                    hits.append(RuleHit(
                        rule="XL052", severity="P1",
                        message=f"{field} should be > 0, got {value:g}",
                        section=section.name, field=field, line=section.line_of(field),
                    ))

        # ph_car: usable and path_walk are two different modes.
        if scheme == "ph_car":
            if _value(section, "usable") and _value(section, "path_walk"):
                hits.append(RuleHit(
                    rule="XL053", severity="P2",
                    message="usable and path_walk are set together; set_scheme chooses usable mode and ignores path_walk",
                    section=section.name, field="usable", line=section.line_of("usable"),
                ))

        # sr_psy_antenna ranges.
        if scheme == "sr_psy_antenna":
            for field in ("eff_intensity", "hit_intensity", "phantom_prob"):
                value = _num(_value(section, field))
                if value is not None and not (0 <= value <= 10000):
                    hits.append(RuleHit(
                        rule="XL054", severity="P2",
                        message=f"{field} {value:g} is outside 0..10000 (0..100 after *0.01)",
                        section=section.name, field=field, line=section.line_of(field),
                    ))

    return hits
