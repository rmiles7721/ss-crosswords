# run.py - start a Python door script outside Mystic (see ssdoor.py)
#   python run.py <script> <stdio | socket handle %0> [theme] [more args...]
# Errors go to pydoors.log in this folder; the caller just goes back to
# the menu.
import os, sys, runpy, traceback, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Mystic's DS command starts the door without a stderr; input() and
# tracebacks need one
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')
import ssdoor
sys.modules['mystic_bbs'] = ssdoor        # scripts keep "from mystic_bbs import *"


def linger(seconds=1.5):
    """Stay alive a moment after the door ends and throw away keys the
    caller is still sending (e.g. a few extra Esc presses to get out).
    Mystic's DS command writes those keys into this program's stdin; if
    the program has already ended, Mystic may crash (Access violation)."""
    end = time.time() + seconds
    try:
        while time.time() < end and not ssdoor._closed:
            ssdoor._fill(0.1)
            ssdoor._inbuf = b''
    except Exception:
        pass


def main():
    if len(sys.argv) < 3:
        print(__doc__ or 'usage: run.py <script> <handle> [theme]')
        return 1
    name = os.path.basename(sys.argv[1])
    if not name.endswith('.py'):
        name += '.py'
    path = os.path.join(HERE, name)
    ssdoor._args[:] = [path] + sys.argv[4:]
    try:
        ssdoor.init(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'shadowscope')
        runpy.run_path(path, run_name='__main__')
    except SystemExit:
        pass
    except Exception:
        try:
            with open(os.path.join(HERE, 'pydoors.log'), 'a') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + name + '\n' + traceback.format_exc() + '\n')
            ssdoor.write('|CR|12Entschuldigung - es gab ein Problem, es wurde protokolliert.|CR|07' if ssdoor.theme == 'deutsch'
                         else '|CR|12Lo siento - hubo un problema y qued\xa2 registrado.|CR|07' if ssdoor.theme == 'spanish'
                         else '|CR|12Sorry - that ran into a problem and has been logged.|CR|07')
            ssdoor.delay(1500)
        except Exception:
            pass
    finally:
        ssdoor.write('|16|07')
        linger()
        ssdoor.done()
    return 0


if __name__ == '__main__':
    sys.exit(main())
