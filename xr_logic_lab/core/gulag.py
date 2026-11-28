"""GULAG LTX support: jobs are not ordinary config/scripts state machines.

Static ``config/misc/gulag_*.ltx`` files contain ``[logic@job]`` roots.  The
game passes such a root to ``xr_logic.configure_schemes`` as the logic
section.  This module reconstructs one synthetic ``[logic]`` per job so the
existing validator/graph can be reused.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .condlist import parse_condlist
from .ltx import LtxFile, Section, decode_bytes, parse_file
from .registry import Registry, load_registry
from .resources import ResourceIndex
from .validator import (
    ALL_SWITCH_FIELDS,
    SCHEME_COND_FIELDS,
    Diagnostic,
    base_and_index,
    parse_transition,
    scheme_of,
    validate_model,
)

INCLUDE_RE = re.compile(r'^\s*#include\s+"?([^"\s]+)"?', re.IGNORECASE | re.MULTILINE)
SECTION_REF_RE = re.compile(r'section\s*=\s*"([^"]+)"')

@dataclass
class GulagJob:
    root: str
    source: str
    source_path: Path
    line: int
    active: str
    scheme: str
    referenced: bool
    test: bool
    template: bool = False

    @property
    def label(self) -> str:
        return f"{self.source}#{self.root}"


@dataclass
class GulagCorpus:
    jobs: list[GulagJob] = field(default_factory=list)
    sections: dict[str, Section] = field(default_factory=dict)
    section_sources: dict[str, tuple[str, Path]] = field(default_factory=dict)
    source_files: list[Path] = field(default_factory=list)

    def job(self, root: str) -> GulagJob | None:
        wanted = root.strip().lower()
        for job in self.jobs:
            if job.root.lower() == wanted:
                return job
        return None

    def job_for_source(self, source: str) -> list[GulagJob]:
        wanted = source.replace("\\", "/").lower()
        return [j for j in self.jobs if j.source.replace("\\", "/").lower() == wanted]


def _included_files(path: Path) -> list[Path]:
    try:
        text = path.read_bytes().decode("cp1251", "replace")
    except OSError:
        return []
    result = []
    for rel in INCLUDE_RE.findall(text):
        target = (path.parent / rel.replace("\\", "/")).resolve()
        if target.is_file():
            result.append(target)
    return result


def _strip_config_prefix(path: Path, gamedata: Path) -> str:
    try:
        return path.relative_to(gamedata).as_posix()
    except ValueError:
        return str(path)


def _referenced_roots(gamedata: Path) -> set[str]:
    refs: set[str] = set()
    scripts = gamedata / "scripts"
    for path in sorted(scripts.glob("gulag_*.script")):
        try:
            text = path.read_bytes().decode("cp1251", "replace")
        except OSError:
            continue
        refs.update(x.strip().lower() for x in SECTION_REF_RE.findall(text))
    return refs


def load_gulag_corpus(gamedata: Path) -> GulagCorpus:
    """Parse static gulag files without duplicate includes."""
    misc = gamedata / "config" / "misc"
    corpus = GulagCorpus()
    if not misc.is_dir():
        return corpus
    tasks_path = misc / "gulag_tasks.ltx"
    files: list[Path] = []
    if tasks_path.is_file():
        files.extend(_included_files(tasks_path))
    files.extend(sorted(p for p in misc.glob("gulag_*.ltx") if p.name.lower() != "gulag_tasks.ltx"))
    if tasks_path.is_file():
        files.append(tasks_path)
    seen_files: set[Path] = set()
    for path in files:
        path = path.resolve()
        if path in seen_files or not path.is_file():
            continue
        seen_files.add(path)
        corpus.source_files.append(path)
        try:
            ltx = parse_file(path, follow_includes=False)
        except OSError:
            continue
        source = _strip_config_prefix(path, gamedata)
        for section in ltx.sections:
            corpus.sections[section.name_lower] = section
            corpus.section_sources[section.name_lower] = (source, path)

    refs = _referenced_roots(gamedata)
    for key, section in corpus.sections.items():
        if scheme_of(section.name) != "logic":
            continue
        active = section.value("active", "") or ""
        clauses = parse_condlist(active)
        target = clauses[-1].target if clauses else active.split("|")[-1].strip()
        target = target.strip()
        source, path = corpus.section_sources.get(key, ("", gamedata))
        corpus.jobs.append(GulagJob(
            root=section.name,
            source=source,
            source_path=path,
            line=section.line,
            active=target,
            scheme=scheme_of(target) if target else "",
            referenced=section.name.lower() in refs,
            test=source.endswith("gulag_tasks.ltx") or "test" in section.name.lower(),
        ))
    # Mark unreferenced jobs as templates; they are still listed but not
    # treated as real jobs by default.
    for job in corpus.jobs:
        job.template = not job.referenced
    corpus.jobs.sort(key=lambda j: (j.source.lower(), j.line, j.root.lower()))
    return corpus


def job_section_names(corpus: GulagCorpus, job: GulagJob) -> set[str]:
    root = corpus.sections.get(job.root.lower())
    if root is None:
        return set()
    wanted: set[str] = {root.name.lower()}
    queue: list[Section] = [root]
    active = root.value("active")
    if active:
        for clause in parse_condlist(active):
            target = clause.target.strip()
            if target and target.lower() not in ("nil", "never"):
                target_section = corpus.sections.get(target.lower())
                if target_section is not None:
                    wanted.add(target_section.name_lower)
                    queue.append(target_section)
    generic = {"meet", "danger", "combat_ignore", "on_hit", "on_death", "actor_dialogs", "wounded", "abuse"}
    seen: set[str] = set()
    while queue:
        section = queue.pop()
        if section.name_lower in seen:
            continue
        seen.add(section.name_lower)
        # Direct generic helper references.
        for field in generic:
            value = section.value(field)
            if not value:
                continue
            value = value.split("|", 1)[0].strip()
            if not value or value.lower() in ("nil", "never", "no_meet") or any(ch in value for ch in "{}%="):
                continue
            target = corpus.sections.get(value.lower())
            if target is not None:
                wanted.add(target.name_lower)
                queue.append(target)
        # Condlist transitions.
        for entry in section.entries:
            base, _ = base_and_index(entry.key_lower)
            if base not in ALL_SWITCH_FIELDS and base not in SCHEME_COND_FIELDS:
                continue
            for clause in parse_transition(entry.value, base):
                target = clause.target.strip()
                if not target or target.lower() in ("nil", "never"):
                    continue
                target_section = corpus.sections.get(target.lower())
                if target_section is not None:
                    wanted.add(target_section.name_lower)
                    queue.append(target_section)
    return wanted


def job_text(corpus: GulagCorpus, job: GulagJob) -> str:
    """Return the job as LTX text while preserving source line numbers.

    The job root is renamed to ``[logic]``; sections that do not belong to the
    job are commented out line-by-line so diagnostics keep their original
    source line numbers.
    """
    try:
        text, _encoding = decode_bytes(job.source_path.read_bytes())
    except OSError:
        return ""
    wanted = job_section_names(corpus, job)
    result: list[str] = []
    current_keep = False
    in_section = False
    for line in text.splitlines():
        header = re.match(r"^(\s*)\[([^\]]+)\](.*)$", line)
        if header:
            in_section = True
            name = header.group(2).strip()
            current_keep = name.lower() == job.root.lower() or name.lower() in wanted
            if name.lower() == job.root.lower():
                result.append(f"{header.group(1)}[logic]{header.group(3)}")
            elif current_keep:
                result.append(line)
            else:
                result.append(";" + line)
            continue
        if not in_section:
            result.append(line if line.lstrip().startswith(";") or not line.strip() else ";" + line)
        elif current_keep:
            result.append(line)
        else:
            result.append(";" + line if line.strip() else line)
    return "\n".join(result)


def synthetic_logic(corpus: GulagCorpus, job: GulagJob) -> LtxFile:
    """Build a one-root LTX view with only this job's reachable sections."""
    root = corpus.sections.get(job.root.lower())
    if root is None:
        raise KeyError(job.root)
    wanted = job_section_names(corpus, job)
    sections: list[Section] = [Section("logic", root.line, list(root.parents), list(root.entries))]
    for key, section in corpus.sections.items():
        if key in wanted and key != job.root.lower():
            sections.append(section)
    return LtxFile(path=job.source_path, sections=sections, text="")


def validate_gulag_job(
    job: GulagJob,
    corpus: GulagCorpus,
    registry: Registry,
    conditions: set[str],
    effects: set[str],
    *,
    known_paths: set[str] | None = None,
    resources: ResourceIndex | None = None,
) -> list[Diagnostic]:
    ltx = synthetic_logic(corpus, job)
    diags = validate_model(
        ltx, registry, conditions, effects,
        file_label=job.label,
        known_paths=known_paths,
        resources=resources,
        gulag_paths=True,
        check_reachability=False,
    )
    # Deduplicate diagnostics from shared helper/state sections.
    unique: dict[tuple, Diagnostic] = {}
    for diag in diags:
        key = (diag.rule, diag.severity, diag.line, diag.section, diag.field, diag.message)
        unique.setdefault(key, diag)
    return list(unique.values())


def validate_gulag_corpus(
    gamedata: Path,
    *,
    include_templates: bool = False,
    registry: Registry | None = None,
    conditions: set[str] | None = None,
    effects: set[str] | None = None,
    known_paths: set[str] | None = None,
    resources: ResourceIndex | None = None,
) -> tuple[GulagCorpus, list[Diagnostic]]:
    from .registry import load_condlist_functions

    corpus = load_gulag_corpus(gamedata)
    registry = registry or load_registry(gamedata)
    if conditions is None or effects is None:
        conditions, effects = load_condlist_functions(gamedata)
    diags: list[Diagnostic] = []
    for job in corpus.jobs:
        if job.template and not include_templates:
            continue
        if job.test and not include_templates:
            continue
        diags.extend(validate_gulag_job(
            job, corpus, registry, conditions, effects,
            known_paths=known_paths, resources=resources,
        ))
    # Deduplicate the same source line/rule across jobs.
    unique: dict[tuple, Diagnostic] = {}
    for diag in diags:
        key = (diag.rule, diag.severity, diag.file, diag.line, diag.section, diag.field, diag.message)
        unique.setdefault(key, diag)
    return corpus, list(unique.values())


def job_summary(corpus: GulagCorpus) -> list[dict]:
    return [
        {
            "root": j.root,
            "source": j.source,
            "line": j.line,
            "active": j.active,
            "scheme": j.scheme,
            "referenced": j.referenced,
            "test": j.test,
            "template": j.template,
        }
        for j in corpus.jobs
    ]
