"""Common Tk look for OLR desktop tools (matches death_manager_lab)."""
from __future__ import annotations

import ctypes
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

BG = "#f0f0f0"
FG = "#111111"
PANEL_BG = "#e4e4e4"
SELECT_BG = "#cfe3ff"

# Dark item-card palette used by death_manager_lab and the trade editor.
CARD_BG_HIGH = "#1e3a2a"
CARD_BG_MID = "#3a341c"
CARD_BG_LOW = "#262626"
CARD_BG_ZERO = "#1b1b1b"
CARD_FG = "#e8e8e8"
CARD_FG_DIM = "#8a8a8a"
CARD_FG_GOLD = "#e3c341"
CARD_FG_GREEN = "#9be3a0"
CARD_FG_RED = "#ff9b9b"


def dpi_aware() -> None:
    """Enable Windows DPI awareness before creating the Tk root."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001 - non-Windows / old Windows
        pass


def apply_style(root: tk.Misc) -> None:
    root.configure(bg=BG)
    try:
        root.tk.call("tk", "scaling", 1.15)
    except tk.TclError:
        pass
    root.option_add("*Background", BG)
    root.option_add("*Foreground", FG)
    root.option_add("*Listbox.background", "#ffffff")
    root.option_add("*Listbox.foreground", FG)
    root.option_add("*Text.background", "#ffffff")
    root.option_add("*Text.foreground", FG)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background=BG, foreground=FG)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("TButton", background=PANEL_BG, foreground=FG)
    style.configure("TCheckbutton", background=BG, foreground=FG)
    style.configure("TRadiobutton", background=BG, foreground=FG)
    style.configure("TLabelframe", background=BG, foreground=FG)
    style.configure("TLabelframe.Label", background=BG, foreground=FG)
    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", background=PANEL_BG, foreground=FG, padding=(10, 4))
    style.map("TNotebook.Tab", background=[("selected", "#ffffff")],
              foreground=[("selected", FG)])
    style.configure("TEntry", fieldbackground="#ffffff", foreground=FG)
    style.configure("TCombobox", fieldbackground="#ffffff", foreground=FG)
    style.configure("TSpinbox", fieldbackground="#ffffff", foreground=FG)
    style.configure("Treeview", background="#ffffff", fieldbackground="#ffffff", foreground=FG)
    style.configure("Treeview.Heading", background=PANEL_BG, foreground=FG)
    style.map("Treeview", background=[("selected", SELECT_BG)], foreground=[("selected", FG)])
    style.configure("TPanedwindow", background=BG)
    style.configure("Horizontal.TProgressbar", background="#3b7f5a")

    # Keep the tool visually close to death_manager_lab: Segoe UI for UI,
    # Consolas for tables / code fields (explicit in widgets).
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(name).configure(family="Segoe UI", size=9)
        except tk.TclError:
            pass


def apply_tool_style(root: tk.Misc) -> None:
    """apply_style + a few trade-editor-specific styles."""
    apply_style(root)
    style = ttk.Style(root)
    style.configure("Treeview", rowheight=24)
    style.configure("Role.TLabel", font=("Segoe UI", 9, "bold"))
    style.configure("Price.TLabel", font=("Segoe UI", 14, "bold"))
    style.configure("Error.TLabel", foreground="#b00020")
    style.configure("Ok.TLabel", foreground="#1b6e2e")
    style.configure("Warn.TLabel", foreground="#9a6400")
