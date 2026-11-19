#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""X-Ray graph viewer.

Starts a small local HTTP server and opens the visualizer in a browser.
No third-party dependencies.

The viewer never loads a game automatically.  ``--gamedata`` and
``--textures`` only prefill the selection form; data is read after the user
presses "Загрузить" in the browser.
"""
from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TOOL_DIR.parent
for path in (TOOL_DIR, TOOLS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from server import build_server  # noqa: E402
from shared.settings import load_settings  # noqa: E402

SETTINGS_PATH = TOOL_DIR / "settings.json"


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _settings_text(settings: dict, key: str) -> str:
    value = settings.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else ""


def _existing_dir(value: str) -> str:
    """Keep a saved texture path only while it still exists."""
    if value and Path(value).expanduser().is_dir():
        return value
    return ""


def main() -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="X-Ray game graph / AI map viewer")
    parser.add_argument("--gamedata", default=None,
                        help="initial path shown in the selection form "
                             "(game root with fsgame.ltx or gamedata); "
                             "not loaded automatically")
    parser.add_argument("--textures", default=None,
                        help="initial extra textures folder shown in the "
                             "selection form; not loaded automatically")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    settings = load_settings(SETTINGS_PATH)
    saved_game = _settings_text(settings, "game_path") \
        or _settings_text(settings, "gamedata")
    saved_textures = _existing_dir(_settings_text(settings, "textures"))

    game_path = args.gamedata or saved_game or ""
    if args.textures:
        textures = args.textures
    elif args.gamedata:
        # A different game path must not inherit textures from the last game.
        textures = ""
    else:
        textures = saved_textures

    server = build_server(
        None,
        args.host,
        args.port,
        suggested_game_path=game_path or None,
        suggested_textures=textures or None,
    )
    url = f"http://{args.host}:{args.port}/"
    print("game path: not loaded")
    if game_path:
        print(f"prefilled game path: {game_path}")
    if textures:
        print(f"prefilled textures: {textures}")
    print("choose the game folder or gamedata in the browser and press "
          "\"Загрузить\"")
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
