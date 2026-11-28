#!/usr/bin/env python3
"""Generate a reference card for every registered scheme.

Reads modules.script + config/scripts, writes a Markdown table with fields,
methods, usage and real examples. No third-party dependencies.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from xr_logic_lab.core.condlist import parse_condlist
from xr_logic_lab.core.ltx import parse_file
from xr_logic_lab.core.registry import load_registry


def scheme_of(section: str) -> str:
    import re

    value = re.sub(r"\d", "", section)
    return value.split("@", 1)[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gamedata", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    registry = load_registry(args.gamedata)
    root = args.gamedata / "config" / "scripts"
    examples: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    usage: Counter[str] = Counter()
    states: Counter[str] = Counter()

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
        rel = path.relative_to(root).as_posix()
        clauses = parse_condlist(active)
        for clause in clauses:
            target = clause.target.strip()
            if not target or target.lower() in ("nil", "never"):
                continue
            scheme = scheme_of(target)
            usage[scheme] += 1
            if len(examples[scheme]) < 5:
                examples[scheme].append((rel, active, logic.line_of("active")))
        # Count state sections by their own prefix.
        for section in ltx.sections:
            scheme = scheme_of(section.name)
            if scheme in registry.schemes:
                states[scheme] += 1

    lines = [
        "# 15. Справочник всех зарегистрированных схем",
        "",
        "**Сгенерировано:** 2026-11-28.",
        "**Источники:** `gamedata/scripts/modules.script`, `gamedata/scripts/*.script`, `gamedata/config/scripts/**`.",
        "**Правило:** файл можно перегенерировать; смысловые уточнения добавляются отдельными `Обновление`.",
        "",
        "Для каждой схемы: тип, файл, наличие `set_scheme`/`add_to_binder`, поля, методы, использование в корпусе и примеры.",
        "",
    ]

    for name in registry.order:
        spec = registry.schemes[name]
        lines.append(f"## `{name}`")
        lines.append("")
        lines.append(f"- **Тип:** `{spec.stype}`")
        lines.append(f"- **Файл:** `{spec.file}.script`")
        lines.append(f"- **set_scheme:** {'да' if spec.has_set_scheme else '—'}; **add_to_binder:** {'да' if spec.has_add_to_binder else '—'}")
        if spec.stype == "stype_stalker":
            order = "net_spawn → configure_schemes → activate_by_section → set_scheme → add_to_binder → activate_scheme; регулярно: planner execute; save/load."
        else:
            order = "net_spawn/первый update → initialize_obj → set_scheme → add_to_binder → reset_scheme; регулярно: update из биндера; save/load."
        lines.append(f"- **Порядок:** {order}")
        lines.append(f"- **Использование:** `active` — {usage.get(name, 0)}; state-секций — {states.get(name, 0)}")
        if spec.required_fields:
            lines.append("- **Обязательные поля:** " + ", ".join(f"`{x}`" for x in sorted(spec.required_fields)))
        if spec.optional_fields:
            lines.append("- **Опциональные поля:** " + ", ".join(f"`{x}`" for x in sorted(spec.optional_fields)))
        if spec.methods:
            events = sorted(m for m in spec.methods if m in {
                "activate_scheme", "reset_scheme", "deactivate", "update", "execute",
                "initialize", "finalize", "save", "load", "hit_callback", "death_callback",
                "use_callback", "waypoint_callback", "enemy_callback", "net_destroy",
                "extrapolate_callback", "zone_enter", "zone_leave", "combat_callback",
                "on_global_anim_request", "on_head_anim_request", "on_sound_end",
            })
            if events:
                lines.append("- **События/фазы:** " + ", ".join(f"`{x}`" for x in events))
        if examples.get(name):
            lines.append("- **Примеры:**")
            for rel, active, line in examples[name]:
                lines.append(f"  - `{rel}:{line}` — `active = {active}`")
        else:
            lines.append("- **Примеры:** в `config/scripts` нет `active`; может включаться из spawn/гулага или быть мёртвой.")
        lines.append("")

    lines += [
        "## Ограничения",
        "",
        "- Примеры — только `config/scripts`; spawn custom data и динамические LTX не учтены.",
        "- `methods` — объявления функций; наличие метода не гарантирует вызов биндером.",
        "- Поля извлечены сканером `cfg_get_*`; динамические имена не раскрыты.",
        "- Для глубокой семантики смотрите `06`–`09` и `JOURNAL.md`.",
        "",
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {args.out} ({len(lines)} lines, {len(registry.order)} schemes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
