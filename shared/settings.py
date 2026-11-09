"""Small JSON-settings helper shared by OLR tools."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

# Re-exported here so tools can keep a single ``shared.settings`` import.
from .paths import coerce_gamedata, find_workspace, is_valid_gamedata  # noqa: F401


def load_settings(path: str | Path) -> Dict[str, Any]:
    path = Path(path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(path: str | Path, data: Dict[str, Any]) -> bool:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def nearest_workspace(tool_dir: str | Path) -> Path:
    """Best-effort workspace guess, without hardcoded drive paths."""
    return find_workspace(tool_dir)
