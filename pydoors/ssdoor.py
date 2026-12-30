# ssdoor.py - run Mystic-style Python scripts as real doors, OUTSIDE Mystic
# Shadowscope BBS, 11-2026.
#
# Mystic's built-in Python crashes the node ("Access violation") when it is
# used more than once in a call.  Scripts that need Python therefore run as
# separate programs: Mystic hands them the caller's connection (socket
# handle %0) and they talk to the caller directly.  This module gives those
# scripts the same functions Mystic's mystic_bbs module had (write, getkey,
# onekey, getstr, gotoxy, textcolor, ...), with pipe colour codes.
#
# Menu command (data):
#   DD  python c:\bbs\doors\pydoors\run.py <script> %0 <theme>
# or, with Mystic's STDIO door command (no socket handle passed at all):
#   DS  python c:\bbs\doors\pydoors\run.py <script> stdio <theme>
#
# Python 3, standard library only.
import os, sys, time, socket, select, re, threading
try:
    import queue
except ImportError:
    import Queue as queue

THEMES = r'c:\mystic\themes'

_sock = None
_inbuf = b''
_closed = False
_stdio = False            # True = Mystic DS command: caller is on stdin/stdout
_q = None
theme = 'shadowscope'
cols = 80      # Shadowscope: 40 when the menu passes <theme>40
rows = 25
script_dir = os.path.dirname(os.path.abspath(__file__))

DOS2ANSI = [0, 4, 2, 6, 1, 5, 3, 7]


def _stdin_reader():
    while True:
        try:
            data = os.read(0, 1024)
        except OSError:
            data = b''
        _q.put(data)
        if not data:
            return


def init(handle, theme_name='shadowscope'):
    """Attach to the caller's connection: Mystic's %0 socket handle, or
    "stdio" when the door is started with Mystic's DS command (STDIO
    redirection) - then nothing touches Mystic's socket at all."""
    global _sock, theme, _stdio, _q, cols, rows
    theme = theme_name or 'shadowscope'
    if theme.endswith('40'):
        cols, rows, theme = 40, 45, theme[:-2]   # 45 rows: BBSTerm keyboard (12-2026)
    if handle == 'stdio':
        _stdio = True
        if os.name == 'nt':
            import msvcrt
            msvcrt.setmode(0, os.O_BINARY)
            msvcrt.setmode(1, os.O_BINARY)
        _q = queue.Queue()
        t = threading.Thread(target=_stdin_reader)
        t.daemon = True
        t.start()
        return
    if handle in (None, '', 'local'):
        _sock = None                     # local test: use the console
        return
    _sock = socket.socket(fileno=int(handle))
    # stays a blocking socket (Mystic shares it); select() is used before
    # every recv so reads never wait


def done():
    """Hand the connection back to Mystic."""
    global _sock
    try:
        flush()
        if _stdio:
            return
        if _sock is not None:
            # close our copy of the handle (as Hogan's D3 doors do). A
            # detached handle is still open when Python's WSACleanup runs
            # at exit, and that resets the caller's connection (10053).
            _sock.close()
    except Exception:
        pass
    _sock = None


# ---------------------------------------------------------------- output --
_out = bytearray()


def _enc(s):
    """Text to bytes: chr(0-255) are sent as-is (CP437 on the caller's
    side), anything else is looked up in CP437."""
    b = bytearray()
    for ch in s:
        o = ord(ch)
        if o < 256:
            b.append(o)
        else:
            try:
                b += ch.encode('cp437')
            except UnicodeEncodeError:
                b.append(63)
    return bytes(b)


def _raw(b):
    global _closed
    if _stdio:
        # Mystic's DS (STDIO) relay can't keep up with a flood of output
        # ("WB Socket Write status 10035", then an access violation that
        # hangs the caller up) - hand it over in pieces with a short rest.
        view = memoryview(b)
        while view and not _closed:
            try:
                n = os.write(1, view[:1024])
                view = view[n:]
                if view:
                    time.sleep(0.04)
            except OSError:
                _closed = True
        return
    if _sock is None:
        sys.stdout.buffer.write(b)
        sys.stdout.flush()
        return
    view = memoryview(b)
    while view and not _closed:
        try:
            n = _sock.send(view)
            view = view[n:]
        except OSError:
            _closed = True


def flush():
    global _out
    if _out:
        data = bytes(_out)
        _out = bytearray()
        # telnet: a 255 byte must be doubled (Mystic does that itself in DS mode)
        _raw(data if _stdio else data.replace(b'\xff', b'\xff\xff'))


_fg, _bg = 7, 0


def _color(fg=None, bg=None):
    global _fg, _bg
    if fg is not None:
        _fg = fg
    if bg is not None:
        _bg = bg
    f = DOS2ANSI[_fg & 7]
    return '\x1b[0;%s%d;%dm' % ('1;' if _fg > 7 else '', 30 + f, 40 + DOS2ANSI[_bg & 7])


def textcolor(attr):
    _out.extend(_enc(_color(attr % 16, (attr // 16) % 8)))


def gotoxy(x, y):
    _out.extend(_enc('\x1b[%d;%dH' % (max(1, y), max(1, x))))


_PIPE = re.compile(r'\|(\d\d|CL|CR|PB|PN|PA|DE|\[X\d\d|\[Y\d\d|DF[^|]*\|)')
_col = [1]
_row = [1]


def _display_file(name):
    # Deutsch (12-2026) is drawn like Shadow Moon: its own text folder first, then Shadow Moon's
    for t in ((theme, 'shadowmoon') if theme == 'deutsch' else (theme,)) + ('shadowscope', 'oz', 'default'):
        base = os.path.join(THEMES, t, 'text', name)
        # like Mystic: a .c40 file wins for 40-column callers (12-2026)
        narrow = (base + '.c40.ans', base + '.c40.asc') if cols < 80 else ()
        for p in narrow + (base, base + '.ans', base + '.asc'):
            if os.path.isfile(p):
                with open(p, 'rb') as f:
                    d = f.read()
                d = d.split(b'\x1a')[0]
                write(d.decode('latin-1'))
                return


def write(s):
    """Write text with Mystic pipe codes (|07, |CL, |[X10, |DFfile| ...)."""
    if not isinstance(s, str):
        s = str(s)
    pos = 0
    for m in _PIPE.finditer(s):
        if m.start() > pos:
            _out.extend(_enc(s[pos:m.start()]))
        code = m.group(1)
        if code.isdigit():
            n = int(code)
            if n < 16:
                _out.extend(_enc(_color(fg=n)))
            elif n < 24:
                _out.extend(_enc(_color(bg=n - 16)))
            else:
                _out.extend(_enc(_color(bg=(n - 16) % 8)))
        elif code == 'CL':
            _out.extend(b'\x1b[0m' + _enc(_color()) + b'\x1b[2J\x1b[1;1H')
        elif code == 'CR':
            _out.extend(b'\r\n')
        elif code == 'PB':
            purge()
        elif code == 'PN':
            flush(); getkey()
        elif code == 'PA':
            _out.extend(_enc(_color(8) + '[' + _color(15) + ({'spanish': 'Pulsa una tecla', 'deutsch': 'Taste dr\x81cken'}.get(theme, 'Press a key')) + _color(8) + ']' + _color(7)))
            flush(); getkey()
            _out.extend(b'\r\x1b[K')
        elif code == 'DE':
            flush(); delay(1000)
        elif code.startswith('[X'):
            _out.extend(_enc('\x1b[%dG' % max(1, int(code[2:]))))
        elif code.startswith('[Y'):
            _out.extend(_enc('\x1b[%dd' % max(1, int(code[2:]))))
        elif code.startswith('DF'):
            _display_file(code[2:-1])
        pos = m.end()
    if pos < len(s):
        _out.extend(_enc(s[pos:]))
    flush()


def writeln(s=''):
    write(s + '|CR')


# ----------------------------------------------------------------- input --
def _fill(timeout):
    """Read whatever the caller sent (telnet commands removed)."""
    global _inbuf, _closed
    if _closed:
        return
    if _stdio:
        try:
            data = _q.get(timeout=timeout) if timeout > 0 else _q.get_nowait()
        except queue.Empty:
            return
        while True:                       # take whatever else is waiting
            if not data:
                _closed = True
                return
            _inbuf += data
            try:
                data = _q.get_nowait()
            except queue.Empty:
                return
    if _sock is None:
        import msvcrt
        end = time.time() + timeout
        while time.time() < end or timeout == 0:
            if msvcrt.kbhit():
                _inbuf += msvcrt.getch()
                return
            if timeout == 0:
                return
            time.sleep(0.02)
        return
    r, _, _ = select.select([_sock], [], [], timeout)
    if not r:
        return
    try:
        data = _sock.recv(4096)
    except BlockingIOError:
        return
    except OSError:
        data = b''
    if not data:
        _closed = True
        return
    _inbuf += _telnet(data)


_tn_state = [0]


def _telnet(data):
    out = bytearray()
    st = _tn_state[0]
    prev_cr = False
    for c in data:
        if st == 0:
            if c == 255:
                st = 1
            elif prev_cr and c in (0, 10):
                prev_cr = False
            else:
                out.append(c)
                prev_cr = (c == 13)
        elif st == 1:                      # after IAC
            if c == 255:
                out.append(255); st = 0
            elif c == 250:
                st = 3                     # subnegotiation
            elif c in (251, 252, 253, 254):
                st = 2
            else:
                st = 0
        elif st == 2:                      # option byte
            st = 0
        elif st == 3:                      # inside SB ... IAC SE
            if c == 255:
                st = 4
        elif st == 4:
            st = 0 if c == 240 else 3
    _tn_state[0] = st
    return bytes(out)


def shutdown():
    if not _closed and (_sock is not None or _stdio):
        _fill(0)
    return _closed


def keypressed():
    if not _inbuf:
        _fill(0)
    return bool(_inbuf)


def purge():
    global _inbuf
    _fill(0)
    _inbuf = b''


_ESCSEQ = {b'A': 72, b'B': 80, b'C': 77, b'D': 75, b'H': 71, b'F': 79, b'K': 79,
           b'V': 73, b'U': 81,             # SyncTERM-style PgUp / PgDn (ESC[V / ESC[U)
           b'1~': 71, b'7~': 71, b'4~': 79, b'8~': 79, b'5~': 73, b'6~': 81,
           b'2~': 82, b'3~': 83,
           b'Z': 15}                        # Shift-Tab (ESC[Z), Mystic's code 15


def getkey():
    """Wait for a key.  Returns (char, extended) like Mystic: arrows etc.
    come back as extended with Mystic's codes (up chr(72), down chr(80),
    left chr(75), right chr(77), home 71, end 79, pgup 73, pgdn 81)."""
    global _inbuf
    flush()
    while not _inbuf:
        if _closed:
            return chr(27), False
        _fill(1)
    c = _inbuf[0]
    if c == 27:
        if len(_inbuf) == 1:
            _fill(0.15)
        if len(_inbuf) >= 2 and _inbuf[1] in (ord('['), ord('O')):
            end = time.time() + 0.3
            while True:
                m = re.match(rb'\x1b[\[O]([0-9;]*[A-Za-z~])', _inbuf)
                if m or time.time() > end:
                    break
                _fill(0.05)
            if m:
                _inbuf = _inbuf[m.end():]
                seq = m.group(1)
                code = _ESCSEQ.get(seq) or _ESCSEQ.get(seq[-1:])
                if code:
                    return chr(code), True
                return '', True
        _inbuf = _inbuf[1:]
        return chr(27), False
    _inbuf = _inbuf[1:]
    if c == 127:
        c = 8
    return chr(c), False


def onekey(keys, echo=False):
    keys = keys.upper()
    while not shutdown():
        ch, ext = getkey()
        if ext:
            continue
        u = ch.upper()
        if u in keys or (ch == '\r' and '\r' in keys):
            if echo and ch not in '\r\x1b':
                write(u)
            return u
    return 'Q' if 'Q' in keys else (keys[0] if keys else '')


def getstr(mode, field, maxlen, default=''):
    """Line input (field = visible width).  Esc returns None."""
    s = default or ''
    field = max(1, field)
    write('\x1b[s' + s[-field:])
    while not shutdown():
        ch, ext = getkey()
        if ext:
            continue
        if ch == '\r':
            write('\x1b[u')
            return s
        if ch == '\x1b':
            return None
        if ch == '\x08':
            if s:
                s = s[:-1]
        elif ' ' <= ch and len(s) < maxlen:
            s += ch
        else:
            continue
        vis = s[-field:]
        move = ('\x1b[%dC' % len(vis)) if vis else ''
        write('\x1b[u' + vis + ' ' * (field - len(vis)) + '\x1b[u' + move)
    return None


def delay(ms):
    flush()
    end = time.time() + ms / 1000.0
    while time.time() < end and not _closed:
        _fill(min(0.1, max(0, end - time.time())))


# things some scripts ask Mystic for
_args = []


def param_str(n):
    return _args[n] if n < len(_args) else ''


def getcfg():
    return {'temp': os.environ.get('TEMP', script_dir) + os.sep}


def getuser(n=0):
    return {}


def menucmd(cmd, data=''):
    pass


def mci2str(code):
    return ''
