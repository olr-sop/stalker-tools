"""Safe in-place editing of X-Ray .ltx files (CP1251 preserved, backups, diff)."""
from __future__ import annotations

import difflib
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .xray_ini import read_text_file


@dataclass
class Override:
    file: str          # path relative to config root
    section: str
    key: str
    value: str


_SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]")


def _split_comment(line: str) -> tuple[str, str]:
    semi = line.find(";")
    slash = line.find("//")
    cut = -1
    if semi >= 0:
        cut = semi
    if slash >= 0 and (cut < 0 or slash < cut):
        cut = slash
    if cut < 0:
        return line, ""
    return line[:cut], line[cut:]


def _find_section(lines: list[str], section: str) -> tuple[int, int] | None:
    section = section.lower()
    start = None
    for idx, line in enumerate(lines):
        m = _SECTION_RE.match(line)
        if not m:
            continue
        if start is not None:
            return start, idx
        if m.group(1).strip().lower() == section:
            start = idx
    if start is not None:
        return start, len(lines)
    return None


def _replace_key_in_lines(
    lines: list[str],
    section: str,
    key: str,
    value: str,
    newline: str,
) -> list[str]:
    result = list(lines)
    block = _find_section(result, section)
    if block is None:
        # append a new section
        if result and not result[-1].endswith(("\n", "\r")):
            result[-1] += newline
        result.append(f"[{section}]{newline}")
        result.append(f"{key} = {value}{newline}")
        return result

    start, end = block
    key_re = re.compile(r"^\s*" + re.escape(key) + r"\s*=", re.IGNORECASE)
    found = None
    for idx in range(start + 1, end):
        if key_re.match(result[idx]):
            found = idx
            break

    if found is not None:
        original = result[found]
        body, comment = _split_comment(original)
        m = re.match(r"^(\s*" + re.escape(key) + r"\s*=\s*)(.*?)(\s*)$", body, re.IGNORECASE)
        if m:
            prefix = m.group(1)
            tail = m.group(3)
            if comment:
                result[found] = f"{prefix}{value}{tail}{comment}"
            else:
                result[found] = f"{prefix}{value}{tail}"
            if not result[found].endswith(("\n", "\r")):
                result[found] += newline
        return result

    # insert after the last non-empty line of the section
    insert_at = end
    for idx in range(end - 1, start, -1):
        if result[idx].strip():
            insert_at = idx + 1
            break
    if insert_at > 0 and not result[insert_at - 1].endswith(("\n", "\r")):
        result[insert_at - 1] += newline
    result.insert(insert_at, f"{key} = {value}{newline}")
    return result


def _newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def compute_files(
    config_dir: str | Path,
    overrides: list[Override],
) -> dict[str, tuple[list[str], list[str], str]]:
    """Return {relative_path: (original_lines, new_lines, encoding)}."""
    config_dir = Path(config_dir)
    by_file: dict[str, list[Override]] = {}
    for ov in overrides:
        by_file.setdefault(ov.file, []).append(ov)

    result: dict[str, tuple[list[str], list[str], str]] = {}
    for rel, items in by_file.items():
        path = config_dir / rel
        if not path.exists():
            continue
        text, encoding = read_text_file(path)
        newline = _newline_of(text)
        original = text.splitlines(keepends=True)
        if original and not original[-1].endswith(("\n", "\r")):
            original[-1] += newline
        updated = list(original)
        for ov in items:
            updated = _replace_key_in_lines(updated, ov.section, ov.key, ov.value, newline)
        result[rel] = (original, updated, encoding)
    return result


def build_diff(
    config_dir: str | Path,
    overrides: list[Override],
) -> str:
    files = compute_files(config_dir, overrides)
    chunks: list[str] = []
    for rel in sorted(files):
        original, updated, _encoding = files[rel]
        if original == updated:
            continue
        chunks.extend(
            difflib.unified_diff(
                [line.rstrip("\r\n") for line in original],
                [line.rstrip("\r\n") for line in updated],
                fromfile=f"a/{rel}",
                tofile=f"b/{rel}",
                lineterm="",
            )
        )
    return "\n".join(chunks)


def save_overrides(
    config_dir: str | Path,
    overrides: list[Override],
    backup: bool = True,
    backup_root: str | Path | None = None,
) -> list[Path]:
    config_dir = Path(config_dir)
    files = compute_files(config_dir, overrides)
    written: list[Path] = []
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    if backup_root is None:
        from . import paths
        backup_root = paths.TOOL_DIR / "backups"
    backup_root = Path(backup_root) / stamp
    for rel, (original, updated, encoding) in files.items():
        if original == updated:
            continue
        path = config_dir / rel
        if backup:
            backup_path = backup_root / rel
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup_path)
        text = "".join(updated)
        path.write_bytes(text.encode(encoding, errors="replace"))
        written.append(path)
    return written


def export_patch(
    config_dir: str | Path,
    dest_dir: str | Path,
    overrides: list[Override],
) -> list[Path]:
    config_dir = Path(config_dir)
    dest_dir = Path(dest_dir)
    files = compute_files(config_dir, overrides)
    written: list[Path] = []
    for rel, (original, updated, encoding) in files.items():
        if original == updated:
            continue
        dst = dest_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes("".join(updated).encode(encoding, errors="replace"))
        written.append(dst)
    return written
