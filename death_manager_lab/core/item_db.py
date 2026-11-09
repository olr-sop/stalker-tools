"""Item/section database built from system.ltx (with all includes)."""
from __future__ import annotations

import re
from pathlib import Path

from .xray_ini import XRayIni
from . import paths

_AMMO_TOKEN_RE = re.compile(r"[A-Za-z0-9_.\-]+")


class ItemDB:
    def __init__(self, config_dir: str | Path | None = None):
        self.config_dir = Path(config_dir) if config_dir else paths.CONFIG_DIR
        system = self.config_dir / "system.ltx"
        self.ini = XRayIni(self.config_dir).load_abs(system)

    # ------------------------------------------------------------------ basics
    def exists(self, section: str) -> bool:
        return self.ini.has(section)

    def get(self, section: str, key: str, default: str | None = None) -> str | None:
        return self.ini.get(section, key, default)

    def get_float(self, section: str, key: str, default: float = 0.0) -> float:
        return self.ini.get_float(section, key, default)

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        return self.ini.get_int(section, key, default)

    def get_bool(self, section: str, key: str, default: bool = False) -> bool:
        return self.ini.get_bool(section, key, default)

    def class_name(self, section: str) -> str:
        return (self.get(section, "class", "") or "").strip().lower()

    def inv_name_id(self, section: str) -> str:
        return (self.get(section, "inv_name", "") or "").strip()

    def inv_name_short_id(self, section: str) -> str:
        return (self.get(section, "inv_name_short", "") or "").strip()

    # ------------------------------------------------------------------ icons
    def inv_grid(self, section: str) -> tuple[int, int, int, int] | None:
        if not self.exists(section):
            return None
        raw = []
        for key in ("inv_grid_x", "inv_grid_y", "inv_grid_width", "inv_grid_height"):
            val = self.get(section, key)
            if val is None or val == "":
                return None
            try:
                raw.append(int(float(val)))
            except ValueError:
                return None
        x, y, w, h = raw
        if w <= 0 or h <= 0:
            return None
        return x, y, w, h

    # ------------------------------------------------------------------ weapons
    def ammo_class(self, section: str) -> list[str]:
        raw = self.get(section, "ammo_class")
        if not raw:
            return []
        # Mirrors parse_ammo_class_names in death_manager.script.
        return [tok for tok in _AMMO_TOKEN_RE.findall(raw) if tok]

    def ammo_mag_size(self, section: str) -> float:
        return self.get_float(section, "ammo_mag_size", 0.0)

    def grenade_class(self, section: str) -> list[str]:
        raw = self.get(section, "grenade_class")
        if not raw:
            return []
        return [tok for tok in _AMMO_TOKEN_RE.findall(raw) if tok]

    def scope_status(self, section: str) -> int:
        return self.get_int(section, "scope_status", 0)

    def silencer_status(self, section: str) -> int:
        return self.get_int(section, "silencer_status", 0)

    def grenade_launcher_status(self, section: str) -> int:
        return self.get_int(section, "grenade_launcher_status", 0)

    def box_size(self, section: str, default: int = 1) -> int:
        size = self.get_int(section, "box_size", 0)
        return size if size > 0 else default

    def cost(self, section: str) -> float:
        return self.get_float(section, "cost", 0.0)

    def weight(self, section: str) -> float:
        return self.get_float(section, "inv_weight", 0.0)

    # ------------------------------------------------------------------ checks
    def missing_grid_sections(self, sections: list[str]) -> list[str]:
        return [s for s in sections if self.exists(s) and self.inv_grid(s) is None]

    def missing_sections(self, sections: list[str]) -> list[str]:
        return [s for s in sections if not self.exists(s)]
