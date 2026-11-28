"""Small lossless-enough LTX editing primitives for the visual state editor.

The editor never writes to gamedata.  It returns new text for the browser
editor; the user can then validate or save the result themselves.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*$")
NAME_RE = re.compile(r"^[A-Za-z_][\w@.\-]*$")
TRANSITION_FIELDS = {
    "on_info",
    "on_signal",
    "on_timer",
    "on_game_timer",
    "on_actor_dist_le",
    "on_actor_dist_ge",
    "on_actor_dist_le_nvis",
    "on_actor_dist_ge_nvis",
    "on_actor_inside",
    "on_actor_outside",
}
NUMBER_FIELDS = {"on_timer", "on_game_timer", "on_actor_dist_le", "on_actor_dist_ge", "on_actor_dist_le_nvis", "on_actor_dist_ge_nvis"}


class EditError(ValueError):
    pass


@dataclass
class SectionSpan:
    name: str
    start: int  # header line index (0-based)
    end: int    # exclusive


def _lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def sections(text: str) -> list[SectionSpan]:
    lines = _lines(text)
    spans: list[SectionSpan] = []
    current: SectionSpan | None = None
    for i, line in enumerate(lines):
        match = SECTION_RE.match(line)
        if match:
            if current is not None:
                current.end = i
                spans.append(current)
            current = SectionSpan(match.group(1).strip(), i, len(lines))
    if current is not None:
        current.end = len(lines)
        spans.append(current)
    return spans


def _find(text: str, name: str) -> SectionSpan:
    wanted = name.strip().lower()
    for span in sections(text):
        if span.name.lower() == wanted:
            return span
    raise EditError(f"section '{name}' not found")


def _check_name(name: str) -> str:
    value = name.strip()
    if not NAME_RE.match(value):
        raise EditError("section name must match [A-Za-z_][A-Za-z0-9_@.-]*")
    return value


def add_section(text: str, name: str, body: str = "") -> str:
    value = _check_name(name)
    if any(span.name.lower() == value.lower() for span in sections(text)):
        raise EditError(f"section '{value}' already exists")
    lines = _lines(text)
    while lines and not lines[-1].strip():
        lines.pop()
    block = ["", f"[{value}]"]
    block.extend(body.replace("\r\n", "\n").split("\n") if body.strip() else [])
    return "\n".join(lines + block) + "\n"


def delete_section(text: str, name: str) -> str:
    span = _find(text, name)
    lines = _lines(text)
    start = span.start
    end = span.end
    while end > start and not lines[end - 1].strip():
        end -= 1
    del lines[start:end]
    # Collapse a possible double blank line at the seam.
    if start > 0 and start < len(lines) and not lines[start - 1].strip() and not lines[start].strip():
        del lines[start]
    return "\n".join(lines).rstrip("\n") + "\n"


def rename_section(text: str, old: str, new: str) -> str:
    span = _find(text, old)
    value = _check_name(new)
    if any(s.name.lower() == value.lower() for s in sections(text)):
        raise EditError(f"section '{value}' already exists")
    lines = _lines(text)
    lines[span.start] = re.sub(r"\[[^\]]+\]", f"[{value}]", lines[span.start], count=1)
    return "\n".join(lines)


def _next_field(text: str, source: str, base: str) -> str:
    span = _find(text, source)
    lines = _lines(text)
    used = set()
    for line in lines[span.start + 1:span.end]:
        match = re.match(r"^\s*([^=;]+?)\s*=", line)
        if not match:
            continue
        key = match.group(1).strip().lower()
        if key == base:
            used.add(1)
        elif key.startswith(base):
            suffix = key[len(base):]
            if suffix.isdigit():
                used.add(int(suffix))
    index = 1
    while index in used:
        index += 1
    return base if index == 1 else f"{base}{index}"


def add_transition(text: str, source: str, field: str, target: str, *, prefix: str = "", condition: str = "") -> str:
    field = field.strip()
    if field not in TRANSITION_FIELDS:
        raise EditError(f"unsupported transition field '{field}'")
    target = _check_name(target)
    _find(text, source)
    _find(text, target)
    if field in NUMBER_FIELDS:
        value = prefix.strip() or ("5000" if field in {"on_timer", "on_game_timer"} else "10")
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            raise EditError(f"{field} prefix must be numeric")
        raw = f"{value}|{target}"
    elif field == "on_signal":
        signal = prefix.strip() or "signal"
        raw = f"{signal}|{target}"
    else:
        raw = f"{condition.strip()} {target}".strip()
    key = _next_field(text, source, field)
    span = _find(text, source)
    lines = _lines(text)
    insert_at = span.end
    while insert_at > span.start and not lines[insert_at - 1].strip():
        insert_at -= 1
    lines.insert(insert_at, f"{key} = {raw}")
    return "\n".join(lines)


def set_field(text: str, section: str, key: str, value: str) -> str:
    span = _find(text, section)
    lines = _lines(text)
    pattern = re.compile(r"^(\s*)" + re.escape(key) + r"\s*=", re.IGNORECASE)
    for i in range(span.start + 1, span.end):
        if pattern.match(lines[i]):
            lines[i] = f"{key} = {value}"
            return "\n".join(lines)
    lines.insert(span.start + 1, f"{key} = {value}")
    return "\n".join(lines)


def diff(before: str, after: str) -> list[dict]:
    left = _lines(before)
    right = _lines(after)
    result: list[dict] = []
    for line in difflib.unified_diff(left, right, fromfile="before", tofile="after", lineterm="", n=2):
        if line.startswith(("---", "+++")):
            continue
        kind = "context"
        if line.startswith("+"):
            kind = "add"
        elif line.startswith("-"):
            kind = "remove"
        elif line.startswith("@@"):
            kind = "hunk"
        result.append({"kind": kind, "text": line})
    return result
