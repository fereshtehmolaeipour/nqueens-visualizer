"""رابط گرافیکی تیرهٔ Tkinter برای نمایش و مقایسهٔ سه الگوریتم N وزیر.

ساختار پنجره
    زبانهٔ «نمایش الگوریتم»:
        انتخاب الگوریتم، کنترل پخش، آمار، صفحهٔ شطرنج، گزارش رویدادها
    زبانهٔ «مقایسه الگوریتم‌ها»:
        معیارسنجی بدون انیمیشن، جدول، نمودار، خروجی CSV

قانون مهم پخش
    صفحه و آمار فقط وقتی عوض می‌شوند که حل‌کننده یک رویداد واقعی بدهد.
    زمان‌بندی با root.after است؛ روی نخ UI هرگز time.sleep صدا زده نمی‌شود.

سه نوع جریان نمایش
    عقب‌گرد: رویدادهای solver.solve
    بررسی پیشرو: رویدادهای forward_checking.iter_forward_checking
    ژنتیک: عکس نسل‌های genetic_algorithm.iter_genetic
"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Iterator
from tkinter import filedialog, ttk
from typing import Optional

os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")

from benchmark import (
    EVALUATION_DEFINITIONS,
    BenchmarkReport,
    export_csv,
    run_benchmark,
)
from forward_checking import (
    ASSIGN,
    BACKTRACK,
    DOMAIN_PRUNE,
    DOMAIN_WIPEOUT,
    SELECT_VARIABLE,
    ForwardCheckingEvent,
    iter_forward_checking,
)
from genetic_algorithm import GenerationSnapshot, attacking_pairs, iter_genetic
from solver import (
    CHECK,
    FINISH,
    MAX_N,
    MIN_N,
    PLACE,
    REJECT,
    REMOVE,
    SOLUTION,
    SolverEvent,
    is_valid_solution,
    solve,
)

NAVY = "#0b1220"
PANEL = "#152033"
INSET = "#0d1728"
LINE = "#2c3e58"
TEXT = "#f8fafc"
MUTED = "#94a3b8"
EMERALD = "#10b981"
EMERALD_DARK = "#047857"
YELLOW = "#fde047"
RED = "#ef4444"
GREEN = "#10b981"
ORANGE = "#fb923c"
GOLD = "#f6d36b"
LIGHT_SQUARE = "#e7eef6"
DARK_SQUARE = "#1d4e73"
SOLVED_LIGHT = "#6ee7b7"
SOLVED_DARK = "#0f766e"
CHART_BACKTRACKING = "#38bdf8"
CHART_FORWARD = "#10b981"
CHART_GENETIC = "#fb923c"
SELECT = "#38bdf8"
PRUNE = "#c4b5fd"
CONFLICT_QUEEN = "#fb7185"

ALGORITHMS = (
    ("backtracking", "عقب‌گرد"),
    ("forward_checking", "بررسی پیشرو + MRV"),
    ("genetic", "الگوریتم ژنتیک"),
)

FC_STATS = (
    ("attempted", "انتساب‌های آزمایشی"),
    ("constraint_checks", "بررسی قیدها"),
    ("domain_prunings", "حذف از دامنه"),
    ("mrv_selections", "انتخاب‌های MRV"),
    ("fc_backtracks", "بازگشت‌ها"),
    ("search_nodes", "گره‌های جستجو"),
    ("algorithm_time", "زمان الگوریتم"),
    ("visualization_time", "زمان نمایش"),
)
GA_STATS = (
    ("generation", "نسل جاری"),
    ("fitness_evaluations", "ارزیابی برازندگی"),
    ("best_fitness", "بهترین برازندگی"),
    ("attacking_pairs", "جفت‌های مهاجم"),
    ("population_size", "اندازه جمعیت"),
    ("ga_status", "نتیجه"),
    ("algorithm_time", "زمان الگوریتم"),
    ("visualization_time", "زمان نمایش"),
)
MARK_COLORS = {
    CHECK: YELLOW,
    REJECT: RED,
    PLACE: GREEN,
    REMOVE: ORANGE,
    ASSIGN: GREEN,
    SELECT_VARIABLE: SELECT,
    DOMAIN_PRUNE: PRUNE,
    DOMAIN_WIPEOUT: RED,
    BACKTRACK: ORANGE,
}

EVENT_FILL = {
    CHECK: YELLOW,
    REJECT: RED,
    PLACE: GREEN,
    REMOVE: ORANGE,
}

LEGEND = (
    (CHECK, "در حال بررسی"),
    (REJECT, "نقض قید"),
    (PLACE, "قرارگیری امن"),
    (REMOVE, "بازگشت به عقب"),
)

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

FONT_CANDIDATES = (
    "Vazirmatn",
    "Vazirmatn RD",
    "Vazir",
    "IRANSansX",
    "IRANSans",
    "Sahel",
    "Shabnam",
    "Tahoma",
    "Segoe UI",
    "Geeza Pro",
    "Damascus",
    "Arial Unicode MS",
    "Noto Naskh Arabic",
    "Noto Sans Arabic",
    "Arial",
    "Helvetica Neue",
    "Helvetica",
)

QUEEN_FONT_CANDIDATES = (
    "Apple Symbols",
    "Segoe UI Symbol",
    "DejaVu Sans",
    "Arial Unicode MS",
    "Noto Sans Symbols 2",
    "Noto Sans Symbols2",
    "Symbola",
)

STAT_ROWS = (
    ("checks", "تعداد بررسی‌ها"),
    ("rejects", "تعداد رد شده‌ها"),
    ("placements", "تعداد قرارگیری‌های موفق"),
    ("removals", "تعداد بازگشت‌ها"),
    ("recursive_calls", "تعداد فراخوانی بازگشتی"),
    ("depth", "عمق جستجو"),
    ("solutions", "تعداد راه‌حل‌ها"),
    ("algorithm_time", "زمان اجرای الگوریتم"),
    ("visualization_time", "زمان نمایش"),
)

STAT_TABLES = {
    "backtracking": STAT_ROWS,
    "forward_checking": FC_STATS,
    "genetic": GA_STATS,
}


def to_fa(value: object) -> str:
    """رقم‌های لاتین را برای نمایش فارسی تبدیل کن."""
    return str(value).translate(_FA_DIGITS)


def format_seconds(seconds: float) -> str:
    """مدت را به فارسی بنویس؛ زیر یک ثانیه با میلی‌ثانیه."""
    if seconds < 1:
        return f"{_fa_float(seconds * 1000, 1)} میلی‌ثانیه"
    return f"{_fa_float(seconds, 3)} ثانیه"


def _fa_float(value: float, digits: int) -> str:
    """عدد اعشاری را با رقم فارسی و ممیز فارسی بساز."""
    return to_fa(f"{value:.{digits}f}").replace(".", "٫")


def _first_family(root: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    """اولین فونت نصب‌شده از فهرست پیشنهادی را بردار."""
    families = set(tkfont.families(root))
    for name in candidates:
        if name in families:
            return name
    return fallback


class NQueensApp:
    """پنجرهٔ آموزشی که رویدادها / نسل‌ها را یکی‌یکی پخش می‌کند.

    حالت‌ها
        idle: هنوز generator ساخته نشده
        running: after خودکار رویداد بعدی را می‌گیرد
        paused: generator زنده است ولی پخش خودکار متوقف است
        done: جریان تمام شده
    """

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("N-Queens CSP Visualizer")
        self.root.configure(bg=NAVY)
        self.root.minsize(1100, 560)
        self._scroll_canvases: list[tk.Canvas] = []
        self._scroll_refresh: list = []
        self.family = _first_family(self.root, FONT_CANDIDATES, "TkDefaultFont")
        self.queen_font = _first_family(self.root, QUEEN_FONT_CANDIDATES, "")
        self.font_title = (self.family, 22, "bold")
        self.font_section = (self.family, 15, "bold")
        self.font_base = (self.family, 13)
        self.font_small = (self.family, 13)
        self.font_button = (self.family, 13, "bold")
        self.font_hint = (self.family, 12)

        self.n = MIN_N
        self.board = [-1] * self.n
        self.generator: Optional[Iterator[object]] = None
        self.state = self.IDLE
        self.solved = False
        self.failed = False
        self.domains: Optional[tuple[frozenset[int], ...]] = None
        self.pruned_marks: list[tuple[int, int]] = []
        self.selected_row: Optional[int] = None
        self.wiped_row: Optional[int] = None
        self.conflict_pairs: list[tuple[int, int]] = []
        self.fitness_history: list[tuple[int, int]] = []
        self.step_no = 0
        self.mark: Optional[tuple[int, int]] = None
        self.mark_kind: Optional[str] = None
        self.conflict_cell: Optional[tuple[int, int]] = None
        self.conflict_kind: Optional[str] = None
        self.ghost: Optional[tuple[int, int]] = None
        self._last_stats = None
        self._after_id: Optional[str] = None
        self._clock_after: Optional[str] = None
        self._vis_elapsed = 0.0
        self._vis_mark: Optional[float] = None
        self._updating_n = False
        self._cmp_running = False
        self._cmp_closing = False
        self._cmp_queue: queue.Queue = queue.Queue()
        self._cmp_after: Optional[str] = None
        self._cmp_report: Optional[BenchmarkReport] = None
        self.compare_n_var = tk.StringVar(value="8")
        self._cmp_status = tk.StringVar(value="برای N انتخاب‌شده هر سه الگوریتم بدون انیمیشن اجرا می‌شوند.")
        self._cmp_detail = tk.StringVar(value="")
        self._cmp_cells = {
            key: {field: tk.StringVar(value="—") for field in ("evaluations", "time", "success", "nodes")}
            for key in ("backtracking", "forward_checking_mrv", "genetic")
        }
        self.origin_x = 0.0
        self.origin_y = 0.0
        self.cell = 0
        self.board_size = 0

        self.n_var = tk.StringVar(value=str(MIN_N))
        self.delay_var = tk.DoubleVar(value=200)
        self.speed_value_var = tk.StringVar()
        self.algorithm_var = tk.StringVar(value="backtracking")
        self.seed_var = tk.StringVar(value="1")
        self.step_hint_var = tk.StringVar()
        self.log_hint_var = tk.StringVar()
        self._updating_algorithm = False
        self._updating_seed = False
        self.status_var = tk.StringVar(value="آماده")
        self.banner_var = tk.StringVar(value="آمادهٔ نمایش")
        self.board_title_var = tk.StringVar()
        stat_keys = {key for rows in STAT_TABLES.values() for key, _title in rows}
        self.stat_vars = {key: tk.StringVar(value="۰") for key in stat_keys}

        self._configure_style()
        self._build_layout()
        self._install_blank_board()
        self._apply_state_visuals("آماده")
        self._on_speed()
        self.size_spin.configure(command=self._on_n_selected)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.update_idletasks()
        self._place_window(1280, 920)
        self.root.bind_all("<MouseWheel>", self._on_mouse_wheel)
        self.root.bind_all("<Button-4>", self._on_mouse_wheel)
        self.root.bind_all("<Button-5>", self._on_mouse_wheel)
        for radio in self.algorithm_radios:
            radio.configure(command=self._on_algorithm_selected)
        self.seed_spin.configure(command=self._on_seed_selected)
        self.root.after_idle(self._redraw)

    def run(self) -> None:
        """حلقهٔ اصلی Tkinter را شروع کن."""
        self.root.mainloop()

    def start(self) -> None:
        """اجرای قبلی را لغو کن و پخش خودکار الگوریتم انتخاب‌شده را شروع کن."""
        self._cancel_animation()
        self._close_generator()
        self._install_blank_board()
        self.generator = self._make_generator()
        self.state = self.RUNNING
        self._resume_clock()
        self._append_log(self._start_message(), "INFO")
        self._apply_state_visuals("در حال اجرای الگوریتم")
        self._schedule_next(0)

    def toggle_pause(self) -> None:
        """پخش خودکار را بدون از دست دادن generator متوقف یا ادامه بده."""
        if self.state == self.RUNNING:
            self._cancel_animation()
            self.state = self.PAUSED
            self._pause_clock()
            self._apply_state_visuals("متوقف شده")
            return
        if self.state == self.PAUSED and self.generator is not None:
            self.state = self.RUNNING
            self._resume_clock()
            self._apply_state_visuals("در حال اجرای الگوریتم")
            self._schedule_next()

    def next_step(self) -> None:
        """یک گام جلو برو: در CSP یک رویداد، در ژنتیک یک نسل."""
        if self.state in (self.RUNNING, self.DONE):
            return
        if self.generator is None:
            self._cancel_animation()
            self._install_blank_board()
            self.generator = self._make_generator()
            self.state = self.PAUSED
            self._append_log(self._start_message(), "INFO")
        self._step()

    def reset(self) -> None:
        """زمان‌بندی را لغو کن، generator را ببند، صفحه را خالی کن."""
        self._cancel_animation()
        self._close_generator()
        self._install_blank_board()
        self.state = self.IDLE
        self._append_log("صفحه و شمارنده‌ها به حالت اولیه بازگشتند.", "INFO")
        self._apply_state_visuals("آماده")

    def _configure_style(self) -> None:
        """تم تیره و دکمه‌های سبز/خاکستری ttk را تنظیم کن."""
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Emerald.Horizontal.TScale", background=PANEL, troughcolor=INSET)
        style.configure(
            "Accent.TButton",
            font=self.font_button,
            padding=(4, 4),
            background=EMERALD,
            foreground="#042f2e",
            borderwidth=0,
            focuscolor=EMERALD,
        )
        style.map(
            "Accent.TButton",
            background=[("pressed", EMERALD_DARK), ("active", "#34d399"), ("disabled", "#1e293b")],
            foreground=[("disabled", "#64748b")],
        )
        style.configure(
            "Secondary.TButton",
            font=self.font_button,
            padding=(4, 4),
            background="#24344d",
            foreground=TEXT,
            borderwidth=0,
            focuscolor=LINE,
        )
        style.map(
            "Secondary.TButton",
            background=[("pressed", "#0f766e"), ("active", "#334155"), ("disabled", "#1e293b")],
            foreground=[("disabled", "#64748b")],
        )
        style.configure(
            "Vertical.TScrollbar",
            background="#24344d",
            troughcolor=INSET,
            borderwidth=0,
            arrowcolor=TEXT,
        )
        style.configure("Dark.TNotebook", background=NAVY, borderwidth=0, tabmargins=(8, 6, 8, 0))
        style.configure(
            "Dark.TNotebook.Tab",
            background=PANEL,
            foreground=TEXT,
            padding=(18, 8),
            font=self.font_base,
            borderwidth=0,
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", EMERALD_DARK), ("active", "#24344d")],
            foreground=[("selected", TEXT)],
        )

    def _build_layout(self) -> None:
        """دو زبانه بساز و محتوای نمایش/مقایسه را داخلشان بچین."""
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.notebook = ttk.Notebook(self.root, style="Dark.TNotebook")
        self.notebook.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 8))

        self.visual_tab = tk.Frame(self.notebook, bg=NAVY)
        self.compare_tab = tk.Frame(self.notebook, bg=NAVY)
        self.notebook.add(self.visual_tab, text="نمایش الگوریتم")
        self.notebook.add(self.compare_tab, text="مقایسه الگوریتم‌ها")

        self.visual_tab.columnconfigure(0, weight=0, minsize=460)
        self.visual_tab.columnconfigure(1, weight=1)
        self.visual_tab.rowconfigure(0, weight=3)
        self.visual_tab.rowconfigure(1, weight=1, minsize=96)

        self.left = tk.Frame(self.visual_tab, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        self.right = tk.Frame(self.visual_tab, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        self.bottom = tk.Frame(self.visual_tab, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        self.left.grid(row=0, column=0, sticky="nsew", padx=(8, 7), pady=(8, 7))
        self.right.grid(row=0, column=1, sticky="nsew", padx=(7, 8), pady=(8, 7))
        self.bottom.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=8, pady=(7, 8))

        self._build_left()
        self._build_right()
        self._build_bottom()
        self._build_comparison()

    def _build_left(self) -> None:
        """پنل کنترل و آمار سمت چپ؛ داخل اسکرولر عمودی است."""
        shell, _canvas, inner = self._mount_vertical_scroller(self.left, PANEL)
        shell.pack(fill="both", expand=True, padx=10, pady=6)
        inner.columnconfigure(0, weight=1)

        row = 0
        self._label(inner, "مسئله چند وزیر", self.font_title).grid(
            row=row, column=0, sticky="e", pady=(0, 2)
        )
        row += 1
        self.desc_label = self._label(
            inner,
            "هر ردیف یک وزیر دارد و Qi ستون آن ردیف است. دامنه: 0 تا N-1.",
            self.font_small,
            MUTED,
            justify="right",
            anchor="e",
            wraplength=470,
        )
        self.desc_label.grid(row=row, column=0, sticky="ew")
        row += 1
        self.formula_label = self._label(
            inner,
            "برای i != j:    Qi != Qj    و    |Qi - Qj| != |i - j|",
            (self.family, 11, "bold"),
            EMERALD,
            justify="center",
        )
        self.formula_label.grid(row=row, column=0, sticky="ew", pady=(4, 4))
        row += 1

        self._heading(inner, "انتخاب الگوریتم").grid(row=row, column=0, sticky="ew", pady=(2, 2))
        row += 1
        algo_row = tk.Frame(inner, bg=PANEL)
        algo_row.grid(row=row, column=0, sticky="ew", pady=(0, 2))
        self.algorithm_radios = []
        for index, (value, label) in enumerate(ALGORITHMS):
            radio = tk.Radiobutton(
                algo_row,
                text=label,
                value=value,
                variable=self.algorithm_var,
                bg=PANEL,
                fg=TEXT,
                selectcolor=INSET,
                activebackground=PANEL,
                activeforeground=TEXT,
                font=self.font_base,
                anchor="e",
                justify="right",
            )
            radio.grid(row=index, column=0, sticky="e", pady=1)
            self.algorithm_radios.append(radio)
        algo_row.columnconfigure(0, weight=1)
        row += 1

        self._heading(inner, "کنترل اجرا").grid(row=row, column=0, sticky="ew", pady=(2, 2))
        row += 1

        size_row = tk.Frame(inner, bg=PANEL)
        size_row.grid(row=row, column=0, sticky="ew", pady=2)
        size_row.columnconfigure(0, weight=1)
        self._label(size_row, "اندازه صفحه (N)", self.font_base).grid(row=0, column=1, sticky="e")
        self.size_spin = tk.Spinbox(
            size_row,
            from_=MIN_N,
            to=MAX_N,
            textvariable=self.n_var,
            width=5,
            justify="center",
            state="readonly",
            font=self.font_base,
            bg=INSET,
            fg=TEXT,
            readonlybackground=INSET,
            buttonbackground="#24344d",
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=EMERALD,
            relief="flat",
            insertbackground=TEXT,
        )
        self.size_spin.grid(row=0, column=0, sticky="w")
        row += 1

        self.seed_row = tk.Frame(inner, bg=PANEL)
        self.seed_row.grid(row=row, column=0, sticky="ew", pady=2)
        self.seed_row.columnconfigure(0, weight=1)
        self._label(self.seed_row, "دانه تصادفی ژنتیک", self.font_base).grid(row=0, column=1, sticky="e")
        self.seed_spin = tk.Spinbox(
            self.seed_row,
            from_=0,
            to=9999,
            textvariable=self.seed_var,
            width=6,
            justify="center",
            font=self.font_base,
            bg=INSET,
            fg=TEXT,
            buttonbackground="#24344d",
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=EMERALD,
            relief="flat",
            insertbackground=TEXT,
        )
        self.seed_spin.grid(row=0, column=0, sticky="w")
        row += 1

        speed_row = tk.Frame(inner, bg=PANEL)
        speed_row.grid(row=row, column=0, sticky="ew", pady=(6, 0))
        speed_row.columnconfigure(0, weight=1)
        self._label(speed_row, "تأخیر هر گام", self.font_base).grid(row=0, column=1, sticky="e")
        self._label(speed_row, "", self.font_small, EMERALD, textvariable=self.speed_value_var).grid(
            row=0, column=0, sticky="w"
        )
        row += 1
        scale = ttk.Scale(
            inner,
            from_=50,
            to=1000,
            orient="horizontal",
            variable=self.delay_var,
            command=self._on_speed,
            style="Emerald.Horizontal.TScale",
        )
        scale.grid(row=row, column=0, sticky="ew", pady=(2, 0))
        row += 1
        speed_hint = tk.Frame(inner, bg=PANEL)
        speed_hint.grid(row=row, column=0, sticky="ew")
        self._label(speed_hint, "سریع", self.font_hint, MUTED).pack(side=tk.LEFT)
        self._label(speed_hint, "آهسته", self.font_hint, MUTED).pack(side=tk.RIGHT)
        row += 1

        buttons = tk.Frame(inner, bg=PANEL)
        buttons.grid(row=row, column=0, sticky="ew", pady=(6, 2))
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        self.start_button = ttk.Button(
            buttons, text="شروع الگوریتم", style="Accent.TButton", command=self.start
        )
        self.step_button = ttk.Button(
            buttons, text="مرحله بعد", style="Secondary.TButton", command=self.next_step
        )
        self.pause_button = ttk.Button(
            buttons, text="توقف", style="Secondary.TButton", command=self.toggle_pause
        )
        self.reset_button = ttk.Button(
            buttons, text="شروع مجدد", style="Secondary.TButton", command=self.reset
        )
        self.start_button.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=2)
        self.step_button.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=2)
        self.pause_button.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=2)
        self.reset_button.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=2)
        row += 1
        self.step_hint = self._label(
            inner,
            "",
            self.font_hint,
            MUTED,
            textvariable=self.step_hint_var,
            justify="right",
            anchor="e",
            wraplength=500,
        )
        self.step_hint.grid(row=row, column=0, sticky="ew", pady=(2, 2))
        row += 1

        self._heading(inner, "آمار الگوریتم").grid(row=row, column=0, sticky="ew", pady=(4, 2))
        row += 1
        self.stats_host = tk.Frame(inner, bg=PANEL)
        self.stats_host.grid(row=row, column=0, sticky="ew")
        self.stats_host.columnconfigure(0, weight=1, uniform="stat")
        self.stats_host.columnconfigure(1, weight=1, uniform="stat")
        row += 1
        self.note_label = self._label(
            inner,
            "زمان الگوریتم شامل تأخیر نمایش نیست.",
            self.font_hint,
            MUTED,
            justify="right",
            anchor="e",
            wraplength=470,
        )
        self.note_label.grid(row=row, column=0, sticky="ew", pady=(3, 1))
        row += 1

        self._heading(inner, "توضیح این گام").grid(row=row, column=0, sticky="ew", pady=(2, 2))
        row += 1
        self.explain = tk.Text(
            inner,
            height=3,
            width=28,
            wrap="word",
            bg=INSET,
            fg=TEXT,
            font=self.font_small,
            relief="flat",
            highlightthickness=1,
            highlightbackground=LINE,
            padx=8,
            pady=4,
            cursor="arrow",
        )
        self.explain.tag_configure("body", justify="right")
        self.explain.grid(row=row, column=0, sticky="nsew", pady=(0, 2))
        inner.rowconfigure(row, weight=1, minsize=58)
        self.explain.configure(state=tk.DISABLED)
        inner.bind("<Configure>", self._on_left_configure, add="+")

    def _build_right(self) -> None:
        """عنوان، راهنمای رنگ، انتساب، نمودار برازندگی و صفحهٔ شطرنج."""
        self.right.columnconfigure(0, weight=1)
        self.right.rowconfigure(4, weight=1)

        header = tk.Frame(self.right, bg=PANEL)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        self._label(header, "", self.font_section, textvariable=self.board_title_var).pack(side=tk.RIGHT)
        self._label(header, "N-Queens CSP", self.font_hint, MUTED).pack(side=tk.RIGHT, padx=(0, 10))
        self.banner = self._label(header, "", (self.family, 13, "bold"), MUTED, textvariable=self.banner_var)
        self.banner.pack(side=tk.LEFT)

        self.legend = tk.Frame(self.right, bg=PANEL)
        self.legend.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 2))

        self.assignment = tk.Text(
            self.right,
            height=2,
            width=24,
            wrap="word",
            bg=PANEL,
            fg=TEXT,
            font=self.font_small,
            relief="flat",
            highlightthickness=0,
            padx=16,
            pady=2,
            cursor="arrow",
        )
        self.assignment.tag_configure("body", justify="right")
        self.assignment.grid(row=2, column=0, sticky="ew")
        self.assignment.configure(state=tk.DISABLED)

        self.fitness_chart = tk.Canvas(
            self.right,
            bg=INSET,
            height=118,
            highlightthickness=1,
            highlightbackground=LINE,
        )
        self.fitness_chart.grid(row=3, column=0, sticky="ew", padx=16, pady=(2, 4))
        self.fitness_chart.bind("<Configure>", self._on_fitness_configure)

        self.canvas = tk.Canvas(self.right, bg=PANEL, highlightthickness=0, bd=0)
        self.canvas.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    def _build_bottom(self) -> None:
        """نوار وضعیت و گزارش متنی رویدادها."""
        self.bottom.columnconfigure(0, weight=1)
        self.bottom.rowconfigure(2, weight=1)
        header = tk.Frame(self.bottom, bg=PANEL)
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))
        self._label(header, "گزارش رویدادها", self.font_section).pack(side=tk.RIGHT)
        self._label(
            header,
            "",
            self.font_hint,
            MUTED,
            textvariable=self.log_hint_var,
        ).pack(side=tk.LEFT)

        status_row = tk.Frame(self.bottom, bg=PANEL)
        status_row.grid(row=1, column=0, sticky="ew", padx=12)
        self._label(status_row, "وضعیت", self.font_small, MUTED).pack(side=tk.RIGHT)
        self.status_label = self._label(
            status_row, "", (self.family, 12, "bold"), MUTED, textvariable=self.status_var
        )
        self.status_label.pack(side=tk.RIGHT, padx=(0, 8))

        log_frame = tk.Frame(self.bottom, bg=PANEL)
        log_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = tk.Text(
            log_frame,
            height=4,
            width=40,
            wrap="word",
            bg=INSET,
            fg=TEXT,
            font=self.font_small,
            relief="flat",
            highlightthickness=1,
            highlightbackground=LINE,
            padx=8,
            pady=4,
            cursor="arrow",
        )
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        for kind, color in (
            (CHECK, YELLOW),
            (REJECT, RED),
            (PLACE, "#6ee7b7"),
            (REMOVE, ORANGE),
            (SOLUTION, EMERALD),
            (FINISH, MUTED),
            ("INFO", MUTED),
            (SELECT_VARIABLE, SELECT),
            (ASSIGN, "#6ee7b7"),
            (DOMAIN_PRUNE, PRUNE),
            (DOMAIN_WIPEOUT, RED),
            (BACKTRACK, ORANGE),
            ("GENERATION", CHART_GENETIC),
        ):
            self.log.tag_configure(kind, foreground=color)
        self.log.configure(state=tk.DISABLED)

    def _label(
        self,
        parent: tk.Misc,
        text: str,
        font: tuple,
        color: str = TEXT,
        **kwargs,
    ) -> tk.Label:
        background = kwargs.pop("bg", PANEL)
        return tk.Label(parent, text=text, bg=background, fg=color, font=font, **kwargs)

    def _heading(self, parent: tk.Misc, text: str) -> tk.Frame:
        frame = tk.Frame(parent, bg=PANEL)
        bar = tk.Frame(frame, bg=EMERALD, width=3, height=16)
        bar.pack(side=tk.RIGHT, padx=(8, 0))
        bar.pack_propagate(False)
        self._label(frame, text, self.font_section).pack(side=tk.RIGHT)
        return frame

    def _on_left_configure(self, event: tk.Event) -> None:
        wrap = max(event.width - 16, 180)
        self.desc_label.configure(wraplength=wrap)
        self.formula_label.configure(wraplength=wrap)
        self.note_label.configure(wraplength=wrap)
        self.step_hint.configure(wraplength=wrap)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        if event.width <= 1 or event.height <= 1:
            return
        self._redraw()

    def _on_speed(self, _value: object = None) -> None:
        self.speed_value_var.set(f"{to_fa(self._delay_ms())} میلی‌ثانیه")

    def _on_n_selected(self) -> None:
        if self._updating_n:
            return
        selected = self._selected_n()
        self._updating_n = True
        self.n_var.set(str(selected))
        self._updating_n = False
        if selected == self.n and self.state == self.IDLE and self.generator is None:
            return
        self.reset()

    def _on_algorithm_selected(self) -> None:
        if self._updating_algorithm:
            return
        self.reset()

    def _on_seed_selected(self) -> None:
        if self._updating_seed or self.algorithm_var.get() != "genetic":
            return
        if self.state != self.IDLE or self.generator is not None:
            self.reset()

    def _selected_seed(self) -> int:
        try:
            return int(float(self.seed_var.get()))
        except (tk.TclError, ValueError):
            return 1

    def _make_generator(self) -> Iterator[object]:
        """بر اساس الگوریتم انتخاب‌شده، جریان مناسب را بساز."""
        algorithm = self.algorithm_var.get()
        if algorithm == "forward_checking":
            return iter_forward_checking(self.n)
        if algorithm == "genetic":
            return iter_genetic(self.n, self._selected_seed())
        return solve(self.n)

    def _start_message(self) -> str:
        name = dict(ALGORITHMS)[self.algorithm_var.get()]
        if self.algorithm_var.get() == "genetic":
            return f"اجرای {name} با دانه {to_fa(self._selected_seed())} آغاز شد."
        return f"اجرای {name} آغاز شد."

    def _idle_explanation(self) -> str:
        algorithm = self.algorithm_var.get()
        if algorithm == "genetic":
            return "با شروع، جمعیت تصادفی با دانهٔ انتخاب‌شده ساخته می‌شود. جواب از پیش ذخیره نشده است."
        if algorithm == "forward_checking":
            return "جستجو با MRV شروع می‌شود و بعد از هر انتساب سازگار، دامنه‌های آینده هرس می‌شوند."
        return "الگوریتم از ردیف صفر، ستون‌ها را از چپ به راست امتحان می‌کند."

    def _idle_assignment(self) -> str:
        if self.algorithm_var.get() == "genetic":
            return "هنوز نسلی نمایش داده نشده است."
        return "انتساب جاری: هنوز هیچ متغیری مقدار نگرفته است."

    def _apply_algorithm_chrome(self) -> None:
        """آمار، راهنما، دانهٔ ژنتیک و نمودار را با الگوریتم فعلی هم‌خوان کن."""
        algorithm = self.algorithm_var.get()
        self._rebuild_stats()
        self._rebuild_legend()
        if algorithm == "genetic":
            self.seed_row.grid()
            self.fitness_chart.grid()
            self.step_hint_var.set("هر «مرحله بعد» یک نسل واقعی را نشان می‌دهد، نه حرکت یک وزیر.")
            self.log_hint_var.set("وزیر قرمز یعنی تعارض قطری. نمودار، بهترین برازندگی هر نسل است.")
            self.desc_label.configure(
                text="کروموزوم یک جایگشت است: هر ردیف و هر ستون یک وزیر دارد. برازندگی، تعداد جفت‌های روی یک قطر است."
            )
        elif algorithm == "forward_checking":
            self.seed_row.grid_remove()
            self.fitness_chart.grid_remove()
            self.step_hint_var.set(
                "هر «مرحله بعد» یک رویداد واقعی است: انتخاب MRV، بررسی، هرس دامنه یا بازگشت."
            )
            self.log_hint_var.set("علامت × خانه‌ای است که از دامنهٔ یک ردیف آینده حذف شده است.")
            self.desc_label.configure(
                text="MRV ردیفی را انتخاب می‌کند که کمترین ستون مجاز را دارد. بررسی پیشرو مقدارهای متعارض را از دامنه‌های آینده حذف می‌کند."
            )
        else:
            self.seed_row.grid_remove()
            self.fitness_chart.grid_remove()
            self.step_hint_var.set("هر «مرحله بعد» یک رویداد عقب‌گرد است: بررسی، رد، قرارگیری یا برداشتن وزیر.")
            self.log_hint_var.set("خط ممتد یعنی ستون مشترک و خط‌چین یعنی قطر مشترک.")
            self.desc_label.configure(
                text="هر ردیف یک وزیر دارد و Qi ستون آن ردیف است. دامنه از ۰ تا N-1 است."
            )
        self._refresh_scrollers()

    def _rebuild_stats(self) -> None:
        for child in self.stats_host.winfo_children():
            child.destroy()
        for index, (key, title) in enumerate(STAT_TABLES[self.algorithm_var.get()]):
            stat_row, stat_col = divmod(index, 2)
            background = "#12263c" if stat_row % 2 == 0 else PANEL
            line = tk.Frame(self.stats_host, bg=background)
            line.grid(row=stat_row, column=1 - stat_col, sticky="ew", padx=2, pady=1)
            line.columnconfigure(0, weight=1)
            self._label(line, title, self.font_hint, bg=background).grid(
                row=0, column=1, sticky="e", padx=(4, 8), pady=3
            )
            self._label(
                line,
                "",
                (self.family, 13, "bold"),
                EMERALD,
                bg=background,
                textvariable=self.stat_vars[key],
                anchor="e",
            ).grid(row=0, column=0, sticky="e", padx=(6, 2), pady=3)

    def _legend_items(self) -> tuple[tuple[str, str], ...]:
        algorithm = self.algorithm_var.get()
        if algorithm == "forward_checking":
            return (
                (SELECT, "ردیف MRV"),
                (GREEN, "انتساب"),
                (PRUNE, "حذف از دامنه"),
                (RED, "رد یا دامنه خالی"),
                (ORANGE, "بازیابی دامنه"),
            )
        if algorithm == "genetic":
            return (
                (GOLD, "بدون تعارض"),
                (CONFLICT_QUEEN, "تعارض قطری"),
                (EMERALD, "راه‌حل"),
            )
        return (
            (YELLOW, "در حال بررسی"),
            (RED, "نقض قید"),
            (GREEN, "قرارگیری امن"),
            (ORANGE, "بازگشت به عقب"),
        )

    def _rebuild_legend(self) -> None:
        for child in self.legend.winfo_children():
            child.destroy()
        for color, caption in self._legend_items():
            item = tk.Frame(self.legend, bg=PANEL)
            item.pack(side=tk.RIGHT, padx=(14, 0))
            swatch = tk.Canvas(
                item,
                width=16,
                height=16,
                bg=color,
                highlightthickness=1,
                highlightbackground=LINE,
            )
            swatch.pack(side=tk.RIGHT, padx=(6, 0))
            self._label(item, caption, self.font_small).pack(side=tk.RIGHT)

    def _on_fitness_configure(self, event: tk.Event) -> None:
        if event.width <= 1 or event.height <= 1:
            return
        self._draw_fitness()

    def _draw_fitness(self) -> None:
        canvas = self.fitness_chart
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 40 or height < 40:
            return
        canvas.create_text(
            width - 12,
            16,
            text="بهترین برازندگی در هر نسل",
            anchor="e",
            fill=TEXT,
            font=self.font_small,
        )
        if not self.fitness_history:
            canvas.create_text(
                width / 2,
                height / 2 + 6,
                text="بعد از شروع الگوریتم ژنتیک، روند برازندگی اینجا دیده می‌شود.",
                fill=MUTED,
                font=self.font_hint,
            )
            return
        values = [fitness for _generation, fitness in self.fitness_history]
        maximum = max(max(values), 1)
        left, right, top, bottom = 28, width - 16, 34, height - 24
        span_x = max(right - left, 1)
        span_y = max(bottom - top, 1)
        last = len(values) - 1
        points: list[float] = []
        for index, fitness in enumerate(values):
            x = left if last == 0 else left + span_x * index / last
            y = bottom - span_y * (fitness / maximum)
            points.extend((x, y))
        if len(points) >= 4:
            canvas.create_line(*points, fill=CHART_GENETIC, width=2)
        end_x, end_y = points[-2], points[-1]
        end_fitness = values[-1]
        canvas.create_oval(
            end_x - 4,
            end_y - 4,
            end_x + 4,
            end_y + 4,
            fill=EMERALD if end_fitness == 0 else CHART_GENETIC,
            outline="",
        )
        canvas.create_text(
            end_x,
            max(end_y - 12, 28),
            text=to_fa(end_fitness),
            fill=TEXT,
            font=self.font_hint,
        )
        canvas.create_text(left, height - 8, text="نسل ۰", anchor="w", fill=MUTED, font=self.font_hint)
        canvas.create_text(
            right,
            height - 8,
            text=f"نسل {to_fa(self.fitness_history[-1][0])}",
            anchor="e",
            fill=MUTED,
            font=self.font_hint,
        )

    def _domain_removed(self, row: int, col: int) -> bool:
        if self.domains is None or row >= len(self.board) or self.board[row] >= 0:
            return False
        return col not in self.domains[row]

    def _queen_color(self, row: int) -> str:
        if any(row in pair for pair in self.conflict_pairs):
            return CONFLICT_QUEEN
        return GOLD

    def _on_close(self) -> None:
        self._cmp_closing = True
        self._cancel_animation()
        self._pause_clock()
        self._close_generator()
        if self._cmp_after is not None:
            self.root.after_cancel(self._cmp_after)
            self._cmp_after = None
        self.root.destroy()

    def _place_window(self, width: int, height: int) -> None:
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _selected_n(self) -> int:
        try:
            value = int(float(self.n_var.get()))
        except (tk.TclError, ValueError):
            value = self.n
        return max(MIN_N, min(MAX_N, value))

    def _delay_ms(self) -> int:
        try:
            value = int(float(self.delay_var.get()))
        except (tk.TclError, ValueError):
            value = 200
        return max(50, min(1000, value))

    def _install_blank_board(self) -> None:
        """صفحه و شمارنده‌ها را به حالت خالی آماده برگردان."""
        self.n = self._selected_n()
        self._updating_n = True
        self.n_var.set(str(self.n))
        self._updating_n = False
        self.board = [-1] * self.n
        self.solved = False
        self.failed = False
        self.domains = None
        self.pruned_marks = []
        self.selected_row = None
        self.wiped_row = None
        self.conflict_pairs = []
        self.fitness_history = []
        self.step_no = 0
        self.mark = None
        self.mark_kind = None
        self.conflict_cell = None
        self.conflict_kind = None
        self.ghost = None
        self._last_stats = None
        self._reset_clock()
        self._reset_stat_vars()
        self._clear_log()
        self._apply_algorithm_chrome()
        self._set_text(self.explain, self._idle_explanation())
        self._set_text(self.assignment, self._idle_assignment())
        self.board_title_var.set(f"صفحه {to_fa(self.n)} × {to_fa(self.n)}")
        self._draw_fitness()
        self._redraw()

    def _step(self) -> None:
        """یک رویداد/نسل واقعی بگیر، بکش، و روی جواب پخش خودکار را نگه دار."""
        if self.generator is None:
            return
        try:
            event = next(self.generator)
        except StopIteration:
            self.generator = None
            self.state = self.DONE
            self._pause_clock()
            self._apply_state_visuals("پایان جستجو")
            return
        except Exception as exc:
            self._close_generator()
            self.state = self.DONE
            self._pause_clock()
            self._set_text(self.explain, f"خطای غیرمنتظره در حل‌کننده: {exc}")
            self._apply_state_visuals("خطا")
            return

        self.step_no += 1
        self._render_event(event)
        if event.event_type == "GENERATION" and getattr(event, "finished", False) and not event.success:
            self._cancel_animation()
            self._close_generator()
            self.state = self.DONE
            self._pause_clock()
            self._apply_state_visuals("به جواب نرسید")
            return
        if event.event_type == SOLUTION or (
            event.event_type == "GENERATION" and getattr(event, "success", False)
        ):
            self._cancel_animation()
            self.state = self.PAUSED
            self._pause_clock()
            self._apply_state_visuals("راه‌حل پیدا شد")
            return
        if event.event_type == FINISH:
            self._cancel_animation()
            self._close_generator()
            self.state = self.DONE
            self._pause_clock()
            closing = "پایان جستجو — راه‌حل نگه داشته شد" if self.solved else "پایان جستجو"
            self._apply_state_visuals(closing)
            return
        if self.state == self.RUNNING:
            self._apply_state_visuals(f"در حال اجرای الگوریتم — گام {to_fa(self.step_no)}")
        else:
            self._apply_state_visuals(f"متوقف — گام {to_fa(self.step_no)}")

    def _render_event(self, event: object) -> None:
        """رویداد را بر اساس نوعش به یکی از سه رندرر بفرست."""
        if isinstance(event, GenerationSnapshot):
            self._render_generation(event)
            return
        if isinstance(event, ForwardCheckingEvent):
            self._render_forward(event)
            return
        if not isinstance(event, SolverEvent):
            return
        # از اینجا به بعد رویداد عقب‌گرد است.
        self.domains = None
        self.pruned_marks = []
        self.selected_row = None
        self.wiped_row = None
        self.conflict_pairs = []
        self.board = list(event.board)
        self.mark = None
        self.mark_kind = None
        self.conflict_cell = None
        self.conflict_kind = None
        self.ghost = None
        if event.event_type in EVENT_FILL and event.row >= 0 and event.column >= 0:
            self.mark = (event.row, event.column)
            self.mark_kind = event.event_type
        if event.event_type == REJECT and event.conflict is not None:
            self.conflict_cell = event.conflict
            self.conflict_kind = event.conflict_kind
        if event.event_type == REMOVE and event.row >= 0 and event.column >= 0:
            self.ghost = (event.row, event.column)
        if event.event_type == SOLUTION:
            self.solved = True
            if is_valid_solution(event.board):
                self._append_log("بررسی نهایی قیود: این چینش معتبر است.", "INFO")
            else:
                self._append_log("بررسی نهایی قیود: این چینش نامعتبر است.", REJECT)

        self._last_stats = event.stats
        self._show_stats(event.stats)
        self._set_text(self.explain, event.explanation)
        self._set_text(self.assignment, self._assignment_text(event))
        self._append_log(
            f"{to_fa(self.step_no)}. [{event.event_type}] {event.explanation}",
            event.event_type,
        )
        self._redraw()

    def _assignment_text(self, event: SolverEvent) -> str:
        parts = [
            f"Q{to_fa(index)}={to_fa(column)}"
            for index, column in enumerate(self.board)
            if column >= 0
        ]
        placed = "، ".join(parts) if parts else "تهی"
        if event.event_type in (CHECK, REJECT):
            return (
                f"انتساب جاری: {placed}   |   "
                f"کاندید Q{to_fa(event.row)}={to_fa(event.column)}"
            )
        if event.event_type == REMOVE:
            return f"انتساب جاری: {placed}   |   حذف Q{to_fa(event.row)}"
        if event.event_type == SOLUTION:
            return f"انتساب کامل: {placed}"
        return f"انتساب جاری: {placed}"

    def _clear_marks(self) -> None:
        self.mark = None
        self.mark_kind = None
        self.conflict_cell = None
        self.conflict_kind = None
        self.ghost = None
        self.selected_row = None
        self.wiped_row = None
        self.pruned_marks = []

    def _render_forward(self, event: ForwardCheckingEvent) -> None:
        """رویداد بررسی پیشرو را روی صفحه، علامت‌ها و آمار بنشان."""
        self.board = list(event.board)
        self.domains = event.domains
        self.conflict_pairs = []
        self._clear_marks()
        self.pruned_marks = [(row, column) for row, column, _reason in event.pruned]
        if event.event_type == SELECT_VARIABLE:
            self.selected_row = event.row
        elif event.event_type == DOMAIN_WIPEOUT:
            self.wiped_row = event.wiped_row
            if event.row >= 0 and event.column >= 0:
                self.mark = (event.row, event.column)
                self.mark_kind = DOMAIN_WIPEOUT
        elif event.event_type == BACKTRACK and event.row >= 0 and event.column >= 0:
            self.ghost = (event.row, event.column)
            self.mark = (event.row, event.column)
            self.mark_kind = BACKTRACK
        elif event.row >= 0 and event.column >= 0:
            self.mark = (event.row, event.column)
            self.mark_kind = REJECT if event.event_type == CHECK and event.conflict else event.event_type
        if event.conflict is not None:
            self.conflict_cell = event.conflict
            self.conflict_kind = event.conflict_kind
        if event.event_type == SOLUTION:
            self.solved = True
            if is_valid_solution(event.board):
                self._append_log("بررسی نهایی قیود: این چینش معتبر است.", "INFO")
            else:
                self._append_log("بررسی نهایی قیود: این چینش نامعتبر است.", REJECT)
        self._last_stats = event.stats
        self._show_forward_stats(event.stats)
        self._set_text(self.explain, event.explanation)
        self._set_text(self.assignment, self._forward_assignment_text(event))
        self._append_log(
            f"{to_fa(self.step_no)}. [{event.event_type}] {event.explanation}",
            event.event_type,
        )
        self._redraw()

    def _render_generation(self, event: GenerationSnapshot) -> None:
        """یک نسل ژنتیک را نشان بده: بهترین فرد، تعارض‌ها و نمودار برازندگی."""
        self.board = list(event.best_chromosome)
        self.domains = None
        self.conflict_pairs = [] if event.success else attacking_pairs(event.best_chromosome)
        self._clear_marks()
        self.fitness_history.append((event.generation, event.best_fitness))
        self.solved = event.success
        self.failed = event.finished and not event.success
        if event.success:
            if is_valid_solution(event.best_chromosome):
                self._append_log("بررسی نهایی قیود: این چینش معتبر است.", "INFO")
            else:
                self._append_log("بررسی نهایی قیود: این چینش نامعتبر است.", REJECT)
                self.solved = False
        self._show_genetic_stats(event)
        self._set_text(self.explain, self._generation_explanation(event))
        placed = "، ".join(
            f"Q{to_fa(index)}={to_fa(column)}" for index, column in enumerate(event.best_chromosome)
        )
        self._set_text(self.assignment, f"بهترین کروموزوم: {placed}")
        self._append_log(
            f"{to_fa(self.step_no)}. [نسل {to_fa(event.generation)}] {self._generation_explanation(event)}",
            "GENERATION",
        )
        self._draw_fitness()
        self._redraw()

    def _generation_explanation(self, event: GenerationSnapshot) -> str:
        if event.success:
            return (
                f"نسل {to_fa(event.generation)}: برازندگی صفر است. "
                "هیچ دو وزیری یکدیگر را تهدید نمی‌کنند."
            )
        if event.finished:
            return (
                f"سقف نسل‌ها در نسل {to_fa(event.generation)} تمام شد و تعارض صفر نشد. "
                f"بهترین کاندید هنوز {to_fa(event.best_fitness)} جفت مهاجم دارد."
            )
        return (
            f"نسل {to_fa(event.generation)}: بهترین کروموزوم "
            f"{to_fa(event.best_fitness)} تعارض قطری دارد. "
            "وزیرهای قرمز همان جفت‌های مهاجم هستند."
        )

    def _forward_assignment_text(self, event: ForwardCheckingEvent) -> str:
        parts = [
            f"Q{to_fa(index)}={to_fa(column)}"
            for index, column in enumerate(self.board)
            if column >= 0
        ]
        placed = "، ".join(parts) if parts else "تهی"
        if event.event_type == SELECT_VARIABLE:
            return f"انتساب جاری: {placed}   |   متغیر انتخاب‌شده: ردیف {to_fa(event.row)}"
        if event.event_type in (CHECK, ASSIGN, DOMAIN_PRUNE, DOMAIN_WIPEOUT):
            return (
                f"انتساب جاری: {placed}   |   "
                f"ردیف {to_fa(event.row)} ستون {to_fa(event.column)}"
            )
        return f"انتساب جاری: {placed}"

    def _show_stats(self, stats) -> None:
        self.stat_vars["checks"].set(to_fa(stats.checks))
        self.stat_vars["rejects"].set(to_fa(stats.rejects))
        self.stat_vars["placements"].set(to_fa(stats.placements))
        self.stat_vars["removals"].set(to_fa(stats.removals))
        self.stat_vars["recursive_calls"].set(to_fa(stats.recursive_calls))
        self.stat_vars["depth"].set(f"{to_fa(stats.depth)} از {to_fa(self.n)}")
        self.stat_vars["solutions"].set(to_fa(stats.solutions))
        self.stat_vars["algorithm_time"].set(format_seconds(stats.algorithm_time_s))
        self._update_time_labels()

    def _show_forward_stats(self, stats) -> None:
        self.stat_vars["attempted"].set(to_fa(stats.attempted_assignments))
        self.stat_vars["constraint_checks"].set(to_fa(stats.constraint_checks))
        self.stat_vars["domain_prunings"].set(to_fa(stats.domain_prunings))
        self.stat_vars["mrv_selections"].set(to_fa(stats.mrv_selections))
        self.stat_vars["fc_backtracks"].set(to_fa(stats.backtracks))
        self.stat_vars["search_nodes"].set(to_fa(stats.search_nodes))
        self.stat_vars["algorithm_time"].set(format_seconds(stats.algorithm_time_s))
        self._update_time_labels()

    def _show_genetic_stats(self, event: GenerationSnapshot) -> None:
        self.stat_vars["generation"].set(to_fa(event.generation))
        self.stat_vars["fitness_evaluations"].set(to_fa(event.fitness_evaluations))
        self.stat_vars["best_fitness"].set(to_fa(event.best_fitness))
        self.stat_vars["attacking_pairs"].set(to_fa(event.best_fitness))
        self.stat_vars["population_size"].set(to_fa(event.population_size))
        if event.success:
            status = "موفق"
        elif event.finished:
            status = "ناموفق"
        else:
            status = "در حال تکامل"
        self.stat_vars["ga_status"].set(status)
        self.stat_vars["algorithm_time"].set(format_seconds(event.algorithm_time_s))
        self._update_time_labels()

    def _reset_stat_vars(self) -> None:
        for var in self.stat_vars.values():
            var.set("۰")
        if "depth" in self.stat_vars:
            self.stat_vars["depth"].set(f"۰ از {to_fa(self.n)}")
        self.stat_vars["algorithm_time"].set(format_seconds(0))
        self.stat_vars["visualization_time"].set(format_seconds(0))
        self.stat_vars["ga_status"].set("—")
        self.stat_vars["best_fitness"].set("—")
        self.stat_vars["attacking_pairs"].set("—")

    def _schedule_next(self, delay: Optional[int] = None) -> None:
        """بعد از تأخیر مشخص، گام بعدی پخش خودکار را صف کن."""
        self._cancel_animation()
        if self.state != self.RUNNING:
            return
        wait = self._delay_ms() if delay is None else delay
        self._after_id = self.root.after(wait, self._on_animation_tick)

    def _on_animation_tick(self) -> None:
        """تیک پخش خودکار: یک گام بردار و در صورت نیاز دوباره زمان‌بندی کن."""
        self._after_id = None
        if self.state != self.RUNNING:
            return
        self._step()
        if self.state == self.RUNNING:
            self._schedule_next()

    def _cancel_animation(self) -> None:
        """callback پخش خودکار را اگر هنوز در صف است لغو کن."""
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _close_generator(self) -> None:
        """جریان الگوریتم را ببند تا رویداد کهنه روی صفحه نیاید."""
        if self.generator is not None:
            self.generator.close()
            self.generator = None

    def _resume_clock(self) -> None:
        import time

        if self._vis_mark is None:
            self._vis_mark = time.perf_counter()
        self._schedule_clock()

    def _pause_clock(self) -> None:
        import time

        if self._vis_mark is not None:
            self._vis_elapsed += time.perf_counter() - self._vis_mark
            self._vis_mark = None
        self._cancel_clock()
        self._update_time_labels()

    def _reset_clock(self) -> None:
        self._pause_clock()
        self._vis_elapsed = 0.0
        self._vis_mark = None
        self._update_time_labels()

    def _visualization_elapsed(self) -> float:
        import time

        total = self._vis_elapsed
        if self._vis_mark is not None:
            total += time.perf_counter() - self._vis_mark
        return max(total, 0.0)

    def _schedule_clock(self) -> None:
        self._cancel_clock()
        if self.state == self.RUNNING:
            self._clock_after = self.root.after(100, self._on_clock_tick)

    def _on_clock_tick(self) -> None:
        self._clock_after = None
        self._update_time_labels()
        self._schedule_clock()

    def _cancel_clock(self) -> None:
        if self._clock_after is not None:
            self.root.after_cancel(self._clock_after)
            self._clock_after = None

    def _update_time_labels(self) -> None:
        self.stat_vars["visualization_time"].set(format_seconds(self._visualization_elapsed()))

    def _apply_state_visuals(self, status: str) -> None:
        self.status_var.set(status)
        if self.state == self.RUNNING:
            self.pause_button.configure(state=tk.NORMAL, text="توقف")
            self.step_button.configure(state=tk.DISABLED)
            status_color = EMERALD
        elif self.state == self.PAUSED:
            self.pause_button.configure(state=tk.NORMAL, text="ادامه")
            self.step_button.configure(state=tk.NORMAL)
            status_color = YELLOW
        else:
            self.pause_button.configure(state=tk.DISABLED, text="توقف")
            step_state = tk.NORMAL if self.state == self.IDLE else tk.DISABLED
            self.step_button.configure(state=step_state)
            status_color = TEXT if self.state == self.DONE else MUTED
        self.status_label.configure(fg=status_color)

        if self.solved and self.state in (self.PAUSED, self.DONE):
            self.banner_var.set("راه‌حل پیدا شد")
            self.banner.configure(fg=EMERALD)
        elif self.failed:
            self.banner_var.set("به جواب نرسید")
            self.banner.configure(fg=RED)
        elif self.state == self.RUNNING:
            self.banner_var.set("در حال جستجو")
            self.banner.configure(fg=EMERALD)
        elif self.state == self.PAUSED:
            self.banner_var.set("متوقف")
            self.banner.configure(fg=YELLOW)
        elif self.state == self.DONE:
            self.banner_var.set("پایان جستجو")
            self.banner.configure(fg=TEXT)
        else:
            self.banner_var.set("آمادهٔ نمایش")
            self.banner.configure(fg=MUTED)

    def _set_text(self, widget: tk.Text, text: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text, "body")
        widget.configure(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self.log.configure(state=tk.NORMAL)
        self.log.delete("1.0", tk.END)
        self.log.configure(state=tk.DISABLED)

    def _append_log(self, text: str, tag: str) -> None:
        self.log.configure(state=tk.NORMAL)
        near_bottom = self.log.yview()[1] > 0.98
        self.log.insert(tk.END, text + "\n", tag)
        line_count = int(float(self.log.index("end-1c").split(".")[0]))
        if line_count > 250:
            self.log.delete("1.0", f"{line_count - 250}.0")
        if near_bottom or line_count <= 2:
            self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _redraw(self) -> None:
        """صفحهٔ شطرنج را از نو بکش: خانه‌ها، علامت‌ها، وزیرها، تعارض‌ها."""
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 20 or height <= 20:
            return
        gutter_x = 46
        gutter_y = 32
        avail_w = int(width - gutter_x - 16)
        avail_h = int(height - gutter_y - 28)
        raw = min(avail_w, avail_h)
        if raw < self.n:
            return
        size = raw - (raw % self.n)
        if size < self.n:
            return
        self.board_size = size
        self.cell = size // self.n
        self.origin_x = gutter_x + (avail_w - size) / 2
        self.origin_y = gutter_y + (avail_h - size) / 2

        self.canvas.create_text(
            self.origin_x + size / 2,
            14,
            text="ستون",
            fill=MUTED,
            font=self.font_hint,
        )
        self.canvas.create_text(
            self.origin_x - 18,
            14,
            text="ردیف",
            fill=MUTED,
            font=self.font_hint,
        )

        for index in range(self.n):
            self.canvas.create_text(
                self.origin_x + (index + 0.5) * self.cell,
                self.origin_y - 14,
                text=str(index),
                fill=self._index_color(column=index),
                font=self.font_small,
            )
            self.canvas.create_text(
                self.origin_x - 16,
                self.origin_y + (index + 0.5) * self.cell,
                text=str(index),
                fill=self._index_color(row=index),
                font=self.font_small,
            )

        for row in range(self.n):
            for col in range(self.n):
                x1, y1, x2, y2 = self._cell_box(row, col)
                self.canvas.create_rectangle(
                    x1, y1, x2, y2, fill=self._square_color(row, col), outline=""
                )
                if self._domain_removed(row, col):
                    self.canvas.create_text(
                        (x1 + x2) / 2,
                        (y1 + y2) / 2,
                        text="×",
                        fill=PRUNE,
                        font=(self.family, max(int(self.cell * 0.34), 12), "bold"),
                    )

        if self.selected_row is not None:
            x1, y1, _x2, y2 = self._cell_box(self.selected_row, 0)
            self.canvas.create_rectangle(
                x1,
                y1,
                self.origin_x + size,
                y2,
                outline=SELECT,
                width=3,
            )
        if self.wiped_row is not None:
            x1, y1, _x2, y2 = self._cell_box(self.wiped_row, 0)
            self.canvas.create_rectangle(
                x1,
                y1,
                self.origin_x + size,
                y2,
                outline=RED,
                width=3,
            )

        if self.conflict_cell is not None:
            x1, y1, x2, y2 = self._cell_box(*self.conflict_cell)
            self.canvas.create_rectangle(x1 + 2, y1 + 2, x2 - 2, y2 - 2, outline=RED, width=3)

        for left, right in self.conflict_pairs:
            if self.board[left] < 0 or self.board[right] < 0:
                continue
            x1, y1 = self._center(left, self.board[left])
            x2, y2 = self._center(right, self.board[right])
            self.canvas.create_line(x1, y1, x2, y2, fill=CONFLICT_QUEEN, width=2, dash=(5, 4))

        for row, column in enumerate(self.board):
            if column >= 0:
                self._draw_queen(row, column, self._queen_color(row))

        if self.ghost is not None:
            self._draw_queen(self.ghost[0], self.ghost[1], ORANGE)

        if (
            self.mark is not None
            and self.conflict_cell is not None
            and self.mark != self.conflict_cell
        ):
            x1, y1 = self._center(*self.mark)
            x2, y2 = self._center(*self.conflict_cell)
            dash = (7, 5) if self.conflict_kind == "diagonal" else None
            self.canvas.create_line(x1, y1, x2, y2, fill=RED, width=3, dash=dash)

        if self.mark_kind == REJECT and self.mark is not None:
            x1, y1, x2, y2 = self._cell_box(*self.mark)
            pad = max(self.cell * 0.22, 6)
            self.canvas.create_line(x1 + pad, y1 + pad, x2 - pad, y2 - pad, fill="#7f1d1d", width=3)
            self.canvas.create_line(x1 + pad, y2 - pad, x2 - pad, y1 + pad, fill="#7f1d1d", width=3)

        border = EMERALD if self.solved else LINE
        width_px = 4 if self.solved else 1
        self.canvas.create_rectangle(
            self.origin_x - 2,
            self.origin_y - 2,
            self.origin_x + size + 2,
            self.origin_y + size + 2,
            outline=border,
            width=width_px,
        )
        if self.solved or self.failed:
            self.canvas.create_text(
                self.origin_x + size / 2,
                self.origin_y + size + 16,
                text="راه‌حل پیدا شد" if self.solved else "به جواب نرسید",
                fill=EMERALD if self.solved else RED,
                font=(self.family, 14, "bold"),
            )

    def _index_color(self, row: Optional[int] = None, column: Optional[int] = None) -> str:
        if self.solved:
            return EMERALD
        if self.selected_row is not None and row == self.selected_row:
            return SELECT
        if self.wiped_row is not None and row == self.wiped_row:
            return RED
        if self.mark is None or self.mark_kind not in MARK_COLORS:
            return MUTED
        marked_row, marked_column = self.mark
        if row is not None and row == marked_row:
            return MARK_COLORS[self.mark_kind]
        if column is not None and column == marked_column:
            return MARK_COLORS[self.mark_kind]
        return MUTED

    def _square_color(self, row: int, col: int) -> str:
        if self.solved and 0 <= row < len(self.board) and self.board[row] >= 0 and self.board[row] == col:
            return SOLVED_LIGHT if (row + col) % 2 == 0 else SOLVED_DARK
        if self.mark == (row, col) and self.mark_kind in MARK_COLORS:
            return MARK_COLORS[self.mark_kind]
        if (row, col) in self.pruned_marks:
            return "#3b0764" if (row + col) % 2 else "#581c87"
        if (row + col) % 2 == 0:
            return LIGHT_SQUARE
        return DARK_SQUARE

    def _cell_box(self, row: int, col: int) -> tuple[float, float, float, float]:
        x1 = self.origin_x + col * self.cell
        y1 = self.origin_y + row * self.cell
        return x1, y1, x1 + self.cell, y1 + self.cell

    def _center(self, row: int, col: int) -> tuple[float, float]:
        x1, y1, x2, y2 = self._cell_box(row, col)
        return (x1 + x2) / 2, (y1 + y2) / 2

    def _draw_queen(self, row: int, col: int, color: str) -> None:
        cx, cy = self._center(row, col)
        if self.queen_font:
            size = max(int(self.cell * 0.62), 12)
            font = (self.queen_font, size)
            for dx, dy in ((1, 1), (1, 0), (0, 1), (-1, 0), (0, -1)):
                self.canvas.create_text(cx + dx, cy + dy, text="♛", fill="#111827", font=font)
            self.canvas.create_text(cx, cy, text="♛", fill=color, font=font)
            return
        self._draw_vector_queen(cx, cy, color)

    def _draw_vector_queen(self, cx: float, cy: float, color: str) -> None:
        s = self.cell
        outline = "#111827"
        width = max(s * 0.035, 1)
        self.canvas.create_oval(
            cx - s * 0.28, cy + s * 0.16, cx + s * 0.28, cy + s * 0.32,
            fill=color, outline=outline, width=width,
        )
        self.canvas.create_polygon(
            cx - s * 0.11, cy + s * 0.18,
            cx + s * 0.11, cy + s * 0.18,
            cx + s * 0.15, cy - s * 0.02,
            cx - s * 0.15, cy - s * 0.02,
            fill=color, outline=outline, width=width, joinstyle=tk.ROUND,
        )
        self.canvas.create_oval(
            cx - s * 0.18, cy - s * 0.08, cx + s * 0.18, cy + s * 0.04,
            fill=color, outline=outline, width=width,
        )
        self.canvas.create_polygon(
            cx - s * 0.16, cy - s * 0.10,
            cx - s * 0.10, cy - s * 0.32,
            cx - s * 0.03, cy - s * 0.16,
            cx, cy - s * 0.36,
            cx + s * 0.03, cy - s * 0.16,
            cx + s * 0.10, cy - s * 0.32,
            cx + s * 0.16, cy - s * 0.10,
            fill=color, outline=outline, width=width, joinstyle=tk.ROUND,
        )
        self.canvas.create_oval(
            cx - s * 0.045, cy - s * 0.43, cx + s * 0.045, cy - s * 0.34,
            fill=color, outline=outline, width=width,
        )


    def _mount_vertical_scroller(
        self, parent: tk.Misc, background: str
    ) -> tuple[tk.Frame, tk.Canvas, tk.Frame]:
        """یک قاب قابل‌اسکرول بساز: Canvas + Scrollbar + Frame داخلی."""
        shell = tk.Frame(parent, bg=background)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(0, weight=1)
        canvas = tk.Canvas(shell, bg=background, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(shell, orient="vertical", command=canvas.yview, style="Vertical.TScrollbar")
        canvas.configure(yscrollcommand=bar.set)
        inner = tk.Frame(canvas, bg=background)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        bar.grid_remove()
        fitted = {"width": -1, "height": -1}

        def refresh(_event: object = None) -> None:
            width = canvas.winfo_width()
            visible = canvas.winfo_height()
            if width <= 1 or visible <= 1:
                return
            needed = max(inner.winfo_reqheight(), 1)
            target = needed if needed > visible else visible
            if fitted["width"] != width or fitted["height"] != target:
                fitted["width"] = width
                fitted["height"] = target
                canvas.itemconfigure(window_id, width=width, height=target)
            canvas.configure(scrollregion=(0, 0, width, target))
            overflows = needed > visible + 1
            if overflows and not bar.winfo_ismapped():
                bar.grid(row=0, column=1, sticky="ns")
            elif not overflows and bar.winfo_ismapped():
                bar.grid_remove()
                canvas.yview_moveto(0)

        inner.bind("<Configure>", refresh)
        canvas.bind("<Configure>", refresh)
        self._scroll_canvases.append(canvas)
        self._scroll_refresh.append(refresh)
        return shell, canvas, inner

    def _refresh_scrollers(self) -> None:
        for refresh in self._scroll_refresh:
            refresh()

    def _pointer_inside(self, widget: tk.Misc, event: tk.Event) -> bool:
        if not widget.winfo_viewable():
            return False
        left = widget.winfo_rootx()
        top = widget.winfo_rooty()
        return left <= event.x_root < left + widget.winfo_width() and top <= event.y_root < top + widget.winfo_height()

    def _wheel_widget_owns_scroll(self, widget: tk.Misc) -> bool:
        """Leave the wheel to controls that already scroll or change a value."""
        return isinstance(widget, (tk.Text, tk.Spinbox, tk.Scale, ttk.Scale))

    def _wheel_steps(self, event: tk.Event) -> int:
        number = getattr(event, "num", None)
        if number == 4:
            return -3
        if number == 5:
            return 3
        delta = int(getattr(event, "delta", 0) or 0)
        if delta == 0:
            return 0
        if abs(delta) >= 120:
            return int(-delta / 120) or (-1 if delta > 0 else 1)
        steps = max(abs(delta), 1)
        return -steps if delta > 0 else steps

    def _on_mouse_wheel(self, event: tk.Event) -> str | None:
        """چرخ ماوس / ترک‌پد را فقط به اسکرولر زیر نشانگر بده."""
        if self._wheel_widget_owns_scroll(event.widget):
            return None
        steps = self._wheel_steps(event)
        if steps == 0:
            return None
        for canvas in self._scroll_canvases:
            try:
                if self._pointer_inside(canvas, event):
                    canvas.yview_scroll(steps, "units")
                    return "break"
            except tk.TclError:
                continue
        return None

    def _build_comparison(self) -> None:
        """زبانهٔ مقایسه: کنترل‌ها، جدول، نمودارها و دکمهٔ CSV."""
        tab = self.compare_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)
        shell, _canvas, inner = self._mount_vertical_scroller(tab, NAVY)
        shell.grid(row=0, column=0, sticky="nsew")
        card = tk.Frame(inner, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=8, pady=8)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(3, weight=1)

        header = tk.Frame(card, bg=PANEL)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))
        self._label(header, "مقایسه الگوریتم‌ها", self.font_title).pack(side=tk.RIGHT)
        controls = tk.Frame(header, bg=PANEL)
        controls.pack(side=tk.RIGHT, padx=(0, 18))
        self.export_button = ttk.Button(
            controls,
            text="خروجی CSV",
            style="Secondary.TButton",
            command=self._export_comparison,
            state=tk.DISABLED,
        )
        self.compare_button = ttk.Button(
            controls,
            text="اجرای مقایسه",
            style="Accent.TButton",
            command=self._start_comparison,
        )
        self.compare_spin = tk.Spinbox(
            controls,
            from_=MIN_N,
            to=MAX_N,
            textvariable=self.compare_n_var,
            width=4,
            justify="center",
            state="readonly",
            font=self.font_base,
            bg=INSET,
            fg=TEXT,
            readonlybackground=INSET,
            buttonbackground="#24344d",
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=EMERALD,
            relief="flat",
        )
        self._label(controls, "اندازه N", self.font_base).pack(side=tk.RIGHT, padx=(8, 0))
        self.compare_spin.pack(side=tk.RIGHT, padx=(8, 0))
        self.compare_button.pack(side=tk.RIGHT, padx=(8, 0))
        self.export_button.pack(side=tk.RIGHT)

        status_row = tk.Frame(card, bg=PANEL)
        status_row.grid(row=1, column=0, sticky="ew", padx=16, pady=(4, 0))
        ttk.Button(
            status_row,
            text="راهنمای شمارنده‌ها",
            style="Secondary.TButton",
            command=self._show_comparison_help,
        ).pack(side=tk.LEFT)
        self._label(
            status_row,
            "",
            self.font_base,
            EMERALD,
            textvariable=self._cmp_status,
            anchor="e",
            justify="right",
        ).pack(side=tk.RIGHT, fill="x", expand=True)

        self._label(
            card,
            "شمارنده‌ها واحد یکسانی نیستند. زمان‌ها میانهٔ اجرای بدون انیمیشن‌اند و شکست ژنتیک حذف نمی‌شود.",
            self.font_base,
            MUTED,
            anchor="e",
            justify="right",
            wraplength=980,
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=(10, 10))

        body = tk.Frame(card, bg=PANEL)
        body.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 12))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)

        table = tk.Frame(body, bg=PANEL)
        table.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        headers = ("الگوریتم", "ارزیابی‌ها", "زمان میانه (ms)", "نرخ موفقیت", "گره جستجو / نسل")
        for index, title in enumerate(headers):
            grid_column = len(headers) - 1 - index
            table.columnconfigure(grid_column, weight=1)
            self._label(table, title, self.font_base, MUTED, anchor="e").grid(
                row=0, column=grid_column, sticky="e", padx=12, pady=(0, 8)
            )
        order = (
            ("backtracking", "عقب‌گرد"),
            ("forward_checking_mrv", "بررسی پیشرو + MRV"),
            ("genetic", "الگوریتم ژنتیک"),
        )
        for row_index, (key, title) in enumerate(order, start=1):
            background = "#12263c" if row_index % 2 else PANEL
            values = [
                title,
                self._cmp_cells[key]["evaluations"],
                self._cmp_cells[key]["time"],
                self._cmp_cells[key]["success"],
                self._cmp_cells[key]["nodes"],
            ]
            for index, value in enumerate(values):
                grid_column = len(values) - 1 - index
                options = {"bg": background, "anchor": "e"}
                if isinstance(value, tk.StringVar):
                    options["textvariable"] = value
                    text = ""
                else:
                    text = value
                name_font = (self.family, 14, "bold") if index == 0 else self.font_base
                self._label(table, text, name_font, TEXT, **options).grid(
                    row=row_index, column=grid_column, sticky="ew", padx=12, pady=6
                )

        self.time_chart = tk.Canvas(body, bg=INSET, height=190, highlightthickness=1, highlightbackground=LINE)
        self.eval_chart = tk.Canvas(body, bg=INSET, height=190, highlightthickness=1, highlightbackground=LINE)
        self.time_chart.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        self.eval_chart.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        self.time_chart.bind("<Configure>", self._on_chart_configure)
        self.eval_chart.bind("<Configure>", self._on_chart_configure)

        self._label(
            body,
            "",
            self.font_hint,
            MUTED,
            textvariable=self._cmp_detail,
            justify="right",
            anchor="e",
            wraplength=900,
        ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _comparison_size(self) -> int:
        try:
            value = int(float(self.compare_n_var.get()))
        except (tk.TclError, ValueError):
            value = 8
        return max(MIN_N, min(MAX_N, value))

    def _start_comparison(self) -> None:
        """معیارسنجی را در نخ پس‌زمینه شروع کن؛ کلیک دوباره نادیده گرفته می‌شود."""
        if self._cmp_running or self._cmp_closing:
            return
        size = self._comparison_size()
        self.compare_n_var.set(str(size))
        self._cmp_running = True
        self.compare_button.configure(state=tk.DISABLED)
        self.export_button.configure(state=tk.DISABLED)
        self._cmp_status.set("مقایسه شروع شد. انیمیشن صفحه در این اندازه‌گیری نیست.")
        worker = threading.Thread(
            target=self._comparison_worker,
            args=(size,),
            daemon=True,
            name="nqueens-benchmark",
        )
        worker.start()
        self._schedule_comparison_poll()

    def _comparison_worker(self, size: int) -> None:
        """روی نخ کارگر فقط محاسبه کن؛ ویجت Tk را اینجا دست نزن."""
        try:
            report = run_benchmark(size, progress=self._enqueue_progress)
        except Exception as exc:
            self._cmp_queue.put(("error", str(exc)))
            return
        self._cmp_queue.put(("done", report))

    def _enqueue_progress(self, done: int, total: int, message: str) -> None:
        """پیشرفت را از نخ کارگر به صف امن برای نخ UI بفرست."""
        self._cmp_queue.put(("progress", done, total, message))

    def _schedule_comparison_poll(self) -> None:
        """هر چند ده میلی‌ثانیه صف مقایسه را از نخ اصلی بخوان."""
        if self._cmp_after is not None:
            self.root.after_cancel(self._cmp_after)
        self._cmp_after = self.root.after(80, self._poll_comparison)

    def _poll_comparison(self) -> None:
        """پیام‌های صف را بردار و فقط از اینجا ویجت‌های مقایسه را به‌روز کن."""
        self._cmp_after = None
        if self._cmp_closing:
            return
        try:
            while True:
                item = self._cmp_queue.get_nowait()
                kind = item[0]
                if kind == "progress":
                    done, total, message = item[1], item[2], item[3]
                    self._cmp_status.set(f"{message} ({to_fa(done)} از {to_fa(total)})")
                elif kind == "done":
                    self._show_benchmark_report(item[1])
                    self._finish_comparison("مقایسه تمام شد. زمان جدول، میانهٔ اجراهاست.")
                elif kind == "error":
                    self._finish_comparison(f"خطا در مقایسه: {item[1]}")
        except queue.Empty:
            pass
        except tk.TclError:
            return
        if self._cmp_running and not self._cmp_closing:
            self._cmp_after = self.root.after(80, self._poll_comparison)

    def _finish_comparison(self, status: str) -> None:
        self._cmp_running = False
        self._cmp_status.set(status)
        if self._cmp_closing:
            return
        self.compare_button.configure(state=tk.NORMAL)
        if self._cmp_report is not None:
            self.export_button.configure(state=tk.NORMAL)

    def _show_benchmark_report(self, report: BenchmarkReport) -> None:
        """جدول، جزئیات و نمودارهای زبانهٔ مقایسه را از گزارش پر کن."""
        self._cmp_report = report
        for summary in report.summaries:
            cells = self._cmp_cells[summary.algorithm]
            cells["evaluations"].set(_format_count(summary.median_evaluations))
            cells["time"].set(_format_ms(summary.median_time_s))
            cells["success"].set(
                f"{to_fa(summary.successes)} از {to_fa(len(summary.runs))} ({_fa_float(summary.success_rate * 100, 1)}٪)"
            )
            if summary.representative_generations is not None:
                cells["nodes"].set(f"نسل {_format_count(summary.representative_generations)}")
            elif summary.representative_nodes is not None:
                cells["nodes"].set(f"گره {to_fa(summary.representative_nodes)}")
            else:
                cells["nodes"].set("—")
        forward = report.summary("forward_checking_mrv")
        genetic = report.summary("genetic")
        constraint_checks = forward.runs[0].constraint_checks
        parts = [
            "زمان‌ها میانه هستند و اجرای ناموفق ژنتیک حذف نشده است.",
            "میانگین زمان: "
            + " | ".join(
                f"{item.display_name} {_format_ms(item.mean_time_s)}"
                for item in report.summaries
            )
            + " میلی‌ثانیه.",
        ]
        if constraint_checks is not None:
            parts.append(f"بررسی قیدها در بررسی پیشرو: {to_fa(constraint_checks)}.")
        parts.append(
            f"ژنتیک: {to_fa(genetic.successes)} موفق و {to_fa(genetic.failures)} ناموفق."
        )
        if genetic.median_success_time_s is not None:
            parts.append(f"میانهٔ زمان موفق‌ها: {_format_ms(genetic.median_success_time_s)} میلی‌ثانیه.")
        if genetic.median_failure_time_s is not None:
            parts.append(f"میانهٔ زمان ناموفق‌ها: {_format_ms(genetic.median_failure_time_s)} میلی‌ثانیه.")
        self._cmp_detail.set(" ".join(parts))
        self._draw_comparison_charts()

    def _on_chart_configure(self, event: tk.Event) -> None:
        if event.width <= 1 or event.height <= 1 or self._cmp_report is None:
            return
        self._draw_comparison_charts()

    def _draw_comparison_charts(self) -> None:
        report = self._cmp_report
        if report is None:
            return
        colors = {
            "backtracking": CHART_BACKTRACKING,
            "forward_checking_mrv": CHART_FORWARD,
            "genetic": CHART_GENETIC,
        }
        short_names = {
            "backtracking": "عقب‌گرد",
            "forward_checking_mrv": "پیشرو+MRV",
            "genetic": "ژنتیک",
        }
        time_rows = [
            (short_names[item.algorithm], item.median_time_s * 1000, colors[item.algorithm])
            for item in report.summaries
        ]
        eval_rows = [
            (short_names[item.algorithm], item.median_evaluations, colors[item.algorithm])
            for item in report.summaries
        ]
        self._draw_bars(self.time_chart, "زمان میانه (میلی‌ثانیه)", time_rows, _format_ms_value)
        self._draw_bars(self.eval_chart, "میانهٔ ارزیابی‌ها", eval_rows, _format_count)

    def _draw_bars(self, canvas: tk.Canvas, title: str, rows: list, formatter) -> None:
        """نمودار میله‌ای افقی برای زمان یا تعداد ارزیابی بکِش."""
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 80 or height < 60:
            return
        canvas.create_text(
            width - 12,
            14,
            text=title,
            anchor="e",
            fill=TEXT,
            font=self.font_small,
        )
        maximum = max(value for _label, value, _color in rows) or 1.0
        top = 32
        row_height = (height - top - 10) / len(rows)
        label_width = 110
        value_width = 78
        bar_left = 12
        bar_right = max(width - label_width - value_width, bar_left + 8)
        span = max(bar_right - bar_left, 8)
        for index, (label, value, color) in enumerate(rows):
            y = top + index * row_height + row_height / 2
            bar_width = span * (float(value) / float(maximum))
            canvas.create_text(width - 10, y, text=label, anchor="e", fill=MUTED, font=self.font_small)
            canvas.create_rectangle(
                bar_left,
                y - 9,
                bar_left + max(bar_width, 2),
                y + 9,
                fill=color,
                outline="",
            )
            label_text = formatter(value)
            text_x = bar_right + 10
            chip_width = max(len(label_text) * 9, 36)
            canvas.create_rectangle(
                text_x - 4,
                y - 11,
                text_x + chip_width,
                y + 11,
                fill="#0f172a",
                outline="",
            )
            canvas.create_text(
                text_x,
                y,
                text=label_text,
                anchor="w",
                fill=TEXT,
                font=self.font_small,
            )

    def _export_comparison(self) -> None:
        """از کاربر مسیر بپرس و گزارش مقایسه را CSV ذخیره کن."""
        report = self._cmp_report
        if report is None or self._cmp_closing:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="ذخیره نتایج مقایسه",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile=f"nqueens_n{report.n}.csv",
        )
        if not path:
            return
        try:
            export_csv(report, path)
        except OSError as exc:
            self._cmp_status.set(f"ذخیره نشد: {exc}")
            return
        self._cmp_status.set("فایل CSV ذخیره شد.")

    def _show_comparison_help(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("راهنمای مقایسه")
        window.configure(bg=PANEL)
        window.geometry("720x460")
        window.transient(self.root)
        text = tk.Text(
            window,
            wrap="word",
            bg=INSET,
            fg=TEXT,
            font=self.font_base,
            relief="flat",
            padx=16,
            pady=12,
            cursor="arrow",
        )
        text.tag_configure("body", justify="right")
        text.pack(fill="both", expand=True, padx=12, pady=12)
        body = "\n\n".join(EVALUATION_DEFINITIONS)
        body += (
            "\n\nعقب‌گرد و بررسی پیشرو هر کدام ۷ بار تکرار می‌شوند و زمان جدول میانهٔ همان تکرارهاست. "
            "الگوریتم ژنتیک ۳۰ بار با دانه‌های ۱۰۰۰ تا ۱۰۲۹ اجرا می‌شود. "
            "اجرای ناموفق در میانه، میانگین و نرخ موفقیت می‌ماند."
        )
        text.insert("1.0", body, "body")
        text.configure(state=tk.DISABLED)


def _format_count(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return to_fa(int(round(value)))
    return _fa_float(value, 1)


def _format_ms(seconds: float) -> str:
    return _fa_float(seconds * 1000, 2)


def _format_ms_value(milliseconds: float) -> str:
    return _fa_float(milliseconds, 2)


def run_app() -> None:
    """نقطهٔ ورود رابط؛ main.py همین را صدا می‌زند."""
    NQueensApp().run()
