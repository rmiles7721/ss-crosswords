# xwdoor.py - start SS Crosswords from a door drop file, for boards that are
# not Mystic (12-2026)
#   python xwdoor.py <drop file> [stdio | socket handle]
#
#   DOOR32.SYS    names the caller and the connection; nothing else is needed.
#                 A folder may be given instead: DOOR32.SYS in it is used.
#   DOOR.SYS      names only the caller, not the connection.  The BBS must
#   DORINFOx.DEF  pass the caller through standard input/output (the default
#                 here), or its socket handle must be given after the file.
#
# The time left in the file is kept to: when it runs out the caller is told,
# the puzzle is saved and the caller goes back to the BBS.  A file with no time
# in it (blank, not a number, or below 0) sets no limit.
#
# This reads the file and hands over to run.py.  run.py and ssdoor.py are the
# same files Mystic boards use and know nothing about drop files.
# Errors go to pydoors.log in this folder.
import os, re, sys, time, select, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SCRIPT = 'ssxword'


class DropError(Exception):
    pass


# ------------------------------------------------------------- drop files --
def _clean(s):
    """A name as the door wants it: no control characters, and no | (that
    would start a colour code)."""
    return ' '.join(''.join(c for c in s if c >= ' ' and c not in '|\x7f').split())


def _int(s):
    try:
        return int(s.strip())
    except ValueError:
        return None


def find(path):
    path = path.strip().strip('"')        # "C:\BBS\NODE1\" arrives with a stray quote
    if os.path.isdir(path):
        for fn in os.listdir(path):
            if fn.lower() == 'door32.sys':
                return os.path.join(path, fn)
        raise DropError('no DOOR32.SYS in %s' % path)
    if not os.path.isfile(path):
        raise DropError('drop file not found: %s' % path)
    return path


def read(path):
    """Returns (user number or None, name, connection, minutes left or None).
    The connection is a socket handle, 'stdio', or None when the file cannot
    say."""
    kind = os.path.basename(path).lower()
    with open(path, 'rb') as f:
        # latin-1 keeps the bytes as they are, which is what ssdoor sends
        L = [x.strip() for x in f.read().split(b'\x1a')[0].decode('latin-1').splitlines()]
    line = lambda n: L[n - 1] if n <= len(L) else ''
    if kind == 'door32.sys':
        if len(L) < 7:
            raise DropError('%s has only %d lines' % (path, len(L)))
        comm, handle = _int(line(1)), _int(line(2))
        if comm == 0:
            conn = 'stdio'                # local, or the BBS redirects stdin/stdout
        elif comm == 2:
            conn = str(handle) if handle and handle > 0 else None
        elif comm == 1:
            raise DropError('%s says serial port; only telnet sockets and stdio work' % path)
        else:
            raise DropError('%s: line 1 is not 0, 1 or 2' % path)
        num, name, mins = _int(line(5)), line(7) or line(6), _int(line(9))
    elif kind == 'door.sys':
        if len(L) < 26:
            raise DropError('%s has only %d lines' % (path, len(L)))
        conn, num, name, mins = None, _int(line(26)), line(36) or line(10), _int(line(19))
    elif re.match(r'dorinfo.\.def$', kind):
        if len(L) < 8:
            raise DropError('%s has only %d lines' % (path, len(L)))
        conn, num, name, mins = None, None, line(7) + ' ' + line(8), _int(line(12))
    else:
        raise DropError('not a drop file this door knows: %s' % path)
    name = _clean(name)
    if num is not None and num < 1:
        num = None
    if num is None and not name:
        raise DropError('%s does not say who the caller is' % path)
    if mins is not None and mins < 0:
        mins = None
    return num, name or 'Caller', conn, mins


def save_id(num, name):
    """Saves are named by user number.  Without one, by the name (the
    checksum keeps names apart that differ only in punctuation)."""
    if num is not None:
        return str(num)
    low = name.lower()
    return 'n_%s_%08x' % (re.sub(r'[^0-9a-z]+', '_', low)[:24].strip('_'),
                          zlib.crc32(low.encode('latin-1', 'replace')))


# ------------------------------------------------------------- connection --
class Waiting:
    """The BBS's socket.  Some boards hand it over in non-blocking mode;
    then "not ready yet" must mean wait, not a lost caller."""

    def __init__(self, sock):
        self.sock = sock

    def fileno(self):
        return self.sock.fileno()

    def recv(self, n):
        return self.sock.recv(n)          # ssdoor asks select() first

    def send(self, data):
        while True:
            try:
                return self.sock.send(data)
            except BlockingIOError:
                if not select.select([], [self.sock], [], 60)[1]:
                    raise                 # nothing taken for a minute: gone

    def close(self):
        self.sock.close()


# -------------------------------------------------------------- time left --
def limit_time(ssdoor, run, minutes):
    """End the door when the caller's minutes are up.  Everything in the door
    that waits for a key goes through ssdoor._fill, so the clock is watched
    there.  Once the caller has been told, the door sees the same thing as a
    caller who hung up, and saves and ends by itself."""
    # boards round down, so 0 is a caller in the last minute
    deadline = time.monotonic() + max(1, minutes) * 60
    fill, linger = ssdoor._fill, run.linger
    up = [False]

    def fill_timed(timeout):
        if not up[0] and not ssdoor._closed and time.monotonic() >= deadline:
            up[0] = True
            ssdoor.write('|16|07|CL|CR|14  Your time on the BBS is up.|CR|CR'
                         '|07  Your puzzle is saved, so you can finish it next time.|CR|CR')
            time.sleep(3)
            ssdoor._inbuf = b''
            ssdoor._closed = True
            return
        fill(timeout)

    def linger_timed(*args):
        if up[0]:
            ssdoor._closed = False        # the caller is still there after all
        up[0] = True                      # the door is over: no message now
        linger(*args)

    ssdoor._fill = fill_timed
    run.linger = linger_timed


def log(msg):
    try:
        with open(os.path.join(HERE, 'pydoors.log'), 'a') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + 'xwdoor.py: ' + msg + '\n')
    except OSError:
        pass
    if sys.stderr is not None:
        sys.stderr.write('SS Crosswords: ' + msg + '\n')


def main():
    if len(sys.argv) < 2:
        print('usage: python xwdoor.py <drop file> [stdio | socket handle]')
        return 1
    try:
        num, name, conn, minutes = read(find(sys.argv[1]))
        given = sys.argv[2].strip().lower() if len(sys.argv) > 2 else ''
        if given and given != 'stdio' and not (_int(given) or 0) > 0:
            raise DropError('"%s" is not stdio or a socket handle' % given)
        conn = given or conn or 'stdio'
        if conn == 'stdio' and (sys.stdin is None or os.isatty(0)):
            raise DropError('no connection to the caller: the BBS gave no socket handle and is not '
                            'redirecting standard input/output (a local log-in at the BBS computer '
                            'cannot play)')
    except (DropError, OSError) as e:
        log(str(e))
        return 1

    import run                            # also gives the door a stderr
    ssdoor = run.ssdoor
    init = ssdoor.init

    def init_waiting(handle, theme_name='default'):
        init(handle, theme_name)
        if ssdoor._sock is not None:
            ssdoor._sock = Waiting(ssdoor._sock)

    ssdoor.init = init_waiting
    if minutes is not None:
        limit_time(ssdoor, run, minutes)
    # "exact": the name is as the caller spells it (Mystic's %U has _ for spaces)
    sys.argv = [os.path.join(HERE, 'run.py'), SCRIPT, conn, 'default', save_id(num, name), name, 'exact']
    return run.main()


if __name__ == '__main__':
    sys.exit(main())
