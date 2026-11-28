"""Small corpus helpers: find real LTX examples for a scheme."""

from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .condlist import parse_condlist
from .ltx import parse_file


def scheme_of(section: str) -> str:
    value = re.sub(r"\d", "", section)
    return value.split("@", 1)[0]


@lru_cache(maxsize=4)
def _example_index(gamedata_str: str) -> dict[str, list[dict]]:
    gamedata = Path(gamedata_str)
    root = (gamedata / "config" / "scripts").resolve()
    index: dict[str, list[dict]] = defaultdict(list)
    for path in sorted(root.rglob("*.ltx")):
        try:
            ltx = parse_file(path)
        except OSError:
            continue
        logic = ltx.section("logic")
        if logic is None:
            continue
        active = logic.value("active")
        if not active:
            continue
        clauses = parse_condlist(active)
        targets = [c.target for c in clauses if c.target and c.target.lower() not in ("nil", "never")]
        if not targets:
            continue
        item = {
            "path": path.relative_to(root).as_posix(),
            "active": active,
            "line": logic.line_of("active"),
            "targets": targets,
        }
        for target in targets:
            index[scheme_of(target).lower()].append(item)
    return dict(index)


def find_examples(gamedata: Path, scheme: str, limit: int = 30) -> list[dict]:
    index = _example_index(str(gamedata.resolve()))
    return list(index.get(scheme.lower(), []))[:limit]
