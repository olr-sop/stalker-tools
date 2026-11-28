"""Scheme registry and scheme-spec extraction from gamedata/scripts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .ltx import decode_bytes


LOAD_SCHEME_RE = re.compile(
    r"load_scheme\(\s*\"([^\"]+)\"\s*,\s*\"([^\"]+)\"\s*,\s*(stype_\w+)\s*\)"
)
SET_SCHEME_RE = re.compile(r"^\s*function\s+set_scheme\s*\(", re.MULTILINE)
ADD_TO_BINDER_RE = re.compile(r"^\s*function\s+add_to_binder\s*\(", re.MULTILINE)
METHOD_RE = re.compile(r"^\s*function\s+([A-Za-z_]\w*)[.:]([A-Za-z_]\w*)\s*\(", re.MULTILINE)
ACTION_ID_RE = re.compile(r"xr_actions_id\.(?!script\b)(\w+)")
EVALUATOR_ID_RE = re.compile(r"xr_evaluators_id\.(?!script\b)(\w+)")
CFG_CALL_RE = re.compile(r"\b(?:utils|xr_logic)\.(cfg_get_\w+)\s*\(")


@dataclass
class FieldSpec:
    name: str
    kind: str
    mandatory: bool
    line: int
    reader: str


@dataclass
class SchemeSpec:
    scheme: str
    file: str
    stype: str
    registered_at: int | None
    exists: bool
    has_set_scheme: bool = False
    has_add_to_binder: bool = False
    required_fields: dict[str, FieldSpec] = field(default_factory=dict)
    optional_fields: dict[str, FieldSpec] = field(default_factory=dict)
    methods: set[str] = field(default_factory=set)
    action_ids: set[str] = field(default_factory=set)
    evaluator_ids: set[str] = field(default_factory=set)
    parse_status: str = "ok"

    @property
    def fields(self) -> dict[str, FieldSpec]:
        result = dict(self.optional_fields)
        result.update(self.required_fields)
        return result


@dataclass
class Registry:
    gamedata: Path
    schemes: dict[str, SchemeSpec] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    action_names: set[str] = field(default_factory=set)
    evaluator_names: set[str] = field(default_factory=set)

    @property
    def scripts_dir(self) -> Path:
        return self.gamedata / "scripts"


def read_script(path: Path) -> tuple[str, str]:
    text, encoding = decode_bytes(path.read_bytes())
    return text, encoding


def find_call_end(text: str, open_index: int) -> int:
    """Return index after the matching `)` for a call starting at open_index."""
    depth = 1
    i = open_index + 1
    in_string = False
    escaped = False
    while i < len(text) and depth:
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
        i += 1
    return i


def split_args(call: str) -> list[str]:
    start = call.find("(")
    end = call.rfind(")")
    if start < 0 or end < 0 or end <= start:
        return []
    body = call[start + 1:end]
    args: list[str] = []
    current: list[str] = []
    depth = 0
    in_string = False
    escaped = False
    for ch in body:
        if in_string:
            current.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
                current.append(ch)
            elif ch in "({[":
                depth += 1
                current.append(ch)
            elif ch in ")}]":
                depth -= 1
                current.append(ch)
            elif ch == "," and depth == 0:
                args.append("".join(current).strip())
                current = []
            else:
                current.append(ch)
    if current:
        args.append("".join(current).strip())
    return args


def unquote(value: str) -> str | None:
    value = value.strip()
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return None


def collect_fields(text: str) -> tuple[dict[str, FieldSpec], dict[str, FieldSpec]]:
    required: dict[str, FieldSpec] = {}
    optional: dict[str, FieldSpec] = {}
    for match in CFG_CALL_RE.finditer(text):
        end = find_call_end(text, match.end() - 1)
        call = text[match.start():end]
        args = split_args(call)
        if len(args) < 3:
            continue
        # Only per-object reads: utils.cfg_get_*(ini, section, "field", ...).
        # Global calls such as ini_sys, "helicopter", "velocity" are not
        # scheme fields and must not become required fields.
        if args[1].strip() != "section":
            continue
        name = unquote(args[2])
        if not name:
            continue
        kind = match.group(1)
        line = text[: match.start()].count("\n") + 1
        mandatory = len(args) >= 5 and args[4].strip().lower() == "true"
        spec = FieldSpec(name=name, kind=kind, mandatory=mandatory, line=line, reader=match.group(0)[:-1])
        if mandatory:
            required[name.lower()] = spec
            optional.pop(name.lower(), None)
        elif name.lower() not in required:
            optional.setdefault(name.lower(), spec)
    return required, optional


def load_spec(gamedata: Path, filename: str, scheme: str, stype: str, registered_at: int | None) -> SchemeSpec:
    path = gamedata / "scripts" / f"{filename}.script"
    if not path.exists():
        return SchemeSpec(
            scheme=scheme,
            file=filename,
            stype=stype,
            registered_at=registered_at,
            exists=False,
            parse_status="missing",
        )
    text, _encoding = read_script(path)
    required, optional = collect_fields(text)
    methods = {m.group(2) for m in METHOD_RE.finditer(text)}
    return SchemeSpec(
        scheme=scheme,
        file=filename,
        stype=stype,
        registered_at=registered_at,
        exists=True,
        has_set_scheme=bool(SET_SCHEME_RE.search(text)),
        has_add_to_binder=bool(ADD_TO_BINDER_RE.search(text)),
        required_fields=required,
        optional_fields=optional,
        methods=methods,
        action_ids=set(ACTION_ID_RE.findall(text)),
        evaluator_ids=set(EVALUATOR_ID_RE.findall(text)),
    )


def load_registry(gamedata: Path) -> Registry:
    modules_path = gamedata / "scripts" / "modules.script"
    text, _encoding = read_script(modules_path)
    registry = Registry(gamedata=gamedata)
    for lineno, line in enumerate(text.splitlines(), 1):
        code = line.split(";", 1)[0].lstrip()
        if code.startswith("--"):
            continue
        match = LOAD_SCHEME_RE.search(line)
        if not match:
            continue
        filename, scheme, stype = match.groups()
        spec = load_spec(gamedata, filename, scheme, stype, lineno)
        registry.schemes[scheme] = spec
        registry.order.append(scheme)
    registry.action_names = load_id_names(gamedata / "scripts" / "xr_actions_id.script")
    registry.evaluator_names = load_id_names(gamedata / "scripts" / "xr_evaluators_id.script")
    return registry


def load_id_names(path: Path) -> set[str]:
    """Read ``name = expression`` identifiers from an xr_*_id.script table."""
    if not path.is_file():
        return set()
    text, _encoding = read_script(path)
    names = set(re.findall(r"^\s*([A-Za-z_]\w*)\s*=", text, re.MULTILINE))
    names.discard("local")
    return names


def load_condlist_functions(gamedata: Path) -> tuple[set[str], set[str]]:
    def names(filename: str) -> set[str]:
        path = gamedata / "scripts" / filename
        if not path.exists():
            return set()
        text, _encoding = read_script(path)
        return set(re.findall(r"^\s*function\s+([A-Za-z_]\w*)\s*\(", text, re.MULTILINE))

    return names("xr_conditions.script"), names("xr_effects.script")
