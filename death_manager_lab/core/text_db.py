"""Russian string tables (config/text/rus/*.xml)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from . import paths


class TextDB:
    def __init__(self, text_dir: str | Path | None = None):
        self.text_dir = Path(text_dir) if text_dir else paths.TEXT_DIR
        self.strings: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        if not self.text_dir.exists():
            return
        for path in sorted(self.text_dir.glob("*.xml")):
            try:
                root = ET.parse(path).getroot()
            except (ET.ParseError, OSError):
                continue
            for node in root.iter("string"):
                sid = node.get("id")
                if not sid:
                    continue
                text_node = node.find("text")
                if text_node is None:
                    continue
                value = "".join(text_node.itertext()).strip()
                if value:
                    self.strings[sid] = value

    def translate(self, sid: str | None, default: str | None = None) -> str:
        if not sid:
            return default or ""
        return self.strings.get(sid, default if default is not None else sid)
