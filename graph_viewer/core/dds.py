"""Minimal DDS decoder for the textures used by the graph viewer.

Supports the formats that occur in OLR UI textures: DXT1 and DXT5.
No external dependencies (zlib + struct only).
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DDSImage:
    width: int
    height: int
    fourcc: str
    rgba: bytes


def _rgb565(value: int) -> tuple[int, int, int]:
    r = (value >> 11) & 0x1F
    g = (value >> 5) & 0x3F
    b = value & 0x1F
    return (
        (r << 3) | (r >> 2),
        (g << 2) | (g >> 4),
        (b << 3) | (b >> 2),
    )


def _decode_dxt_color_block(block: bytes, force_four: bool = False) -> list[tuple[int, int, int, int]]:
    c0, c1, bits = struct.unpack_from("<HHI", block, 0)
    r0, g0, b0 = _rgb565(c0)
    r1, g1, b1 = _rgb565(c1)
    colors: list[tuple[int, int, int, int]] = [
        (r0, g0, b0, 255),
        (r1, g1, b1, 255),
    ]
    if force_four or c0 > c1:
        colors.append(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255))
        colors.append(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255))
    else:
        colors.append(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255))
        colors.append((0, 0, 0, 0))
    result = []
    for index in range(16):
        result.append(colors[(bits >> (index * 2)) & 0x3])
    return result


def _decode_dxt5_alpha(block: bytes) -> list[int]:
    a0 = block[0]
    a1 = block[1]
    if a0 > a1:
        table = [a0, a1]
        for index in range(1, 7):
            table.append(((7 - index) * a0 + index * a1) // 7)
    else:
        table = [a0, a1]
        for index in range(1, 5):
            table.append(((5 - index) * a0 + index * a1) // 5)
        table.extend([0, 255])
    bits = int.from_bytes(block[2:8], "little")
    return [table[(bits >> (index * 3)) & 0x7] for index in range(16)]


def decode_dds(path: str | Path) -> DDSImage:
    data = Path(path).read_bytes()
    if len(data) < 128 or data[:4] != b"DDS ":
        raise ValueError("not a DDS file")
    height, width = struct.unpack_from("<II", data, 12)
    mip_count = struct.unpack_from("<I", data, 28)[0]
    fourcc = data[84:88].decode("ascii", "replace").strip("\x00")
    payload = data[128:]
    rgba = bytearray(width * height * 4)

    if fourcc == "DXT1":
        block_size = 8
        blocks_x = (width + 3) // 4
        blocks_y = (height + 3) // 4
        offset = 0
        for by in range(blocks_y):
            for bx in range(blocks_x):
                if offset + 8 > len(payload):
                    raise ValueError("truncated DXT1 data")
                colors = _decode_dxt_color_block(payload[offset:offset + 8])
                offset += block_size
                for py in range(4):
                    y = by * 4 + py
                    if y >= height:
                        continue
                    for px in range(4):
                        x = bx * 4 + px
                        if x >= width:
                            continue
                        r, g, b, a = colors[py * 4 + px]
                        pos = (y * width + x) * 4
                        rgba[pos:pos + 4] = bytes((r, g, b, a))
    elif fourcc == "DXT5":
        blocks_x = (width + 3) // 4
        blocks_y = (height + 3) // 4
        offset = 0
        for by in range(blocks_y):
            for bx in range(blocks_x):
                if offset + 16 > len(payload):
                    raise ValueError("truncated DXT5 data")
                block = payload[offset:offset + 16]
                alphas = _decode_dxt5_alpha(block[:8])
                colors = _decode_dxt_color_block(block[8:16], force_four=True)
                offset += 16
                for py in range(4):
                    y = by * 4 + py
                    if y >= height:
                        continue
                    for px in range(4):
                        x = bx * 4 + px
                        if x >= width:
                            continue
                        r, g, b, _a = colors[py * 4 + px]
                        a = alphas[py * 4 + px]
                        pos = (y * width + x) * 4
                        rgba[pos:pos + 4] = bytes((r, g, b, a))
    elif fourcc == "DXT3":
        blocks_x = (width + 3) // 4
        blocks_y = (height + 3) // 4
        offset = 0
        for by in range(blocks_y):
            for bx in range(blocks_x):
                if offset + 16 > len(payload):
                    raise ValueError("truncated DXT3 data")
                block = payload[offset:offset + 16]
                alpha_bits = int.from_bytes(block[:8], "little")
                colors = _decode_dxt_color_block(block[8:16], force_four=True)
                offset += 16
                for py in range(4):
                    y = by * 4 + py
                    if y >= height:
                        continue
                    for px in range(4):
                        x = bx * 4 + px
                        if x >= width:
                            continue
                        r, g, b, _a = colors[py * 4 + px]
                        index = py * 4 + px
                        a = ((alpha_bits >> (index * 4)) & 0xF) * 17
                        pos = (y * width + x) * 4
                        rgba[pos:pos + 4] = bytes((r, g, b, a))
    else:
        raise ValueError(f"unsupported DDS format: {fourcc!r} (mips={mip_count})")

    return DDSImage(width, height, fourcc, bytes(rgba))


def downscale_rgba(width: int, height: int, rgba: bytes, factor: int) -> tuple[int, int, bytes]:
    if factor <= 1:
        return width, height, rgba
    out_width = max(1, width // factor)
    out_height = max(1, height // factor)
    out = bytearray(out_width * out_height * 4)
    area = factor * factor
    for y in range(out_height):
        for x in range(out_width):
            r = g = b = a = 0
            base_y = y * factor
            base_x = x * factor
            for dy in range(factor):
                row = ((base_y + dy) * width + base_x) * 4
                for dx in range(factor):
                    pos = row + dx * 4
                    r += rgba[pos]
                    g += rgba[pos + 1]
                    b += rgba[pos + 2]
                    a += rgba[pos + 3]
            dst = (y * out_width + x) * 4
            out[dst] = r // area
            out[dst + 1] = g // area
            out[dst + 2] = b // area
            out[dst + 3] = a // area
    return out_width, out_height, bytes(out)


def dds_to_png(path: str | Path, scale: int = 1) -> bytes:
    image = decode_dds(path)
    width, height, rgba = downscale_rgba(image.width, image.height, image.rgba, scale)
    return rgba_to_png(width, height, rgba)


def dds_to_png_auto(path: str | Path, max_side: int = 1024) -> bytes:
    """Decode and downscale a DDS so that the largest side is <= max_side."""
    image = decode_dds(path)
    factor = 1
    while max(image.width, image.height) // factor > max_side:
        factor *= 2
    width, height, rgba = downscale_rgba(image.width, image.height, image.rgba, factor)
    return rgba_to_png(width, height, rgba)


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
    )


def rgba_to_png(width: int, height: int, rgba: bytes) -> bytes:
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter: none
        raw.extend(rgba[y * stride:(y + 1) * stride])
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _png_chunk(b"IEND", b"")
    )
