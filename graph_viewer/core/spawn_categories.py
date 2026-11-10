"""User-editable spawn object categories.

The old viewer guessed item subcategories from ``$spawn`` paths.  That is not
reliable across mods, so categories now come from ``spawn_categories.json``:

* rules are checked in order; the first match wins;
* a rule matches exact sections, prefixes, suffixes or ``$spawn`` paths;
* the ``fallback`` category catches everything else.

Edit the JSON to add custom groups such as ``outfits`` and list their
sections explicitly.  Unknown sections go to the fallback bucket.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "version": 1,
    "fallback": "items",
    "categories": [
        {
            "id": "stalkers",
            "label": "сталкеры",
            "color": "#7cf0b2",
            "shape": "circle",
            "sections": ["m_barman", "m_osoznanie", "m_trader"],
            "prefixes": ["stalker", "sim_default_", "m_stalker"],
            "paths": ["stalkers/", "stalker/"],
        },
        {
            "id": "monsters",
            "label": "монстры",
            "color": "#ff8f5e",
            "shape": "diamond",
            "prefixes": [
                "m_flesh", "m_crow", "m_bloodsucker", "m_poltergeist",
                "m_dog", "m_pseudodog", "m_tushkano", "m_controller",
                "m_burer", "m_chimera", "m_rat", "m_boar", "m_snork",
                "m_zombie", "m_giant", "m_fracture", "m_karlik",
                "m_cat", "m_lurker", "m_psy_dog", "flesh_", "dog_",
                "boar_", "bloodsucker", "pseudodog", "controller",
                "burer", "chimera", "karlik", "poltergeist", "giant",
                "fracture", "rat_", "snork", "zombie", "tushkano",
                "crow",
            ],
            "paths": ["monsters/", "monster/", "creatures/"],
        },
        {
            "id": "lights",
            "label": "свет",
            "color": "#ffd166",
            "shape": "circle",
            "sections": ["campfire"],
            "prefixes": ["lights_", "light_", "hanging_light", "handing_light"],
            "paths": ["lights/", "light/"],
        },
        {
            "id": "restrictors",
            "label": "рестрикторы",
            "color": "#9aa8b8",
            "shape": "square",
            "sections": ["space_restrictor"],
        },
        {
            "id": "zones",
            "label": "зоны",
            "color": "#c79bff",
            "shape": "ring",
            "prefixes": ["zone_", "anomal_zone", "anomaly_", "anomalies_"],
            "paths": ["zone/", "zones/", "anomaly/", "anomalies/"],
        },
        {
            "id": "transitions",
            "label": "переходы",
            "color": "#57d6d2",
            "shape": "triangle",
            "sections": ["level_changer"],
        },
        {
            "id": "items",
            "label": "предметы",
            "color": "#8fa8bf",
            "shape": "square",
            "sections": [],
        },
    ],
}


def _list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip().lower() for item in value if str(item).strip()]


def _normalize_path(value: str) -> str:
    return value.replace("\\", "/").strip().lower().strip("/")


class SpawnCategories:
    def __init__(self, data: dict[str, Any] | None = None):
        source = data if isinstance(data, dict) else DEFAULT_CONFIG
        self.error = ""
        categories = source.get("categories")
        if not isinstance(categories, list) or not categories:
            categories = DEFAULT_CONFIG["categories"]
        self.categories: list[dict[str, Any]] = []
        seen: set[str] = set()
        for raw in categories:
            if not isinstance(raw, dict):
                continue
            category_id = str(raw.get("id") or "").strip()
            if not category_id or category_id in seen:
                continue
            seen.add(category_id)
            self.categories.append({
                "id": category_id,
                "label": str(raw.get("label") or category_id),
                "color": str(raw.get("color") or ""),
                "shape": str(raw.get("shape") or "circle"),
                "sections": set(_list(raw.get("sections"))),
                "prefixes": _list(raw.get("prefixes")),
                "suffixes": _list(raw.get("suffixes")),
                "paths": [_normalize_path(item)
                          for item in _list(raw.get("paths"))],
            })
        if not self.categories:
            self.categories = SpawnCategories(DEFAULT_CONFIG).categories
        fallback = str(source.get("fallback") or "items").strip()
        if not any(item["id"] == fallback for item in self.categories):
            fallback = self.categories[-1]["id"]
        self.fallback = fallback

    def classify(self, section: str, spawn_path: str | None = None) -> str:
        section = (section or "").strip().lower()
        path = _normalize_path(spawn_path or "")
        for category in self.categories:
            if section in category["sections"]:
                return category["id"]
            if any(section.startswith(prefix) for prefix in category["prefixes"]):
                return category["id"]
            if any(section.endswith(suffix) for suffix in category["suffixes"]):
                return category["id"]
            if path and any(
                    path == prefix or path.startswith(prefix + "/")
                    for prefix in category["paths"]):
                return category["id"]
        return self.fallback

    def to_json(self) -> dict[str, Any]:
        return {
            "version": 1,
            "fallback": self.fallback,
            "error": self.error,
            "categories": [
                {
                    "id": item["id"],
                    "label": item["label"],
                    "color": item["color"],
                    "shape": item["shape"],
                }
                for item in self.categories
                if item["id"] not in ("graph_point", "smart_terrain", "respawner")
            ],
        }


def load_spawn_categories(path: str | Path | None = None) -> SpawnCategories:
    if path is None:
        return SpawnCategories(DEFAULT_CONFIG)
    target = Path(path)
    if not target.is_file():
        return SpawnCategories(DEFAULT_CONFIG)
    try:
        data = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        result = SpawnCategories(DEFAULT_CONFIG)
        result.error = f"{type(exc).__name__}: {exc}"
        return result
    return SpawnCategories(data)
