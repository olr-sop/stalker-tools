"""Icon-atlas conversion shared by OLR tools."""
from __future__ import annotations

from pathlib import Path


def convert_icon_atlas(src: str | Path, dst: str | Path) -> Path:
    """Convert a DDS/PNG atlas to a local PNG.

    Pillow is required for this operation.  The source can be the unpacked
    ``icons_equipment.dds`` or any PNG atlas with the same 50x50 grid.
    """
    from PIL import Image  # imported lazily so the GUI can start without Pillow

    src = Path(src)
    dst = Path(dst)
    image = Image.open(src).convert("RGBA")
    dst.parent.mkdir(parents=True, exist_ok=True)
    image.save(dst, "PNG")
    return dst
