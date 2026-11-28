"""Function and infoportion lookup for editor tooltips.

The LTX editor can show what a condlist function or infoportion actually does.
Functions are read from the two condlist modules; infoportions come from the
gameplay XML definitions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .ltx import decode_bytes

FUNCTION_RE = re.compile(r"^\s*function\s+([A-Za-z_]\w*)\s*\(([^)]*)\)", re.MULTILINE)
INFO_RE = re.compile(
    r"<info_portion\s+id=\"([^\"]+)\"\s*(/?)>(.*?)(?:</info_portion>|(?=<info_portion\s+id=))",
    re.DOTALL | re.IGNORECASE,
)
TAG_RE = re.compile(r"<(\w+)[^>]*>([^<]*)</\1>", re.IGNORECASE)


@dataclass
class FunctionSymbol:
    name: str
    file: str
    line: int
    signature: str
    source: str
    comment: str = ""
    kind: str = "function"


@dataclass
class InfoportionSymbol:
    name: str
    file: str
    line: int
    body: str
    actions: list[str] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)
    kind: str = "infoportion"


@dataclass
class SymbolIndex:
    functions: dict[str, FunctionSymbol] = field(default_factory=dict)
    infoportions: dict[str, InfoportionSymbol] = field(default_factory=dict)

    def find(self, name: str) -> list[FunctionSymbol | InfoportionSymbol]:
        key = name.strip()
        result: list[FunctionSymbol | InfoportionSymbol] = []
        if key in self.functions:
            result.append(self.functions[key])
        if key in self.infoportions:
            result.append(self.infoportions[key])
        return result


def _read(path: Path) -> str:
    try:
        return decode_bytes(path.read_bytes())[0]
    except OSError:
        return ""


def _functions(path: Path, gamedata: Path) -> dict[str, FunctionSymbol]:
    text = _read(path)
    if not text:
        return {}
    lines = text.splitlines()
    matches = list(FUNCTION_RE.finditer(text))
    result: dict[str, FunctionSymbol] = {}
    for index, match in enumerate(matches):
        start = text.count("\n", 0, match.start())
        end = text.count("\n", 0, matches[index + 1].start()) if index + 1 < len(matches) else len(lines)
        body = "\n".join(lines[start:end]).rstrip()
        comments: list[str] = []
        cursor = start - 1
        while cursor >= 0 and lines[cursor].strip().startswith("--"):
            comments.insert(0, lines[cursor].strip())
            cursor -= 1
        result[match.group(1)] = FunctionSymbol(
            name=match.group(1),
            file=str(path.relative_to(gamedata)),
            line=start + 1,
            signature=f"function {match.group(1)}({match.group(2)})",
            source=body,
            comment="\n".join(comments),
        )
    return result


def _infoportions(path: Path, gamedata: Path) -> dict[str, InfoportionSymbol]:
    text = _read(path)
    if not text:
        return {}
    result: dict[str, InfoportionSymbol] = {}
    for match in INFO_RE.finditer(text):
        name = match.group(1)
        line = text.count("\n", 0, match.start()) + 1
        body = match.group(3) or ""
        actions = [value.strip() for tag, value in TAG_RE.findall(body) if tag.lower() == "action" and value.strip()]
        tasks = [value.strip() for tag, value in TAG_RE.findall(body) if tag.lower() == "task" and value.strip()]
        result[name] = InfoportionSymbol(
            name=name,
            file=str(path.relative_to(gamedata)),
            line=line,
            body=body.strip(),
            actions=actions,
            tasks=tasks,
        )
    return result


def build_symbol_index(gamedata: Path) -> SymbolIndex:
    index = SymbolIndex()
    for filename in ("xr_conditions.script", "xr_effects.script"):
        path = gamedata / "scripts" / filename
        if path.is_file():
            index.functions.update(_functions(path, gamedata))
    info_dir = gamedata / "config" / "gameplay" / "infoportions"
    if info_dir.is_dir():
        for path in info_dir.rglob("*.xml"):
            index.infoportions.update(_infoportions(path, gamedata))
    return index
