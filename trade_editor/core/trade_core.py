#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OLR Trade Editor — core model.

This module contains everything that does not depend on Tkinter:

  * CP1251-safe LTX parsing/editing with byte-for-byte round-tripping
    (only edited lines are rewritten);
  * section inheritance resolver for the whole OLR gamedata config tree;
  * trade_*.ltx preset model (buy_condition / sell_condition / buy_supplies);
  * a faithful port of trade_manager.script's condlist parser;
  * an interactive condlist evaluator with a small xr_conditions shim;
  * the exact C++ price formula from trade2.cpp;
  * item/localisation/icon/info-portion lookup helpers.

No third-party dependencies are required here.  Pillow is only used by the
GUI for atlas icon extraction.
"""

from __future__ import annotations

import math
import os
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple

try:
    from .paths import GamePaths
except ImportError:  # direct `python core/trade_core.py`
    from paths import GamePaths

APP_TITLE = "OLR — trade editor"

# Effective X-Ray item classes we care about.  Anything not listed here is
# classified by section-name heuristics (see classify_section()).
CLASS_CATEGORIES: Dict[str, str] = {
    "ARTEFACT": "Артефакты",
    "AF_BAST": "Артефакты",
    "SCRPTART": "Артефакты",
    "AMMO": "Патроны",
    "A_VOG25": "Гранаты",
    "A_M209": "Патроны",
    "A_OG7B": "Патроны",
    "G_F1": "Гранаты",
    "G_RGD5": "Гранаты",
    "G_RPG7": "Гранаты",
    "II_FOODS": "Еда",
    "II_FOOD": "Еда",
    "II_BOTTL": "Напитки",
    "II_ANTIR": "Медицина",
    "II_BANDG": "Медицина",
    "II_MEDKI": "Медицина",
    "II_ACCUM": "Расходники",
    "II_ATTCH": "Расходники",
    "E_STLK": "Броня",
    "EQU_EXO": "Броня",
    "D_SIMDET": "Устройства",
    "D_AFCONT": "Устройства",
    "D_PDA": "Устройства",
    "D_HTORCH": "Устройства",
    "TORCH_S": "Устройства",
    "W_GLAUNC": "Обвесы",
    "W_SILENC": "Обвесы",
    "WP_SCOPE": "Обвесы",
}

ROLE_BUY = "buy"
ROLE_SELL = "sell"
ROLE_SUPPLIES = "supplies"

ROLE_TITLES = {
    ROLE_BUY: "Что у игрока покупает торговец (buy_condition)",
    ROLE_SELL: "Что торговец предлагает игроку (sell_condition)",
    ROLE_SUPPLIES: "Ассортимент торговца / поставки (buy_supplies)",
}

ROLE_SECTION_TITLES = {
    ROLE_BUY: "Покупает у игрока",
    ROLE_SELL: "Предлагает игроку",
    ROLE_SUPPLIES: "Ассортимент",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def read_text_cp1251(path: Path) -> str:
    raw = path.read_bytes()
    return raw.decode("cp1251")


def write_text_cp1251(path: Path, text: str, *, bom: bool = False) -> None:
    data = text.encode("cp1251")
    if bom:
        data = b"\xef\xbb\xbf" + data
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def split_eol(line: str) -> Tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def split_code_comment(body: str) -> Tuple[str, str]:
    """Split an LTX line into code and comment.

    X-Ray's CInifile treats both ';' and '//' as comment markers outside
    double quotes, and uses the earliest one.  Quoted values may contain
    them safely.
    """
    quoted = False
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if ch == '"':
            quoted = not quoted
        elif not quoted:
            if ch == ";":
                return body[:i], body[i:]
            if ch == "/" and i + 1 < n and body[i + 1] == "/":
                return body[:i], body[i:]
        i += 1
    return body, ""


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def parse_float(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    text = unquote(value)
    if not text:
        return None
    try:
        return float(text.split()[0].replace(",", "."))
    except (ValueError, IndexError):
        return None


def parse_int(value: Optional[str]) -> Optional[int]:
    f = parse_float(value)
    if f is None:
        return None
    return int(f)


_ATOI_RE = re.compile(r"^\s*([+-]?\d+)")
_ATOF_RE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))")


def atoi_like(value: str) -> Optional[int]:
    """C atoi(): leading integer, stops at the first non-digit."""
    m = _ATOI_RE.match(value or "")
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def atof_like(value: str) -> Optional[float]:
    """C atof(): leading float, stops at the first invalid character."""
    m = _ATOF_RE.match(value or "")
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def parse_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    text = unquote(value).strip().lower()
    if text in {"true", "1", "yes", "on"}:
        return True
    if text in {"false", "0", "no", "off"}:
        return False
    return default


def fmt_num(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"


# ---------------------------------------------------------------------------
# LTX document model with lossless edits
# ---------------------------------------------------------------------------

_HEADER_RE = re.compile(r"^\s*\[([^\]]+)\]\s*(?::\s*(.*?))?\s*$")


@dataclass
class LtxEntry:
    key: str
    value: str
    comment: str
    line_index: int
    has_equals: bool
    raw: str

    @property
    def key_lower(self) -> str:
        return self.key.lower()

    @property
    def is_empty(self) -> bool:
        return self.value.strip() == ""


@dataclass
class LtxSection:
    name: str                 # lower-case lookup name
    name_original: str        # spelling from the file
    parents: List[str]        # lower-case parent names, left-to-right
    header_index: int
    entries: List[LtxEntry] = field(default_factory=list)

    def entry(self, key: str) -> Optional[LtxEntry]:
        key = key.lower()
        found = None
        for e in self.entries:
            if e.key_lower == key:
                found = e
        return found

    def entries_for(self, key: str) -> List[LtxEntry]:
        key = key.lower()
        return [e for e in self.entries if e.key_lower == key]


class LtxDocument:
    """A parsed LTX file that can be edited and written back losslessly.

    Lines are kept exactly as read (including EOLs).  Editing one entry only
    replaces that single line; all comments, blank lines, tabs and the
    original CP1251 encoding are preserved.
    """

    def __init__(self, path: Optional[Path], text: str, *, newline: Optional[str] = None):
        self.path = Path(path) if path else None
        self.lines: List[str] = text.splitlines(keepends=True)
        if text and not self.lines:
            self.lines = [text]
        self.newline = newline or self._detect_newline(text)
        self.sections: List[LtxSection] = []
        self.section_map: Dict[str, LtxSection] = {}
        self.duplicate_sections: List[str] = []
        self._parse()

    @classmethod
    def from_file(cls, path: Path) -> "LtxDocument":
        raw = path.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        if bom:
            raw = raw[3:]
        text = raw.decode("cp1251")
        doc = cls(path, text)
        doc.had_bom = bom
        return doc

    @staticmethod
    def _detect_newline(text: str) -> str:
        crlf = text.count("\r\n")
        lf = text.count("\n") - crlf
        return "\r\n" if crlf >= lf and crlf > 0 else "\n"

    def _parse(self) -> None:
        self.sections = []
        self.section_map = {}
        self.duplicate_sections = []
        current: Optional[LtxSection] = None
        for index, full_line in enumerate(self.lines):
            body, _eol = split_eol(full_line)
            if index == 0 and body.startswith("\ufeff"):
                body = body[1:]
            code, comment = split_code_comment(body)
            if not code.strip():
                continue
            m = _HEADER_RE.match(code)
            if m:
                name_original = m.group(1).strip()
                name = name_original.lower()
                parents_raw = m.group(2) or ""
                parents = [p.strip().lower() for p in parents_raw.split(",") if p.strip()]
                section = LtxSection(name, name_original, parents, index)
                self.sections.append(section)
                if name in self.section_map:
                    self.duplicate_sections.append(name_original)
                else:
                    self.section_map[name] = section
                current = section
                continue
            if current is None:
                continue
            text = code.strip()
            if not text:
                continue
            if "=" in code:
                left, right = code.split("=", 1)
                key = left.strip()
                value = right.strip()
                if not key:
                    continue
                entry = LtxEntry(key, value, comment, index, True, body)
            else:
                key = text
                entry = LtxEntry(key, "", comment, index, False, body)
            current.entries.append(entry)

    @property
    def text(self) -> str:
        """Text exactly as it should be written back (BOM is not included)."""
        return "".join(self.lines)

    def save(self) -> None:
        if self.path is None:
            raise ValueError("document has no path")
        write_text_cp1251(self.path, self.text, bom=getattr(self, "had_bom", False))

    # -- lookup ------------------------------------------------------------

    def section(self, name: str) -> Optional[LtxSection]:
        return self.section_map.get(name.lower())

    def require_section(self, name: str) -> LtxSection:
        section = self.section(name)
        if section is None:
            raise KeyError(f"section [{name}] not found in {self.path}")
        return section

    # -- editing -----------------------------------------------------------

    def _replace_line(self, index: int, body: str) -> None:
        _old, eol = split_eol(self.lines[index])
        self.lines[index] = body + eol
        self._parse()

    def set_entry(self, section_name: str, key: str,
                  value: Optional[str] = None,
                  *, comment: Optional[str] = None,
                  create: bool = True,
                  insert_comment: str = "; added by trade editor") -> bool:
        """Set (or create) an entry.  value=None keeps the current value.

        Returns True when the file was modified.
        """
        section = self.section(section_name)
        if section is None:
            raise KeyError(f"section [{section_name}] not found")
        entry = section.entry(key)
        if entry is None:
            if not create:
                return False
            new_value = "" if value is None else value
            self.insert_entry(section_name, key, new_value, comment=insert_comment)
            return True

        old_body, _eol = split_eol(self.lines[entry.line_index])
        code, _old_comment = split_code_comment(old_body)
        if entry.has_equals:
            prefix = code[:code.index("=")]
        else:
            prefix = code
            if not prefix.endswith(("\t", " ")):
                prefix += "\t"
        new_value = entry.value if value is None else value
        new_comment = entry.comment if comment is None else comment
        if new_value:
            body = prefix + "= " + new_value
            if new_comment:
                body += "\t" + new_comment
        else:
            body = prefix.rstrip() + "\t\t\t\t"
            if new_comment:
                body += new_comment
        if body == old_body:
            return False
        self._replace_line(entry.line_index, body)
        return True

    def disable_entry(self, section_name: str, key: str) -> bool:
        section = self.section(section_name)
        if section is None:
            raise KeyError(f"section [{section_name}] not found")
        entry = section.entry(key)
        if entry is None:
            self.insert_entry(section_name, key, "", comment=";NO TRADE")
            return True
        comment = entry.comment or ";NO TRADE"
        return self.set_entry(section_name, key, "", comment=comment)

    def remove_entry(self, section_name: str, key: str) -> bool:
        section = self.section(section_name)
        if section is None:
            raise KeyError(f"section [{section_name}] not found")
        indexes = sorted({e.line_index for e in section.entries_for(key)}, reverse=True)
        if not indexes:
            return False
        for index in indexes:
            del self.lines[index]
        self._parse()
        return True

    def insert_entry(self, section_name: str, key: str, value: str = "",
                     *, comment: str = "") -> None:
        section = self.section(section_name)
        if section is None:
            raise KeyError(f"section [{section_name}] not found")
        if section.entry(key) is not None:
            self.set_entry(section_name, key, value, comment=comment)
            return
        insert_at = section.header_index + 1
        if section.entries:
            insert_at = max(e.line_index for e in section.entries) + 1
        if value:
            body = f"{key}\t= {value}"
            if comment:
                body += f"\t{comment}"
        else:
            body = f"{key}\t\t\t\t{comment or ';NO TRADE'}"
        self.lines.insert(insert_at, body + self.newline)
        self._parse()

    def insert_section(self, name: str, *, parents: Sequence[str] = (),
                       after: Optional[str] = None) -> None:
        if self.section(name) is not None:
            raise KeyError(f"section [{name}] already exists")
        header = f"[{name}]"
        if parents:
            header += ":" + ",".join(parents)
        insert_at = len(self.lines)
        if after:
            section = self.section(after)
            if section is not None:
                insert_at = len(self.lines)
                for idx in range(section.header_index + 1, len(self.lines)):
                    body, _ = split_eol(self.lines[idx])
                    code, _ = split_code_comment(body)
                    if _HEADER_RE.match(code):
                        insert_at = idx
                        break
        block = [header + self.newline, self.newline]
        if insert_at == len(self.lines) and self.lines and not self.lines[-1].endswith(("\n", "\r")):
            self.lines[-1] += self.newline
        self.lines[insert_at:insert_at] = block
        self._parse()


# ---------------------------------------------------------------------------
# Whole-config section database (for item cost/name/icon/inheritance)
# ---------------------------------------------------------------------------

@dataclass
class RawSection:
    name: str
    parents: List[str]
    values: Dict[str, str]
    source: Path
    line_no: int
    duplicate_values: List[str] = field(default_factory=list)


class GamedataDatabase:
    """Section database over OLR/gamedata/config/**.ltx.

    Includes are not followed: the whole tree is scanned, which is equivalent
    for lookup purposes and also catches files that are included indirectly.
    First definition wins (the game itself would fail on duplicates; in this
    tree duplicates are rare and normally intentional patches).
    """

    def __init__(self, paths: GamePaths):
        self.paths = paths
        self.sections: Dict[str, RawSection] = {}
        self.duplicates: List[Tuple[str, Path, Path]] = []
        self.parse_errors: List[Tuple[Path, str]] = []
        self._resolve_cache: Dict[Tuple[str, str], Optional[str]] = {}
        self.translations: Dict[str, str] = {}
        self.info_portions: Dict[str, str] = {}
        self.condition_functions: List[str] = []
        self.effect_functions: List[str] = []
        self.preset_usage: Dict[str, List[str]] = {}
        self._loaded = False

    def load(self, *, with_text: bool = True, with_scripts: bool = True) -> None:
        if self._loaded:
            return
        self._scan_ltx()
        if with_text:
            self._load_translations()
        if with_scripts:
            self._load_info_portions()
            self._load_condition_functions()
            self._load_preset_usage()
        self._loaded = True

    # -- scanning ----------------------------------------------------------

    def _scan_ltx(self) -> None:
        for path in sorted(self.paths.config.rglob("*.ltx")):
            try:
                text = path.read_text(encoding="cp1251", errors="strict")
            except (UnicodeDecodeError, OSError) as exc:
                self.parse_errors.append((path, str(exc)))
                try:
                    text = path.read_text(encoding="cp1251", errors="replace")
                except OSError:
                    continue
            try:
                self._scan_text(path, text)
            except Exception as exc:  # pathological config must not kill the app
                self.parse_errors.append((path, f"{type(exc).__name__}: {exc}"))

    def _scan_text(self, path: Path, text: str) -> None:
        current: Optional[RawSection] = None
        for line_no, full_line in enumerate(text.splitlines(), 1):
            body, _ = split_eol(full_line)
            code, _comment = split_code_comment(body)
            if not code.strip():
                continue
            m = _HEADER_RE.match(code)
            if m:
                name = m.group(1).strip().lower()
                parents_raw = m.group(2) or ""
                parents = [p.strip().lower() for p in parents_raw.split(",") if p.strip()]
                existing = self.sections.get(name)
                if existing is not None:
                    self.duplicates.append((name, existing.source, path))
                    # Keep the first definition; skip this duplicate body.
                    current = None
                    continue
                current = RawSection(name, parents, {}, path, line_no)
                self.sections[name] = current
                continue
                current = RawSection(name, parents, {}, path, line_no)
                self.sections[name] = current
                continue
            if current is None:
                continue
            text_part = code.strip()
            if not text_part:
                continue
            if "=" in code:
                left, right = code.split("=", 1)
                key = left.strip().lower()
                value = right.strip()
            else:
                key = text_part.lower()
                value = ""
            if not key:
                continue
            if key in current.values:
                # CInifile stores one value; the last line wins.
                current.duplicate_values.append(key)
            current.values[key] = value

    # -- property resolution ----------------------------------------------

    def resolve(self, section: str, key: str, _seen: Optional[Set[str]] = None) -> Optional[str]:
        section = section.lower()
        key = key.lower()
        cache_key = (section, key)
        if cache_key in self._resolve_cache:
            return self._resolve_cache[cache_key]
        seen = _seen or set()
        if section in seen:
            return None
        seen.add(section)
        raw = self.sections.get(section)
        if raw is None:
            self._resolve_cache[cache_key] = None
            return None
        if key in raw.values:
            self._resolve_cache[cache_key] = raw.values[key]
            return raw.values[key]
        resolved: Optional[str] = None
        # X-Ray copies parents left-to-right, so the rightmost parent wins.
        for parent in raw.parents:
            value = self.resolve(parent, key, set(seen))
            if value is not None:
                resolved = value
        self._resolve_cache[cache_key] = resolved
        return resolved

    def resolve_float(self, section: str, key: str) -> Optional[float]:
        return parse_float(self.resolve(section, key))

    def resolve_int(self, section: str, key: str) -> Optional[int]:
        return parse_int(self.resolve(section, key))

    def resolve_bool(self, section: str, key: str, default: bool = False) -> bool:
        return parse_bool(self.resolve(section, key), default)

    def section_exists(self, section: str) -> bool:
        return section.lower() in self.sections

    def section_source(self, section: str) -> Optional[Path]:
        raw = self.sections.get(section.lower())
        return raw.source if raw else None

    # -- item helpers ------------------------------------------------------

    def item_cost(self, section: str) -> Optional[int]:
        return self.resolve_int(section, "cost")

    def item_class(self, section: str) -> str:
        return (self.resolve(section, "class") or "").strip()

    def item_name_key(self, section: str) -> Optional[str]:
        value = self.resolve(section, "inv_name")
        return unquote(value) if value else None

    def item_name(self, section: str) -> str:
        key = self.item_name_key(section)
        if key:
            translated = self.translations.get(key)
            if translated:
                return translated
            return key
        return section

    def item_short_name(self, section: str) -> str:
        value = self.resolve(section, "inv_name_short")
        if value:
            key = unquote(value)
            return self.translations.get(key, key) or key
        return self.item_name(section)

    def item_icon_rect(self, section: str) -> Optional[Tuple[int, int, int, int]]:
        x = self.resolve_int(section, "inv_grid_x")
        y = self.resolve_int(section, "inv_grid_y")
        w = self.resolve_int(section, "inv_grid_width")
        h = self.resolve_int(section, "inv_grid_height")
        if None in (x, y, w, h) or w <= 0 or h <= 0:
            return None
        return int(x), int(y), int(w), int(h)

    def item_can_trade(self, section: str) -> bool:
        return self.resolve_bool(section, "can_trade", True)

    def item_quest(self, section: str) -> bool:
        return self.resolve_bool(section, "quest_item", False)

    def classify_section(self, section: str) -> str:
        cls = self.item_class(section).upper()
        if cls in CLASS_CATEGORIES:
            return CLASS_CATEGORIES[cls]
        if cls.startswith("WP_"):
            return "Оружие"
        if cls.startswith("W_"):
            return "Обвесы"
        s = section.lower()
        if s.startswith("af_"):
            return "Артефакты"
        if s.startswith(("ammo_", "grenade_")):
            return "Патроны" if s.startswith("ammo_") else "Гранаты"
        if s.startswith("wpn_addon"):
            return "Обвесы"
        if s.startswith("wpn_"):
            return "Оружие"
        if "outfit" in s:
            return "Броня"
        if any(k in s for k in ("medkit", "bandage", "antirad", "med_", "snotvornoe",
                                "psy_stabil", "energy_drink", "anti_beshenstvo")):
            return "Медицина"
        if s.startswith("mutant_"):
            return "Части мутантов"
        if any(k in s for k in ("vodka", "conserva", "kolbasa", "bread", "water",
                                "sigaret", "rat_food", "crow_food")):
            return "Еда"
        if any(k in s for k in ("detector_", "device_", "battery_", "razradnik",
                                "car_accum", "exo_acum", "kanistra", "capsule")):
            return "Устройства"
        if any(k in s for k in ("jornal", "doki", "xlam", "quest", "dnevnik")):
            return "Квестовые"
        return "Прочее"

    def is_item_candidate(self, section: str) -> bool:
        if not self.section_exists(section):
            return False
        cls = self.item_class(section)
        cost = self.item_cost(section)
        name = self.item_name_key(section)
        if cost is None and not name and not cls:
            return False
        if section.startswith(("trader", "supplies_", "generic_", "empty_",
                               "barman_", "dolg_", "duty_", "freedom_",
                               "ecolog_", "trader_", "never")):
            return False
        if section in {"trader", "buy_condition", "sell_condition",
                       "buy_supplies", "need_restore_money"}:
            return False
        return True

    # -- localisation ------------------------------------------------------

    def _load_translations(self) -> None:
        if not self.paths.text_rus.exists():
            return
        for path in sorted(self.paths.text_rus.rglob("*.xml")):
            try:
                data = path.read_bytes()
                root = ET.fromstring(data)
            except (ET.ParseError, OSError):
                try:
                    text = path.read_text(encoding="cp1251", errors="replace")
                except OSError:
                    continue
                for m in re.finditer(
                        r'<string\s+id="([^"]+)"\s*>\s*<text>(.*?)</text>\s*</string>',
                        text, re.S | re.I):
                    key, val = m.group(1), m.group(2)
                    val = (val.replace("&lt;", "<").replace("&gt;", ">")
                           .replace("&quot;", '"').replace("&amp;", "&"))
                    self.translations.setdefault(key, val.strip())
                continue
            for node in root.iter():
                if node.tag.lower() != "string":
                    continue
                key = node.attrib.get("id")
                if not key:
                    continue
                text = "".join(node.itertext()).strip()
                if text:
                    self.translations.setdefault(key, text)

    # -- info portions -----------------------------------------------------

    def _load_info_portions(self) -> None:
        for directory in self.paths.infoportion_dirs:
            if not directory.exists():
                continue
            for path in sorted(directory.rglob("*.xml")):
                try:
                    root = ET.fromstring(path.read_bytes())
                except (ET.ParseError, OSError):
                    continue
                for node in root.iter():
                    if node.tag.lower() != "info_portion":
                        continue
                    ident = node.attrib.get("id")
                    if not ident:
                        continue
                    text = ""
                    for child in node:
                        if child.tag.lower() in {"text", "name"} and (child.text or "").strip():
                            text = (child.text or "").strip()
                            break
                    self.info_portions.setdefault(ident, text)

    # -- Lua helper names --------------------------------------------------

    def _load_condition_functions(self) -> None:
        for name, target in (("xr_conditions.script", self.condition_functions),
                             ("xr_effects.script", self.effect_functions)):
            path = self.paths.scripts / name
            if not path.exists():
                continue
            try:
                text = path.read_text(encoding="cp1251", errors="replace")
            except OSError:
                continue
            target.extend(re.findall(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
                                     text, re.M))

    def _load_preset_usage(self) -> None:
        base = self.paths.scripts_config
        if not base.exists():
            return
        for path in sorted(base.rglob("*.ltx")):
            try:
                text = path.read_text(encoding="cp1251", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                code, _ = split_code_comment(line)
                m = re.match(r"^\s*trade\s*=\s*(.+?)\s*$", code, re.I)
                if not m:
                    continue
                value = m.group(1).strip().strip('"').replace("/", "\\")
                filename = Path(value).name.lower()
                rel = path.relative_to(base)
                self.preset_usage.setdefault(filename, []).append(str(rel))

    # -- item universe -----------------------------------------------------

    def build_item_universe(self, extra: Iterable[str] = ()) -> List[str]:
        names: Set[str] = set()
        for section in self.sections:
            if self.is_item_candidate(section):
                names.add(section)
        for section in extra:
            if self.section_exists(section):
                names.add(section.lower())
        return sorted(names, key=lambda s: (self.classify_section(s), self.item_name(s).lower(), s))


# ---------------------------------------------------------------------------
# trade_manager.script condlist parser (faithful port)
# ---------------------------------------------------------------------------

@dataclass
class Infop:
    sign: str
    name: str = ""
    required: Optional[bool] = None
    prob: Optional[float] = None
    func: Optional[str] = None
    expected: Optional[bool] = None
    params: List[str] = field(default_factory=list)
    error: Optional[str] = None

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
            return f"ОШИБКА: {self.error}"
        if self.prob is not None:
            return f"~{self.prob:g}%"
        if self.func:
            params = ":" .join(self.params)
            inside = f"({params})" if self.params else ""
            return f"{self.sign}{self.func}{inside}"
        prefix = "+" if self.required else "-"
        return f"{prefix}{self.name}"


_INFOP_RE = re.compile(r"([+\-~=!])([^\s+\-~=!]+)")


def parse_infop(src: Optional[str]) -> List[Infop]:
    """Port of xr_logic.parse_infop / trade_manager.parse_infop1."""
    result: List[Infop] = []
    if not src:
        return result
    for m in _INFOP_RE.finditer(src):
        sign, rest = m.group(1), m.group(2)
        params: List[str] = []
        name = rest
        at = rest.find("(")
        if at >= 0:
            if not rest.endswith(")"):
                result.append(Infop(sign=sign, error=f"незакрытая скобка в '{rest}'"))
                continue
            params_raw = rest[at + 1:-1]
            params = [p for p in re.findall(r"[^:]+", params_raw)]
            name = rest[:at]
        if sign == "+":
            result.append(Infop("+", name=name, required=True))
        elif sign == "-":
            result.append(Infop("-", name=name, required=False))
        elif sign == "~":
            try:
                prob = float(name)
            except ValueError:
                result.append(Infop("~", name=name, error=f"'{name}' не число"))
                continue
            result.append(Infop("~", name=name, prob=prob))
        elif sign == "=":
            result.append(Infop("=", func=name, expected=True, params=params))
        elif sign == "!":
            result.append(Infop("!", func=name, expected=False, params=params))
        else:
            result.append(Infop(sign=sign, name=name, error=f"неизвестный знак '{sign}'"))
    return result


@dataclass
class CondClause:
    index: int
    raw: str
    checks: List[Infop] = field(default_factory=list)
    sets: List[Infop] = field(default_factory=list)
    target_raw: str = ""
    target: str = ""
    error: Optional[str] = None

    @property
    def target_is_never(self) -> bool:
        return self.target.lower() == "never"

    def checks_text(self) -> str:
        if not self.checks:
            return "(без условий)"
        return " ".join(c.describe() for c in self.checks)

    def sets_text(self) -> str:
        if not self.sets:
            return ""
        return " ".join(c.describe() for c in self.sets)


def parse_condlist(src: Optional[str]) -> List[CondClause]:
    """Port of trade_manager.parse_condlist1().

    Important differences from xr_logic's full parser are reproduced exactly:
      * the source is split on every comma, so commas cannot be used inside
        function parameters (use ':');
      * only the first {...} block and the first %...% block are recognised;
      * the target section is everything left, with leading spaces stripped
        but trailing spaces kept (which would break section lookup).
    """
    clauses: List[CondClause] = []
    if not src or not src.strip():
        return clauses
    for index, match in enumerate(re.finditer(r"[^,]+", src), 1):
        chunk = match.group(0).lstrip()
        clause = CondClause(index=index, raw=chunk)

        check_match = re.search(r"\{([^}]*)\}", chunk)
        if check_match:
            clause.checks = parse_infop(check_match.group(1))
            chunk = chunk[:check_match.start()] + chunk[check_match.end():]

        set_match = re.search(r"%([^%]+)%", chunk)
        if set_match:
            clause.sets = parse_infop(set_match.group(1))
            chunk = chunk[:set_match.start()] + chunk[set_match.end():]

        clause.target_raw = chunk
        clause.target = chunk.strip()
        if not clause.target:
            clause.error = "пустое имя секции"
        elif clause.target.lower() == "never":
            pass
        elif "{" in clause.target or "}" in clause.target:
            clause.error = "лишний/пустой блок {…}"
        elif "%" in clause.target:
            clause.error = "лишний блок %…%"
        if any(c.error for c in clause.checks) or any(c.error for c in clause.sets):
            clause.error = clause.error or "ошибка в условиях"
        clauses.append(clause)
    return clauses


# ---------------------------------------------------------------------------
# Condlist simulation
# ---------------------------------------------------------------------------

@dataclass
class SimState:
    infos: Set[str] = field(default_factory=set)
    actor_community: str = "actor"
    is_day: bool = True
    level: str = ""
    npc_community: str = ""
    npc_rank: str = ""
    npc_profile: str = ""
    dist_to_actor: float = 10.0
    actor_items: Set[str] = field(default_factory=set)
    trade_exchanged: bool = False
    trading: bool = False
    overrides: Dict[str, bool] = field(default_factory=dict)
    seed: int = 1
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def reroll(self, seed: Optional[int] = None) -> None:
        if seed is not None:
            self.seed = seed
        self._rng = random.Random(self.seed)


@dataclass
class SimResult:
    target: Optional[str]
    clause: Optional[CondClause]
    applied_sets: List[Infop] = field(default_factory=list)
    infos_after: Set[str] = field(default_factory=set)
    unknown_functions: List[str] = field(default_factory=list)
    matched_checks: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def _param_num(params: Sequence[str], index: int = 0) -> Optional[float]:
    if index >= len(params):
        return None
    try:
        return float(params[index].replace(",", "."))
    except ValueError:
        return None


def _eval_func(name: str, params: Sequence[str], state: SimState) -> Tuple[bool, bool]:
    """Return (value, known).  Mirrors the most useful xr_conditions."""
    n = name.lower()
    if n == "actor_in_dolg":
        return state.actor_community == "actor_dolg", True
    if n == "actor_in_freedom":
        return state.actor_community == "actor_freedom", True
    if n == "is_day":
        return state.is_day, True
    if n == "actor_on_level":
        return bool(params) and params[0].lower() == state.level.lower(), True
    if n == "npc_community":
        return bool(params) and params[0].lower() == state.npc_community.lower(), True
    if n == "npc_rank":
        return bool(params) and params[0].lower() == state.npc_rank.lower(), True
    if n == "npc_profile":
        return bool(params) and params[0].lower() == state.npc_profile.lower(), True
    if n == "actor_has_item":
        return bool(params) and params[0].lower() in {i.lower() for i in state.actor_items}, True
    if n in {"dist_to_actor_le", "dist_to_actor_ge"}:
        limit = _param_num(params)
        if limit is None:
            return False, True
        return (state.dist_to_actor <= limit if n.endswith("le")
                else state.dist_to_actor >= limit), True
    if n == "trade_exchanged":
        return state.trade_exchanged, True
    if n == "trading":
        return state.trading, True
    if n in state.overrides:
        return state.overrides[n], True
    return False, False


def evaluate_condlist(clauses: Sequence[CondClause], state: SimState) -> SimResult:
    """Evaluate clauses in file order, like xr_logic.pick_section_from_condlist."""
    result = SimResult(target=None, clause=None, infos_after=set(state.infos))
    for clause in clauses:
        if clause.error:
            result.notes.append(f"Клауза {clause.index}: {clause.error} — пропущена")
            continue
        ok = True
        matched: List[str] = []
        for check in clause.checks:
            if check.error:
                ok = False
                result.notes.append(f"Клауза {clause.index}: {check.error}")
                break
            if check.kind == "prob":
                roll = state._rng.randint(1, 100)
                passed = (check.prob or 0) >= roll
                matched.append(f"~{check.prob:g}% (бросок {roll}) -> {'да' if passed else 'нет'}")
            elif check.kind == "func":
                value, known = _eval_func(check.func or "", check.params, state)
                if not known:
                    result.unknown_functions.append(check.func or "")
                passed = value if check.expected else not value
                matched.append(f"{check.describe()} -> {'да' if passed else 'нет'}")
            else:
                has = check.name in state.infos
                passed = has if check.required else not has
                matched.append(f"{check.describe()} -> {'да' if passed else 'нет'}")
            if not passed:
                ok = False
                break
        if not ok:
            continue
        # matched: apply infoportion side effects (they happen in the game!)
        infos_after = set(state.infos)
        applied: List[Infop] = []
        for effect in clause.sets:
            applied.append(effect)
            if effect.kind == "info":
                if effect.required:
                    infos_after.add(effect.name)
                else:
                    infos_after.discard(effect.name)
            elif effect.kind == "func":
                # We cannot execute Lua effects; record them and let the UI
                # show that they happen.
                pass
        result.target = None if clause.target_is_never else clause.target
        result.clause = clause
        result.applied_sets = applied
        result.infos_after = infos_after
        result.matched_checks = matched
        return result
    return result


def base_section(clauses: Sequence[CondClause]) -> Optional[str]:
    """The first unconditional 'else' section (engine picks the first match)."""
    for clause in clauses:
        if clause.error or clause.target_is_never:
            continue
        if not clause.checks:
            return clause.target
    for clause in clauses:
        if not clause.error and not clause.target_is_never:
            return clause.target
    return None


# ---------------------------------------------------------------------------
# Trade preset model
# ---------------------------------------------------------------------------

@dataclass
class FactorState:
    """State of one item line in a buy/sell section."""
    kind: str                 # 'disabled', 'explicit', 'invalid'
    friend: Optional[float] = None
    enemy: Optional[float] = None
    error: Optional[str] = None

    @property
    def disabled(self) -> bool:
        return self.kind == "disabled"

    @property
    def explicit(self) -> bool:
        return self.kind == "explicit"


def parse_factor_value(value: str) -> FactorState:
    text = value.strip()
    if not text:
        return FactorState("disabled")
    # CInifile/_GetItemCount splits strictly on commas.  A decimal comma
    # such as "1, 0,6" is three items and makes trade_parameters::process
    # throw "Invalid parameters in section".  Mirror that exactly.
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 2:
        return FactorState("invalid",
                           error=f"нужно ровно 2 числа через запятую, найдено "
                                 f"{len(parts)}: '{text}'")
    friend = atof_like(parts[0])
    enemy = atof_like(parts[1])
    if friend is None or enemy is None:
        return FactorState("invalid", error=f"не число: '{text}'")
    if not (math.isfinite(friend) and math.isfinite(enemy)):
        return FactorState("invalid", error="NaN/Inf")
    return FactorState("explicit", friend, enemy)


@dataclass
class SupplyItem:
    section: str
    count: int
    probability: float
    raw_value: str
    line_index: int
    entry: LtxEntry
    error: Optional[str] = None

    @property
    def expected(self) -> float:
        return self.count * self.probability

    @property
    def p_at_least_one(self) -> float:
        if self.probability <= 0:
            return 0.0
        if self.probability >= 1:
            return 1.0
        return 1.0 - (1.0 - self.probability) ** self.count


@dataclass
class TradePreset:
    path: Path
    doc: LtxDocument

    # -- trader section ----------------------------------------------------

    @property
    def trader_section(self) -> Optional[LtxSection]:
        return self.doc.section("trader")

    def trader_value(self, key: str) -> Optional[str]:
        section = self.trader_section
        if section is None:
            return None
        entry = section.entry(key)
        return entry.value if entry else None

    @property
    def buy_condition_src(self) -> Optional[str]:
        return self.trader_value("buy_condition")

    @property
    def sell_condition_src(self) -> Optional[str]:
        return self.trader_value("sell_condition")

    @property
    def buy_supplies_src(self) -> Optional[str]:
        return self.trader_value("buy_supplies")

    @property
    def need_restore_money(self) -> bool:
        return parse_bool(self.trader_value("need_restore_money"), False)

    def condlist(self, role: str) -> List[CondClause]:
        src = {
            ROLE_BUY: self.buy_condition_src,
            ROLE_SELL: self.sell_condition_src,
            ROLE_SUPPLIES: self.buy_supplies_src,
        }.get(role)
        return parse_condlist(src)

    def active_section(self, role: str, state: Optional[SimState] = None) -> Optional[str]:
        clauses = self.condlist(role)
        if state is not None:
            return evaluate_condlist(clauses, state).target
        return base_section(clauses)

    # -- sections ----------------------------------------------------------

    def content_sections(self) -> List[LtxSection]:
        return [s for s in self.doc.sections if s.name != "trader"]

    def section(self, name: str) -> Optional[LtxSection]:
        return self.doc.section(name)

    def entries(self, section_name: str) -> List[LtxEntry]:
        section = self.section(section_name)
        if section is None:
            return []
        # CInifile keeps one line per key (last wins); expose the effective one.
        seen: Dict[str, LtxEntry] = {}
        order: List[str] = []
        for entry in section.entries:
            if entry.key_lower not in seen:
                order.append(entry.key_lower)
            seen[entry.key_lower] = entry
        return [seen[k] for k in order]

    def entry_map(self, section_name: str) -> Dict[str, LtxEntry]:
        return {e.key_lower: e for e in self.entries(section_name)}

    def duplicate_entries(self, section_name: str) -> List[str]:
        section = self.section(section_name)
        if section is None:
            return []
        counts: Dict[str, int] = {}
        for entry in section.entries:
            counts[entry.key_lower] = counts.get(entry.key_lower, 0) + 1
        return [k for k, n in counts.items() if n > 1]

    def factor_state(self, section_name: str, item: str) -> FactorState:
        entry = self.entry_map(section_name).get(item.lower())
        if entry is None:
            return FactorState("absent")
        return parse_factor_value(entry.value)

    def supply_items(self, section_name: str) -> List[SupplyItem]:
        items: List[SupplyItem] = []
        for entry in self.entries(section_name):
            # CPurchaseList uses _GetItemCount (comma count) and requires
            # exactly two parameters: count and probability.
            parts = [p.strip() for p in entry.value.split(",")]
            error = None
            if len(parts) != 2:
                error = (f"нужно ровно 2 значения через запятую (count, probability), "
                         f"найдено {len(parts)}: '{entry.value.strip()}'")
            count = atoi_like(parts[0]) if parts else None
            prob = atof_like(parts[1]) if len(parts) >= 2 else None
            if count is None:
                error = error or f"count не число: '{entry.value.strip()}'"
                count = 0
            if prob is None:
                error = error or f"probability не число: '{entry.value.strip()}'"
                prob = 0.0
            items.append(SupplyItem(entry.key_lower, count, prob, entry.value,
                                    entry.line_index, entry, error))
        return items

    # -- roles -------------------------------------------------------------

    def role_targets(self, role: str) -> List[str]:
        return [c.target for c in self.condlist(role) if c.target and not c.error]

    def section_roles(self) -> Dict[str, List[str]]:
        result: Dict[str, List[str]] = {}
        for role in (ROLE_BUY, ROLE_SELL, ROLE_SUPPLIES):
            for target in self.role_targets(role):
                result.setdefault(target, [])
                if role not in result[target]:
                    result[target].append(role)
        return result

    def set_condlist(self, role: str, source: str) -> None:
        key = {
            ROLE_BUY: "buy_condition",
            ROLE_SELL: "sell_condition",
            ROLE_SUPPLIES: "buy_supplies",
        }[role]
        if self.trader_section is None:
            raise KeyError(f"{self.path.name}: no [trader] section")
        self.doc.set_entry("trader", key, source, create=True)

    # -- validation --------------------------------------------------------

    def validate(self, db: GamedataDatabase) -> List["Issue"]:
        issues: List[Issue] = []
        if self.trader_section is None:
            issues.append(Issue("error", "trader", None,
                                "Нет секции [trader] — trade_manager.trade_init упадёт"))
        for key in ("buy_condition", "sell_condition"):
            if not self.trader_value(key):
                issues.append(Issue("error", "trader", key,
                                    f"Отсутствует обязательная строка {key}"))
        if self.trader_section is not None:
            for role, key in ((ROLE_BUY, "buy_condition"),
                              (ROLE_SELL, "sell_condition"),
                              (ROLE_SUPPLIES, "buy_supplies")):
                src = self.trader_value(key)
                if not src:
                    if role == ROLE_SUPPLIES and self.trader_value(key) is not None:
                        issues.append(Issue(
                            "error", "trader", key,
                            "Строка buy_supplies существует, но пуста: Lua считает "
                            "пустую строку истинной, далее pick_section вернёт nil и "
                            "buy_supplies(cfg, nil) упадёт. Удалите строку или задайте "
                            "condlist."))
                    continue
                clauses = parse_condlist(src)
                if not clauses:
                    issues.append(Issue("error", "trader", key, "Пустой condlist"))
                    continue
                has_else = any(not c.checks and not c.error for c in clauses)
                if not has_else:
                    severity = "error" if role == ROLE_SUPPLIES else "warning"
                    issues.append(Issue(
                        severity, "trader", key,
                        "Нет безусловной else-клаузы. При отсутствии совпадения "
                        "скрипт передаст nil в C++ (assert) или оставит старые "
                        "коэффициенты; для buy_supplies это гарантированный вылет."))
                for clause in clauses:
                    if clause.error:
                        issues.append(Issue("error", key, clause.raw, clause.error))
                        continue
                    if clause.target_is_never:
                        issues.append(Issue(
                            "error" if role == ROLE_SUPPLIES else "warning",
                            key, clause.raw,
                            "'never' в trade-condlist превращается в nil "
                            "(для buy_supplies это гарантированный вылет)"))
                        continue
                    if clause.target != clause.target.strip():
                        pass
                    if clause.target_raw != clause.target_raw.rstrip():
                        issues.append(Issue("warning", key, clause.raw,
                                            "Пробелы после имени секции станут частью "
                                            "имени и section_exist() не найдёт её"))
                    if not db.section_exists(clause.target):
                        issues.append(Issue("error", key, clause.raw,
                                            f"Секция [{clause.target}] не существует"))
                    if clause.sets:
                        issues.append(Issue("warning", key, clause.raw,
                                            "Блок %…% меняет инфопорции игрока при каждом "
                                            "пересчёте торговли — это побочный эффект"))
                    for effect in clause.sets:
                        if effect.kind == "func" and effect.func not in db.effect_functions:
                            issues.append(Issue("error", key, clause.raw,
                                                f"xr_effects.{effect.func} не существует"))
                    for check in clause.checks:
                        if check.kind == "func" and check.func not in db.condition_functions:
                            issues.append(Issue("error", key, clause.raw,
                                                f"xr_conditions.{check.func} не существует"))
                        if check.kind == "prob":
                            if check.prob is None or check.prob < 0 or check.prob > 100:
                                issues.append(Issue("warning", key, clause.raw,
                                                    f"Вероятность ~{check.prob} вне 0..100"))
            need_restore = self.trader_value("need_restore_money")
            if need_restore is not None and parse_float(need_restore) is None \
                    and parse_bool(need_restore, None) is None:  # type: ignore[arg-type]
                issues.append(Issue("error", "trader", "need_restore_money",
                                    "Ожидается true/false"))

        # section body validation
        roles = self.section_roles()
        for section in self.content_sections():
            section_roles = roles.get(section.name, [])
            for dup in self.duplicate_entries(section.name):
                issues.append(Issue("warning", section.name, dup,
                                    "Дублирующаяся строка: CInifile оставит последнюю"))
            if ROLE_SUPPLIES in section_roles:
                for item in self.supply_items(section.name):
                    if item.error:
                        issues.append(Issue("error", section.name, item.section,
                                            item.error + " — CPurchaseList выбросит "
                                            "исключение 'Invalid parameters in section'"))
                        continue
                    if item.count <= 0:
                        issues.append(Issue("error", section.name, item.section,
                                            f"count={item.count}; CPurchaseList требует >= 1 "
                                            "(atoi() усекает дробную часть)"))
                    if item.probability <= 0 or item.probability > 1:
                        issues.append(Issue("warning", section.name, item.section,
                                            f"probability={item.probability:g}; ожидается 0..1 "
                                            "(движок сравнивает randF() > p)"))
                    if not db.section_exists(item.section):
                        issues.append(Issue("error", section.name, item.section,
                                            "Предметная секция не существует"))
                    elif db.item_cost(item.section) is None:
                        issues.append(Issue("warning", section.name, item.section,
                                            "У предмета нет cost — цена будет 0"))
            if ROLE_BUY in section_roles or ROLE_SELL in section_roles:
                for entry in self.entries(section.name):
                    key = entry.key_lower
                    disabled = not entry.value.strip()
                    if disabled:
                        # A bare key is the engine's "NO TRADE" marker; it is
                        # harmless even if the section no longer exists.
                        continue
                    if not db.section_exists(key):
                        issues.append(Issue("error", section.name, key,
                                            "Предметная секция не существует, но строка "
                                            "включает предмет в торговлю"))
                        continue
                    if not db.item_can_trade(key):
                        issues.append(Issue("warning", section.name, key,
                                            "can_trade=false — предмет всё равно нельзя "
                                            "продать/купить через торговлю"))
                    if db.item_quest(key):
                        issues.append(Issue("warning", section.name, key,
                                            "quest_item=true — предмет исключён из торговли"))
                    if db.item_cost(key) is None:
                        issues.append(Issue("warning", section.name, key,
                                            "Нет cost — итоговая цена будет 0"))
                    if not entry.value.strip():
                        continue
                    state = parse_factor_value(entry.value)
                    if state.kind != "explicit":
                        issues.append(Issue("error", section.name, key,
                                            state.error or "Некорректное значение"))
                        continue
                    if state.friend is not None and state.friend < 0:
                        issues.append(Issue("error", section.name, key,
                                            "friend_factor < 0 — цена станет отрицательной"))
                    if state.enemy is not None and state.enemy < 0:
                        issues.append(Issue("error", section.name, key,
                                            "enemy_factor < 0 — цена станет отрицательной"))
                    if ROLE_BUY in section_roles and state.friend is not None \
                            and state.enemy is not None and state.friend < state.enemy:
                        issues.append(Issue("info", section.name, key,
                                            "buy: friend < enemy — друг будет получать меньше, "
                                            "чем враг (проверьте порядок чисел)"))
                    if ROLE_SELL in section_roles and state.friend is not None \
                            and state.enemy is not None and state.friend > state.enemy:
                        issues.append(Issue("info", section.name, key,
                                            "sell: friend > enemy — друг будет платить больше, "
                                            "чем враг (обычно наоборот)"))
        return issues


@dataclass
class Issue:
    severity: str             # error / warning / info
    section: str
    item: Optional[str]
    message: str

    def format(self) -> str:
        icon = {"error": "✖", "warning": "⚠", "info": "ℹ"}.get(self.severity, "•")
        where = self.section
        if self.item:
            where += f" / {self.item}"
        return f"{icon} [{where}] {self.message}"


@dataclass
class CommaFix:
    section: str
    item: str
    old: str
    new: str
    reason: str

    def format(self) -> str:
        return f"[{self.section}] {self.item}: '{self.old}' → '{self.new}' ({self.reason})"


def find_comma_fixes(preset: "TradePreset") -> List[CommaFix]:
    """Find unambiguous decimal-comma / missing-comma mistakes.

    Only patterns where the intended value is obvious are returned:
      * three comma parts with a lone zero in the middle: 1, 0,6 -> 1, 0.6
      * one comma part but two whitespace-separated numbers: 2   0.8 -> 2, 0.8

    Fractional supply counts (0.7, 0.6) are intentionally NOT guessed.
    """
    fixes: List[CommaFix] = []
    for section in preset.content_sections():
        for entry in preset.entries(section.name):
            value = entry.value.strip()
            if not value:
                continue
            parts = [p.strip() for p in value.split(",")]
            if len(parts) == 3 and parts[1] == "0" and parts[2].isdigit():
                new = f"{parts[0]}, 0.{parts[2]}"
                fixes.append(CommaFix(section.name, entry.key, value, new,
                                      "десятичная запятая"))
                continue
            if len(parts) == 1:
                m = re.match(r"^\s*(\d+)\s+([0-9]*\.[0-9]+)\s*$", value)
                if m:
                    new = f"{m.group(1)}, {m.group(2)}"
                    fixes.append(CommaFix(section.name, entry.key, value, new,
                                          "пропущена запятая"))
    return fixes


# ---------------------------------------------------------------------------
# Preset catalog
# ---------------------------------------------------------------------------

class PresetCatalog:
    def __init__(self, paths: GamePaths):
        self.paths = paths
        self.presets: List[TradePreset] = []
        self.by_name: Dict[str, TradePreset] = {}

    def load(self) -> None:
        self.presets = []
        self.by_name = {}
        for path in self.paths.trade_files():
            doc = LtxDocument.from_file(path)
            preset = TradePreset(path, doc)
            self.presets.append(preset)
            self.by_name[path.name.lower()] = preset

    def get(self, name: str) -> Optional[TradePreset]:
        return self.by_name.get(Path(name).name.lower())


# ---------------------------------------------------------------------------
# Price formula (trade2.cpp)
# ---------------------------------------------------------------------------

@dataclass
class PriceBreakdown:
    base_cost: float
    condition: float
    condition_factor: float
    attitude: float
    relation_factor: float
    friend_factor: float
    enemy_factor: float
    action_factor: float
    deficit_factor: float
    unit_price: int
    quantity: int
    total: int
    warnings: List[str] = field(default_factory=list)


def condition_factor(condition: float) -> float:
    c = max(0.0, min(1.0, float(condition)))
    return math.pow(c * 0.9 + 0.1, 0.75)


def relation_factor(attitude: float) -> float:
    return max(0.0, min(1.0, (float(attitude) + 1000.0) / 2000.0))


def action_factor(friend: float, enemy: float, relation: float) -> float:
    # Both branches in trade2.cpp are the same linear interpolation:
    #   enemy at relation=0  ->  friend at relation=1
    rel = max(0.0, min(1.0, relation))
    value = enemy + (friend - enemy) * rel
    lo = min(friend, enemy)
    hi = max(friend, enemy)
    return max(lo, min(hi, value))


def compute_price(base_cost: float, condition: float, attitude: float,
                  friend: float, enemy: float, quantity: int = 1) -> PriceBreakdown:
    warnings: List[str] = []
    cf = condition_factor(condition)
    rf = relation_factor(attitude)
    af = action_factor(friend, enemy, rf)
    deficit = 1.0
    raw = float(base_cost) * cf * af * deficit
    if raw < 0:
        warnings.append("Отрицательная цена: факторы/стоимость отрицательны")
    unit = math.floor(raw) if raw >= 0 else 0
    # C++ casts to u32; keep a sane cap in the editor instead of wrapping.
    if unit > 0xFFFFFFFF:
        warnings.append("Цена выходит за u32")
        unit = 0xFFFFFFFF
    total = unit * max(1, int(quantity))
    if base_cost <= 0:
        warnings.append("cost <= 0 — предмет фактически ничего не стоит")
    if friend < 0 or enemy < 0:
        warnings.append("Один из факторов отрицательный")
    return PriceBreakdown(
        base_cost=float(base_cost), condition=float(condition),
        condition_factor=cf, attitude=float(attitude), relation_factor=rf,
        friend_factor=float(friend), enemy_factor=float(enemy),
        action_factor=af, deficit_factor=deficit,
        unit_price=int(unit), quantity=int(quantity), total=int(total),
        warnings=warnings)


def attitude_name(attitude: float) -> str:
    if attitude < -400:
        return "враг"
    if attitude < 500:
        return "нейтрал"
    return "друг"


def price_grid(cost: float, friend: float, enemy: float,
               attitudes: Sequence[float] = (-1000, -500, -400, 0, 500, 1000),
               conditions: Sequence[float] = (1.0, 0.75, 0.5, 0.25, 0.1, 0.0)
               ) -> List[List[int]]:
    return [[compute_price(cost, c, a, friend, enemy).unit_price for a in attitudes]
            for c in conditions]


# ---------------------------------------------------------------------------
# Money / profile helpers
# ---------------------------------------------------------------------------

def load_money_profiles(paths: GamePaths) -> List[Tuple[str, int, int, bool, str]]:
    """Return (profile_id, min, max, infinite, source_file) for character XMLs."""
    result: List[Tuple[str, int, int, bool, str]] = []
    base = paths.config / "gameplay"
    if not base.exists():
        return result
    for path in sorted(base.rglob("character_desc_*.xml")):
        try:
            root = ET.fromstring(path.read_bytes())
        except (ET.ParseError, OSError):
            continue
        for node in root.iter():
            if node.tag.lower() != "specific_character":
                continue
            ident = node.attrib.get("id", "")
            money = None
            for child in node:
                if child.tag.lower() == "money":
                    money = child
                    break
            if money is None:
                continue
            try:
                lo = int(money.attrib.get("min", "0"))
                hi = int(money.attrib.get("max", "0"))
                inf = parse_bool(str(money.attrib.get("infinitive", "0")))
            except ValueError:
                continue
            result.append((ident, lo, hi, inf, path.name))
    return result


# ---------------------------------------------------------------------------
# Self-test / CLI
# ---------------------------------------------------------------------------

def _selftest(gamedata: Optional[str] = None) -> None:
    gamedata = gamedata or os.environ.get("OLR_GAMEDATA")
    if not gamedata:
        print("Укажите gamedata: python -m core.trade_core <path-to-gamedata> "
              "или переменную OLR_GAMEDATA")
        return
    paths = GamePaths.from_gamedata(gamedata)
    print(f"gamedata: {paths.gamedata}")
    print(f"trade dir: {paths.trade_dir}")
    catalog = PresetCatalog(paths)
    catalog.load()
    print(f"presets: {len(catalog.presets)}")
    db = GamedataDatabase(paths)
    db.load()
    print(f"ltx sections: {len(db.sections)}, translations: {len(db.translations)}")
    print(f"info portions: {len(db.info_portions)}")

    for preset in catalog.presets:
        print(f"\n== {preset.path.name} ==")
        print(f"  buy: {preset.buy_condition_src}")
        print(f"  sell: {preset.sell_condition_src}")
        print(f"  supplies: {preset.buy_supplies_src}")
        print(f"  restore_money: {preset.need_restore_money}")
        for role in (ROLE_BUY, ROLE_SELL, ROLE_SUPPLIES):
            clauses = preset.condlist(role)
            print(f"  {role}: {len(clauses)} clauses, base={base_section(clauses)}")
            for c in clauses:
                print(f"    {c.index}. {c.checks_text()} -> {c.target} "
                      f"{'[SET ' + c.sets_text() + ']' if c.sets else ''}"
                      f"{' ERROR: ' + c.error if c.error else ''}")
        roles = preset.section_roles()
        for section, rlist in list(roles.items())[:5]:
            print(f"  section {section}: {rlist}, {len(preset.entries(section))} entries")
        issues = preset.validate(db)
        errs = sum(1 for i in issues if i.severity == "error")
        warns = sum(1 for i in issues if i.severity == "warning")
        print(f"  issues: {errs} errors, {warns} warnings")

    # price sanity: AK-74 cost=170, trader_start_sell 4.5/6.5, neutral
    b = compute_price(170, 1.0, 0, 4.5, 6.5)
    print(f"\nAK-74 sell neutral: {b.unit_price} (cf={b.condition_factor:.4f}, "
          f"rf={b.relation_factor:.2f}, af={b.action_factor:.3f})")
    b = compute_price(170, 0.5, 0, 0.2, 0.1)
    print(f"AK-74 buy 50% neutral: {b.unit_price} "
          f"(cf={b.condition_factor:.4f}, af={b.action_factor:.3f})")


if __name__ == "__main__":
    import sys
    _selftest(sys.argv[1] if len(sys.argv) > 1 else None)
