# -*- coding: utf-8 -*-
"""
================================================================
  ТРИ В РЯД: Самоцветы  —  сочная match-3 игра в одном файле
----------------------------------------------------------------
  Правила: меняй местами соседние камни, собирай 3 и более в
  ряд — они сгорают, сверху падают новые. Каскады дают множитель
  ×2, ×3, ×4... За 4 в ряд бонус +50, за 5 и больше +150.

  Управление:
    Мышь      клик по камню — выбрать, клик по соседнему —
              обменять, или просто перетащи камень мышью.
    P / З     пауза            Esc — пауза
    N / Т     новая игра
    H / Р     подсказка (подсветит возможный ход)
================================================================
"""
import math
import os
import random
import sys

try:
    import tkinter as tk
except ImportError:
    tk = None          # логику можно тестировать без экрана

# ---------------- параметры поля ----------------
ROWS, COLS = 8, 8
KINDS = 6
CELL = 54
BOARD_B = 12                                   # отступ стакана внутри канваса
BOARD_W, BOARD_H = COLS * CELL, ROWS * CELL
CV_W, CV_H = BOARD_W + BOARD_B * 2, BOARD_H + BOARD_B * 2
PANEL_W, PAD = 250, 14
FRAME_MS = 16                                  # кадр анимации

# ---------------- оформление ----------------
BG_APP    = '#14171F'
BG_BOARD1 = '#1A1F2B'
BG_BOARD2 = '#1E2431'
PANEL_BG  = '#181C26'
BTN_BG    = '#252B3B'
TXT       = '#F2F4F8'
TXT_DIM   = '#9AA3B2'
ACCENT    = '#FFD500'

FONT_LBL   = ('Segoe UI', 14, 'bold')
FONT_VAL   = ('Segoe UI', 22, 'bold')
FONT_BIG   = ('Segoe UI', 26, 'bold')
FONT_HINT  = ('Segoe UI', 11)
FONT_POP   = ('Segoe UI', 16, 'bold')
FONT_COMBO = ('Segoe UI', 22, 'bold')

GEM_COLORS = ['#F44336', '#3EDC55', '#3A7BFF', '#FF8C1A', '#B455E8', '#00E5EE']


def shade(color, f):
    """осветлить (f>0) или затемнить (f<0) цвет вида #RRGGBB"""
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    if f >= 0:
        r, g, b = (int(v + (255 - v) * f) for v in (r, g, b))
    else:
        r, g, b = (int(v * (1 + f)) for v in (r, g, b))
    return '#%02X%02X%02X' % (r, g, b)


def lerp_color(a, b, t):
    """плавный переход цвета a -> b при t от 0 до 1"""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02X%02X%02X' % tuple(int(x + (y - x) * t) for x, y in zip(ca, cb))


def draw_gem(cv, x, y, size, kind, tag=()):
    """рисует самоцвет; возвращает список id элементов канваса"""
    col = GEM_COLORS[(kind - 1) % len(GEM_COLORS)]
    cx, cy = x + size / 2.0, y + size / 2.0
    R = size * 0.40
    dark = shade(col, -0.45)
    items = []
    if kind == 1:      # рубин — круг
        items.append(cv.create_oval(cx - R, cy - R, cx + R, cy + R,
                                    fill=col, outline=dark, width=2, tags=tag))
    elif kind == 2:    # изумруд — ромб
        items.append(cv.create_polygon(
            cx, cy - R * 1.15, cx + R * 1.05, cy, cx, cy + R * 1.15, cx - R * 1.05, cy,
            fill=col, outline=dark, width=2, tags=tag))
    elif kind == 3:    # сапфир — квадрат
        s = R * 1.2
        items.append(cv.create_rectangle(cx - s, cy - s, cx + s, cy + s,
                                         fill=col, outline=dark, width=2, tags=tag))
    elif kind == 4:    # янтарь — треугольник
        items.append(cv.create_polygon(
            cx, cy - R * 1.2, cx + R * 1.15, cy + R * 0.85, cx - R * 1.15, cy + R * 0.85,
            fill=col, outline=dark, width=2, tags=tag))
    elif kind == 5:    # аметист — шестиугольник
        pts = []
        for i in range(6):
            a = math.pi / 3.0 * i - math.pi / 2.0
            pts.append(cx + R * math.cos(a))
            pts.append(cy + R * math.sin(a))
        items.append(cv.create_polygon(*pts, fill=col, outline=dark, width=2, tags=tag))
    else:              # топаз — звезда
        pts = []
        for i in range(10):
            a = math.pi / 5.0 * i - math.pi / 2.0
            rr = R * 1.15 if i % 2 == 0 else R * 0.52
            pts.append(cx + rr * math.cos(a))
            pts.append(cy + rr * math.sin(a))
        items.append(cv.create_polygon(*pts, fill=col, outline=dark, width=2, tags=tag))
    # блик
    items.append(cv.create_oval(cx - R * 0.42, cy - R * 0.58, cx - R * 0.02, cy - R * 0.18,
                                fill=shade(col, 0.55), outline='', width=0, tags=tag))
    return items


class Match3Core:
    """игровая логика без интерфейса (удобно тестировать)"""

    def __init__(self, rows=ROWS, cols=COLS, kinds=KINDS):
        self.rows, self.cols, self.kinds = rows, cols, kinds
        self.rng = random.Random()
        self.reset()

    # ---------- создание поля ----------
    def reset(self):
        self.score = 0
        self.grid = [[0] * self.cols for _ in range(self.rows)]
        for _try in range(300):
            self._fill_no_matches()
            if self.find_valid_moves():
                break

    def _fill_no_matches(self):
        """заполнить поле без готовых совпадений на старте"""
        g = self.grid
        for r in range(self.rows):
            for c in range(self.cols):
                while True:
                    k = self.rng.randint(1, self.kinds)
                    if c >= 2 and g[r][c - 1] == k and g[r][c - 2] == k:
                        continue
                    if r >= 2 and g[r - 1][c] == k and g[r - 2][c] == k:
                        continue
                    g[r][c] = k
                    break

    def shuffle_board(self):
        """перемешать камни: без совпадений и с хотя бы одним ходом"""
        flat = [self.grid[r][c] for r in range(self.rows) for c in range(self.cols)]
        for _ in range(1000):
            self.rng.shuffle(flat)
            it = iter(flat)
            self.grid = [[next(it) for _ in range(self.cols)] for _ in range(self.rows)]
            if not self.find_matches() and self.find_valid_moves():
                return True
        return False

    # ---------- поиск совпадений ----------
    def find_runs(self, grid=None):
        """все серии длиной 3+: список (вид камня, [(r, c), ...])"""
        g = grid if grid is not None else self.grid
        runs = []
        for r in range(self.rows):
            c = 0
            while c < self.cols:
                k = g[r][c]
                if k:
                    n = 1
                    while c + n < self.cols and g[r][c + n] == k:
                        n += 1
                    if n >= 3:
                        runs.append((k, [(r, c + i) for i in range(n)]))
                    c += n
                else:
                    c += 1
        for c in range(self.cols):
            r = 0
            while r < self.rows:
                k = g[r][c]
                if k:
                    n = 1
                    while r + n < self.rows and g[r + n][c] == k:
                        n += 1
                    if n >= 3:
                        runs.append((k, [(r + i, c) for i in range(n)]))
                    r += n
                else:
                    r += 1
        return runs

    def find_matches(self, grid=None):
        s = set()
        for _k, run in self.find_runs(grid):
            s.update(run)
        return s

    # ---------- обмены и ходы ----------
    def swap(self, r1, c1, r2, c2):
        g = self.grid
        g[r1][c1], g[r2][c2] = g[r2][c2], g[r1][c1]

    def is_valid_swap(self, r1, c1, r2, c2):
        """валидный обмен = соседние клетки, разные камни, будет состав"""
        if not (0 <= r1 < self.rows and 0 <= c1 < self.cols
                and 0 <= r2 < self.rows and 0 <= c2 < self.cols):
            return False
        if abs(r1 - r2) + abs(c1 - c2) != 1:
            return False
        if self.grid[r1][c1] == self.grid[r2][c2]:
            return False
        self.swap(r1, c1, r2, c2)
        ok = bool(self.find_matches())
        self.swap(r1, c1, r2, c2)
        return ok

    def find_valid_moves(self):
        moves = []
        for r in range(self.rows):
            for c in range(self.cols):
                if c + 1 < self.cols and self.is_valid_swap(r, c, r, c + 1):
                    moves.append((r, c, r, c + 1))
                if r + 1 < self.rows and self.is_valid_swap(r, c, r + 1, c):
                    moves.append((r, c, r + 1, c))
        return moves

    # ---------- сжигание и гравитация ----------
    def remove_cells(self, cells, wave=1, runs=None):
        """убрать камни, начислить очки; возвращает набранные очки"""
        n = len(set(cells))
        bonus = 0
        for _k, run in (runs or []):
            if len(run) == 4:
                bonus += 50
            elif len(run) >= 5:
                bonus += 150
        for (r, c) in cells:
            self.grid[r][c] = 0
        pts = n * 20 * wave + bonus
        self.score += pts
        return pts

    def collapse_and_refill(self):
        """гравитация + новые камни сверху.
        moves:  (c, r_откуда, r_куда) для существующих камней
        spawns: (c, r_куда, вид, номер_сверху) для новых"""
        moves, spawns = [], []
        for c in range(self.cols):
            write = self.rows - 1
            for r in range(self.rows - 1, -1, -1):
                if self.grid[r][c]:
                    if write != r:
                        self.grid[write][c] = self.grid[r][c]
                        self.grid[r][c] = 0
                        moves.append((c, r, write))
                    write -= 1
            slot = 0
            for r in range(write, -1, -1):
                slot += 1
                k = self.rng.randint(1, self.kinds)
                self.grid[r][c] = k
                spawns.append((c, r, k, slot))
        return moves, spawns


class Match3App:
    """интерфейс и анимации"""

    def __init__(self, root):
        self.root = root
        self.core = Match3Core(ROWS, COLS, KINDS)
        self.sprites = [[None] * COLS for _ in range(ROWS)]
        self.busy = False            # идёт анимация — мышь заблокирована
        self.paused = False
        self.wave = 0                # номер волны каскада (множитель очков)
        self.level_shown = 1
        self.selected = None
        self.press_cell = None
        self.sel_item1 = None
        self.sel_item2 = None
        self._pulse_after = None
        self.hint_items = []
        self.hint_after = None
        self.pause_items = []
        self.hover_item = None
        self.record = self._load_record()
        self._build_ui()
        self._bind()
        root.protocol('WM_DELETE_WINDOW', self._on_close)
        self._new_game()
        self._center_window()

    # ---------------- интерфейс ----------------
    def _build_ui(self):
        self.root.title('ТРИ В РЯД — Самоцветы')
        self.root.configure(bg=PANEL_BG)
        self.root.resizable(False, False)

        frame = tk.Frame(self.root, bg=PANEL_BG)
        frame.pack(padx=PAD, pady=PAD)

        self.canvas = tk.Canvas(frame, width=CV_W, height=CV_H,
                                bg=BG_APP, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='n')

        panel = tk.Frame(frame, bg=PANEL_BG)
        panel.grid(row=0, column=1, sticky='n', padx=(PAD, 0))

        tk.Label(panel, text='ТРИ В РЯД', font=FONT_BIG, bg=PANEL_BG, fg=ACCENT).pack()
        tk.Label(panel, text='САМОЦВЕТЫ', font=('Segoe UI', 12, 'bold'),
                 bg=PANEL_BG, fg=TXT_DIM).pack(pady=(0, 10))

        self.var_score = tk.StringVar(value='0')
        self.var_record = tk.StringVar(value='0')
        self.var_level = tk.StringVar(value='1')
        for name, var in (('СЧЁТ', self.var_score),
                          ('РЕКОРД', self.var_record),
                          ('УРОВЕНЬ', self.var_level)):
            tk.Label(panel, text=name, font=('Segoe UI', 13, 'bold'), bg=PANEL_BG,
                     fg=TXT_DIM).pack()
            tk.Label(panel, textvariable=var, font=('Segoe UI', 20, 'bold'), bg=PANEL_BG,
                     fg=TXT).pack(pady=(0, 2))

        tk.Button(panel, text='НОВАЯ ИГРА  (N)', font=FONT_LBL, bg=BTN_BG, fg=TXT,
                  activebackground='#323A52', activeforeground='#FFFFFF', relief='flat',
                  cursor='hand2', command=self._btn_new).pack(fill='x', pady=(8, 2))
        tk.Button(panel, text='ПАУЗА  (P)', font=FONT_LBL, bg=BTN_BG, fg=TXT,
                  activebackground='#323A52', activeforeground='#FFFFFF', relief='flat',
                  cursor='hand2', command=self._btn_pause).pack(fill='x', pady=2)
        tk.Button(panel, text='ПОДСКАЗКА  (H)', font=FONT_LBL, bg=BTN_BG, fg=TXT,
                  activebackground='#323A52', activeforeground='#FFFFFF', relief='flat',
                  cursor='hand2', command=self._btn_hint).pack(fill='x', pady=2)

        tk.Label(panel, text='Клик — выбрать,\nклик рядом — обменять\nили тащи камень мышью',
                 font=('Segoe UI', 11), bg=PANEL_BG, fg=TXT_DIM,
                 justify='left').pack(pady=(10, 0))

        # строка статуса — под всем окном, чтобы ничего не обрезалось
        self.var_status = tk.StringVar(value='')
        tk.Label(frame, textvariable=self.var_status, font=('Segoe UI', 12, 'bold'),
                 bg=PANEL_BG, fg='#7EE087', anchor='w', justify='left'
                 ).grid(row=1, column=0, columnspan=2, sticky='we', pady=(6, 0))

    def _bind(self):
        self.canvas.bind('<Button-1>', self._on_press)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)
        self.canvas.bind('<Motion>', self._on_motion)
        self.canvas.bind('<Leave>', self._on_leave)
        self.canvas.bind('<Button-3>', lambda e: self._deselect())
        self.root.bind('<KeyPress>', self._on_key)

    def _btn_new(self):
        self.canvas.focus_set()
        self._new_game()

    def _btn_pause(self):
        self.canvas.focus_set()
        self._toggle_pause()

    def _btn_hint(self):
        self.canvas.focus_set()
        self._hint()

    def _center_window(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        x = max(0, (self.root.winfo_screenwidth() - w) // 2)
        y = max(0, (self.root.winfo_screenheight() - h) // 2 - 40)
        self.root.geometry('+%d+%d' % (x, y))

    def _alive(self):
        try:
            return bool(self.root.winfo_exists())
        except Exception:
            return False

    # ---------------- рекорд ----------------
    def _record_path(self):
        try:
            if getattr(sys, 'frozen', False):
                base = os.path.dirname(sys.executable)
            else:
                base = os.path.dirname(os.path.abspath(__file__))
            return os.path.join(base, 'tri_v_ryad_rekord.txt')
        except Exception:
            return None

    def _load_record(self):
        try:
            p = self._record_path()
            if p and os.path.exists(p):
                with open(p, 'r', encoding='utf-8') as f:
                    return max(0, int(f.read().strip() or 0))
        except Exception:
            pass
        return 0

    def _maybe_save_record(self):
        if self.core.score > self.record:
            self.record = self.core.score
            try:
                p = self._record_path()
                if p:
                    with open(p, 'w', encoding='utf-8') as f:
                        f.write(str(self.record))
            except Exception:
                pass

    def _on_close(self):
        self._maybe_save_record()
        self.root.destroy()

    # ---------------- отрисовка поля ----------------
    def _cell_xy(self, r, c):
        return BOARD_B + c * CELL, BOARD_B + r * CELL

    def _draw_static(self):
        cv = self.canvas
        cv.delete('all')
        # фон-градиент
        steps = 24
        for i in range(steps):
            t = i / float(steps - 1)
            col = lerp_color('#1B2233', '#10131B', t)
            y0 = CV_H * i / steps
            y1 = CV_H * (i + 1) / steps + 1
            cv.create_rectangle(0, y0, CV_W, y1, width=0, fill=col)
        # шахматные клетки
        for r in range(ROWS):
            for c in range(COLS):
                x, y = self._cell_xy(r, c)
                col = BG_BOARD1 if (r + c) % 2 == 0 else BG_BOARD2
                cv.create_rectangle(x, y, x + CELL, y + CELL, fill=col, outline='#242B3A')
        # рамка поля
        cv.create_rectangle(BOARD_B - 3, BOARD_B - 3,
                            BOARD_B + BOARD_W + 3, BOARD_B + BOARD_H + 3,
                            outline='#2A3348', width=2)

    def _clear_sprites(self):
        for row in self.sprites:
            for ids in row:
                for id_ in (ids or []):
                    try:
                        self.canvas.delete(id_)
                    except tk.TclError:
                        pass
        self.sprites = [[None] * COLS for _ in range(ROWS)]

    def _make_all_sprites(self):
        self._clear_sprites()
        for r in range(ROWS):
            for c in range(COLS):
                x, y = self._cell_xy(r, c)
                self.sprites[r][c] = draw_gem(self.canvas, x, y, CELL, self.core.grid[r][c])

    # ---------------- выбор и мышь ----------------
    def _hit(self, e):
        c = int((e.x - BOARD_B) // CELL)
        r = int((e.y - BOARD_B) // CELL)
        if 0 <= r < ROWS and 0 <= c < COLS:
            return (r, c)
        return None

    @staticmethod
    def _adjacent(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1

    def _select(self, cell):
        self._deselect()
        self.selected = cell
        r, c = cell
        x, y = self._cell_xy(r, c)
        self.sel_item1 = self.canvas.create_rectangle(
            x + 2, y + 2, x + CELL - 2, y + CELL - 2, outline=ACCENT, width=3)
        self.sel_item2 = self.canvas.create_rectangle(
            x + 5, y + 5, x + CELL - 5, y + CELL - 5, outline='#FFFFFF', width=2)
        self._pulse_state = False
        self._pulse_step()

    def _pulse_step(self):
        if self.selected is None:
            return
        self._pulse_state = not self._pulse_state
        try:
            if self._pulse_state:
                self.canvas.itemconfig(self.sel_item1, width=5, outline='#FFFFFF')
                self.canvas.itemconfig(self.sel_item2, width=3, outline=ACCENT)
            else:
                self.canvas.itemconfig(self.sel_item1, width=3, outline=ACCENT)
                self.canvas.itemconfig(self.sel_item2, width=2, outline='#FFFFFF')
        except tk.TclError:
            return
        self._pulse_after = self.root.after(280, self._pulse_step)

    def _deselect(self):
        self.selected = None
        if getattr(self, '_pulse_after', None):
            try:
                self.root.after_cancel(self._pulse_after)
            except Exception:
                pass
            self._pulse_after = None
        for it in (self.sel_item1, self.sel_item2):
            if it:
                try:
                    self.canvas.delete(it)
                except tk.TclError:
                    pass
        self.sel_item1 = self.sel_item2 = None

    def _on_press(self, e):
        self.press_cell = None
        if self.paused or self.busy:
            return
        cell = self._hit(e)
        if cell is None:
            return
        self.press_cell = cell
        if self.selected and self._adjacent(self.selected, cell):
            self._try_swap(self.selected, cell)
        elif self.selected == cell:
            self._deselect()
        else:
            self._select(cell)

    def _on_release(self, e):
        if self.paused or self.busy:
            return
        pc = self.press_cell
        self.press_cell = None
        if pc is None:
            return
        cell = self._hit(e)
        if cell is None or cell == pc:
            return
        if self._adjacent(pc, cell):
            self._try_swap(pc, cell)

    def _on_motion(self, e):
        if self.hover_item is None:
            self.hover_item = self.canvas.create_rectangle(
                0, 0, 0, 0, outline='#465270', width=2, state='hidden')
        cell = self._hit(e)
        try:
            if self.busy or self.paused or cell is None:
                self.canvas.itemconfig(self.hover_item, state='hidden')
            else:
                r, c = cell
                x, y = self._cell_xy(r, c)
                self.canvas.coords(self.hover_item,
                                   x + 1, y + 1, x + CELL - 1, y + CELL - 1)
                self.canvas.itemconfig(self.hover_item, state='normal')
        except tk.TclError:
            pass

    def _on_leave(self, _e):
        if self.hover_item is not None:
            try:
                self.canvas.itemconfig(self.hover_item, state='hidden')
            except tk.TclError:
                pass

    # ---------------- клавиши ----------------
    def _on_key(self, e):
        ch = (e.char or '').lower()
        ks = e.keysym
        if ks == 'Escape' or ch in ('p', 'з'):
            self._toggle_pause()
        elif ch in ('n', 'т'):
            self._new_game()
        elif ch in ('h', 'р'):
            self._hint()
        return 'break'

    # ---------------- пауза ----------------
    def _toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self._show_pause()
        else:
            self._hide_pause()

    def _show_pause(self):
        cv = self.canvas
        self.pause_items = [
            cv.create_rectangle(0, CV_H / 2 - 70, CV_W, CV_H / 2 + 70,
                                fill='#0B0D12', outline='', stipple='gray50'),
            cv.create_text(CV_W / 2, CV_H / 2 - 22, text='ПАУЗА',
                           font=FONT_BIG, fill=ACCENT),
            cv.create_text(CV_W / 2, CV_H / 2 + 24, text='нажми P чтобы продолжить',
                           font=FONT_LBL, fill=TXT),
        ]

    def _hide_pause(self):
        for it in self.pause_items or []:
            try:
                self.canvas.delete(it)
            except tk.TclError:
                pass
        self.pause_items = []

    # ---------------- подсказка ----------------
    def _hint(self):
        if self.busy or self.paused:
            return
        self._cancel_hint()
        mvs = self.core.find_valid_moves()
        if not mvs:
            return
        r1, c1, r2, c2 = random.choice(mvs)
        for (r, c) in ((r1, c1), (r2, c2)):
            x, y = self._cell_xy(r, c)
            self.hint_items.append(self.canvas.create_rectangle(
                x + 2, y + 2, x + CELL - 2, y + CELL - 2, outline='#7CFFB2', width=4))
        st = {'n': 0}

        def blink():
            if not self._alive() or not self.hint_items:
                return
            st['n'] += 1
            visible = st['n'] % 2 == 1
            for it in self.hint_items:
                try:
                    self.canvas.itemconfig(it, state='hidden' if not visible else 'normal')
                except tk.TclError:
                    return
            if st['n'] < 6:
                self.hint_after = self.root.after(220, blink)
            else:
                self._cancel_hint()

        blink()

    def _cancel_hint(self):
        if getattr(self, 'hint_after', None):
            try:
                self.root.after_cancel(self.hint_after)
            except Exception:
                pass
        self.hint_after = None
        for it in self.hint_items or []:
            try:
                self.canvas.delete(it)
            except tk.TclError:
                pass
        self.hint_items = []

    # ---------------- обмен и каскады ----------------
    def _try_swap(self, a, b):
        if self.busy or self.paused:
            return
        self._deselect()
        self._cancel_hint()
        (r1, c1), (r2, c2) = a, b
        if not self.core.is_valid_swap(r1, c1, r2, c2):
            self.busy = True
            self._set_status('Нет состава — меняй только соседние камни!')
            self._animate_swap(a, b, lambda: self._animate_swap(b, a, self._idle))
            return
        self.busy = True
        self.wave = 0
        self.core.swap(r1, c1, r2, c2)
        self._animate_swap(a, b, self._resolve)

    def _idle(self):
        self.busy = False

    def _animate_swap(self, a, b, then):
        (ra, ca), (rb, cb) = a, b
        ax, ay = self._cell_xy(ra, ca)
        bx, by = self._cell_xy(rb, cb)
        ids_a = self.sprites[ra][ca]
        ids_b = self.sprites[rb][cb]
        plan = [(ids_a, ax, ay, bx, by), (ids_b, bx, by, ax, ay)]

        def done():
            self.sprites[ra][ca], self.sprites[rb][cb] = ids_b, ids_a
            if then:
                then()

        self._animate_moves(plan, 140, done, ease='smooth')

    def _animate_moves(self, plan, ms, then, ease='fall'):
        """план: [(ids, x0, y0, x1, y1), ...] — плавное перемещение спрайтов"""
        st = []
        for ids, x0, y0, x1, y1 in plan:
            st.append([ids, x0, y0, x1, y1, x0, y0])
        frames = max(2, int(ms / FRAME_MS))
        cv = self.canvas

        def ease_f(t):
            if ease == 'fall':
                return t * t
            return t * t * (3 - 2 * t)

        def step(i):
            if not self._alive():
                return
            t = ease_f(min(1.0, i / float(frames)))
            for e in st:
                ids, x0, y0, x1, y1, px, py = e
                nx = x0 + (x1 - x0) * t
                ny = y0 + (y1 - y0) * t
                dx, dy = nx - px, ny - py
                e[5], e[6] = nx, ny
                if abs(dx) > 0.01 or abs(dy) > 0.01:
                    for id_ in ids:
                        cv.move(id_, dx, dy)
            if i >= frames:
                if then:
                    then()
            else:
                self.root.after(FRAME_MS, lambda: step(i + 1))

        step(1)

    def _resolve(self):
        """волна каскада: найти составы, взорвать, уронить, повторить"""
        runs = self.core.find_runs()
        if not runs:
            self._after_cascade()
            return
        self.wave += 1
        cells, kinds = [], {}
        for kind, run in runs:
            for (r, c) in run:
                if (r, c) not in kinds:
                    cells.append((r, c))
                    kinds[(r, c)] = kind
        pts = self.core.remove_cells(cells, self.wave, runs)
        self._refresh_stats()
        self._burst(cells, kinds, pts)

    def _burst(self, cells, kinds, pts):
        cv = self.canvas
        for (r, c) in cells:
            for id_ in (self.sprites[r][c] or []):
                cv.delete(id_)
            self.sprites[r][c] = None
        rings, sparks = [], []
        for (r, c) in cells:
            x, y = self._cell_xy(r, c)
            cx, cy = x + CELL / 2.0, y + CELL / 2.0
            col = GEM_COLORS[(kinds[(r, c)] - 1) % len(GEM_COLORS)]
            ring = cv.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, outline=col, width=3)
            rings.append((ring, cx, cy, col))
            for _ in range(3):
                ang = random.random() * math.pi * 2
                spd = 2.2 + random.random() * 2.2
                dot = cv.create_oval(cx - 2, cy - 2, cx + 2, cy + 2,
                                     fill=col, outline='', width=0)
                sparks.append((dot, math.cos(ang) * spd, math.sin(ang) * spd, col))
        # всплывающие очки
        if cells:
            mx = sum(self._cell_xy(r, c)[0] for r, c in cells) / len(cells) + CELL / 2.0
            my = sum(self._cell_xy(r, c)[1] for r, c in cells) / len(cells) + CELL / 2.0
            label = '+%d' % pts
            if self.wave > 1:
                label += '  ×%d' % self.wave
            self._float_pop(cv.create_text(mx, my, text=label, font=FONT_POP, fill='#FFFFFF'))
        if self.wave >= 2:
            self._float_pop(cv.create_text(CV_W / 2, CV_H / 2 - 40,
                                           text='КОМБО ×%d!' % self.wave,
                                           font=FONT_COMBO, fill=ACCENT),
                            rise=36, ms=900)
        st = {'i': 0}
        FR = 7

        def step():
            if not self._alive():
                return
            st['i'] += 1
            t = min(1.0, st['i'] / float(FR))
            for (it, cx, cy, col) in rings:
                rad = 6 + 24 * t
                try:
                    cv.coords(it, cx - rad, cy - rad, cx + rad, cy + rad)
                    cv.itemconfig(it, outline=lerp_color(col, '#14171F', t),
                                  width=max(1, int(3 * (1 - t)) + 1))
                except tk.TclError:
                    pass
            for (it, dx, dy, col) in sparks:
                try:
                    cv.move(it, dx, dy)
                    cv.itemconfig(it, fill=lerp_color(col, '#14171F', t))
                except tk.TclError:
                    pass
            if st['i'] >= FR:
                for (it, _cx, _cy, _col) in rings:
                    cv.delete(it)
                for (it, _dx, _dy, _col) in sparks:
                    cv.delete(it)
                self._fall()
            else:
                self.root.after(FRAME_MS, step)

        step()

    def _float_pop(self, item, rise=26, ms=700):
        cv = self.canvas
        st = {'i': 0}
        FR = 10

        def step():
            if not self._alive():
                return
            st['i'] += 1
            t = st['i'] / float(FR)
            try:
                cv.move(item, 0, -rise / float(FR))
                cv.itemconfig(item, fill=lerp_color('#FFFFFF', '#3A4152', t))
            except tk.TclError:
                return
            if st['i'] >= FR:
                cv.delete(item)
            else:
                self.root.after(int(ms / FR), step)

        self.root.after(int(ms / FR), step)

    def _fall(self):
        moves, spawns = self.core.collapse_and_refill()
        plan = []
        new_sprites = [[None] * COLS for _ in range(ROWS)]
        maxd = 1
        for (c, r_from, r_to) in moves:
            ids = self.sprites[r_from][c]
            self.sprites[r_from][c] = None
            new_sprites[r_to][c] = ids
            x, y0 = self._cell_xy(r_from, c)
            _x1, y1 = self._cell_xy(r_to, c)
            plan.append((ids, x, y0, x, y1))
            maxd = max(maxd, r_to - r_from)
        for (c, r_to, kind, slot) in spawns:
            x, y_target = self._cell_xy(r_to, c)
            y_start = BOARD_B + (-slot) * CELL
            ids = draw_gem(self.canvas, x, y_start, CELL, kind)
            new_sprites[r_to][c] = ids
            plan.append((ids, x, y_start, x, y_target))
            maxd = max(maxd, r_to + slot)
        for r in range(ROWS):
            for c in range(COLS):
                if new_sprites[r][c] is None and self.core.grid[r][c]:
                    new_sprites[r][c] = self.sprites[r][c]
        self.sprites = new_sprites
        self._animate_moves(plan, 110 + 42 * maxd, self._resolve, ease='fall')

    def _after_cascade(self):
        self.wave = 0
        self._refresh_stats()
        self._maybe_save_record()
        if not self.core.find_valid_moves():
            self._set_status('Ходов больше нет — перемешиваю самоцветы!')
            self.root.after(350, self._do_shuffle)
            return
        self.busy = False

    def _do_shuffle(self):
        if not self._alive():
            return
        self.core.shuffle_board()
        self._make_all_sprites()
        self._set_status('Поле перемешано! Держи комбо!')
        self.busy = False

    # ---------------- статистика ----------------
    def _refresh_stats(self):
        self.var_score.set(str(self.core.score))
        self.var_record.set(str(max(self.record, self.core.score)))
        lvl = self.core.score // 1500 + 1
        if lvl != self.level_shown:
            if lvl > self.level_shown and self._alive():
                big = self.canvas.create_text(CV_W / 2, CV_H / 2,
                                              text='УРОВЕНЬ %d!' % lvl,
                                              font=FONT_BIG, fill=ACCENT)
                self._float_pop(big, rise=30, ms=1100)
            self.level_shown = lvl
        self.var_level.set(str(lvl))

    def _set_status(self, text):
        self.var_status.set(text)

    # ---------------- новая игра ----------------
    def _new_game(self):
        if self.busy:
            self._set_status('Подожди — камни ещё падают!')
            return
        self._hide_pause()
        self.paused = False
        self._deselect()
        self._cancel_hint()
        self.core.reset()
        self.wave = 0
        self.level_shown = 1
        self._draw_static()
        self._make_all_sprites()
        self._refresh_stats()
        self._set_status('Собирай 3+ в ряд. Каскады дают ×2, ×3, ×4!')


def main():
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    if tk is None:
        raise SystemExit('Нужен tkinter — он входит в стандартный Python')
    root = tk.Tk()
    Match3App(root)
    autoc = os.environ.get('TRI_AUTOCLOSE')
    if autoc:
        root.after(int(float(autoc) * 1000), root.destroy)
    root.mainloop()


if __name__ == '__main__':
    main()
