from __future__ import annotations

import math
import os
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

from PIL import ImageTk

from core import paths
from core.death_config import (
    DIFFICULTY_NAMES,
    RANK_CATEGORIES,
    CountRange,
    DeathConfig,
    apply_overrides,
    load_death_config,
)
from core.death_model import (
    AmmoTypeRoll,
    LootReport,
    Loadout,
    OrdinaryRoll,
    build_report,
    classify_keep_status,
    rank_category_death,
    rank_category_eqp,
)
from core.equipment import EquipmentModel, WeaponChoice
from core.icons import IconAtlas
from core.item_db import ItemDB
from core.lint import Issue, lint_all
from core.patch_writer import Override, build_diff, export_patch, save_overrides
from core.profiles import Profile, ProfileDB
from core.simulate import SimulationResult, simulate
from core.text_db import TextDB
from shared.icons import convert_icon_atlas
from shared.settings import load_settings, save_settings
from shared.style import (
    CARD_BG_HIGH,
    CARD_BG_LOW,
    CARD_BG_MID,
    CARD_BG_ZERO,
    CARD_FG,
    CARD_FG_DIM,
    apply_style,
    dpi_aware,
)

from .widgets import ScrollFrame, ToolTip

APP_TITLE = "OLR — death_manager lab"
SETTINGS_PATH = paths.TOOL_DIR / "settings.json"

DIFFICULTY_LABELS = [
    "0 — новичок",
    "1 — опытный",
    "2 — ветеран",
    "3 — мастер",
]

STATUS_BG = {
    "removed_deferred": "#3a2020",
    "kept": "#1e3a2a",
    "kept_condition": "#3a341c",
}
STATUS_FG = {
    "removed_deferred": "#ff9b9b",
    "kept": "#9be3a0",
    "kept_condition": "#e3c341",
}


@dataclass
class LootEntry:
    section: str
    kind: str              # ordinary / ammo / capsule
    title: str
    chance: float
    count_text: str
    details: str
    sort_count: float = 0.0
    sort_value: float = 0.0


class LabApp(tk.Tk):
    def __init__(self):
        dpi_aware()
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1500x950")
        self.minsize(1200, 760)
        try:
            self.tk.call("tk", "scaling", 1.15)
        except tk.TclError:
            pass
        self._setup_style()
        self._settings = self._read_settings()
        self._bootstrap_gamedata()
        self.withdraw()
        icon_path = self._bootstrap_icons()

        self.db = ItemDB()
        self.texts = TextDB()
        self.cfg = load_death_config(item_db=self.db)
        self.eqp = EquipmentModel()
        self.profiles = ProfileDB(self.db)
        self.icons = IconAtlas(icon_path)

        self.overrides: dict[tuple[str, str, str], Override] = {}
        self.report: LootReport | None = None
        self._photo_refs: list[ImageTk.PhotoImage] = []
        self._recalc_after: str | None = None
        self._sim_thread: threading.Thread | None = None
        self._sim_result: SimulationResult | None = None
        self._config_built = False

        self._build_menu()
        self._build_header()
        self._build_tabs()
        self._build_status()
        self._apply_settings_to_ui()
        self._schedule_recalc(immediate=True)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.deiconify()

    # ================================================================== settings
    def _setup_style(self) -> None:
        apply_style(self)

    def _read_settings(self) -> dict:
        return load_settings(SETTINGS_PATH)

    def _bootstrap_gamedata(self) -> None:
        default = Path(self._settings.get("gamedata") or (paths.WORKSPACE / "OLR" / "gamedata"))

        def valid(path: Path) -> bool:
            return (path / "config" / "system.ltx").exists() and (path / "scripts").is_dir()

        env_path = os.environ.get("DMLAB_GAMEDATA")
        if env_path and valid(Path(env_path)):
            gamedata = Path(env_path)
        elif self._settings.get("gamedata") and valid(Path(self._settings["gamedata"])):
            gamedata = Path(self._settings["gamedata"])
        else:
            gamedata = default
            messagebox.showinfo(
                "Геймдата",
                "Укажите папку gamedata.\n"
                "В ней должны быть подпапки config и scripts.",
                parent=self,
            )
            selected = filedialog.askdirectory(
                parent=self,
                title="Папка gamedata",
                initialdir=str(gamedata if gamedata.exists() else paths.WORKSPACE),
            )
            if selected:
                gamedata = Path(selected)
            if not valid(gamedata):
                messagebox.showerror(
                    "Геймдата",
                    f"Не найдена {gamedata / 'config' / 'system.ltx'}. Выход.",
                    parent=self,
                )
                self.destroy()
                raise SystemExit(1)
        self._settings["gamedata"] = str(gamedata)
        paths.override_paths(config_dir=gamedata / "config")

    def _bootstrap_icons(self) -> Path:
        paths.ensure_cache_dirs()
        # The current icon set is bundled with the tool. Never search for or
        # convert a DDS on startup; that is only done by "Обновить иконки…".
        if paths.ICON_ATLAS != paths.DEFAULT_ICON_DDS:
            return paths.ICON_ATLAS
        return paths.LOCAL_ICONS

    # ================================================================== menu
    def _build_menu(self) -> None:
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Перечитать конфиги", command=self._reload_config)
        file_menu.add_command(label="Экспорт diff…", command=self._show_diff)
        file_menu.add_command(label="Сохранить в конфиги…", command=self._save_config)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self._on_close)
        menubar.add_cascade(label="Файл", menu=file_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Список ошибок", command=self._show_lint)
        tools_menu.add_command(label="Открыть папку docs", command=self._open_docs)
        menubar.add_cascade(label="Инструменты", menu=tools_menu)

        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Путь к gamedata…", command=self._choose_gamedata)
        settings_menu.add_command(label="Обновить иконки…", command=self._update_icons)
        settings_menu.add_command(label="Открыть папку инструмента", command=self._open_tool_folder)
        menubar.add_cascade(label="Настройки", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="О программе", command=self._about)
        menubar.add_cascade(label="Справка", menu=help_menu)
        self.config(menu=menubar)

    # ================================================================== header
    def _build_header(self) -> None:
        frame = ttk.LabelFrame(self, text="Входные данные")
        frame.pack(fill="x", padx=8, pady=(8, 4))

        self.community_var = tk.StringVar(value="stalker")
        self.rank_var = tk.IntVar(value=300)
        self.level_var = tk.StringVar(value="l01_escape")
        self.difficulty_var = tk.StringVar(value=DIFFICULTY_LABELS[1])
        self.trader_var = tk.BooleanVar(value=False)
        self.profile_var = tk.StringVar(value="— вручную —")
        self.slot1_var = tk.StringVar(value="— нет —")
        self.slot2_var = tk.StringVar(value="— нет —")
        self.rank_cat_var = tk.StringVar(value="")

        row0 = ttk.Frame(frame)
        row0.pack(fill="x", padx=6, pady=3)

        ttk.Label(row0, text="Фракция:").pack(side="left")
        communities = sorted(self.cfg.communities)
        self.community_combo = ttk.Combobox(
            row0, textvariable=self.community_var, values=communities, width=16, state="readonly"
        )
        self.community_combo.pack(side="left", padx=(2, 12))
        self.community_combo.bind("<<ComboboxSelected>>", lambda e: self._on_community_changed())

        ttk.Label(row0, text="Ранг:").pack(side="left")
        rank_spin = ttk.Spinbox(
            row0, from_=0, to=1000, increment=10, textvariable=self.rank_var, width=6,
            command=self._on_rank_changed,
        )
        rank_spin.pack(side="left", padx=(2, 4))
        rank_spin.bind("<KeyRelease>", lambda e: self._on_rank_changed())
        self.rank_label = ttk.Label(row0, text="", width=24)
        self.rank_label.pack(side="left", padx=(0, 12))

        ttk.Label(row0, text="Уровень:").pack(side="left")
        levels = [x for x in sorted(self.cfg.levels) if x != "default"] + ["default"]
        self.level_combo = ttk.Combobox(
            row0, textvariable=self.level_var, values=levels, width=16, state="readonly"
        )
        self.level_combo.pack(side="left", padx=(2, 12))
        self.level_combo.bind("<<ComboboxSelected>>", lambda e: self._schedule_recalc())

        ttk.Label(row0, text="Сложность:").pack(side="left")
        self.diff_combo = ttk.Combobox(
            row0, textvariable=self.difficulty_var, values=DIFFICULTY_LABELS, width=14, state="readonly"
        )
        self.diff_combo.pack(side="left", padx=(2, 12))
        self.diff_combo.bind("<<ComboboxSelected>>", lambda e: self._schedule_recalc())

        ttk.Checkbutton(
            row0, text="торговец", variable=self.trader_var,
            command=lambda: self._schedule_recalc(),
        ).pack(side="left", padx=(0, 12))

        ttk.Button(row0, text="Пересчитать", command=lambda: self._schedule_recalc(immediate=True)).pack(
            side="right", padx=2
        )

        row1 = ttk.Frame(frame)
        row1.pack(fill="x", padx=6, pady=(3, 6))

        ttk.Label(row1, text="Профиль NPC:").pack(side="left")
        profile_ids = ["— вручную —"] + [p.id for p in self.profiles.all_profiles()]
        self.profile_combo = ttk.Combobox(
            row1, textvariable=self.profile_var, values=profile_ids, width=34, state="readonly"
        )
        self.profile_combo.pack(side="left", padx=(2, 12))
        self.profile_combo.bind("<<ComboboxSelected>>", lambda e: self._on_profile_selected())

        ttk.Label(row1, text="Слот 1:").pack(side="left")
        weapon_values = ["— нет —"] + self._weapon_sections()
        self.slot1_combo = ttk.Combobox(
            row1, textvariable=self.slot1_var, values=weapon_values, width=22, state="readonly"
        )
        self.slot1_combo.pack(side="left", padx=(2, 10))
        self.slot1_combo.bind("<<ComboboxSelected>>", lambda e: self._schedule_recalc())

        ttk.Label(row1, text="Слот 2:").pack(side="left")
        self.slot2_combo = ttk.Combobox(
            row1, textvariable=self.slot2_var, values=weapon_values, width=22, state="readonly"
        )
        self.slot2_combo.pack(side="left", padx=(2, 10))
        self.slot2_combo.bind("<<ComboboxSelected>>", lambda e: self._schedule_recalc())

        ttk.Button(row1, text="Случайный лоадаут", command=self._random_loadout).pack(side="left", padx=(6, 10))

        ttk.Label(row1, text="Рюкзак:").pack(side="left")
        self.backpack_list = tk.Listbox(row1, height=1, width=26, exportselection=False)
        self.backpack_list.pack(side="left", padx=(2, 4))
        ttk.Button(row1, text="+", width=3, command=self._add_backpack_weapon).pack(side="left")
        ttk.Button(row1, text="−", width=3, command=self._remove_backpack_weapon).pack(side="left", padx=(2, 0))

        self.backpack_combo_var = tk.StringVar()
        self.backpack_combo = ttk.Combobox(
            row1, textvariable=self.backpack_combo_var, values=weapon_values[1:], width=20, state="readonly"
        )
        self.backpack_combo.pack(side="left", padx=(6, 0))

    def _weapon_sections(self) -> list[str]:
        result = []
        for name, sec in self.db.ini.sections.items():
            cls = (sec.get("class") or "").lower()
            if sec.get("ammo_mag_size") or cls.startswith("wp_"):
                result.append(name)
        return sorted(set(result))

    # ================================================================== tabs
    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=4)

        self.loot_tab = ttk.Frame(self.notebook)
        self.ammo_tab = ttk.Frame(self.notebook)
        self.spawn_tab = ttk.Frame(self.notebook)
        self.sim_tab = ttk.Frame(self.notebook)
        self.config_tab = ttk.Frame(self.notebook)
        self.help_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.loot_tab, text="Лут: спавн / смерть")
        self.notebook.add(self.ammo_tab, text="Патроны")
        self.notebook.add(self.spawn_tab, text="Профиль NPC")
        self.notebook.add(self.sim_tab, text="Симуляция")
        self.notebook.add(self.config_tab, text="Конфиг")
        self.notebook.add(self.help_tab, text="Справка")

        self._build_loot_tab()
        self._build_ammo_tab()
        self._build_spawn_tab()
        self._build_sim_tab()
        self._build_help_tab()
        # Config tab is built lazily, when opened.

    def _build_loot_tab(self) -> None:
        toolbar = ttk.Frame(self.loot_tab)
        toolbar.pack(fill="x", padx=4, pady=4)

        ttk.Label(toolbar, text="Поиск:").pack(side="left")
        self.loot_search_var = tk.StringVar()
        search = ttk.Entry(toolbar, textvariable=self.loot_search_var, width=28)
        search.pack(side="left", padx=(2, 10))
        self.loot_search_var.trace_add("write", lambda *_: self._refresh_loot())

        self.loot_show_zero_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            toolbar, text="показывать нулевые", variable=self.loot_show_zero_var,
            command=self._refresh_loot,
        ).pack(side="left", padx=(0, 10))

        ttk.Label(toolbar, text="Сортировка:").pack(side="left")
        self.loot_sort_var = tk.StringVar(value="по шансу")
        sort_combo = ttk.Combobox(
            toolbar, textvariable=self.loot_sort_var,
            values=["по шансу", "по названию", "по количеству", "по стоимости"],
            width=16, state="readonly",
        )
        sort_combo.pack(side="left", padx=(2, 10))
        sort_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_loot())

        self.loot_summary_var = tk.StringVar()
        ttk.Label(toolbar, textvariable=self.loot_summary_var).pack(side="right")

        ttk.Label(
            self.loot_tab,
            text="Слева — стартовый инвентарь профиля и что с ним сделает keep_item. "
                 "Справа — сгенерированный death_manager лут, включая патроны.",
            foreground="#888",
        ).pack(anchor="w", padx=6)

        self.loot_panes = ttk.Panedwindow(self.loot_tab, orient="horizontal")
        self.loot_panes.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        left_frame = ttk.LabelFrame(self.loot_panes, text="Лут при спавне")
        self.spawn_loot_info = tk.StringVar(value="Выберите профиль NPC")
        ttk.Label(
            left_frame, textvariable=self.spawn_loot_info, foreground="#888"
        ).pack(anchor="w", padx=6, pady=(4, 0))
        self.spawn_loot_scroll = ScrollFrame(left_frame)
        self.spawn_loot_scroll.pack(fill="both", expand=True, padx=4, pady=4)
        self.loot_panes.add(left_frame, weight=2)

        right_frame = ttk.LabelFrame(self.loot_panes, text="Лут после смерти")
        self.loot_scroll = ScrollFrame(right_frame)
        self.loot_scroll.pack(fill="both", expand=True, padx=4, pady=4)
        self.loot_panes.add(right_frame, weight=3)

        bottom = ttk.LabelFrame(self.loot_tab, text="Что изменится")
        bottom.pack(fill="x", side="bottom", padx=4, pady=(0, 4))
        bottom_inner = ttk.Frame(bottom)
        bottom_inner.pack(fill="x", padx=4, pady=4)
        self.diff_text = tk.Text(
            bottom_inner, height=8, wrap="word", font=("Consolas", 9),
            bg="#161616", fg="#e8e8e8", insertbackground="#e8e8e8",
            padx=8, pady=6,
        )
        diff_vsb = ttk.Scrollbar(bottom_inner, orient="vertical", command=self.diff_text.yview)
        self.diff_text.configure(yscrollcommand=diff_vsb.set)
        self.diff_text.pack(side="left", fill="both", expand=True)
        diff_vsb.pack(side="right", fill="y")
        self.diff_text.tag_configure("header", foreground="#ffffff", font=("Consolas", 9, "bold"))
        self.diff_text.tag_configure("removed", foreground="#ff9b9b")
        self.diff_text.tag_configure("kept", foreground="#9be3a0")
        self.diff_text.tag_configure("new", foreground="#9bc8ff")
        self.diff_text.tag_configure("dim", foreground="#8a8a8a")
        self.diff_text.configure(state="disabled")

    def _build_ammo_tab(self) -> None:
        self.ammo_summary_var = tk.StringVar()
        ttk.Label(self.ammo_tab, textvariable=self.ammo_summary_var).pack(anchor="w", padx=6, pady=(6, 2))

        columns = ("source", "weapon", "ammo", "primary", "second", "any", "count", "rounds", "boxes", "note")
        self.ammo_tree = ttk.Treeview(self.ammo_tab, columns=columns, show="headings", height=22)
        headings = {
            "source": "Источник",
            "weapon": "Оружие",
            "ammo": "Патроны",
            "primary": "P(осн.)",
            "second": "P(2-й)",
            "any": "P(есть)",
            "count": "Кол-во",
            "rounds": "Патронов",
            "boxes": "Коробок",
            "note": "Примечание",
        }
        widths = {
            "source": 90, "weapon": 180, "ammo": 170, "primary": 75, "second": 75,
            "any": 75, "count": 90, "rounds": 90, "boxes": 90, "note": 420,
        }
        for col in columns:
            self.ammo_tree.heading(col, text=headings[col])
            self.ammo_tree.column(col, width=widths[col], anchor="w", stretch=(col == "note"))
        vsb = ttk.Scrollbar(self.ammo_tab, orient="vertical", command=self.ammo_tree.yview)
        self.ammo_tree.configure(yscrollcommand=vsb.set)
        self.ammo_tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        vsb.pack(side="right", fill="y", padx=(0, 6), pady=4)
        self.ammo_tree.tag_configure("warn", background="#4a2a2a", foreground="#ffffff")

    def _build_spawn_tab(self) -> None:
        top = ttk.Frame(self.spawn_tab)
        top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Профиль (character):").pack(side="left")
        self.character_var = tk.StringVar()
        char_ids = [c.id for c in self.profiles.all_characters()]
        self.character_combo = ttk.Combobox(
            top, textvariable=self.character_var, values=char_ids, width=40, state="readonly"
        )
        self.character_combo.pack(side="left", padx=(2, 10))
        self.character_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_spawn_pool())
        ttk.Button(top, text="Применить к луту", command=self._apply_spawn_to_loot).pack(side="left", padx=4)
        ttk.Button(top, text="Лут этого NPC", command=self._loot_from_spawn_profile).pack(side="left", padx=4)
        ttk.Button(top, text="Случайный лоадаут", command=self._random_loadout).pack(side="left", padx=4)
        self.spawn_intended_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            top, text="как задумано (return false удаляет)",
            variable=self.spawn_intended_var,
            command=lambda: self._refresh_spawn_profile(),
        ).pack(side="left", padx=8)

        body = ttk.Panedwindow(self.spawn_tab, orient="horizontal")
        body.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        left = ttk.Frame(body)
        self.spawn_pool = tk.Listbox(left, exportselection=False, width=42)
        self.spawn_pool.pack(fill="both", expand=True)
        self.spawn_pool.bind("<<ListboxSelect>>", lambda e: self._refresh_spawn_profile())
        body.add(left, weight=1)

        right = ttk.Frame(body)
        body.add(right, weight=4)

        self.spawn_profile_info = tk.StringVar(value="Выберите профиль")
        ttk.Label(
            right, textvariable=self.spawn_profile_info, font=("Segoe UI", 9, "bold"),
            wraplength=1100, justify="left",
        ).pack(anchor="w", pady=(0, 4))

        weapons_frame = ttk.LabelFrame(right, text="Оружие по таблице olr_newnpc_eqp")
        weapons_frame.pack(fill="x", pady=(0, 6))
        wcols = ("list", "weapon", "prob", "name")
        self.spawn_weapon_tree = ttk.Treeview(weapons_frame, columns=wcols, show="headings", height=8)
        for col, title, width in (
            ("list", "Список", 90), ("weapon", "Секция", 180), ("prob", "Шанс", 80), ("name", "Название", 320)
        ):
            self.spawn_weapon_tree.heading(col, text=title)
            self.spawn_weapon_tree.column(col, width=width, anchor="w", stretch=(col == "name"))
        self.spawn_weapon_tree.pack(fill="x", padx=4, pady=4)
        self.spawn_ammo_info = tk.StringVar()
        ttk.Label(
            weapons_frame, textvariable=self.spawn_ammo_info,
            wraplength=900, justify="left", foreground="#9ab",
        ).pack(anchor="w", padx=6, pady=(0, 4))

        supplies_frame = ttk.LabelFrame(right, text="Supplies профиля (что останется / удалится)")
        supplies_frame.pack(fill="both", expand=True)
        self.spawn_supply_scroll = ScrollFrame(supplies_frame)
        self.spawn_supply_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _build_sim_tab(self) -> None:
        top = ttk.Frame(self.sim_tab)
        top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Прогонов:").pack(side="left")
        self.sim_n_var = tk.StringVar(value="5000")
        ttk.Combobox(
            top, textvariable=self.sim_n_var, values=["1000", "5000", "10000", "25000", "50000"],
            width=10, state="readonly",
        ).pack(side="left", padx=(2, 10))
        ttk.Label(top, text="Seed:").pack(side="left")
        self.sim_seed_var = tk.StringVar(value="")
        ttk.Entry(top, textvariable=self.sim_seed_var, width=10).pack(side="left", padx=(2, 10))
        self.sim_button = ttk.Button(top, text="Запустить", command=self._run_simulation)
        self.sim_button.pack(side="left", padx=(0, 10))
        self.sim_progress = ttk.Progressbar(top, mode="indeterminate", length=180)
        self.sim_progress.pack(side="left", padx=(0, 10))
        self.sim_status_var = tk.StringVar(value="")
        ttk.Label(top, textvariable=self.sim_status_var).pack(side="left")

        self.sim_summary_var = tk.StringVar()
        ttk.Label(self.sim_tab, textvariable=self.sim_summary_var).pack(anchor="w", padx=6)

        cols = ("section", "chance", "mean", "max", "theory", "name")
        self.sim_tree = ttk.Treeview(self.sim_tab, columns=cols, show="headings", height=18)
        for col, title, width in (
            ("section", "Секция", 220), ("chance", "Эмпир. шанс", 110), ("mean", "Ср. кол-во", 100),
            ("max", "Макс", 70), ("theory", "Теория", 100), ("name", "Название", 360),
        ):
            self.sim_tree.heading(col, text=title)
            self.sim_tree.column(col, width=width, anchor="w", stretch=(col == "name"))
        self.sim_tree.pack(fill="both", expand=True, padx=6, pady=(4, 6))

        chart_frame = ttk.LabelFrame(self.sim_tab, text="Распределение стоимости трупа")
        chart_frame.pack(fill="x", padx=6, pady=(0, 6))
        self.sim_canvas = tk.Canvas(chart_frame, height=170, background="#161616", highlightthickness=0)
        self.sim_canvas.pack(fill="x", padx=4, pady=4)

    def _build_help_tab(self) -> None:
        text = tk.Text(self.help_tab, wrap="word", font=("Consolas", 10), padx=10, pady=10)
        text.pack(fill="both", expand=True)
        text.insert("1.0", HELP_TEXT)
        text.configure(state="disabled")

    def _build_status(self) -> None:
        self.status_var = tk.StringVar(value="Готово")
        bar = ttk.Frame(self)
        bar.pack(fill="x", side="bottom")
        ttk.Label(bar, textvariable=self.status_var, anchor="w").pack(fill="x", padx=8, pady=2)

    # ================================================================== inputs
    def _difficulty(self) -> int:
        try:
            return DIFFICULTY_LABELS.index(self.difficulty_var.get())
        except ValueError:
            return 1

    def _rank(self) -> int:
        try:
            return max(0, min(1000, int(self.rank_var.get())))
        except (tk.TclError, ValueError):
            return 300

    def _loadout(self) -> Loadout:
        slot1 = self.slot1_var.get()
        slot2 = self.slot2_var.get()
        if slot1 == "— нет —":
            slot1 = None
        if slot2 == "— нет —":
            slot2 = None
        backpack = list(self.backpack_list.get(0, "end"))
        return Loadout(slot1=slot1, slot2=slot2, backpack=backpack)

    def _on_community_changed(self) -> None:
        self.profile_var.set("— вручную —")
        self._update_rank_label()
        self._schedule_recalc()

    def _on_rank_changed(self) -> None:
        self._update_rank_label()
        self._schedule_recalc()

    def _update_rank_label(self) -> None:
        rank = self._rank()
        self.rank_label.configure(
            text=f"death: {rank_category_death(rank)} / eqp: {rank_category_eqp(rank)}"
        )

    def _on_profile_selected(self) -> None:
        pid = self.profile_var.get()
        if pid == "— вручную —":
            return
        profile = self.profiles.profile(pid)
        if profile is None:
            return
        self.community_var.set(profile.community or "stalker")
        self.rank_var.set(int(profile.rank))
        self._update_rank_label()
        self._schedule_recalc(immediate=True)

    def _random_loadout(self) -> None:
        community = self.community_var.get()
        rank = self._rank()
        profile_id = self.profile_var.get()
        profile_id = None if profile_id == "— вручную —" else profile_id
        first, second, knife = self.eqp.sample_loadout(community, rank, profile_id)
        self.slot1_var.set(first or "— нет —")
        self.slot2_var.set(second or "— нет —")
        self.backpack_list.delete(0, "end")
        if knife:
            self.backpack_list.insert("end", knife)
        self._schedule_recalc(immediate=True)

    def _add_backpack_weapon(self) -> None:
        section = self.backpack_combo_var.get()
        if not section:
            return
        existing = set(self.backpack_list.get(0, "end"))
        if section not in existing:
            self.backpack_list.insert("end", section)
        self._schedule_recalc()

    def _remove_backpack_weapon(self) -> None:
        selection = self.backpack_list.curselection()
        if selection:
            self.backpack_list.delete(selection[0])
            self._schedule_recalc()

    # ================================================================== recalculation
    def _schedule_recalc(self, immediate: bool = False) -> None:
        if self._recalc_after:
            self.after_cancel(self._recalc_after)
            self._recalc_after = None
        if immediate:
            self._recalculate()
        else:
            self._recalc_after = self.after(250, self._recalculate)

    def _recalculate(self) -> None:
        self._recalc_after = None
        community = self.community_var.get()
        if self.trader_var.get():
            community = "trader"
        try:
            self.report = build_report(
                self.cfg, self.db, community, self._rank(), self.level_var.get(),
                self._difficulty(), self._loadout(),
            )
        except Exception as exc:  # noqa: BLE001
            self.status_var.set(f"Ошибка расчёта: {exc}")
            traceback.print_exc()
            return
        self._update_rank_label()
        self._refresh_loot()
        self._refresh_ammo()
        status = (
            f"{community} / {self._rank()} ({self.report.rank_category}) / {self.level_var.get()} / "
            f"сложность {self._difficulty()}"
        )
        if not self.icons.available:
            status += " | Иконки не найдены: Настройки → Обновить иконки…"
        self.status_var.set(status)

    # ================================================================== loot
    def _short_name(self, section: str) -> str:
        name = self.texts.translate(self.db.inv_name_id(section), section)
        if len(name) > 24:
            name = name[:22] + "…"
        return name

    def _refresh_loot(self) -> None:
        if self.report is None:
            return
        self.loot_scroll.clear()
        self.spawn_loot_scroll.clear()
        self._photo_refs.clear()

        search = self.loot_search_var.get().strip().lower()
        show_zero = self.loot_show_zero_var.get()
        sort_key = self.loot_sort_var.get()

        entries = self._loot_entries()
        if not show_zero:
            entries = [e for e in entries if e.chance > 0]
        if search:
            entries = [
                e for e in entries
                if search in e.section.lower()
                or search in e.title.lower()
                or search in e.details.lower()
            ]
        if sort_key == "по шансу":
            entries.sort(key=lambda e: (-e.chance, e.section))
        elif sort_key == "по названию":
            entries.sort(key=lambda e: e.title.lower())
        elif sort_key == "по количеству":
            entries.sort(key=lambda e: (-e.sort_count, e.section))
        elif sort_key == "по стоимости":
            entries.sort(key=lambda e: (-e.sort_value, e.section))

        columns = 6
        for idx, entry in enumerate(entries):
            row, col = divmod(idx, columns)
            card = self._make_loot_card(self.loot_scroll.inner, entry)
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
        for col in range(columns):
            self.loot_scroll.inner.columnconfigure(col, weight=1)

        row_count = (len(entries) + columns - 1) // columns
        notes: list[str] = []
        for section, reason in self.report.zeroed:
            notes.append(f"{section} — {reason}")
        for roll in self.report.ordinary:
            if roll.chance == 0 and roll.raw_chance > 0:
                notes.append(f"{roll.section} — эффективный шанс 0 (raw {roll.raw_chance:g})")
        if notes:
            ttk.Label(
                self.loot_scroll.inner,
                text="Не спавнится: " + "; ".join(notes),
                foreground="#d08a8a", wraplength=900, justify="left",
            ).grid(row=row_count + 1, column=0, columnspan=columns, sticky="w", padx=8, pady=8)
        if not entries:
            ttk.Label(self.loot_scroll.inner, text="Нет предметов под текущие фильтры").grid(
                row=0, column=0, padx=20, pady=20
            )

        ordinary_total = sum(r.expected_count for r in self.report.ordinary)
        ammo_boxes = sum(a.expected_boxes for w in self.report.ammo for a in w.candidates)
        self.loot_summary_var.set(
            f"Обычных: {ordinary_total:.2f}    Патронных коробок: {ammo_boxes:.2f}    "
            f"Стоимость: {self.report.expected_value:.1f}    Вес: {self.report.expected_weight:.2f} кг"
        )

        profile = self._current_profile()
        self._render_spawn_loot(profile)
        self._render_diff_text(profile)

    def _loot_entries(self) -> list[LootEntry]:
        entries: list[LootEntry] = []
        if self.report is None:
            return entries
        for roll in self.report.ordinary:
            details = self._item_details_text(roll)
            count_text = f"×{roll.expected_count:.2f} ({roll.count_min:g}–{roll.count_max:g})"
            if roll.section == "capsule_rone" and self.report.capsule:
                cap = self.report.capsule
                details += (
                    f"\n\nКапсула: P(>=1 артефакт) = {cap.p_at_least_one_artefact * 100:.3f}%"
                    f"\nE[артефактов] = {cap.expected_artefacts:.4f}"
                    f"\nШанс на артефакт = {cap.artefact_chance * 100:.0f}%, макс = {cap.max_artefacts}"
                )
                count_text += f" / арт. {cap.expected_artefacts:.3f}"
            entries.append(LootEntry(
                section=roll.section,
                kind="ordinary",
                title=self._short_name(roll.section),
                chance=roll.p_at_least_one,
                count_text=count_text,
                details=details,
                sort_count=roll.expected_count,
                sort_value=roll.expected_count * self.db.cost(roll.section),
            ))
        for weapon in self.report.ammo:
            for ammo in weapon.candidates:
                entries.append(LootEntry(
                    section=ammo.section,
                    kind="ammo",
                    title=f"{self._short_name(ammo.section)} · {weapon.weapon}",
                    chance=ammo.p_any,
                    count_text=f"×{ammo.expected_boxes:.2f} кор. / {ammo.expected_rounds:.0f} патр.",
                    details=self._ammo_details_text(weapon.weapon, weapon.source, ammo),
                    sort_count=ammo.expected_boxes,
                    sort_value=ammo.expected_boxes * self.db.cost(ammo.section),
                ))
        return entries

    def _ammo_details_text(self, weapon: str, source: str, ammo: AmmoTypeRoll) -> str:
        return "\n".join([
            f"{ammo.section}",
            f"{self.texts.translate(self.db.inv_name_id(ammo.section), '')}",
            "",
            f"Оружие: {weapon} ({source})",
            f"P(основной тип) = {ammo.p_primary * 100:.2f}%",
            f"P(второй тип)   = {ammo.p_second * 100:.2f}%",
            f"P(есть в трупе) = {ammo.p_any * 100:.2f}%",
            f"Количество (основной): {ammo.count_min}..{ammo.count_max}",
            f"Количество (второй):   {ammo.second_count_min}..{ammo.second_count_max}",
            f"Коробка: {ammo.box_size} патр.",
            f"Ожидаемо патронов: {ammo.expected_rounds:.1f}",
            f"Ожидаемо коробок: {ammo.expected_boxes:.2f}",
            f"Цена коробки: {self.db.cost(ammo.section):.1f}",
            f"Вес коробки: {self.db.weight(ammo.section):.2f}",
        ])

    def _make_loot_card(self, parent, entry: LootEntry) -> tk.Frame:
        p = entry.chance
        if p >= 0.5:
            bg = CARD_BG_HIGH
        elif p >= 0.1:
            bg = CARD_BG_MID
        elif p > 0:
            bg = CARD_BG_LOW
        else:
            bg = CARD_BG_ZERO
        fg = CARD_FG if p > 0 else CARD_FG_DIM
        card = tk.Frame(parent, bg=bg, bd=1, relief="solid", padx=4, pady=4)
        photo = ImageTk.PhotoImage(self.icons.icon(entry.section, self.db, 64))
        self._photo_refs.append(photo)
        icon = tk.Label(card, image=photo, bg=bg)
        icon.pack()
        name = tk.Label(
            card, text=entry.title, bg=bg, fg=fg,
            font=("Segoe UI", 8, "bold"), wraplength=112, justify="center",
        )
        name.pack()
        chance = tk.Label(
            card, text=f"{p * 100:.1f}%", bg=bg,
            fg="#7ee787" if p >= 0.5 else ("#e3b341" if p > 0 else CARD_FG_DIM),
            font=("Segoe UI", 11, "bold"),
        )
        chance.pack()
        count = tk.Label(
            card, text=entry.count_text, bg=bg, fg=fg, font=("Segoe UI", 8),
            wraplength=112, justify="center",
        )
        count.pack()
        for widget in (card, icon, name, chance, count):
            widget.bind("<Double-1>", lambda e, ent=entry: self._show_entry_details(ent))
            ToolTip(widget, entry.details)
        return card

    def _show_entry_details(self, entry: LootEntry) -> None:
        self._show_details_window(entry.title, entry.section, entry.details)

    def _show_details_window(self, title: str, section: str, details: str) -> None:
        window = tk.Toplevel(self)
        window.title(f"Предмет: {title}")
        window.geometry("620x520")
        photo = ImageTk.PhotoImage(self.icons.icon(section, self.db, 128))
        self._photo_refs.append(photo)
        tk.Label(window, image=photo).pack(pady=8)
        text = tk.Text(
            window, wrap="word", font=("Consolas", 10), padx=10, pady=10,
            bg="#161616", fg="#e8e8e8", insertbackground="#e8e8e8",
        )
        text.pack(fill="both", expand=True)
        text.insert("1.0", details)
        text.configure(state="disabled")
        ttk.Button(window, text="Закрыть", command=window.destroy).pack(pady=6)

    # ------------------------------------------------------------------ spawn pane
    def _current_profile(self) -> Profile | None:
        pid = self.profile_var.get()
        if pid == "— вручную —":
            return None
        return self.profiles.profile(pid)

    def _render_spawn_loot(self, profile: Profile | None) -> None:
        self.spawn_loot_scroll.clear()
        if profile is None:
            self.spawn_loot_info.set("Выберите профиль NPC в шапке или на вкладке «Профиль NPC»")
            ttk.Label(
                self.spawn_loot_scroll.inner,
                text="Без выбранного профиля стартовый инвентарь неизвестен.\n"
                     "Выберите профиль — и здесь появятся supplies, оружие и стартовые патроны.",
                foreground="#888", justify="left",
            ).grid(row=0, column=0, padx=12, pady=12, sticky="w")
            self.spawn_loot_scroll.inner.columnconfigure(0, weight=1)
            return

        self.spawn_loot_info.set(
            f"{profile.id} • {profile.community} • rank {profile.rank:g} "
            f"({rank_category_eqp(profile.rank)})"
        )
        rows: list[tuple[str, float, str, str, str, str]] = []
        rows.append((
            "device_pda", 1.0, "1", "removed_deferred",
            "C++ всегда создаёт device_pda, keep_item удаляет его",
            "C++ spawn_supplies",
        ))
        for entry in profile.supplies:
            status, note = classify_keep_status(entry.section, profile.community, self.db, self.cfg)
            details = "\n".join([
                f"{entry.section}",
                self.texts.translate(self.db.inv_name_id(entry.section), ""),
                "",
                f"Шанс: {entry.prob * 100:.1f}% × {entry.count}",
                f"P(>=1): {entry.p_at_least_one * 100:.2f}%",
                f"Статус: {status}",
                note,
                "Источник: <supplies> профиля",
            ])
            rows.append((entry.section, entry.p_at_least_one, str(entry.count), status, details, "профиль"))
        for source, weapon in self._loadout().weapons():
            status, note = classify_keep_status(weapon, profile.community, self.db, self.cfg)
            details = "\n".join([
                f"{weapon}",
                self.texts.translate(self.db.inv_name_id(weapon), ""),
                "",
                f"Источник: {source} (выбрано в лоадауте)",
                f"Статус: {status}",
                note,
            ])
            rows.append((weapon, 1.0, "1", status, details, "лоадаут"))
            if weapon in self.cfg.ammo_exclude:
                continue
            ammo = self.eqp.start_ammo(weapon, self.db)
            if ammo:
                ammo_details = "\n".join([
                    f"{ammo.section}",
                    self.texts.translate(self.db.inv_name_id(ammo.section), ""),
                    "",
                    f"Стартовые патроны для {weapon}: {ammo.boxes_min}..{ammo.boxes_max} коробок",
                    f"({ammo.rounds_min}..{ammo.rounds_max} патронов, коробка {ammo.box_size})",
                    "Статус: removed_deferred — keep_item удалит старые патроны",
                ])
                rows.append((
                    ammo.section, 1.0, f"{ammo.boxes_min}..{ammo.boxes_max}", "removed_deferred",
                    ammo_details, f"старт: {weapon}",
                ))

        columns = 4
        for idx, (section, chance, count_text, status, details, source) in enumerate(rows):
            row, col = divmod(idx, columns)
            bg = STATUS_BG.get(status, CARD_BG_LOW)
            fg = STATUS_FG.get(status, CARD_FG)
            card = tk.Frame(self.spawn_loot_scroll.inner, bg=bg, bd=1, relief="solid", padx=4, pady=4)
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            photo = ImageTk.PhotoImage(self.icons.icon(section, self.db, 56))
            self._photo_refs.append(photo)
            tk.Label(card, image=photo, bg=bg).pack()
            tk.Label(
                card, text=self._short_name(section), bg=bg, fg=CARD_FG,
                font=("Segoe UI", 8, "bold"), wraplength=104, justify="center",
            ).pack()
            tk.Label(
                card, text=f"{chance * 100:.1f}% ×{count_text}", bg=bg, fg=CARD_FG,
                font=("Segoe UI", 9),
            ).pack()
            status_label = {
                "kept": "останется",
                "removed_deferred": "удалится",
                "kept_condition": "condition",
            }.get(status, status)
            tk.Label(card, text=status_label, bg=bg, fg=fg, font=("Segoe UI", 7)).pack()
            for widget in card.winfo_children():
                widget.bind("<Double-1>", lambda e, s=section, d=details: self._show_details_window(s, s, d))
                ToolTip(widget, details)
        for col in range(columns):
            self.spawn_loot_scroll.inner.columnconfigure(col, weight=1)

    def _render_diff_text(self, profile: Profile | None) -> None:
        self.diff_text.configure(state="normal")
        self.diff_text.delete("1.0", "end")

        removed: list[str] = []
        kept: list[str] = []
        if profile is not None:
            removed.append("device_pda")
            for entry in profile.supplies:
                status, note = classify_keep_status(entry.section, profile.community, self.db, self.cfg)
                line = f"{entry.section} — {note}"
                (removed if status == "removed_deferred" else kept).append(line)
            for source, weapon in self._loadout().weapons():
                status, note = classify_keep_status(weapon, profile.community, self.db, self.cfg)
                line = f"{weapon} [{source}] — {note}"
                (removed if status == "removed_deferred" else kept).append(line)
                if weapon in self.cfg.ammo_exclude:
                    continue
                ammo = self.eqp.start_ammo(weapon, self.db)
                if ammo:
                    removed.append(f"{ammo.section} — стартовые патроны {ammo.boxes_min}..{ammo.boxes_max} коробок")

        new: list[str] = []
        if self.report is not None:
            for roll in self.report.ordinary:
                if roll.p_at_least_one > 0:
                    new.append(f"{roll.section} — {roll.p_at_least_one * 100:.1f}%")
            for weapon in self.report.ammo:
                for ammo in weapon.candidates:
                    new.append(f"{ammo.section} — {ammo.p_any * 100:.1f}% (для {weapon.weapon})")

        def add_line(tag: str, prefix: str, items: list[str]) -> None:
            self.diff_text.insert("end", prefix, tag)
            self.diff_text.insert(
                "end",
                (" " + "; ".join(items) if items else " —") + "\n",
                "dim" if not items else tag,
            )

        add_line("removed", "Удалится:", removed)
        add_line("kept", "Останется:", kept)
        add_line("new", "Заспавнится:", new)
        self.diff_text.configure(state="disabled")

    def _item_details_text(self, roll: OrdinaryRoll) -> str:
        lines = [
            f"{roll.section}",
            f"{self.texts.translate(self.db.inv_name_id(roll.section), '')}",
            "",
            f"Шанс в таблице: {roll.raw_chance:.4f} ({roll.raw_chance * 100:.3f}%)",
            f"Эффективный шанс: {roll.chance:.4f} ({roll.chance * 100:.2f}%)",
            f"Множитель уровня: {roll.level_multiplier:g}",
            f"Количество: {roll.count_min:g}..{roll.count_max:g}",
            f"P(>=1): {roll.p_at_least_one * 100:.2f}%",
            f"Матожидание: {roll.expected_count:.3f}",
            f"Цена: {self.db.cost(roll.section):.1f}",
            f"Вес: {self.db.weight(roll.section):.2f}",
        ]
        if roll.chance <= 0 and roll.raw_chance > 0:
            lines.append("")
            lines.append("ВНИМАНИЕ: 1000*value < 1, math.random(1000) никогда не сработает.")
        return "\n".join(lines)

    # ================================================================== ammo
    def _refresh_ammo(self) -> None:
        if self.report is None:
            return
        for item in self.ammo_tree.get_children():
            self.ammo_tree.delete(item)
        total_rounds = 0.0
        total_boxes = 0.0
        for weapon in self.report.ammo:
            if weapon.warnings and not weapon.candidates:
                self.ammo_tree.insert(
                    "", "end",
                    values=(weapon.source, weapon.weapon, "—", "", "", "", "", "", "", "; ".join(weapon.warnings)),
                    tags=("warn",),
                )
                continue
            for ammo in weapon.candidates:
                total_rounds += ammo.expected_rounds
                total_boxes += ammo.expected_boxes
                note = "; ".join(weapon.warnings) if weapon.warnings else ""
                self.ammo_tree.insert(
                    "", "end",
                    values=(
                        weapon.source,
                        weapon.weapon,
                        ammo.section,
                        f"{ammo.p_primary * 100:.1f}%",
                        f"{ammo.p_second * 100:.1f}%",
                        f"{ammo.p_any * 100:.1f}%",
                        f"{ammo.count_min}–{ammo.count_max}"
                        + (f" (2-й {ammo.second_count_min}–{ammo.second_count_max})" if ammo.p_second > 0 else ""),
                        f"{ammo.expected_rounds:.1f}",
                        f"{ammo.expected_boxes:.2f}",
                        note,
                    ),
                    tags=("warn",) if weapon.warnings else (),
                )
        self.ammo_summary_var.set(
            f"Ожидаемо патронов: {total_rounds:.1f}, коробок: {total_boxes:.2f}. "
            f"P(осн.)/P(2-й) — условные вероятности; P(есть) уже с учётом шанса рюкзака."
        )

    # ================================================================== spawn
    def _refresh_spawn_pool(self) -> None:
        cid = self.character_var.get()
        self.spawn_pool.delete(0, "end")
        pool = self.profiles.pool_for_character(cid)
        for profile in pool:
            self.spawn_pool.insert("end", profile.id)
        if pool:
            self.spawn_pool.selection_set(0)
            self._refresh_spawn_profile()
        else:
            self.spawn_profile_info.set(f"Для '{cid}' не найдено профилей")
            for item in self.spawn_weapon_tree.get_children():
                self.spawn_weapon_tree.delete(item)
            self.spawn_supply_scroll.clear()

    def _selected_spawn_profile(self) -> Profile | None:
        selection = self.spawn_pool.curselection()
        if not selection:
            return None
        pid = self.spawn_pool.get(selection[0])
        return self.profiles.profile(pid)

    def _refresh_spawn_profile(self) -> None:
        profile = self._selected_spawn_profile()
        if profile is None:
            return
        self.spawn_profile_info.set(
            f"{profile.id} • {profile.community} • rank {profile.rank:g} "
            f"({rank_category_eqp(profile.rank)}) • класс {', '.join(profile.classes) or '—'} "
            f"• visual {profile.visual or '—'}"
        )
        for item in self.spawn_weapon_tree.get_children():
            self.spawn_weapon_tree.delete(item)
        weapon_sections: list[str] = []
        rank_weapons = self.eqp.rank_weapons(profile.community, profile.rank, profile.id)
        if rank_weapons is None:
            self.spawn_weapon_tree.insert("", "end", values=("—", "нет оружия (skip_npc_names или нет таблицы)", "", ""))
        else:
            for list_name, choices in (
                ("first", rank_weapons.first),
                ("second", rank_weapons.second),
                ("knife", rank_weapons.knife),
            ):
                for choice in choices:
                    if choice.section not in weapon_sections:
                        weapon_sections.append(choice.section)
                    self.spawn_weapon_tree.insert(
                        "", "end",
                        values=(
                            list_name,
                            choice.section,
                            f"{choice.probability * 100:.1f}%",
                            self._short_name(choice.section),
                        ),
                    )
            self.spawn_weapon_tree.insert(
                "", "end",
                values=("second_chance", "", f"{rank_weapons.second_chance * 100:.0f}%", "шанс выдать second"),
            )
        ammo_parts = []
        seen_ammo: set[str] = set()
        for section in weapon_sections:
            if section in self.cfg.ammo_exclude:
                continue
            ammo = self.eqp.start_ammo(section, self.db)
            if ammo and ammo.section not in seen_ammo:
                seen_ammo.add(ammo.section)
                ammo_parts.append(
                    f"{ammo.section}: {ammo.boxes_min}–{ammo.boxes_max} коробок "
                    f"({ammo.rounds_min}–{ammo.rounds_max} патр.)"
                )
        self.spawn_ammo_info.set("Стартовые патроны: " + ("; ".join(ammo_parts) if ammo_parts else "нет"))
        self._refresh_spawn_supplies(profile)

    def _refresh_spawn_supplies(self, profile: Profile) -> None:
        self.spawn_supply_scroll.clear()
        self._photo_refs.clear()
        entries = list(profile.supplies)
        intended = self.spawn_intended_var.get()
        # C++ always spawns a PDA for every stalker/trader
        rows: list[tuple[str, float, int, str, str]] = []
        rows.append(("device_pda", 1.0, 1, "удаляется", "C++ spawn_item('device_pda')"))
        for entry in entries:
            status, note = classify_keep_status(
                entry.section, profile.community, self.db, self.cfg, intended=intended
            )
            rows.append((entry.section, entry.p_at_least_one, entry.count, status, note))
        columns = 6
        for idx, (section, chance, count, status, note) in enumerate(rows):
            row, col = divmod(idx, columns)
            bg = CARD_BG_HIGH if chance >= 0.5 else (CARD_BG_MID if chance >= 0.1 else CARD_BG_LOW)
            if status == "removed_deferred":
                bg = "#3a2020"
            card = tk.Frame(self.spawn_supply_scroll.inner, bg=bg, bd=1, relief="solid", padx=4, pady=4)
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            photo = ImageTk.PhotoImage(self.icons.icon(section, self.db, 56))
            self._photo_refs.append(photo)
            tk.Label(card, image=photo, bg=bg).pack()
            tk.Label(card, text=self._short_name(section), bg=bg, fg=CARD_FG,
                     font=("Segoe UI", 8, "bold"), wraplength=104, justify="center").pack()
            tk.Label(card, text=f"{chance * 100:.1f}% ×{count}", bg=bg, fg=CARD_FG,
                     font=("Segoe UI", 9)).pack()
            status_label = {
                "kept": "останется",
                "removed_deferred": "удалится",
                "kept_condition": "condition",
            }.get(status, status)
            tk.Label(card, text=status_label, bg=bg,
                     fg="#ff9b9b" if status == "removed_deferred" else "#9be3a0",
                     font=("Segoe UI", 7)).pack()
            ToolTip(card, f"{section}\n{note}\nИсточник: профиль")
        for col in range(columns):
            self.spawn_supply_scroll.inner.columnconfigure(col, weight=1)

    def _apply_spawn_to_loot(self) -> None:
        profile = self._selected_spawn_profile()
        if profile is None:
            return
        self.community_var.set(profile.community or "stalker")
        self.rank_var.set(int(profile.rank))
        self.profile_var.set(profile.id)
        self.trader_var.set(profile.community.lower() == "trader")
        self._update_rank_label()
        self._schedule_recalc(immediate=True)

    def _loot_from_spawn_profile(self) -> None:
        profile = self._selected_spawn_profile()
        if profile is None:
            return
        self.community_var.set(profile.community or "stalker")
        self.rank_var.set(int(profile.rank))
        self.profile_var.set(profile.id)
        self.trader_var.set(profile.community.lower() == "trader")
        first, second, knife = self.eqp.sample_loadout(profile.community, profile.rank, profile.id)
        self.slot1_var.set(first or "— нет —")
        self.slot2_var.set(second or "— нет —")
        self.backpack_list.delete(0, "end")
        if knife:
            self.backpack_list.insert("end", knife)
        self._update_rank_label()
        self.notebook.select(self.loot_tab)
        self._schedule_recalc(immediate=True)

    # ================================================================== simulation
    def _run_simulation(self) -> None:
        if self._sim_thread and self._sim_thread.is_alive():
            return
        try:
            n = int(self.sim_n_var.get())
        except ValueError:
            n = 5000
        seed_text = self.sim_seed_var.get().strip()
        seed = int(seed_text) if seed_text else None
        community = "trader" if self.trader_var.get() else self.community_var.get()
        args = (
            self.cfg, self.db, community, self._rank(), self.level_var.get(),
            self._difficulty(), self._loadout(), n, seed,
        )
        self.sim_button.configure(state="disabled")
        self.sim_progress.start(12)
        self.sim_status_var.set("Считаю…")

        def worker() -> None:
            try:
                result = simulate(*args)
                self.after(0, lambda: self._sim_done(result))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda: self._sim_failed(exc))

        self._sim_thread = threading.Thread(target=worker, daemon=True)
        self._sim_thread.start()

    def _sim_failed(self, exc: Exception) -> None:
        self.sim_progress.stop()
        self.sim_button.configure(state="normal")
        self.sim_status_var.set("Ошибка")
        messagebox.showerror("Симуляция", str(exc))
        traceback.print_exc()

    def _sim_done(self, result: SimulationResult) -> None:
        self._sim_result = result
        self.sim_progress.stop()
        self.sim_button.configure(state="normal")
        self.sim_status_var.set(f"{result.n} прогонов за {result.elapsed:.2f} с")
        for item in self.sim_tree.get_children():
            self.sim_tree.delete(item)
        theoretical = {r.section: r.p_at_least_one for r in (self.report.ordinary if self.report else [])}
        if self.report:
            for weapon in self.report.ammo:
                for ammo in weapon.candidates:
                    theoretical[ammo.section] = max(theoretical.get(ammo.section, 0.0), ammo.p_any)
        for section in sorted(result.runs_with, key=lambda s: -result.runs_with[s]):
            self.sim_tree.insert(
                "", "end",
                values=(
                    section,
                    f"{result.empirical_chance(section) * 100:.2f}%",
                    f"{result.mean_count(section):.3f}",
                    result.max_count.get(section, 0),
                    f"{theoretical.get(section, 0.0) * 100:.2f}%",
                    self._short_name(section),
                ),
            )
        if result.total_value:
            mean_value = sum(result.total_value) / len(result.total_value)
            mean_weight = sum(result.total_weight) / len(result.total_weight)
            mean_items = sum(result.total_items) / len(result.total_items)
            self.sim_summary_var.set(
                f"Средняя стоимость: {mean_value:.1f}    Средний вес: {mean_weight:.2f} кг    "
                f"Среднее число предметов: {mean_items:.2f}"
            )
            self._draw_histogram(self.sim_canvas, result.total_value)
        else:
            self.sim_summary_var.set("Нет данных")

    def _draw_histogram(self, canvas: tk.Canvas, values: list[float]) -> None:
        canvas.delete("all")
        if not values:
            return
        width = max(200, canvas.winfo_width() or 600)
        height = max(120, canvas.winfo_height() or 170)
        bins = 24
        lo, hi = min(values), max(values)
        if hi <= lo:
            hi = lo + 1.0
        step = (hi - lo) / bins
        counts = [0] * bins
        for value in values:
            idx = min(bins - 1, int((value - lo) / step))
            counts[idx] += 1
        max_count = max(counts) or 1
        bar_w = (width - 40) / bins
        base_y = height - 22
        for i, count in enumerate(counts):
            bar_h = (count / max_count) * (height - 45)
            x1 = 30 + i * bar_w
            x2 = x1 + bar_w - 2
            y1 = base_y - bar_h
            canvas.create_rectangle(x1, y1, x2, base_y, fill="#3b7f5a", outline="")
        canvas.create_line(28, base_y, width - 8, base_y, fill="#666")
        canvas.create_text(30, 10, anchor="w", fill="#aaa",
                           text=f"мин {lo:.0f} / среднее {sum(values)/len(values):.1f} / макс {hi:.0f}")

    # ================================================================== config
    def _ensure_config_tab(self) -> None:
        if self._config_built:
            return
        self._build_config_tab()

    def _build_config_tab(self) -> None:
        top = ttk.Frame(self.config_tab)
        top.pack(fill="x", padx=6, pady=6)
        ttk.Button(top, text="Показать diff", command=self._show_diff).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="Сохранить в конфиги", command=self._save_config).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="Перечитать", command=self._reload_config).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="Список ошибок", command=self._show_lint).pack(side="left", padx=(0, 6))
        ttk.Label(top, text="Правки применяются сразу, запись — только по кнопке.").pack(side="left", padx=8)

        self.config_notebook = ttk.Notebook(self.config_tab)
        self.config_notebook.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        self.cfg_comm_frame = ttk.Frame(self.config_notebook)
        self.cfg_count_frame = ttk.Frame(self.config_notebook)
        self.cfg_level_frame = ttk.Frame(self.config_notebook)
        self.cfg_ammo_frame = ttk.Frame(self.config_notebook)
        self.cfg_capsule_frame = ttk.Frame(self.config_notebook)
        self.cfg_lists_frame = ttk.Frame(self.config_notebook)
        self.config_notebook.add(self.cfg_comm_frame, text="Сообщества")
        self.config_notebook.add(self.cfg_count_frame, text="Количества")
        self.config_notebook.add(self.cfg_level_frame, text="Уровни")
        self.config_notebook.add(self.cfg_ammo_frame, text="Патроны")
        self.config_notebook.add(self.cfg_capsule_frame, text="Капсула")
        self.config_notebook.add(self.cfg_lists_frame, text="Списки")
        self.config_notebook.bind("<<NotebookTabChanged>>", lambda e: self._refresh_config_editors())

        self._build_cfg_communities()
        self._build_cfg_counts()
        self._build_cfg_levels()
        self._build_cfg_ammo()
        self._build_cfg_capsule()
        self._build_cfg_lists()
        self._config_built = True
        self._refresh_config_editors()

    def _build_cfg_communities(self) -> None:
        top = ttk.Frame(self.cfg_comm_frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Фракция:").pack(side="left")
        self.cfg_community_var = tk.StringVar(value=self.community_var.get())
        self.cfg_community_combo = ttk.Combobox(
            top, textvariable=self.cfg_community_var, values=sorted(self.cfg.communities),
            width=18, state="readonly",
        )
        self.cfg_community_combo.pack(side="left", padx=(2, 10))
        self.cfg_community_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_cfg_communities())

        add = ttk.Frame(self.cfg_comm_frame)
        add.pack(fill="x", padx=4, pady=(0, 4))
        ttk.Label(add, text="Добавить предмет:").pack(side="left")
        self.cfg_add_item_var = tk.StringVar()
        self.cfg_add_item_combo = ttk.Combobox(
            add, textvariable=self.cfg_add_item_var, width=34, state="readonly"
        )
        self.cfg_add_item_combo.pack(side="left", padx=(2, 6))
        ttk.Button(add, text="Добавить", command=self._add_community_item).pack(side="left")

        self.cfg_comm_scroll = ScrollFrame(self.cfg_comm_frame)
        self.cfg_comm_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _cfg_row(self, parent, row: int, label: str, value: str, callback, note: str = "") -> None:
        ttk.Label(parent, text=label, width=28, anchor="w").grid(row=row, column=0, sticky="w", padx=(4, 8), pady=2)
        var = tk.StringVar(value=value)
        entry = ttk.Entry(parent, textvariable=var, width=16)
        entry.grid(row=row, column=1, sticky="w", pady=2)
        if note:
            ttk.Label(parent, text=note, foreground="#888").grid(row=row, column=2, sticky="w", padx=6)
        committed = {"value": value}

        def commit(_event=None) -> None:
            new_value = var.get().strip()
            if new_value == committed["value"]:
                return
            try:
                callback(new_value)
                committed["value"] = new_value
            except ValueError:
                var.set(committed["value"])

        entry.bind("<Return>", commit)
        entry.bind("<FocusOut>", commit)

    def _refresh_cfg_communities(self) -> None:
        self.cfg_comm_scroll.clear()
        community = self.cfg_community_var.get()
        table = self.cfg.community_table(community)
        for row, (section, value) in enumerate(sorted(table.items())):
            def make_cb(sec=section):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.communities[community][sec] = val
                    self._record_override(community, sec, f"{val:g}", "misc/death_items_by_communities.ltx")
                    self._schedule_recalc()
                return cb
            raw = f"{value:g}"
            effective = min(1.0, math.floor(max(0.0, value) * 1000.0) / 1000.0)
            note = f"эффективно {effective * 100:.2f}%"
            self._cfg_row(self.cfg_comm_scroll.inner, row, section, raw, make_cb(), note)
        ttk.Label(
            self.cfg_comm_scroll.inner,
            text="Пустое значение = 0. Значения < 0.001 не срабатывают из-за math.random(1000).",
            foreground="#888",
        ).grid(row=len(table) + 1, column=0, columnspan=3, sticky="w", padx=4, pady=6)

        all_items: set[str] = set()
        for count_table in self.cfg.counts.values():
            all_items.update(count_table.keys())
        missing = sorted(all_items - set(table))
        self.cfg_add_item_combo.configure(values=missing)
        if missing and self.cfg_add_item_var.get() not in missing:
            self.cfg_add_item_var.set(missing[0])

    def _add_community_item(self) -> None:
        community = self.cfg_community_var.get()
        section = self.cfg_add_item_var.get()
        if not section:
            return
        self.cfg.communities.setdefault(community, {})[section] = 0.01
        self._record_override(community, section, "0.01", "misc/death_items_by_communities.ltx")
        self._refresh_cfg_communities()
        self._schedule_recalc()

    def _build_cfg_counts(self) -> None:
        top = ttk.Frame(self.cfg_count_frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Сложность:").pack(side="left")
        self.cfg_count_diff_var = tk.StringVar(value=DIFFICULTY_LABELS[self._difficulty()])
        combo = ttk.Combobox(
            top, textvariable=self.cfg_count_diff_var, values=DIFFICULTY_LABELS, width=18, state="readonly"
        )
        combo.pack(side="left", padx=(2, 10))
        combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_cfg_counts())
        self.cfg_count_scroll = ScrollFrame(self.cfg_count_frame)
        self.cfg_count_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _refresh_cfg_counts(self) -> None:
        self.cfg_count_scroll.clear()
        try:
            difficulty = DIFFICULTY_LABELS.index(self.cfg_count_diff_var.get())
        except ValueError:
            difficulty = 0
        table = self.cfg.counts.get(difficulty, {})
        for row, (section, count) in enumerate(sorted(table.items())):
            def make_cb(sec=section):
                def cb(new_value: str) -> None:
                    parts = [p.strip() for p in new_value.split(",") if p.strip()]
                    lo = float(parts[0].replace(",", "."))
                    hi = float(parts[1].replace(",", ".")) if len(parts) > 1 else lo
                    self.cfg.counts[difficulty][sec] = CountRange(lo, hi)
                    self._record_override(
                        f"item_count_{difficulty}", sec, f"{lo:g}, {hi:g}",
                        "misc/death_items_count.ltx",
                    )
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_count_scroll.inner, row, section, f"{count.min:g}, {count.max:g}", make_cb())

    def _build_cfg_levels(self) -> None:
        top = ttk.Frame(self.cfg_level_frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Уровень:").pack(side="left")
        self.cfg_level_var = tk.StringVar(value=self.level_var.get())
        self.cfg_level_combo = ttk.Combobox(
            top, textvariable=self.cfg_level_var,
            values=[x for x in sorted(self.cfg.levels) if x != "default"] + ["default"],
            width=18, state="readonly",
        )
        self.cfg_level_combo.pack(side="left", padx=(2, 10))
        self.cfg_level_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_cfg_levels())
        self.cfg_level_scroll = ScrollFrame(self.cfg_level_frame)
        self.cfg_level_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _refresh_cfg_levels(self) -> None:
        self.cfg_level_scroll.clear()
        level = self.cfg_level_var.get()
        table = self.cfg.levels.get(level, {})
        for row, (section, value) in enumerate(sorted(table.items())):
            def make_cb(sec=section):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.levels[level][sec] = val
                    self._record_override(level, sec, f"{val:g}", "misc/death_items_by_levels.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_level_scroll.inner, row, section, f"{value:g}", make_cb())

    def _build_cfg_ammo(self) -> None:
        top = ttk.Frame(self.cfg_ammo_frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Ранг:").pack(side="left")
        self.cfg_rank_var = tk.StringVar(value="novice")
        combo = ttk.Combobox(
            top, textvariable=self.cfg_rank_var, values=list(RANK_CATEGORIES),
            width=16, state="readonly",
        )
        combo.pack(side="left", padx=(2, 10))
        combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_cfg_ammo())
        self.cfg_ammo_scroll = ScrollFrame(self.cfg_ammo_frame)
        self.cfg_ammo_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _refresh_cfg_ammo(self) -> None:
        self.cfg_ammo_scroll.clear()
        row = 0
        ttk.Label(self.cfg_ammo_scroll.inner, text="[ammo_drop]", font=("Segoe UI", 9, "bold")).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=4, pady=(4, 2)
        )
        row += 1
        for key in ("second_type_chance", "second_type_count_mult",
                    "inventory_weapon_ammo_chance", "inventory_ammo_count_mult"):
            def make_cb(k=key):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.ammo_drop[k] = val
                    self._record_override("ammo_drop", k, f"{val:g}", "misc/death_generic.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_ammo_scroll.inner, row, key, f"{self.cfg.ammo_drop.get(key, 0):g}", make_cb())
            row += 1

        ttk.Label(self.cfg_ammo_scroll.inner, text="[difficulty_multiplier]", font=("Segoe UI", 9, "bold")).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=4, pady=(10, 2)
        )
        row += 1
        for name in DIFFICULTY_NAMES.values():
            def make_cb(n=name):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.difficulty[n] = val
                    self._record_override("difficulty_multiplier", n, f"{val:g}", "misc/death_generic.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_ammo_scroll.inner, row, name, f"{self.cfg.difficulty.get(name, 1):g}", make_cb())
            row += 1

        ttk.Label(self.cfg_ammo_scroll.inner, text="[ammo_base_multiplier]", font=("Segoe UI", 9, "bold")).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=4, pady=(10, 2)
        )
        row += 1
        for section, value in sorted(self.cfg.ammo_base.items()):
            def make_cb(sec=section):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.ammo_base[sec] = val
                    self._record_override("ammo_base_multiplier", sec, f"{val:g}", "misc/death_generic.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_ammo_scroll.inner, row, section, f"{value:g}", make_cb())
            row += 1

        rank = self.cfg_rank_var.get()
        ttk.Label(self.cfg_ammo_scroll.inner, text=f"[rank_{rank}]",
                  font=("Segoe UI", 9, "bold")).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=4, pady=(10, 2)
        )
        row += 1
        for (rc, section), value in sorted(self.cfg.rank_mults.items()):
            if rc != rank:
                continue
            def make_cb(sec=section, r=rank):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.rank_mults[(r, sec)] = val
                    self._record_override(f"rank_{r}", sec, f"{val:g}", "misc/death_generic.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_ammo_scroll.inner, row, section, f"{value:g}", make_cb())
            row += 1

    def _build_cfg_capsule(self) -> None:
        self.cfg_capsule_scroll = ScrollFrame(self.cfg_capsule_frame)
        self.cfg_capsule_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _build_cfg_lists(self) -> None:
        self.cfg_list_widgets: dict[str, tk.Text] = {}
        for idx, (key, title) in enumerate(
            (
                ("keep_items", "keep_items (не удалять)"),
                ("ammo_sections", "ammo_sections (пересоздавать)"),
                ("ammo_drop_exclude", "ammo_drop_exclude (без патронов)"),
            )
        ):
            frame = ttk.LabelFrame(self.cfg_lists_frame, text=title)
            frame.grid(row=0, column=idx, sticky="nsew", padx=4, pady=4)
            text = tk.Text(frame, width=34, height=24, font=("Consolas", 9))
            text.pack(fill="both", expand=True)
            self.cfg_list_widgets[key] = text
        for idx in range(3):
            self.cfg_lists_frame.columnconfigure(idx, weight=1)
        self.cfg_lists_frame.rowconfigure(0, weight=1)
        ttk.Label(
            self.cfg_lists_frame,
            text="Списки в v1 только для чтения. Редактирование — в death_generic.ltx.",
            foreground="#888",
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 4))

    def _refresh_cfg_lists(self) -> None:
        values = {
            "keep_items": self.cfg.keep_items,
            "ammo_sections": self.cfg.ammo_sections,
            "ammo_drop_exclude": self.cfg.ammo_exclude,
        }
        for key, widget in self.cfg_list_widgets.items():
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", "\n".join(values[key]))
            widget.configure(state="disabled")

    def _refresh_cfg_capsule(self) -> None:
        self.cfg_capsule_scroll.clear()
        row = 0
        for rank in RANK_CATEGORIES:
            row = self._capsule_block(row, rank)

    def _capsule_block(self, row: int, rank: str) -> int:
        ttk.Label(self.cfg_capsule_scroll.inner, text=f"[capsule_{rank}]",
                  font=("Segoe UI", 9, "bold")).grid(row=row, column=0, columnspan=3, sticky="w", padx=4, pady=(8, 2))
        row += 1
        settings = self.cfg.capsule.setdefault(rank, {"chance": 0.0, "max_artefacts": 0.0})
        for key in ("chance", "max_artefacts"):
            def make_cb(r=rank, k=key):
                def cb(new_value: str) -> None:
                    val = float(new_value.replace(",", "."))
                    self.cfg.capsule[r][k] = val
                    self._record_override(f"capsule_{r}", k, f"{val:g}", "misc/death_generic.ltx")
                    self._schedule_recalc()
                return cb
            self._cfg_row(self.cfg_capsule_scroll.inner, row, key, f"{settings.get(key, 0):g}", make_cb())
            row += 1
        return row

    def _refresh_config_editors(self) -> None:
        if not self._config_built:
            return
        tab = self.config_notebook.index("current")
        if tab == 0:
            self.cfg_community_var.set(self.community_var.get())
            self._refresh_cfg_communities()
        elif tab == 1:
            self._refresh_cfg_counts()
        elif tab == 2:
            self._refresh_cfg_levels()
        elif tab == 3:
            self._refresh_cfg_ammo()
        elif tab == 4:
            self._refresh_cfg_capsule()
        elif tab == 5:
            self._refresh_cfg_lists()

    def _record_override(self, section: str, key: str, value: str, fallback_file: str) -> None:
        file = self.cfg.source_for(section, key) or fallback_file
        self.overrides[(file, section, key)] = Override(file=file, section=section, key=key, value=value)
        apply_overrides(self.cfg, list(self.overrides.values()))

    # ================================================================== config save / diff
    def _show_diff(self) -> None:
        try:
            diff = build_diff(paths.CONFIG_DIR, list(self.overrides.values()))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Diff", str(exc))
            return
        window = tk.Toplevel(self)
        window.title("Diff")
        window.geometry("1000x700")
        text = tk.Text(window, wrap="none", font=("Consolas", 9))
        text.pack(fill="both", expand=True)
        text.insert("1.0", diff or "Нет изменений")
        text.configure(state="disabled")

    def _save_config(self) -> None:
        if not self.overrides:
            messagebox.showinfo("Сохранение", "Нет изменений.")
            return
        if not messagebox.askyesno(
            "Сохранение",
            f"Записать {len(self.overrides)} правок в OLR/gamedata/config?\n"
            "Бэкапы будут сохранены в death_manager_lab/backups/.",
        ):
            return
        try:
            written = save_overrides(paths.CONFIG_DIR, list(self.overrides.values()))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Сохранение", str(exc))
            return
        self.overrides.clear()
        self._reload_config()
        messagebox.showinfo("Сохранение", "Записано файлов: " + str(len(written)))

    def _reload_config(self) -> None:
        self.overrides.clear()
        self.cfg = load_death_config(item_db=self.db)
        self.community_combo.configure(values=sorted(self.cfg.communities))
        self.level_combo.configure(values=[x for x in sorted(self.cfg.levels) if x != "default"] + ["default"])
        if self._config_built:
            self.cfg_community_combo.configure(values=sorted(self.cfg.communities))
            self.cfg_level_combo.configure(
                values=[x for x in sorted(self.cfg.levels) if x != "default"] + ["default"]
            )
        self._refresh_config_editors()
        self._schedule_recalc(immediate=True)
        self.status_var.set("Конфиги перечитаны")

    def _show_lint(self) -> None:
        issues = lint_all(self.cfg, self.db, self.eqp, self.profiles)
        window = tk.Toplevel(self)
        window.title(f"Список ошибок — {len(issues)} замечаний")
        window.geometry("1300x700")
        cols = ("severity", "category", "section", "message", "file")
        tree = ttk.Treeview(window, columns=cols, show="headings")
        for col, title, width in (
            ("severity", "Уровень", 80), ("category", "Категория", 180),
            ("section", "Секция", 200), ("message", "Сообщение", 620), ("file", "Файл", 220),
        ):
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="w", stretch=(col == "message"))
        for issue in issues:
            tree.insert("", "end", values=(issue.severity, issue.category, issue.section, issue.message, issue.file))
        tree.tag_configure("error", background="#4a2020", foreground="#ffffff")
        tree.tag_configure("warning", background="#4a3f20", foreground="#ffffff")
        for item in tree.get_children():
            values = tree.item(item, "values")
            if values and values[0] == "error":
                tree.item(item, tags=("error",))
            elif values and values[0] == "warning":
                tree.item(item, tags=("warning",))
        vsb = ttk.Scrollbar(window, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    # ================================================================== misc
    def _open_docs(self) -> None:
        path = paths.TOOL_DIR / "docs"
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            messagebox.showinfo("Docs", str(path))

    def _open_tool_folder(self) -> None:
        try:
            os.startfile(paths.TOOL_DIR)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            messagebox.showinfo("Инструмент", str(paths.TOOL_DIR))

    def _choose_gamedata(self) -> None:
        initial = Path(self._settings.get("gamedata") or (paths.WORKSPACE / "OLR" / "gamedata"))
        selected = filedialog.askdirectory(
            parent=self,
            title="Папка gamedata",
            initialdir=str(initial if initial.exists() else paths.WORKSPACE),
        )
        if not selected:
            return
        path = Path(selected)
        if not (path / "config" / "system.ltx").exists() or not (path / "scripts").is_dir():
            messagebox.showerror(
                "Геймдата",
                "В выбранной папке нет config/system.ltx или scripts.\n"
                "Укажите корень gamedata (не config).",
                parent=self,
            )
            return
        self._settings["gamedata"] = str(path)
        self._save_settings()
        messagebox.showinfo(
            "Геймдата",
            "Путь сохранён. Перезапустите приложение, чтобы перечитать конфиги.",
            parent=self,
        )

    def _update_icons(self) -> None:
        source = Path(self._settings.get("icon_source") or paths.DEFAULT_ICON_DDS)
        selected = filedialog.askopenfilename(
            parent=self,
            title="Выберите атлас иконок (DDS или PNG)",
            initialdir=str(source.parent if source.parent.exists() else paths.WORKSPACE),
            filetypes=[("DDS/PNG", "*.dds *.png"), ("DDS", "*.dds"), ("PNG", "*.png"), ("Все файлы", "*.*")],
        )
        if not selected:
            return
        src = Path(selected)
        try:
            convert_icon_atlas(src, paths.LOCAL_ICONS)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Иконки", f"Не удалось сконвертировать:\n{exc}", parent=self)
            return
        self._settings["icon_source"] = str(src)
        self._save_settings()
        self.icons.reload(paths.LOCAL_ICONS)
        self._refresh_loot()
        self._refresh_spawn_profile()
        messagebox.showinfo(
            "Иконки",
            f"Атлас сохранён локально:\n{paths.LOCAL_ICONS}",
            parent=self,
        )

    def _about(self) -> None:
        messagebox.showinfo(
            "О программе",
            "OLR death_manager lab\n\n"
            "Интерактивный просмотрщик и редактор лута death_manager.\n"
            f"Gamedata: {self._settings.get('gamedata', '—')}\n"
            f"Иконки: {self.icons.atlas_path}\n"
            "Документация: docs/death_manager.md (в папке программы)",
        )

    def _apply_settings_to_ui(self) -> None:
        data = self._settings
        self.community_var.set(data.get("community", "stalker"))
        self.rank_var.set(int(data.get("rank", 300)))
        self.level_var.set(data.get("level", "l01_escape"))
        self.difficulty_var.set(data.get("difficulty", DIFFICULTY_LABELS[1]))
        self.slot1_var.set(data.get("slot1", "— нет —"))
        self.slot2_var.set(data.get("slot2", "— нет —"))
        self.backpack_list.delete(0, "end")
        for section in data.get("backpack", []):
            self.backpack_list.insert("end", section)
        self.profile_var.set(data.get("profile", "— вручную —"))
        char = data.get("character")
        chars = [c.id for c in self.profiles.all_characters()]
        if char in chars:
            self.character_var.set(char)
        elif chars:
            self.character_var.set(chars[0])
        self._refresh_spawn_pool()

    def _save_settings(self) -> None:
        data = dict(self._settings)
        data.update({
            "community": self.community_var.get(),
            "rank": self._rank(),
            "level": self.level_var.get(),
            "difficulty": self.difficulty_var.get(),
            "slot1": self.slot1_var.get(),
            "slot2": self.slot2_var.get(),
            "backpack": list(self.backpack_list.get(0, "end")),
            "profile": self.profile_var.get(),
            "character": self.character_var.get(),
        })
        self._settings = data
        save_settings(SETTINGS_PATH, data)

    def _on_close(self) -> None:
        self._save_settings()
        self.destroy()


HELP_TEXT = """death_manager lab

Вкладка «Лут: спавн / смерть»:
  • слева — стартовый инвентарь выбранного профиля (supplies, оружие, патроны)
    и что с ним сделает keep_item;
  • справа — сгенерированный death_manager лут, включая патроны;
  • внизу — что удалится, что останется, что заспавнится;
  • иконки — общий shared/assets/icons_equipment.png (сетка 50×50).

Формулы:
  p_eff = floor(1000 * value) / 1000
  n ~ math.random(min, max)
  P(>=1) = 1 - E[(1 - p_eff)^n]
  E[count] = E[n] * p_eff

Патроны:
  основной тип выбирается по весу ammo_base_multiplier * rank_*;
  второй тип — 25% от оставшихся кандидатов;
  количество: floor(random(min,max) * count_mult), затем * difficulty;
  коробки: ceil(rounds / box_size).

Что важно:
  • value < 0.001 в таблице фракции не срабатывает: math.random(1000) >= 1;
  • keep_item возвращает false, но движок возврат не проверяет;
    удаляются только предметы, попавшие в schedule_release();
  • detector_geiger/advances/elite и ammo_9x18_pbp не имеют множителя уровня;
  • у фракций trader/sky/iskateli/lastday/actor_killer нет таблиц лута.

Настройки: Настройки → Путь к gamedata… / Обновить иконки…
Документация: docs/death_manager.md (в папке программы)
Проблемы: docs/death_manager_issues.md
"""


def run() -> None:
    app = LabApp()
    app._ensure_config_tab()
    app.mainloop()
