#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
============================================================
  ТЕТРИС — цветной, качественный (один файл, без зависимостей)
============================================================
Запуск:   py tetris.py   (или двойной клик, если стоит Python)

Управление:
  Стрелки влево/вправо .. движение
  Стрелка вниз .......... мягкое падение (быстрее)
  Стрелка вверх или X ... поворот по часовой стрелке
  Z ..................... поворот против часовой
  ПРОБЕЛ ................ мгновенный сброс
  C ..................... отложить фигуру (hold)
  P или ESC ............. пауза
  R или ENTER ........... начать заново

Сборка .exe БЕЗ прав админа:
  py -m pip install --user pyinstaller
  py -m PyInstaller --onefile --noconsole tetris.py
  готовый файл появится в папке dist
"""

import random
import time

try:
    import tkinter as tk
except ImportError:
    tk = None

# ------------------------------------------------------------
# ПОЛЕ
# ------------------------------------------------------------
COLS, ROWS = 10, 20
CELL = 32

# ------------------------------------------------------------
# ФИГУРЫ И ЦВЕТА (классическая яркая палитра, НЕ геймбой)
# ------------------------------------------------------------
BASE = {
    'I': [[0, 0, 0, 0],
          [1, 1, 1, 1],
          [0, 0, 0, 0],
          [0, 0, 0, 0]],
    'O': [[1, 1],
          [1, 1]],
    'T': [[0, 1, 0],
          [1, 1, 1],
          [0, 0, 0]],
    'S': [[0, 1, 1],
          [1, 1, 0],
          [0, 0, 0]],
    'Z': [[1, 1, 0],
          [0, 1, 1],
          [0, 0, 0]],
    'J': [[1, 0, 0],
          [1, 1, 1],
          [0, 0, 0]],
    'L': [[0, 0, 1],
          [1, 1, 1],
          [0, 0, 0]],
}

COLORS = {
    'I': '#00d8f0',   # голубой
    'O': '#ffd400',   # жёлтый
    'T': '#b44cf0',   # фиолетовый
    'S': '#28e04c',   # зелёный
    'Z': '#f02828',   # красный
    'J': '#2a6cf0',   # синий
    'L': '#ff9420',   # оранжевый
}


def rotate_cw(m):
    """Поворот квадратной матрицы на 90 градусов по часовой стрелке."""
    n = len(m)
    return [[m[n - 1 - c][r] for c in range(n)] for r in range(n)]


# 4 состояния поворота каждой фигуры (индекс = угол 0..3)
ROT = {}
for _name, _m in BASE.items():
    _states = [_m]
    for _ in range(3):
        _states.append(rotate_cw(_states[-1]))
    ROT[_name] = _states

# ------------------------------------------------------------
# SRS-ТАБЛИЦЫ СДВИГОВ ПРИ ПОВОРОТЕ (wall kicks) в экранных
# координатах: dx — вправо, dy — ВНИЗ. В стандартных таблицах
# ось Y идёт вверх, поэтому знаки dy инвертированы.
# Именно эти таблицы чинят кривые повороты у стен и у пола.
# ------------------------------------------------------------
KICKS_JLSTZ = {
    (0, 1): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
    (1, 0): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
    (1, 2): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
    (2, 1): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
    (2, 3): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
    (3, 2): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
    (3, 0): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
    (0, 3): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
}
KICKS_I = {
    (0, 1): [(0, 0), (-2, 0), (1, 0), (-2, 1), (1, -2)],
    (1, 0): [(0, 0), (2, 0), (-1, 0), (2, -1), (-1, 2)],
    (1, 2): [(0, 0), (-1, 0), (2, 0), (-1, -2), (2, 1)],
    (2, 1): [(0, 0), (1, 0), (-2, 0), (1, 2), (-2, -1)],
    (2, 3): [(0, 0), (2, 0), (-1, 0), (2, -1), (-1, 2)],
    (3, 2): [(0, 0), (-2, 0), (1, 0), (-2, 1), (1, -2)],
    (3, 0): [(0, 0), (1, 0), (-2, 0), (1, 2), (-2, -1)],
    (0, 3): [(0, 0), (-1, 0), (2, 0), (-1, -2), (2, 1)],
}


# ------------------------------------------------------------
# ИГРОВАЯ ЛОГИКА (без интерфейса — легко тестировать)
# ------------------------------------------------------------
class GameCore:
    """Вся логика тетриса. Состояния: playing / clearing / paused / over."""

    PLAYING, CLEARING, PAUSED, OVER = 'playing', 'clearing', 'paused', 'over'
    CLEAR_TIME = 0.30          # длительность анимации уборки линии, сек

    def __init__(self, clock=time.time):
        self.clock = clock
        self.reset()

    # ---------------- служебное ----------------
    def reset(self):
        self.field = [[None] * COLS for _ in range(ROWS)]
        self.bag = []            # остаток текущего "мешка"
        self.queue = []          # очередь следующих фигур
        self._fill_queue()
        self.hold = None         # отложенная фигура
        self.can_hold = True
        self.score = 0
        self.lines = 0
        self.level = 1
        self.combo = -1
        self.state = self.PLAYING
        self.clear_rows = []
        self.clear_start = 0.0
        self.last_fall = self.clock()
        self.soft = False
        self.flash = None        # (текст, время) — всплывашка на поле
        self.current = None
        self._spawn()

    def _fill_queue(self):
        """7-bag: в каждом мешке все 7 фигур ровно по одному разу.
        Засух типа "10 фигур без I" больше не бывает."""
        while len(self.queue) < 5:
            if not self.bag:
                self.bag = list('IOTSZJL')
                random.shuffle(self.bag)
            self.queue.append(self.bag.pop())

    def _new_piece(self, name):
        m = BASE[name]
        return {'name': name, 'rot': 0, 'row': 0,
                'col': (COLS - len(m)) // 2}

    def _spawn(self):
        self._fill_queue()
        name = self.queue.pop(0)
        self.current = self._new_piece(name)
        self.can_hold = True
        self.last_fall = self.clock()
        if self._collides(self._matrix(), self.current['row'], self.current['col']):
            self.state = self.OVER      # стакан забит до верха

    def _matrix(self):
        return ROT[self.current['name']][self.current['rot']]

    def _collides(self, matrix, row, col):
        """Стенки слева/справа, пол и уже уложенные блоки.
        Выше верха поля (row < 0) стены нет — там фигуре можно висеть."""
        for r in range(len(matrix)):
            for c in range(len(matrix)):
                if matrix[r][c]:
                    rr, cc = row + r, col + c
                    if cc < 0 or cc >= COLS or rr >= ROWS:
                        return True
                    if rr >= 0 and self.field[rr][cc] is not None:
                        return True
        return False

    # ---------------- действия игрока ----------------
    def try_move(self, dx):
        if self.state != self.PLAYING:
            return False
        p = self.current
        if not self._collides(self._matrix(), p['row'], p['col'] + dx):
            p['col'] += dx
            return True
        return False

    def try_rotate(self, d):
        """Поворот по часовой (d=1) или против (d=-1) с SRS-отскоками."""
        if self.state != self.PLAYING:
            return False
        p = self.current
        old = p['rot']
        new = (old + d) % 4
        matrix = ROT[p['name']][new]
        table = KICKS_I if p['name'] == 'I' else KICKS_JLSTZ
        for dx, dy in table[(old, new)]:
            if not self._collides(matrix, p['row'] + dy, p['col'] + dx):
                p['rot'] = new
                p['row'] += dy
                p['col'] += dx
                return True
        return False

    def hold_swap(self):
        if self.state != self.PLAYING or not self.can_hold:
            return
        cur = self.current['name']
        if self.hold is None:
            self.hold = cur
            self._spawn()            # _spawn вернёт can_hold=True
        else:
            name, self.hold = self.hold, cur
            self.current = self._new_piece(name)
            if self._collides(self._matrix(),
                              self.current['row'], self.current['col']):
                self.state = self.OVER
        self.can_hold = False

    def hard_drop(self):
        if self.state != self.PLAYING:
            return
        p = self.current
        d = 0
        while not self._collides(self._matrix(), p['row'] + 1, p['col']):
            p['row'] += 1
            d += 1
        self.score += d * 2
        self._lock()

    def set_soft(self, on):
        self.soft = on
        if on:
            self.last_fall = self.clock() - self.fall_interval()

    def toggle_pause(self):
        if self.state == self.PLAYING:
            self.state = self.PAUSED
        elif self.state == self.PAUSED:
            self.state = self.PLAYING
            self.last_fall = self.clock()

    # ---------------- движение времени ----------------
    def fall_interval(self):
        base = max(0.06, 0.8 - (self.level - 1) * 0.07)
        if self.soft:
            return min(base, 0.04)
        return base

    def update(self):
        now = self.clock()
        if self.state == self.CLEARING:
            if now - self.clear_start >= self.CLEAR_TIME:
                self._finish_clear()
            return
        if self.state != self.PLAYING:
            return
        if now - self.last_fall >= self.fall_interval():
            self.last_fall = now
            self._gravity()

    def _gravity(self):
        p = self.current
        if not self._collides(self._matrix(), p['row'] + 1, p['col']):
            p['row'] += 1
            if self.soft:
                self.score += 1
        else:
            self._lock()

    # ---------------- укладка и линии ----------------
    def _lock(self):
        p = self.current
        m = self._matrix()
        top_out = False
        for r in range(len(m)):
            for c in range(len(m)):
                if m[r][c]:
                    rr, cc = p['row'] + r, p['col'] + c
                    if rr < 0:
                        top_out = True       # фигура застыла над стаканом
                    else:
                        self.field[rr][cc] = p['name']
        if top_out:
            self.state = self.OVER
            return
        full = [r for r in range(ROWS)
                if all(cell is not None for cell in self.field[r])]
        if full:
            self.state = self.CLEARING
            self.clear_rows = full
            self.clear_start = self.clock()
            self._score_lines(len(full))
        else:
            self.combo = -1
            self._spawn()

    def _score_lines(self, n):
        pts = {1: 100, 2: 300, 3: 500, 4: 800}[n] * self.level
        self.combo += 1
        if self.combo >= 1:
            pts += 50 * self.combo * self.level
        self.score += pts
        self.lines += n
        self.level = 1 + self.lines // 10
        text = None
        if n == 4:
            text = 'ТЕТРИС!'
        if self.combo >= 1:
            text = ('КОМБО x%d' % (self.combo + 1)) if text is None \
                else text + ' + КОМБО!'
        if text:
            self.flash = (text, self.clock())

    def _finish_clear(self):
        """Убираем собранные линии и ЗАПУСКАЕМ СЛЕДУЮЩУЮ ФИГУРУ.
        Именно тут старая версия зависала — теперь спавн идёт всегда."""
        for r in sorted(self.clear_rows):
            del self.field[r]
            self.field.insert(0, [None] * COLS)
        self.clear_rows = []
        self.state = self.PLAYING
        self._spawn()

    def ghost_row(self):
        p = self.current
        row = p['row']
        m = self._matrix()
        while not self._collides(m, row + 1, p['col']):
            row += 1
        return row


# ------------------------------------------------------------
# РИСОВАНИЕ БЛОКОВ
# ------------------------------------------------------------
def _mix(c1, c2, k):
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return '#%02x%02x%02x' % (round(r1 + (r2 - r1) * k),
                              round(g1 + (g2 - g1) * k),
                              round(b1 + (b2 - b1) * k))


def lighten(c):
    return _mix(c, '#ffffff', 0.45)


def darken(c):
    return _mix(c, '#000000', 0.45)


def draw_block(cv, x, y, size, color):
    """Объёмный блок: светлая грань сверху-слева, тёмная снизу-справа."""
    d = max(2, size // 8)
    cv.create_rectangle(x, y, x + size, y + size,
                        fill=darken(color), outline=darken(color))
    cv.create_polygon(x, y, x + size, y, x + size - d, y + d,
                      x + d, y + d, x + d, y + size - d, x, y + size,
                      fill=lighten(color), outline=lighten(color))
    cv.create_polygon(x + size, y, x + size, y + size, x, y + size,
                      x + d, y + size - d, x + size - d, y + size - d,
                      x + size - d, y + d,
                      fill=darken(color), outline=darken(color))
    cv.create_rectangle(x + d, y + d, x + size - d, y + size - d,
                        fill=color, outline=color)


def draw_ghost(cv, x, y, size, color):
    cv.create_rectangle(x + 2, y + 2, x + size - 2, y + size - 2,
                        outline=color, width=2, dash=(5, 3))


MINI = 18


def draw_mini(cv, name, cx, cy, cell=MINI, mono=None):
    """Мини-фигура для панели (центр в точке cx, cy)."""
    m = BASE[name]
    cells = [(r, c) for r in range(len(m)) for c in range(len(m)) if m[r][c]]
    rs = [r for r, _ in cells]
    cs = [c for _, c in cells]
    w = (max(cs) - min(cs) + 1) * cell
    h = (max(rs) - min(rs) + 1) * cell
    x0 = cx - w / 2 - min(cs) * cell
    y0 = cy - h / 2 - min(rs) * cell
    color = mono or COLORS[name]
    for r, c in cells:
        draw_block(cv, x0 + c * cell, y0 + r * cell, cell, color)


# ------------------------------------------------------------
# ИНТЕРФЕЙС
# ------------------------------------------------------------
class TetrisApp:
    DAS_DELAY = 0.15          # задержка автоповтора влево/вправо
    DAS_REPEAT = 0.045        # скорость автоповтора

    BG = '#0a0a16'
    PANEL = '#12122a'
    FIELD_BG = '#0c0c1d'
    TXT = '#e8e8f4'
    TXT_DIM = '#9aa0c0'

    # русская раскладка: физические клавиши Z X C P R
    RU_KEYS = {'cyrillic_es': 'c', 'с': 'c',
               'cyrillic_che': 'x', 'ч': 'x',
               'cyrillic_ya': 'z', 'я': 'z',
               'cyrillic_ze': 'p', 'з': 'p',
               'cyrillic_ka': 'r', 'к': 'r'}

    def __init__(self, root):
        self.root = root
        self.core = GameCore()
        self.held = set()
        self.das_dir = 0
        self.das_next = 0.0
        self._side_cache = None
        self._prev_cache = None
        self._closed = False

        root.title('ТЕТРИС')
        root.configure(bg=self.BG)
        root.resizable(False, False)

        self.cv = tk.Canvas(root, width=COLS * CELL, height=ROWS * CELL,
                            bg=self.FIELD_BG, highlightthickness=2,
                            highlightbackground='#3a4070')
        self.cv.pack(side='left', padx=12, pady=12)

        panel = tk.Frame(root, bg=self.PANEL)
        panel.pack(side='left', fill='y', padx=(0, 12), pady=12)

        tk.Label(panel, text='ТЕТРИС', font=('Arial', 24, 'bold'),
                 fg='#ffd400', bg=self.PANEL).pack(pady=(4, 10))

        tk.Label(panel, text='ЗАПАС (C)', font=('Arial', 12, 'bold'),
                 fg=self.TXT_DIM, bg=self.PANEL).pack(anchor='w')
        self.hold_cv = tk.Canvas(panel, width=110, height=58,
                                 bg='#0c0c1d', highlightthickness=0)
        self.hold_cv.pack(pady=(2, 8))

        tk.Label(panel, text='ДАЛЬШЕ', font=('Arial', 12, 'bold'),
                 fg=self.TXT_DIM, bg=self.PANEL).pack(anchor='w')
        self.next_cv = tk.Canvas(panel, width=110, height=3 * 62 + 4,
                                 bg='#0c0c1d', highlightthickness=0)
        self.next_cv.pack(pady=(2, 8))

        self.lbl_score = self._stat(panel, 'ОЧКИ')
        self.lbl_lines = self._stat(panel, 'ЛИНИИ')
        self.lbl_level = self._stat(panel, 'УРОВЕНЬ')

        tk.Label(panel, text=('←  →   движение\n'
                              '↓      мягкое падение\n'
                              '↑ / X  поворот\n'
                              'Z      поворот назад\n'
                              'ПРОБЕЛ сброс\n'
                              'C      отложить\n'
                              'P      пауза\n'
                              'R      заново'),
                 font=('Arial', 11, 'bold'), fg=self.TXT_DIM,
                 bg=self.PANEL, justify='left').pack(anchor='w', pady=(12, 0))

        self._bind_keys()
        root.protocol('WM_DELETE_WINDOW', self._on_close)
        self._loop()

    def _stat(self, panel, title):
        tk.Label(panel, text=title, font=('Arial', 12, 'bold'),
                 fg=self.TXT_DIM, bg=self.PANEL).pack(anchor='w', pady=(6, 0))
        lbl = tk.Label(panel, text='0', font=('Arial', 20, 'bold'),
                       fg=self.TXT, bg=self.PANEL)
        lbl.pack(anchor='w')
        return lbl

    # ---------------- клавиатура ----------------
    def _norm(self, keysym):
        k = keysym.lower()
        return self.RU_KEYS.get(k, k)

    def _bind_keys(self):
        self.root.bind('<KeyPress>', self._on_press)
        self.root.bind('<KeyRelease>', self._on_release)
        self.root.bind('<FocusOut>', lambda e: self._clear_keys())

    def _clear_keys(self):
        self.held.clear()
        self.das_dir = 0
        self.core.soft = False

    def _on_press(self, e):
        k = self._norm(e.keysym)
        if k in self.held:
            return
        self.held.add(k)
        c = self.core
        if c.state == c.OVER:
            if k in ('r', 'return'):
                self._restart()
            return
        if k == 'left':
            c.try_move(-1)
            self.das_dir = -1
            self.das_next = time.time() + self.DAS_DELAY
        elif k == 'right':
            c.try_move(1)
            self.das_dir = 1
            self.das_next = time.time() + self.DAS_DELAY
        elif k == 'down':
            c.set_soft(True)
        elif k in ('up', 'x'):
            c.try_rotate(1)
        elif k == 'z':
            c.try_rotate(-1)
        elif k == 'space':
            c.hard_drop()
        elif k == 'c':
            c.hold_swap()
        elif k in ('p', 'escape'):
            c.toggle_pause()
        elif k in ('r', 'return'):
            self._restart()

    def _on_release(self, e):
        k = self._norm(e.keysym)
        self.held.discard(k)
        if k == 'left' and self.das_dir == -1:
            self.das_dir = 0
        elif k == 'right' and self.das_dir == 1:
            self.das_dir = 0
        elif k == 'down':
            self.core.set_soft(False)

    def _restart(self):
        self.core.reset()
        self.das_dir = 0
        self._side_cache = None
        self._prev_cache = None

    def _on_close(self):
        self._closed = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ---------------- главный цикл ----------------
    def _loop(self):
        if self._closed:
            return
        try:
            now = time.time()
            c = self.core
            if c.state == c.PLAYING and self.das_dir:
                if now >= self.das_next:
                    c.try_move(self.das_dir)
                    self.das_next = now + self.DAS_REPEAT
            c.update()
            self._draw()
        except Exception:
            import traceback
            traceback.print_exc()
        try:
            self.root.after(15, self._loop)
        except tk.TclError:
            pass

    # ---------------- отрисовка ----------------
    def _draw(self):
        self._draw_field()
        self._draw_previews()
        self._draw_side()

    def _draw_field(self):
        cv = self.cv
        c = self.core
        now = time.time()
        cv.delete('all')

        # лёгкая шахматка на фоне
        for r in range(ROWS):
            for col in range(COLS):
                if (r + col) % 2 == 0:
                    cv.create_rectangle(col * CELL, r * CELL,
                                        (col + 1) * CELL, (r + 1) * CELL,
                                        fill='#0e0e22', outline='')

        blink = 0
        if c.state == c.CLEARING:
            blink = int((now - c.clear_start) / 0.075) % 2

        # уложенные блоки
        for r in range(ROWS):
            for col in range(COLS):
                name = c.field[r][col]
                if name:
                    if c.state == c.CLEARING and r in c.clear_rows and blink:
                        draw_block(cv, col * CELL, r * CELL, CELL, '#ffffff')
                    else:
                        draw_block(cv, col * CELL, r * CELL, CELL,
                                   COLORS[name])

        # призрак и текущая фигура
        if c.state == c.PLAYING and c.current:
            p = c.current
            m = c._matrix()
            grow = c.ghost_row()
            for r in range(len(m)):
                for cc in range(len(m)):
                    if m[r][cc] and grow + r >= 0:
                        draw_ghost(cv, (p['col'] + cc) * CELL,
                                   (grow + r) * CELL, CELL, COLORS[p['name']])
            for r in range(len(m)):
                for cc in range(len(m)):
                    if m[r][cc] and p['row'] + r >= 0:
                        draw_block(cv, (p['col'] + cc) * CELL,
                                   (p['row'] + r) * CELL, CELL,
                                   COLORS[p['name']])

        # всплывашка ТЕТРИС/КОМБО
        if c.flash:
            text, t0 = c.flash
            if now - t0 < 1.0:
                cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 - 60,
                               text=text, font=('Arial', 24, 'bold'),
                               fill='#ffd400')
            else:
                c.flash = None

        # оверлеи
        if c.state == c.PAUSED:
            cv.create_rectangle(0, 0, COLS * CELL, ROWS * CELL, fill='#0a0a16')
            cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 - 30,
                           text='ПАУЗА', font=('Arial', 30, 'bold'),
                           fill='#ffffff')
            cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 + 20,
                           text='P — продолжить', font=('Arial', 14, 'bold'),
                           fill=self.TXT_DIM)
        elif c.state == c.OVER:
            cv.create_rectangle(0, 0, COLS * CELL, ROWS * CELL,
                                fill='#0a0a16')
            cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 - 44,
                           text='ИГРА КОНЧЕНА', font=('Arial', 28, 'bold'),
                           fill='#ff4444')
            cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 + 6,
                           text='Очки: %d' % c.score,
                           font=('Arial', 18, 'bold'), fill='#ffffff')
            cv.create_text(COLS * CELL / 2, ROWS * CELL / 2 + 44,
                           text='R — играть заново',
                           font=('Arial', 14, 'bold'), fill=self.TXT_DIM)

    def _draw_previews(self):
        c = self.core
        sig = (tuple(c.queue[:3]), c.hold, c.can_hold)
        if sig == self._prev_cache:
            return
        self._prev_cache = sig
        self.next_cv.delete('all')
        for i, name in enumerate(c.queue[:3]):
            draw_mini(self.next_cv, name, 55, 31 + 62 * i)
        self.hold_cv.delete('all')
        if c.hold:
            draw_mini(self.hold_cv, c.hold, 55, 29,
                      mono=None if c.can_hold else '#4a4a66')
        else:
            self.hold_cv.create_text(55, 29, text='—', font=('Arial', 14),
                                     fill='#3a3a5a')

    def _draw_side(self):
        c = self.core
        sig = (c.score, c.lines, c.level)
        if sig == self._side_cache:
            return
        self._side_cache = sig
        self.lbl_score.config(text=str(c.score))
        self.lbl_lines.config(text=str(c.lines))
        self.lbl_level.config(text=str(c.level))


# ------------------------------------------------------------
def main():
    if tk is None:
        print('Не найден tkinter. Поставь Python с официального сайта python.org')
        return
    root = tk.Tk()
    TetrisApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
