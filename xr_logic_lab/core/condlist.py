"""Faithful-enough parser for xr_logic condlists.

It mirrors the important quirks of `gamedata/scripts/xr_logic.script`:
  * clauses are split on every comma;
  * only the first `{...}` and the first `%...%` are recognised;
  * function params are split on `:`, not `,`;
  * a target is the remaining text.

The parser never executes Lua and never mutates the source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable


INFOP_RE = re.compile(r"([+\-~=!])([^\s+\-~=!]+)")
CLAUSE_RE = re.compile(r"[^,]+")


@dataclass
class Infop:
    sign: str
    name: str = ""
    required: bool | None = None
    prob: float | None = None
    func: str | None = None
    expected: bool | None = None
    params: list[str | float] = field(default_factory=list)
    error: str | None = None

    @property
    def kind(self) -> str:
        if self.error:
            return "error"
        if self.prob is not None:
            return "prob"
        if self.func:
            return "func"
        return "info"

    def describe(self) -> str:
        if self.error:
            return f"ERROR: {self.error}"
        if self.prob is not None:
            return f"~{self.prob:g}"
        if self.func:
            params = ":".join(str(p) for p in self.params)
            return f"{self.sign}{self.func}({params})" if params else f"{self.sign}{self.func}"
        return f"{self.sign}{self.name}"


@dataclass
class Clause:
    index: int
    raw: str
    checks: list[Infop] = field(default_factory=list)
    sets: list[Infop] = field(default_factory=list)
    target: str = ""
    errors: list[str] = field(default_factory=list)

    @property
    def has_checks(self) -> bool:
        return bool(self.checks)

    @property
    def is_never(self) -> bool:
        return self.target.lower() == "never"

    def describe(self) -> str:
        checks = " ".join(c.describe() for c in self.checks) or "(else)"
        sets = " ".join(s.describe() for s in self.sets)
        suffix = f" %{sets}%" if sets else ""
        return f"{{{checks}}}{suffix} -> {self.target}"


def _parse_params(raw: str) -> list[str | float]:
    result: list[str | float] = []
    for part in raw.split(":"):
        value = part.strip()
        if not value:
            continue
        try:
            result.append(float(value) if "." in value else int(value))
        except ValueError:
            result.append(value)
    return result


def parse_infop(src: str | None, *, allow_prob: bool = True) -> list[Infop]:
    if not src:
        return []
    result: list[Infop] = []
    consumed: list[tuple[int, int]] = []
    for match in INFOP_RE.finditer(src):
        sign, rest = match.group(1), match.group(2)
        consumed.append((match.start(), match.end()))
        params: list[str | float] = []
        name = rest
        if "(" in rest:
            at = rest.find("(")
            if not rest.endswith(")"):
                result.append(Infop(sign=sign, error=f"unclosed '(' in '{rest}'"))
                continue
            params = _parse_params(rest[at + 1:-1])
            name = rest[:at]
        if sign == "+":
            result.append(Infop(sign=sign, name=name, required=True))
        elif sign == "-":
            result.append(Infop(sign=sign, name=name, required=False))
        elif sign == "~":
            try:
                prob = float(name)
            except ValueError:
                result.append(Infop(sign=sign, error=f"'{name}' is not a number"))
                continue
            if not allow_prob:
                result.append(Infop(sign=sign, prob=prob, error="~ is not allowed in effects"))
            elif prob < 0 or prob > 100:
                result.append(Infop(sign=sign, prob=prob, error=f"probability {prob:g} outside 0..100"))
            else:
                result.append(Infop(sign=sign, prob=prob))
        elif sign == "=":
            result.append(Infop(sign=sign, func=name, expected=True, params=params))
        elif sign == "!":
            result.append(Infop(sign=sign, func=name, expected=False, params=params))
    # Detect stray text that the real parser would silently ignore or misread.
    for i, ch in enumerate(src):
        if ch.isspace():
            continue
        if not any(start <= i < end for start, end in consumed):
            # Characters inside the tokens are consumed; this branch is for
            # stray punctuation/words outside a sign+name pair.
            result.append(Infop(sign="?", error=f"stray character '{ch}' at {i}"))
            break
    return result


def parse_condlist(src: str | None) -> list[Clause]:
    if src is None:
        return []
    clauses: list[Clause] = []
    for index, match in enumerate(CLAUSE_RE.finditer(src), 1):
        chunk = match.group(0).strip()
        if not chunk:
            continue
        clause = Clause(index=index, raw=chunk)
        if chunk.count("{") != chunk.count("}"):
            clause.errors.append("unbalanced { }")
        if chunk.count("%") % 2 != 0:
            clause.errors.append("unbalanced %")
        if chunk.count("(") != chunk.count(")"):
            clause.errors.append("unbalanced ( )")

        check_src = ""
        set_src = ""
        braces = re.search(r"\{(.*)\}", chunk)
        if braces:
            check_src = braces.group(1)
            chunk = chunk[:braces.start()] + chunk[braces.end():]
        percents = re.search(r"%(.*)%", chunk)
        if percents:
            set_src = percents.group(1)
            chunk = chunk[:percents.start()] + chunk[percents.end():]

        clause.target = chunk.strip()
        if "{" in clause.target or "}" in clause.target or "%" in clause.target:
            clause.errors.append("unexpected brace/percent in target")

        clause.checks = parse_infop(check_src, allow_prob=True)
        clause.sets = parse_infop(set_src, allow_prob=False)
        for infop in clause.checks:
            if infop.error:
                clause.errors.append(infop.error)
        for infop in clause.sets:
            if infop.error:
                clause.errors.append(infop.error)
        clauses.append(clause)
    return clauses


def split_pipe_condlist(value: str) -> tuple[str | None, str]:
    """Split `prefix|condlist` at the first pipe."""
    if "|" not in value:
        return None, value
    prefix, rest = value.split("|", 1)
    return prefix.strip(), rest.strip()


def split_two_prefixes(value: str) -> tuple[str | None, str | None, str]:
    parts = value.split("|", 2)
    if len(parts) == 3:
        return parts[0].strip(), parts[1].strip(), parts[2].strip()
    if len(parts) == 2:
        return parts[0].strip(), None, parts[1].strip()
    return None, None, value


def iter_functions(clauses: Iterable[Clause]) -> Iterable[tuple[Clause, Infop]]:
    for clause in clauses:
        for infop in clause.checks:
            if infop.func:
                yield clause, infop
        for infop in clause.sets:
            if infop.func:
                yield clause, infop
