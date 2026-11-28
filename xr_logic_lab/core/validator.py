"""Static validation rules for XR Logic LTX files.

Rules implemented in this first slice: XL001, XL003, XL004, XL007,
XL013, XL014, XL016, XL017, XL018, XL019, XL020, XL024, XL030.
See docs/xr_logic/11_validation.md for the full rulebook.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .condlist import Clause, Infop, parse_condlist, split_pipe_condlist, split_two_prefixes
from .graph import build_graph
from .ltx import LtxFile, Section, parse_file, parse_text
from .paths import is_path_field, path_exists
from .registry import Registry, load_registry
from .resolve import resolve_logic_file
from .resources import ResourceIndex, check_resources
from .scheme_rules import validate_scheme_sections

# Field groups from xr_logic.cfg_get_switch_conditions.
NUMBER_FIELDS = (
    "on_actor_dist_le",
    "on_actor_dist_le_nvis",
    "on_actor_dist_ge",
    "on_actor_dist_ge_nvis",
    "on_timer",
    "on_game_timer",
)
STRING_FIELDS = (
    "on_signal",
    "on_actor_in_zone",
    "on_actor_not_in_zone",
)
COND_FIELDS = (
    "on_info",
    "on_actor_inside",
    "on_actor_outside",
)
TWO_STRING_FIELDS = (
    "on_npc_in_zone",
    "on_npc_not_in_zone",
)
ALL_SWITCH_FIELDS = NUMBER_FIELDS + STRING_FIELDS + COND_FIELDS + TWO_STRING_FIELDS

# Scheme-specific condlist fields that are not part of cfg_get_switch_conditions.
SCHEME_COND_FIELDS = {
    "on_use": "condlist",
    "on_press": "condlist",
    "on_code": "condlist",
    "on_check_code": "prefix|condlist",
}

LOGIC_OVERRIDE_FIELDS = {
    "heli_hunter",
    "combat_ignore_cond",
    "combat_ignore_keep_when_attacked",
    "combat_type",
    "on_combat",
    "companion_enabled",
    "no_loot",
    "soundgroup",
}

# Non-active helper sections that intentionally use a scheme-like prefix.
SUB_SECTION_PREFIXES = {
    "danger_condition",
    "meet",
    "combat_ignore",
    "trader",
    "wounded",
    "abuse",
    "on_hit",
    "on_death",
    "on_combat",
    "on_use",
}

# Generic events wired by xr_logic.enable_generic_schemes for each stype.
GENERIC_EVENTS = {
    "on_hit": {"stype_stalker", "stype_mobile", "stype_item", "stype_heli"},
    "on_death": {"stype_stalker", "stype_mobile"},
    "on_use": {"stype_stalker"},
    "on_combat": {"stype_stalker", "stype_mobile"},
    "on_trade": {"stype_mobile"},
}


@dataclass
class Diagnostic:
    rule: str
    severity: str
    message: str
    file: str = ""
    line: int = 0
    section: str = ""
    field: str = ""
    explanation: str = ""
    snippet: str = ""
    fix_hint: str = ""

    def format(self) -> str:
        where = self.file or "<memory>"
        if self.line:
            where += f":{self.line}"
        tail = f" [{self.section}.{self.field}]" if self.section else ""
        return f"{self.severity} {self.rule} {where}{tail}: {self.message}"


def scheme_of(section: str) -> str:
    value = re.sub(r"\d", "", section)
    return value.split("@", 1)[0]


def base_and_index(key: str) -> tuple[str, int]:
    match = re.match(r"^(.*?)(\d*)$", key)
    if not match:
        return key, 1
    base, suffix = match.group(1), match.group(2)
    return base, int(suffix) if suffix else 1


def targets(clauses: list[Clause]) -> list[Clause]:
    return [c for c in clauses if c.target]


def parse_transition(raw: str, field: str) -> list[Clause]:
    if field in TWO_STRING_FIELDS:
        _first, _second, rest = split_two_prefixes(raw)
        return parse_condlist(rest)
    if field in NUMBER_FIELDS or field in STRING_FIELDS:
        _prefix, rest = split_pipe_condlist(raw)
        return parse_condlist(rest)
    if field == "on_check_code":
        _prefix, rest = split_pipe_condlist(raw)
        return parse_condlist(rest)
    return parse_condlist(raw)


def check_function(infop: Infop, conditions: set[str], effects: set[str], diag: list[Diagnostic], *, clause: Clause, file: str, section: Section, field: str, source: str) -> None:
    if not infop.func:
        return
    known = conditions if infop in clause.checks else effects
    if infop.func not in known:
        which = "xr_conditions" if infop in clause.checks else "xr_effects"
        diag.append(Diagnostic(
            rule="XL014",
            severity="P1",
            file=file,
            line=section.line_of(field),
            section=section.name,
            field=field,
            message=f"function '{infop.func}' is not defined in {which}.script",
            explanation="pick_section_from_condlist aborts when a referenced condition/effect is missing.",
            snippet=source,
            fix_hint=f"Add {infop.func} to {which} or fix the name.",
        ))


def validate_model(ltx: LtxFile, registry: Registry, conditions: set[str], effects: set[str], *, file_label: str | None = None, known_paths: set[str] | None = None, resources: ResourceIndex | None = None, gulag_paths: bool = False, check_reachability: bool = True) -> list[Diagnostic]:
    diag: list[Diagnostic] = []
    file = file_label or str(ltx.path)
    section_map = ltx.section_map

    def section_exists(name: str) -> bool:
        return name.lower() in section_map or name.lower() in ("nil", "never")

    logic = ltx.section("logic")
    active_scheme = None
    active_section = None

    if logic is not None:
        active_raw = logic.value("active")
        if not active_raw and (logic.value("info_enable") is not None or logic.value("no_bind") is not None):
            # Lamp/car helper sections: [logic] exists but is not XR Logic.
            logic = None
        if logic is None:
            pass
        elif not active_raw:
            diag.append(Diagnostic(
                rule="XL003", severity="P0", file=file, line=logic.line,
                section="logic", field="active",
                message="[logic] exists but has no 'active' field",
                explanation="determine_section_to_activate aborts when 'active' is missing.",
            ))
        else:
            clauses = parse_condlist(active_raw)
            if not clauses:
                diag.append(Diagnostic(
                    rule="XL019", severity="P0", file=file, line=logic.line_of("active"),
                    section="logic", field="active", message="active is empty",
                ))
            else:
                last = clauses[-1]
                if len(clauses) > 1 or last.has_checks:
                    if last.has_checks:
                        diag.append(Diagnostic(
                            rule="XL019", severity="P0", file=file, line=logic.line_of("active"),
                            section="logic", field="active",
                            message="active has no conditionless else clause",
                            explanation="determine_section_to_activate aborts if no branch matches.",
                            snippet=active_raw,
                            fix_hint="Add a final bare section, e.g. 'active = {+flag} a, b'.",
                        ))
                for clause in clauses:
                    for err in clause.errors:
                        rule = "XL016" if "probability" in err else ("XL017" if "not allowed in effects" in err else "XL024")
                        severity = "P1" if rule in ("XL016", "XL017") else "P0"
                        diag.append(Diagnostic(
                            rule=rule, severity=severity, file=file, line=logic.line_of("active"),
                            section="logic", field="active", message=err, snippet=clause.raw,
                        ))
                    if clause.target and clause.target.lower() not in ("nil", "never"):
                        if not section_exists(clause.target):
                            diag.append(Diagnostic(
                                rule="XL003", severity="P0", file=file, line=logic.line_of("active"),
                                section="logic", field="active",
                                message=f"active target '{clause.target}' does not exist",
                                snippet=clause.raw,
                            ))
                last_target = last.target if last else ""
                if not last_target:
                    diag.append(Diagnostic(
                        rule="XL019", severity="P0", file=file, line=logic.line_of("active"),
                        section="logic", field="active",
                        message="active's else branch has an empty target",
                        explanation="activate_by_section('') aborts because the section does not exist.",
                        snippet=active_raw,
                    ))
                elif last_target.lower() not in ("nil", "never"):
                    active_section = last_target
                    active_scheme = scheme_of(last_target)
                    if active_scheme not in registry.schemes:
                        diag.append(Diagnostic(
                            rule="XL004", severity="P0", file=file, line=logic.line_of("active"),
                            section="logic", field="active",
                            message=f"scheme '{active_scheme}' is not registered in modules.script",
                            explanation="activate_by_section aborts when schemes[scheme] is nil.",
                            snippet=active_raw,
                        ))
                    else:
                        spec = registry.schemes[active_scheme]
                        if not spec.exists:
                            diag.append(Diagnostic(
                                rule="XL001", severity="P0", file=file, line=logic.line_of("active"),
                                section="logic", field="active",
                                message=f"scheme '{active_scheme}' points to missing file {spec.file}.script",
                            ))
                        else:
                            if not spec.has_set_scheme:
                                diag.append(Diagnostic(
                                    rule="XL017", severity="P0", file=file, line=logic.line_of("active"),
                                    section="logic", field="active",
                                    message=f"scheme '{active_scheme}' has no set_scheme(); activate_by_section will fail",
                                ))
                            if not spec.has_add_to_binder:
                                diag.append(Diagnostic(
                                    rule="XL017", severity="P1", file=file, line=logic.line_of("active"),
                                    section="logic", field="active",
                                    message=f"scheme '{active_scheme}' has no add_to_binder(); no action/evaluator wiring",
                                ))
                            if not any(m in spec.methods for m in ("execute", "update", "activate_scheme", "reset_scheme")):
                                diag.append(Diagnostic(
                                    rule="XL025", severity="P2", file=file, line=logic.line_of("active"),
                                    section="logic", field="active",
                                    message=f"scheme '{active_scheme}' has no execute/update/activate_scheme; it may never advance",
                                    explanation="Static approximation: some schemes are event-driven and do not need a periodic method.",
                                ))
        if logic is not None and active_scheme in registry.schemes:
            spec = registry.schemes[active_scheme]
            for event, allowed in GENERIC_EVENTS.items():
                if logic.value(event) is None:
                    continue
                if spec.stype not in allowed:
                    diag.append(Diagnostic(
                        rule="XL026", severity="P1", file=file, line=logic.line_of(event),
                        section="logic", field=event,
                        message=f"'{event}' is not wired for {spec.stype}; enable_generic_schemes does not read it",
                        explanation="Generic events are configured per stype. For this object kind the field is silently ignored.",
                        snippet=logic.value(event) or "",
                        fix_hint="Move the logic into a supported event (on_hit for items/heli) or handle it in Lua.",
                    ))
            if registry.action_names:
                for name in sorted(spec.action_ids):
                    if name not in registry.action_names:
                        diag.append(Diagnostic(
                            rule="XL027", severity="P1", file=file, line=logic.line_of("active"),
                            section="logic", field="active",
                            message=f"scheme references undefined action id xr_actions_id.{name}",
                            explanation="The scheme's add_to_binder registers an action id that xr_actions_id.script never defines.",
                        ))
            if registry.evaluator_names:
                for name in sorted(spec.evaluator_ids):
                    if name not in registry.evaluator_names:
                        diag.append(Diagnostic(
                            rule="XL027", severity="P1", file=file, line=logic.line_of("active"),
                            section="logic", field="active",
                            message=f"scheme references undefined evaluator id xr_evaluators_id.{name}",
                            explanation="The scheme's add_to_binder registers an evaluator id that xr_evaluators_id.script never defines.",
                        ))
        # Common mistake: override fields in [logic] instead of the state section.
        if logic is not None:
            for key in LOGIC_OVERRIDE_FIELDS:
                if logic.value(key) is not None:
                    diag.append(Diagnostic(
                        rule="XL009", severity="P1", file=file, line=logic.line_of(key),
                        section="logic", field=key,
                        message=f"'{key}' is in [logic], but cfg_get_overrides reads it from the active state section",
                        explanation="The value will not be applied unless it is duplicated in the active section.",
                    ))
            if logic.value("on_info") is not None:
                diag.append(Diagnostic(
                    rule="XL009", severity="P2", file=file, line=logic.line_of("on_info"),
                    section="logic", field="on_info",
                    message="on_info in [logic] is not read by xr_logic",
                    explanation="Only active/transition fields are read from [logic]; on_info belongs to a state section.",
                ))

    # Per-section checks.
    for section in ltx.sections:
        if section.name_lower in ("logic", "smart_terrain", "spawner", "spawn"):
            continue
        scheme = scheme_of(section.name)
        if scheme == "nil":
            continue
        if scheme not in registry.schemes:
            # Sub-sections such as danger_condition@x are not active schemes.
            if "@" in section.name or scheme in SUB_SECTION_PREFIXES:
                continue
            # Only flag sections that actually look like a state section.
            state_markers = {
                e.key_lower for e in section.entries
                if e.key_lower.startswith("on_") or e.key_lower in {
                    "path_walk", "path_look", "path_main", "path_home", "path_rest",
                    "center_point", "anim", "anim_global", "snd", "closed", "locked",
                    "start_value", "name", "point", "look", "joint", "period", "force",
                }
            }
            if not state_markers:
                continue
            diag.append(Diagnostic(
                rule="XL004", severity="P2", file=file, line=section.line,
                section=section.name, message=f"section prefix '{scheme}' is not a registered scheme",
                explanation="If this is a state section, get_scheme_by_section must resolve to a registered scheme.",
            ))
            continue
        spec = registry.schemes[scheme]
        # Duplicate keys in one section: CInifile behavior depends on parser
        # internals, and a duplicate is almost always an editing accident.
        seen_keys: dict[str, int] = {}
        for entry in section.entries:
            key = entry.key_lower
            if key in seen_keys:
                diag.append(Diagnostic(
                    rule="XL010", severity="P2", file=file, line=entry.line,
                    section=section.name, field=entry.key,
                    message=f"duplicate key '{entry.key}' (first at line {seen_keys[key]})",
                ))
            else:
                seen_keys[key] = entry.line
        if known_paths is not None:
            for entry in section.entries:
                if not is_path_field(entry.key) or not entry.value.strip():
                    continue
                if not path_exists(entry.value.strip(), known_paths, min_suffix=3 if gulag_paths else 5):
                    diag.append(Diagnostic(
                        rule="XL059", severity="P1", file=file, line=entry.line,
                        section=section.name, field=entry.key,
                        message=f"patrol path '{entry.value.strip()}' is not in all.spawn or the supplied path list",
                        explanation="Path existence is checked against all.spawn chunk 3 and, optionally, an external JSON list.",
                    ))
        if spec.exists:
            resolved = ltx.resolve(section.name)
            for name, field in spec.required_fields.items():
                if name not in resolved:
                    diag.append(Diagnostic(
                        rule="XL007", severity="P1", file=file, line=section.line,
                        section=section.name, field=name,
                        message=f"required field '{name}' is missing",
                        explanation=f"{spec.file}.set_scheme reads it with mandatory=true and calls abort.",
                    ))
            for name, field in spec.fields.items():
                if name not in resolved:
                    continue
                value = resolved[name].strip().lower()
                if field.kind in ("cfg_get_bool",):
                    if value not in ("true", "false", "1", "0", "yes", "no"):
                        diag.append(Diagnostic(
                            rule="XL057", severity="P1", file=file, line=section.line_of(name),
                            section=section.name, field=name,
                            message=f"expected boolean, got '{resolved[name]}'",
                            explanation=f"{spec.file}.set_scheme reads it with {field.kind}.",
                        ))
                elif field.kind in ("cfg_get_number", "cfg_get_float"):
                    try:
                        float(resolved[name].replace(",", "."))
                    except ValueError:
                        diag.append(Diagnostic(
                            rule="XL057", severity="P1", file=file, line=section.line_of(name),
                            section=section.name, field=name,
                            message=f"expected number, got '{resolved[name]}'",
                            explanation=f"{spec.file}.set_scheme reads it with {field.kind}.",
                        ))
        # Transition numbering: on_info, on_info2, ... must be contiguous.
        present: dict[str, set[int]] = {}
        for entry in section.entries:
            base, index = base_and_index(entry.key_lower)
            if base in ALL_SWITCH_FIELDS or base in SCHEME_COND_FIELDS:
                present.setdefault(base, set()).add(index)
        for base, indexes in present.items():
            missing = [i for i in range(1, max(indexes) + 1) if i not in indexes]
            if missing:
                diag.append(Diagnostic(
                    rule="XL018", severity="P1", file=file, line=section.line,
                    section=section.name, field=base,
                    message=f"non-contiguous {base} numbering; missing {missing}",
                    explanation="cfg_get_switch_conditions stops at the first missing suffix, so later fields are ignored.",
                ))
        # Parse each transition and validate targets/functions.
        for entry in section.entries:
            key = entry.key_lower
            base, _index = base_and_index(key)
            if base not in ALL_SWITCH_FIELDS and base not in SCHEME_COND_FIELDS:
                continue
            field = base
            raw = entry.value
            if base in NUMBER_FIELDS:
                prefix, rest = split_pipe_condlist(raw)
                if prefix is None or not re.fullmatch(r"-?\d+(?:\.\d+)?", prefix):
                    diag.append(Diagnostic(
                        rule="XL030", severity="P1", file=file, line=entry.line,
                        section=section.name, field=entry.key,
                        message=f"{base} requires a numeric prefix, got '{prefix or ''}'",
                    ))
                clauses = parse_condlist(rest)
            elif base in STRING_FIELDS or base == "on_check_code":
                _prefix, rest = split_pipe_condlist(raw)
                clauses = parse_condlist(rest)
            elif base in TWO_STRING_FIELDS:
                _a, _b, rest = split_two_prefixes(raw)
                clauses = parse_condlist(rest)
            else:
                clauses = parse_condlist(raw)

            for clause in clauses:
                for err in clause.errors:
                    rule = "XL016" if "probability" in err else ("XL017" if "not allowed in effects" in err else "XL024")
                    diag.append(Diagnostic(
                        rule=rule, severity="P1", file=file, line=entry.line,
                        section=section.name, field=entry.key, message=err, snippet=clause.raw,
                    ))
                if clause.target and clause.target.lower() not in ("nil", "never"):
                    if clause.target.lower() == section.name_lower and clause.sets:
                        diag.append(Diagnostic(
                            rule="XL021", severity="P2", file=file, line=entry.line,
                            section=section.name, field=entry.key,
                            message="transition to the current section with effects; effects repeat every update",
                            snippet=clause.raw,
                            fix_hint="Add a one-shot flag or remove the effect if it is not idempotent.",
                        ))
                    if not section_exists(clause.target):
                        diag.append(Diagnostic(
                            rule="XL013", severity="P1", file=file, line=entry.line,
                            section=section.name, field=entry.key,
                            message=f"target section '{clause.target}' does not exist",
                            snippet=clause.raw,
                        ))
                for infop in clause.checks:
                    check_function(infop, conditions, effects, diag, clause=clause, file=file, section=section, field=entry.key, source=clause.raw)
                for infop in clause.sets:
                    check_function(infop, conditions, effects, diag, clause=clause, file=file, section=section, field=entry.key, source=clause.raw)
                if clause.is_never and not clause.sets:
                    diag.append(Diagnostic(
                        rule="XL020", severity="P2", file=file, line=entry.line,
                        section=section.name, field=entry.key,
                        message="'never' has no effects and does nothing",
                        snippet=clause.raw,
                    ))

    # Scheme-specific formats (meet/wounded/sr_timer/ph_*/...).
    for hit in validate_scheme_sections(ltx, registry):
        diag.append(Diagnostic(
            rule=hit.rule,
            severity=hit.severity,
            file=file,
            line=hit.line,
            section=hit.section,
            field=hit.field,
            message=hit.message,
            explanation=hit.explanation,
            snippet=hit.snippet,
            fix_hint=hit.fix_hint,
        ))

    if resources is not None:
        for rule, severity, section, line, message in check_resources(ltx, registry, resources):
            diag.append(Diagnostic(
                rule=rule, severity=severity, file=file, line=line,
                section=section, message=message,
                explanation="The referenced name is not present in the current resource index.",
            ))

    # Reachability is intentionally P2: Lua can switch sections directly,
    # and cfg/dynamic LTX are not resolved here.
    if check_reachability and logic is not None and logic.value("active") and logic.value("active").strip().lower() != "nil":
        graph = build_graph(ltx, registry)
        for name in graph.unreachable:
            node = graph.nodes.get(name.lower())
            scheme = node.scheme if node else ""
            helper = scheme in {
                "meet", "combat_ignore", "wounded", "abuse", "danger_condition",
                "actor_dialogs", "trader", "ai_ladders", "ai_tradings",
                "follower_agree", "trade_agree", "olr_hideout",
            }
            message = "state section is not reachable from [logic] in the static graph"
            if helper:
                message = (
                    f"секция [{name}] не используется: на неё не ссылаются ни [logic], "
                    f"ни активные state-секции"
                )
            diag.append(Diagnostic(
                rule="XL035", severity="P2", file=file, line=node.line if node else 0,
                section=name, field="",
                message=message,
                explanation=(
                    "Для helper-секций проверяются поля meet/danger/combat_ignore/wounded/abuse/"
                    "on_hit/on_death/on_use/on_combat. Секция может быть достижима из Lua, "
                    "cfg или динамически, поэтому это P2."
                ),
                fix_hint=(
                    f"Добавьте ссылку на [{name}] в [logic] или активную state-секцию "
                    f"(например `{scheme} = {name}`) либо удалите секцию."
                    if helper else
                    "Проверьте, вызывается ли секция из Lua/cfg; если нет — удалите или свяжите переходом."
                ),
            ))

    return diag


def validate_file(gamedata: Path, path: Path, registry: Registry | None = None, conditions: set[str] | None = None, effects: set[str] | None = None, *, known_paths: set[str] | None = None, resources: ResourceIndex | None = None, gulag_paths: bool = False, check_reachability: bool = True) -> list[Diagnostic]:
    from .registry import load_condlist_functions

    registry = registry or load_registry(gamedata)
    if conditions is None or effects is None:
        conditions, effects = load_condlist_functions(gamedata)
    ltx = parse_file(path)
    label = str(path.relative_to(gamedata)) if path.is_relative_to(gamedata) else str(path)
    resolved, cfg_path = resolve_logic_file(gamedata, ltx)
    if cfg_path is not None and not cfg_path.is_file():
        return [Diagnostic(
            rule="XL058", severity="P0", file=label, line=ltx.section("logic").line if ltx.section("logic") else 0,
            section="logic", field="cfg",
            message=f"cfg target does not exist: {cfg_path}",
            explanation="configure_schemes recursively opens cfg and will fail if the file is missing.",
        )]
    if resolved is not ltx:
        label = f"{label} -> {cfg_path}"
    return validate_model(resolved, registry, conditions, effects, file_label=label, known_paths=known_paths, resources=resources, gulag_paths=gulag_paths, check_reachability=check_reachability)


def validate_text(gamedata: Path, text: str, *, filename: str = "<memory>", registry: Registry | None = None, known_paths: set[str] | None = None, resources: ResourceIndex | None = None, gulag_paths: bool = False, check_reachability: bool = True) -> list[Diagnostic]:
    from .registry import load_condlist_functions

    registry = registry or load_registry(gamedata)
    conditions, effects = load_condlist_functions(gamedata)
    ltx = parse_text(text)
    resolved, cfg_path = resolve_logic_file(gamedata, ltx)
    if cfg_path is not None and not cfg_path.is_file():
        return [Diagnostic(
            rule="XL058", severity="P0", file=filename,
            line=ltx.section("logic").line if ltx.section("logic") else 0,
            section="logic", field="cfg",
            message=f"cfg target does not exist: {cfg_path}",
        )]
    label = filename
    if cfg_path is not None and resolved is not ltx:
        try:
            label = f"{filename} -> {cfg_path.relative_to(gamedata).as_posix()}"
        except ValueError:
            label = f"{filename} -> {cfg_path}"
    return validate_model(resolved, registry, conditions, effects, file_label=label, known_paths=known_paths, resources=resources, gulag_paths=gulag_paths, check_reachability=check_reachability)
