"""Inventory icons: slice the equipment DDS atlas by inv_grid_* coordinates."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from . import paths
from .item_db import ItemDB

GRID = 50  # INV_GRID_WIDTH / INV_GRID_HEIGHT from UIInventoryUtilities.h


class IconAtlas:
    def __init__(self, atlas_path: str | Path | None = None):
        if atlas_path is None:
            atlas_path = paths.LOCAL_ICONS
        self.atlas_path = Path(atlas_path)
        self._atlas: Image.Image | None = None
        self._cache: dict[tuple[str, int], Image.Image] = {}
        self._placeholder_cache: dict[int, Image.Image] = {}

    @property
    def available(self) -> bool:
        return self.atlas_path.exists()

    def reload(self, atlas_path: str | Path | None = None) -> None:
        if atlas_path is not None:
            self.atlas_path = Path(atlas_path)
        self._atlas = None
        self._cache.clear()
        self._placeholder_cache.clear()

    def _load(self) -> Image.Image | None:
        if self._atlas is None and self.available:
            try:
                self._atlas = Image.open(self.atlas_path).convert("RGBA")
            except Exception:  # noqa: BLE001 - a missing/broken atlas is not fatal
                self._atlas = None
        return self._atlas

    def placeholder(self, size: int) -> Image.Image:
        if size not in self._placeholder_cache:
            img = Image.new("RGBA", (size, size), (42, 44, 48, 255))
            draw = ImageDraw.Draw(img)
            draw.rectangle([1, 1, size - 2, size - 2], outline=(90, 94, 100, 255))
            draw.line([(8, size - 8), (size - 8, 8)], fill=(90, 94, 100, 255), width=1)
            self._placeholder_cache[size] = img
        return self._placeholder_cache[size]

    def icon(self, section: str, db: ItemDB, size: int = 64) -> Image.Image:
        key = (section, size)
        if key in self._cache:
            return self._cache[key]
        atlas = self._load()
        rect = db.inv_grid(section)
        if atlas is None or rect is None:
            image = self.placeholder(size)
        else:
            x, y, w, h = rect
            box = (x * GRID, y * GRID, (x + w) * GRID, (y + h) * GRID)
            if box[2] > atlas.width or box[3] > atlas.height:
                image = self.placeholder(size)
            else:
                crop = atlas.crop(box)
                # fit into size x size, keep aspect
                scale = min(size / crop.width, size / crop.height)
                new_size = (max(1, int(crop.width * scale)), max(1, int(crop.height * scale)))
                crop = crop.resize(new_size, Image.LANCZOS)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.paste(crop, ((size - new_size[0]) // 2, (size - new_size[1]) // 2), crop)
                image = canvas
        self._cache[key] = image
        return image
