#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tkinter GUI for the OLR trade_*.ltx editor.

Run through ``main.py`` in the tool root; this module contains the app class.
"""

from __future__ import annotations

import csv
import json
import os
import random
import sys
import traceback
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

# Allow running this module directly (and from tests) without main.py.
_TOOL_DIR = Path(__file__).resolve().parents[1]
for _path in (_TOOL_DIR, _TOOL_DIR.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from core import trade_core as core
from core.paths import DOCS_DIR, TOOL_DIR, GamePaths
from shared.icons import convert_icon_atlas
from shared.settings import coerce_gamedata, load_settings, save_settings
from shared.style import (
    CARD_BG_HIGH, CARD_BG_LOW, CARD_BG_MID, CARD_BG_ZERO,
    CARD_FG, CARD_FG_DIM, CARD_FG_GOLD, CARD_FG_GREEN, CARD_FG_RED,
    apply_tool_style,
)

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except Exception:  # pragma: no cover - optional dependency
    HAS_PIL = False


CATEGORIES = (
    "Все категории", "Артефакты", "Патроны", "Гранаты", "Оружие", "Обвесы",
    "Броня", "Медицина", "Еда", "Напитки", "Части мутантов", "Устройства",
    "Квестовые", "Расходники", "Прочее",
)


# ---------------------------------------------------------------------------
# Icons
# ---------------------------------------------------------------------------

class IconProvider:
    GRID = 50

    def __init__(self, atlas_path: Path):
        self.atlas_path = Path(atlas_path)
        self._atlas = None
        self._atlas_error: Optional[str] = None
        self._cache: Dict[Tuple[str, int], object] = {}
        self._placeholder_cache: Dict[int, object] = {}

    def reload(self, atlas_path: Optional[Path] = None):
        if atlas_path is not None:
            self.atlas_path = Path(atlas_path)
        self._atlas = None
        self._atlas_error = None
        self._cache.clear()
        self._placeholder_cache.clear()

    @property
    def available(self) -> bool:
        return self.atlas_path.exists()

    def _load_atlas(self):
        if self._atlas is not None or self._atlas_error is not None:
            return self._atlas
        if not HAS_PIL:
            self._atlas_error = "Pillow не установлен"
            return None
        try:
            self._atlas = Image.open(self.atlas_path).convert("RGBA")
        except Exception as exc:
            self._atlas_error = f"{type(exc).__name__}: {exc}"
            self._atlas = None
        return self._atlas

    def placeholder(self, size: int):
        if size in self._placeholder_cache:
            return self._placeholder_cache[size]
        img = tk.PhotoImage(width=size, height=size)
        img.put(CARD_BG_LOW, to=(0, 0, size, size))
        img.put(CARD_FG_DIM, to=(3, 3, size - 3, size - 3))
        img.put(CARD_BG_LOW, to=(4, 4, size - 4, size - 4))
        self._placeholder_cache[size] = img
        return img

    def get(self, section: str, size: int = 20, rect: Optional[Tuple[int, int, int, int]] = None):
        key = (section.lower(), size)
        if key in self._cache:
            return self._cache[key]
        if rect is None:
            photo = self.placeholder(size)
            self._cache[key] = photo
            return photo
        atlas = self._load_atlas()
        if atlas is None:
            photo = self.placeholder(size)
            self._cache[key] = photo
            return photo
        try:
            x, y, w, h = rect
            box = (x * self.GRID, y * self.GRID,
                   (x + w) * self.GRID, (y + h) * self.GRID)
            crop = atlas.crop(box)
            crop.thumbnail((size, size), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            ox = (size - crop.width) // 2
            oy = (size - crop.height) // 2
            canvas.paste(crop, (ox, oy), crop)
            photo = ImageTk.PhotoImage(canvas)
        except Exception:
            photo = self.placeholder(size)
        self._cache[key] = photo
        return photo

    @property
    def error(self) -> Optional[str]:
        return self._atlas_error


# ---------------------------------------------------------------------------
# Small reusable dialogs
# ---------------------------------------------------------------------------

class SearchListDialog(tk.Toplevel):
    """Modal searchable list with an OK callback."""

    def __init__(self, parent, title: str, entries: Sequence[Tuple[str, str]],
                 on_ok, *, ok_text: str = "Добавить", extra_frame_builder=None):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.grab_set()
        self.resizable(True, True)
        self.geometry("760x560")
        self.entries = list(entries)          # (key, display)
        self.on_ok = on_ok
        self.result = None

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.search_var)
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<KeyRelease>", lambda _e: self._refresh())
        entry.focus_set()

        body = ttk.Frame(self, padding=(8, 0, 8, 8))
        body.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(body, activestyle="dotbox", exportselection=False)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.listbox.yview)
        sb.pack(side="left", fill="y")
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.bind("<Double-Button-1>", lambda _e: self._ok())
        self.listbox.bind("<Return>", lambda _e: self._ok())

        self.extra = ttk.Frame(self, padding=(8, 0, 8, 8))
        self.extra.pack(fill="x")
        if extra_frame_builder:
            extra_frame_builder(self.extra)

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill="x")
        ttk.Button(bottom, text=ok_text, command=self._ok).pack(side="right")
        ttk.Button(bottom, text="Отмена", command=self.destroy).pack(side="right", padx=6)

        self._filtered: List[Tuple[str, str]] = []
        self._refresh()

    def _refresh(self):
        needle = self.search_var.get().strip().lower()
        self.listbox.delete(0, "end")
        self._filtered = []
        shown = 0
        for key, display in self.entries:
            if needle and needle not in key.lower() and needle not in display.lower():
                continue
            self._filtered.append((key, display))
            self.listbox.insert("end", display)
            shown += 1
            if shown >= 500:
                break

    def _ok(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        key, _display = self._filtered[sel[0]]
        self.destroy()
        try:
            self.on_ok(key)
        except Exception as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.master)


class ScrollableFrame(ttk.Frame):
    """A vertically scrollable frame (Tkinter has no built-in one)."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.inner.bind("<Enter>", self._bind_wheel)
        self.inner.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event=None):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")


class ItemCanvas(ttk.Frame):
    """A scrollable grid of item cards used by the visual trade view."""

    TILE_W = 118
    TILE_H = 146
    ICON = 56

    def __init__(self, parent, app, side: str, on_click):
        super().__init__(parent)
        self.app = app
        self.side = side
        self.on_click = on_click
        self.items: List[dict] = []
        self.selected_key: Optional[str] = None
        self._photos: List[object] = []
        self._tile_by_tag: Dict[str, str] = {}
        self._last_width = 0
        self._resize_job = None

        self.canvas = tk.Canvas(self, background=CARD_BG_ZERO, highlightthickness=0,
                                borderwidth=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<MouseWheel>", self._on_wheel)

    def _on_resize(self, event):
        if abs(event.width - self._last_width) < 8:
            return
        self._last_width = event.width
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except tk.TclError:
                pass
        self._resize_job = self.after(120, self.render)

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def set_data(self, items: List[dict], selected_key: Optional[str] = None):
        self.items = items
        self.selected_key = selected_key
        self.render()

    def render(self):
        self._resize_job = None
        self.canvas.delete("all")
        self._photos.clear()
        self._tile_by_tag.clear()
        if not self.items:
            self.canvas.create_text(20, 20, anchor="nw", fill="#8b949e",
                                    text="Нет предметов для отображения",
                                    font=("Segoe UI", 10))
            self.canvas.configure(scrollregion=(0, 0, 200, 80))
            return
        width = max(240, self.canvas.winfo_width())
        cols = max(1, (width - 6) // self.TILE_W)
        rows = (len(self.items) + cols - 1) // cols
        for i, item in enumerate(self.items):
            row, col = divmod(i, cols)
            self._draw_tile(i, item, 3 + col * self.TILE_W, 3 + row * self.TILE_H)
        self.canvas.configure(scrollregion=(0, 0, width, rows * self.TILE_H + 6))

    def _border_color(self, item: dict) -> str:
        if item.get("selected"):
            return "#cfe3ff"
        state = item.get("state")
        if state in ("disabled", "untradeable"):
            return CARD_FG_RED
        if state == "absent":
            return CARD_FG_GOLD
        return "#3b7f5a"

    def _tile_bg(self, item: dict) -> str:
        state = item.get("state")
        if state in ("disabled", "untradeable"):
            return "#3a2020"
        if state == "absent":
            return CARD_BG_MID
        return CARD_BG_HIGH

    def _draw_tile(self, index: int, item: dict, x: int, y: int):
        key = item["key"]
        selected = (key == self.selected_key)
        item = dict(item)
        item["selected"] = selected
        tag = f"tile{index}"
        self._tile_by_tag[tag] = key
        x1 = x + self.TILE_W - 6
        y1 = y + self.TILE_H - 6
        self.canvas.create_rectangle(
            x, y, x1, y1, fill=self._tile_bg(item),
            outline=self._border_color(item), width=3 if selected else 2, tags=(tag,))
        rect = self.app.db.item_icon_rect(key) if self.app.db else None
        photo = self.app.icons.get(key, self.ICON, rect)
        self._photos.append(photo)
        cx = (x + x1) // 2
        self.canvas.create_image(cx, y + 5, anchor="n", image=photo, tags=(tag,))
        name = item.get("name") or key
        if len(name) > 34:
            name = name[:33] + "…"
        self.canvas.create_text(
            cx, y + 66, text=name, fill=CARD_FG, font=("Segoe UI", 8, "bold"),
            width=self.TILE_W - 14, justify="center", anchor="n", tags=(tag,))
        cost = item.get("cost")
        self.canvas.create_text(
            cx, y + 98, text=f"base {cost if cost is not None else '—'}",
            fill=CARD_FG_DIM, font=("Segoe UI", 8), anchor="n", tags=(tag,))
        price = item.get("price")
        state = item.get("state")
        if price is None:
            if state == "disabled":
                price_text, price_color = "NO TRADE", CARD_FG_RED
            elif state == "untradeable":
                price_text, price_color = "нельзя", CARD_FG_RED
            else:
                price_text, price_color = "—", CARD_FG_DIM
        elif self.side == "left":
            price_text, price_color = f"+{price} ₽", CARD_FG_GREEN
        else:
            price_text, price_color = f"−{price} ₽", CARD_FG_GOLD
        self.canvas.create_text(
            cx, y + 112, text=price_text, fill=price_color,
            font=("Segoe UI", 11, "bold"), anchor="n", tags=(tag,))
        # top-left: condition; top-right: quantity
        cond = item.get("condition", 1.0) * 100
        self.canvas.create_text(
            x + 6, y + 4, text=f"{cond:.0f}%", fill=CARD_FG_DIM,
            font=("Segoe UI", 7), anchor="nw", tags=(tag,))
        qty = item.get("quantity", 1)
        self.canvas.create_text(
            x1 - 4, y + 4, text=f"x{qty}", fill=CARD_FG_DIM,
            font=("Segoe UI", 7), anchor="ne", tags=(tag,))
        if item.get("supply"):
            self.canvas.create_text(
                x1 - 4, y1 - 4, text="S", fill="#4ea1ff",
                font=("Segoe UI", 8, "bold"), anchor="se", tags=(tag,))
        self.canvas.tag_bind(tag, "<Button-1>",
                             lambda _e, k=key: self.on_click(k))


class VisualItemDialog(tk.Toplevel):
    """Item card editor: condition, quantity, factors, NO TRADE, price preview."""

    def __init__(self, app, key: str, side: str):
        super().__init__(app.root)
        self.app = app
        self.key = key
        self.side = side
        self.role = core.ROLE_BUY if side == "left" else core.ROLE_SELL
        self.section = (app.visual_buy_section_var.get() if side == "left"
                        else app.visual_sell_section_var.get())
        self.supply_section = app.visual_supplies_section_var.get()
        self.supply_item = None
        if app.preset and self.supply_section:
            for item in app.preset.supply_items(self.supply_section):
                if item.section == key:
                    self.supply_item = item
                    break
        self.title(f"{app.db.item_name(key)} — {app.preset.path.name}")
        self.transient(app.root)
        self.grab_set()
        self.geometry("800x760")
        self.minsize(740, 640)

        self.state = app.preset.factor_state(self.section, key) if app.preset else None
        default_factors = app._default_factors(self.role)
        initial_cond = app.visual_conditions.get(key)
        if initial_cond is None:
            initial_cond = app.visual_condition.get() / 100.0
        self.cond_var = tk.DoubleVar(value=initial_cond * 100)
        self.qty_var = tk.IntVar(value=app.visual_quantities.get(key, 1))
        self.friend_var = tk.StringVar(value=core.fmt_num(
            self.state.friend if self.state and self.state.kind == "explicit"
            else default_factors[0]))
        self.enemy_var = tk.StringVar(value=core.fmt_num(
            self.state.enemy if self.state and self.state.kind == "explicit"
            else default_factors[1]))
        self.mode_var = tk.StringVar(value=(
            "disabled" if self.state and self.state.kind == "disabled"
            else "explicit"))

        self._build()
        for var in (self.cond_var, self.qty_var, self.friend_var, self.enemy_var,
                    self.mode_var):
            var.trace_add("write", lambda *_a: self._update_preview())
        self._update_preview()

    def _build(self):
        db = self.app.db
        key = self.key
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        rect = db.item_icon_rect(key)
        icon = self.app.icons.get(key, 112, rect)
        self._icon_ref = icon
        ttk.Label(top, image=icon).pack(side="left", padx=(0, 12))
        info = ttk.Frame(top)
        info.pack(side="left", fill="both", expand=True)
        ttk.Label(info, text=db.item_name(key),
                  font=("Segoe UI", 14, "bold"), wraplength=560).pack(anchor="w")
        cost = db.item_cost(key)
        flags = []
        if not db.item_can_trade(key):
            flags.append("can_trade=false")
        if db.item_quest(key):
            flags.append("quest_item")
        ttk.Label(info, text=f"секция: {key}   |   категория: {db.classify_section(key)}"
                             f"   |   cost: {cost if cost is not None else '—'}",
                  foreground="#555555").pack(anchor="w", pady=(2, 0))
        ttk.Label(info, text="   ".join(flags) if flags else "флаги предмета: ок",
                  foreground="#b00020" if flags else "#1b6e2e").pack(anchor="w")
        ttk.Label(info, text="Состояние и количество — только для расчёта; "
                             "в trade_*.ltx пишутся только факторы/NO TRADE.",
                  foreground="#777777").pack(anchor="w", pady=(4, 0))

        body = ttk.Frame(self, padding=(10, 0, 10, 10))
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        cond_box = ttk.LabelFrame(left, text="Состояние предмета", padding=6)
        cond_box.pack(fill="x")
        cond_row = ttk.Frame(cond_box)
        cond_row.pack(fill="x")
        ttk.Scale(cond_row, from_=0, to=100, variable=self.cond_var,
                  command=lambda _v: self._update_preview()).pack(
            side="left", fill="x", expand=True)
        ttk.Entry(cond_row, textvariable=self.cond_var, width=7).pack(side="left", padx=4)
        ttk.Label(cond_box, text="100% — как новый; 0% — убитый").pack(anchor="w")

        qty_box = ttk.LabelFrame(left, text="Количество", padding=6)
        qty_box.pack(fill="x", pady=(6, 0))
        ttk.Spinbox(qty_box, from_=1, to=9999, textvariable=self.qty_var,
                    width=8).pack(anchor="w")

        if self.supply_item:
            supply_box = ttk.LabelFrame(
                left, text=f"Поставка [{self.supply_section}]", padding=6)
            supply_box.pack(fill="x", pady=(6, 0))
            self.supply_count_var = tk.StringVar(value=str(self.supply_item.count))
            self.supply_prob_var = tk.StringVar(
                value=core.fmt_num(self.supply_item.probability))
            srow = ttk.Frame(supply_box)
            srow.pack(fill="x")
            ttk.Label(srow, text="count:").pack(side="left")
            ttk.Entry(srow, textvariable=self.supply_count_var, width=6).pack(
                side="left", padx=3)
            ttk.Label(srow, text="prob:").pack(side="left")
            ttk.Entry(srow, textvariable=self.supply_prob_var, width=6).pack(
                side="left", padx=3)
            ttk.Button(srow, text="Применить к поставке",
                       command=self.apply_supply).pack(side="left", padx=(6, 0))
            self.supply_expected_label = ttk.Label(
                supply_box,
                text=f"ожидаемо {self.supply_item.expected:.2f} шт, "
                     f"P(≥1)={self.supply_item.p_at_least_one:.3f}")
            self.supply_expected_label.pack(anchor="w", pady=(3, 0))

        state_box = ttk.LabelFrame(left, text=f"Секция: {self.section}", padding=6)
        state_box.pack(fill="x", pady=(6, 0))
        ttk.Radiobutton(state_box, text="В списке (факторы)", variable=self.mode_var,
                        value="explicit").pack(anchor="w")
        ttk.Radiobutton(state_box, text="NO TRADE (запретить)", variable=self.mode_var,
                        value="disabled").pack(anchor="w")
        factors = ttk.Frame(state_box)
        factors.pack(fill="x", pady=(4, 0))
        ttk.Label(factors, text="friend:").pack(side="left")
        ttk.Entry(factors, textvariable=self.friend_var, width=9).pack(side="left", padx=4)
        ttk.Label(factors, text="enemy:").pack(side="left")
        ttk.Entry(factors, textvariable=self.enemy_var, width=9).pack(side="left", padx=4)
        ttk.Label(state_box, text="Порядок: friend, enemy. Пустое значение = NO TRADE.",
                  foreground="#777777").pack(anchor="w", pady=(2, 0))

        ttk.Button(state_box, text="Применить и сохранить",
                   command=self.apply).pack(anchor="w", pady=(6, 0))
        ttk.Button(state_box, text="Только для просмотра (не менять конфиг)",
                   command=self.apply_preview_only).pack(anchor="w", pady=(4, 0))
        ttk.Button(state_box, text="Удалить строку (станет по умолчанию)",
                   command=self.remove_entry).pack(anchor="w", pady=(4, 0))
        ttk.Button(state_box, text="Сбросить состояние/количество",
                   command=self._reset).pack(anchor="w", pady=(4, 0))

        self.price_label = ttk.Label(right, text="—", style="Price.TLabel")
        self.price_label.pack(anchor="w")
        self.breakdown = ttk.Label(right, text="", wraplength=360, justify="left")
        self.breakdown.pack(anchor="w", pady=(4, 6))
        ttk.Label(right, text="Цена в других секциях (при текущем состоянии):",
                  style="Role.TLabel").pack(anchor="w")
        columns = ("section", "state", "price")
        self.sec_tree = ttk.Treeview(right, columns=columns, show="headings", height=8)
        for col, title, width in (("section", "Секция", 210),
                                  ("state", "Статус", 100),
                                  ("price", "Цена, ₽", 90)):
            self.sec_tree.heading(col, text=title)
            self.sec_tree.column(col, width=width, anchor="w" if col == "section" else "e")
        self.sec_tree.pack(fill="both", expand=True, pady=(4, 0))
        self.sec_tree.tag_configure("current", background="#e8f2ff")
        self._fill_sections()

        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Закрыть", command=self.destroy).pack(side="right")
        self._update_preview()

    def _reset(self):
        self.cond_var.set(100)
        self.qty_var.set(1)
        self._update_preview()

    def _factors(self):
        if self.mode_var.get() == "disabled":
            return None
        try:
            return (float(self.friend_var.get().replace(",", ".")),
                    float(self.enemy_var.get().replace(",", ".")))
        except ValueError:
            return None

    def _fill_sections(self):
        self.sec_tree.delete(*self.sec_tree.get_children())
        if not self.app.preset:
            return
        sections = list(dict.fromkeys(self.app.preset.role_targets(self.role)))
        if not sections:
            sections = [s.name for s in self.app.preset.content_sections()]
        for section in sections:
            fs = self.app.preset.factor_state(section, self.key)
            state = {"explicit": "в списке", "disabled": "NO TRADE",
                     "absent": "по умолчанию", "invalid": "ОШИБКА"}.get(fs.kind, fs.kind)
            self.sec_tree.insert("", "end", values=(section, state, "…"),
                                 tags=("current",) if section == self.section else ())

    def _update_preview(self):
        if not self.app.preset or not self.app.db:
            return
        cond = max(0.0, min(1.0, float(self.cond_var.get()) / 100.0))
        qty = max(1, int(self.qty_var.get()))
        factors = self._factors()
        cost = self.app.db.item_cost(self.key) or 0
        verb = "Игрок получит" if self.side == "left" else "Игрок заплатит"
        if self.mode_var.get() == "disabled":
            price = None
            text = f"{verb}: — (NO TRADE)"
            breakdown = "Для этой секции торговля предметом запрещена."
        elif factors is None:
            price = None
            text = f"{verb}: — (проверьте friend/enemy)"
            breakdown = "friend и enemy должны быть числами."
        else:
            b = core.compute_price(cost, cond, self.app.visual_attitude.get(),
                                   factors[0], factors[1], qty)
            price = b.unit_price
            text = f"{verb}: {b.unit_price} ₽   за {qty} шт: {b.total} ₽"
            breakdown = (
                f"base_cost = {b.base_cost:g} ₽\n"
                f"condition_factor = (0.9×{b.condition:.3f}+0.1)^0.75 = "
                f"{b.condition_factor:.4f}\n"
                f"relation_factor = ({b.attitude:g}+1000)/2000 = "
                f"{b.relation_factor:.3f}\n"
                f"action_factor = {b.enemy_factor:g} + "
                f"({b.friend_factor:g}−{b.enemy_factor:g})×"
                f"{b.relation_factor:.3f} = {b.action_factor:.4f}\n"
                f"итог = floor(cost × condition × action) = {b.unit_price} ₽")
        self.price_label.configure(text=text)
        self.breakdown.configure(text=breakdown)
        # update comparison table
        sections = list(dict.fromkeys(self.app.preset.role_targets(self.role)))
        if not sections:
            sections = [s.name for s in self.app.preset.content_sections()]
        children = self.sec_tree.get_children()
        for i, section in enumerate(sections):
            if i >= len(children):
                break
            fs = self.app.preset.factor_state(section, self.key)
            if fs.kind == "disabled":
                value = "—"
            elif fs.kind == "explicit":
                value = core.compute_price(cost, cond, self.app.visual_attitude.get(),
                                           fs.friend or 0, fs.enemy or 0, qty).unit_price
            elif fs.kind == "invalid":
                value = "ОШИБКА"
            else:
                f, e = self.app._default_factors(self.role)
                value = core.compute_price(cost, cond, self.app.visual_attitude.get(),
                                           f, e, qty).unit_price
            state = {"explicit": "в списке", "disabled": "NO TRADE",
                     "absent": "по умолчанию", "invalid": "ОШИБКА"}.get(fs.kind, fs.kind)
            self.sec_tree.item(children[i], values=(section, state, value))

    def apply(self):
        if not self.app.preset or not self.section:
            self.destroy()
            return
        mode = self.mode_var.get()
        factors = self._factors()
        if mode == "explicit" and factors is None:
            messagebox.showerror("Ошибка", "friend/enemy должны быть числами",
                                 parent=self)
            return
        self.app.push_undo(self.app.preset)
        if mode == "disabled":
            self.app.preset.doc.disable_entry(self.section, self.key)
        else:
            value = f"{core.fmt_num(factors[0])}, {core.fmt_num(factors[1])}"
            self.app.preset.doc.set_entry(self.section, self.key, value,
                                          comment="; edited in visual trade view")
        self.app.visual_conditions[self.key] = max(
            0.0, min(1.0, float(self.cond_var.get()) / 100.0))
        self.app.visual_quantities[self.key] = max(1, int(self.qty_var.get()))
        self.app._mark_dirty(self.app.preset)
        self.app._after_edit()
        self.destroy()

    def apply_preview_only(self):
        self.app.visual_conditions[self.key] = max(
            0.0, min(1.0, float(self.cond_var.get()) / 100.0))
        self.app.visual_quantities[self.key] = max(1, int(self.qty_var.get()))
        self.app._refresh_visual_tab()
        self.destroy()

    def apply_supply(self):
        if not self.app.preset or not self.supply_section:
            return
        # Re-read the current item to get the fresh entry (the dialog may be
        # opened before another edit).
        try:
            count = int(float(self.supply_count_var.get().strip().replace(",", ".")))
            prob = float(self.supply_prob_var.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showerror("Ошибка", "count/prob должны быть числами", parent=self)
            return
        if count < 0 or prob < 0:
            messagebox.showerror("Ошибка", "count/prob не могут быть отрицательными",
                                 parent=self)
            return
        self.app.push_undo(self.app.preset)
        self.app.preset.doc.set_entry(
            self.supply_section, self.key, f"{count}, {core.fmt_num(prob)}",
            comment="; supply edited in visual view")
        self.app._mark_dirty(self.app.preset)
        self.app._after_edit()
        self.supply_expected_label.configure(
            text=f"ожидаемо {count * prob:.2f} шт")

    def remove_entry(self):
        if not self.app.preset or not self.section:
            self.destroy()
            return
        if not messagebox.askyesno(
                "Удалить строку",
                f"Удалить {self.key} из [{self.section}]?\n\n"
                "После удаления предмет НЕ запрещён: движок включит его с "
                "факторами по умолчанию (обычно 1/1). Для запрета используйте "
                "NO TRADE.", parent=self):
            return
        self.app.push_undo(self.app.preset)
        self.app.preset.doc.remove_entry(self.section, self.key)
        self.app._mark_dirty(self.app.preset)
        self.app._after_edit()
        self.destroy()


class MoneyProfilesWindow(tk.Toplevel):
    def __init__(self, parent, profiles):
        super().__init__(parent)
        self.title("Денежные профили персонажей")
        self.geometry("900x600")
        self.transient(parent)
        self.profiles = profiles

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.search_var)
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<KeyRelease>", lambda _e: self._refresh())

        columns = ("id", "min", "max", "inf", "file")
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.tree = ttk.Treeview(table, columns=columns, show="headings")
        for col, title, width in (
                ("id", "Профиль", 260), ("min", "min", 80), ("max", "max", 80),
                ("inf", "infinitive", 80), ("file", "Файл", 220)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w" if col in ("id", "file") else "e")
        vsb = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="left", fill="y")
        self._refresh()

    def _refresh(self):
        needle = self.search_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        for ident, lo, hi, inf, source in self.profiles:
            if needle and needle not in ident.lower() and needle not in source.lower():
                continue
            self.tree.insert("", "end", values=(ident, lo, hi, "да" if inf else "нет", source))


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

class TradeEditorApp:
    def __init__(self, root: tk.Tk, paths: GamePaths,
                 settings: Optional[dict] = None):
        self.root = root
        self.paths = paths
        self.settings = settings if settings is not None else load_settings(paths.settings_path)
        self.root.title(core.APP_TITLE)
        self.root.geometry("1500x950")
        self.root.minsize(1200, 760)

        self.catalog: Optional[core.PresetCatalog] = None
        self.db: Optional[core.GamedataDatabase] = None
        self.preset: Optional[core.TradePreset] = None
        self.section_name: Optional[str] = None
        self.role: str = core.ROLE_BUY
        self.universe: List[str] = []
        self.money_profiles = []
        self.preset_defaults: Dict[str, Tuple[float, float]] = {}
        self.dirty: set[Path] = set()
        self.undo_stack: List[Tuple[Path, str]] = []
        self.redo_stack: List[Tuple[Path, str]] = []
        self._icon_refs: List[object] = []
        self._node_info: Dict[str, Tuple[str, str, str, Optional[str]]] = {}
        self._row_keys: Dict[str, str] = {}
        self._section_role_map: Dict[str, List[str]] = {}
        self._active_sections: Dict[str, Optional[str]] = {}
        self.sim_state = core.SimState()
        self.sim_active_infos: List[str] = []
        self.sim_overrides: Dict[str, bool] = {}

        self.icons = IconProvider(paths.icon_atlas)
        self.sidebar_visible = True
        self.status_var = tk.StringVar(value="Загрузка…")
        self.preset_title_var = tk.StringVar(value="Пресет не выбран")
        self.section_title_var = tk.StringVar(value="Секция не выбрана")
        self.detail_multi_var = tk.StringVar(value="")
        self.detail_name_var = tk.StringVar()
        self.detail_section_var = tk.StringVar()
        self.detail_meta_var = tk.StringVar()
        self.detail_flags_var = tk.StringVar()
        self.detail_state_var = tk.StringVar(value="explicit")
        self.detail_friend_var = tk.StringVar(value="1")
        self.detail_enemy_var = tk.StringVar(value="1")
        self.detail_count_var = tk.StringVar(value="1")
        self.detail_prob_var = tk.StringVar(value="1")
        self.detail_price_var = tk.StringVar()
        self.ref_attitude = tk.DoubleVar(value=0)
        self.ref_condition = tk.DoubleVar(value=100)
        self.ref_quantity = tk.IntVar(value=1)
        self.visual_attitude = tk.IntVar(value=0)
        self.visual_condition = tk.IntVar(value=100)  # percent
        self.visual_conditions: Dict[str, float] = {}    # per-item 0..1 override
        self.visual_quantities: Dict[str, int] = {}      # per-item quantity
        self.visual_preset_var = tk.StringVar()
        self.visual_buy_section_var = tk.StringVar()
        self.visual_sell_section_var = tk.StringVar()
        self.visual_supplies_section_var = tk.StringVar()
        self.visual_search_var = tk.StringVar()
        self.visual_show_all_left = tk.BooleanVar(value=False)
        self.visual_show_all_right = tk.BooleanVar(value=False)
        self.visual_only_supplies_right = tk.BooleanVar(value=False)
        self.visual_left_canvas: Optional[ItemCanvas] = None
        self.visual_right_canvas: Optional[ItemCanvas] = None
        self.visual_left_total = tk.StringVar(value="")
        self.visual_right_total = tk.StringVar(value="")
        self.visual_supplies_summary = tk.StringVar(value="")
        self.visual_selected_key: Optional[str] = None
        self.visual_selected_side: Optional[str] = None
        self._visual_job = None
        self.price_item: Optional[str] = None
        self.price_cost_var = tk.StringVar(value="")
        self.price_friend_var = tk.StringVar(value="1")
        self.price_enemy_var = tk.StringVar(value="1")
        self.price_action_var = tk.StringVar(value=core.ROLE_SELL)
        self.price_result_var = tk.StringVar(value="—")
        self.price_breakdown_var = tk.StringVar(value="")
        self.supply_totals_var = tk.StringVar(value="")
        self.show_absent_var = tk.BooleanVar(value=False)
        self.show_icons_var = tk.BooleanVar(value=True)
        self.search_var = tk.StringVar()
        self.category_var = tk.StringVar(value="Все категории")
        self.state_filter_var = tk.StringVar(value="Все")
        self.sim_actor_comm_var = tk.StringVar(value="actor")
        self.sim_day_var = tk.StringVar(value="День (06:00–21:00)")
        self.sim_level_var = tk.StringVar(value="")
        self.sim_npc_comm_var = tk.StringVar(value="trader")
        self.sim_npc_rank_var = tk.StringVar(value="")
        self.sim_npc_profile_var = tk.StringVar(value="")
        self.sim_dist_var = tk.DoubleVar(value=10.0)
        self.sim_trade_exchanged_var = tk.BooleanVar(value=False)
        self.sim_trading_var = tk.BooleanVar(value=False)
        self.sim_seed_var = tk.IntVar(value=1)
        self.sim_info_search_var = tk.StringVar()
        self.sim_actor_item_var = tk.StringVar(value="")
        self.cond_texts: Dict[str, tk.Text] = {}
        self.cond_trees: Dict[str, ttk.Treeview] = {}
        self.cond_result_vars: Dict[str, tk.StringVar] = {}
        self.sim_info_list: Optional[tk.Listbox] = None
        self.sim_active_list: Optional[tk.Listbox] = None

        self._build_style()
        self._build_menu()
        self._build_status()
        self._build_body()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.root.after(50, self.load_data)

    # -- setup -------------------------------------------------------------

    def _build_style(self):
        apply_tool_style(self.root)

    def _build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Сохранить", accelerator="Ctrl+S",
                              command=self.save_all)
        file_menu.add_command(label="Перечитать конфиги", accelerator="F5",
                              command=self.reload_data)
        file_menu.add_separator()
        file_menu.add_command(label="Экспорт отчёта JSON…", command=self.export_report)
        file_menu.add_command(label="Экспорт таблицы CSV…", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.on_close)
        menubar.add_cascade(label="Файл", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Отменить", accelerator="Ctrl+Z", command=self.undo)
        edit_menu.add_command(label="Повторить", accelerator="Ctrl+Y", command=self.redo)
        edit_menu.add_separator()
        edit_menu.add_command(label="Поиск", accelerator="Ctrl+F",
                              command=self._focus_search)
        menubar.add_cascade(label="Правка", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Скрыть/показать дерево",
                              command=self._toggle_sidebar)
        menubar.add_cascade(label="Вид", menu=view_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Аудит / список ошибок", command=self._show_lint)
        tools_menu.add_command(label="Проверить все пресеты", command=self.validate_all)
        tools_menu.add_command(label="Исправить 0,X…", command=self.fix_comma_values)
        tools_menu.add_separator()
        tools_menu.add_command(label="Денежные профили…", command=self.open_money_profiles)
        tools_menu.add_separator()
        tools_menu.add_command(label="Открыть папку docs", command=self._open_docs)
        menubar.add_cascade(label="Инструменты", menu=tools_menu)

        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Путь к gamedata…", command=self._choose_gamedata)
        settings_menu.add_command(label="Обновить иконки…", command=self._update_icons)
        settings_menu.add_command(label="Открыть папку инструмента",
                                  command=self._open_tool_folder)
        menubar.add_cascade(label="Настройки", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Документация", command=self._open_readme)
        help_menu.add_command(label="О программе", command=self._about)
        menubar.add_cascade(label="Справка", menu=help_menu)
        self.root.config(menu=menubar)

    def _build_status(self):
        bar = ttk.Frame(self.root)
        bar.pack(fill="x", side="bottom")
        ttk.Label(bar, textvariable=self.status_var, anchor="w").pack(
            fill="x", padx=8, pady=2)

    def _show_lint(self):
        self.notebook.select(self.tab_info)
        self._refresh_info_tab()

    def _open_docs(self):
        try:
            os.startfile(DOCS_DIR)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            messagebox.showinfo("Документация", f"{DOCS_DIR}\n\n{exc}", parent=self.root)

    def _open_readme(self):
        readme = DOCS_DIR / "README.md"
        try:
            os.startfile(readme)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            self._open_docs()

    def _open_tool_folder(self):
        try:
            os.startfile(TOOL_DIR)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            messagebox.showinfo("Инструмент", f"{TOOL_DIR}\n\n{exc}", parent=self.root)

    def _save_settings(self):
        data = dict(self.settings)
        data.update({
            "gamedata": str(self.paths.gamedata),
            "preset": self.preset.path.name if self.preset else data.get("preset", ""),
            "buy_section": self.visual_buy_section_var.get(),
            "sell_section": self.visual_sell_section_var.get(),
            "supplies_section": self.visual_supplies_section_var.get(),
            "attitude": float(self.visual_attitude.get()),
            "condition": float(self.visual_condition.get()),
        })
        self.settings = data
        save_settings(self.paths.settings_path, data)

    def _choose_gamedata(self):
        initial = self.paths.gamedata
        selected = filedialog.askdirectory(
            parent=self.root, title="Папка gamedata (с config и scripts)",
            initialdir=str(initial if initial.exists() else TOOL_DIR))
        if not selected:
            return
        gamedata = coerce_gamedata(selected)
        if gamedata is None:
            messagebox.showerror(
                "Геймдата",
                "Не найдена gamedata.\n"
                "Укажите папку, в которой есть config/system.ltx и scripts,\n"
                "либо корень воркспейса с OLR/gamedata.",
                parent=self.root)
            return
        if self.dirty:
            answer = messagebox.askyesnocancel(
                "Несохранённые изменения",
                "Сохранить изменения перед сменой gamedata?", parent=self.root)
            if answer is None:
                return
            if answer:
                self.save_all()
                if self.dirty:
                    return
        self.paths = GamePaths.from_gamedata(gamedata, self.paths.tool_dir)
        self.settings["gamedata"] = str(gamedata)
        save_settings(self.paths.settings_path, self.settings)
        self.load_data()
        self.status_var.set(f"Геймдата: {gamedata}")

    def _update_icons(self):
        source_value = self.settings.get("icon_source")
        source = Path(source_value) if source_value else None
        if source is not None and source.parent.exists():
            initialdir = source.parent
        else:
            initialdir = self.paths.gamedata.parent
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Выберите атлас иконок (DDS или PNG)",
            initialdir=str(initialdir),
            filetypes=[("DDS/PNG", "*.dds *.png"), ("DDS", "*.dds"),
                       ("PNG", "*.png"), ("Все файлы", "*.*")])
        if not selected:
            return
        src = Path(selected)
        dst = self.paths.local_icons
        try:
            convert_icon_atlas(src, dst)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Иконки", f"Не удалось сконвертировать:\n{exc}",
                                 parent=self.root)
            return
        self.settings["icon_source"] = str(src)
        save_settings(self.paths.settings_path, self.settings)
        self.icons.reload(dst)
        self._refresh_visual_tab()
        if self.section_name:
            self._refresh_section_tab()
        self._refresh_details()
        messagebox.showinfo("Иконки", f"Атлас сохранён локально:\n{dst}",
                            parent=self.root)

    def _about(self):
        messagebox.showinfo(
            "О программе",
            "OLR — trade editor\n\n"
            "Интерактивный просмотрщик и редактор trade_*.ltx.\n"
            f"Gamedata: {self.paths.gamedata}\n"
            f"Иконки: {self.icons.atlas_path}\n"
            f"Документация: {DOCS_DIR}",
            parent=self.root)

    def _build_body(self):
        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.body_paned = paned

        left = ttk.Frame(paned, width=300)
        left.pack_propagate(False)
        paned.add(left, weight=0)
        self.left_panel = left
        ttk.Label(left, text="Пресеты trade_*.ltx", style="Role.TLabel").pack(anchor="w")
        tree_frame = ttk.Frame(left)
        tree_frame.pack(fill="both", expand=True, pady=(4, 6))
        self.preset_tree = ttk.Treeview(tree_frame, show="tree", selectmode="browse")
        self.preset_tree.column("#0", width=275, stretch=False)
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.preset_tree.yview)
        self.preset_tree.configure(yscrollcommand=sb.set)
        self.preset_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.preset_tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.preset_tree.tag_configure("dirty", foreground="#b00020")
        self.preset_tree.tag_configure("buy", foreground="#1b6e2e")
        self.preset_tree.tag_configure("sell", foreground="#1f4f9a")
        self.preset_tree.tag_configure("supplies", foreground="#8a5a00")
        self.preset_tree.tag_configure("error", foreground="#b00020")

        ttk.Label(left, text="Использование пресета:", style="Role.TLabel").pack(anchor="w")
        self.usage_text = tk.Text(left, height=9, wrap="word", state="disabled",
                                  font=("Consolas", 8))
        self.usage_text.pack(fill="x", pady=(2, 0))

        right = ttk.Frame(paned)
        paned.add(right, weight=1)
        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)

        self.tab_visual = ttk.Frame(self.notebook)
        self.tab_conditions = ttk.Frame(self.notebook)
        self.tab_section = ttk.Frame(self.notebook)
        self.tab_prices = ttk.Frame(self.notebook)
        self.tab_supplies = ttk.Frame(self.notebook)
        self.tab_info = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_visual, text="Витрина")
        self.notebook.add(self.tab_conditions, text="Условия")
        self.notebook.add(self.tab_section, text="Таблица")
        self.notebook.add(self.tab_prices, text="Калькулятор")
        self.notebook.add(self.tab_supplies, text="Поставки")
        self.notebook.add(self.tab_info, text="Аудит")

        self._build_visual_tab()
        self._build_conditions_tab()
        self._build_section_tab()
        self._build_prices_tab()
        self._build_supplies_tab()
        self._build_info_tab()

    def _bind_shortcuts(self):
        self.root.bind("<Control-s>", lambda _e: self.save_all())
        self.root.bind("<Control-z>", lambda _e: self.undo())
        self.root.bind("<Control-y>", lambda _e: self.redo())
        self.root.bind("<F5>", lambda _e: self.reload_data())
        self.root.bind("<Control-f>", lambda _e: self._focus_search())

    def _focus_search(self):
        current = self.notebook.select()
        if current == str(self.tab_visual):
            self.visual_search_entry.focus_set()
        elif current == str(self.tab_section):
            self.section_search_entry.focus_set()
        elif current == str(self.tab_prices):
            self.price_search_entry.focus_set()
        else:
            self.visual_search_entry.focus_set()

    def _toggle_sidebar(self):
        try:
            if self.sidebar_visible:
                self.body_paned.forget(self.left_panel)
            else:
                self.body_paned.insert(0, self.left_panel, weight=0)
            self.sidebar_visible = not self.sidebar_visible
            self.root.update_idletasks()
            self._refresh_visual_tab()
            self.status_var.set("Дерево скрыто" if not self.sidebar_visible
                                else "Дерево показано")
        except tk.TclError:
            pass

    # -- data loading ------------------------------------------------------

    def load_data(self):
        self.status_var.set("Загрузка конфигов…")
        self.root.update_idletasks()
        try:
            self.catalog = core.PresetCatalog(self.paths)
            self.catalog.load()
            self.db = core.GamedataDatabase(self.paths)
            self.db.load()
            extra: List[str] = []
            for preset in self.catalog.presets:
                for section in preset.content_sections():
                    extra.extend(preset.entry_map(section.name).keys())
            self.universe = self.db.build_item_universe(extra)
            self.money_profiles = core.load_money_profiles(self.paths)
            self._load_preset_defaults()
            self.price_item = None
            self.visual_conditions.clear()
            self.visual_quantities.clear()
            self.visual_selected_key = None
            self.visual_selected_side = None
            self.preset = None
            self.section_name = None
            self.dirty.clear()
            self.undo_stack.clear()
            self.redo_stack.clear()
            try:
                self.visual_attitude.set(int(float(self.settings.get("attitude", 0) or 0)))
                self.visual_condition.set(int(float(self.settings.get("condition", 100) or 100)))
            except (TypeError, ValueError):
                self.visual_attitude.set(0)
                self.visual_condition.set(100)
            self.refresh_sidebar()
            self._select_first_preset()
            self._restore_visual_sections()
            self._refresh_conditions_tab()
            self._sync_visual_controls()
            self.notebook.select(self.tab_visual)
            self._refresh_price_list()
            self._refresh_info_search_list()
            icon_note = "" if HAS_PIL else " (Pillow не найден: иконки отключены)"
            self.status_var.set(
                f"Готово: {len(self.catalog.presets)} пресетов, "
                f"{len(self.universe)} предметов{icon_note}   •   {self.paths.gamedata}")
        except Exception:
            messagebox.showerror("Ошибка загрузки", traceback.format_exc(), parent=self.root)
            self.status_var.set("Ошибка загрузки — см. диалог")

    def _load_preset_defaults(self):
        # CTradeParameters ctor passes hostile as friend and friendly as enemy.
        self.preset_defaults = {}
        for role, friendly_key, hostile_key in (
                (core.ROLE_BUY, "buy_price_factor_friendly", "buy_price_factor_hostile"),
                (core.ROLE_SELL, "sell_price_factor_friendly", "sell_price_factor_hostile")):
            friendly = self.db.resolve_float("trade", friendly_key)
            hostile = self.db.resolve_float("trade", hostile_key)
            if friendly is None:
                friendly = 1.0
            if hostile is None:
                hostile = 1.0
            self.preset_defaults[role] = (hostile, friendly)

    def _select_first_preset(self):
        if not self.catalog or not self.catalog.presets:
            return
        wanted = self.settings.get("preset")
        first = self.catalog.get(wanted) if wanted else None
        if first is None:
            first = self.catalog.presets[0]
        self.preset = first
        self.preset_title_var.set(first.path.name)
        self._update_usage_text()
        self._sync_visual_controls()
        self.notebook.select(self.tab_visual)

    def _restore_visual_sections(self):
        if not self.preset:
            return
        for role, var, key in (
                (core.ROLE_BUY, self.visual_buy_section_var, "buy_section"),
                (core.ROLE_SELL, self.visual_sell_section_var, "sell_section"),
                (core.ROLE_SUPPLIES, self.visual_supplies_section_var, "supplies_section")):
            value = self.settings.get(key)
            if value and value in self._visual_section_values(role):
                var.set(value)
        self._refresh_visual_tab()

    # -- sidebar -----------------------------------------------------------

    def refresh_sidebar(self, select: Optional[Tuple[str, str, str, Optional[str]]] = None):
        if not self.catalog:
            return
        current = select
        if current is None and self.preset is not None:
            kind = "sec" if self.section_name else "cond"
            current = (kind, self.preset.path.name, self.role, self.section_name)
        self.preset_tree.delete(*self.preset_tree.get_children())
        self._node_info.clear()
        for preset in self.catalog.presets:
            name = preset.path.name
            dirty = " *" if preset.path in self.dirty else ""
            file_iid = f"file:{name}"
            self.preset_tree.insert("", "end", iid=file_iid, text=name + dirty,
                                    open=True, tags=("dirty",) if preset.path in self.dirty else ())
            self._node_info[file_iid] = ("file", name, "", None)

            cond_iid = f"cond:{name}"
            self.preset_tree.insert(file_iid, "end", iid=cond_iid, text="Условия [trader]")
            self._node_info[cond_iid] = ("cond", name, "", None)

            roles = preset.section_roles()
            for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
                targets = []
                for target in preset.role_targets(role):
                    if target not in targets:
                        targets.append(target)
                group_iid = f"group:{name}:{role}"
                self.preset_tree.insert(file_iid, "end", iid=group_iid,
                                        text=f"{core.ROLE_SECTION_TITLES[role]} ({len(targets)})",
                                        open=True)
                self._node_info[group_iid] = ("group", name, role, None)
                for target in targets:
                    section = preset.section(target)
                    count = len(preset.entries(target)) if section else 0
                    missing = "" if section else "  ⚠ нет секции"
                    iid = f"sec:{name}:{role}:{target}"
                    self.preset_tree.insert(group_iid, "end", iid=iid,
                                            text=f"{target}  ({count}){missing}",
                                            tags=(role,))
                    self._node_info[iid] = ("sec", name, role, target)

            unreferenced = [s.name for s in preset.content_sections()
                            if s.name not in roles]
            if unreferenced:
                group_iid = f"group:{name}:other"
                self.preset_tree.insert(file_iid, "end", iid=group_iid,
                                        text=f"Прочие секции ({len(unreferenced)})", open=False)
                self._node_info[group_iid] = ("group", name, "", None)
                for target in unreferenced:
                    iid = f"sec:{name}:{core.ROLE_BUY}:{target}"
                    self.preset_tree.insert(group_iid, "end", iid=iid,
                                            text=f"{target}  ({len(preset.entries(target))})")
                    self._node_info[iid] = ("sec", name, core.ROLE_BUY, target)

        if current:
            kind, name, role, section = current
            if kind == "sec" and section:
                iid = f"sec:{name}:{role}:{section}"
                if not self.preset_tree.exists(iid):
                    for r in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
                        alt = f"sec:{name}:{r}:{section}"
                        if self.preset_tree.exists(alt):
                            iid = alt
                            break
                if self.preset_tree.exists(iid):
                    self.preset_tree.selection_set(iid)
                    self.preset_tree.see(iid)
            elif kind == "cond":
                iid = f"cond:{name}"
                if self.preset_tree.exists(iid):
                    self.preset_tree.selection_set(iid)
                    self.preset_tree.see(iid)

    def on_tree_select(self, _event=None):
        sel = self.preset_tree.selection()
        if not sel:
            return
        info = self._node_info.get(sel[0])
        if not info:
            return
        kind, preset_name, role, section = info
        preset = self.catalog.get(preset_name) if self.catalog else None
        if preset is None:
            return
        if self.preset is not preset:
            self._active_sections.clear()
        self.preset = preset
        self.preset_title_var.set(preset.path.name)
        self._update_usage_text()
        self._sync_visual_controls(refresh=False)
        if kind == "file":
            self._refresh_info_tab()
            self.notebook.select(self.tab_info)
        elif kind == "cond":
            self.notebook.select(self.tab_conditions)
            self._refresh_conditions_tab()
        elif kind == "sec" and section:
            self.section_name = section
            self.role = role or core.ROLE_BUY
            if self.role == core.ROLE_BUY:
                self.visual_buy_section_var.set(section)
            elif self.role == core.ROLE_SELL:
                self.visual_sell_section_var.set(section)
            elif self.role == core.ROLE_SUPPLIES:
                self.visual_supplies_section_var.set(section)
            self.notebook.select(self.tab_section)
            self._refresh_section_tab()
        elif kind == "group":
            pass
        self._refresh_visual_tab()

    def _update_usage_text(self):
        if not self.preset or not self.db:
            return
        usage = self.db.preset_usage.get(self.preset.path.name.lower(), [])
        default_note = ""
        if self.preset.path.name.lower() == "trade_generic.ltx":
            default_note = ("По умолчанию используется ВСЕМИ сталкерами, у которых "
                            "в логике нет строки trade = …\n")
        text = default_note
        if usage:
            text += "Напрямую указан в:\n" + "\n".join(f"  • {u}" for u in usage)
        else:
            text += "Прямых ссылок trade = … не найдено."
        self.usage_text.configure(state="normal")
        self.usage_text.delete("1.0", "end")
        self.usage_text.insert("1.0", text)
        self.usage_text.configure(state="disabled")

    # -- visual trade view ------------------------------------------------

    def _build_visual_tab(self):
        outer = ttk.Frame(self.tab_visual, padding=6)
        outer.pack(fill="both", expand=True)

        header = ttk.LabelFrame(outer, text="Параметры торговли", padding=4)
        header.pack(fill="x")
        top = ttk.Frame(header)
        top.pack(fill="x")

        row0 = ttk.Frame(top)
        row0.pack(fill="x")
        ttk.Label(row0, text="Пресет:").pack(side="left")
        self.visual_preset_combo = ttk.Combobox(
            row0, textvariable=self.visual_preset_var, state="readonly", width=22)
        self.visual_preset_combo.pack(side="left", padx=(2, 10))
        self.visual_preset_combo.bind("<<ComboboxSelected>>",
                                      lambda _e: self._visual_preset_changed())

        ttk.Label(row0, text="Покупает у игрока:").pack(side="left")
        self.visual_buy_combo = ttk.Combobox(
            row0, textvariable=self.visual_buy_section_var, state="readonly", width=34)
        self.visual_buy_combo.pack(side="left", padx=(2, 10))
        self.visual_buy_combo.bind("<<ComboboxSelected>>",
                                   lambda _e: self._visual_sections_changed())

        ttk.Label(row0, text="Предлагает игроку:").pack(side="left")
        self.visual_sell_combo = ttk.Combobox(
            row0, textvariable=self.visual_sell_section_var, state="readonly", width=34)
        self.visual_sell_combo.pack(side="left", padx=(2, 10))
        self.visual_sell_combo.bind("<<ComboboxSelected>>",
                                    lambda _e: self._visual_sections_changed())

        ttk.Button(row0, text="Авто по условиям",
                   command=self._visual_auto_sections).pack(side="left", padx=(4, 0))

        row1 = ttk.Frame(top)
        row1.pack(fill="x", pady=(4, 0))
        ttk.Label(row1, text="Поставки:").pack(side="left")
        self.visual_supplies_combo = ttk.Combobox(
            row1, textvariable=self.visual_supplies_section_var,
            state="readonly", width=30)
        self.visual_supplies_combo.pack(side="left", padx=(2, 12))
        self.visual_supplies_combo.bind("<<ComboboxSelected>>",
                                        lambda _e: self._visual_sections_changed())
        ttk.Label(row1, text="Поиск:").pack(side="left")
        self.visual_search_entry = ttk.Entry(
            row1, textvariable=self.visual_search_var, width=22)
        self.visual_search_entry.pack(side="left", padx=(2, 4))
        self.visual_search_var.trace_add(
            "write", lambda *_a: self._schedule_visual_refresh())
        ttk.Label(row1, text="Категория:").pack(side="left", padx=(8, 0))
        self.visual_category_var = tk.StringVar(value="Все категории")
        self.visual_category_combo = ttk.Combobox(
            row1, textvariable=self.visual_category_var, state="readonly",
            width=18, values=CATEGORIES)
        self.visual_category_combo.pack(side="left", padx=2)
        self.visual_category_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self._schedule_visual_refresh())
        ttk.Button(row1, text="Сброс", command=self._visual_reset_filters).pack(
            side="left", padx=(6, 0))

        row2 = ttk.Frame(top)
        row2.pack(fill="x", pady=(4, 0))
        ttk.Label(row2, text="Отношение NPC → игрок:").pack(side="left")
        ttk.Scale(row2, from_=-1000, to=1000, variable=self.visual_attitude,
                  command=lambda _v: self._schedule_visual_refresh()).pack(
            side="left", fill="x", expand=True, padx=(4, 4))
        ttk.Entry(row2, textvariable=self.visual_attitude, width=7).pack(side="left")
        self.visual_attitude_label = ttk.Label(row2, text="attitude=0 (нейтрал)")
        self.visual_attitude_label.pack(side="left", padx=(6, 0))
        ttk.Button(row2, text="Враг", command=lambda: self.visual_attitude.set(-1000)).pack(
            side="left", padx=(8, 2))
        ttk.Button(row2, text="Нейтрал", command=lambda: self.visual_attitude.set(0)).pack(
            side="left", padx=2)
        ttk.Button(row2, text="Друг", command=lambda: self.visual_attitude.set(1000)).pack(
            side="left", padx=2)

        row3 = ttk.Frame(top)
        row3.pack(fill="x", pady=(4, 0))
        ttk.Label(row3, text="Состояние по умолчанию:").pack(side="left")
        ttk.Scale(row3, from_=0, to=100, variable=self.visual_condition,
                  command=lambda _v: self._schedule_visual_refresh()).pack(
            side="left", fill="x", expand=True, padx=(4, 4))
        ttk.Entry(row3, textvariable=self.visual_condition, width=6).pack(side="left")
        ttk.Button(row3, text="100%", command=lambda: self.visual_condition.set(100)).pack(
            side="left", padx=(8, 2))
        ttk.Button(row3, text="75%", command=lambda: self.visual_condition.set(75)).pack(
            side="left", padx=2)
        ttk.Button(row3, text="50%", command=lambda: self.visual_condition.set(50)).pack(
            side="left", padx=2)
        ttk.Button(row3, text="25%", command=lambda: self.visual_condition.set(25)).pack(
            side="left", padx=2)
        ttk.Label(row3, text="изменение состояния на карточке — только для расчёта",
                  foreground="#777777").pack(side="left", padx=(8, 0))

        legend = ttk.Frame(outer)
        legend.pack(fill="x", pady=(3, 0))
        ttk.Label(legend, text="Рамка:").pack(side="left")
        ttk.Label(legend, text="● в секции", foreground="#4f7a4f").pack(side="left", padx=(4, 8))
        ttk.Label(legend, text="● не указано (defaults 1/1)",
                  foreground="#b08a2e").pack(side="left", padx=(0, 8))
        ttk.Label(legend, text="● NO TRADE / нельзя",
                  foreground="#c0392b").pack(side="left", padx=(0, 8))
        ttk.Label(legend, text="S — есть в поставках",
                  foreground="#4ea1ff").pack(side="left")

        strip = ttk.Frame(outer)
        strip.pack(fill="x", pady=(3, 4))
        ttk.Label(strip, textvariable=self.visual_supplies_summary,
                  wraplength=1100).pack(side="left", fill="x", expand=True)
        ttk.Button(strip, text="Открыть поставки",
                   command=self._visual_open_supplies).pack(side="right")

        panes = ttk.PanedWindow(outer, orient="horizontal")
        panes.pack(fill="both", expand=True)

        left = ttk.Frame(panes)
        panes.add(left, weight=1)
        lh = ttk.Frame(left)
        lh.pack(fill="x")
        ttk.Label(lh, text="Игрок → торговец", style="Role.TLabel").pack(side="left")
        self.visual_left_count = tk.StringVar(value="")
        ttk.Label(lh, textvariable=self.visual_left_count).pack(
            side="left", padx=8, fill="x", expand=True)
        lh2 = ttk.Frame(left)
        lh2.pack(fill="x")
        ttk.Checkbutton(lh2, text="Показать все предметы",
                        variable=self.visual_show_all_left,
                        command=self._schedule_visual_refresh).pack(side="left")
        self.visual_left_canvas = ItemCanvas(
            left, self, "left", lambda k: self._visual_item_clicked(k, "left"))
        self.visual_left_canvas.pack(fill="both", expand=True)
        lf = ttk.Frame(left)
        lf.pack(fill="x", pady=(2, 0))
        ttk.Label(lf, textvariable=self.visual_left_total,
                  style="Role.TLabel").pack(side="left")

        right = ttk.Frame(panes)
        panes.add(right, weight=1)
        rh = ttk.Frame(right)
        rh.pack(fill="x")
        ttk.Label(rh, text="Торговец → игрок", style="Role.TLabel").pack(side="left")
        self.visual_right_count = tk.StringVar(value="")
        ttk.Label(rh, textvariable=self.visual_right_count).pack(
            side="left", padx=8, fill="x", expand=True)
        rh2 = ttk.Frame(right)
        rh2.pack(fill="x")
        ttk.Checkbutton(rh2, text="Только из поставок",
                        variable=self.visual_only_supplies_right,
                        command=self._schedule_visual_refresh).pack(side="left")
        ttk.Checkbutton(rh2, text="Показать все предметы",
                        variable=self.visual_show_all_right,
                        command=self._schedule_visual_refresh).pack(
            side="left", padx=(8, 0))
        self.visual_right_canvas = ItemCanvas(
            right, self, "right", lambda k: self._visual_item_clicked(k, "right"))
        self.visual_right_canvas.pack(fill="both", expand=True)
        rf = ttk.Frame(right)
        rf.pack(fill="x", pady=(2, 0))
        ttk.Label(rf, textvariable=self.visual_right_total,
                  style="Role.TLabel").pack(side="left")

        for var in (self.visual_attitude, self.visual_condition):
            var.trace_add("write", lambda *_a: self._schedule_visual_refresh())

    def _visual_section_values(self, role: str) -> List[str]:
        if not self.preset:
            return []
        values: List[str] = []
        for target in self.preset.role_targets(role):
            if target not in values:
                values.append(target)
        if not values:
            values = [s.name for s in self.preset.content_sections()]
        return values

    def _sync_visual_controls(self, refresh: bool = True):
        if not self.preset or not self.catalog:
            return
        self.visual_preset_combo["values"] = [p.path.name for p in self.catalog.presets]
        self.visual_preset_var.set(self.preset.path.name)
        for role, combo, var in (
                (core.ROLE_BUY, self.visual_buy_combo, self.visual_buy_section_var),
                (core.ROLE_SELL, self.visual_sell_combo, self.visual_sell_section_var),
                (core.ROLE_SUPPLIES, self.visual_supplies_combo,
                 self.visual_supplies_section_var)):
            values = self._visual_section_values(role)
            combo["values"] = values
            current = var.get()
            if current not in values:
                default = self.preset.active_section(role)
                if default not in values:
                    default = values[0] if values else ""
                var.set(default)
        if refresh:
            self._refresh_visual_tab()

    def _visual_preset_changed(self):
        if not self.catalog:
            return
        preset = self.catalog.get(self.visual_preset_var.get())
        if preset is None:
            return
        if self.preset is not preset:
            self._active_sections.clear()
        self.preset = preset
        self.preset_title_var.set(preset.path.name)
        self._update_usage_text()
        self._sync_visual_controls()
        self.section_name = self.visual_sell_section_var.get() or None
        self.role = core.ROLE_SELL
        if self.section_name:
            self._refresh_section_tab()
        self._refresh_conditions_tab()
        self._refresh_info_tab()

    def _visual_sections_changed(self):
        self._refresh_visual_tab()

    def _visual_auto_sections(self):
        if not self.preset:
            return
        used_sim = False
        for role, var in ((core.ROLE_BUY, self.visual_buy_section_var),
                          (core.ROLE_SELL, self.visual_sell_section_var),
                          (core.ROLE_SUPPLIES, self.visual_supplies_section_var)):
            target = self._active_sections.get(role)
            if target:
                used_sim = True
            else:
                target = self.preset.active_section(role)
            if target:
                var.set(target)
        self._refresh_visual_tab()
        self.status_var.set("Секции взяты по условиям"
                            + (" (из симулятора)" if used_sim else " (базовые else-клаузы)"))

    def _visual_reset_filters(self):
        self.visual_search_var.set("")
        self.visual_category_var.set("Все категории")
        self._schedule_visual_refresh()

    def _schedule_visual_refresh(self):
        if self._visual_job:
            try:
                self.root.after_cancel(self._visual_job)
            except tk.TclError:
                pass
        self._visual_job = self.root.after(120, self._refresh_visual_tab)

    def _visual_passes_filter(self, key: str, name: str, category: str) -> bool:
        needle = self.visual_search_var.get().strip().lower()
        if needle and needle not in key.lower() and needle not in name.lower():
            return False
        cat = self.visual_category_var.get()
        if cat and cat != "Все категории" and category != cat:
            return False
        return True

    def _visual_item_data(self, key: str, section: str, role: str,
                          show_all: bool,
                          entry_map: Optional[Dict[str, core.LtxEntry]] = None) -> Optional[dict]:
        if not self.preset or not self.db:
            return None
        name = self.db.item_name(key)
        category = self.db.classify_section(key)
        if not self._visual_passes_filter(key, name, category):
            return None
        if entry_map is None:
            entry_map = self.preset.entry_map(section)
        entry = entry_map.get(key.lower())
        fs = (core.parse_factor_value(entry.value) if entry
              else core.FactorState("absent"))
        untradeable = (not self.db.item_can_trade(key)) or self.db.item_quest(key)
        if untradeable:
            state = "untradeable"
        elif fs.kind in ("disabled", "invalid"):
            state = "disabled"
        elif fs.kind == "explicit":
            state = "explicit"
        else:
            state = "absent"
        if role == core.ROLE_SELL and not show_all and state != "explicit":
            return None
        if role == core.ROLE_BUY and not show_all and fs.kind == "absent":
            return None
        cond = self.visual_conditions.get(key, self.visual_condition.get() / 100.0)
        qty = max(1, int(self.visual_quantities.get(key, 1)))
        cost = self.db.item_cost(key)
        if state in ("explicit", "absent") and cost is not None:
            if fs.kind == "explicit":
                friend, enemy = fs.friend or 0, fs.enemy or 0
            else:
                friend, enemy = self._default_factors(role)
            price = core.compute_price(cost, cond, self.visual_attitude.get(),
                                       friend, enemy, qty).unit_price
        else:
            price = None
        return {
            "key": key, "name": name, "category": category, "cost": cost,
            "price": price, "condition": cond, "quantity": qty,
            "state": state, "untradeable": untradeable,
        }

    def _refresh_visual_tab(self):
        self._visual_job = None
        if not self.preset or not self.db or not self.visual_left_canvas:
            return
        if self.search_var.get() != self.visual_search_var.get():
            self.search_var.set(self.visual_search_var.get())
        attitude = float(self.visual_attitude.get())
        self.visual_attitude_label.configure(
            text=f"attitude={attitude:g} ({core.attitude_name(attitude)})")
        buy_section = self.visual_buy_section_var.get()
        sell_section = self.visual_sell_section_var.get()
        supplies_section = self.visual_supplies_section_var.get()

        supply_map = {}
        if supplies_section:
            for item in self.preset.supply_items(supplies_section):
                supply_map[item.section] = item
        buy_map = self.preset.entry_map(buy_section) if buy_section else {}
        sell_map = self.preset.entry_map(sell_section) if sell_section else {}

        left_items: List[dict] = []
        right_items: List[dict] = []
        for key in self.universe:
            data = self._visual_item_data(key, buy_section, core.ROLE_BUY,
                                          self.visual_show_all_left.get(),
                                          entry_map=buy_map)
            if data is not None:
                data["supply"] = key in supply_map
                left_items.append(data)
            data = self._visual_item_data(
                key, sell_section, core.ROLE_SELL,
                self.visual_show_all_right.get() or self.visual_only_supplies_right.get(),
                entry_map=sell_map)
            if data is not None:
                data["supply"] = key in supply_map
                right_items.append(data)

        if self.visual_only_supplies_right.get():
            right_items = [i for i in right_items if i.get("supply")]

        left_explicit = sum(1 for i in left_items
                            if i["state"] == "explicit" and i["price"] is not None)
        left_absent = sum(1 for i in left_items
                          if i["state"] == "absent" and i["price"] is not None)
        left_no = len(left_items) - left_explicit - left_absent
        left_total = sum((i["price"] or 0) * i["quantity"] for i in left_items)
        right_explicit = sum(1 for i in right_items
                             if i["state"] == "explicit" and i["price"] is not None)
        right_absent = sum(1 for i in right_items
                           if i["state"] == "absent" and i["price"] is not None)
        right_no = len(right_items) - right_explicit - right_absent
        right_total = sum((i["price"] or 0) * i["quantity"] for i in right_items)
        self.visual_left_count.set(
            f"явно: {left_explicit}   по умолчанию: {left_absent}   "
            f"NO TRADE/нельзя: {left_no}   всего: {len(left_items)}")
        self.visual_right_count.set(
            f"явно: {right_explicit}   по умолчанию: {right_absent}   "
            f"NO TRADE/нельзя: {right_no}   всего: {len(right_items)}")
        self.visual_left_total.set(
            f"Сумма закупки по видимым (не фактический инвентарь): {left_total} ₽")
        self.visual_right_total.set(
            f"Сумма ассортимента по видимым: {right_total} ₽   "
            f"(наличие зависит от поставок/бартера)")

        self.visual_left_canvas.set_data(
            left_items,
            self.visual_selected_key if self.visual_selected_side == "left" else None)
        self.visual_right_canvas.set_data(
            right_items,
            self.visual_selected_key if self.visual_selected_side == "right" else None)

        if supplies_section:
            items = self.preset.supply_items(supplies_section)
            expected = sum(i.expected for i in items if not i.error)
            value = sum(i.expected * (self.db.item_cost(i.section) or 0)
                        for i in items if not i.error)
            self.visual_supplies_summary.set(
                f"Поставки [{supplies_section}]: {len(items)} позиций, "
                f"ожидаемо {expected:.1f} шт, ~{value:.0f} ₽. "
                "S — предмет есть в этой поставке; фактическое наличие — после рестока.")
        else:
            self.visual_supplies_summary.set("У пресета нет buy_supplies.")

    def _visual_item_clicked(self, key: str, side: str):
        if not self.preset or not self.db:
            return
        self.visual_selected_key = key
        self.visual_selected_side = side
        self._refresh_visual_tab()
        VisualItemDialog(self, key, side)

    def _visual_open_supplies(self):
        section = self.visual_supplies_section_var.get()
        if not section:
            return
        self._active_sections[core.ROLE_SUPPLIES] = section
        self.section_name = section
        self.role = core.ROLE_SUPPLIES
        self.notebook.select(self.tab_supplies)
        self._refresh_supplies_tab()

    # -- conditions tab ----------------------------------------------------

    def _build_conditions_tab(self):
        self.cond_summary_var = tk.StringVar(value="Симулятор: ещё не запускался")
        summary = ttk.Frame(self.tab_conditions, padding=(8, 4))
        summary.pack(side="bottom", fill="x")
        ttk.Label(summary, textvariable=self.cond_summary_var,
                  wraplength=1200).pack(anchor="w")

        scroll = ScrollableFrame(self.tab_conditions)
        scroll.pack(fill="both", expand=True)
        outer = ttk.Frame(scroll.inner, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, textvariable=self.preset_title_var,
                  style="Role.TLabel").pack(anchor="w")

        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            frame = ttk.LabelFrame(outer, text=core.ROLE_TITLES[role], padding=6)
            frame.pack(fill="x", pady=(6, 0))

            text = tk.Text(frame, height=2, wrap="word", font=("Consolas", 9))
            text.pack(fill="x")
            self.cond_texts[role] = text

            buttons = ttk.Frame(frame)
            buttons.pack(fill="x", pady=(3, 0))
            ttk.Button(buttons, text="Применить",
                       command=lambda r=role: self.apply_conditions(r)).pack(side="left")
            ttk.Button(buttons, text="Удалить строку",
                       command=lambda r=role: self.remove_condition_line(r)).pack(side="left", padx=6)
            ttk.Button(buttons, text="Загрузить в симулятор",
                       command=lambda r=role: self.load_infos_from_role(r)).pack(side="left")
            ttk.Label(buttons, text="Порядок клауз = приоритет; первая совпавшая побеждает.").pack(side="right")

            columns = ("n", "checks", "sets", "target", "status")
            tree = ttk.Treeview(frame, columns=columns, show="headings", height=4)
            for col, title, width in (("n", "#", 34), ("checks", "Условия", 330),
                                      ("sets", "%…% эффекты", 200),
                                      ("target", "Секция", 260),
                                      ("status", "Статус", 120)):
                tree.heading(col, text=title)
                tree.column(col, width=width, anchor="w")
            tree.pack(fill="x", pady=(4, 0))
            tree.tag_configure("error", foreground="#b00020")
            tree.tag_configure("warn", foreground="#9a6400")
            self.cond_trees[role] = tree

        sim = ttk.LabelFrame(outer, text="Симулятор condlist", padding=6)
        sim.pack(fill="both", expand=True, pady=(8, 0))

        top = ttk.Frame(sim)
        top.pack(fill="x")
        ttk.Label(top, text="Актор community:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(top, textvariable=self.sim_actor_comm_var, width=18,
                     values=("actor", "actor_dolg", "actor_freedom", "actor_killer")).grid(
            row=0, column=1, padx=4, sticky="w")
        ttk.Label(top, text="Время:").grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Combobox(top, textvariable=self.sim_day_var, width=22,
                     values=("День (06:00–21:00)", "Ночь (21:00–06:00)")).grid(
            row=0, column=3, padx=4, sticky="w")
        ttk.Label(top, text="Уровень:").grid(row=0, column=4, sticky="w", padx=(12, 0))
        ttk.Entry(top, textvariable=self.sim_level_var, width=18).grid(
            row=0, column=5, padx=4, sticky="w")

        ttk.Label(top, text="NPC community:").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(top, textvariable=self.sim_npc_comm_var, width=18).grid(
            row=1, column=1, padx=4, sticky="w", pady=(4, 0))
        ttk.Label(top, text="NPC rank:").grid(row=1, column=2, sticky="w", padx=(12, 0), pady=(4, 0))
        ttk.Entry(top, textvariable=self.sim_npc_rank_var, width=18).grid(
            row=1, column=3, padx=4, sticky="w", pady=(4, 0))
        ttk.Label(top, text="NPC profile:").grid(row=1, column=4, sticky="w", padx=(12, 0), pady=(4, 0))
        ttk.Entry(top, textvariable=self.sim_npc_profile_var, width=24).grid(
            row=1, column=5, padx=4, sticky="w", pady=(4, 0))

        ttk.Label(top, text="Дистанция:").grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Spinbox(top, from_=0, to=500, textvariable=self.sim_dist_var, width=8).grid(
            row=2, column=1, padx=4, sticky="w", pady=(4, 0))
        ttk.Checkbutton(top, text="=trade_exchanged", variable=self.sim_trade_exchanged_var).grid(
            row=2, column=2, columnspan=2, sticky="w", padx=(12, 0), pady=(4, 0))
        ttk.Checkbutton(top, text="=trading", variable=self.sim_trading_var).grid(
            row=2, column=4, sticky="w", padx=(12, 0), pady=(4, 0))
        ttk.Label(top, text="seed:").grid(row=2, column=5, sticky="e", padx=(12, 0), pady=(4, 0))
        ttk.Spinbox(top, from_=0, to=999999, textvariable=self.sim_seed_var, width=10).grid(
            row=2, column=6, padx=4, sticky="w", pady=(4, 0))

        lists = ttk.Frame(sim)

        actions = ttk.Frame(sim)
        actions.pack(fill="x", pady=(6, 0))
        ttk.Button(actions, text="Симулировать", command=self.simulate_conditions).pack(side="left")
        ttk.Button(actions, text="Загрузить все инфопорции из файла",
                   command=self.load_all_cond_infos).pack(side="left", padx=6)
        ttk.Button(actions, text="Пересоздать seed",
                   command=self.reroll_seed).pack(side="left")
        ttk.Label(actions, text="Неизвестные =func() считаются false; инфопорции — вручную.",
                  foreground="#666666").pack(side="right")

        results = ttk.Frame(sim)
        results.pack(fill="x", pady=(6, 0))
        for i, role in enumerate((core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES)):
            var = tk.StringVar(value="—")
            self.cond_result_vars[role] = var
            ttk.Label(results, text=core.ROLE_SECTION_TITLES[role] + ":",
                      style="Role.TLabel").grid(row=i, column=0, sticky="nw", pady=2)
            ttk.Label(results, textvariable=var,
                      wraplength=1150).grid(row=i, column=1, sticky="w", padx=(6, 0), pady=2)

        lists.pack(fill="both", expand=True, pady=(6, 0))
        info_frame = ttk.LabelFrame(lists, text="Инфопорции для проверки", padding=4)
        info_frame.pack(side="left", fill="both", expand=True)
        search_row = ttk.Frame(info_frame)
        search_row.pack(fill="x")
        ttk.Entry(search_row, textvariable=self.sim_info_search_var).pack(side="left", fill="x", expand=True)
        ttk.Button(search_row, text="+", width=3,
                   command=self.add_sim_info).pack(side="left", padx=(4, 0))
        self.sim_info_list = tk.Listbox(info_frame, height=5, exportselection=False)
        self.sim_info_list.pack(fill="both", expand=True, pady=(4, 0))
        self.sim_info_list.bind("<Double-Button-1>", lambda _e: self.add_sim_info())
        self.sim_info_search_var.trace_add(
            "write", lambda *_a: self._refresh_info_search_list())

        active_frame = ttk.LabelFrame(lists, text="Активные инфопорции", padding=4)
        active_frame.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.sim_active_list = tk.Listbox(active_frame, height=5, exportselection=False)
        self.sim_active_list.pack(fill="both", expand=True)
        self.sim_active_list.bind("<Double-Button-1>", lambda _e: self.remove_sim_info())
        row = ttk.Frame(active_frame)
        row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="Очистить", command=self.clear_sim_infos).pack(side="left")
        ttk.Button(row, text="Удалить", command=self.remove_sim_info).pack(side="left", padx=4)
        ttk.Label(row, text="=actor_has_item:").pack(side="left", padx=(8, 2))
        ttk.Entry(row, textvariable=self.sim_actor_item_var, width=14).pack(side="left")

        self._refresh_info_search_list()

    def _refresh_info_search_list(self):
        if not self.sim_info_list or not self.db:
            return
        needle = self.sim_info_search_var.get().strip().lower()
        self.sim_info_list.delete(0, "end")
        shown = 0
        for ident in sorted(self.db.info_portions):
            if needle and needle not in ident.lower():
                continue
            text = self.db.info_portions.get(ident, "")
            display = f"{ident}" + (f"  —  {text}" if text else "")
            self.sim_info_list.insert("end", display)
            shown += 1
            if shown >= 300:
                break
        self._sim_info_filtered = [i for i in sorted(self.db.info_portions)
                                   if not needle or needle in i.lower()][:300]

    def add_sim_info(self):
        if not self.sim_info_list:
            return
        sel = self.sim_info_list.curselection()
        if not sel:
            return
        ident = self._sim_info_filtered[sel[0]]
        if ident not in self.sim_active_infos:
            self.sim_active_infos.append(ident)
            self._refresh_active_infos()

    def remove_sim_info(self):
        if not self.sim_active_list:
            return
        sel = self.sim_active_list.curselection()
        if not sel:
            return
        del self.sim_active_infos[sel[0]]
        self._refresh_active_infos()

    def clear_sim_infos(self):
        self.sim_active_infos.clear()
        self._refresh_active_infos()

    def _refresh_active_infos(self):
        if not self.sim_active_list:
            return
        self.sim_active_list.delete(0, "end")
        for ident in sorted(self.sim_active_infos):
            self.sim_active_list.insert("end", ident)

    def load_infos_from_role(self, role: str):
        if not self.preset:
            return
        for clause in self.preset.condlist(role):
            for infop in clause.checks + clause.sets:
                if infop.kind == "info" and infop.name not in self.sim_active_infos:
                    self.sim_active_infos.append(infop.name)
        self._refresh_active_infos()

    def load_all_cond_infos(self):
        if not self.preset:
            return
        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            for clause in self.preset.condlist(role):
                for infop in clause.checks + clause.sets:
                    if infop.kind == "info" and infop.name not in self.sim_active_infos:
                        self.sim_active_infos.append(infop.name)
        self._refresh_active_infos()

    def reroll_seed(self):
        self.sim_seed_var.set(random.randint(0, 999999))
        self.simulate_conditions()

    def simulate_conditions(self):
        if not self.preset:
            return
        state = core.SimState(
            infos=set(self.sim_active_infos),
            actor_community=self.sim_actor_comm_var.get().strip() or "actor",
            is_day=self.sim_day_var.get().startswith("День"),
            level=self.sim_level_var.get().strip(),
            npc_community=self.sim_npc_comm_var.get().strip(),
            npc_rank=self.sim_npc_rank_var.get().strip(),
            npc_profile=self.sim_npc_profile_var.get().strip(),
            dist_to_actor=self.sim_dist_var.get(),
            actor_items={self.sim_actor_item_var.get().strip()} if self.sim_actor_item_var.get().strip() else set(),
            trade_exchanged=self.sim_trade_exchanged_var.get(),
            trading=self.sim_trading_var.get(),
            seed=self.sim_seed_var.get(),
        )
        self.sim_state = state
        unknown: List[str] = []
        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            state.reroll(self.sim_seed_var.get())
            clauses = self.preset.condlist(role)
            result = core.evaluate_condlist(clauses, state)
            self._active_sections[role] = result.target
            unknown.extend(result.unknown_functions)
            if result.target is None:
                text = "❌ нет совпадения → nil"
            else:
                text = f"{result.target}  (клауза {result.clause.index if result.clause else '?'}"
                if result.clause and result.clause.checks:
                    text += f": {result.clause.checks_text()}"
                text += ")"
            if result.applied_sets:
                effects = ", ".join(x.describe() for x in result.applied_sets)
                text += f"  |  %эффекты: {effects}"
            if result.notes:
                text += "  |  " + "; ".join(result.notes[:2])
            self.cond_result_vars[role].set(text)
        if unknown:
            self.status_var.set("Симуляция: неизвестные функции " + ", ".join(sorted(set(unknown))))
        else:
            self.status_var.set("Симуляция выполнена")
        summary = []
        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            target = self._active_sections.get(role)
            summary.append(f"{core.ROLE_SECTION_TITLES[role]}: {target or 'nil'}")
        self.cond_summary_var.set("   |   ".join(summary))
        # refresh section badges
        self._refresh_conditions_tab(refill_text=False)
        if self.section_name:
            self._refresh_section_tab(repopulate=False)
        self._refresh_info_tab()

    def apply_conditions(self, role: str):
        if not self.preset:
            return
        text_widget = self.cond_texts[role]
        source = text_widget.get("1.0", "end").strip()
        key = {core.ROLE_BUY: "buy_condition", core.ROLE_SELL: "sell_condition",
               core.ROLE_SUPPLIES: "buy_supplies"}[role]
        if not source:
            if role == core.ROLE_SUPPLIES:
                self.push_undo(self.preset)
                self.preset.doc.remove_entry("trader", key)
                self._mark_dirty(self.preset)
                self._refresh_conditions_tab()
                return
            messagebox.showerror("Ошибка", f"{key} не может быть пустым", parent=self.root)
            return
        self.push_undo(self.preset)
        self.preset.set_condlist(role, source)
        self._mark_dirty(self.preset)
        self._refresh_conditions_tab()
        self.status_var.set(f"{key} обновлён")

    def remove_condition_line(self, role: str):
        if not self.preset:
            return
        key = {core.ROLE_BUY: "buy_condition", core.ROLE_SELL: "sell_condition",
               core.ROLE_SUPPLIES: "buy_supplies"}[role]
        if not messagebox.askyesno("Удалить строку",
                                   f"Удалить {key} из [trader]? "
                                   "Для buy_supplies это отключит поставки.", parent=self.root):
            return
        self.push_undo(self.preset)
        self.preset.doc.remove_entry("trader", key)
        self._mark_dirty(self.preset)
        self._refresh_conditions_tab()

    def _refresh_conditions_tab(self, refill_text: bool = True):
        if not self.preset:
            return
        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            src = {core.ROLE_BUY: self.preset.buy_condition_src,
                   core.ROLE_SELL: self.preset.sell_condition_src,
                   core.ROLE_SUPPLIES: self.preset.buy_supplies_src}[role] or ""
            if refill_text:
                text = self.cond_texts[role]
                text.delete("1.0", "end")
                text.insert("1.0", src)
            tree = self.cond_trees[role]
            tree.delete(*tree.get_children())
            clauses = self.preset.condlist(role)
            for clause in clauses:
                status = "ok"
                tags = ()
                if clause.error:
                    status = "ОШИБКА"
                    tags = ("error",)
                elif clause.target_is_never:
                    status = "never → nil"
                    tags = ("warn",)
                elif not self.preset.section(clause.target):
                    status = "нет секции"
                    tags = ("error",)
                active = self._active_sections.get(role)
                if active and active == clause.target:
                    status = "АКТИВНА"
                tree.insert("", "end", values=(clause.index, clause.checks_text(),
                                               clause.sets_text(), clause.target, status),
                            tags=tags)
            if role not in self._active_sections:
                self.cond_result_vars[role].set(
                    f"базовая секция: {core.base_section(clauses) or '—'}")
        self.preset_title_var.set(self.preset.path.name)

    # -- section tab -------------------------------------------------------

    def _build_section_tab(self):
        outer = ttk.Frame(self.tab_section, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, textvariable=self.section_title_var,
                  style="Role.TLabel").pack(anchor="w")

        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(4, 4))
        ttk.Label(toolbar, text="Фильтр:").pack(side="left")
        search = ttk.Entry(toolbar, textvariable=self.search_var, width=24)
        self.section_search_entry = search
        search.pack(side="left", padx=4)
        search.bind("<KeyRelease>", lambda _e: self._schedule_search())
        ttk.Combobox(toolbar, textvariable=self.category_var, width=18,
                     values=CATEGORIES).pack(side="left", padx=4)
        ttk.Combobox(toolbar, textvariable=self.state_filter_var, width=18,
                     values=("Все", "В списке", "Включён", "NO TRADE", "Отсутствует")).pack(
            side="left", padx=4)
        ttk.Checkbutton(toolbar, text="Показывать отсутствующие",
                        variable=self.show_absent_var,
                        command=self._refresh_section_tab).pack(side="left", padx=4)
        ttk.Checkbutton(toolbar, text="Иконки", variable=self.show_icons_var,
                        command=self._refresh_section_tab).pack(side="left", padx=4)

        action_bar = ttk.Frame(outer)
        action_bar.pack(fill="x", pady=(0, 4))
        ttk.Button(action_bar, text="Включить выбранные",
                   command=self.enable_selected).pack(side="left")
        ttk.Button(action_bar, text="NO TRADE",
                   command=self.disable_selected).pack(side="left", padx=4)
        ttk.Button(action_bar, text="Удалить строки",
                   command=self.remove_selected).pack(side="left")
        ttk.Button(action_bar, text="Факторы…",
                   command=self.bulk_factors).pack(side="left", padx=(12, 0))
        ttk.Button(action_bar, text="Умножить…",
                   command=self.bulk_multiply).pack(side="left", padx=4)
        ttk.Button(action_bar, text="Добавить предмет…",
                   command=self.add_item_dialog).pack(side="left", padx=(12, 0))
        ttk.Label(action_bar, text="Копировать из:").pack(side="left", padx=(16, 2))
        self.copy_source_var = tk.StringVar()
        self.copy_source_combo = ttk.Combobox(action_bar, textvariable=self.copy_source_var,
                                              width=24, state="readonly")
        self.copy_source_combo.pack(side="left")
        ttk.Button(action_bar, text="Копировать",
                   command=self.copy_from_section).pack(side="left", padx=4)

        body = ttk.PanedWindow(outer, orient="horizontal")
        body.pack(fill="both", expand=True)

        table_frame = ttk.Frame(body)
        body.add(table_frame, weight=1)
        columns = ("section", "category", "cost", "state", "friend", "enemy",
                   "count", "prob", "expected", "flags", "price")
        self.section_tree = ttk.Treeview(table_frame, columns=columns,
                                         show="tree headings", selectmode="extended")
        headings = {
            "section": ("Секция", 160), "category": ("Категория", 90),
            "cost": ("cost", 50), "state": ("Статус", 95),
            "friend": ("friend", 55), "enemy": ("enemy", 55),
            "count": ("count", 50), "prob": ("prob", 50),
            "expected": ("ожид.", 55), "flags": ("Флаги", 85),
            "price": ("Цена, ₽", 65),
        }
        for col, (title, width) in headings.items():
            self.section_tree.heading(col, text=title)
            self.section_tree.column(col, width=width,
                                     anchor="e" if col in ("cost", "friend", "enemy", "count",
                                                           "prob", "expected", "price") else "w")
        self.section_tree.column("#0", width=210, anchor="w")
        self.section_tree.heading("#0", text="Предмет")
        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.section_tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.section_tree.xview)
        self.section_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.section_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.section_tree.bind("<<TreeviewSelect>>", lambda _e: self._refresh_details())
        self.section_tree.tag_configure("disabled", foreground="#777777")
        self.section_tree.tag_configure("absent", foreground="#999999")
        self.section_tree.tag_configure("error", foreground="#b00020")
        self.section_tree.tag_configure("warn", foreground="#9a6400")

        details = ttk.Frame(body, width=310)
        details.pack_propagate(False)
        body.add(details, weight=0)
        self.detail_icon_label = ttk.Label(details)
        self.detail_icon_label.pack(anchor="w", pady=(0, 4))
        ttk.Label(details, textvariable=self.detail_name_var,
                  style="Role.TLabel", wraplength=320).pack(anchor="w")
        ttk.Label(details, textvariable=self.detail_section_var,
                  font=("Consolas", 9)).pack(anchor="w")
        ttk.Label(details, textvariable=self.detail_meta_var,
                  wraplength=320).pack(anchor="w", pady=(2, 0))
        ttk.Label(details, textvariable=self.detail_flags_var,
                  wraplength=320).pack(anchor="w")
        ttk.Label(details, textvariable=self.detail_multi_var,
                  foreground="#9a6400").pack(anchor="w", pady=(2, 0))
        ttk.Label(details, textvariable=self.detail_price_var,
                  style="Price.TLabel").pack(anchor="w", pady=(6, 4))

        self.detail_forms = ttk.Frame(details)
        self.detail_forms.pack(fill="x", pady=(2, 0))

        self.factor_frame = ttk.LabelFrame(self.detail_forms, text="Факторы (friend, enemy)", padding=6)
        self.factor_frame.pack(fill="x", pady=(2, 0))
        row = ttk.Frame(self.factor_frame)
        row.pack(fill="x")
        ttk.Radiobutton(row, text="В списке", variable=self.detail_state_var,
                        value="explicit").pack(side="left")
        ttk.Radiobutton(row, text="NO TRADE", variable=self.detail_state_var,
                        value="disabled").pack(side="left", padx=8)
        row2 = ttk.Frame(self.factor_frame)
        row2.pack(fill="x", pady=(4, 0))
        ttk.Label(row2, text="friend:").pack(side="left")
        ttk.Entry(row2, textvariable=self.detail_friend_var, width=9).pack(side="left", padx=4)
        ttk.Label(row2, text="enemy:").pack(side="left")
        ttk.Entry(row2, textvariable=self.detail_enemy_var, width=9).pack(side="left", padx=4)
        ttk.Button(self.factor_frame, text="Применить",
                   command=self.apply_detail).pack(anchor="w", pady=(6, 0))

        self.supply_frame = ttk.LabelFrame(self.detail_forms, text="Поставка (count, probability)", padding=6)
        row3 = ttk.Frame(self.supply_frame)
        row3.pack(fill="x")
        ttk.Label(row3, text="count:").pack(side="left")
        ttk.Entry(row3, textvariable=self.detail_count_var, width=8).pack(side="left", padx=4)
        ttk.Label(row3, text="prob:").pack(side="left")
        ttk.Entry(row3, textvariable=self.detail_prob_var, width=8).pack(side="left", padx=4)
        ttk.Button(self.supply_frame, text="Применить",
                   command=self.apply_detail).pack(anchor="w", pady=(6, 0))

        buttons = ttk.Frame(details)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Удалить из секции",
                   command=self.remove_selected).pack(side="left")
        ttk.Button(buttons, text="Добавить…",
                   command=self.add_item_dialog).pack(side="left", padx=4)

        self.section_notice = ttk.Label(details, text="", foreground="#9a6400",
                                        wraplength=320)
        self.section_notice.pack(anchor="w", pady=(8, 0))
        ttk.Label(details, textvariable=self.supply_totals_var,
                  wraplength=320).pack(anchor="w", pady=(4, 0))

    def _set_section_columns(self, role: str):
        if role == core.ROLE_SUPPLIES:
            display = ("section", "category", "cost", "count", "prob", "expected", "flags", "price")
            self.section_tree.heading("price", text="Ожид. ₽")
        else:
            display = ("section", "category", "cost", "state", "friend", "enemy", "flags", "price")
            self.section_tree.heading("price", text="Цена, ₽")
        self.section_tree["displaycolumns"] = display

    def _refresh_section_tab(self, repopulate: bool = True):
        if not self.preset or not self.section_name:
            return
        self._set_section_columns(self.role)
        self.section_title_var.set(
            f"{self.preset.path.name}  →  [{self.section_name}]  "
            f"({core.ROLE_SECTION_TITLES.get(self.role, self.role)})")
        roles = self.preset.section_roles().get(self.section_name, [])
        if self.role not in roles:
            roles_note = f"Секция не привязана к роли {self.role}. Роли: {', '.join(roles) or '—'}"
        else:
            roles_note = "Роли: " + ", ".join(core.ROLE_SECTION_TITLES[r] for r in roles)
        active = self._active_sections.get(self.role)
        if active is not None and active != self.section_name:
            self.section_notice.configure(
                text=f"⚠ При текущих условиях симулятора активна другая секция: {active}")
        elif active is None:
            self.section_notice.configure(text="⚠ Симулятор ещё не запускался")
        else:
            self.section_notice.configure(text="✔ Секция активна при текущих условиях")
        self.section_notice.configure(text=self.section_notice.cget("text") + "\n" + roles_note)

        self.copy_source_combo["values"] = [""] + [s.name for s in self.preset.content_sections()]

        if self.role == core.ROLE_SUPPLIES:
            self.factor_frame.pack_forget()
            self.supply_frame.pack(fill="x")
        else:
            self.supply_frame.pack_forget()
            self.factor_frame.pack(fill="x")
        if repopulate:
            self._populate_section_table()
        self._refresh_details()

    def _item_display(self, section: str) -> Tuple[str, str, Optional[int], str]:
        if not self.db:
            return section, "Прочее", None, ""
        return (self.db.item_name(section), self.db.classify_section(section),
                self.db.item_cost(section), self.db.item_class(section))

    def _default_factors(self, role: str) -> Tuple[float, float]:
        return self.preset_defaults.get(role, (1.0, 1.0))

    def _price_for_role(self, item: str, role: str) -> Optional[int]:
        if not self.preset:
            return None
        cost = self.db.item_cost(item) if self.db else None
        if cost is None:
            return None
        section = self._active_sections.get(role) or self.preset.active_section(role)
        if not section:
            return None
        state = self.preset.factor_state(section, item)
        if state.kind == "disabled":
            return None
        if state.kind == "explicit":
            friend, enemy = state.friend or 0, state.enemy or 0
        elif state.kind == "invalid":
            return None
        else:
            friend, enemy = self._default_factors(role)
        return core.compute_price(
            cost, self.ref_condition.get() / 100.0, self.ref_attitude.get(),
            friend, enemy, 1).unit_price

    def _passes_filters(self, key: str, name: str, category: str, state: str) -> bool:
        needle = self.search_var.get().strip().lower()
        if needle and needle not in key.lower() and needle not in name.lower():
            return False
        cat = self.category_var.get()
        if cat and cat != "Все категории" and category != cat:
            return False
        flt = self.state_filter_var.get()
        if flt == "Все":
            return True
        if flt == "В списке":
            return state in ("explicit", "disabled", "invalid")
        if flt == "Включён":
            return state == "explicit"
        if flt == "NO TRADE":
            return state == "disabled"
        if flt == "Отсутствует":
            return state == "absent"
        return True

    def _populate_section_table(self):
        tree = self.section_tree
        tree.delete(*tree.get_children())
        self._row_keys.clear()
        if not self.preset or not self.section_name or not self.db:
            return
        section = self.section_name
        self._icon_refs.clear()
        count_rows = 0

        if self.role == core.ROLE_SUPPLIES:
            items = self.preset.supply_items(section)
            if self.search_var.get().strip():
                needle = self.search_var.get().strip().lower()
                items = [i for i in items if needle in i.section.lower()
                         or needle in self.db.item_name(i.section).lower()]
            total_expected = 0.0
            total_value = 0.0
            total_any = 0.0
            for item in items:
                name, category, cost, _cls = self._item_display(item.section)
                expected_value = item.expected * (cost or 0)
                total_expected += item.expected
                total_value += expected_value
                total_any += item.p_at_least_one
                price = f"{expected_value:.0f}"
                flags = "ОШИБКА: " + item.error if item.error else self._flags_text(item.section)
                tags = ("error",) if item.error else ()
                iid = tree.insert("", "end", text=name, values=(
                    item.section, category, cost if cost is not None else "—",
                    item.count, f"{item.probability:g}", f"{item.expected:.2f}",
                    flags, price), tags=tags)
                self._row_keys[iid] = item.section
                count_rows += 1
                if self.show_icons_var.get() and HAS_PIL:
                    rect = self.db.item_icon_rect(item.section)
                    if rect:
                        photo = self.icons.get(item.section, 18, rect)
                        self._icon_refs.append(photo)
                        tree.item(iid, image=photo)
            self.supply_totals_var.set(
                f"Строк: {count_rows}\nОжидаемое количество: {total_expected:.2f}\n"
                f"Ожидаемая стоимость: {total_value:.0f} ₽\n"
                f"Сумма P(≥1): {total_any:.2f}")
            return

        entry_map = self.preset.entry_map(section)
        keys = list(entry_map.keys())
        if self.show_absent_var.get():
            keys = list(dict.fromkeys(keys + self.universe))
        default_friend, default_enemy = self._default_factors(self.role)
        list_price_total = 0
        for key in keys:
            name, category, cost, _cls = self._item_display(key)
            entry = entry_map.get(key)
            if entry is None:
                state = "absent"
                state_text = f"по умолч. ({core.fmt_num(default_friend)}/{core.fmt_num(default_enemy)})"
                friend_text = core.fmt_num(default_friend)
                enemy_text = core.fmt_num(default_enemy)
                tags = ("absent",)
                friend_num, enemy_num = default_friend, default_enemy
            else:
                fs = core.parse_factor_value(entry.value)
                if fs.kind == "disabled":
                    state = "disabled"
                    state_text = "NO TRADE"
                    friend_text = enemy_text = "—"
                    tags = ("disabled",)
                    friend_num = enemy_num = None
                elif fs.kind == "explicit":
                    state = "explicit"
                    state_text = "в списке"
                    friend_text = core.fmt_num(fs.friend or 0)
                    enemy_text = core.fmt_num(fs.enemy or 0)
                    tags = ()
                    friend_num, enemy_num = fs.friend or 0, fs.enemy or 0
                else:
                    state = "invalid"
                    state_text = "ОШИБКА"
                    friend_text = enemy_text = "—"
                    tags = ("error",)
                    friend_num = enemy_num = None
            if not self._passes_filters(key, name, category, state):
                continue
            price_text = "—"
            if cost is not None and friend_num is not None and enemy_num is not None:
                price = core.compute_price(cost, self.ref_condition.get() / 100.0,
                                           self.ref_attitude.get(), friend_num, enemy_num).unit_price
                price_text = str(price)
                list_price_total += price
            iid = tree.insert("", "end", text=name, values=(
                key, category, cost if cost is not None else "—",
                state_text, friend_text, enemy_text,
                self._flags_text(key), price_text), tags=tags)
            self._row_keys[iid] = key
            count_rows += 1
            if self.show_icons_var.get() and HAS_PIL:
                rect = self.db.item_icon_rect(key)
                if rect:
                    photo = self.icons.get(key, 18, rect)
                    self._icon_refs.append(photo)
                    tree.item(iid, image=photo)
        self.supply_totals_var.set(
            f"Строк: {count_rows}\nСумма цен (1шт): {list_price_total} ₽\n"
            f"Ссылка: attitude={self.ref_attitude.get():g}, "
            f"condition={self.ref_condition.get():g}%")
        self._refresh_details()

    def _flags_text(self, section: str) -> str:
        if not self.db:
            return ""
        flags = []
        if not self.db.item_can_trade(section):
            flags.append("can_trade=false")
        if self.db.item_quest(section):
            flags.append("quest")
        if self.db.item_cost(section) is None:
            flags.append("no cost")
        return ", ".join(flags)

    # -- details -----------------------------------------------------------

    def _selected_keys(self) -> List[str]:
        return [self._row_keys[i] for i in self.section_tree.selection() if i in self._row_keys]

    def _refresh_details(self):
        if not self.preset:
            return
        keys = self._selected_keys()
        if not keys:
            self.detail_name_var.set("—")
            self.detail_section_var.set("")
            self.detail_meta_var.set("")
            self.detail_flags_var.set("")
            self.detail_multi_var.set("")
            self.detail_price_var.set("")
            self.detail_icon_label.configure(image="")
            return
        key = keys[0]
        name, category, cost, cls = self._item_display(key)
        self.detail_name_var.set(name)
        self.detail_section_var.set(key)
        self.detail_meta_var.set(
            f"Категория: {category}   class: {cls or '—'}   cost: "
            f"{cost if cost is not None else '—'}")
        self.detail_flags_var.set(self._flags_text(key) or "флаги: ок")
        self.detail_multi_var.set(f"Выбрано: {len(keys)}" if len(keys) > 1 else "")
        icon = self.icons.get(key, 96, self.db.item_icon_rect(key)) if self.db else self.icons.placeholder(96)
        self._icon_refs.append(icon)
        self.detail_icon_label.configure(image=icon)

        buy = self._price_for_role(key, core.ROLE_BUY)
        sell = self._price_for_role(key, core.ROLE_SELL)
        parts = []
        parts.append(f"NPC купит: {buy} ₽" if buy is not None else "NPC купит: —")
        parts.append(f"NPC продаст: {sell} ₽" if sell is not None else "NPC продаст: —")
        qty = max(1, int(self.ref_quantity.get()))
        if buy is not None:
            parts.append(f"за {qty} шт: {buy * qty} ₽")
        self.detail_price_var.set("   |   ".join(parts))

        if self.role == core.ROLE_SUPPLIES:
            item = next((i for i in self.preset.supply_items(self.section_name or "")
                         if i.section == key), None)
            if item:
                self.detail_count_var.set(str(item.count))
                self.detail_prob_var.set(core.fmt_num(item.probability))
        else:
            state = self.preset.factor_state(self.section_name or "", key)
            if state.kind == "explicit":
                self.detail_state_var.set("explicit")
                self.detail_friend_var.set(core.fmt_num(state.friend or 0))
                self.detail_enemy_var.set(core.fmt_num(state.enemy or 0))
            elif state.kind == "disabled":
                self.detail_state_var.set("disabled")
            elif state.kind == "absent":
                self.detail_state_var.set("explicit")
                f, e = self._default_factors(self.role)
                self.detail_friend_var.set(core.fmt_num(f))
                self.detail_enemy_var.set(core.fmt_num(e))
            else:
                self.detail_state_var.set("explicit")

    def apply_detail(self):
        if not self.preset or not self.section_name:
            return
        keys = self._selected_keys()
        if not keys:
            messagebox.showinfo("Нет выбора", "Выберите строку в таблице", parent=self.root)
            return
        if len(keys) > 1:
            if not messagebox.askyesno("Несколько строк",
                                       f"Применить изменения к {len(keys)} строкам?",
                                       parent=self.root):
                return
        self.push_undo(self.preset)
        changed = False
        if self.role == core.ROLE_SUPPLIES:
            try:
                count = int(float(self.detail_count_var.get().strip().replace(",", ".")))
                prob = float(self.detail_prob_var.get().strip().replace(",", "."))
            except ValueError:
                messagebox.showerror("Ошибка", "count/prob должны быть числами", parent=self.root)
                return
            value = f"{count}, {core.fmt_num(prob)}"
            for key in keys:
                if self.preset.doc.set_entry(self.section_name, key, value,
                                             comment="; edited by trade editor"):
                    changed = True
        else:
            state = self.detail_state_var.get()
            if state == "disabled":
                for key in keys:
                    if self.preset.doc.disable_entry(self.section_name, key):
                        changed = True
            else:
                try:
                    friend = float(self.detail_friend_var.get().strip().replace(",", "."))
                    enemy = float(self.detail_enemy_var.get().strip().replace(",", "."))
                except ValueError:
                    messagebox.showerror("Ошибка", "friend/enemy должны быть числами",
                                         parent=self.root)
                    return
                value = f"{core.fmt_num(friend)}, {core.fmt_num(enemy)}"
                for key in keys:
                    if self.preset.doc.set_entry(self.section_name, key, value,
                                                 comment="; edited by trade editor"):
                        changed = True
        if changed:
            self._mark_dirty(self.preset)
            self._after_edit()
        else:
            self.status_var.set("Без изменений")

    # -- bulk actions ------------------------------------------------------

    def enable_selected(self):
        self._bulk_set("explicit")

    def disable_selected(self):
        self._bulk_set("disabled")

    def _bulk_set(self, state: str):
        if not self.preset or not self.section_name:
            return
        keys = self._selected_keys()
        if not keys:
            messagebox.showinfo("Нет выбора", "Выберите строки в таблице", parent=self.root)
            return
        if self.role == core.ROLE_SUPPLIES:
            messagebox.showinfo("Поставки", "Для поставок используйте count/prob в панели справа",
                                parent=self.root)
            return
        self.push_undo(self.preset)
        changed = False
        if state == "disabled":
            for key in keys:
                if self.preset.doc.disable_entry(self.section_name, key):
                    changed = True
        else:
            for key in keys:
                fs = self.preset.factor_state(self.section_name, key)
                if fs.kind == "explicit":
                    continue
                if self.preset.doc.set_entry(self.section_name, key, "1, 1",
                                             comment="; enabled by trade editor"):
                    changed = True
        if changed:
            self._mark_dirty(self.preset)
            self._after_edit()

    def remove_selected(self):
        if not self.preset or not self.section_name:
            return
        keys = self._selected_keys()
        if not keys:
            return
        if not messagebox.askyesno(
                "Удалить строки",
                f"Удалить {len(keys)} строк(и) из [{self.section_name}]?\n\n"
                "Внимание: отсутствующая строка НЕ запрещает торговлю — предмет "
                "будет включён с факторами по умолчанию (обычно 1/1). "
                "Чтобы запретить, используйте NO TRADE.", parent=self.root):
            return
        self.push_undo(self.preset)
        for key in keys:
            self.preset.doc.remove_entry(self.section_name, key)
        self._mark_dirty(self.preset)
        self._after_edit()

    def bulk_factors(self):
        if not self.preset or not self.section_name:
            return
        if self.role == core.ROLE_SUPPLIES:
            return
        keys = self._selected_keys()
        if not keys:
            messagebox.showinfo("Нет выбора", "Выберите строки в таблице", parent=self.root)
            return
        value = simpledialog.askstring(
            "Факторы", "Введите friend, enemy (например: 0.5, 0.4):",
            initialvalue="1, 1", parent=self.root)
        if not value:
            return
        fs = core.parse_factor_value(value)
        if fs.kind != "explicit":
            messagebox.showerror("Ошибка", fs.error or "Нужно два числа", parent=self.root)
            return
        self.push_undo(self.preset)
        text = f"{core.fmt_num(fs.friend or 0)}, {core.fmt_num(fs.enemy or 0)}"
        for key in keys:
            self.preset.doc.set_entry(self.section_name, key, text,
                                      comment="; bulk edit by trade editor")
        self._mark_dirty(self.preset)
        self._after_edit()

    def bulk_multiply(self):
        if not self.preset or not self.section_name or self.role == core.ROLE_SUPPLIES:
            return
        keys = self._selected_keys()
        if not keys:
            return
        value = simpledialog.askfloat("Умножить", "Множитель:", initialvalue=1.0,
                                      minvalue=-100, maxvalue=100, parent=self.root)
        if value is None:
            return
        self.push_undo(self.preset)
        changed = False
        for key in keys:
            fs = self.preset.factor_state(self.section_name, key)
            if fs.kind != "explicit":
                continue
            text = f"{core.fmt_num((fs.friend or 0) * value)}, {core.fmt_num((fs.enemy or 0) * value)}"
            if self.preset.doc.set_entry(self.section_name, key, text,
                                         comment="; multiplied by trade editor"):
                changed = True
        if changed:
            self._mark_dirty(self.preset)
            self._after_edit()

    def copy_from_section(self):
        if not self.preset or not self.section_name:
            return
        if self.role == core.ROLE_SUPPLIES:
            messagebox.showinfo("Поставки", "Копирование факторов неприменимо к поставкам",
                                parent=self.root)
            return
        source = self.copy_source_var.get().strip()
        if not source or source == self.section_name:
            return
        keys = self._selected_keys()
        if not keys:
            if not messagebox.askyesno("Копировать всё",
                                       "Ничего не выбрано. Копировать все строки?",
                                       parent=self.root):
                return
            keys = list(self.preset.entry_map(self.section_name).keys())
        self.push_undo(self.preset)
        src_map = self.preset.entry_map(source)
        for key in keys:
            src = src_map.get(key)
            if src is None:
                self.preset.doc.remove_entry(self.section_name, key)
                continue
            fs = core.parse_factor_value(src.value)
            if fs.kind == "disabled":
                self.preset.doc.disable_entry(self.section_name, key)
            elif fs.kind == "explicit":
                self.preset.doc.set_entry(self.section_name, key, src.value,
                                          comment="; copied from " + source)
            else:
                self.preset.doc.set_entry(self.section_name, key, src.value,
                                          comment="; copied (invalid!) from " + source)
        self._mark_dirty(self.preset)
        self._after_edit()

    def add_item_dialog(self):
        if not self.preset or not self.section_name or not self.db:
            return
        entries = [(s, f"{s}  —  {self.db.item_name(s)}  "
                      f"[{self.db.classify_section(s)}]  cost={self.db.item_cost(s)}")
                   for s in self.universe]
        def on_ok(key: str):
            self.push_undo(self.preset)
            if self.role == core.ROLE_SUPPLIES:
                count = simpledialog.askinteger("Поставка", "count:", initialvalue=1,
                                                minvalue=0, maxvalue=9999, parent=self.root)
                if count is None:
                    return
                prob = simpledialog.askfloat("Поставка", "probability (0..1):",
                                             initialvalue=1.0, minvalue=0, maxvalue=10,
                                             parent=self.root)
                if prob is None:
                    return
                self.preset.doc.set_entry(self.section_name, key,
                                          f"{count}, {core.fmt_num(prob)}",
                                          comment="; added by trade editor")
            else:
                self.preset.doc.set_entry(self.section_name, key, "1, 1",
                                          comment="; added by trade editor")
            self._mark_dirty(self.preset)
            self._after_edit()
        SearchListDialog(self.root, "Добавить предмет", entries, on_ok,
                         ok_text="Добавить")

    # -- prices tab --------------------------------------------------------

    def _build_prices_tab(self):
        outer = ttk.Frame(self.tab_prices, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Калькулятор цены (trade2.cpp: GetItemPrice)",
                  style="Role.TLabel").pack(anchor="w")

        body = ttk.PanedWindow(outer, orient="horizontal")
        body.pack(fill="both", expand=True, pady=(6, 0))

        left = ttk.Frame(body, width=440)
        body.add(left, weight=0)
        right = ttk.Frame(body)
        body.add(right, weight=1)

        find = ttk.LabelFrame(left, text="Предмет", padding=4)
        find.pack(fill="x")
        price_search = ttk.Entry(find, textvariable=self.search_var)
        self.price_search_entry = price_search
        price_search.pack(fill="x")
        price_search.bind("<KeyRelease>", lambda _e: self._schedule_search())
        self.price_list = tk.Listbox(find, height=7, exportselection=False)
        self.price_list.pack(fill="x", pady=(4, 0))
        self.price_list.bind("<<ListboxSelect>>", lambda _e: self._select_price_item())
        ttk.Button(find, text="Обновить список",
                   command=self._refresh_price_list).pack(anchor="w", pady=(4, 0))

        form = ttk.LabelFrame(left, text="Параметры", padding=6)
        form.pack(fill="x", pady=(6, 0))
        row = ttk.Frame(form)
        row.pack(fill="x")
        ttk.Label(row, text="cost:").pack(side="left")
        ttk.Entry(row, textvariable=self.price_cost_var, width=10).pack(side="left", padx=4)
        ttk.Label(row, text="кол-во:").pack(side="left", padx=(12, 0))
        ttk.Spinbox(row, from_=1, to=9999, textvariable=self.ref_quantity, width=7).pack(
            side="left", padx=4)

        ttk.Label(form, text="Состояние предмета (condition), %:").pack(anchor="w", pady=(6, 0))
        cond_row = ttk.Frame(form)
        cond_row.pack(fill="x")
        ttk.Scale(cond_row, from_=0, to=100, variable=self.ref_condition,
                  command=lambda _v: self._calc_price()).pack(side="left", fill="x", expand=True)
        ttk.Entry(cond_row, textvariable=self.ref_condition, width=7).pack(side="left", padx=4)

        ttk.Label(form, text="Отношение NPC к актору (attitude, -1000..1000):").pack(
            anchor="w", pady=(6, 0))
        att_row = ttk.Frame(form)
        att_row.pack(fill="x")
        ttk.Scale(att_row, from_=-1000, to=1000, variable=self.ref_attitude,
                  command=lambda _v: self._calc_price()).pack(side="left", fill="x", expand=True)
        ttk.Entry(att_row, textvariable=self.ref_attitude, width=8).pack(side="left", padx=4)

        row2 = ttk.Frame(form)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Label(row2, text="Действие:").pack(side="left")
        self.price_action_combo = ttk.Combobox(
            row2, textvariable=self.price_action_var, width=18, state="readonly",
            values=("buy", "sell"))
        self.price_action_combo.pack(side="left", padx=4)
        self.price_action_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: (self._fill_price_factors(), self._calc_price()))
        ttk.Button(row2, text="Факторы из активной секции",
                   command=self._fill_price_factors).pack(side="left", padx=(12, 0))
        row3 = ttk.Frame(form)
        row3.pack(fill="x", pady=(4, 0))
        ttk.Label(row3, text="friend:").pack(side="left")
        ttk.Entry(row3, textvariable=self.price_friend_var, width=9).pack(side="left", padx=4)
        ttk.Label(row3, text="enemy:").pack(side="left")
        ttk.Entry(row3, textvariable=self.price_enemy_var, width=9).pack(side="left", padx=4)
        ttk.Button(row3, text="Рассчитать", command=self._calc_price).pack(side="left", padx=(12, 0))

        ttk.Label(left, textvariable=self.price_result_var,
                  style="Price.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Label(left, textvariable=self.price_breakdown_var, wraplength=430,
                  justify="left").pack(anchor="w")

        ttk.Label(right, text="Сетка цен, ₽ (строки — condition, столбцы — attitude)",
                  style="Role.TLabel").pack(anchor="w")
        self.price_grid_tree = ttk.Treeview(right, show="headings", height=9)
        self.price_grid_tree.pack(fill="x", pady=(4, 6))
        ttk.Label(right, text="Цены по секции (при текущих attitude/condition):",
                  style="Role.TLabel").pack(anchor="w")
        cols = ("item", "cost", "buy", "sell", "delta")
        price_sec_frame = ttk.Frame(right)
        price_sec_frame.pack(fill="both", expand=True, pady=(4, 0))
        self.price_section_tree = ttk.Treeview(price_sec_frame, columns=cols, show="headings")
        for col, title, width in (("item", "Предмет", 300), ("cost", "cost", 70),
                                  ("buy", "NPC купит", 100), ("sell", "NPC продаст", 100),
                                  ("delta", "маржа", 90)):
            self.price_section_tree.heading(col, text=title)
            self.price_section_tree.column(col, width=width,
                                           anchor="e" if col != "item" else "w")
        psb = ttk.Scrollbar(price_sec_frame, orient="vertical",
                            command=self.price_section_tree.yview)
        self.price_section_tree.configure(yscrollcommand=psb.set)
        self.price_section_tree.pack(side="left", fill="both", expand=True)
        psb.pack(side="left", fill="y")
        self.price_section_tree.tag_configure("bad", foreground="#b00020")

        for var in (self.ref_attitude, self.ref_condition, self.ref_quantity,
                    self.price_cost_var, self.price_friend_var,
                    self.price_enemy_var, self.price_action_var):
            var.trace_add("write", lambda *_a: self._calc_price())
        self._refresh_price_list()

    def _refresh_price_list(self):
        if not self.db:
            return
        needle = self.search_var.get().strip().lower()
        self._price_filtered = []
        self.price_list.delete(0, "end")
        shown = 0
        for section in self.universe:
            name = self.db.item_name(section)
            if needle and needle not in section.lower() and needle not in name.lower():
                continue
            self._price_filtered.append(section)
            cost = self.db.item_cost(section)
            self.price_list.insert("end", f"{name}  [{section}]  cost={cost}")
            shown += 1
            if shown >= 300:
                break
        if self._price_filtered and self.price_item not in self._price_filtered:
            self.price_item = self._price_filtered[0]
            self._fill_price_item()
        elif self._price_filtered and self.price_item is None:
            self.price_item = self._price_filtered[0]
            self._fill_price_item()

    def _select_price_item(self):
        sel = self.price_list.curselection()
        if not sel:
            return
        self.price_item = self._price_filtered[sel[0]]
        self._fill_price_item()

    def _fill_price_item(self):
        if not self.price_item or not self.db:
            return
        cost = self.db.item_cost(self.price_item)
        self.price_cost_var.set(str(cost if cost is not None else 0))
        self._fill_price_factors()
        self._calc_price()

    def _fill_price_factors(self):
        if not self.preset or not self.price_item:
            return
        role = self.price_action_var.get()
        section = self._active_sections.get(role) or self.preset.active_section(role)
        if not section:
            return
        fs = self.preset.factor_state(section, self.price_item)
        if fs.kind == "explicit":
            self.price_friend_var.set(core.fmt_num(fs.friend or 0))
            self.price_enemy_var.set(core.fmt_num(fs.enemy or 0))
        elif fs.kind == "disabled":
            self.price_friend_var.set("0")
            self.price_enemy_var.set("0")
        else:
            f, e = self._default_factors(role)
            self.price_friend_var.set(core.fmt_num(f))
            self.price_enemy_var.set(core.fmt_num(e))

    def _calc_price(self):
        try:
            cost = float(self.price_cost_var.get().replace(",", "."))
            friend = float(self.price_friend_var.get().replace(",", "."))
            enemy = float(self.price_enemy_var.get().replace(",", "."))
            cond = float(self.ref_condition.get()) / 100.0
            attitude = float(self.ref_attitude.get())
            qty = max(1, int(self.ref_quantity.get()))
        except (ValueError, tk.TclError):
            self.price_result_var.set("—")
            self.price_breakdown_var.set("Проверьте числовые поля")
            return
        b = core.compute_price(cost, cond, attitude, friend, enemy, qty)
        self.price_result_var.set(f"Итог: {b.total} ₽   (за 1 шт: {b.unit_price} ₽)")
        self.price_breakdown_var.set(
            f"base_cost = {b.base_cost:g} ₽\n"
            f"condition_factor = (0.9×{b.condition:.3f}+0.1)^0.75 = {b.condition_factor:.5f}\n"
            f"relation_factor = ({b.attitude:g}+1000)/2000 = {b.relation_factor:.5f} "
            f"({core.attitude_name(b.attitude)})\n"
            f"action_factor = enemy + (friend−enemy)×relation = "
            f"{b.enemy_factor:g} + ({b.friend_factor:g}−{b.enemy_factor:g})×"
            f"{b.relation_factor:.3f} = {b.action_factor:.5f}\n"
            f"deficit_factor = 1 (в OLR отключён #if 0)\n"
            f"price = floor(base×condition×action×deficit) = {b.unit_price} ₽"
            + ("\n⚠ " + "; ".join(b.warnings) if b.warnings else ""))
        self._rebuild_price_grid(cost, friend, enemy)
        self._rebuild_price_section()

    def _rebuild_price_grid(self, cost: float, friend: float, enemy: float):
        tree = self.price_grid_tree
        tree.delete(*tree.get_children())
        attitudes = (-1000, -500, -400, 0, 500, 1000)
        columns = ["cond"] + [str(a) for a in attitudes]
        tree["columns"] = columns
        tree.heading("cond", text="condition")
        tree.column("cond", width=80, anchor="e")
        for a in attitudes:
            tree.heading(str(a), text=str(a))
            tree.column(str(a), width=80, anchor="e")
        for cond_pct in (100, 75, 50, 25, 10, 0):
            values = [f"{cond_pct}%"]
            for a in attitudes:
                values.append(str(core.compute_price(
                    cost, cond_pct / 100.0, a, friend, enemy).unit_price))
            tree.insert("", "end", values=values)

    def _rebuild_price_section(self):
        tree = self.price_section_tree
        tree.delete(*tree.get_children())
        if not self.preset:
            return
        if self.role == core.ROLE_SUPPLIES and not self.section_name:
            return
        section = (self.section_name
                   or self.preset.active_section(core.ROLE_SELL)
                   or self.preset.active_section(core.ROLE_BUY))
        if not section:
            return
        for entry in self.preset.entries(section):
            key = entry.key_lower
            name, _cat, cost, _cls = self._item_display(key)
            if cost is None:
                continue
            buy = self._price_for_role(key, core.ROLE_BUY)
            sell = self._price_for_role(key, core.ROLE_SELL)
            buy_text = str(buy) if buy is not None else "—"
            sell_text = str(sell) if sell is not None else "—"
            delta = (sell - buy) if (buy is not None and sell is not None) else None
            delta_text = str(delta) if delta is not None else "—"
            tags = () if (buy is not None or sell is not None) else ("bad",)
            tree.insert("", "end", values=(name, cost, buy_text, sell_text, delta_text),
                        tags=tags)

    # -- supplies tab ------------------------------------------------------

    def _build_supplies_tab(self):
        outer = ttk.Frame(self.tab_supplies, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Поставки и ассортимент (CPurchaseList / buy_supplies)",
                  style="Role.TLabel").pack(anchor="w")
        self.supplies_info_var = tk.StringVar()
        ttk.Label(outer, textvariable=self.supplies_info_var, wraplength=1120).pack(
            anchor="w", pady=(4, 6))

        columns = ("section", "name", "count", "prob", "expected", "p1", "cost", "value", "status")
        supplies_frame = ttk.Frame(outer)
        supplies_frame.pack(fill="both", expand=True)
        self.supplies_tree = ttk.Treeview(supplies_frame, columns=columns, show="headings")
        for col, title, width in (("section", "Секция", 180), ("name", "Название", 230),
                                  ("count", "count", 55), ("prob", "prob", 55),
                                  ("expected", "ожид.", 65), ("p1", "P(≥1)", 65),
                                  ("cost", "cost", 55), ("value", "ожид. стоимость", 110),
                                  ("status", "Статус", 220)):
            self.supplies_tree.heading(col, text=title)
            self.supplies_tree.column(col, width=width, anchor="e" if col not in ("section", "name", "status") else "w")
        self.supplies_tree.tag_configure("error", foreground="#b00020")
        ssb = ttk.Scrollbar(supplies_frame, orient="vertical", command=self.supplies_tree.yview)
        self.supplies_tree.configure(yscrollcommand=ssb.set)
        self.supplies_tree.pack(side="left", fill="both", expand=True)
        ssb.pack(side="left", fill="y")

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(6, 0))
        ttk.Button(actions, text="Симулировать один ресток",
                   command=self.simulate_restock).pack(side="left")
        ttk.Label(actions, text="count=0 или дробный count движок усечёт atoi()/отбросит.",
                  foreground="#666666").pack(side="left", padx=10)
        self.supply_log = tk.Text(outer, height=10, wrap="word", font=("Consolas", 9))
        self.supply_log.pack(fill="both", expand=True, pady=(6, 0))

    def _refresh_supplies_tab(self):
        if not self.preset:
            return
        section = self._active_sections.get(core.ROLE_SUPPLIES) or \
            self.preset.active_section(core.ROLE_SUPPLIES) or \
            next(iter(self.preset.role_targets(core.ROLE_SUPPLIES)), None)
        self.supplies_tree.delete(*self.supplies_tree.get_children())
        if not section:
            self.supplies_info_var.set("У пресета нет buy_supplies.")
            return
        items = self.preset.supply_items(section)
        total_expected = total_value = 0.0
        for item in items:
            name = self.db.item_name(item.section)
            cost = self.db.item_cost(item.section) or 0
            value = item.expected * cost
            total_expected += item.expected
            total_value += value
            status = "OK" if not item.error else "ОШИБКА: " + item.error
            tags = ("error",) if item.error else ()
            self.supplies_tree.insert("", "end", tags=tags, values=(
                item.section, name, item.count, f"{item.probability:g}",
                f"{item.expected:.2f}", f"{item.p_at_least_one:.3f}", cost if cost else "—",
                f"{value:.0f}", status))
        self.supplies_info_var.set(
            f"Секция: [{section}]   строк: {len(items)}   "
            f"ожидаемое количество: {total_expected:.2f}   "
            f"ожидаемая стоимость: {total_value:.0f} ₽   "
            f"need_restore_money: {'да' if self.preset.need_restore_money else 'нет'}\n"
            "Ресток: не чаще одного раза в 24 игровых часа; перед спавном "
            "CInventoryOwner::sell_useless_items() уничтожает ВСЁ содержимое "
            "инвентаря торговца (кроме болта и его собственного ПДА). "
            "Изменение buy_supplies-condlist не меняет ассортимент до следующего рестока.")

    def simulate_restock(self):
        if not self.preset:
            return
        section = self.preset.active_section(core.ROLE_SUPPLIES)
        if not section:
            self.supply_log.delete("1.0", "end")
            self.supply_log.insert("1.0", "Нет активной секции supplies.")
            return
        lines = [f"Ресток [{section}] (seed={self.sim_seed_var.get()})"]
        rng = random.Random(self.sim_seed_var.get())
        total = 0
        for item in self.preset.supply_items(section):
            if item.error:
                lines.append(f"  {item.section:<34} ОШИБКА: {item.error}")
                continue
            spawned = 0
            for _ in range(max(0, item.count)):
                if rng.random() <= item.probability:
                    spawned += 1
            if spawned:
                total += spawned
                lines.append(f"  {item.section:<34} {spawned} шт")
        lines.append(f"Итого: {total} шт")
        self.supply_log.delete("1.0", "end")
        self.supply_log.insert("1.0", "\n".join(lines))

    # -- info tab ----------------------------------------------------------

    def _build_info_tab(self):
        outer = ttk.Frame(self.tab_info, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Информация, использование и аудит",
                  style="Role.TLabel").pack(anchor="w")
        self.info_text = tk.Text(outer, height=9, wrap="word", font=("Consolas", 9))
        self.info_text.pack(fill="x", pady=(4, 6))

        ttk.Label(outer, text="Проблемы текущего пресета:", style="Role.TLabel").pack(anchor="w")
        columns = ("severity", "section", "item", "message")
        issues_frame = ttk.Frame(outer)
        issues_frame.pack(fill="both", expand=True, pady=(4, 6))
        self.issues_tree = ttk.Treeview(issues_frame, columns=columns, show="headings", height=12)
        for col, title, width in (("severity", "Уровень", 80), ("section", "Секция", 180),
                                  ("item", "Строка", 180), ("message", "Сообщение", 900)):
            self.issues_tree.heading(col, text=title)
            self.issues_tree.column(col, width=width, anchor="w")
        isb = ttk.Scrollbar(issues_frame, orient="vertical", command=self.issues_tree.yview)
        self.issues_tree.configure(yscrollcommand=isb.set)
        self.issues_tree.pack(side="left", fill="both", expand=True)
        isb.pack(side="left", fill="y")
        self.issues_tree.tag_configure("error", foreground="#b00020")
        self.issues_tree.tag_configure("warning", foreground="#9a6400")
        self.issues_tree.bind("<Double-Button-1>", lambda _e: self._jump_to_issue())

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Проверить все пресеты", command=self.validate_all).pack(side="left")
        ttk.Button(buttons, text="Исправить 0,X…", command=self.fix_comma_values).pack(
            side="left", padx=6)
        ttk.Button(buttons, text="Денежные профили…",
                   command=self.open_money_profiles).pack(side="left", padx=6)
        ttk.Button(buttons, text="Экспорт JSON…", command=self.export_report).pack(side="left", padx=6)
        ttk.Button(buttons, text="Экспорт CSV…", command=self.export_csv).pack(side="left")

        ttk.Label(outer, text="Полный текст файла (CP1251 → Unicode):",
                  style="Role.TLabel").pack(anchor="w", pady=(8, 0))
        raw_frame = ttk.Frame(outer)
        raw_frame.pack(fill="both", expand=True)
        self.raw_text = tk.Text(raw_frame, wrap="none", font=("Consolas", 9), state="disabled")
        rsb = ttk.Scrollbar(raw_frame, orient="vertical", command=self.raw_text.yview)
        self.raw_text.configure(yscrollcommand=rsb.set)
        self.raw_text.pack(side="left", fill="both", expand=True)
        rsb.pack(side="left", fill="y")

    def _refresh_info_tab(self):
        if not self.preset or not self.db:
            return
        preset = self.preset
        lines = [
            f"Файл: {preset.path}",
            f"Кодировка: Windows-1251   переводы строк: "
            f"{'CRLF' if preset.doc.newline == chr(13)+chr(10) else 'LF'}",
            f"Секций: {len(preset.doc.sections)}   строк-записей: "
            f"{sum(len(s.entries) for s in preset.doc.sections)}",
            f"Пресетов в каталоге: {len(self.catalog.presets)}   предметов в базе: {len(self.universe)}",
            f"Иконки: {'Pillow OK' if HAS_PIL else 'Pillow не установлен'}   "
            f"атлас: {self.icons.error or self.paths.icon_atlas}",
            f"Прямых ссылок trade=…: {len(self.db.preset_usage.get(preset.path.name.lower(), []))}",
        ]
        self.info_text.delete("1.0", "end")
        self.info_text.insert("1.0", "\n".join(lines))
        self.issues_tree.delete(*self.issues_tree.get_children())
        issues = preset.validate(self.db)
        self._issues = issues
        for issue in issues:
            self.issues_tree.insert("", "end", tags=(issue.severity,),
                                    values=(issue.severity, issue.section,
                                            issue.item or "", issue.message))
        self.raw_text.configure(state="normal")
        self.raw_text.delete("1.0", "end")
        self.raw_text.insert("1.0", preset.doc.text)
        self.raw_text.configure(state="disabled")
        self._refresh_supplies_tab()

    def _jump_to_issue(self):
        sel = self.issues_tree.selection()
        if not sel or not self.preset:
            return
        values = self.issues_tree.item(sel[0], "values")
        section = values[1] if len(values) > 1 else ""
        if not section:
            return
        if section == "trader":
            self.notebook.select(self.tab_conditions)
            return
        roles = self.preset.section_roles().get(section, [])
        role = roles[0] if roles else core.ROLE_BUY
        self.section_name = section
        self.role = role
        self.notebook.select(self.tab_section)
        self.refresh_sidebar(select=("sec", self.preset.path.name, role, section))

    # -- editing plumbing --------------------------------------------------

    def push_undo(self, preset: core.TradePreset):
        self.undo_stack.append((preset.path, preset.doc.text))
        if len(self.undo_stack) > 80:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _mark_dirty(self, preset: core.TradePreset):
        self.dirty.add(preset.path)
        self.refresh_sidebar()
        self.root.title(f"{core.APP_TITLE} *")

    def _after_edit(self):
        if not self.preset:
            return
        if self.section_name:
            self._refresh_section_tab()
        self._refresh_conditions_tab()
        self._refresh_info_tab()
        self._refresh_visual_tab()
        self.refresh_sidebar()
        self.status_var.set("Изменено — не забудьте сохранить")

    def _restore_doc_text(self, preset: core.TradePreset, text: str):
        doc = core.LtxDocument(preset.path, text, newline=preset.doc.newline)
        doc.had_bom = getattr(preset.doc, "had_bom", False)
        preset.doc = doc
        self.dirty.add(preset.path)

    def undo(self):
        if not self.undo_stack:
            self.status_var.set("Нечего отменять")
            return
        path, text = self.undo_stack.pop()
        preset = self.catalog.get(path.name) if self.catalog else None
        if preset is None:
            return
        self.redo_stack.append((path, preset.doc.text))
        self._restore_doc_text(preset, text)
        self._after_edit()
        self.status_var.set("Отменено")

    def redo(self):
        if not self.redo_stack:
            self.status_var.set("Нечего повторять")
            return
        path, text = self.redo_stack.pop()
        preset = self.catalog.get(path.name) if self.catalog else None
        if preset is None:
            return
        self.undo_stack.append((path, preset.doc.text))
        self._restore_doc_text(preset, text)
        self._after_edit()
        self.status_var.set("Повторено")

    def save_all(self):
        if not self.dirty:
            self.status_var.set("Нет изменений")
            return
        errors_by_file = {}
        for preset in self.catalog.presets:
            if preset.path not in self.dirty:
                continue
            issues = preset.validate(self.db) if self.db else []
            errors = [i for i in issues if i.severity == "error"]
            if errors:
                errors_by_file[preset.path.name] = errors
        if errors_by_file:
            lines = []
            for name, errs in errors_by_file.items():
                lines.append(f"{name}:")
                for issue in errs[:8]:
                    lines.append("  " + issue.format())
                if len(errs) > 8:
                    lines.append(f"  … ещё {len(errs) - 8}")
            if not messagebox.askyesno(
                    "В файлах есть ошибки",
                    "Валидатор нашёл ошибки:\n\n" + "\n".join(lines) +
                    "\n\nСохранить всё равно?", parent=self.root):
                return
        saved = 0
        for preset in self.catalog.presets:
            if preset.path not in self.dirty:
                continue
            try:
                preset.doc.save()
                saved += 1
            except Exception as exc:
                messagebox.showerror("Ошибка сохранения",
                                     f"{preset.path.name}:\n{type(exc).__name__}: {exc}",
                                     parent=self.root)
        self.dirty.clear()
        self.refresh_sidebar()
        self.root.title(core.APP_TITLE)
        self.status_var.set(f"Сохранено файлов: {saved}")
        self._refresh_info_tab()

    def reload_data(self):
        if self.dirty:
            answer = messagebox.askyesnocancel(
                "Несохранённые изменения",
                "Сохранить изменения перед перезагрузкой?", parent=self.root)
            if answer is None:
                return
            if answer:
                self.save_all()
                if self.dirty:
                    return
        self.load_data()

    def on_close(self):
        if self.dirty:
            answer = messagebox.askyesnocancel(
                "Несохранённые изменения",
                "Сохранить изменения перед выходом?", parent=self.root)
            if answer is None:
                return
            if answer:
                self.save_all()
                if self.dirty:
                    return
        self._save_settings()
        self.root.destroy()

    # -- reports / tools ---------------------------------------------------

    def _schedule_search(self):
        if getattr(self, "_search_job", None):
            try:
                self.root.after_cancel(self._search_job)
            except tk.TclError:
                pass
        self._search_job = self.root.after(250, self._apply_search)

    def _apply_search(self):
        self._search_job = None
        current = self.notebook.select()
        if current == str(self.tab_visual):
            if self.visual_search_var.get() != self.search_var.get():
                self.visual_search_var.set(self.search_var.get())
            self._refresh_visual_tab()
        elif current == str(self.tab_section) and self.section_name:
            self._refresh_section_tab()
        elif current == str(self.tab_prices):
            self._refresh_price_list()
        else:
            self._refresh_price_list()

    def global_search(self):
        if self.notebook.select() == str(self.tab_visual):
            self.visual_search_var.set(self.search_var.get())
            self._refresh_visual_tab()
            return
        if self.section_name:
            self.notebook.select(self.tab_section)
            self._populate_section_table()
        else:
            self.notebook.select(self.tab_prices)
            self._refresh_price_list()

    def validate_all(self):
        if not self.catalog or not self.db:
            return
        lines = []
        for preset in self.catalog.presets:
            issues = preset.validate(self.db)
            errs = [i for i in issues if i.severity == "error"]
            warns = [i for i in issues if i.severity == "warning"]
            lines.append(f"{preset.path.name}: {len(errs)} ошибок, {len(warns)} предупреждений")
            for issue in errs[:10]:
                lines.append("  " + issue.format())
        messagebox.showinfo("Аудит пресетов", "\n".join(lines), parent=self.root)

    def fix_comma_values(self):
        if not self.preset:
            return
        fixes = core.find_comma_fixes(self.preset)
        if not fixes:
            messagebox.showinfo("Нечего исправлять",
                                "Однозначных десятичных запятых/пропущенных запятых "
                                "в этом пресете не найдено.", parent=self.root)
            return
        preview = "\n".join(f.format() for f in fixes[:25])
        if len(fixes) > 25:
            preview += f"\n… ещё {len(fixes) - 25}"
        if not messagebox.askyesno(
                "Исправить значения",
                "Будут заменены только однозначные случаи:\n\n" + preview +
                "\n\nПродолжить?", parent=self.root):
            return
        self.push_undo(self.preset)
        for fix in fixes:
            self.preset.doc.set_entry(fix.section, fix.item, fix.new,
                                      comment="; fixed by trade editor")
        self._mark_dirty(self.preset)
        self._after_edit()
        messagebox.showinfo("Готово",
                            f"Исправлено строк: {len(fixes)}. Не забудьте сохранить.",
                            parent=self.root)

    def open_money_profiles(self):
        MoneyProfilesWindow(self.root, self.money_profiles)

    def _report_dict(self):
        if not self.preset or not self.db:
            return {}
        preset = self.preset
        data = {
            "file": preset.path.name,
            "need_restore_money": preset.need_restore_money,
            "roles": {},
            "sections": {},
            "reference": {
                "attitude": self.ref_attitude.get(),
                "condition": self.ref_condition.get() / 100.0,
                "quantity": max(1, int(self.ref_quantity.get())),
            },
        }
        for role in (core.ROLE_BUY, core.ROLE_SELL, core.ROLE_SUPPLIES):
            src = {core.ROLE_BUY: preset.buy_condition_src,
                   core.ROLE_SELL: preset.sell_condition_src,
                   core.ROLE_SUPPLIES: preset.buy_supplies_src}[role]
            data["roles"][role] = {
                "source": src,
                "clauses": [
                    {"checks": c.checks_text(), "target": c.target,
                     "error": c.error, "sets": c.sets_text()}
                    for c in preset.condlist(role)
                ],
                "active_base": preset.active_section(role),
            }
        for section in preset.content_sections():
            entries = []
            for entry in preset.entries(section.name):
                key = entry.key_lower
                cost = self.db.item_cost(key)
                fs = core.parse_factor_value(entry.value)
                row = {
                    "section": key, "name": self.db.item_name(key),
                    "cost": cost, "raw": entry.value,
                    "state": fs.kind,
                    "friend": fs.friend, "enemy": fs.enemy,
                }
                if cost is not None:
                    row["buy_price"] = self._price_for_role(key, core.ROLE_BUY)
                    row["sell_price"] = self._price_for_role(key, core.ROLE_SELL)
                entries.append(row)
            data["sections"][section.name] = entries
        return data

    def export_report(self):
        if not self.preset:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Экспорт отчёта",
            defaultextension=".json",
            initialfile=f"{self.preset.path.stem}_report.json",
            filetypes=[("JSON", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps(self._report_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8")
            self.status_var.set(f"Отчёт сохранён: {path}")
        except Exception as exc:
            messagebox.showerror("Ошибка экспорта", str(exc), parent=self.root)

    def export_csv(self):
        if not self.preset or not self.section_name:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Экспорт CSV",
            defaultextension=".csv",
            initialfile=f"{self.preset.path.stem}_{self.section_name}.csv",
            filetypes=[("CSV", "*.csv"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh, delimiter=";")
                writer.writerow(["section", "name", "category", "cost", "state",
                                 "friend", "enemy", "price"])
                for entry in self.preset.entries(self.section_name):
                    key = entry.key_lower
                    fs = core.parse_factor_value(entry.value)
                    cost = self.db.item_cost(key)
                    price = ""
                    if fs.kind == "explicit" and cost is not None:
                        price = core.compute_price(
                            cost, self.ref_condition.get() / 100.0,
                            self.ref_attitude.get(), fs.friend or 0, fs.enemy or 0).unit_price
                    writer.writerow([key, self.db.item_name(key),
                                     self.db.classify_section(key), cost,
                                     fs.kind, fs.friend, fs.enemy, price])
            self.status_var.set(f"CSV сохранён: {path}")
        except Exception as exc:
            messagebox.showerror("Ошибка экспорта", str(exc), parent=self.root)


# ---------------------------------------------------------------------------
# The CLI entry point lives in the tool-root main.py.
# ---------------------------------------------------------------------------

