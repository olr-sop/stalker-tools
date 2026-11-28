"""Static checks for a Lua scheme module.

Uses luaparser for syntax and function/method names; field extraction is done
from the AST for `utils.cfg_get_*` / `xr_logic.cfg_get_*` calls. This catches
the common "I pasted my scheme into the lab" mistakes without executing Lua.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

try:
    from luaparser import ast
    from luaparser.astnodes import Call, Function, Index, Method, Name, String, TrueExpr
    LUAPARSER_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    ast = None
    LUAPARSER_AVAILABLE = False


EVENT_METHODS = {
    "activate_scheme",
    "reset_scheme",
    "deactivate",
    "update",
    "execute",
    "initialize",
    "finalize",
    "save",
    "load",
    "hit_callback",
    "death_callback",
    "use_callback",
    "waypoint_callback",
    "enemy_callback",
    "net_destroy",
    "extrapolate_callback",
    "zone_enter",
    "zone_leave",
    "combat_callback",
    "on_global_anim_request",
    "on_head_anim_request",
    "on_sound_end",
    "switch_state",
}


@dataclass
class LuaField:
    name: str
    kind: str
    mandatory: bool
    line: int
    reader: str


@dataclass
class LuaCheckResult:
    syntax_ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)
    fields: list[LuaField] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    has_set_scheme: bool = False
    has_add_to_binder: bool = False
    has_subscribe: bool = False


def _line(node) -> int:
    token = getattr(node, "_first_token", None)
    return int(getattr(token, "line", 0) or 0)


def _dotted(node) -> str:
    if isinstance(node, Name):
        return node.id
    if isinstance(node, Index):
        left = _dotted(node.value)
        right = _dotted(node.idx)
        return f"{left}.{right}" if left and right else left or right
    return ""


def _string(node) -> str | None:
    if isinstance(node, String):
        raw = getattr(node, "raw", None)
        if isinstance(raw, str):
            return raw
        s = getattr(node, "s", None)
        if isinstance(s, bytes):
            return s.decode("utf-8", "replace")
        if isinstance(s, str):
            return s
    return None


def check_lua(text: str, registry=None, scheme: str | None = None) -> LuaCheckResult:
    result = LuaCheckResult(syntax_ok=False)
    if not LUAPARSER_AVAILABLE:
        result.errors.append("luaparser is not installed; run pip install -r requirements-xr_logic_lab.txt")
        return result

    try:
        tree = ast.parse(text)
    except Exception as exc:  # luaparser raises SyntaxException
        result.errors.append(str(exc))
        return result

    result.syntax_ok = True
    for node in ast.walk(tree):
        if isinstance(node, Function):
            name = getattr(node.name, "id", None)
            if name:
                result.functions.append(name)
                if name == "set_scheme":
                    result.has_set_scheme = True
                if name == "add_to_binder":
                    result.has_add_to_binder = True
        elif isinstance(node, Method):
            source = getattr(node.source, "id", "")
            name = getattr(node.name, "id", "")
            if name:
                result.methods.append(f"{source}:{name}" if source else name)
                if name in EVENT_METHODS:
                    result.methods.append(name)  # keep a flat event name too
        elif isinstance(node, Call):
            func = _dotted(node.func)
            if func:
                result.calls.append(func)
            if func.endswith("subscribe_action_for_events"):
                result.has_subscribe = True
            if func.endswith("cfg_get_string") or func.endswith("cfg_get_bool") or func.endswith("cfg_get_number") or func.endswith("cfg_get_float"):
                args = list(node.args)
                if len(args) >= 3 and isinstance(args[1], Name) and args[1].id == "section":
                    name = _string(args[2])
                    if name:
                        mandatory = len(args) >= 5 and isinstance(args[4], TrueExpr)
                        result.fields.append(LuaField(
                            name=name,
                            kind=func.rsplit(".", 1)[-1],
                            mandatory=mandatory,
                            line=_line(node),
                            reader=func,
                        ))

    result.methods = sorted(set(result.methods))
    result.functions = sorted(set(result.functions))
    result.calls = sorted(set(result.calls))

    if not result.has_set_scheme:
        result.warnings.append("no function set_scheme(...) — active scheme will fail in activate_by_section")
    if not result.has_add_to_binder:
        result.warnings.append("no function add_to_binder(...) — scheme has no evaluator/action wiring")
    if not result.has_subscribe:
        result.warnings.append("no subscribe_action_for_events(...) — scheme events may not reach its action")
    if not any(c.endswith("cfg_get_switch_conditions") for c in result.calls):
        result.warnings.append("no cfg_get_switch_conditions(...) — section transitions will not work")

    if registry is not None and scheme:
        spec = registry.schemes.get(scheme)
        if spec is None:
            result.errors.append(f"scheme '{scheme}' is not registered in modules.script")
        elif spec.exists:
            present = {f.name for f in result.fields}
            missing = sorted(set(spec.required_fields) - present)
            if missing:
                result.warnings.append("required fields not read in this snippet: " + ", ".join(missing))
    return result


def check_file(path: Path, registry=None, scheme: str | None = None) -> LuaCheckResult:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1251", "replace")
    return check_lua(text, registry=registry, scheme=scheme)


def format_result(result: LuaCheckResult) -> str:
    lines = [f"syntax: {'ok' if result.syntax_ok else 'ERROR'}"]
    if result.errors:
        lines.append("errors:")
        lines += [f"  ! {e}" for e in result.errors]
    if result.warnings:
        lines.append("warnings:")
        lines += [f"  ~ {w}" for w in result.warnings]
    lines.append("functions: " + ", ".join(result.functions))
    lines.append("methods: " + ", ".join(result.methods))
    if result.fields:
        lines.append("fields:")
        for f in result.fields:
            lines.append(f"  {f.name} ({f.kind}{', mandatory' if f.mandatory else ''}) line {f.line}")
    return "\n".join(lines)
