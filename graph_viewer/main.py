#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""X-Ray graph viewer.

Starts a small local HTTP server and opens the visualizer in a browser.
No third-party dependencies.
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TOOL_DIR.parent
for path in (TOOL_DIR, TOOLS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.paths import GamePaths  # noqa: E402
from server import build_server  # noqa: E402
from shared.settings import (  # noqa: E402
    load_settings,
    nearest_workspace,
    save_settings,
)

SETTINGS_PATH = TOOL_DIR / "settings.json"


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _valid_game_paths(value: str | Path) -> Path | None:
    """Accept a game root (fsgame.ltx), gamedata or workspace root."""
    try:
        paths = GamePaths.from_value(value)
    except ValueError:
        return None
    return paths.game_root or paths.gamedata


def _valid_gamedata(value: str | Path) -> Path | None:
    """Return the selected game root (preferred) or gamedata path."""
    return _valid_game_paths(value)


def _prompt_gamedata(initial: Path) -> Path | None:
    """Show a folder picker, re-asking until a valid game/gamedata is selected."""
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except Exception:  # noqa: BLE001
        tk = None

    if tk is not None:
        root = tk.Tk()
        root.withdraw()
        try:
            messagebox.showinfo(
                "X-Ray Graph Viewer",
                "Укажите папку игры (где лежит fsgame.ltx) или папку gamedata.\n\n"
                "fsgame.ltx ищется в выбранной папке и на 1-3 уровня выше.\n"
                "Если его нет, используются стандартные gamedata/config,\n"
                "gamedata/levels и gamedata/spawns.",
                parent=root,
            )
            current = initial
            while True:
                selected = filedialog.askdirectory(
                    parent=root,
                    title="Папка игры или gamedata",
                    initialdir=str(current if current.exists() else nearest_workspace(TOOL_DIR)),
                )
                if not selected:
                    return None
                game_path = _valid_game_paths(selected)
                if game_path is not None:
                    return game_path
                messagebox.showerror(
                    "X-Ray Graph Viewer",
                    f"Не найдены fsgame.ltx или gamedata:\n{selected}\n\n"
                    "Укажите папку игры с fsgame.ltx, gamedata или корень воркспейса.",
                    parent=root,
                )
                current = Path(selected)
        finally:
            root.destroy()

    # Headless fallback.
    print("Укажите папку игры (fsgame.ltx) или gamedata.")
    current = initial
    while True:
        try:
            value = input(f"game/gamedata [{current}]: ").strip()
        except EOFError:
            return None
        if not value:
            value = str(current)
        game_path = _valid_game_paths(value)
        if game_path is not None:
            return game_path
        print("Не найдены fsgame.ltx или gamedata. Попробуйте ещё раз.")


def _resolve_gamedata(args: argparse.Namespace, settings: dict) -> Path | None:
    if args.gamedata:
        gamedata = _valid_gamedata(args.gamedata)
        if gamedata is None:
            print(f"error: not a game folder or gamedata: {args.gamedata}", file=sys.stderr)
            return None
        return gamedata

    env_value = os.environ.get("GAMEDATA") or os.environ.get("OLR_GAMEDATA")
    if env_value:
        gamedata = _valid_gamedata(env_value)
        if gamedata is not None:
            return gamedata

    saved_value = settings.get("gamedata")
    if saved_value and not args.ask:
        gamedata = _valid_gamedata(saved_value)
        if gamedata is not None:
            print("путь из settings.json: %s" % gamedata)
            print("(чтобы выбрать другую — запустите с --ask)")
            return gamedata
        print("Сохранённая gamedata не найдена или не подходит — выберите заново.", file=sys.stderr)

    initial = Path(saved_value) if saved_value else nearest_workspace(TOOL_DIR)
    return _prompt_gamedata(initial)


def main() -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="X-Ray game graph / AI map viewer")
    parser.add_argument("--gamedata", default=None,
                        help="path to game root (fsgame.ltx) or gamedata "
                             "(also saved to settings.json)")
    parser.add_argument("--ask", action="store_true",
                        help="always show the game/gamedata selection dialog")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    settings = load_settings(SETTINGS_PATH)
    gamedata = _resolve_gamedata(args, settings)
    if gamedata is None:
        print("gamedata не выбрана", file=sys.stderr)
        return 2

    try:
        paths = GamePaths.from_value(gamedata)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    settings["gamedata"] = str(paths.game_root or paths.gamedata)
    if not save_settings(SETTINGS_PATH, settings):
        print(f"warning: could not save {SETTINGS_PATH}", file=sys.stderr)
    else:
        print(f"settings: {SETTINGS_PATH}")

    server = build_server(paths, args.host, args.port)
    url = f"http://{args.host}:{args.port}/"
    print(f"gamedata: {paths.gamedata}")
    if paths.game_root:
        print(f"game root: {paths.game_root}")
    if paths.fsgame:
        print(f"fsgame: {paths.fsgame}")
    print(f"game.graph: {paths.game_graph}")
    print(f"viewer: {url}")
    print("Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
