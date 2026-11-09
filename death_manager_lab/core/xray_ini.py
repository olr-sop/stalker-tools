"""X-Ray CInifile reader (CP1251/UTF-8, #include, [child]:parent).

Mirrors the relevant parts of xrCore/Xr_ini.cpp:
  * comments start at ';' or '//' and run to end of line;
  * outside quotes all whitespace is removed, quotes are stripped;
  * section and key names are case-insensitive (stored lower-case);
  * [child]:parent copies parent values at the moment the section is declared;
  * duplicate sections are merged with a warning (the engine treats them as fatal).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


_INCLUDE_RE = re.compile(r'^#include(?:_if_exists)?\s+"?([^"]+?)"?\s*$', re.IGNORECASE)
_SECTION_RE = re.compile(r"^\[([^\]]+)\](?:\s*:\s*(.*))?$")


def decode_bytes(data: bytes) -> tuple[str, str]:
    """Return (text, encoding). Prefers UTF-8 with BOM, then UTF-8, then CP1251."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1251"), "cp1251"


def read_text_file(path: str | Path) -> tuple[str, str]:
    data = Path(path).read_bytes()
    return decode_bytes(data)


def parse_value(raw: str) -> str:
    """CInifile::_parse: remove whitespace outside quotes and drop quote characters."""
    out: list[str] = []
    inside = False
    for ch in raw:
        if ch.isspace():
            if inside:
                out.append(ch)
            continue
        if ch == '"':
            inside = not inside
            continue
        out.append(ch)
    return "".join(out).strip()


def strip_comment(line: str) -> str:
    """CInifile cuts the line at the first ';' or '//'."""
    semi = line.find(";")
    slash = line.find("//")
    cut = -1
    if semi >= 0:
        cut = semi
    if slash >= 0 and (cut < 0 or slash < cut):
        cut = slash
    if cut >= 0:
        line = line[:cut]
    return line.strip()


@dataclass
class OwnValue:
    value: str
    file: str          # path relative to the config root, posix style
    line: int          # 1-based line number
    section: str


@dataclass
class IniSection:
    name: str
    file: str = ""
    line: int = 0
    parents: list[str] = field(default_factory=list)
    values: dict[str, str] = field(default_factory=dict)
    own: dict[str, OwnValue] = field(default_factory=dict)

    def get(self, key: str, default: str | None = None) -> str | None:
        return self.values.get(key.lower(), default)

    def has(self, key: str) -> bool:
        return key.lower() in self.values


class XRayIni:
    """Loads a config file and all of its #include chain."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.sections: dict[str, IniSection] = {}
        self.files: list[str] = []
        self.warnings: list[str] = []
        self._stack: list[Path] = []

    # ------------------------------------------------------------------ helpers
    def _rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def _resolve_include(self, current: Path, inc: str) -> Path | None:
        inc = inc.strip().replace("\\", "/")
        if not inc:
            return None
        p = Path(inc)
        candidates: list[Path] = []
        if p.is_absolute():
            candidates.append(p)
        else:
            candidates.append(current.parent / inc)
            candidates.append(self.root / inc)
        for cand in candidates:
            if cand.exists() and cand.is_file():
                return cand
        return None

    def _get_section(self, name: str) -> IniSection:
        name = name.lower()
        sec = self.sections.get(name)
        if sec is None:
            sec = IniSection(name=name)
            self.sections[name] = sec
        return sec

    def _apply_section(
        self,
        name: str,
        parents: Iterable[str],
        file: str,
        line: int,
    ) -> IniSection:
        name = name.lower()
        existing = self.sections.get(name)
        if existing is not None and (existing.own or existing.file):
            self.warnings.append(
                f"duplicate section [{name}] in {file}:{line} "
                f"(first in {existing.file}:{existing.line}); merged"
            )
        sec = IniSection(name=name, file=file, line=line)
        for parent in parents:
            pname = parent.strip().lower()
            if not pname:
                continue
            psec = self.sections.get(pname)
            if psec is None:
                self.warnings.append(
                    f"section [{name}] inherits missing parent [{pname}] ({file}:{line})"
                )
                psec = IniSection(name=pname)
            for k, v in psec.values.items():
                sec.values[k] = v
            sec.parents.append(pname)
        # duplicate sections: keep previous own values as a base
        if existing is not None:
            for k, v in existing.values.items():
                sec.values.setdefault(k, v)
            if not sec.parents:
                sec.parents = list(existing.parents)
        self.sections[name] = sec
        return sec

    def _parse_line(
        self,
        raw: str,
        current: IniSection | None,
        file: str,
        line_no: int,
        current_path: Path,
    ) -> IniSection | None:
        line = strip_comment(raw)
        if not line:
            return current

        if line.startswith("#") and "#include" in line.lower():
            m = _INCLUDE_RE.match(line)
            if not m:
                self.warnings.append(f"bad include directive in {file}:{line_no}: {raw.strip()}")
                return current
            inc = m.group(1).strip()
            target = self._resolve_include(current_path, inc)
            if target is None:
                if "#include_if_exists" not in line.lower():
                    self.warnings.append(
                        f"missing include '{inc}' in {file}:{line_no}"
                    )
                return current
            self._load_file(target)
            return current

        if line.startswith("["):
            header = re.match(r"^\[([^\]]+)\](.*)$", line)
            if not header:
                self.warnings.append(f"bad section header in {file}:{line_no}: {raw.strip()}")
                return current
            name = header.group(1).strip()
            tail = header.group(2).strip()
            parents = []
            if tail.startswith(":"):
                parents = [p.strip() for p in tail[1:].split(",") if p.strip()]
            return self._apply_section(name, parents, file, line_no)

        if current is None:
            # keys before the first section are ignored by the engine
            return current

        if "=" in line:
            key, value = line.split("=", 1)
        else:
            key, value = line, ""
        key = key.strip().lower()
        if not key:
            return current
        value = parse_value(value)
        current.values[key] = value
        current.own[key] = OwnValue(value=value, file=file, line=line_no, section=current.name)
        return current

    def _load_file(self, path: Path) -> None:
        path = path.resolve()
        if path in self._stack:
            self.warnings.append(f"recursive include skipped: {self._rel(path)}")
            return
        if not path.exists() or not path.is_file():
            self.warnings.append(f"file not found: {path}")
            return
        self._stack.append(path)
        rel = self._rel(path)
        try:
            text, _enc = read_text_file(path)
            self.files.append(rel)
            current: IniSection | None = None
            for idx, raw in enumerate(text.splitlines(), start=1):
                current = self._parse_line(raw, current, rel, idx, path)
        finally:
            self._stack.pop()

    # ------------------------------------------------------------------ public
    def load(self, rel_path: str) -> "XRayIni":
        target = self.root / rel_path.replace("\\", "/")
        self._load_file(target)
        return self

    def load_abs(self, path: str | Path) -> "XRayIni":
        self._load_file(Path(path))
        return self

    def section(self, name: str) -> IniSection | None:
        return self.sections.get(name.lower())

    def get(self, section: str, key: str, default: str | None = None) -> str | None:
        sec = self.section(section)
        if sec is None:
            return default
        return sec.get(key, default)

    def has(self, section: str, key: str | None = None) -> bool:
        sec = self.section(section)
        if sec is None:
            return False
        return True if key is None else sec.has(key)

    def get_float(self, section: str, key: str, default: float = 0.0) -> float:
        raw = self.get(section, key)
        if raw is None or raw == "":
            return default
        try:
            return float(raw)
        except ValueError:
            return default

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        raw = self.get(section, key)
        if raw is None or raw == "":
            return default
        try:
            return int(float(raw))
        except ValueError:
            return default

    def get_bool(self, section: str, key: str, default: bool = False) -> bool:
        raw = self.get(section, key)
        if raw is None:
            return default
        return raw.strip().lower() in ("1", "true", "yes", "on")


def parse_ini_text(text: str, include_base: str | Path) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Parse an in-memory INI string with CInifile-like #include expansion.

    Used for CSpecificCharacter <supplies>, where the engine creates CInifile
    from a string with $game_config$ as the include path.
    """
    base = Path(include_base)
    root = XRayIni(base)
    # Create a virtual file path so relative includes resolve against include_base.
    virtual = base / "__supplies__.ltx"
    current: IniSection | None = None
    for idx, raw in enumerate(text.replace("\\n", "\n").splitlines(), start=1):
        current = root._parse_line(raw, current, "__supplies__", idx, virtual)
    return {name: dict(sec.values) for name, sec in root.sections.items()}, root.warnings
