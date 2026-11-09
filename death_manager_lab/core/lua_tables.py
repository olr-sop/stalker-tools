"""Minimal parser for the Lua table literals used by olr_newnpc_eqp.script.

We intentionally do not embed a Lua interpreter.  The script stores its data in
plain table constructors:

    local weapon_tables = {
        bandit = {
            novice = {
                second_chance = 0.33,
                first  = { {section = "wpn_pm", prob = 0.6}, ... },
                second = { ... },
                knife  = { ... },
            },
            ...
        },
        ...
    }

This module tokenizes that subset (strings, numbers, booleans, nested tables,
identifier references) and returns Python dicts/lists.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .xray_ini import read_text_file


# ----------------------------------------------------------------------------
# comment stripping
# ----------------------------------------------------------------------------
def strip_lua_comments(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("--", i):
            long_match = re.match(r"--\[(=*)\[", text[i:])
            if long_match:
                eq = long_match.group(1)
                close = "]" + eq + "]"
                end = text.find(close, i + long_match.end())
                i = n if end < 0 else end + len(close)
            else:
                end = text.find("\n", i)
                i = n if end < 0 else end
            continue
        ch = text[i]
        if ch in "\"'":
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = text[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


_TOKEN_RE = re.compile(
    r"""
      (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
    | (?P<number>-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
    | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
    | (?P<punct>[{}\[\]=,;])
    | (?P<other>\S)
    """,
    re.VERBOSE | re.DOTALL,
)


@dataclass
class LuaRef:
    name: str


@dataclass
class LuaTable:
    map: dict[str, Any] = field(default_factory=dict)
    array: list[Any] = field(default_factory=list)

    def get(self, key: str, default: Any = None) -> Any:
        return self.map.get(key, default)

    def as_list(self) -> list[Any]:
        return list(self.array)

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        keys = list(self.map)[:4]
        return f"LuaTable(keys={keys}, len={len(self.array)})"


def _unquote(token: str) -> str:
    body = token[1:-1]
    body = body.replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "\r")
    body = body.replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")
    return body


def tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    for m in _TOKEN_RE.finditer(text):
        kind = m.lastgroup or "other"
        if kind == "other":
            raise ValueError(f"unexpected character in Lua table: {m.group(0)!r}")
        tokens.append((kind, m.group(0)))
    return tokens


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> tuple[str, str] | None:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise ValueError("unexpected end of Lua table")
        self.pos += 1
        return tok

    def expect(self, punct: str) -> None:
        kind, val = self.take()
        if kind != "punct" or val != punct:
            raise ValueError(f"expected {punct!r}, got {val!r}")

    def parse_value(self) -> Any:
        kind, val = self.take()
        if kind == "punct" and val == "{":
            return self.parse_table()
        if kind == "punct" and val == "[":
            key = self.parse_value()
            self.expect("]")
            self.expect("=")
            value = self.parse_value()
            table = LuaTable()
            table.map[str(key)] = value
            return table
        if kind == "string":
            return _unquote(val)
        if kind == "number":
            try:
                return int(val, 10)
            except ValueError:
                return float(val)
        if kind == "name":
            if val == "true":
                return True
            if val == "false":
                return False
            if val == "nil":
                return None
            return LuaRef(val)
        raise ValueError(f"unexpected token {val!r}")

    def parse_table(self) -> LuaTable:
        table = LuaTable()
        while True:
            tok = self.peek()
            if tok is None:
                raise ValueError("unterminated Lua table")
            kind, val = tok
            if kind == "punct" and val == "}":
                self.take()
                return table
            if kind == "punct" and val in ",;":
                self.take()
                continue
            if kind == "name" and self.peek(1) and self.peek(1) == ("punct", "="):
                key = self.take()[1]
                self.take()  # '='
                table.map[key] = self.parse_value()
                continue
            if kind == "punct" and val == "[":
                self.take()
                key = self.parse_value()
                self.expect("]")
                self.expect("=")
                table.map[str(key)] = self.parse_value()
                continue
            table.array.append(self.parse_value())


def parse_table_literal(text: str) -> LuaTable:
    tokens = tokenize(text)
    parser = _Parser(tokens)
    return parser.parse_table()


def _extract_value_text(text: str, start: int) -> str:
    """Return the textual representation of one Lua value starting at `start`."""
    i = start
    n = len(text)
    while i < n and text[i].isspace():
        i += 1
    if i >= n:
        raise ValueError("empty declaration value")
    ch = text[i]
    if ch == "{":
        depth = 0
        j = i
        quote: str | None = None
        while j < n:
            c = text[j]
            if quote:
                if c == "\\":
                    j += 2
                    continue
                if c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[i:j + 1]
            j += 1
        raise ValueError("unterminated table in declaration")
    if ch in "\"'":
        quote = ch
        j = i + 1
        while j < n:
            c = text[j]
            if c == "\\":
                j += 2
                continue
            if c == quote:
                return text[i:j + 1]
            j += 1
        raise ValueError("unterminated string in declaration")
    j = i
    while j < n and not text[j].isspace() and text[j] not in ",;}":
        j += 1
    return text[i:j]


def parse_declaration(source: str, name: str) -> LuaTable | None:
    """Find `local <name> = { ... }` and parse it."""
    clean = strip_lua_comments(source)
    m = re.search(rf"\blocal\s+{re.escape(name)}\s*=\s*", clean)
    if not m:
        return None
    value_text = _extract_value_text(clean, m.end())
    tokens = tokenize(value_text)
    parser = _Parser(tokens)
    value = parser.parse_value()
    if not isinstance(value, LuaTable):
        raise ValueError(f"declaration {name} is not a table")
    return value


def _resolve(value: Any, declarations: dict[str, LuaTable]) -> Any:
    if isinstance(value, LuaRef):
        return declarations.get(value.name)
    if isinstance(value, LuaTable):
        value.map = {k: _resolve(v, declarations) for k, v in value.map.items()}
        value.array = [_resolve(v, declarations) for v in value.array]
        return value
    return value


DECLARATIONS = (
    "weapon_tables",
    "weapon_tables_sniper",
    "weapon_tables_specnaz",
    "class_tables",
    "skip_npc_names",
    "faction_groups",
    "addon_rules",
)


def load_equipment_tables(script_path: str | Path) -> dict[str, LuaTable]:
    text, _enc = read_text_file(script_path)
    declarations: dict[str, LuaTable] = {}
    for name in DECLARATIONS:
        table = parse_declaration(text, name)
        if table is not None:
            declarations[name] = table
    for name in declarations:
        _resolve(declarations[name], declarations)
    return declarations
