"""Game graph / level data parsing for the X-Ray graph viewer."""
from __future__ import annotations

import hashlib
import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

LOCATION_TYPE_COUNT = 4


class Reader:
    """Tiny little-endian binary reader."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def need(self, n: int) -> None:
        if self.pos + n > len(self.data):
            raise ValueError(f"unexpected EOF at {self.pos} (need {n})")

    def u8(self) -> int:
        self.need(1)
        value = self.data[self.pos]
        self.pos += 1
        return value

    def u16(self) -> int:
        self.need(2)
        value = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return value

    def u32(self) -> int:
        self.need(4)
        value = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return value

    def f32(self) -> float:
        self.need(4)
        value = struct.unpack_from("<f", self.data, self.pos)[0]
        self.pos += 4
        return value

    def f32x3(self) -> tuple[float, float, float]:
        return (self.f32(), self.f32(), self.f32())

    def stringz(self) -> str:
        end = self.data.find(b"\x00", self.pos)
        if end < 0:
            raise ValueError("unterminated string")
        value = self.data[self.pos:end].decode("ascii", "replace")
        self.pos = end + 1
        return value

    def guid(self) -> bytes:
        self.need(16)
        value = self.data[self.pos:self.pos + 16]
        self.pos += 16
        return value


@dataclass
class Level:
    id: int
    name: str
    section: str
    offset: tuple[float, float, float]
    guid: bytes = b""


@dataclass
class Vertex:
    id: int
    level_id: int
    node_id: int
    local: tuple[float, float, float]
    global_pos: tuple[float, float, float]
    types: tuple[int, int, int, int]
    edges: list[tuple[int, float]] = field(default_factory=list)


@dataclass
class GameGraph:
    version: int
    levels: dict[int, Level]
    vertices: list[Vertex]
    source: Path
    size: int
    sha256: str
    cross_tables: dict[int, bytes] = field(default_factory=dict)

    # ------------------------------------------------------------------ queries
    def vertex(self, vertex_id: int) -> Vertex:
        return self.vertices[vertex_id]

    def level_name(self, level_id: int) -> str:
        level = self.levels.get(level_id)
        return level.name if level else f"level_{level_id}"

    def mask_matches(self, vertex_id: int, masks: Iterable[Iterable[int]]) -> bool:
        types = self.vertices[vertex_id].types
        for mask in masks:
            values = tuple(int(v) for v in mask)
            if len(values) != LOCATION_TYPE_COUNT:
                continue
            if all(m == 255 or m == t for m, t in zip(values, types)):
                return True
        return False

    def one_way_edges(self) -> list[tuple[int, int]]:
        pairs = {
            (vertex.id, target)
            for vertex in self.vertices
            for target, _distance in vertex.edges
        }
        return sorted((a, b) for (a, b) in pairs if (b, a) not in pairs)

    def level_links(self) -> list[dict]:
        counts: dict[tuple[int, int], int] = {}
        for vertex in self.vertices:
            for target, _distance in vertex.edges:
                if vertex.level_id == self.vertices[target].level_id:
                    continue
                key = (vertex.level_id, self.vertices[target].level_id)
                counts[key] = counts.get(key, 0) + 1
        result = []
        for (src, dst), count in sorted(counts.items()):
            result.append({
                "from_level": src,
                "from_name": self.level_name(src),
                "to_level": dst,
                "to_name": self.level_name(dst),
                "count": count,
            })
        return result

    def level_stats(self) -> list[dict]:
        stats: dict[int, dict] = {}
        for vertex in self.vertices:
            item = stats.setdefault(vertex.level_id, {
                "id": vertex.level_id,
                "name": self.level_name(vertex.level_id),
                "vertices": 0,
                "edges": 0,
                "restricted": 0,
                "transition": 0,
            })
            item["vertices"] += 1
            item["edges"] += len(vertex.edges)
            if vertex.types[1] != 0:
                item["restricted"] += 1
            if vertex.types[0] == 0:
                item["transition"] += 1
        return [stats[key] for key in sorted(stats)]

    def to_json(self) -> dict:
        levels = [
            {
                "id": level.id,
                "name": level.name,
                "section": level.section,
                "offset": list(level.offset),
            }
            for level in sorted(self.levels.values(), key=lambda item: item.id)
        ]
        vertices = [
            {
                "id": vertex.id,
                "level": vertex.level_id,
                "node": vertex.node_id,
                "local": [round(v, 4) for v in vertex.local],
                "global": [round(v, 3) for v in vertex.global_pos],
                "types": list(vertex.types),
                "edges": [[target, round(distance, 3)] for target, distance in vertex.edges],
            }
            for vertex in self.vertices
        ]
        one_way = [{"from": a, "to": b} for a, b in self.one_way_edges()]
        return {
            "version": self.version,
            "source": str(self.source),
            "size": self.size,
            "sha256": self.sha256,
            "levels": levels,
            "level_stats": self.level_stats(),
            "level_links": self.level_links(),
            "one_way": one_way,
            "vertices": vertices,
        }


def read_game_graph(path: str | Path) -> GameGraph:
    path = Path(path)
    return read_game_graph_bytes(path.read_bytes(), path)


def read_game_graph_bytes(data: bytes, source: str | Path = "<memory>") -> GameGraph:
    """Parse a game.graph payload (also used when it is embedded in all.spawn)."""
    reader = Reader(data)

    version = reader.u8()
    vertex_count = reader.u16()
    edge_count = reader.u32()
    death_point_count = reader.u32()
    reader.guid()  # graph guid
    level_count = reader.u8()

    levels: dict[int, Level] = {}
    for _ in range(level_count):
        name = reader.stringz()
        offset = reader.f32x3()
        level_id = reader.u8()
        section = reader.stringz()
        level_guid = reader.guid()
        levels[level_id] = Level(level_id, name, section, offset, level_guid)

    vertex_base = reader.pos
    raw: list[dict] = []
    for vertex_id in range(vertex_count):
        local = reader.f32x3()
        global_pos = reader.f32x3()
        packed = reader.u32()
        level_id = packed & 0xFF
        node_id = packed >> 8
        types = tuple(reader.data[reader.pos:reader.pos + 4])
        reader.pos += 4
        edge_offset = reader.u32()
        reader.u32()  # death point offset
        neighbour_count = reader.u8()
        reader.u8()  # death point count
        raw.append({
            "id": vertex_id,
            "level_id": level_id,
            "node_id": node_id,
            "local": local,
            "global": global_pos,
            "types": types,
            "edge_offset": edge_offset,
            "neighbour_count": neighbour_count,
        })

    vertices: list[Vertex] = []
    for item in raw:
        edges: list[tuple[int, float]] = []
        count = item["neighbour_count"]
        if count:
            pos = vertex_base + item["edge_offset"]
            if pos + count * 6 > len(data):
                raise ValueError(f"edge list of vertex {item['id']} is out of bounds")
            for index in range(count):
                target = struct.unpack_from("<H", data, pos + index * 6)[0]
                distance = struct.unpack_from("<f", data, pos + index * 6 + 2)[0]
                edges.append((target, distance))
        vertices.append(Vertex(
            id=item["id"],
            level_id=item["level_id"],
            node_id=item["node_id"],
            local=item["local"],
            global_pos=item["global"],
            types=item["types"],
            edges=edges,
        ))

    # sanity: directed edge count should match the header
    actual_edges = sum(len(vertex.edges) for vertex in vertices)
    if actual_edges != edge_count:
        raise ValueError(f"edge count mismatch: header={edge_count}, actual={actual_edges}")

    # CS/CoP embed per-level cross tables in the game.graph payload after
    # vertices, edges and death points. SoC-style data keeps them in separate
    # ``level.gct`` files, so this map is empty there.
    cross_tables: dict[int, bytes] = {}
    cross_start = (
        vertex_base + vertex_count * 42 + edge_count * 6 + death_point_count * 20
    )
    pos = cross_start
    while pos + 4 <= len(data):
        block_size = struct.unpack_from("<I", data, pos)[0]
        if block_size < 4 or pos + block_size > len(data):
            break
        block = data[pos + 4:pos + block_size]
        # CGameLevelCrossTable::CHeader is 44 bytes (12 + two xrGUIDs).
        if len(block) >= 44:
            version_, node_count, graph_count = struct.unpack_from("<III", block, 0)
            level_guid = block[12:28]
            level_id = next(
                (lid for lid, level in levels.items() if level.guid == level_guid),
                None,
            )
            if level_id is not None:
                cells = node_count * 6
                if len(block) >= 44 + cells:
                    cross_tables[level_id] = block[:44 + cells]
        pos += block_size

    digest = hashlib.sha256(data).hexdigest().upper()
    return GameGraph(
        version, levels, vertices, Path(source), len(data), digest, cross_tables
    )


# --------------------------------------------------------------------------- level.ai

@dataclass
class LevelAIHeader:
    version: int
    count: int
    cell_size: float
    size_y: float
    min: tuple[float, float, float]
    max: tuple[float, float, float]
    guid: bytes

    @property
    def row_length(self) -> int:
        return int(math.floor((self.max[2] - self.min[2]) / self.cell_size + 1.5))

    @property
    def column_length(self) -> int:
        return int(math.floor((self.max[0] - self.min[0]) / self.cell_size + 1.5))


def read_level_ai_header(path: str | Path) -> LevelAIHeader:
    data = Path(path).read_bytes()
    if len(data) < 56:
        raise ValueError("level.ai is too short")
    values = struct.unpack_from("<IIff6f16s", data, 0)
    version, count, cell_size, size_y = values[0:4]
    box = values[4:10]
    return LevelAIHeader(
        version=int(version),
        count=int(count),
        cell_size=float(cell_size),
        size_y=float(size_y),
        min=(float(box[0]), float(box[1]), float(box[2])),
        max=(float(box[3]), float(box[4]), float(box[5])),
        guid=values[10],
    )


@dataclass
class LevelGCTHeader:
    version: int
    node_count: int
    graph_point_count: int
    level_guid: bytes
    game_guid: bytes


def build_level_gct(cross_table: bytes) -> bytes:
    """Wrap an embedded chunk-4 cross table into a standalone level.gct."""
    if len(cross_table) < 44:
        raise ValueError("cross table is too short")
    _version, node_count, _graph_count = struct.unpack_from("<III", cross_table, 0)
    cells = cross_table[44:44 + node_count * 6]
    if len(cells) != node_count * 6:
        raise ValueError("cross table is truncated")
    payload = bytearray(60 + len(cells))
    # Standalone level.gct layout: chunk 0 = CHeader (44 bytes),
    # chunk 1 = CCell array (u16 graph index + float distance).
    struct.pack_into("<II", payload, 0, 0, 44)
    payload[8:52] = cross_table[:44]
    struct.pack_into("<II", payload, 52, 1, len(cells))
    payload[60:] = cells
    return bytes(payload)


def read_level_gct_header(path: str | Path) -> LevelGCTHeader:
    data = Path(path).read_bytes()
    if len(data) < 60:
        raise ValueError("level.gct is too short")
    # chunk 0: [u32 id][u32 size] then CHeader (44 bytes)
    version, node_count, graph_point_count = struct.unpack_from("<III", data, 8)
    level_guid = data[20:36]
    game_guid = data[36:52]
    return LevelGCTHeader(version, int(node_count), int(graph_point_count), level_guid, game_guid)


# --------------------------------------------------------------------------- spawn names

_SPAWN_NAME_RE = re.compile(
    rb"graph_point\x00([A-Za-z0-9_]{1,80})\x00(?:\x00|\xff)\xfe"
)


def read_spawn_graph_points(spawn_path: str | Path, bbox: tuple[tuple[float, float, float],
                                                               tuple[float, float, float]] | None = None,
                            margin: float = 2.0) -> list[dict]:
    """Extract graph point names + positions from a level.spawn.

    Each ``CSE_ALifeGraphPoint`` starts with the section name ``graph_point`` and
    stores ``<name>\\0\\0\\xFE<float x><float y><float z>``.
    """
    data = Path(spawn_path).read_bytes()
    points: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for match in _SPAWN_NAME_RE.finditer(data):
        name = match.group(1).decode("ascii")
        pos = match.end()
        if pos + 12 > len(data):
            continue
        x, y, z = struct.unpack_from("<fff", data, pos)
        if not all(math.isfinite(value) for value in (x, y, z)):
            continue
        if bbox is not None:
            (min_x, _min_y, min_z), (max_x, _max_y, max_z) = bbox
            # Graph points may sit above the AI-map bbox (roofs, hills), so
            # validate only X/Z against the level bounds.
            if not (min_x - margin <= x <= max_x + margin
                    and min_z - margin <= z <= max_z + margin):
                continue
        key = (name, int(round(x * 10)) * 1000000 + int(round(z * 10)))
        if key in seen:
            continue
        seen.add(key)
        points.append({"name": name, "pos": [round(x, 4), round(y, 4), round(z, 4)]})
    points.sort(key=lambda item: item["name"])
    return points
