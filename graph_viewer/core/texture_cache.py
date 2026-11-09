"""Hash-checked disk cache for DDS -> PNG conversions.

The viewer serves DDS textures as PNG.  Decoding is relatively expensive, so
the result is cached on disk.  The cache entry is keyed by the logical texture
and stores the SHA-256 of the source DDS plus the resolved source path.  On
every request the source hash is checked again: if the DDS was replaced, the
old PNG is regenerated and removed.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from threading import RLock
from typing import Callable


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _safe_name(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._")
    return value or "texture"


class TextureCache:
    """Tiny JSON-manifest disk cache with atomic writes."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.manifest_path = self.root / "manifest.json"
        self._lock = RLock()
        self._entries: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        try:
            payload = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return
        entries = payload.get("entries") if isinstance(payload, dict) else None
        if isinstance(entries, dict):
            self._entries = {
                str(key): value for key, value in entries.items()
                if isinstance(value, dict)
            }

    def _save(self) -> None:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            temporary = self.manifest_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(
                    {"version": 1, "entries": self._entries},
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
            os.replace(temporary, self.manifest_path)
        except OSError:
            # The cache is an optimization; a read-only cache directory must
            # not break texture delivery.
            return

    def get(self, key: str, source: str | Path,
            converter: Callable[[Path], bytes], *,
            digest: str | None = None, name: str = "texture") -> bytes:
        """Return converted PNG bytes, converting and caching when needed."""
        source_path = Path(source)
        source_digest = digest or sha256_file(source_path)
        source_text = str(source_path.resolve())

        with self._lock:
            entry = self._entries.get(key)
            if entry and entry.get("sha256") == source_digest:
                output = self.root / str(entry.get("png", ""))
                if output.is_file():
                    try:
                        data = output.read_bytes()
                    except OSError:
                        data = None
                    if data is not None:
                        if entry.get("source") != source_text:
                            entry["source"] = source_text
                            entry["updated"] = int(time.time())
                            self._save()
                        return data

            data = converter(source_path)

            filename = f"{_safe_name(name)}_{source_digest[:16]}.png"
            output = self.root / filename
            try:
                output.parent.mkdir(parents=True, exist_ok=True)
                temporary = output.with_suffix(".tmp")
                temporary.write_bytes(data)
                os.replace(temporary, output)
            except OSError:
                return data

            old_name = entry.get("png") if entry else None
            self._entries[key] = {
                "source": source_text,
                "sha256": source_digest,
                "png": filename,
                "updated": int(time.time()),
            }
            self._save()
            if old_name and old_name != filename:
                try:
                    (self.root / str(old_name)).unlink()
                except OSError:
                    pass
            return data
