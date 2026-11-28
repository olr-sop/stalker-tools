"""Minimal LTX parser used by the XR Logic Lab.

Scope: `[section]` and `key = value` lines, `;` comments, optional
`[child]:parent` inheritance. No `#include` yet: the config/scripts corpus
currently has none, and resolving the global config tree is a separate task.

The parser is deliberately lossless enough for diagnostics: it keeps line
numbers, duplicate entries and the original section spelling, but it does not
preserve whitespace or comments for editing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass
class Entry:
    key: str
    value: str
    line: int

    @property
    def key_lower(self) -> str:
        return self.key.lower()


@dataclass
class Section:
    name: str
    line: int
    parents: list[str] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list)

    @property
    def name_lower(self) -> str:
        return self.name.lower()

    def values(self, key: str) -> list[str]:
        key = key.lower()
        return [e.value for e in self.entries if e.key_lower == key]

    def value(self, key: str, default: str | None = None) -> str | None:
        values = self.values(key)
        return values[-1] if values else default

    def line_of(self, key: str) -> int:
        key = key.lower()
        for e in self.entries:
            if e.key_lower == key:
                return e.line
        return self.line


@dataclass
class LtxFile:
    path: Path
    sections: list[Section]
    text: str

    @property
    def section_map(self) -> dict[str, Section]:
        return {s.name_lower: s for s in self.sections}

    def section(self, name: str) -> Section | None:
        return self.section_map.get(name.lower())

    def has_section(self, name: str) -> bool:
        return name.lower() in self.section_map

    def resolve(self, name: str) -> dict[str, str]:
        """Flatten inheritance, child overrides parent."""
        seen: set[str] = set()
        values: dict[str, str] = {}
        self._resolve(name, seen, values)
        return values

    def _resolve(self, name: str, seen: set[str], values: dict[str, str]) -> None:
        key = name.lower()
        if key in seen:
            return
        seen.add(key)
        section = self.section(key)
        if section is None:
            return
        for parent in section.parents:
            self._resolve(parent, seen, values)
        for entry in section.entries:
            values[entry.key_lower] = entry.value


def split_comment(line: str) -> tuple[str, str]:
    """Split at the first `;` outside double quotes."""
    in_quote = False
    escaped = False
    for i, ch in enumerate(line):
        if in_quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quote = False
        else:
            if ch == '"':
                in_quote = True
            elif ch == ";":
                return line[:i], line[i:]
    return line, ""


def decode_bytes(raw: bytes) -> tuple[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace"), "utf-8-bom"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1251", "replace"), "cp1251"


def parse_text(text: str, path: Path | None = None) -> LtxFile:
    sections: list[Section] = []
    current: Section | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        code, _comment = split_comment(raw)
        line = code.strip()
        if not line:
            continue
        if line.startswith("#include"):
            # Not handled yet; keep it visible to the validator.
            continue
        if line.startswith("[") and "]" in line:
            end = line.find("]")
            name = line[1:end].strip()
            rest = line[end + 1:].strip()
            parents: list[str] = []
            if rest.startswith(":"):
                parents = [p.strip() for p in rest[1:].split(",") if p.strip()]
            current = Section(name=name, line=lineno, parents=parents)
            sections.append(current)
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        current.entries.append(Entry(key=key, value=value.strip(), line=lineno))
    return LtxFile(path=path or Path("<memory>"), sections=sections, text=text)


def parse_file(path: Path, *, follow_includes: bool = True, _seen: set[Path] | None = None) -> LtxFile:
    text, _encoding = decode_bytes(path.read_bytes())
    ltx = parse_text(text, path)
    if not follow_includes:
        return ltx
    seen = _seen or set()
    resolved = path.resolve()
    if resolved in seen:
        return ltx
    seen.add(resolved)
    include_re = re.compile(r'^\s*#include\s+"?([^"\s]+)"?', re.MULTILINE)
    for match in include_re.finditer(text):
        rel = match.group(1).replace("\\", "/")
        target = (path.parent / rel).resolve()
        if not target.is_file():
            continue
        included = parse_file(target, follow_includes=True, _seen=seen)
        ltx.sections.extend(included.sections)
    return ltx


def iter_sections_with_prefix(ltx: LtxFile, prefix: str) -> Iterable[Section]:
    prefix = prefix.lower()
    for section in ltx.sections:
        name = section.name_lower
        if name == prefix or name.startswith(prefix + "@"):
            yield section
        elif name.startswith(prefix) and name[len(prefix):].isdigit():
            yield section
