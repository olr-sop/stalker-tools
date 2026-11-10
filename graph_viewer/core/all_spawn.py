"""Reader for global ``all.spawn`` / ``olr.spawn`` files.

The game stores the global ALife spawn as an ``IReader`` chunk container:
chunk 0 is the header, chunk 1 is the spawn graph, chunk 2 is the artefact
position table and chunk 3 is the patrol path storage.  The spawn graph
stores one ``CServerEntityWrapper`` per vertex; its chunk 0 contains an
``M_SPAWN`` NET_Packet with section/name/position and the class STATE block.

This parser intentionally extracts only the fields needed by the viewer:
section, object name, local position, level graph id and custom data.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

M_SPAWN = 1
M_SPAWN_VERSION = 1 << 5


@dataclass
class AllSpawnObject:
    vertex_id: int
    section: str
    name: str
    pos: tuple[float, float, float]
    graph_id: int
    custom: str
    version: int | None
    packet_size: int
    spawn_flags: int
    state_flags: int
    story_id: int
    spawn_story_id: int


def _chunks(data: bytes, start: int, end: int) -> Iterator[tuple[int, int, int]]:
    pos = start
    while pos + 8 <= end:
        chunk_id, size = struct.unpack_from("<II", data, pos)
        data_start = pos + 8
        data_end = data_start + size
        if data_end > end:
            return
        yield chunk_id, data_start, data_end
        pos = data_end


def _cstring(data: bytes, pos: int, end: int) -> tuple[str, int]:
    zero = data.find(b"\x00", pos, end)
    if zero < 0:
        return "", end
    return data[pos:zero].decode("cp1251", "replace"), zero + 1


def _base_state(state: bytes, start: int = 0) -> tuple[int, str, int, int, int]:
    """Read CSE_ALifeObject graph id, custom data and flags from STATE."""
    pos = start
    if pos + 2 > len(state):
        return 0xFFFF, "", 0, 0xFFFFFFFF, 0xFFFFFFFF
    graph_id = struct.unpack_from("<H", state, pos)[0]
    pos += 2
    if pos + 4 + 4 + 4 + 4 > len(state):
        return graph_id, "", 0, 0xFFFFFFFF, 0xFFFFFFFF
    pos += 4  # m_fDistance
    pos += 4  # m_bDirectControl
    pos += 4  # m_tNodeID
    flags = struct.unpack_from("<I", state, pos)[0]
    pos += 4  # m_flags
    custom, pos = _cstring(state, pos, len(state))
    story_id = struct.unpack_from("<I", state, pos)[0] if pos + 4 <= len(state) else 0xFFFFFFFF
    pos += 4
    spawn_story_id = struct.unpack_from("<I", state, pos)[0] if pos + 4 <= len(state) else 0xFFFFFFFF
    return graph_id, custom, flags, story_id, spawn_story_id


def _trader_prefix_end(state: bytes, version: int | None = None) -> int | None:
    """Skip CSE_ALifeTraderAbstract fields for stalker packets."""
    pos = 0
    if pos + 4 > len(state):
        return None
    pos += 4  # money
    _, pos = _cstring(state, pos, len(state))  # specific character
    if pos + 4 > len(state):
        return None
    pos += 4  # trader flags
    _, pos = _cstring(state, pos, len(state))  # character profile
    if pos + 12 > len(state):
        return None
    pos += 12  # community, rank, reputation
    _, pos = _cstring(state, pos, len(state))  # character name
    if version is not None and version > 124:
        pos += 2  # CoP deadbody flags
    return pos


def _state_info(section: str, state: bytes, graph_count: int,
                version: int | None = None):
    info = _base_state(state, 0)
    graph_id, _custom, _flags, _story, _spawn_story = info
    if graph_id < graph_count:
        return info

    # CSE_ALifeTraderAbstract is written before the base CSE_ALifeObject
    # state, so stalkers need the prefix skipped manually.  Original-game
    # sections do not always contain "stalker" in their names, so try the
    # prefix for any packet whose first graph id looks invalid.
    prefix = _trader_prefix_end(state, version)
    if prefix is not None:
        prefixed = _base_state(state, prefix)
        if prefixed[0] < graph_count:
            return prefixed
    return info


def _spawn_packet(packet: bytes):
    pos = 0
    if len(packet) < 2:
        raise ValueError("short spawn packet")
    message_id = struct.unpack_from("<H", packet, pos)[0]
    pos += 2
    if message_id != M_SPAWN:
        raise ValueError(f"not M_SPAWN: {message_id}")
    section, pos = _cstring(packet, pos, len(packet))
    name, pos = _cstring(packet, pos, len(packet))
    if pos + 2 + 12 + 12 + 8 + 2 > len(packet):
        raise ValueError("truncated spawn header")
    pos += 2  # s_gameid, s_RP
    x, y, z = struct.unpack_from("<fff", packet, pos)
    pos += 12
    pos += 12  # o_Angle
    pos += 8  # RespawnTime, ID, ID_Parent, ID_Phantom
    flags = struct.unpack_from("<H", packet, pos)[0]
    pos += 2

    version = None
    if flags & M_SPAWN_VERSION:
        version = struct.unpack_from("<H", packet, pos)[0]
        pos += 2
    if version is not None and version > 120:
        pos += 2  # m_gameType (CS/CoP spawn versions)
    if version is not None and version > 69:
        pos += 2  # script version
    if version is not None and version > 70:
        if version > 93:
            client_size = struct.unpack_from("<H", packet, pos)[0]
            pos += 2
        else:
            client_size = packet[pos]
            pos += 1
        pos += client_size
    if version is not None and version > 79:
        pos += 2  # m_tSpawnID
    if pos + 2 > len(packet):
        raise ValueError("truncated state size")
    state_size = struct.unpack_from("<H", packet, pos)[0]
    pos += 2
    state = packet[pos:pos + state_size]
    return section, name, (x, y, z), state, version, flags


def read_all_spawn_chunk(path: str | Path, chunk_id: int = 4) -> bytes | None:
    """Return an embedded top-level chunk (game.graph is chunk 4)."""
    data = Path(path).read_bytes()
    for cid, start, end in _chunks(data, 0, len(data)):
        if cid == chunk_id:
            return data[start:end]
    return None


def read_all_spawn(path: str | Path, graph_vertex_count: int) -> list[AllSpawnObject]:
    data = Path(path).read_bytes()
    top = {chunk_id: (start, end) for chunk_id, start, end in _chunks(data, 0, len(data))}
    if 1 not in top:
        raise ValueError("all.spawn has no spawn graph chunk")
    graph_start, graph_end = top[1]
    graph_chunks = {chunk_id: (start, end)
                    for chunk_id, start, end in _chunks(data, graph_start, graph_end)}
    if 1 not in graph_chunks:
        raise ValueError("all.spawn graph has no vertices")

    vertices_start, vertices_end = graph_chunks[1]
    objects: list[AllSpawnObject] = []
    for vertex_id, vertex_start, vertex_end in _chunks(data, vertices_start, vertices_end):
        vertex_chunks = {chunk_id: (start, end)
                         for chunk_id, start, end in _chunks(data, vertex_start, vertex_end)}
        if 1 not in vertex_chunks:
            continue
        wrapper_start, wrapper_end = vertex_chunks[1]
        wrapper_chunks = {chunk_id: (start, end)
                          for chunk_id, start, end in _chunks(data, wrapper_start, wrapper_end)}
        if 0 not in wrapper_chunks:
            continue
        packet_start, packet_end = wrapper_chunks[0]
        if packet_start + 2 > packet_end:
            continue
        packet_size = struct.unpack_from("<H", data, packet_start)[0]
        packet = data[packet_start + 2:packet_start + 2 + packet_size]
        try:
            section, name, pos, state, version, flags = _spawn_packet(packet)
            graph_id, custom, state_flags, story_id, spawn_story_id = _state_info(
                section, state, graph_vertex_count, version)
        except (ValueError, struct.error):
            continue
        objects.append(AllSpawnObject(
            vertex_id=vertex_id,
            section=section,
            name=name,
            pos=pos,
            graph_id=graph_id,
            custom=custom,
            version=version,
            packet_size=packet_size,
            spawn_flags=flags,
            state_flags=state_flags,
            story_id=story_id,
            spawn_story_id=spawn_story_id,
        ))
    return objects
