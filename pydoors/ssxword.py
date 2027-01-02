# ssxword.py - SS Crosswords, a daily crossword door for Shadowscope BBS (12-2026)
#
# Runs through the pydoors launcher (Python 3, standard library only):
#   D3  python c:\bbs\doors\pydoors\run.py ssxword %0 default %# %U
# or, on boards that are not Mystic, through a drop file:
#   python c:\bbs\doors\pydoors\xwdoor.py <path to DOOR32.SYS>
# Puzzles, settings and saves live in the ssxword folder beside pydoors (see
# xwlib.py); fetch.py downloads the new puzzle every night.
from mystic_bbs import *
import math, os, re, sys, time, datetime, textwrap, threading
import ssdoor

XWDIR = os.path.join(ssdoor.script_dir, '..', 'ssxword')      # the ssxword folder beside pydoors
sys.path.insert(0, XWDIR)
import xwlib

USER = param_str(1) or 'local'
HANDLE = param_str(2) or 'Caller'
if param_str(3) != 'exact':          # Mystic's %U has _ for spaces; xwdoor.py passes the real name
    HANDLE = HANDLE.replace('_', ' ')
NAME = 'SS Crosswords'
VERSION = '1.2.0'

# ---------------------------------------------------------------- drawing --
# Colours.  Every caller picks a set once (Colors on the menu changes it):
#   A  16 colours: the colour codes every ANSI terminal knows
#   B  256 colours (ESC[38;5;n)     C  true colour (ESC[38;2;r;g;b)
# In B and C the same 16 colour numbers are drawn in the shades below, and the
# crossword is drawn as paper (see PAPER).  Each shade is its true colour and
# the number nearest to it in the 256 colour table.
MODE = 'A'
MODES = {'A': '16 colors', 'B': '256 colors', 'C': 'True color'}

SHADES = [((0, 0, 0), 16), ((48, 92, 190), 25), ((38, 150, 92), 29), ((46, 156, 178), 37),
          ((196, 64, 64), 167), ((92, 58, 168), 61), ((204, 136, 58), 173), ((196, 200, 212), 251),
          ((122, 128, 148), 103), ((104, 158, 255), 75), ((92, 222, 140), 78), ((112, 220, 236), 80),
          ((255, 116, 110), 209), ((214, 146, 255), 177), ((255, 212, 92), 221), ((255, 255, 255), 231)]


def sgr(fg, bg):
    """The escape code for two shades, in the caller's colours (B or C)."""
    if MODE == 'C':
        return '\x1b[0;38;2;%d;%d;%d;48;2;%d;%d;%dm' % (fg[0] + bg[0])
    return '\x1b[0;38;5;%d;48;5;%dm' % (fg[1], bg[1])


def C(fg, bg=0):
    if MODE != 'A':
        return sgr(SHADES[fg], SHADES[bg])
    return '|%02d|%02d' % (fg, 16 + bg)


# The crossword in B and C: two tones of paper in a checkerboard, so that
# every square can be seen without lines, and solid black squares.
PAPER = (((252, 248, 236), 231), ((228, 222, 204), 254))
WORD = (((178, 216, 250), 153), ((150, 196, 240), 117))         # the word being typed
RINGED = (((222, 202, 244), 183), ((206, 182, 234), 182))       # circled in the paper
RINGWORD = (((176, 180, 248), 147), ((156, 160, 238), 141))     # circled, in the word being typed
BAD = (((255, 190, 180), 224), ((246, 172, 162), 217))          # wrong after a check
HERE = ((255, 200, 50), 220)                                    # the cursor
BLACK = ((34, 36, 52), 235)
FRAME = ((120, 132, 176), 103)
INK, NUMBER = ((18, 20, 36), 233), ((128, 118, 100), 243)
RED_INK, GREEN_INK = ((186, 16, 24), 124), ((0, 116, 56), 22)


def color_file():
    return os.path.join(XWDIR, 'colors', re.sub(r'[^0-9A-Za-z_]', '_', str(USER)) + '.txt')


def load_mode():
    """The caller's colours, or None when they have not picked yet."""
    try:
        with open(color_file()) as f:
            m = f.read(1)
        return m if m in MODES else None
    except OSError:
        return None


def save_mode(m):
    os.makedirs(os.path.dirname(color_file()), exist_ok=True)
    with open(color_file(), 'w') as f:
        f.write(m)


def at(x, y, s):
    gotoxy(x, y)
    write(s)


def box(x1, y1, x2, y2, fg=9, bg=0, title='', tfg=15, fill=True):
    w = x2 - x1 - 1
    at(x1, y1, C(fg, bg) + '\u250c' + '\u2500' * w + '\u2510')
    for y in range(y1 + 1, y2):
        at(x1, y, C(fg, bg) + '\u2502' + (' ' * w if fill else '|[X%02d' % x2) + C(fg, bg) + '\u2502')
    at(x1, y2, C(fg, bg) + '\u2514' + '\u2500' * w + '\u2518')
    if title:
        at(x1 + 2, y1, C(fg, bg) + '\u2524' + C(tfg, bg) + ' ' + title + ' ' + C(fg, bg) + '\u251c')


def clear():
    write('|16|07|CL')


DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
MONS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def nice_date(iso, long=False):
    d = datetime.date.fromisoformat(iso)
    if long:
        return '%s, %s %d, %d' % (['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][d.weekday()],
                                  ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
                                   'October', 'November', 'December'][d.month - 1], d.day, d.year)
    return '%s %s %2d %d' % (DAYS[d.weekday()], MONS[d.month - 1], d.day, d.year)


def hms(s):
    s = int(s)
    return ('%d:%02d:%02d' % (s // 3600, s // 60 % 60, s % 60)) if s >= 3600 else ('%d:%02d' % (s // 60, s % 60))


# Title: CROSSWORDS across, SHADOWSCOPE down, crossing at the W - drawn as crossword tiles
# grid colours: empty squares black with a gray divider, blocks gray
CELL_BG, CELL_BAR = 0, 8
BLOCK_FG, BLOCK_CH = 7, '\u2592'

TILE_BG = [1, 5, 3, 2, 6, 4]           # blue magenta cyan green brown red


def title_tiles(x0, y0, animate=True):
    across, down, cross = 'CROSSWORDS', 'SHADOWSCOPE', 5
    cx = x0 + cross * 4
    ay = y0 + cross
    cells = []
    for k, ch in enumerate(down):
        cells.append((cx, y0 + k, ch, TILE_BG[k % 6]))
    for k, ch in enumerate(across):
        if k != cross:
            cells.append((x0 + k * 4, ay, ch, TILE_BG[(k + 3) % 6]))
    order = sorted(cells, key=lambda c: (abs(c[1] - ay) + abs(c[0] - cx) // 4))
    for n, (x, y, ch, bg) in enumerate(order):
        if MODE == 'A':
            at(x, y, C(15, bg) + ' ' + ch + ' ' + C(8, 0) + '\u258c')
        else:
            paper = HERE if (x, y) == (cx, ay) else (WORD if x == cx else PAPER)[((x - x0) // 4 + y - y0) % 2]
            at(x, y, sgr(INK, paper) + ' ' + ch + '  ')
        if animate and n % 3 == 2:
            delay(25)
    # small "SS" badge on the first tile row
    at(cx + 6, y0, C(8) + '\u2500\u2500 ' + C(7) + 'a fresh puzzle')
    at(cx + 9, y0 + 1, C(7) + 'every day')


# ------------------------------------------------------------------ menus --
def lightbar(x, y, items, cur, width, hot):
    """Draw items; returns nothing."""
    for k, it in enumerate(items):
        if k == cur:
            at(x, y + k * 2, C(15, 5) + ' \xaf ' + it.ljust(width - 3) + C(7, 0))
        else:
            at(x, y + k * 2, C(13, 0) + '   ' + C(11, 0) + it.ljust(width - 3) + C(7, 0))


def ask_yn(x, y, prompt):
    at(x, y, prompt + C(8) + ' [' + C(15) + 'Y' + C(8) + '/' + C(15) + 'N' + C(8) + '] ' + C(15))
    while not ssdoor.shutdown():
        ch, ext = getkey()
        if ext:
            continue
        c = ch.upper()
        if c in ('Y', '\r'):
            write('Yes')
            return True
        if c in ('N', '\x1b', '/'):
            write('No')
            return False
    return False


def status_of(saves, date, p=None):
    s = saves.get(date)
    if not s:
        return 'new', ''
    if s.get('done'):
        return 'done', hms(s.get('secs', 0))
    f = s.get('fill', '')
    tot = sum(1 for c in f if c != '.')
    got = sum(1 for c in f if c not in '. ')
    return 'part', '%d%%' % (100 * got // max(1, tot))


def main_menu_screen(saves, today, cur, animate):
    clear()
    # border
    box(1, 1, 80, 24, fg=1, title='', fill=False)
    at(3, 1, C(9) + '\u2524 ' + C(13) + 'S' + C(11) + 'S ' + C(15) + NAME[3:] + C(9) + ' \u251c' + C(8) + ' v' + VERSION)
    at(58, 1, C(9) + '\u2524 ' + C(7) + 'Shadowscope BBS' + C(9) + ' \u251c')
    title_tiles(6, 4, animate)
    # today's line
    y = 17
    if today:
        try:
            p = xwlib.load_puzzle(today)
            st, extra = status_of(saves, today)
            at(4, y, C(8) + 'Today  ' + C(14) + nice_date(today, True))
            at(4, y + 1, C(8) + 'Puzzle ' + C(15) + p['title'][:36] + C(8) + ' (%dx%d)' % (p['w'], p['h']))
            at(4, y + 2, C(8) + 'By     ' + C(11) + p['author'][:44])
            at(4, y + 3, C(8) + 'From   ' + C(3) + p['source'][:44])
            msg = {'new': C(10) + 'Fresh and waiting for you!', 'part': C(14) + 'You are ' + extra + ' of the way there.',
                   'done': C(10) + 'Solved in ' + extra + '.  Nicely done.'}[st]
            at(4, y + 5, msg)
        except Exception:
            at(4, y, C(12) + "Today's puzzle isn't here yet - try the archive.")
    else:
        at(4, y, C(12) + 'No puzzles have been downloaded yet.')
    # menu panel
    box(52, 3, 78, 17, fg=13, title='Menu', tfg=15)
    items = ["Today's Puzzle", 'Puzzle Archive', 'Scoreboard', 'About SS Crosswords', 'Colors: ' + MODES[MODE], 'Quit']
    lightbar(54, 4, items, cur, 23, '')
    at(54, 16, C(8) + 'Enter ' + C(7) + 'go ' + C(15) + '?' + C(7) + ' about ' + C(15) + '/' + C(7) + ' quit')
    at(3, 24, C(1) + '\u2524 ' + C(8) + 'Hi, ' + C(7) + HANDLE + C(1) + ' \u251c')
    gotoxy(80, 25)
    return items


# ---------------------------------------------------------------- the game --
class Game:
    def __init__(self, p, save, saver=None):
        self.saver = saver
        self.p = p
        self.w, self.h = p['w'], p['h']
        self.sol = p['grid']
        self.fill = list(save.get('fill') or ''.join('.' if c == '.' else ' ' for c in self.sol))
        if len(self.fill) != self.w * self.h:
            self.fill = list(''.join('.' if c == '.' else ' ' for c in self.sol))
        self.save = save
        self.secs = save.get('secs', 0)
        self.wrong = set()
        self.revealed = set(save.get('revealed', []))
        self.circles = set(p.get('circles', []))
        self.words = {'A': p['across'], 'D': p['down']}
        self.cellword = {'A': {}, 'D': {}}
        for d in 'AD':
            step = 1 if d == 'A' else self.w
            for k, wd in enumerate(self.words[d]):
                for j in range(wd['len']):
                    self.cellword[d][wd['i'] + j * step] = k
        self.dir = 'A'
        self.pos = self.words['A'][0]['i'] if self.words['A'] else 0
        # resume where the first empty cell is
        for i, c in enumerate(self.fill):
            if c == ' ':
                self.pos = i
                break
        if self.pos not in self.cellword['A']:
            self.dir = 'D'
        # layout
        # B and C have room for the clue numbers when the puzzle is a daily one
        self.paper = MODE != 'A'
        self.cw = 3 if self.paper and self.w <= 15 else 2
        self.nums = {wd['i']: wd['n'] for d in 'AD' for wd in self.words[d]}
        gw = self.w * self.cw + 2
        gh = self.h + 2
        self.gx = 2
        self.gy = max(1, (24 - gh) // 2 + 1)
        self.px = self.gx + gw + 2
        self.pw = 80 - self.px
        self.py = min(self.gy, 4)
        self.t0 = time.time()

    # -- geometry
    def word_of(self, i=None, d=None):
        i = self.pos if i is None else i
        d = d or self.dir
        k = self.cellword[d].get(i)
        return None if k is None else self.words[d][k]

    def cells(self, wd, d):
        step = 1 if d == 'A' else self.w
        return [wd['i'] + j * step for j in range(wd['len'])]

    # -- drawing
    def cell(self, i, hi_cells=()):
        r, c = divmod(i, self.w)
        x, y = self.gx + 1 + c * self.cw, self.gy + 1 + r
        if self.sol[i] == '.' and not self.paper:
            at(x, y, C(BLOCK_FG, 0) + BLOCK_CH * 2)
            return
        if self.paper:
            at(x, y, self.paper_cell(i, hi_cells))
            return
        ch = self.fill[i]
        if i == self.pos:
            bg, bar = 5, 13
        elif i in hi_cells:
            bg, bar = 3, 11
        else:
            bg, bar = CELL_BG, CELL_BAR
        if i in self.wrong:
            fg = 12
        elif i in self.revealed:
            fg = 10
        elif i in self.circles:
            fg = 14
        else:
            fg = 15
        if ch == ' ':
            ch = '\xf8' if i in self.circles else ' '
            fg = 14 if i in self.circles else fg
        at(x, y, C(fg, bg) + ch + C(bar, bg) + '\u2502')

    def paper_cell(self, i, hi_cells):
        """One square in 256 or true colour: its letter, or its clue number
        while it is empty (when there is room)."""
        if self.sol[i] == '.':
            return sgr(BLACK, BLACK) + ' ' * self.cw
        tone = (i // self.w + i % self.w) % 2
        ring = i in self.circles
        if i == self.pos:
            bg = HERE
        elif i in self.wrong:
            bg = BAD[tone]
        elif i in hi_cells:
            bg = (RINGWORD if ring else WORD)[tone]
        else:
            bg = (RINGED if ring else PAPER)[tone]
        ink = RED_INK if i in self.wrong else GREEN_INK if i in self.revealed else INK
        ch = self.fill[i]
        if self.cw == 2:
            return sgr(ink, bg) + ' ' + ch
        if ch == ' ' and i in self.nums and self.nums[i] < 100:
            return sgr(NUMBER, bg) + '%-3d' % self.nums[i]
        return sgr(ink, bg) + ' ' + ch + ' '

    def to_cell(self):
        """The terminal's own cursor goes on the letter."""
        x = self.gx + 1 + (self.pos % self.w) * self.cw
        gotoxy(x + (1 if self.paper else 0), self.gy + 1 + self.pos // self.w)

    def draw_grid(self):
        x1, y1 = self.gx, self.gy
        x2, y2 = self.gx + self.w * self.cw + 1, self.gy + self.h + 1
        if self.paper:
            hi = set(self.cells(self.word_of(), self.dir)) if self.word_of() else set()
            edge = sgr(FRAME, SHADES[0])
            at(x1, y1, edge + '\u2584' * (x2 - x1 + 1))
            for r in range(self.h):
                at(x1, y1 + 1 + r, edge + '\u2588' + ''.join(self.paper_cell(r * self.w + c, hi) for c in range(self.w)) +
                   edge + '\u2588')
            at(x1, y2, edge + '\u2580' * (x2 - x1 + 1))
            return
        box(x1, y1, x2, y2, fg=13, fill=False)
        hi = set(self.cells(self.word_of(), self.dir)) if self.word_of() else set()
        for i in range(self.w * self.h):
            self.cell(i, hi)

    def wrap(self, s, width, lines):
        out = textwrap.wrap(s, width) or ['']
        if len(out) > lines:
            out = out[:lines]
            out[-1] = out[-1][:width - 3] + '...'
        return out + [''] * (lines - len(out))

    def draw_panel_static(self):
        x, w = self.px, self.pw
        p = self.p
        y = self.py
        at(x, y, C(13) + 'S' + C(11) + 'S ' + C(15) + NAME[3:])
        if self.cw == 3:                 # narrower panel: the source gets its own line
            at(x, y + 1, C(14) + nice_date(p['date']))
            at(x, y + 4, C(3) + p['source'][:w])
        else:
            at(x, y + 1, C(14) + nice_date(p['date']) + C(8) + ' \xf9 ' + C(3) + p['source'][:w - 19])
        at(x, y + 2, C(15) + p['title'][:w])
        at(x, y + 3, C(8) + 'by ' + C(11) + p['author'][:w - 3])
        k1 = (C(8) + 'Arrows ' + C(7) + 'move  ' + C(8) + 'Space ' + C(7) + 'turn  ' + C(8) + 'Tab/PgDn ' + C(7) + 'next word  ' +
              C(8) + 'Shift-Tab/PgUp ' + C(7) + 'back  ' + C(8) + 'Bksp ' + C(7) + 'erase')
        k2 = (C(15) + '!' + C(7) + ' check   ' + C(15) + '#' + C(7) + ' reveal a letter   ' + C(15) + '?' + C(7) + ' help   ' +
              C(15) + '/' + C(7) + ' or ' + C(15) + 'Esc' + C(7) + ' save & leave')
        at(2, 24, k1)
        at(2, 25, k2)

    def draw_clues(self):
        x, w = self.px, min(self.pw, 42)
        y = self.py + 5
        other = 'D' if self.dir == 'A' else 'A'
        for d, yy, fgh, fgc, n in ((self.dir, y, 14, 15, 4), (other, y + 6, 8, 7, 3 if self.cw == 3 else 2)):
            wd = self.word_of(None, d)
            gotoxy(x, yy)
            write(C(7) + ' ' * w)
            if wd:
                at(x, yy, C(fgh) + '%s %d' % ('ACROSS' if d == 'A' else 'DOWN', wd['n']) + C(8) + '  (%d)' % wd['len'])
                body = self.wrap(wd['clue'], w, n)
            else:
                body = [''] * n
            for k, line in enumerate(body):
                at(x, yy + 1 + k, C(fgc) + line.ljust(w))
        self.draw_progress()

    def draw_progress(self):
        x = self.px
        y = self.py + 15
        tot = sum(1 for c in self.sol if c != '.')
        got = sum(1 for c in self.fill if c not in '. ')
        bar = 20
        k = bar * got // max(1, tot)
        at(x, y, C(10) + '\u2588' * k + C(2) + '\u2591' * (bar - k) + C(15) + ' %3d%%' % (100 * got // max(1, tot)))
        at(x, y + 1, C(8) + 'time ' + C(7) + hms(self.secs + time.time() - self.t0).ljust(8))

    def full(self):
        clear()
        self.draw_grid()
        self.draw_panel_static()
        self.draw_clues()

    # -- moving
    def move(self, dx, dy):
        r, c = divmod(self.pos, self.w)
        while True:
            r, c = r + dy, c + dx
            if not (0 <= r < self.h and 0 <= c < self.w):
                return
            i = r * self.w + c
            if self.sol[i] != '.':
                self.pos = i
                return

    def goto_word(self, step):
        allw = [('A', k) for k in range(len(self.words['A']))] + [('D', k) for k in range(len(self.words['D']))]
        curk = self.cellword[self.dir].get(self.pos, 0)
        n = allw.index((self.dir, curk)) if (self.dir, curk) in allw else 0
        for _ in range(len(allw)):
            n = (n + step) % len(allw)
            d, k = allw[n]
            wd = self.words[d][k]
            cells = self.cells(wd, d)
            empty = [i for i in cells if self.fill[i] == ' ']
            if empty or step < 0 or all(c != ' ' for c in self.fill if c != '.'):
                self.dir = d
                self.pos = empty[0] if empty else cells[0]
                return

    def advance(self):
        wd = self.word_of()
        if not wd:
            return
        cells = self.cells(wd, self.dir)
        j = cells.index(self.pos)
        # next empty cell in the word, else just the next cell
        for i in cells[j + 1:]:
            if self.fill[i] == ' ':
                self.pos = i
                return
        if j + 1 < len(cells):
            self.pos = cells[j + 1]

    def back(self):
        wd = self.word_of()
        if not wd:
            return
        cells = self.cells(wd, self.dir)
        j = cells.index(self.pos)
        if j > 0:
            self.pos = cells[j - 1]

    def solved(self):
        return all(self.fill[i] == self.sol[i] for i in range(len(self.sol)) if self.sol[i] != '.')

    def complete(self):
        return all(c != ' ' for c in self.fill)

    def store(self, done=False):
        self.save['fill'] = ''.join(self.fill)
        self.save['secs'] = int(self.secs + time.time() - self.t0)
        self.secs = self.save['secs']
        self.t0 = time.time()
        self.save['revealed'] = sorted(self.revealed)
        if done:
            self.save['done'] = True
            self.save['finished'] = datetime.datetime.now().isoformat(timespec='seconds')
        if self.saver:
            try:
                self.saver()
            except Exception:
                pass

    # -- play
    def play(self):
        self.full()
        last_tick = time.time()
        while not ssdoor.shutdown():
            old_hi = set(self.cells(self.word_of(), self.dir)) if self.word_of() else set()
            old_pos, old_dir = self.pos, self.dir
            self.to_cell()
            # wait for a key, updating the clock
            while not ssdoor.keypressed() and not ssdoor.shutdown():
                ssdoor.delay(250)
                if time.time() - last_tick >= 1:
                    last_tick = time.time()
                    self.draw_progress()
                    self.to_cell()
            ch, ext = getkey()
            changed = set()
            if ext:
                o = ord(ch) if ch else 0       # '' = a key ssdoor doesn't know
                if o == 72:
                    if self.dir == 'A' and self.pos in self.cellword['D']:
                        self.dir = 'D'
                    else:
                        self.move(0, -1)
                elif o == 80:
                    if self.dir == 'A' and self.pos in self.cellword['D']:
                        self.dir = 'D'
                    else:
                        self.move(0, 1)
                elif o == 75:
                    if self.dir == 'D' and self.pos in self.cellword['A']:
                        self.dir = 'A'
                    else:
                        self.move(-1, 0)
                elif o == 77:
                    if self.dir == 'D' and self.pos in self.cellword['A']:
                        self.dir = 'A'
                    else:
                        self.move(1, 0)
                elif o == 81:
                    self.goto_word(1)
                elif o in (73, 15):            # PgUp, Shift-Tab
                    self.goto_word(-1)
                elif o == 71:
                    wd = self.word_of()
                    if wd:
                        self.pos = wd['i']
                elif o == 79:
                    wd = self.word_of()
                    if wd:
                        self.pos = self.cells(wd, self.dir)[-1]
                elif o == 83:
                    self.fill[self.pos] = ' '
                    self.wrong.discard(self.pos)
                    changed.add(self.pos)
            else:
                c = ch.upper()
                if c in ('\x1b', '/'):
                    self.store()
                    return False
                elif 'A' <= c <= 'Z' or '0' <= c <= '9':
                    self.fill[self.pos] = c
                    self.wrong.discard(self.pos)
                    changed.add(self.pos)
                    self.advance()
                elif c == ' ':
                    other = 'D' if self.dir == 'A' else 'A'
                    if self.pos in self.cellword[other]:
                        self.dir = other
                elif c in ('\t', '\r'):
                    self.goto_word(1)
                elif c == '\x08':
                    if self.fill[self.pos] == ' ':
                        self.back()
                    self.fill[self.pos] = ' '
                    self.wrong.discard(self.pos)
                    changed.add(self.pos)
                elif c == '!':
                    self.wrong = {i for i in range(len(self.sol)) if self.fill[i] not in '. ' and self.fill[i] != self.sol[i]}
                    self.save['checks'] = self.save.get('checks', 0) + 1
                    changed |= set(range(len(self.sol)))
                    self.flash('All correct so far!' if not self.wrong else '%d square%s marked in red.' % (len(self.wrong), 's' if len(self.wrong) != 1 else ''))
                elif c == '#':
                    self.fill[self.pos] = self.sol[self.pos]
                    self.revealed.add(self.pos)
                    self.wrong.discard(self.pos)
                    changed.add(self.pos)
                    self.advance()
                elif c == '?':
                    self.help()
                    self.full()
                    continue
            new_hi = set(self.cells(self.word_of(), self.dir)) if self.word_of() else set()
            redo = changed | (old_hi ^ new_hi) | {old_pos, self.pos}
            if new_hi != old_hi:
                redo |= new_hi
            for i in sorted(redo):
                self.cell(i, new_hi)
            if self.word_of() is not None and (new_hi != old_hi or self.dir != old_dir):
                self.draw_clues()
            elif changed:
                self.draw_progress()
            if changed and self.complete():
                if self.solved():
                    self.store(done=True)
                    self.celebrate()
                    return True
                else:
                    self.flash('Every square is filled, but something is off.  Press ! to check.')
            if changed:
                self.store()

    def flash(self, msg):
        x, w = self.px, min(self.pw, 42)
        y = self.py + 18
        for k, line in enumerate(self.wrap(msg, w, 2)):
            at(x, y + k, C(14) + line.ljust(w))

    def help(self):
        clear()
        box(10, 3, 70, 21, fg=13, title='How to play', tfg=15)
        rows = [
            (C(14) + 'Type letters', 'to fill the highlighted word'),
            (C(14) + 'Arrow keys', 'move (turning first if needed)'),
            (C(14) + 'Space', 'switch between Across and Down'),
            (C(14) + 'Tab / Enter / PgDn', 'jump to the next unfinished word'),
            (C(14) + 'Shift-Tab / PgUp', 'go back a word'),
            (C(14) + 'Home / End', 'start / end of the word'),
            (C(14) + 'Backspace / Del', 'erase'),
            (C(15) + '!', 'check: wrong squares turn red'),
            (C(15) + '#', 'reveal this letter (it turns green)'),
            (C(15) + '/ or Esc', 'save and leave - come back any time'),
            ('', ''),
            (C(13) + 'Purple squares' if MODE != 'A' else C(11) + 'Yellow letters', 'are circled squares in the paper'),
            (C(11) + 'Your puzzle saves', 'after every letter you type'),
        ]
        for k, (a, b) in enumerate(rows):
            at(13, 5 + k, a + '|[X35' + C(7) + b)
        at(13, 20, C(8) + 'press any key')
        getkey()

    def celebrate(self):
        x1, y1, x2, y2 = 20, 8, 60, 16
        word = ' S O L V E D ! '
        cols = [9, 13, 11, 10, 14, 12, 15]
        for k in range(10):
            box(x1, y1, x2, y2, fg=cols[k % len(cols)], fill=(k == 0))
            s = ''.join(C(cols[(k + j) % len(cols)]) + ch for j, ch in enumerate(word))
            at(x1 + (x2 - x1 - len(word)) // 2 + 1, y1 + 2, s)
            delay(120)
        at(x1 + 3, y1 + 4, C(15) + 'Time  ' + C(14) + hms(self.save.get('secs', 0)))
        extra = []
        if self.save.get('checks'):
            extra.append('%d check%s' % (self.save['checks'], 's' if self.save['checks'] != 1 else ''))
        if self.revealed:
            extra.append('%d letter%s revealed' % (len(self.revealed), 's' if len(self.revealed) != 1 else ''))
        at(x1 + 3, y1 + 5, C(7) + (', '.join(extra) if extra else 'No checks, no reveals.  Clean solve!'))
        at(x1 + 3, y1 + 7, C(8) + 'press any key')
        getkey()


def play_date(saves, date):
    try:
        p = xwlib.load_puzzle(date)
    except Exception:
        return
    if p['w'] * 2 + 4 > 80 or p['h'] + 2 > 24:
        return
    s = saves.setdefault(date, {'started': datetime.datetime.now().isoformat(timespec='seconds')})
    if s.get('done'):
        clear()
        box(14, 8, 66, 15, fg=13, title='Already solved', tfg=15)
        at(17, 10, C(7) + 'You solved this one in ' + C(14) + hms(s.get('secs', 0)) + C(7) + '.')
        if not ask_yn(17, 12, C(15) + 'Play it again from scratch?'):
            return
        saves[date] = s = {'started': datetime.datetime.now().isoformat(timespec='seconds')}
    g = Game(p, s, lambda: xwlib.write_saves(USER, saves))
    try:
        g.play()
    finally:
        g.store()
        xwlib.write_saves(USER, saves)
        ibbs_send_later()


# ---------------------------------------------------------------- interbbs --
_sender = [None]


def ibbs_send_later():
    """Send this caller's progress to the InterBBS hub in the background
    (the caller never waits on the network)."""
    try:
        if not xwlib.ibbs_on():
            return
    except Exception:
        return
    if _sender[0] is not None and _sender[0].is_alive():
        return

    def run():
        try:
            xwlib.ibbs_send([USER], days=30)
        except Exception:
            pass
    t = threading.Thread(target=run)
    t.daemon = True
    t.start()
    _sender[0] = t


# ---------------------------------------------------------------- archive --
def archive(saves):
    dates = xwlib.list_puzzles()
    cur, top = 0, 0
    rows = 15
    titles = {}

    def info(d):
        if d not in titles:
            try:
                p = xwlib.load_puzzle(d)
                titles[d] = (p['title'], '%dx%d' % (p['w'], p['h']))
            except Exception:
                titles[d] = ('?', '')
        return titles[d]

    def frame():
        clear()
        box(1, 1, 80, 24, fg=1, fill=False)
        at(3, 1, C(9) + '\u2524 ' + C(15) + 'Puzzle Archive' + C(9) + ' \u251c')
        at(4, 3, C(8) + 'Date' + '|[X22' + 'Puzzle' + '|[X60' + 'Size' + '|[X68' + 'Status')
        at(4, 4, C(1) + '\u2500' * 74)
        at(4, 22, C(8) + 'Arrows PgUp PgDn Home End ' + C(7) + 'move   ' + C(8) + 'Enter ' + C(7) + 'play   ' + C(8) + 'Esc ' + C(7) + 'back')

    def row(k):
        y = 5 + k - top
        if k >= len(dates):
            at(3, y, C(7) + ' ' * 76)
            return
        d = dates[k]
        t, size = info(d)
        st, extra = status_of(saves, d)
        stxt, sfg = {'new': ('new', 10), 'part': (extra + ' done', 14), 'done': ('\u221a ' + extra, 11)}[st]
        hi = k == cur
        bg = 5 if hi else 0
        at(3, y, C(15 if hi else 14, bg) + ' ' + nice_date(d).ljust(17) + C(15 if hi else 7, bg) + t[:36].ljust(38) +
           C(7 if hi else 8, bg) + size.ljust(8) + C(15 if hi else sfg, bg) + stxt.ljust(12) + C(7, 0))

    frame()
    if not dates:
        at(4, 6, C(12) + 'No puzzles yet.')
        getkey()
        return
    while not ssdoor.shutdown():
        for k in range(top, top + rows):
            row(k)
        gotoxy(80, 25)
        ch, ext = getkey()
        o = ord(ch) if ch else 0
        if ext:
            if o == 72 and cur > 0:
                cur -= 1
            elif o == 80 and cur < len(dates) - 1:
                cur += 1
            elif o == 73:
                cur = max(0, cur - rows)
            elif o == 81:
                cur = min(len(dates) - 1, cur + rows)
            elif o == 71:
                cur = 0
            elif o == 79:
                cur = len(dates) - 1
        elif ch in ('\x1b', '/') or ch.upper() == 'Q':
            return
        elif ch == '\r':
            play_date(saves, dates[cur])
            frame()
        if cur < top:
            top = cur
        elif cur >= top + rows:
            top = cur - rows + 1


# ------------------------------------------------------------- scoreboard --
def board_rows(everyone, names, d):
    """Everyone who has typed into puzzle d: solved first (fastest
    first), then by % complete, then by time."""
    rows = []
    for user, saves in everyone.items():
        s = saves.get(d)
        if not isinstance(s, dict):
            continue
        f = s.get('fill', '')
        tot = sum(1 for c in f if c != '.')
        got = sum(1 for c in f if c not in '. ')
        done = bool(s.get('done'))
        if not done and not got:
            continue
        pct = 100 if done else 100 * got // max(1, tot)
        rows.append((not done, -pct, s.get('secs', 0), names.get(user, 'User #%s' % user), user, done, pct,
                     len(s.get('revealed', []))))
    rows.sort()
    return rows


def scoreboard(today):
    everyone = xwlib.all_saves()
    names = xwlib.load_names()
    try:
        ibbs = xwlib.ibbs_on()
        mybbs = xwlib._ibbs_key().get('bbs', '') if ibbs else ''
    except Exception:
        ibbs, mybbs = False, ''
    dates = sorted({d for sv in everyone.values() for d, s in sv.items()
                    if isinstance(s, dict) and (s.get('done') or any(c not in '. ' for c in s.get('fill', '')))},
                   reverse=True)
    if today and today not in dates:
        dates.insert(0, today)
    dates.sort(reverse=True)
    k = dates.index(today) if today in dates else 0
    top = 0
    per = 13
    view = 'local'
    hub_cache = {}
    while not ssdoor.shutdown():
        clear()
        box(1, 1, 80, 24, fg=1, fill=False)
        at(3, 1, C(9) + '\u2524 ' + C(15) + 'Scoreboard' + C(9) + ' \u251c')
        if ibbs:
            at(54, 1, C(9) + '\u2524 ' + (C(15, 5) + ' This BBS ' if view == 'local' else C(8) + ' This BBS ') + C(0) + ' ' +
               (C(15, 5) + ' InterBBS ' if view == 'ibbs' else C(8) + ' InterBBS ') + C(9, 0) + ' \u251c')
        if not dates:
            at(4, 4, C(12) + 'Nobody has played yet - be the first!')
            at(4, 22, C(8) + 'any key ' + C(7) + 'back')
            getkey()
            return
        d = dates[k]
        try:
            p = xwlib.load_puzzle(d)
            title = p.get('title', '')
            size = '%dx%d' % (p['w'], p['h'])
        except Exception:
            p, title, size = None, '', ''
        at(4, 3, C(14) + nice_date(d, True) + C(8) + '  ' + C(15) + title[:40] + C(8) + ('  (' + size + ')' if size else ''))
        note = ''
        if view == 'local':
            at(4, 5, C(8) + '  #  Player' + '|[X36' + 'Complete' + '|[X64' + 'Time' + '|[X73' + 'Reveals')
            rows = [(r[3], '', r[5], r[6], r[2], r[7], str(r[4]) == str(USER)) for r in board_rows(everyone, names, d)]
        else:
            pid = xwlib.puzzle_id(d, p)
            if pid not in hub_cache:
                at(4, 7, C(8) + 'asking the InterBBS hub...')
                gotoxy(80, 25)
                flush()
                hub_cache[pid] = xwlib.ibbs_board(pid)
                at(4, 7, ' ' * 30)
            hrows, live = hub_cache[pid]
            if hrows is None:
                hrows, note = [], C(12) + "The InterBBS hub can't be reached right now."
            elif not live:
                note = C(14) + 'Hub not answering - showing the last copy saved here.'
            at(4, 5, C(8) + '  #  Player' + '|[X28' + 'BBS' + '|[X49' + 'Complete' + '|[X69' + 'Time' + '|[X77' + 'Rev')
            rows = [(r.get('player', '?'), r.get('bbs', '?'), bool(r.get('done')), int(r.get('pct', 0)), int(r.get('secs', 0)),
                     int(r.get('reveals', 0)), r.get('bbs', '') == mybbs and r.get('player', '') == HANDLE.replace('|', ''))
                    for r in hrows]
        at(4, 6, C(1) + '\u2500' * 74)
        if not rows and not note:
            at(6, 8, C(7) + 'Nobody has played this one yet.')
        if note:
            at(6, 21, note)
        top = max(0, min(top, len(rows) - per))
        for n, (name, bbs, done, pct, secs, rev, me) in enumerate(rows[top:top + per]):
            y = 7 + n
            rank = top + n + 1
            rfg = {1: 14, 2: 15, 3: 6}.get(rank, 7)
            if view == 'local':
                bw, xb, xt, xr = 20, 36, 62, 75
                at(4, y, C(rfg) + '%3d  ' % rank + C(15 if me else 11) + name[:26])
            else:
                bw, xb, xt, xr = 12, 49, 67, 78
                at(4, y, C(rfg) + '%3d  ' % rank + C(15 if me else 11) + name[:18] + '|[X28' + C(3) + bbs[:20])
            bar = bw * pct // 100
            at(xb, y, C(10 if done else 2) + '\u2588' * bar + C(8) + '\u2591' * (bw - bar) + C(15 if done else 7) + ' %3d%%' % pct)
            at(xt, y, (C(11) + '\xfb ' if done else C(8) + '  ') + C(14 if done else 7) + hms(secs).ljust(8))
            at(xr, y, C(8) + (str(rev) if rev else '-'))
        if len(rows) > per:
            at(4, 21, C(8) + 'showing %d-%d of %d players' % (top + 1, min(len(rows), top + per), len(rows)))
        keys = (C(8) + 'Left/Right ' + C(7) + 'puzzle  ' + C(8) + 'Up/Down ' + C(7) + 'scroll  ')
        if ibbs:
            keys += C(8) + 'Tab ' + C(7) + ('InterBBS  ' if view == 'local' else 'this BBS  ')
        keys += C(15) + '/' + C(7) + ' or ' + C(15) + 'Esc' + C(7) + ' back' + C(8) + '  (%d of %d)' % (k + 1, len(dates))
        at(4, 22, keys)
        gotoxy(80, 25)
        ch, ext = getkey()
        o = ord(ch) if ch else 0
        if ext:
            if o in (75, 73) and k < len(dates) - 1:
                k += 1; top = 0           # older
            elif o in (77, 81) and k > 0:
                k -= 1; top = 0           # newer
            elif o == 72:
                top = max(0, top - 1)
            elif o == 80:
                top += 1
        elif ch == '\t' or (ch.upper() == 'I' and ibbs):
            if ibbs:
                view = 'ibbs' if view == 'local' else 'local'
                top = 0
        elif ch.upper() == 'R' and view == 'ibbs':
            hub_cache.clear()
        elif ch in ('\x1b', '/') or ch.upper() == 'Q':
            return


# ------------------------------------------------------------------ about --
def about():
    clear()
    box(6, 2, 75, 23, fg=13, title='About SS Crosswords', tfg=15)
    cfg = xwlib.settings()
    lines = [
        C(15) + NAME + C(8) + ' v' + VERSION + C(7) + ' - a daily crossword door for Shadowscope BBS.',
        '',
        C(7) + 'A fresh puzzle arrives every night.  Every puzzle stays in the',
        C(7) + 'archive, so you can go back and play any day you missed.',
        C(7) + 'Your progress saves as you type; leave any time and pick up',
        C(7) + 'later.  If you left one unfinished, you will be asked when you',
        C(7) + 'come back.',
        '',
        C(14) + 'Puzzle sources on this board',
        C(8) + '  Mon-Sat  ' + C(11) + cfg.get('sources', 'daily', fallback='').replace('_', ' '),
        C(8) + '  Sunday   ' + C(11) + cfg.get('sources', 'sunday', fallback='').replace('_', ' '),
        C(7) + 'Each puzzle shows its author and publisher; the puzzles belong',
        C(7) + 'to them.  SS Crosswords only fetches the day\'s puzzle for this',
        C(7) + 'board\'s callers.',
        '',
        C(14) + 'Credits',
        C(7) + 'Written for Shadowscope BBS (bbs.shadowscope.com) by Captain',
        C(7) + 'Obvious with Claude, December 2026.',
    ]
    for k, s in enumerate(lines):
        at(9, 4 + k, s)
    at(9, 22, C(8) + 'press any key')
    getkey()


# ----------------------------------------------------------------- colors --
def pick_colors():
    """Ask which colours the caller's terminal shows.  Enter keeps the
    present ones (16 colours for a new caller)."""
    global MODE
    now, MODE = MODE, 'A'                # this screen has to work everywhere
    clear()
    box(6, 2, 75, 23, fg=13, title='Colors', tfg=15)
    at(9, 4, C(7) + 'How many colors can your terminal show?  Look at the samples and')
    at(9, 5, C(7) + 'pick the last one that looks right.')
    word = 'CROSSWORD'
    for k, m in enumerate('ABC'):
        y = 7 + k * 4
        MODE = 'A'
        at(9, y, C(8) + '[' + C(15) + m + C(8) + '] ' + C(14) + MODES[m].ljust(12) + C(7) +
           {'A': 'Works on every terminal.', 'B': 'The crossword on paper, with clue numbers.',
            'C': 'The same, in the finest shades.'}[m] + (C(10) + '  (now)' if m == now else ''))
        MODE = m
        if m == 'A':
            at(13, y + 1, ''.join(C(15, 3 if 2 < j < 7 else 0) + c + C(8, 3 if 2 < j < 7 else 0) + '\u2502' for j, c in enumerate(word)))
            at(42, y + 1, ''.join(C(0, b) + '    ' for b in (1, 5, 4, 6, 2, 3)) + C(7))
            continue
        at(13, y + 1, ''.join(sgr(INK, HERE if j == 4 else (WORD if 2 < j < 7 else PAPER)[j % 2]) + ' ' + c
                              for j, c in enumerate(word)) + '\x1b[0m')
        at(42, y + 1, ''.join(sgr(SHADES[0], rainbow(j / 23.0)) + ' ' for j in range(24)) + '\x1b[0m')
    MODE = 'A'
    at(9, 19, C(8) + 'Odd colors, blinking or stray numbers?  Pick the one above it.')
    at(9, 20, C(8) + 'You can change this any time with ' + C(7) + 'Colors' + C(8) + ' on the menu.')
    at(9, 22, C(15) + 'A' + C(7) + ', ' + C(15) + 'B' + C(7) + ' or ' + C(15) + 'C' + C(7) + '?  ' + C(8) + 'Enter ' + C(7) + 'keeps ' +
       C(14) + MODES[now] + ' ' + C(15))
    MODE = now
    while not ssdoor.shutdown():
        ch, ext = getkey()
        if ext:
            continue
        if ch.upper() in MODES:
            MODE = ch.upper()
        elif ch not in ('\r', '\x1b', '/'):
            continue
        if ssdoor.shutdown():            # hung up: that was no answer
            return
        try:
            save_mode(MODE)
        except OSError:
            pass                         # asked again next time
        return


def rainbow(t):
    """A shade from a smooth run of colours, t = 0 to 1."""
    rgb = tuple(int(255 * (0.55 + 0.45 * math.cos(6.2832 * (t * 0.85 - p)))) for p in (0.0, 0.33, 0.67))
    return rgb, 16 + 36 * round(rgb[0] / 51) + 6 * round(rgb[1] / 51) + round(rgb[2] / 51)


# ------------------------------------------------------------------- main --
def main():
    global MODE
    if ssdoor.cols < 80:
        write('|CL|15' + NAME + '|CR|CR|07The crossword needs an 80-column screen.|CR|PA')
        return
    saves = xwlib.load_saves(USER)
    try:
        xwlib.record_name(USER, HANDLE)
    except Exception:
        pass
    dates = xwlib.list_puzzles()
    today = datetime.date.today().isoformat()
    if today not in dates:
        today = dates[0] if dates else None
    MODE = load_mode() or 'A'
    if not load_mode():
        pick_colors()
    # unfinished puzzle?
    open_ = [d for d, s in saves.items() if not s.get('done') and any(c not in '. ' for c in s.get('fill', ''))
             and os.path.isfile(xwlib.puzzle_path(d))]
    if open_:
        d = max(open_)
        clear()
        title_tiles(6, 3, True)
        st, extra = status_of(saves, d)
        box(8, 16, 73, 21, fg=13, title='Welcome back', tfg=15)
        at(11, 18, C(7) + 'Your puzzle from ' + C(14) + nice_date(d, True) + C(7) + ' is ' + C(15) + extra + C(7) + ' done.')
        if ask_yn(11, 19, C(15) + 'Finish it now?'):
            play_date(saves, d)
    cur = 0
    items = main_menu_screen(saves, today, cur, True)
    while not ssdoor.shutdown():
        ch, ext = getkey()
        pick = None
        if ext:
            o = ord(ch) if ch else 0       # '' = a key ssdoor doesn't know
            if o == 72:
                cur = (cur - 1) % len(items)
            elif o == 80:
                cur = (cur + 1) % len(items)
            elif o == 71:
                cur = 0
            elif o == 79:
                cur = len(items) - 1
            lightbar(54, 4, items, cur, 23, '')
            gotoxy(80, 25)
            continue
        c = ch.upper()
        if c == '\r':
            pick = cur
        elif c in ('1', 'T'):
            pick = 0
        elif c in ('2', 'A'):
            pick = 1
        elif c in ('3', 'S'):
            pick = 2
        elif c == '?':
            pick = 3
        elif c == 'C':
            pick = 4
        elif c in ('/', '\x1b', 'Q'):
            pick = 5
        if pick is None:
            continue
        if pick == 5:
            break
        if pick == 0 and today:
            play_date(saves, today)
        elif pick == 1:
            archive(saves)
        elif pick == 2:
            scoreboard(today)
        elif pick == 3:
            about()
        elif pick == 4:
            pick_colors()
        saves = xwlib.load_saves(USER)
        items = main_menu_screen(saves, today, cur, False)
    if _sender[0] is not None:
        _sender[0].join(4)
    write('|16|07|CL')


main()
