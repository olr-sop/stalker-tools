#!/usr/bin/env python3
"""Read-only inventory of XR Logic LTX sections and scheme usage.

No third-party dependencies. Reads Windows-1251 by default, writes UTF-8.
The script never writes into gamedata; the output path must be outside it or
explicitly allowed by the caller.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable


SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*(?::\s*(.*?))?\s*$")
ACTIVE_RE = re.compile(r"^\s*active\s*=\s*(.+?)\s*$", re.IGNORECASE)
SCHEME_RE = re.compile(r"load_scheme\(\s*\"([^\"]+)\"\s*,\s*\"([^\"]+)\"\s*,\s*(stype_\w+)\s*\)")
DIGITS_RE = re.compile(r"\d")


def read_cp1251(path: Path) -> str:
    return path.read_bytes().decode("cp1251")


def read_text_auto(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace"), "utf-8-bom"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1251", "replace"), "cp1251"


def strip_comment(line: str) -> str:
    # LTX comments start with ';'. Keep it simple and predictable.
    return line.split(";", 1)[0]


def parse_ltx(path: Path) -> list[dict]:
    text, _encoding = read_text_auto(path)
    sections: list[dict] = []
    current: dict | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        code = strip_comment(raw).strip()
        if not code:
            continue
        m = SECTION_RE.match(code)
        if m:
            current = {
                "name": m.group(1).strip(),
                "parents": [p.strip() for p in (m.group(2) or "").split(",") if p.strip()],
                "line": lineno,
                "entries": [],
            }
            sections.append(current)
            continue
        if current is None or "=" not in code:
            continue
        key, value = code.split("=", 1)
        current["entries"].append({
            "key": key.strip(),
            "value": value.strip(),
            "line": lineno,
        })
    return sections


def scheme_of(section: str) -> str:
    value = DIGITS_RE.sub("", section)
    return value.split("@", 1)[0]


def load_registry(scripts_dir: Path) -> list[dict]:
    modules = read_cp1251(scripts_dir / "modules.script")
    result = []
    for lineno, line in enumerate(modules.splitlines(), 1):
        code = line.split(";", 1)[0].lstrip()
        if code.startswith("--"):
            continue
        m = SCHEME_RE.search(line)
        if not m:
            continue
        filename, scheme, stype = m.groups()
        result.append({
            "file": filename,
            "scheme": scheme,
            "stype": stype,
            "line": lineno,
            "exists": (scripts_dir / f"{filename}.script").exists(),
        })
    return result


def first_entry(section: dict, key: str) -> str | None:
    lowered = key.lower()
    for entry in section["entries"]:
        if entry["key"].lower() == lowered:
            return entry["value"]
    return None


def iter_ltx(root: Path) -> Iterable[Path]:
    yield from sorted(root.rglob("*.ltx"))


def scan(gamedata: Path) -> dict:
    scripts = gamedata / "scripts"
    config_scripts = gamedata / "config" / "scripts"
    registry = load_registry(scripts)
    known = {item["scheme"] for item in registry}

    usage: Counter[str] = Counter()
    states: Counter[str] = Counter()
    keys: dict[str, Counter[str]] = defaultdict(Counter)
    logic_keys: Counter[str] = Counter()
    active_missing: list[dict] = []
    unknown_active: list[dict] = []
    parse_errors: list[dict] = []

    files = 0
    active_total = 0
    for path in iter_ltx(config_scripts):
        files += 1
        try:
            sections = parse_ltx(path)
        except OSError as exc:
            parse_errors.append({"file": str(path), "error": str(exc)})
            continue

        by_name = {s["name"].lower(): s for s in sections}
        logic = by_name.get("logic")
        if logic is None:
            continue
        active_value = first_entry(logic, "active")
        if not active_value:
            continue
        active_total += 1
        for entry in logic["entries"]:
            logic_keys[entry["key"].lower()] += 1

        # The real parser supports a condlist in `active`; for inventory we use
        # the last comma-separated token, which is normally the else branch.
        active_name = active_value.split(",")[-1].strip()
        active_name = re.sub(r"^\{[^}]*\}\s*", "", active_name)
        active_name = re.sub(r"^%[^%]*%\s*", "", active_name).strip()
        scheme = scheme_of(active_name)

        if scheme == "nil":
            unknown_active.append({"file": str(path.relative_to(config_scripts)), "active": active_value, "scheme": "nil"})
            continue
        if scheme not in known:
            unknown_active.append({"file": str(path.relative_to(config_scripts)), "active": active_value, "scheme": scheme})
            continue

        usage[scheme] += 1
        if active_name.lower() not in by_name:
            active_missing.append({
                "file": str(path.relative_to(config_scripts)),
                "active": active_value,
                "section": active_name,
                "line": logic["line"],
            })

        for section in sections:
            if scheme_of(section["name"].lower()) != scheme:
                continue
            states[scheme] += 1
            for entry in section["entries"]:
                keys[scheme][entry["key"].lower()] += 1

    return {
        "source": str(gamedata),
        "files": files,
        "active_total": active_total,
        "registry_total": len(registry),
        "registry_missing": [r for r in registry if not r["exists"]],
        "usage": dict(usage),
        "states": dict(states),
        "keys": {k: dict(v) for k, v in keys.items()},
        "logic_keys": dict(logic_keys),
        "active_missing": active_missing,
        "unknown_active": unknown_active,
        "parse_errors": parse_errors,
    }


def to_markdown(data: dict) -> str:
    lines = [
        "# XR Logic: инвентаризация LTX",
        "",
        f"Источник: `{data['source']}`.",
        "",
        f"- LTX-файлов: **{data['files']}**",
        f"- `[logic] active`: **{data['active_total']}**",
        f"- зарегистрированных схем: **{data['registry_total']}**",
        f"- схем без файла: **{len(data['registry_missing'])}**",
        "",
        "## Использование схем",
        "",
        "| Схема | active | states |",
        "|---|---:|---:|",
    ]
    for scheme, count in sorted(data["usage"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| `{scheme}` | {count} | {data['states'].get(scheme, 0)} |")
    lines += ["", "## Поля `[logic]`", "", "| Поле | Встречается |", "|---|---:|"]
    for key, count in sorted(data["logic_keys"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| `{key}` | {count} |")
    lines += ["", "## Ошибки `active`", ""]
    if not data["active_missing"]:
        lines.append("Нет.")
    else:
        lines += ["| Файл | Строка | active | Секция |", "|---|---:|---|---|"]
        for item in data["active_missing"][:200]:
            lines.append(f"| `{item['file']}` | {item['line']} | `{item['active']}` | `{item['section']}` |")
    lines += ["", "## Неизвестные `active`", ""]
    if not data["unknown_active"]:
        lines.append("Нет.")
    else:
        lines += ["| Файл | active | Схема |", "|---|---|---|"]
        for item in data["unknown_active"][:200]:
            lines.append(f"| `{item['file']}` | `{item['active']}` | `{item['scheme']}` |")
    lines += ["", "## Схемы без файла", ""]
    if not data["registry_missing"]:
        lines.append("Нет.")
    else:
        lines += ["| Схема | Файл | Тип | Строка |", "|---|---|---|---:|"]
        for item in data["registry_missing"]:
            lines.append(f"| `{item['scheme']}` | `{item['file']}.script` | `{item['stype']}` | {item['line']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gamedata", type=Path, required=True, help="path to gamedata")
    parser.add_argument("--json", type=Path, help="write JSON report")
    parser.add_argument("--md", type=Path, help="write Markdown report")
    args = parser.parse_args()

    if not (args.gamedata / "scripts" / "modules.script").exists():
        parser.error(f"not a gamedata tree: {args.gamedata}")
    if not (args.gamedata / "config" / "scripts").exists():
        parser.error(f"no config/scripts in: {args.gamedata}")

    data = scan(args.gamedata)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(to_markdown(data), encoding="utf-8", newline="\n")
    if not args.json and not args.md:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
