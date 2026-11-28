"""State graph for a single LTX logic file.

Nodes are `[logic]` plus every section that looks like a registered scheme
state. Edges come from `active`, the generic fields in `[logic]` and every
`on_*` / `on_use` style condlist in state sections.

This is a static approximation: it does not know about `xr_logic.switch_to_section`
calls from arbitrary Lua, `cfg` files or dynamically generated sections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .condlist import parse_condlist, split_pipe_condlist, split_two_prefixes
from .ltx import LtxFile, Section
from .registry import Registry

LOGIC_FIELDS = {
    "on_combat",
    "on_death",
    "on_hit",
    "on_trade",
    "combat_ignore",
    "meet",
    "wounded",
    "danger",
    "actor_dialogs",
    "heli_hunter",
    "on_use",
    "abuse",
}
TWO_STRING_FIELDS = {"on_npc_in_zone", "on_npc_not_in_zone"}
NUMBER_FIELDS = {
    "on_actor_dist_le",
    "on_actor_dist_le_nvis",
    "on_actor_dist_ge",
    "on_actor_dist_ge_nvis",
    "on_timer",
    "on_game_timer",
}
STRING_FIELDS = {"on_signal", "on_actor_in_zone", "on_actor_not_in_zone"}
SCHEME_COND_FIELDS = {"on_use", "on_press", "on_code", "on_check_code"}
GENERIC_PREFIXES = {
    "on_hit",
    "on_death",
    "on_combat",
    "on_use",
    "danger_condition",
    "meet",
    "combat_ignore",
    "wounded",
    "abuse",
}


@dataclass
class Node:
    name: str
    line: int = 0
    scheme: str = ""
    exists: bool = True
    reachable: bool = False
    is_logic: bool = False


@dataclass
class Edge:
    source: str
    target: str
    field: str
    line: int = 0
    raw: str = ""
    missing: bool = False


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    unreachable: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "nodes": [n.__dict__ for n in self.nodes.values()],
            "edges": [e.__dict__ for e in self.edges],
            "unreachable": self.unreachable,
        }


def _scheme_of(section: str) -> str:
    value = re.sub(r"\d", "", section)
    return value.split("@", 1)[0]


def _base_and_index(key: str) -> tuple[str, int]:
    match = re.match(r"^(.*?)(\d*)$", key)
    if not match:
        return key, 1
    base, suffix = match.group(1), match.group(2)
    return base, int(suffix) if suffix else 1


def _clauses_for(field: str, raw: str):
    if field in TWO_STRING_FIELDS:
        _a, _b, body = split_two_prefixes(raw)
        return parse_condlist(body)
    if field in NUMBER_FIELDS or field in STRING_FIELDS or field == "on_check_code":
        _prefix, body = split_pipe_condlist(raw)
        return parse_condlist(body)
    return parse_condlist(raw)


def _add_edge(graph: Graph, source: str, target: str, field_name: str, line: int, raw: str) -> None:
    target = target.strip()
    if not target or target.lower() in ("nil", "never", "no_meet", "default_meet"):
        return
    if target.lower().startswith("danger_condition"):
        return
    key = (source, target, field_name, raw)
    if any((e.source, e.target, e.field, e.raw) == key for e in graph.edges):
        return
    graph.edges.append(Edge(source=source, target=target, field=field_name, line=line, raw=raw,
                            missing=target.lower() not in graph.nodes))


def build_graph(ltx: LtxFile, registry: Registry) -> Graph:
    graph = Graph()
    section_map = ltx.section_map
    logic = ltx.section("logic")

    # Register all scheme-looking sections, plus [logic].
    if logic is not None:
        graph.nodes["[logic]"] = Node(name="[logic]", line=logic.line, exists=True, is_logic=True, reachable=True)
    for section in ltx.sections:
        scheme = _scheme_of(section.name)
        if scheme in registry.schemes or scheme in GENERIC_PREFIXES:
            graph.nodes[section.name_lower] = Node(
                name=section.name,
                line=section.line,
                scheme=scheme,
                exists=True,
                reachable=False,
            )

    if logic is None:
        graph.unreachable = [n.name for n in graph.nodes.values() if not n.is_logic]
        return graph

    # `active` and generic [logic] fields are edges from [logic].
    active = logic.value("active")
    if active:
        for clause in parse_condlist(active):
            _add_edge(graph, "[logic]", clause.target, "active", logic.line_of("active"), clause.raw)
    for field in LOGIC_FIELDS:
        value = logic.value(field)
        if value:
            _add_edge(graph, "[logic]", value, field, logic.line_of(field), value)

    # State transitions.
    for section in ltx.sections:
        scheme = _scheme_of(section.name)
        if scheme not in registry.schemes and scheme not in GENERIC_PREFIXES:
            continue
        for entry in section.entries:
            key = entry.key_lower
            base, _index = _base_and_index(key)
            if base in LOGIC_FIELDS and not base.startswith("on_"):
                # In a state section these are plain section names:
                # meet = meet@x, combat_ignore = combat_ignore, ...
                if not any(ch in entry.value for ch in "{}%|"):
                    _add_edge(graph, section.name_lower, entry.value, key, entry.line, entry.value)
                continue
            if not (base in LOGIC_FIELDS or base in SCHEME_COND_FIELDS or base.startswith("on_")):
                continue
            if base in ("on_combat", "on_death", "on_hit", "on_trade"):
                # In a state section these are condlists (cfg_get_overrides),
                # so parse them like any other condlist.
                pass
            clauses = _clauses_for(base, entry.value)
            for clause in clauses:
                _add_edge(graph, section.name_lower, clause.target, key, entry.line, clause.raw)

    # Add missing target nodes so the UI can show a red edge.
    for edge in graph.edges:
        if edge.target.lower() not in graph.nodes:
            graph.nodes[edge.target.lower()] = Node(name=edge.target, exists=False, scheme=_scheme_of(edge.target))

    # BFS from [logic].
    queue = ["[logic]"]
    seen = {"[logic]"}
    adjacency: dict[str, list[str]] = {}
    for edge in graph.edges:
        adjacency.setdefault(edge.source, []).append(edge.target.lower())
    while queue:
        current = queue.pop(0)
        for target in adjacency.get(current, []):
            if target not in seen:
                seen.add(target)
                queue.append(target)
    for key, node in graph.nodes.items():
        if key in seen:
            node.reachable = True

    graph.unreachable = [
        node.name for key, node in graph.nodes.items()
        if not node.is_logic and node.exists and not node.reachable and node.scheme in registry.schemes
    ]
    return graph
