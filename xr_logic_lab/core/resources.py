"""Reference indexes for sounds, animations and dialogs.

The checks are deliberately conservative: they only verify schemes whose Lua
code treats a field as a named resource.  Path-like values and dynamic
expressions are skipped instead of being reported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .ltx import LtxFile, decode_bytes
from .registry import Registry

ASSIGN_TABLE_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*\{", re.MULTILINE)
BRACKET_KEY_RE = re.compile(r"\[\s*\"([^\"]+)\"\s*\]\s*=")
LTX_SECTION_RE = re.compile(r"^\[([^\]]+)\]", re.MULTILINE)
DIALOG_ID_RE = re.compile(r"<dialog\s+id=\"([^\"]+)\"", re.IGNORECASE)
SOUND_SKIP = {"", "none", "nil", "false", "true", "0"}


@dataclass
class ResourceIndex:
    sounds: set[str] = field(default_factory=set)
    animations: set[str] = field(default_factory=set)
    dialogs: set[str] = field(default_factory=set)
    sources: dict[str, str] = field(default_factory=dict)


def _read(path: Path) -> str:
    try:
        return decode_bytes(path.read_bytes())[0]
    except OSError:
        return ""


def _script_keys(path: Path) -> set[str]:
    text = _read(path)
    return set(ASSIGN_TABLE_RE.findall(text)) | set(BRACKET_KEY_RE.findall(text))


def _ltx_sections(path: Path) -> set[str]:
    return set(LTX_SECTION_RE.findall(_read(path)))


def build_resource_index(gamedata: Path) -> ResourceIndex:
    index = ResourceIndex()
    scripts = gamedata / "scripts"
    for name in ("sound_theme", "sr_sound", "mob_sound", "xr_reactions"):
        path = scripts / f"{name}.script"
        if path.is_file():
            keys = _script_keys(path)
            index.sounds.update(keys)
            index.sources[f"sound:{name}"] = str(path.relative_to(gamedata))
    for name in ("state_lib", "state_mgr_animation_list"):
        path = scripts / f"{name}.script"
        if path.is_file():
            index.animations.update(_script_keys(path))
            index.sources[f"anim:{name}"] = str(path.relative_to(gamedata))
    for name in ("script_sound", "olr_sound_events"):
        path = gamedata / "config" / "misc" / f"{name}.ltx"
        if path.is_file():
            index.sounds.update(_ltx_sections(path))
            index.sources[f"sound:{name}"] = str(path.relative_to(gamedata))
    dialogs_dir = gamedata / "config" / "gameplay" / "dialogs"
    if dialogs_dir.is_dir():
        for path in dialogs_dir.rglob("*.xml"):
            content = _read(path)
            if content:
                index.dialogs.update(DIALOG_ID_RE.findall(content))
        index.sources["dialogs"] = str(dialogs_dir.relative_to(gamedata))
    return index


def _simple_name(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z_][\w.-]*", value))


def _tokens(value: str) -> list[str]:
    return [x for x in re.split(r"[,\s|]+", value.strip()) if x and x.lower() not in SOUND_SKIP and _simple_name(x)]


def _sound_hits(ltx: LtxFile, index: ResourceIndex) -> list[tuple[str, str, str, int, str]]:
    hits: list[tuple[str, str, str, int, str]] = []
    for section in ltx.sections:
        scheme = re.sub(r"\d", "", section.name).split("@", 1)[0]
        field = None
        if scheme in {"remark", "mob_remark", "ph_sound"}:
            field = "snd"
        elif scheme in {"sr_sound", "sr_sound2d"}:
            field = "snd"
        elif scheme == "mob_trader":
            field = "sound_phrase"
        if field is None:
            continue
        raw = section.value(field)
        if not raw or "\\" in raw or "/" in raw:
            continue
        for token in _tokens(raw):
            if token not in index.sounds:
                hits.append(("XL061", "P2", section.name, section.line_of(field), f"sound reference '{token}' is not defined in sound_theme/script_sound/mob_sound"))
    return hits


def _anim_hits(ltx: LtxFile, index: ResourceIndex) -> list[tuple[str, str, str, int, str]]:
    hits: list[tuple[str, str, str, int, str]] = []
    for section in ltx.sections:
        scheme = re.sub(r"\d", "", section.name).split("@", 1)[0]
        if scheme != "remark":  # only xr_remark reads 'anim' as a state_lib state
            continue
        value = section.value("anim")
        if not value:
            continue
        token = value.strip()
        if _simple_name(token) and token not in index.animations:
            hits.append(("XL062", "P2", section.name, section.line_of("anim"), f"animation state '{token}' is not defined in state_lib.script"))
    return hits


def _dialog_hits(ltx: LtxFile, index: ResourceIndex) -> list[tuple[str, str, str, int, str]]:
    hits: list[tuple[str, str, str, int, str]] = []
    for section in ltx.sections:
        raw = section.value("meet_dialog")
        if not raw:
            continue
        for token in _tokens(raw):
            if token not in index.dialogs:
                hits.append(("XL061", "P2", section.name, section.line_of("meet_dialog"), f"dialog '{token}' is not defined in config/gameplay/dialogs"))
    return hits


def check_resources(ltx: LtxFile, registry: Registry, index: ResourceIndex) -> list[tuple[str, str, str, int, str]]:
    del registry  # kept for a stable call shape with other rule helpers
    hits: list[tuple[str, str, str, int, str]] = []
    if index.sounds:
        hits.extend(_sound_hits(ltx, index))
    if index.animations:
        hits.extend(_anim_hits(ltx, index))
    if index.dialogs:
        hits.extend(_dialog_hits(ltx, index))
    return hits
