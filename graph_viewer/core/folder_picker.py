"""Native folder selection dialog for the local viewer.

The browser cannot expose absolute filesystem paths, so the HTTP server asks
a short-lived Python subprocess to show the platform folder picker.  Running
Tk in a separate process keeps the request thread and the Tk main loop apart.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_TK_SCRIPT = r"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception as exc:  # noqa: BLE001
    print(json.dumps({"error": "tkinter недоступен: %s" % exc}, ensure_ascii=True))
    raise SystemExit(0)

root = tk.Tk()
root.withdraw()
try:
    root.attributes("-topmost", True)
    root.update()
except Exception:  # noqa: BLE001
    pass

title = sys.argv[1] if len(sys.argv) > 1 else "Выберите папку"
initial = sys.argv[2] if len(sys.argv) > 2 else ""
try:
    selected = filedialog.askdirectory(
        parent=root,
        title=title,
        initialdir=initial,
        mustexist=True,
    )
except Exception as exc:  # noqa: BLE001
    print(json.dumps({"error": str(exc)}, ensure_ascii=True))
    selected = None
finally:
    try:
        root.destroy()
    except Exception:  # noqa: BLE001
        pass

print(json.dumps({"path": selected or None}, ensure_ascii=True))
"""


class FolderPickerError(RuntimeError):
    """Raised when the native folder picker cannot be shown."""


def pick_folder(initial: str | Path | None = None,
                title: str = "Выберите папку",
                timeout: float = 600.0) -> str | None:
    """Show a native folder picker and return the selected path.

    Returns ``None`` when the dialog was cancelled.  Raises
    :class:`FolderPickerError` when Tk is unavailable or the dialog failed.
    """
    initial_text = ""
    if initial:
        candidate = Path(initial).expanduser()
        if candidate.is_dir():
            initial_text = str(candidate)

    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        completed = subprocess.run(
            [sys.executable, "-c", _TK_SCRIPT, title, initial_text],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=creationflags,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FolderPickerError(
            f"не удалось открыть диалог выбора папки: {exc}") from exc

    payload = None
    for line in reversed(completed.stdout.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            candidate = json.loads(line)
        except ValueError:
            continue
        if isinstance(candidate, dict):
            payload = candidate
            break

    if not isinstance(payload, dict):
        detail = (completed.stderr.strip() or completed.stdout.strip()
                  or "диалог не вернул результат")
        raise FolderPickerError(f"диалог выбора папки недоступен: {detail}")
    if payload.get("error"):
        raise FolderPickerError(str(payload["error"]))

    selected = payload.get("path")
    return str(selected) if selected else None
