"""CLI entry point for XR Logic Lab."""

from __future__ import annotations

import argparse
import difflib
import sys
from pathlib import Path

from .core.corpus import find_examples
from .core.graph import build_graph
from .core.gulag import job_summary, load_gulag_corpus, validate_gulag_corpus, validate_gulag_job
from .core.ltx import decode_bytes, parse_file
from .core.lua_check import check_file, check_lua, format_result
from .core.paths import load_paths, load_spawn_paths
from .core.registry import load_condlist_functions, load_registry
from .core.resources import build_resource_index
from .core.simulator import SimState, Simulator, format_trace, simulate_file
from .core.spawn_data import load_spawn_logic
from .core.validator import Diagnostic, validate_file, validate_text


def _require_gamedata(args: argparse.Namespace) -> Path:
    if not args.gamedata:
        print("! --gamedata is required for this command", file=sys.stderr)
        raise SystemExit(2)
    return Path(args.gamedata)


def cmd_validate(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    registry = load_registry(gamedata)
    conditions, effects = load_condlist_functions(gamedata)
    files: list[Path] = []
    if args.file:
        files = [Path(args.file)]
    else:
        files = sorted((gamedata / "config" / "scripts").rglob("*.ltx"))
    all_diags: list[Diagnostic] = []
    if args.paths_json:
        known_paths = load_paths(Path(args.paths_json))
    elif args.no_paths:
        known_paths = None
    else:
        known_paths = load_spawn_paths(gamedata) or None
    resources = None if args.no_resources else build_resource_index(gamedata)
    for path in files:
        if not path.exists():
            print(f"! file not found: {path}", file=sys.stderr)
            continue
        all_diags.extend(validate_file(gamedata, path, registry, conditions, effects, known_paths=known_paths, resources=resources))
    if args.json:
        import json

        print(json.dumps([d.__dict__ for d in all_diags], ensure_ascii=False, indent=2))
    else:
        for diag in all_diags:
            print(diag.format())
        counts: dict[str, int] = {}
        for diag in all_diags:
            counts[diag.severity] = counts.get(diag.severity, 0) + 1
        print()
        print(f"files: {len(files)}, diagnostics: {len(all_diags)}, " + ", ".join(f"{k}:{v}" for k, v in sorted(counts.items())))
        if known_paths:
            print(f"paths: {len(known_paths)} names from all.spawn/JSON")
    return 1 if any(d.severity in ("P0", "P1") for d in all_diags) else 0


def cmd_registry(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    registry = load_registry(gamedata)
    print(f"{'scheme':22} {'file':26} {'stype':18} {'set':3} {'bind':4} {'exists':6}")
    for name in registry.order:
        spec = registry.schemes[name]
        print(f"{spec.scheme:22} {spec.file:26} {spec.stype:18} "
              f"{'yes' if spec.has_set_scheme else '-':3} "
              f"{'yes' if spec.has_add_to_binder else '-':4} "
              f"{'yes' if spec.exists else 'NO':6}")
    print(f"\ntotal: {len(registry.schemes)}")
    return 0


def _all_diagnostics(args: argparse.Namespace) -> tuple[list[Path], list[Diagnostic]]:
    gamedata = _require_gamedata(args)
    registry = load_registry(gamedata)
    conditions, effects = load_condlist_functions(gamedata)
    files = [Path(args.file)] if getattr(args, "file", None) else sorted((gamedata / "config" / "scripts").rglob("*.ltx"))
    if getattr(args, "paths_json", None):
        known_paths = load_paths(Path(args.paths_json))
    elif getattr(args, "no_paths", False):
        known_paths = None
    else:
        known_paths = load_spawn_paths(gamedata) or None
    resources = None if getattr(args, "no_resources", False) else build_resource_index(gamedata)
    diags: list[Diagnostic] = []
    for path in files:
        if not path.exists():
            print(f"! file not found: {path}", file=__import__("sys").stderr)
            continue
        diags.extend(validate_file(gamedata, path, registry, conditions, effects, known_paths=known_paths, resources=resources))
    return files, diags


def cmd_summary(args: argparse.Namespace) -> int:
    files, diags = _all_diagnostics(args)
    by_rule: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    by_file: dict[str, int] = {}
    for diag in diags:
        by_rule[diag.rule] = by_rule.get(diag.rule, 0) + 1
        by_severity[diag.severity] = by_severity.get(diag.severity, 0) + 1
        by_file[diag.file] = by_file.get(diag.file, 0) + 1
    print(f"files: {len(files)}, diagnostics: {len(diags)}")
    print("severity: " + ", ".join(f"{k}:{v}" for k, v in sorted(by_severity.items())))
    print("by rule:")
    for rule, count in sorted(by_rule.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {rule}: {count}")
    print("top files:")
    for path, count in sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))[:20]:
        print(f"  {count:3} {path}")
    return 1 if any(d.severity in ("P0", "P1") for d in diags) else 0


def cmd_gulag(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    corpus = load_gulag_corpus(gamedata)
    if not corpus.jobs:
        print("no static gulag_*.ltx jobs found", file=sys.stderr)
        return 1
    if args.list:
        for item in job_summary(corpus)[: args.limit]:
            flag = "template" if item["template"] else ("test" if item["test"] else "job")
            print(f"{item['source']}:{item['line']:<4} {item['root']:52} {item['scheme']:10} {flag}")
        print(f"\njobs: {len(corpus.jobs)}, referenced: {sum(1 for j in corpus.jobs if j.referenced)}")
        return 0
    registry = load_registry(gamedata)
    conditions = effects = None
    if args.job:
        job = corpus.job(args.job)
        if job is None:
            print(f"! gulag job not found: {args.job}", file=sys.stderr)
            return 2
        from .core.registry import load_condlist_functions
        conditions, effects = load_condlist_functions(gamedata)
        from .core.paths import load_spawn_paths
        from .core.resources import build_resource_index
        if args.paths_json:
            from .core.paths import load_paths
            known_paths = load_paths(Path(args.paths_json))
        else:
            known_paths = None if args.no_paths else (load_spawn_paths(gamedata) or None)
        resources = None if args.no_resources else build_resource_index(gamedata)
        diags = validate_gulag_job(job, corpus, registry, conditions, effects,
                                   known_paths=known_paths, resources=resources)
        if args.json:
            import json
            print(json.dumps([d.__dict__ for d in diags], ensure_ascii=False, indent=2))
            return 0
        print(f"{job.source}:{job.line}  {job.root}  active={job.active}  scheme={job.scheme}")
        for diag in diags:
            print(diag.format())
        print(f"\ndiagnostics: {len(diags)}")
        return 1 if any(d.severity in ("P0", "P1") for d in diags) else 0
    from .core.paths import load_spawn_paths
    from .core.resources import build_resource_index
    if args.paths_json:
        from .core.paths import load_paths
        known_paths = load_paths(Path(args.paths_json))
    else:
        known_paths = None if args.no_paths else (load_spawn_paths(gamedata) or None)
    resources = None if args.no_resources else build_resource_index(gamedata)
    corpus, diags = validate_gulag_corpus(
        gamedata, include_templates=args.include_templates,
        registry=registry, known_paths=known_paths, resources=resources,
    )
    if args.json:
        import json
        print(json.dumps([d.__dict__ for d in diags], ensure_ascii=False, indent=2))
        return 0
    counts: dict[str, int] = {}
    by_rule: dict[str, int] = {}
    for diag in diags:
        counts[diag.severity] = counts.get(diag.severity, 0) + 1
        by_rule[diag.rule] = by_rule.get(diag.rule, 0) + 1
    print(f"gulag jobs: {len(corpus.jobs)}, diagnostics: {len(diags)}")
    print("severity: " + ", ".join(f"{k}:{v}" for k, v in sorted(counts.items())))
    for rule, count in sorted(by_rule.items()):
        print(f"  {rule}: {count}")
    for diag in diags[: args.limit]:
        print(diag.format())
    if len(diags) > args.limit:
        print(f"... {len(diags) - args.limit} more")
    return 1 if any(d.severity in ("P0", "P1") for d in diags) else 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import serve

    serve(Path(args.gamedata) if args.gamedata else None, host=args.host, port=args.port)
    return 0


def cmd_spawn(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    objects = load_spawn_logic(gamedata)
    if args.name:
        wanted = args.name.lower()
        objects = [o for o in objects if o.name.lower() == wanted]
    if not objects:
        print("no spawn objects with [logic] custom data found", file=sys.stderr)
        return 1
    if args.list or args.name:
        for item in objects[: args.limit]:
            print(f"{item.name:40} {item.section:24} states={item.inline_states} story={item.story_id}")
        print(f"\nobjects: {len(objects)}")
        return 0
    registry = load_registry(gamedata)
    conditions, effects = load_condlist_functions(gamedata)
    known_paths = None if args.no_paths else (load_spawn_paths(gamedata) or None)
    resources = None if args.no_resources else build_resource_index(gamedata)
    seen: set[str] = set()
    all_diags: list[Diagnostic] = []
    unique = 0
    import hashlib

    for item in objects:
        key = hashlib.sha1(item.custom.encode("utf-8", "ignore")).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        unique += 1
        all_diags.extend(validate_text(
            gamedata, item.custom, filename=item.label, registry=registry,
            known_paths=known_paths, resources=resources,
        ))
    counts: dict[str, int] = {}
    for diag in all_diags:
        counts[diag.severity] = counts.get(diag.severity, 0) + 1
    if args.json:
        import json

        print(json.dumps([d.__dict__ for d in all_diags], ensure_ascii=False, indent=2))
        return 0
    print(f"spawn objects: {len(objects)}, unique logic blocks: {unique}, diagnostics: {len(all_diags)}")
    print("severity: " + ", ".join(f"{k}:{v}" for k, v in sorted(counts.items())))
    for diag in all_diags[: args.limit]:
        print(diag.format())
    if len(all_diags) > args.limit:
        print(f"... {len(all_diags) - args.limit} more")
    return 1 if any(d.severity in ("P0", "P1") for d in all_diags) else 0


def cmd_diff(args: argparse.Namespace) -> int:
    a = Path(args.a)
    b = Path(args.b)
    if not a.exists() or not b.exists():
        print("! both files must exist", file=sys.stderr)
        return 2
    left, _ = decode_bytes(a.read_bytes())
    right, _ = decode_bytes(b.read_bytes())
    diff = difflib.unified_diff(
        left.splitlines(keepends=True),
        right.splitlines(keepends=True),
        fromfile=str(a),
        tofile=str(b),
        n=args.context,
    )
    text = "".join(diff)
    if text:
        print(text, end="" if text.endswith("\n") else "\n")
        return 1
    print("no differences")
    return 0


def cmd_examples(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    examples = find_examples(gamedata, args.scheme, limit=args.limit)
    if args.json:
        import json

        print(json.dumps(examples, ensure_ascii=False, indent=2))
        return 0
    if not examples:
        print(f"no examples for '{args.scheme}' in config/scripts")
        return 1
    for item in examples:
        print(f"{item['path']}:{item['line']}  active = {item['active']}")
    return 0


def cmd_graph(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    path = Path(args.file)
    if not path.exists():
        print(f"! file not found: {path}", file=__import__("sys").stderr)
        return 2
    registry = load_registry(gamedata)
    graph = build_graph(parse_file(path), registry)
    if args.json:
        import json

        print(json.dumps(graph.to_dict(), ensure_ascii=False, indent=2))
        return 0
    print(f"nodes: {len(graph.nodes)}, edges: {len(graph.edges)}, unreachable: {len(graph.unreachable)}")
    for node in graph.nodes.values():
        flags = []
        if not node.exists:
            flags.append("missing")
        if not node.reachable and not node.is_logic:
            flags.append("unreachable")
        print(f"  {node.name:30} {node.scheme:20} {', '.join(flags)}")
    print("edges:")
    for edge in graph.edges:
        print(f"  {edge.source} --{edge.field}--> {edge.target}{' [MISSING]' if edge.missing else ''}")
    return 0


def cmd_lua(args: argparse.Namespace) -> int:
    gamedata = _require_gamedata(args)
    registry = load_registry(gamedata)
    if args.file:
        result = check_file(Path(args.file), registry, args.scheme)
    elif args.text is not None:
        result = check_lua(args.text, registry, args.scheme)
    else:
        print("! --file or --text is required", file=__import__("sys").stderr)
        return 2
    if args.json:
        import json

        print(json.dumps(result.__dict__, ensure_ascii=False, indent=2, default=str))
    else:
        print(format_result(result))
    return 0 if result.syntax_ok and not result.errors else 1


def cmd_simulate(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"! file not found: {path}", file=__import__("sys").stderr)
        return 2
    infos = {x.strip() for x in args.infos.split(",") if x.strip()} if args.infos else set()
    zones = {x.strip() for x in args.zones.split(",") if x.strip()} if args.zones else set()
    result = simulate_file(
        path,
        infos=infos,
        dist=args.dist,
        see_actor=not args.no_see,
        steps=args.steps,
        dt=args.dt,
        seed=args.seed,
        zones=zones,
        inside=args.inside,
        gamedata=Path(args.gamedata),
    )
    if args.json:
        import json

        payload = {
            "initial": result.initial_section,
            "final": {
                "section": result.state.section,
                "infos": sorted(result.state.infos),
                "signals": sorted(result.state.signals),
                "dist": result.state.dist,
            },
            "events": [e.__dict__ for e in result.events],
            "warnings": result.warnings,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        print(format_trace(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="xr_logic_lab", description="XR Logic static analysis and editor")
    parser.add_argument("--gamedata", help="path to OLR gamedata; omit to choose it in the web UI")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="validate one LTX file or the whole config/scripts corpus")
    validate.add_argument("--file", help="single .ltx file; omit to scan config/scripts")
    validate.add_argument("--paths-json", help="optional JSON list of known patrol path names")
    validate.add_argument("--no-paths", action="store_true", help="disable all.spawn patrol-path checks")
    validate.add_argument("--no-resources", action="store_true", help="disable sound/animation/dialog checks")
    validate.add_argument("--json", action="store_true", help="JSON output")
    validate.set_defaults(func=cmd_validate)

    registry = sub.add_parser("registry", help="print the scheme registry")
    registry.set_defaults(func=cmd_registry)

    summary = sub.add_parser("summary", help="count diagnostics by rule/severity/file")
    summary.add_argument("--file", help="single .ltx file; omit to scan config/scripts")
    summary.add_argument("--paths-json", help="optional JSON list of known patrol path names")
    summary.add_argument("--no-paths", action="store_true", help="disable all.spawn patrol-path checks")
    summary.add_argument("--no-resources", action="store_true", help="disable sound/animation/dialog checks")
    summary.set_defaults(func=cmd_summary)

    spawn = sub.add_parser("spawn", help="validate [logic] custom data from all.spawn")
    spawn.add_argument("--name", help="show one spawn object")
    spawn.add_argument("--list", action="store_true", help="list objects instead of validating")
    spawn.add_argument("--no-paths", action="store_true", help="disable all.spawn patrol-path checks")
    spawn.add_argument("--no-resources", action="store_true", help="disable sound/animation/dialog checks")
    spawn.add_argument("--limit", type=int, default=40, help="maximum findings/objects to print")
    spawn.add_argument("--json", action="store_true")
    spawn.set_defaults(func=cmd_spawn)

    gulag = sub.add_parser("gulag", help="list/validate static gulag_*.ltx jobs")
    gulag.add_argument("--list", action="store_true", help="list jobs and sources")
    gulag.add_argument("--job", help="validate one job root, e.g. logic@esc_blockpost_patrol1")
    gulag.add_argument("--include-templates", action="store_true", help="also validate unreferenced/test templates")
    gulag.add_argument("--paths-json", help="optional JSON list of known patrol path names")
    gulag.add_argument("--no-paths", action="store_true", help="disable all.spawn path checks")
    gulag.add_argument("--no-resources", action="store_true", help="disable resource checks")
    gulag.add_argument("--limit", type=int, default=40)
    gulag.add_argument("--json", action="store_true")
    gulag.set_defaults(func=cmd_gulag)

    simulate = sub.add_parser("simulate", help="simulate section transitions")
    simulate.add_argument("--file", required=True, help=".ltx file")
    simulate.add_argument("--infos", default="", help="comma-separated infoportions")
    simulate.add_argument("--zones", default="", help="comma-separated zone names the actor is in")
    simulate.add_argument("--dist", type=float, default=10.0, help="distance to actor")
    simulate.add_argument("--no-see", action="store_true", help="actor is not visible")
    simulate.add_argument("--inside", action="store_true", help="actor is inside the NPC/restrictor")
    simulate.add_argument("--steps", type=int, default=5)
    simulate.add_argument("--dt", type=int, default=1, help="seconds per step")
    simulate.add_argument("--seed", type=int, default=1)
    simulate.add_argument("--json", action="store_true")
    simulate.set_defaults(func=cmd_simulate)

    lua = sub.add_parser("lua", help="check a Lua scheme module (auxiliary)")
    lua.add_argument("--file", help=".script file")
    lua.add_argument("--text", help="Lua source")
    lua.add_argument("--scheme", help="scheme name to compare required fields")
    lua.add_argument("--json", action="store_true")
    lua.set_defaults(func=cmd_lua)

    graph = sub.add_parser("graph", help="build the LTX state graph")
    graph.add_argument("--file", required=True, help=".ltx file")
    graph.add_argument("--json", action="store_true")
    graph.set_defaults(func=cmd_graph)

    examples = sub.add_parser("examples", help="find real LTX files using a scheme")
    examples.add_argument("scheme", help="scheme name, e.g. walker")
    examples.add_argument("--limit", type=int, default=30)
    examples.add_argument("--json", action="store_true")
    examples.set_defaults(func=cmd_examples)

    diff = sub.add_parser("diff", help="unified diff of two LTX files")
    diff.add_argument("--a", required=True)
    diff.add_argument("--b", required=True)
    diff.add_argument("--context", type=int, default=3)
    diff.set_defaults(func=cmd_diff)

    serve = sub.add_parser("serve", help="start the local web UI")
    serve.add_argument("--gamedata", help="optional gamedata path; omit to choose it in the UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
