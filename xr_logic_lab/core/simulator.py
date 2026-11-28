"""Deterministic simulator for XR Logic section transitions.

It models the parts of `xr_logic.try_switch_to_another_section` and
`pick_section_from_condlist` that can be evaluated without the game:
infoportions, signals, timers, distance, zones and a small set of known
condition/effect functions. Unknown functions are reported and treated as
"cannot decide" (the clause does not match), never as a silent false.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from .condlist import Clause, Infop, parse_condlist, split_pipe_condlist, split_two_prefixes
from .ltx import LtxFile, Section, parse_file
from .resolve import resolve_logic_file

SWITCH_FIELDS = (
    "on_actor_dist_le",
    "on_actor_dist_le_nvis",
    "on_actor_dist_ge",
    "on_actor_dist_ge_nvis",
    "on_signal",
    "on_info",
    "on_timer",
    "on_game_timer",
    "on_actor_in_zone",
    "on_actor_not_in_zone",
    "on_actor_inside",
    "on_actor_outside",
    "on_npc_in_zone",
    "on_npc_not_in_zone",
)
NUMBER_FIELDS = {
    "on_actor_dist_le",
    "on_actor_dist_le_nvis",
    "on_actor_dist_ge",
    "on_actor_dist_ge_nvis",
    "on_timer",
    "on_game_timer",
}
STRING_FIELDS = {"on_signal", "on_actor_in_zone", "on_actor_not_in_zone"}
TWO_STRING_FIELDS = {"on_npc_in_zone", "on_npc_not_in_zone"}


@dataclass
class SimState:
    section: str | None = None
    scheme: str | None = None
    infos: set[str] = field(default_factory=set)
    signals: set[str] = field(default_factory=set)
    items: set[str] = field(default_factory=set)
    zones: set[str] = field(default_factory=set)
    npc_zones: set[str] = field(default_factory=set)
    inside: bool = False
    counters: dict[str, int] = field(default_factory=dict)
    dist: float = 10.0
    see_actor: bool = True
    actor_alive: bool = True
    is_day: bool = True
    now: int = 0
    game_now: int = 0
    activation_time: int = 0
    activation_game_time: int = 0


@dataclass
class Transition:
    field: str
    index: int
    raw: str
    clauses: list[Clause]
    line: int
    prefix: str | None = None
    prefix2: str | None = None


@dataclass
class TraceEvent:
    time: int
    section: str | None
    field: str
    outcome: str  # matched / skipped / no-match / switched / effects-only / unknown
    detail: str = ""
    clause: Clause | None = None
    target: str | None = None
    effects: list[str] = field(default_factory=list)


@dataclass
class SimulationResult:
    initial_section: str | None
    state: SimState
    events: list[TraceEvent]
    warnings: list[str] = field(default_factory=list)


def _base_and_index(key: str) -> tuple[str, int]:
    import re

    match = re.match(r"^(.*?)(\d*)$", key)
    if not match:
        return key, 1
    base, suffix = match.group(1), match.group(2)
    return base, int(suffix) if suffix else 1


def _parse_transition(field: str, index: int, raw: str, line: int) -> Transition:
    prefix = None
    prefix2 = None
    body = raw
    if field in TWO_STRING_FIELDS:
        prefix, prefix2, body = split_two_prefixes(raw)
    elif field in NUMBER_FIELDS or field in STRING_FIELDS:
        prefix, body = split_pipe_condlist(raw)
    return Transition(field=field, index=index, raw=raw, clauses=parse_condlist(body), line=line, prefix=prefix, prefix2=prefix2)


class Simulator:
    def __init__(self, ltx: LtxFile, state: SimState | None = None, *, seed: int = 1):
        self.ltx = ltx
        self.state = state or SimState()
        self.rng = random.Random(seed)
        self.warnings: list[str] = []
        self.events: list[TraceEvent] = []
        self.logic = ltx.section("logic")

    # ------------------------------------------------------------------
    # Initial activation
    # ------------------------------------------------------------------
    def initial_section(self) -> str | None:
        if self.logic is None:
            return None
        raw = self.logic.value("active")
        if not raw:
            self.warnings.append("[logic] has no active field")
            return None
        clauses = parse_condlist(raw)
        clause = self._pick(clauses)
        if clause is None:
            self.warnings.append("active condlist has no matching clause")
            return None
        if clause.target == "":
            self.warnings.append("active clause has empty target")
            return None
        if clause.target.lower() == "nil":
            return None
        self.state.section = clause.target
        self.state.scheme = self._scheme_of(clause.target)
        self.state.activation_time = self.state.now
        self.state.activation_game_time = self.state.game_now
        self.events.append(TraceEvent(
            time=self.state.now,
            section=self.state.section,
            field="active",
            outcome="activated",
            detail=f"from '{raw}'",
            clause=clause,
            target=clause.target,
            effects=[e.describe() for e in clause.sets],
        ))
        return self.state.section

    @staticmethod
    def _scheme_of(section: str) -> str:
        import re

        value = re.sub(r"\d", "", section)
        return value.split("@", 1)[0]

    # ------------------------------------------------------------------
    # Transition collection
    # ------------------------------------------------------------------
    def transitions(self, section_name: str) -> list[Transition]:
        section = self.ltx.section(section_name)
        if section is None:
            return []
        found: list[Transition] = []
        for entry in section.entries:
            base, index = _base_and_index(entry.key_lower)
            if base not in SWITCH_FIELDS:
                continue
            found.append(_parse_transition(base, index, entry.value, entry.line))
        # xr_logic.cfg_get_switch_conditions reads fields in this order;
        # within one field, suffix order is 1,2,3...
        order = {name: i for i, name in enumerate(SWITCH_FIELDS)}
        found.sort(key=lambda t: (order.get(t.field, 999), t.index))
        return found

    # ------------------------------------------------------------------
    # Conditions and effects
    # ------------------------------------------------------------------
    def _condition(self, infop: Infop) -> bool | None:
        if infop.func is None:
            return infop.name in self.state.infos
        name = infop.func
        p = infop.params
        s = self.state
        try:
            if name == "dist_to_actor_le":
                return s.dist <= float(p[0])
            if name == "dist_to_actor_ge":
                return s.dist >= float(p[0])
            if name == "actor_alive":
                return s.actor_alive
            if name == "actor_dead":
                return not s.actor_alive
            if name == "see_actor":
                return s.see_actor
            if name == "is_day":
                return s.is_day
            if name == "time_period":
                return str(p[0]).lower() == ("day" if s.is_day else "night")
            if name == "actor_has_item":
                return str(p[0]) in s.items
            if name in ("talking", "talking_or_tutor"):
                return "talking" in s.infos
            if name == "trading":
                return "trading" in s.infos
            if name == "trade_exchanged":
                return "trade_exchanged" in s.infos
            if name == "actor_in_zone":
                return str(p[0]) in s.zones
            if name == "actor_out_zone":
                return str(p[0]) not in s.zones
            if name == "one_obj_in_zone":
                return str(p[1]) in s.zones if len(p) > 1 else None
            if name == "obj_in_zone":
                return str(p[1]) in s.zones if len(p) > 1 else None
            if name == "counter_greater":
                return s.counters.get(str(p[0]), 0) > int(p[1])
            if name == "signal":
                return str(p[0]) in s.signals
            if name == "actor_on_level":
                return str(p[0]) == "current"
        except (IndexError, ValueError):
            self.warnings.append(f"bad params for condition {name}: {p}")
            return None
        self.warnings.append(f"unknown condition '{name}' (treated as no-match)")
        return None

    def _apply_effect(self, infop: Infop) -> str:
        if infop.prob is not None:
            self.warnings.append("~ in effects is ignored by the simulator (and is an error in game)")
            return f"~{infop.prob:g} (ignored)"
        if infop.func:
            name = infop.func
            p = infop.params
            if name == "inc_counter":
                key = str(p[0]) if p else "counter"
                self.state.counters[key] = self.state.counters.get(key, 0) + 1
                return f"inc_counter({key})"
            if name == "dec_counter":
                key = str(p[0]) if p else "counter"
                self.state.counters[key] = self.state.counters.get(key, 0) - 1
                return f"dec_counter({key})"
            if name == "give_item":
                if p:
                    self.state.items.add(str(p[0]))
                return f"give_item({p[0] if p else '?'})"
            # Many effects are presentation/quest side effects. Record them.
            return f"{infop.sign}{name}({':'.join(str(x) for x in p)})"
        if infop.required:
            self.state.infos.add(infop.name)
            return f"+{infop.name}"
        if infop.required is False:
            self.state.infos.discard(infop.name)
            return f"-{infop.name}"
        return f"unknown effect {infop.describe()}"

    def _pick(self, clauses: list[Clause]) -> Clause | None:
        rval: int | None = None
        for clause in clauses:
            ok = True
            unknown = False
            for infop in clause.checks:
                if infop.prob is not None:
                    if rval is None:
                        rval = self.rng.randint(1, 100)
                    if infop.prob < rval:
                        ok = False
                        break
                    continue
                value = self._condition(infop)
                if value is None:
                    unknown = True
                    ok = False
                    break
                expected = infop.expected if infop.func else infop.required
                if bool(value) != bool(expected):
                    ok = False
                    break
            if ok and not unknown:
                for infop in clause.sets:
                    self._apply_effect(infop)
                return clause
        return None

    # ------------------------------------------------------------------
    # One step
    # ------------------------------------------------------------------
    def step(self, dt: int = 1) -> list[TraceEvent]:
        start = len(self.events)
        s = self.state
        if s.section is None:
            self.events.append(TraceEvent(s.now, None, "-", "no-section", "logic is disabled"))
            s.now += dt
            s.game_now += dt
            return self.events[start:]

        transitions = self.transitions(s.section)
        if not transitions:
            self.events.append(TraceEvent(s.now, s.section, "-", "no-transitions", "section has no on_* fields"))
            s.now += dt
            s.game_now += dt
            return self.events[start:]

        for tr in transitions:
            gate = self._gate(tr)
            if not gate:
                continue
            clause = self._pick(tr.clauses)
            if clause is None:
                continue
            effects = [e.describe() for e in clause.sets]
            target = clause.target
            if target == "":
                self.events.append(TraceEvent(s.now, s.section, tr.field, "effects-only", "no target; stay", clause, None, effects))
                continue
            if target == "never":
                self.events.append(TraceEvent(s.now, s.section, tr.field, "effects-only", "target never; stay", clause, target, effects))
                continue
            if target.lower() == "nil":
                self.events.append(TraceEvent(s.now, s.section, tr.field, "switched", "target nil; logic disabled", clause, target, effects))
                s.section = None
                s.scheme = None
                break
            if target == s.section:
                self.events.append(TraceEvent(s.now, s.section, tr.field, "effects-only", "target is current section; stay", clause, target, effects))
                continue
            self.events.append(TraceEvent(s.now, s.section, tr.field, "switched", f"{s.section} -> {target}", clause, target, effects))
            s.section = target
            s.scheme = self._scheme_of(target)
            s.activation_time = s.now
            s.activation_game_time = s.game_now
            s.signals.clear()
            break
        else:
            self.events.append(TraceEvent(s.now, s.section, "-", "no-match", "no transition matched"))
        s.now += dt
        s.game_now += dt
        return self.events[start:]

    def _gate(self, tr: Transition) -> bool:
        s = self.state
        if tr.field == "on_info":
            return True
        if tr.field == "on_signal":
            return tr.prefix in s.signals if tr.prefix else False
        if tr.field == "on_timer":
            return tr.prefix is not None and (s.now - s.activation_time) >= float(tr.prefix)
        if tr.field == "on_game_timer":
            return tr.prefix is not None and (s.game_now - s.activation_game_time) >= float(tr.prefix)
        if tr.field == "on_actor_dist_le":
            return s.see_actor and s.dist <= float(tr.prefix or 0)
        if tr.field == "on_actor_dist_le_nvis":
            return s.dist <= float(tr.prefix or 0)
        if tr.field == "on_actor_dist_ge":
            return s.see_actor and s.dist > float(tr.prefix or 0)
        if tr.field == "on_actor_dist_ge_nvis":
            return s.dist > float(tr.prefix or 0)
        if tr.field == "on_actor_in_zone":
            return tr.prefix in s.zones if tr.prefix else False
        if tr.field == "on_actor_not_in_zone":
            return tr.prefix not in s.zones if tr.prefix else False
        if tr.field == "on_actor_inside":
            return s.inside
        if tr.field == "on_actor_outside":
            return not s.inside
        if tr.field == "on_npc_in_zone":
            return tr.prefix2 in s.npc_zones if tr.prefix2 else False
        if tr.field == "on_npc_not_in_zone":
            return tr.prefix2 not in s.npc_zones if tr.prefix2 else False
        return False

    def run(self, steps: int, dt: int = 1) -> SimulationResult:
        self.initial_section()
        for _ in range(steps):
            self.step(dt)
            if self.state.section is None:
                break
        return SimulationResult(
            initial_section=self.events[0].target if self.events else None,
            state=self.state,
            events=self.events,
            warnings=self.warnings,
        )


def simulate_file(path: Path, *, infos: set[str] | None = None, dist: float = 10.0, see_actor: bool = True,
                  steps: int = 5, dt: int = 1, seed: int = 1, zones: set[str] | None = None,
                  inside: bool = False, gamedata: Path | None = None) -> SimulationResult:
    state = SimState(
        infos=set(infos or ()),
        dist=dist,
        see_actor=see_actor,
        zones=set(zones or ()),
        inside=inside,
    )
    ltx = parse_file(path)
    if gamedata is not None:
        ltx, _cfg = resolve_logic_file(gamedata, ltx)
    return Simulator(ltx, state, seed=seed).run(steps, dt)


def format_trace(result: SimulationResult) -> str:
    lines: list[str] = []
    lines.append(f"initial: {result.initial_section}")
    for event in result.events:
        target = f" -> {event.target}" if event.target else ""
        effects = f" effects={event.effects}" if event.effects else ""
        lines.append(f"[{event.time:4}] {event.section or '<none>'}: {event.field} {event.outcome}{target}{effects} ({event.detail})")
    lines.append(f"final: {result.state.section} infos={sorted(result.state.infos)} signals={sorted(result.state.signals)}")
    for warning in result.warnings:
        lines.append(f"! {warning}")
    return "\n".join(lines)
