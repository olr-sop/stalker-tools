"""Local HTTP server for the XR Logic Lab UI.

Read-only: the server never writes to gamedata. It loads the registry once and
validates/simulates text sent by the browser.
"""

from __future__ import annotations

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import markdown

from .core.condlist import Clause
from .core.corpus import find_examples, scheme_of
from .core.descriptions import FIELD_TYPE_HINTS, field_hint, get_scheme_info, stype_label
from .core.editor_model import EditError, add_section, add_transition, delete_section, diff, rename_section, set_field
from .core.graph import build_graph
from .core.gulag import job_summary, load_gulag_corpus
from .core.ltx import decode_bytes, parse_text
from .core.lua_check import check_lua
from .core.messages_ru import localize_diagnostic
from .core.rulebook import XL_RULES
from .core.paths import load_spawn_paths
from .core.registry import load_condlist_functions, load_registry
from .core.resolve import resolve_logic_file
from .core.resources import build_resource_index
from .core.simulator import SimState, Simulator
from .core.spawn_data import find_spawn_logic, load_spawn_logic
from .core.symbols import build_symbol_index
from .core.validator import Diagnostic, validate_file, validate_model, validate_text

UI_DIR = Path(__file__).parent / "ui"
DOCS_DIR = Path(__file__).resolve().parents[1] / "docs" / "xr_logic"
ASSETS_DIR = DOCS_DIR.parent / "assets"


def _render_markdown(text: str) -> str:
    md = markdown.Markdown(
        extensions=["fenced_code", "codehilite", "tables", "toc"],
        extension_configs={"codehilite": {"css_class": "codehilite", "guess_lang": False}},
    )
    return md.convert(text)


def _manual_section(scheme: str) -> str | None:
    path = DOCS_DIR / "15_scheme_reference.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(rf"^## `{re.escape(scheme)}`\s*$", re.MULTILINE)
    match = pattern.search(text)
    if not match:
        return None
    rest = text[match.end():]
    next_section = re.search(r"^## `", rest, re.MULTILINE)
    end = next_section.start() if next_section else len(rest)
    section = rest[:end]
    limit = section.find("\n## Ограничения")
    if limit != -1:
        section = section[:limit]
    # The generated reference repeats type/file/fields that the manual table
    # already shows. Keep only genuinely additional prose.
    kept = []
    skip_example_block = False
    for line in section.splitlines():
        stripped = line.strip()
        if skip_example_block:
            if not stripped or line.startswith(("  ", "\t")):
                continue
            skip_example_block = False
        if not stripped:
            continue
        if re.match(r"^- \*\*Примеры:", stripped):
            skip_example_block = True
            continue
        if re.match(r"^- \*\*(Тип|Файл|set_scheme|Порядок|Использование|Обязательные поля|Опциональные поля|События/фазы):", stripped):
            continue
        if stripped.startswith("## "):
            continue
        kept.append(line)
    result = "\n".join(kept).strip()
    return result or None


def _clause_json(clause: Clause | None) -> dict | None:
    if clause is None:
        return None
    return {
        "index": clause.index,
        "raw": clause.raw,
        "target": clause.target,
        "checks": [c.describe() for c in clause.checks],
        "sets": [s.describe() for s in clause.sets],
        "errors": clause.errors,
    }


def _event_json(event) -> dict:
    return {
        "time": event.time,
        "section": event.section,
        "field": event.field,
        "outcome": event.outcome,
        "detail": event.detail,
        "target": event.target,
        "effects": event.effects,
        "clause": _clause_json(event.clause),
    }


def _tree(path: Path, root: Path) -> dict:
    node = {"name": path.name if path != root else "config/scripts", "type": "dir", "children": []}
    try:
        entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError:
        return node
    for entry in entries:
        if entry.is_dir():
            child = _tree(entry, root)
            if child["children"]:
                node["children"].append(child)
        elif entry.suffix.lower() == ".ltx":
            node["children"].append({
                "name": entry.name,
                "path": entry.relative_to(root).as_posix(),
                "type": "file",
            })
    return node


def _spawn_payload(gamedata: Path) -> list[dict]:
    return [
        {
            "name": item.name,
            "section": item.section,
            "states": item.inline_states,
            "story_id": item.story_id,
            "path": item.label,
        }
        for item in load_spawn_logic(gamedata)
    ]


def _configure_server(httpd, gamedata: str | Path) -> dict:
    root = Path(gamedata).expanduser().resolve()
    if not (root / "config").is_dir():
        raise ValueError(f"gamedata not found: {root}")
    registry = load_registry(root)
    conditions, effects = load_condlist_functions(root)
    httpd.gamedata = root
    httpd.registry = registry
    httpd.conditions = conditions
    httpd.effects = effects
    print("loading all.spawn paths…")
    httpd.known_paths = load_spawn_paths(root)
    print(f"paths: {len(httpd.known_paths)}")
    print("indexing sounds/anims/dialogs…")
    httpd.resources = build_resource_index(root)
    print("indexing functions/infoportions…")
    httpd.symbols = build_symbol_index(root)
    httpd.spawn_objects = None
    httpd.gulag_corpus = None
    httpd.corpus_cache = None
    return {
        "gamedata": str(root),
        "schemes": len(registry.schemes),
        "paths": len(httpd.known_paths),
        "sounds": len(httpd.resources.sounds),
        "animations": len(httpd.resources.animations),
        "dialogs": len(httpd.resources.dialogs),
        "functions": len(httpd.symbols.functions),
        "infoportions": len(httpd.symbols.infoportions),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "XRLogicLab/0.1"

    def log_message(self, fmt: str, *args) -> None:  # noqa: N802
        # Keep the console usable; comment out to debug requests.
        return

    # ------------------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict | list) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > 4_000_000:
            return None
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    # ------------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._serve_file(UI_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path.startswith("/ui/"):
            target = (UI_DIR / path[4:]).resolve()
            if UI_DIR.resolve() not in target.parents and target != UI_DIR.resolve():
                self._error(HTTPStatus.FORBIDDEN, "forbidden")
                return
            ctype = {
                ".js": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".html": "text/html; charset=utf-8",
            }.get(target.suffix, "application/octet-stream")
            self._serve_file(target, ctype)
            return
        for prefix in ("/assets/", "/docs/assets/"):
            if not path.startswith(prefix):
                continue
            target = (ASSETS_DIR / unquote(path[len(prefix):])).resolve()
            if ASSETS_DIR.resolve() not in target.parents:
                self._error(HTTPStatus.FORBIDDEN, "forbidden")
                return
            self._serve_file(target, mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            return
        if path == "/api/health":
            configured = getattr(self.server, "gamedata", None) is not None
            self._json(200, {
                "ok": True,
                "configured": configured,
                "gamedata": str(self.server.gamedata) if configured else "",
            })
            return
        if path == "/api/gamedata":
            configured = getattr(self.server, "gamedata", None) is not None
            self._json(200, {
                "configured": configured,
                "gamedata": str(self.server.gamedata) if configured else "",
            })
            return
        if getattr(self.server, "gamedata", None) is None:
            self._error(HTTPStatus.CONFLICT, "gamedata not configured")
            return
        if path == "/api/registry":
            registry = self.server.registry
            self._json(200, {
                "count": len(registry.order),
                "schemes": [
                    {
                        "scheme": name,
                        "file": registry.schemes[name].file,
                        "stype": registry.schemes[name].stype,
                        "stype_label": stype_label(registry.schemes[name].stype),
                        "required": sorted(registry.schemes[name].required_fields),
                        "optional": sorted(registry.schemes[name].optional_fields),
                        "methods": sorted(registry.schemes[name].methods),
                    }
                    for name in registry.order
                ],
            })
            return
        if path == "/api/files":
            root = (self.server.gamedata / "config" / "scripts").resolve()
            files = sorted(
                p.relative_to(root).as_posix()
                for p in root.rglob("*.ltx")
            )
            self._json(200, {"files": files})
            return
        if path == "/api/tree":
            root = (self.server.gamedata / "config" / "scripts").resolve()
            self._json(200, _tree(root, root))
            return
        if path == "/api/paths":
            self._json(200, {
                "count": len(self.server.known_paths),
                "source": "all.spawn chunk 3",
            })
            return
        if path == "/api/knowledge":
            self._json(200, {
                "functions": sorted(self.server.symbols.functions),
                "infoportions": sorted(self.server.symbols.infoportions),
            })
            return
        if path == "/api/xl_codes":
            self._json(200, {"rules": [r.__dict__ for r in XL_RULES]})
            return
        if path == "/api/symbol":
            query = parse_qs(urlparse(self.path).query)
            name = (query.get("name") or [""])[0].strip()
            if not name:
                self._error(HTTPStatus.BAD_REQUEST, "name is required")
                return
            found = self.server.symbols.find(name)
            self._json(200, {
                "name": name,
                "found": bool(found),
                "matches": [
                    {**item.__dict__, "source": getattr(item, "source", "")[:4000]}
                    for item in found
                ],
            })
            return
        if path == "/api/corpus":
            query = parse_qs(urlparse(self.path).query)
            refresh = (query.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            if self.server.corpus_cache is not None and not refresh:
                self._json(200, self.server.corpus_cache)
                return
            root = (self.server.gamedata / "config" / "scripts").resolve()
            files = sorted(root.rglob("*.ltx"))
            diags: list[Diagnostic] = []
            for file in files:
                try:
                    diags.extend(validate_file(
                        self.server.gamedata, file, self.server.registry,
                        self.server.conditions, self.server.effects,
                        known_paths=self.server.known_paths or None,
                        resources=self.server.resources,
                    ))
                except Exception as exc:  # noqa: BLE001
                    diags.append(Diagnostic(
                        rule="XL000", severity="P2", file=str(file.relative_to(root)),
                        message=f"validator crashed: {exc}",
                    ))
            by_rule: dict[str, int] = {}
            by_sev: dict[str, int] = {}
            by_file: dict[str, int] = {}
            for diag in diags:
                by_rule[diag.rule] = by_rule.get(diag.rule, 0) + 1
                by_sev[diag.severity] = by_sev.get(diag.severity, 0) + 1
                label = diag.file
                prefix = str(root.relative_to(self.server.gamedata)).replace("\\", "/") + "/"
                if label.startswith(prefix):
                    label = label[len(prefix):]
                by_file[label] = by_file.get(label, 0) + 1
            payload = {
                "files": len(files),
                "diagnostics": [localize_diagnostic(d) for d in diags],
                "by_rule": by_rule,
                "by_severity": by_sev,
                "by_file": by_file,
                "paths_checked": len(self.server.known_paths),
            }
            self.server.corpus_cache = payload
            self._json(200, payload)
            return
        if path == "/api/gulag":
            corpus = self.server.gulag_corpus
            if corpus is None:
                corpus = load_gulag_corpus(self.server.gamedata)
                self.server.gulag_corpus = corpus
            query = parse_qs(urlparse(self.path).query)
            needle = (query.get("q") or [""])[0].strip().lower()
            jobs = job_summary(corpus)
            if needle:
                jobs = [j for j in jobs if needle in j["root"].lower() or needle in j["source"].lower() or needle in j["scheme"].lower()]
            self._json(200, {"count": len(jobs), "jobs": jobs})
            return
        if path == "/api/gulag/job":
            query = parse_qs(urlparse(self.path).query)
            name = (query.get("name") or [""])[0]
            corpus = self.server.gulag_corpus
            if corpus is None:
                corpus = load_gulag_corpus(self.server.gamedata)
                self.server.gulag_corpus = corpus
            job = corpus.job(name)
            if job is None:
                self._error(HTTPStatus.NOT_FOUND, "gulag job not found")
                return
            from .core.gulag import job_text
            self._json(200, {
                "path": job.label,
                "root": job.root,
                "source": job.source,
                "line": job.line,
                "active": job.active,
                "scheme": job.scheme,
                "referenced": job.referenced,
                "test": job.test,
                "template": job.template,
                "text": job_text(corpus, job),
            })
            return
        if path == "/api/spawn":
            objects = self.server.spawn_objects
            if objects is None:
                objects = _spawn_payload(self.server.gamedata)
                self.server.spawn_objects = objects
            query = parse_qs(urlparse(self.path).query)
            needle = (query.get("q") or [""])[0].strip().lower()
            if needle:
                objects = [o for o in objects if needle in o["name"].lower() or needle in o["section"].lower()]
            self._json(200, {"count": len(objects), "objects": objects})
            return
        if path == "/api/spawn/object":
            query = parse_qs(urlparse(self.path).query)
            name = (query.get("name") or [""])[0]
            item = find_spawn_logic(self.server.gamedata, name)
            if item is None:
                self._error(HTTPStatus.NOT_FOUND, "spawn object not found")
                return
            cfg = None
            try:
                ltx = parse_text(item.custom)
                _resolved, target = resolve_logic_file(self.server.gamedata, ltx)
                if target is not None and target.is_file():
                    cfg_text, cfg_encoding = decode_bytes(target.read_bytes())
                    try:
                        rel = target.relative_to(self.server.gamedata.resolve()).as_posix()
                    except ValueError:
                        rel = str(target)
                    cfg = {"path": rel, "text": cfg_text, "encoding": cfg_encoding}
            except Exception:  # noqa: BLE001 - cfg is an optional preview
                cfg = None
            self._json(200, {
                "path": item.label,
                "name": item.name,
                "section": item.section,
                "text": item.custom,
                "encoding": "cp1251",
                "cfg": cfg,
            })
            return
        if path.startswith("/api/scheme/"):
            name = path.rsplit("/", 1)[-1]
            spec = self.server.registry.schemes.get(name)
            if spec is None:
                self._error(HTTPStatus.NOT_FOUND, "scheme not found")
                return
            info = get_scheme_info(name, spec)
            examples = find_examples(self.server.gamedata, name, limit=5)
            self._json(200, {**info.__dict__, "required": sorted(spec.required_fields), "optional": sorted(spec.optional_fields), "examples": examples})
            return
        if path.startswith("/api/manual/"):
            name = path.rsplit("/", 1)[-1]
            spec = self.server.registry.schemes.get(name)
            if spec is None:
                self._error(HTTPStatus.NOT_FOUND, "scheme not found")
                return
            info = get_scheme_info(name, spec)
            examples = find_examples(self.server.gamedata, name, limit=5)
            section = _manual_section(name)
            manual_html = _render_markdown(section) if section else ""
            origin_badge = (
                '<span class="origin-badge">OLR custom</span>'
                if info.origin in ("olr", "xrs") else
                '<span class="origin-badge standard">standard</span>'
            )
            intro = (
                f"<h1>{name} {origin_badge}</h1><p>{info.summary}</p>"
                f"<p><b>Тип:</b> {stype_label(info.stype)} <code>{info.stype}</code> &middot; <b>Файл:</b> {info.file}.script</p>"
            )
            if info.origin_note and info.origin != "standard":
                intro += f"<p class=\"manual-note\">{info.origin_note}</p>"
            if info.details:
                intro += "<h2>Подробно</h2>" + _render_markdown(info.details)
            else:
                how = "".join(f"<li>{x}</li>" for x in info.how)
                if how:
                    intro += f"<h2>Как работает</h2><ol>{how}</ol>"
            if info.usage:
                intro += "<h2>Пример</h2>" + _render_markdown("```ini\n" + info.usage + "\n```")
            if info.notes:
                intro += "<h2>Важно</h2><ul>" + "".join(f"<li>{x}</li>" for x in info.notes) + "</ul>"
            fields_rows = []
            for f in spec.required_fields.values():
                fields_rows.append((f.name, f.kind.replace("cfg_get_", ""), "да"))
            for f in spec.optional_fields.values():
                fields_rows.append((f.name, f.kind.replace("cfg_get_", ""), "—"))
            if fields_rows:
                intro += "<h2>Поля</h2>"
                intro += (
                    "<p class=\"manual-note\">Тип — то, как поле читает схема. "
                    "Обязательное поле при отсутствии может привести к abort; "
                    "опциональное имеет значение по умолчанию или может быть пустым.</p>"
                )
                intro += "<table><thead><tr><th>Поле</th><th>Тип</th><th>Обязательное</th><th>Что значит</th></tr></thead><tbody>"
                intro += "".join(
                    f"<tr><td><code>{field_name}</code></td><td>{kind}</td><td>{req}</td>"
                    f"<td>{field_hint(name, field_name)}</td></tr>"
                    for field_name, kind, req in fields_rows
                )
                intro += "</tbody></table>"
                used_types = sorted({kind for _n, kind, _r in fields_rows})
                type_notes = [FIELD_TYPE_HINTS[k] for k in used_types if k in FIELD_TYPE_HINTS]
                if type_notes:
                    intro += "<h3>Что означают типы</h3><ul>" + "".join(f"<li>{x}</li>" for x in type_notes) + "</ul>"
            examples_html = ""
            if examples:
                examples_html = "<h2>Примеры</h2><ul>" + "".join(
                    f'<li><button type="button" class="manual-example" data-example-path="{e["path"]}">{e["path"]}</button>'
                    f' — active = {e["active"]}</li>' for e in examples
                ) + "</ul>"
            html = f'<div class="manual-body">{intro}{manual_html}{examples_html}</div>'
            self._json(200, {
                "scheme": name,
                "html": html,
                "markdown": section or "",
                "required": sorted(spec.required_fields),
                "optional": sorted(spec.optional_fields),
                "methods": sorted(spec.methods),
                "examples": examples,
            })
            return
        if path.startswith("/api/docs/"):
            rel = path[len("/api/docs/"):]
            target = (DOCS_DIR / rel).resolve()
            if DOCS_DIR.resolve() not in target.parents or target.suffix.lower() != ".md" or not target.is_file():
                self._error(HTTPStatus.FORBIDDEN, "docs path must be a .md under docs/xr_logic")
                return
            self._json(200, {"path": rel, "html": _render_markdown(target.read_text(encoding="utf-8"))})
            return
        if path == "/api/examples":
            query = parse_qs(urlparse(self.path).query)
            scheme = (query.get("scheme") or [""])[0].strip()
            if not scheme:
                self._error(HTTPStatus.BAD_REQUEST, "scheme is required")
                return
            self._json(200, {"scheme": scheme, "examples": find_examples(self.server.gamedata, scheme)})
            return
        if path == "/api/file":
            query = parse_qs(urlparse(self.path).query)
            rel = (query.get("path") or [""])[0]
            root = (self.server.gamedata / "config" / "scripts").resolve()
            target = (root / rel).resolve()
            if root not in target.parents or target.suffix.lower() != ".ltx" or not target.is_file():
                self._error(HTTPStatus.FORBIDDEN, "file must be an .ltx under config/scripts")
                return
            text, encoding = decode_bytes(target.read_bytes())
            self._json(200, {
                "path": target.relative_to(root).as_posix(),
                "encoding": encoding,
                "text": text,
            })
            return
        self._error(HTTPStatus.NOT_FOUND, "not found")

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self._error(HTTPStatus.NOT_FOUND, "not found")
            return
        self._send(200, path.read_bytes(), content_type)

    # ------------------------------------------------------------------
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        payload = self._read_json()
        if payload is None:
            self._error(HTTPStatus.BAD_REQUEST, "expected JSON body")
            return
        if path == "/api/gamedata":
            raw = str(payload.get("path", "")).strip()
            if not raw:
                self._error(HTTPStatus.BAD_REQUEST, "path is required")
                return
            try:
                summary = _configure_server(self.server, raw)
            except (OSError, ValueError, FileNotFoundError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, f"cannot load gamedata: {exc}")
                return
            self._json(200, summary)
            return
        if getattr(self.server, "gamedata", None) is None:
            self._error(HTTPStatus.CONFLICT, "gamedata not configured")
            return
        if path == "/api/validate":
            self._handle_validate(payload)
            return
        if path == "/api/load":
            raw = str(payload.get("path", "")).strip()
            target = self._resolve_user_file(raw, must_exist=True)
            if target is None:
                return
            text, encoding = decode_bytes(target.read_bytes())
            self._json(200, {
                "path": str(target),
                "relative": self._relative_to_scripts(target),
                "encoding": encoding,
                "text": text,
            })
            return
        if path == "/api/save":
            raw = str(payload.get("path", "")).strip()
            text = payload.get("text")
            if not isinstance(text, str):
                self._error(HTTPStatus.BAD_REQUEST, "text is required")
                return
            target = self._resolve_user_file(raw, must_exist=False)
            if target is None:
                return
            if target.exists() and not bool(payload.get("overwrite", False)):
                self._error(HTTPStatus.CONFLICT, "file exists; set overwrite=true")
                return
            if bool(payload.get("create", False)):
                target.parent.mkdir(parents=True, exist_ok=True)
            encoding = str(payload.get("encoding") or "cp1251")
            raw_bytes = b""
            if target.is_file():
                try:
                    raw_bytes = target.read_bytes()
                except OSError:
                    raw_bytes = b""
            newline = "\r\n" if b"\r\n" in raw_bytes else "\n"
            normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", newline)
            try:
                data = normalized.encode(encoding)
            except (UnicodeEncodeError, LookupError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, f"cannot encode as {encoding}: {exc}")
                return
            try:
                target.write_bytes(data)
            except OSError as exc:
                self._error(HTTPStatus.BAD_REQUEST, f"cannot write file: {exc}")
                return
            self.server.corpus_cache = None
            self.server.gulag_corpus = None
            self._json(200, {
                "path": str(target),
                "relative": self._relative_to_scripts(target),
                "bytes": len(data),
                "encoding": encoding,
            })
            return
        if path == "/api/analyze":
            self._handle_analyze(payload)
            return
        if path == "/api/edit":
            self._handle_edit(payload)
            return
        if path == "/api/validate_lua":
            self._handle_validate_lua(payload)
            return
        if path == "/api/simulate":
            self._handle_simulate(payload)
            return
        if path == "/api/graph":
            self._handle_graph(payload)
            return
        self._error(HTTPStatus.NOT_FOUND, "not found")

    def _handle_analyze(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        label = payload.get("path") or "<editor>"
        try:
            ltx = parse_text(text)
            resolved, _cfg = resolve_logic_file(self.server.gamedata, ltx)
            analysis_target = None
            if _cfg is not None and _cfg != ltx.path:
                try:
                    analysis_target = _cfg.resolve().relative_to(self.server.gamedata.resolve()).as_posix()
                except ValueError:
                    analysis_target = str(_cfg)
            diags = validate_text(
                self.server.gamedata, text, filename=label, registry=self.server.registry,
                known_paths=self.server.known_paths or None, resources=self.server.resources,
                gulag_paths=bool(payload.get("gulag", False)),
                check_reachability=not bool(payload.get("gulag", False)),
            )
            graph = build_graph(resolved, self.server.registry)
            state = SimState(
                infos={str(x) for x in payload.get("infos", [])},
                zones={str(x) for x in payload.get("zones", [])},
                dist=float(payload.get("dist", 10.0)),
                see_actor=bool(payload.get("see_actor", True)),
                inside=bool(payload.get("inside", False)),
            )
            sim = Simulator(resolved, state, seed=int(payload.get("seed", 1)))
            result = sim.run(int(payload.get("steps", 5)), int(payload.get("dt", 1000)))
            scheme = scheme_of(result.initial_section) if result.initial_section else None
            spec = self.server.registry.schemes.get(scheme) if scheme else None
            info = get_scheme_info(scheme, spec) if scheme else None
            examples = find_examples(self.server.gamedata, scheme, limit=5) if scheme else []
        except Exception as exc:  # noqa: BLE001 - report to the UI
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"analyze failed: {exc}")
            return
        self._json(200, {
            "path": label,
            "analysis_target": analysis_target,
            "paths_checked": len(self.server.known_paths),
            "resources": {
                "sounds": len(self.server.resources.sounds),
                "animations": len(self.server.resources.animations),
                "dialogs": len(self.server.resources.dialogs),
            },
            "scheme": {
                **(info.__dict__ if info else {}),
                "required": sorted(spec.required_fields) if spec else [],
                "optional": sorted(spec.optional_fields) if spec else [],
                "methods": sorted(spec.methods) if spec else [],
                "examples": examples,
            } if scheme else None,
            "diagnostics": [localize_diagnostic(d) for d in diags],
            "graph": graph.to_dict(),
            "trace": {
                "initial": result.initial_section,
                "final": {
                    "section": result.state.section,
                    "infos": sorted(result.state.infos),
                    "signals": sorted(result.state.signals),
                    "dist": result.state.dist,
                },
                "events": [_event_json(e) for e in result.events],
                "warnings": result.warnings,
            },
        })

    def _relative_to_scripts(self, target: Path) -> str | None:
        root = (self.server.gamedata / "config" / "scripts").resolve()
        try:
            return target.resolve().relative_to(root).as_posix()
        except ValueError:
            return None

    def _resolve_user_file(self, raw: str, *, must_exist: bool) -> Path | None:
        if not raw:
            self._error(HTTPStatus.BAD_REQUEST, "path is required")
            return None
        path = Path(raw).expanduser()
        if not path.is_absolute():
            path = self.server.gamedata / "config" / "scripts" / path
        target = path.resolve()
        if target.suffix.lower() != ".ltx":
            self._error(HTTPStatus.BAD_REQUEST, "only .ltx files are supported")
            return None
        if must_exist and not target.is_file():
            self._error(HTTPStatus.NOT_FOUND, f"file not found: {target}")
            return None
        return target

    def _handle_edit(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        op = payload.get("op")
        try:
            if op == "add_section":
                new_text = add_section(text, str(payload.get("name", "")), str(payload.get("body", "")))
            elif op == "delete_section":
                new_text = delete_section(text, str(payload.get("name", "")))
            elif op == "rename_section":
                new_text = rename_section(text, str(payload.get("name", "")), str(payload.get("new_name", "")))
            elif op == "add_transition":
                new_text = add_transition(
                    text,
                    str(payload.get("source", "")),
                    str(payload.get("field", "on_info")),
                    str(payload.get("target", "")),
                    prefix=str(payload.get("prefix", "")),
                    condition=str(payload.get("condition", "")),
                )
            elif op == "set_field":
                new_text = set_field(text, str(payload.get("section", "")), str(payload.get("key", "")), str(payload.get("value", "")))
            else:
                self._error(HTTPStatus.BAD_REQUEST, f"unsupported edit op '{op}'")
                return
        except EditError as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self._json(200, {
            "text": new_text,
            "changed": new_text != text,
            "diff": diff(text, new_text),
        })

    def _handle_validate(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        try:
            diags = validate_text(self.server.gamedata, text, filename=payload.get("filename") or "<editor>", registry=self.server.registry, known_paths=self.server.known_paths or None, resources=self.server.resources)
        except Exception as exc:  # noqa: BLE001 - report to the UI
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"validator failed: {exc}")
            return
        self._json(200, {"diagnostics": [localize_diagnostic(d) for d in diags]})

    def _handle_validate_lua(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        try:
            result = check_lua(text, self.server.registry, payload.get("scheme"))
        except Exception as exc:  # noqa: BLE001 - report to the UI
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"Lua check failed: {exc}")
            return
        self._json(200, result.__dict__)

    def _handle_graph(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        try:
            ltx = parse_text(text)
            ltx, _cfg = resolve_logic_file(self.server.gamedata, ltx)
            graph = build_graph(ltx, self.server.registry)
        except Exception as exc:  # noqa: BLE001 - report to the UI
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"graph failed: {exc}")
            return
        self._json(200, graph.to_dict())

    def _handle_simulate(self, payload: dict) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._error(HTTPStatus.BAD_REQUEST, "text is required")
            return
        infos = {str(x) for x in payload.get("infos", [])}
        zones = {str(x) for x in payload.get("zones", [])}
        state = SimState(
            infos=infos,
            zones=zones,
            dist=float(payload.get("dist", 10.0)),
            see_actor=bool(payload.get("see_actor", True)),
            inside=bool(payload.get("inside", False)),
        )
        try:
            ltx = parse_text(text)
            ltx, _cfg = resolve_logic_file(self.server.gamedata, ltx)
            sim = Simulator(ltx, state, seed=int(payload.get("seed", 1)))
            result = sim.run(int(payload.get("steps", 5)), int(payload.get("dt", 1)))
        except Exception as exc:  # noqa: BLE001 - report to the UI
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"simulation failed: {exc}")
            return
        self._json(200, {
            "initial": result.initial_section,
            "final": {
                "section": result.state.section,
                "infos": sorted(result.state.infos),
                "signals": sorted(result.state.signals),
                "dist": result.state.dist,
            },
            "events": [_event_json(e) for e in result.events],
            "warnings": result.warnings,
        })


def serve(gamedata: Path | None, host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.gamedata = None
    httpd.registry = None
    httpd.conditions = set()
    httpd.effects = set()
    httpd.known_paths = set()
    httpd.resources = None
    httpd.symbols = None
    httpd.spawn_objects = None
    httpd.gulag_corpus = None
    httpd.corpus_cache = None
    if gamedata is not None:
        try:
            summary = _configure_server(httpd, gamedata)
            print(f"gamedata: {summary['gamedata']} ({summary['schemes']} schemes)")
        except (OSError, ValueError) as exc:
            print(f"! gamedata not loaded: {exc}")
            print("  open the UI and enter a gamedata path there.")
    print(f"XR Logic Lab: http://{host}:{port}/")
    print("Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
