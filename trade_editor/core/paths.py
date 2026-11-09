"""Filesystem layout for the trade editor."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from shared.paths import ICONS_PNG, SHARED_ASSETS_DIR

TOOL_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = TOOL_DIR.parent
SETTINGS_PATH = TOOL_DIR / "settings.json"
ASSETS_DIR = SHARED_ASSETS_DIR
DOCS_DIR = TOOL_DIR / "docs"
LOCAL_ICONS = ICONS_PNG
CACHE_DIR = TOOL_DIR / "cache"


@dataclass
class GamePaths:
    """Paths needed by the trade editor.

    ``gamedata`` is the folder that contains ``config`` and ``scripts``.
    Nothing is hardcoded to a particular drive or user profile.
    """

    gamedata: Path
    tool_dir: Path = TOOL_DIR

    @classmethod
    def from_gamedata(cls, gamedata: str | Path,
                      tool_dir: Optional[str | Path] = None) -> "GamePaths":
        return cls(Path(gamedata).resolve(),
                   Path(tool_dir).resolve() if tool_dir else TOOL_DIR)

    @classmethod
    def from_settings(cls, settings: dict,
                      tool_dir: Optional[str | Path] = None) -> Optional["GamePaths"]:
        value = settings.get("gamedata") if settings else None
        if not value:
            return None
        path = Path(value).expanduser()
        for candidate in (path, path / "gamedata", path / "OLR" / "gamedata"):
            if (candidate / "config" / "system.ltx").exists() and (candidate / "scripts").is_dir():
                return cls.from_gamedata(candidate, tool_dir)
        return None

    @property
    def config(self) -> Path:
        return self.gamedata / "config"

    @property
    def trade_dir(self) -> Path:
        return self.config / "misc"

    @property
    def text_rus(self) -> Path:
        return self.config / "text" / "rus"

    @property
    def scripts_config(self) -> Path:
        return self.config / "scripts"

    @property
    def scripts(self) -> Path:
        return self.gamedata / "scripts"

    @property
    def system_ltx(self) -> Path:
        return self.config / "system.ltx"

    @property
    def infoportion_dirs(self) -> list[Path]:
        return [self.config / "gameplay" / "infoportions"]

    @property
    def settings_path(self) -> Path:
        return self.tool_dir / "settings.json"

    @property
    def assets_dir(self) -> Path:
        return SHARED_ASSETS_DIR

    @property
    def docs_dir(self) -> Path:
        return self.tool_dir / "docs"

    @property
    def local_icons(self) -> Path:
        return ICONS_PNG

    @property
    def icon_atlas(self) -> Path:
        # Always use the bundled PNG; the DDS is only read by "Обновить иконки".
        return self.local_icons

    def ensure_dirs(self) -> None:
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        SHARED_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    def trade_files(self) -> list[Path]:
        return sorted(self.trade_dir.glob("trade_*.ltx"))
