"""Parse ``config/game_maps_single.ltx``: level placement on the PDA map."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .paths import GamePaths

_SECTION_RE = re.compile(r"^\[([^\]]+)\]\s*$")
_KEY_RE = re.compile(r"^\s*([^=]+?)\s*=\s*(.*?)\s*$")

# Indoor levels whose PDA placement is not defined (or overlaps a parent level).
INDOOR_PARENTS = {
    "l04u_warlab": "l04_darkvalley",
    "l10u_bunker": "l10_radar",
    "l14u_sarcofag": "l14_stancia",
}


@dataclass
class LevelMap:
    name: str
    bound_rect: tuple[float, float, float, float] | None = None
    global_rect: tuple[float, float, float, float] | None = None
    texture: str | None = None
    texture_mini: str | None = None
    texture_variants: list[str] = field(default_factory=list)
    indoor_parent: str | None = None
    raw: dict[str, str] = field(default_factory=dict)

    @property
    def placed(self) -> bool:
        return (
            self.bound_rect is not None
            and self.global_rect is not None
            and self.bound_rect[2] - self.bound_rect[0] > 1.0
            and self.bound_rect[3] - self.bound_rect[1] > 1.0
            and self.global_rect[2] - self.global_rect[0] > 1.0
            and self.global_rect[3] - self.global_rect[1] > 1.0
        )

    def to_json(self) -> dict:
        return {
            "name": self.name,
            "bound_rect": list(self.bound_rect) if self.bound_rect else None,
            "global_rect": list(self.global_rect) if self.global_rect else None,
            "texture": self.texture,
            "texture_mini": self.texture_mini,
            "texture_variants": list(self.texture_variants),
            "indoor_parent": self.indoor_parent,
            "placed": self.placed,
        }


def _parse_rect(value: str | None) -> tuple[float, float, float, float] | None:
    if not value:
        return None
    try:
        parts = [float(part.strip()) for part in value.split(",")]
    except ValueError:
        return None
    if len(parts) != 4:
        return None
    return tuple(parts)  # type: ignore[return-value]


def _parse_ini(path: Path) -> dict[str, dict[str, str]]:
    text = path.read_bytes().decode("latin-1", "replace")
    result: dict[str, dict[str, str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        match = _SECTION_RE.match(line)
        if match:
            current = match.group(1).strip().lower()
            result.setdefault(current, {})
            continue
        if current is None:
            continue
        match = _KEY_RE.match(line)
        if match:
            result[current][match.group(1).strip().lower()] = match.group(2).strip()
    return result


def _texture_variants(paths: GamePaths, relative: str | None) -> list[str]:
    """Return base DDS and ``#N`` variants for a configured map texture."""
    if not relative:
        return []
    base = relative.replace("\\", "/").strip().lstrip("/")
    if base.lower().endswith(".dds"):
        base = base[:-4]
    parent_relative = Path(base).parent
    stem = Path(base).name
    if not stem:
        return []

    variants: list[str] = []
    seen: set[str] = set()
    for root in paths.texture_roots:
        parent = root / parent_relative
        if not parent.is_dir():
            continue
        for path in parent.glob(f"{stem}*.dds"):
            name = path.stem
            if name != stem and not name.startswith(stem + "#"):
                continue
            value = (parent_relative / path.name).as_posix()
            if value.lower().endswith(".dds"):
                value = value[:-4]
            if value not in seen:
                seen.add(value)
                variants.append(value)

    if not variants and paths.texture_file(base) is not None:
        variants.append(base)

    def sort_key(value: str) -> tuple[int, int]:
        name = Path(value).name
        if name == stem:
            return (-1, 0)
        try:
            return (0, int(name.rsplit("#", 1)[1]))
        except (IndexError, ValueError):
            return (1, 0)

    return sorted(variants, key=sort_key)


def read_level_maps(paths: GamePaths, level_names: list[str]) -> dict:
    path = paths.config_dir / "game_maps_single.ltx"
    if not path.is_file():
        return {"global_map": None, "levels": {}}
    ini = _parse_ini(path)
    global_section = ini.get("global_map", {})
    global_bound = _parse_rect(global_section.get("bound_rect"))
    global_texture = global_section.get("texture")

    levels: dict[str, LevelMap] = {}
    for name in level_names:
        section = ini.get(name.lower(), {})
        item = LevelMap(
            name=name,
            bound_rect=_parse_rect(section.get("bound_rect")),
            global_rect=_parse_rect(section.get("global_rect")),
            texture=section.get("texture") or None,
            texture_mini=section.get("texture_mini") or None,
            raw=section,
        )
        for texture in (item.texture, item.texture_mini):
            for variant in _texture_variants(paths, texture):
                if variant not in item.texture_variants:
                    item.texture_variants.append(variant)
        if not item.placed:
            item.indoor_parent = INDOOR_PARENTS.get(name)
        levels[name] = item

    return {
        "global_map": {
            "bound_rect": list(global_bound) if global_bound else [0, 0, 1024, 2048],
            "texture": global_texture or "ui\\pda\\map",
        },
        "levels": {name: item.to_json() for name, item in levels.items()},
    }
