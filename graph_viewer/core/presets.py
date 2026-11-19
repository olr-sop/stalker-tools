"""Parse creature ``terrain`` masks from X-Ray config files."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .paths import GamePaths

_SECTION_RE = re.compile(r"^\[([^\]]+)\](?::.*)?\s*$")
_MASK_LINE_RE = re.compile(
    r"^\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*$"
)
_TERRAIN_LINE_RE = re.compile(r"^\s*terrain\s*=\s*(.+?)\s*$", re.IGNORECASE)
_NUMERIC_TERRAIN_RE = re.compile(r"^\s*\d{1,3}(?:\s*,\s*\d{1,3})+\s*$")
_ALL_255 = [255, 255, 255, 255]


@dataclass
class TerrainPreset:
    preset_id: str
    label: str
    masks: list[list[int]]
    file: str
    used_by: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "id": self.preset_id,
            "label": self.label,
            "masks": self.masks,
            "file": self.file,
            "used_by": sorted(set(self.used_by)),
        }


def _strip_comment(line: str) -> str:
    return line.split(";", 1)[0].strip()


def _parse_file(path: Path) -> tuple[dict[str, list[list[int]]], list[tuple[str, str]]]:
    """Return ``({section: masks}, [(section, terrain_value), ...])``."""
    text = path.read_bytes().decode("latin-1", "replace")
    sections: dict[str, list[list[int]]] = {}
    terrain_refs: list[tuple[str, str]] = []
    current: str | None = None
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line:
            continue
        match = _SECTION_RE.match(line)
        if match:
            current = match.group(1).strip().lower()
            sections.setdefault(current, [])
            continue
        if current is None:
            continue
        match = _MASK_LINE_RE.match(line)
        if match:
            sections[current].append([int(value) for value in match.groups()])
            continue
        match = _TERRAIN_LINE_RE.match(line)
        if match:
            terrain_refs.append((current, match.group(1).strip()))
    return sections, terrain_refs


def _numeric_masks(value: str) -> list[list[int]]:
    if not _NUMERIC_TERRAIN_RE.match(value):
        return []
    numbers = [int(part.strip()) for part in value.split(",")]
    masks = []
    for index in range(0, len(numbers) - 3, 4):
        masks.append(numbers[index:index + 4])
    return masks


def read_terrain_presets(paths: GamePaths) -> list[dict]:
    if not paths.creatures_dir.is_dir():
        return []

    terrain_sections: dict[str, TerrainPreset] = {}
    refs: list[tuple[str, str, str]] = []  # (file, object section, terrain value)
    for ltx in sorted(paths.creatures_dir.glob("*.ltx")):
        sections, terrain_refs = _parse_file(ltx)
        for section, masks in sections.items():
            if not masks or not section.endswith("_terrain"):
                continue
            preset = terrain_sections.get(section)
            if preset is None:
                preset = TerrainPreset(
                    preset_id=section,
                    label=section,
                    masks=[],
                    file=ltx.name,
                )
                terrain_sections[section] = preset
            preset.masks.extend(masks)
        for section, value in terrain_refs:
            refs.append((ltx.name, section, value))

    # Resolve references: terrain = <section> vs terrain = 255,...
    inline: dict[tuple[str, tuple[tuple[int, ...], ...]], TerrainPreset] = {}
    for file_name, section, value in refs:
        key = value.lower()
        if key in terrain_sections:
            terrain_sections[key].used_by.append(section)
            continue
        masks = _numeric_masks(value)
        if not masks:
            continue
        signature = (section, tuple(tuple(mask) for mask in masks))
        if signature in inline:
            continue
        inline[signature] = TerrainPreset(
            preset_id=f"{section}:inline",
            label=f"{section} (inline terrain)",
            masks=masks,
            file=file_name,
            used_by=[section],
        )

    presets = list(terrain_sections.values()) + list(inline.values())
    presets.sort(key=lambda item: (not bool(item.used_by), item.preset_id))
    result = [preset.to_json() for preset in presets]
    result.append({
        "id": "all-255",
        "label": "all-255 (без ограничений)",
        "masks": [list(_ALL_255)],
        "file": "—",
        "used_by": [],
    })
    return result
