#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Entry point for the OLR trade editor.

The tool is portable: it asks for the gamedata folder on first run (or reads
it from settings.json), and uses the shared icon atlas in shared/assets/.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

TOOL_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TOOL_DIR.parent
# Make `core`/`ui` (this tool) and `shared` (stalker_tools/shared) importable.
for path in (TOOL_DIR, TOOLS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core import trade_core as core  # noqa: E402
from core.paths import SETTINGS_PATH, TOOL_DIR as PATHS_TOOL_DIR, GamePaths  # noqa: E402
from shared.settings import (  # noqa: E402
    coerce_gamedata,
    load_settings,
    nearest_workspace,
    save_settings,
)


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _from_cli(args, settings: dict, *, gui: bool,
              root=None) -> Optional[Path]:
    candidates = []
    if getattr(args, "gamedata", None):
        candidates.append(args.gamedata)
    if getattr(args, "workspace", None):
        candidates.append(args.workspace)
    if os.environ.get("OLR_GAMEDATA"):
        candidates.append(os.environ["OLR_GAMEDATA"])
    if settings.get("gamedata"):
        candidates.append(settings["gamedata"])
    for value in candidates:
        gamedata = coerce_gamedata(value)
        if gamedata is not None:
            return gamedata
    if not gui:
        return None

    from tkinter import filedialog, messagebox

    initial = nearest_workspace(TOOL_DIR)
    messagebox.showinfo(
        "Геймдата",
        "Укажите папку gamedata.\n"
        "В ней должны быть config/system.ltx и scripts.\n"
        "Можно выбрать и корень воркспейса — программа найдёт OLR/gamedata.",
        parent=root,
    )
    current = initial
    while True:
        selected = filedialog.askdirectory(
            parent=root, title="Папка gamedata",
            initialdir=str(current if current.exists() else TOOL_DIR),
        )
        if not selected:
            return None
        gamedata = coerce_gamedata(selected)
        if gamedata is not None:
            return gamedata
        messagebox.showerror(
            "Геймдата",
            f"В папке нет config/system.ltx и scripts:\n{selected}\n\n"
            "Укажите корень gamedata или воркспейса с OLR/gamedata.",
            parent=root,
        )
        current = Path(selected)


def cmd_check(gamedata: Path) -> int:
    paths = GamePaths.from_gamedata(gamedata, PATHS_TOOL_DIR)
    catalog = core.PresetCatalog(paths)
    catalog.load()
    db = core.GamedataDatabase(paths)
    db.load()
    total_errors = 0
    total_warnings = 0
    for preset in catalog.presets:
        issues = preset.validate(db)
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        total_errors += len(errors)
        total_warnings += len(warnings)
        print(f"{preset.path.name}: {len(errors)} errors, {len(warnings)} warnings")
        for issue in errors:
            print("  " + issue.format())
    print(f"\nTotal: {total_errors} errors, {total_warnings} warnings")
    return 1 if total_errors else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OLR trade editor")
    parser.add_argument("--gamedata", help="папка gamedata (с config и scripts)")
    parser.add_argument("--workspace", help="корень воркспейса с OLR/gamedata")
    parser.add_argument("--check", action="store_true",
                        help="проверить все trade_*.ltx без GUI")
    parser.add_argument("--smoke", action="store_true",
                        help="запустить GUI, обновить и выйти")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    _reconfigure_stdout()
    args = build_parser().parse_args(argv)
    settings = load_settings(SETTINGS_PATH)

    if args.check:
        gamedata = _from_cli(args, settings, gui=False)
        if gamedata is None:
            print("Не указана gamedata. Используйте --gamedata <path> "
                  "или создайте settings.json через GUI.", file=sys.stderr)
            return 2
        return cmd_check(gamedata)

    from shared.style import apply_tool_style, dpi_aware

    dpi_aware()
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    apply_tool_style(root)

    gamedata = _from_cli(args, settings, gui=True, root=root)
    if gamedata is None:
        root.destroy()
        print("Геймдата не выбрана.", file=sys.stderr)
        return 2
    settings["gamedata"] = str(gamedata)
    save_settings(SETTINGS_PATH, settings)

    from ui.app import TradeEditorApp

    paths = GamePaths.from_gamedata(gamedata, PATHS_TOOL_DIR)
    app = TradeEditorApp(root, paths, settings)
    root.deiconify()

    if args.smoke:
        root.update()
        root.after(2000, root.destroy)
        root.mainloop()
        print("smoke ok")
        return 0

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
