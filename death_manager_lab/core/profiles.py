"""Character profiles: npc_profile.xml + character_desc_*.xml + supplies."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .item_db import ItemDB
from .xray_ini import parse_ini_text, read_text_file

_PROB_RE = re.compile(r"prob\s*=\s*([0-9.]+)", re.IGNORECASE)
_COND_RE = re.compile(r"cond\s*=\s*([0-9.]+)", re.IGNORECASE)
_FIS_ZERO = 1e-6


@dataclass
class SupplyEntry:
    section: str
    count: int = 1
    prob: float = 1.0
    cond: float = 1.0

    @property
    def p_at_least_one(self) -> float:
        if self.prob <= 0:
            return 0.0
        if self.prob >= 1:
            return 1.0
        return 1.0 - (1.0 - self.prob) ** self.count


@dataclass
class Profile:
    id: str
    name_id: str = ""
    classes: list[str] = field(default_factory=list)
    community: str = ""
    rank: float = 0.0
    reputation: float = 0.0
    visual: str = ""
    icon: str = ""
    supplies: list[SupplyEntry] = field(default_factory=list)
    no_random: bool = False
    team_default: bool = False
    source_file: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class CharacterInfo:
    id: str
    class_name: str = ""
    specific_character: str | None = None
    rank: float | None = None
    reputation: float | None = None
    source_file: str = ""


def _expand_xml_includes(
    path: Path,
    config_dir: Path,
    stack: set[Path] | None = None,
) -> str:
    """Mirror CXml::ParseFile: expand column-0 #include lines before XML parsing.

    Lines with leading whitespace are left alone; the engine's XML preprocessor
    only reacts when the first character is '#'.
    """
    stack = stack or set()
    path = path.resolve()
    if path in stack:
        return ""
    stack.add(path)
    text, _enc = read_text_file(path)
    result: list[str] = []
    for line in text.splitlines(keepends=True):
        if line.startswith("#") and "#include" in line:
            m = re.search(r'#include\s+"([^"]+)"', line)
            if not m:
                result.append(line)
                continue
            inc = m.group(1).replace("\\", "/")
            candidates = [config_dir / inc, path.parent / inc]
            target = next((c for c in candidates if c.exists()), None)
            if target is None:
                result.append(line)
                continue
            result.append(_expand_xml_includes(target, config_dir, stack))
            if not result[-1].endswith("\n"):
                result[-1] += "\n"
        else:
            result.append(line)
    stack.remove(path)
    return "".join(result)


def _sanitize_xml(text: str) -> str:
    """Drop comments; some OLR files use invalid <!--- ... ---> comments."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"<![^>]*>", "", text)
    return text


def _read_xml(path: Path, config_dir: Path | None = None) -> ET.Element | None:
    try:
        if config_dir is not None:
            text = _expand_xml_includes(path, config_dir)
            return ET.fromstring(_sanitize_xml(text))
        return ET.parse(path).getroot()
    except (ET.ParseError, OSError, ValueError):
        return None


def _text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return "".join(node.itertext()).strip()


def _float(text: str | None, default: float = 0.0) -> float:
    if text is None or text == "":
        return default
    try:
        return float(text)
    except ValueError:
        return default


def _parse_supplies(raw: str, include_base: Path) -> tuple[list[SupplyEntry], list[str]]:
    entries: list[SupplyEntry] = []
    warnings: list[str] = []
    if not raw:
        return entries, warnings
    text = raw.replace("\\n", "\n")
    try:
        sections, ini_warnings = parse_ini_text(text, include_base)
    except Exception as exc:  # noqa: BLE001 - keep the UI alive on bad config
        return entries, [f"supplies parse error: {exc}"]
    warnings.extend(ini_warnings)
    spawn = sections.get("spawn", {})
    for section, value in spawn.items():
        value = value or ""
        count = 1
        first = value.split(",", 1)[0].strip()
        if first:
            try:
                count = int(float(first))
            except ValueError:
                count = 1
        if count <= 0:
            count = 1
        prob = 1.0
        m = _PROB_RE.search(value)
        if m:
            prob = _float(m.group(1), 1.0)
            if abs(prob) < _FIS_ZERO:
                prob = 1.0
        cond = 1.0
        m = _COND_RE.search(value)
        if m:
            cond = _float(m.group(1), 1.0)
        entries.append(SupplyEntry(section=section, count=count, prob=prob, cond=cond))
    return entries, warnings


class ProfileDB:
    def __init__(self, item_db: ItemDB, config_dir: str | Path | None = None):
        self.item_db = item_db
        self.config_dir = Path(config_dir) if config_dir else paths.CONFIG_DIR
        self.gameplay_dir = self.config_dir / "gameplay"
        self.profiles: dict[str, Profile] = {}
        self.characters: dict[str, CharacterInfo] = {}
        self.warnings: list[str] = []
        self._load()

    # ------------------------------------------------------------------ loading
    def _profile_files(self) -> list[Path]:
        raw = self.item_db.get("profiles", "specific_characters_files", "") or ""
        result: list[Path] = []
        for name in raw.split(","):
            name = name.strip().replace("\\", "/")
            if not name:
                continue
            result.append(self.gameplay_dir / f"{name}.xml")
        return result

    def _character_files(self) -> list[Path]:
        raw = self.item_db.get("profiles", "files", "") or ""
        result: list[Path] = []
        for name in raw.split(","):
            name = name.strip().replace("\\", "/")
            if not name:
                continue
            result.append(self.gameplay_dir / f"{name}.xml")
        return result

    def _load(self) -> None:
        for path in self._character_files():
            root = _read_xml(path, self.config_dir)
            if root is None:
                self.warnings.append(f"cannot parse {path}")
                continue
            for node in root.iter("character"):
                cid = node.get("id")
                if not cid:
                    continue
                class_name = (_text(node.find("class")) or "").lower()
                spec = _text(node.find("specific_character")) or None
                rank_node = node.find("rank")
                rep_node = node.find("reputation")
                self.characters[cid] = CharacterInfo(
                    id=cid,
                    class_name=class_name,
                    specific_character=spec,
                    rank=_float(_text(rank_node), -1.0) if rank_node is not None else None,
                    reputation=_float(_text(rep_node), -1.0) if rep_node is not None else None,
                    source_file=path.name,
                )

        for path in self._profile_files():
            root = _read_xml(path, self.config_dir)
            if root is None:
                self.warnings.append(f"cannot parse {path}")
                continue
            for node in root.iter("specific_character"):
                pid = node.get("id")
                if not pid:
                    continue
                classes = [( _text(c) or "").lower() for c in node.findall("class")]
                classes = [c for c in classes if c]
                supplies_node = node.find("supplies")
                # Only direct text: some profiles mistakenly nest <actor_dialog>
                # inside <supplies>, and itertext() would leak the dialog id.
                supplies_text = (supplies_node.text if supplies_node is not None else "") or ""
                supplies, sup_warnings = _parse_supplies(supplies_text, self.config_dir)
                profile = Profile(
                    id=pid,
                    name_id=_text(node.find("name")),
                    classes=classes,
                    community=_text(node.find("community")),
                    rank=_float(_text(node.find("rank")), 0.0),
                    reputation=_float(_text(node.find("reputation")), 0.0),
                    visual=_text(node.find("visual")),
                    icon=_text(node.find("icon")),
                    supplies=supplies,
                    no_random=node.get("no_random") in ("1", "true"),
                    team_default=node.get("team_default") in ("1", "true"),
                    source_file=path.name,
                    warnings=sup_warnings,
                )
                if pid in self.profiles:
                    self.warnings.append(
                        f"duplicate specific_character id '{pid}' in {path.name}; overwritten"
                    )
                self.profiles[pid] = profile

    # ------------------------------------------------------------------ queries
    def all_profiles(self) -> list[Profile]:
        return sorted(self.profiles.values(), key=lambda p: p.id)

    def profile(self, pid: str) -> Profile | None:
        return self.profiles.get(pid)

    def all_characters(self) -> list[CharacterInfo]:
        return sorted(self.characters.values(), key=lambda c: c.id)

    def character(self, cid: str) -> CharacterInfo | None:
        return self.characters.get(cid)

    def pool_for_character(self, cid: str) -> list[Profile]:
        """Mirror CSE_ALifeTraderAbstract::specific_character selection."""
        char = self.characters.get(cid)
        if char is None:
            return []
        if char.specific_character:
            prof = self.profiles.get(char.specific_character)
            return [prof] if prof else []
        result: list[Profile] = []
        for prof in self.profiles.values():
            if prof.no_random:
                continue
            if char.class_name and char.class_name not in prof.classes:
                continue
            if char.rank is not None and char.rank >= 0:
                if abs(prof.rank - char.rank) >= 10:
                    continue
            if char.reputation is not None and char.reputation >= 0:
                if abs(prof.reputation - char.reputation) >= 10:
                    continue
            result.append(prof)
        result.sort(key=lambda p: p.id)
        return result

    def profiles_by_community(self, community: str) -> list[Profile]:
        community = community.lower()
        return [p for p in self.all_profiles() if p.community.lower() == community]
