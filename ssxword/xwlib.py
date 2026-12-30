# xwlib.py - SS Crosswords shared code: settings, puzzle sources, puzzle files, saves
# Shadowscope BBS (12-2026).  Python 3, standard library only.
import os, re, json, html, time, hmac, hashlib, datetime, configparser, urllib.request, urllib.parse, urllib.error
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
INI = os.path.join(HERE, 'ssxword.ini')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Shadowscope-BBS-SSCrosswords/1.0'

DEFAULT_INI = """; SS Crosswords settings
;
; The puzzles come from the sources below.  SS Crosswords does not ship with
; any puzzles: each sysop picks the source(s) for their own board.  Make sure
; your use of a puzzle source is allowed (personal / subscription terms) -
; see README.TXT for how to find and add a source.
;
; Built-in source names:
;   wapo_daily   The Washington Post daily crossword (Mon-Sat; 15x15)
;   wapo_sunday  The Washington Post Sunday crossword (21x21)
;   usa          USA Today daily crossword
;   url:<template>  any AcrossLite .puz file on the web, e.g.
;                url:https://example.com/puzzles/%Y%m%d.puz  (strftime codes)
;
; Each day the first source in the list that has a puzzle for that day wins.
; Nothing is downloaded until you fill these in, for example
;   daily  = usa
;   sunday = usa

[sources]
daily  =
sunday =

[archive]
; puzzles older than this many days are deleted at maintenance (0 = keep all)
keep_days = 0
; when maintenance runs, also fetch any missing puzzles from the last N days
backfill_days = 7

[door]
name = SS Crosswords

[interbbs]
; Share scores with other boards through an InterBBS score hub.
; Join once with:  python fetch.py --ibbs-join "Your BBS Name" "Your Handle"
; (that writes ibbs.json - keep it private, it is your board's key).
enabled = no
hub = https://games.shadowscope.org
"""


def settings():
    if not os.path.isfile(INI):
        with open(INI, 'w') as f:
            f.write(DEFAULT_INI)
    c = configparser.ConfigParser(interpolation=None)     # url: sources contain % codes
    c.read(INI)
    return c


def puzzle_dir():
    d = os.path.join(HERE, 'puzzles')
    os.makedirs(d, exist_ok=True)
    return d


def save_dir():
    d = os.path.join(HERE, 'saves')
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------ downloading --
def _get(url, timeout=30):
    r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout)
    return r.read()


def _clean(s):
    s = html.unescape(s or '')
    s = re.sub(r'<[^>]{0,200}>', '', s)
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    s = s.replace('\u2014', '--').replace('\u2013', '-').replace('\u2026', '...')
    return re.sub(r'\s+', ' ', s).strip()


def numbering(grid, w, h):
    """Standard crossword numbering. Returns across, down lists of
    (number, start index, length)."""
    across, down = [], []
    n = 0
    for i in range(w * h):
        if grid[i] == '.':
            continue
        r, c = divmod(i, w)
        a = (c == 0 or grid[i - 1] == '.') and c + 1 < w and grid[i + 1] != '.'
        d = (r == 0 or grid[i - w] == '.') and r + 1 < h and grid[i + w] != '.'
        if a or d:
            n += 1
        if a:
            L = 0
            while c + L < w and grid[i + L] != '.':
                L += 1
            across.append((n, i, L))
        if d:
            L = 0
            while r + L < h and grid[i + L * w] != '.':
                L += 1
            down.append((n, i, L))
    return across, down


def _build(date, source, title, author, copyright, notes, w, h, sol, clue_at, circles=(), rebus=None):
    """clue_at: {('A'|'D', start index): clue}.  Returns the puzzle dict."""
    grid = ''.join(c[0].upper() if c != '.' else '.' for c in sol)
    across, down = numbering(grid, w, h)
    A = [{'n': n, 'i': i, 'len': L, 'clue': clue_at.get(('A', i), '')} for n, i, L in across]
    D = [{'n': n, 'i': i, 'len': L, 'clue': clue_at.get(('D', i), '')} for n, i, L in down]
    missing = [x for x in A + D if not x['clue']]
    if missing:
        raise ValueError('%d clues did not line up with the grid' % len(missing))
    return {'date': date, 'source': source, 'title': title, 'author': author,
            'copyright': copyright, 'notes': notes, 'w': w, 'h': h, 'grid': grid,
            'circles': sorted(circles), 'rebus': rebus or {}, 'across': A, 'down': D}


def fetch_wapo(level, day):
    url = 'https://games-service-prod.site.aws.wapo.pub/crossword/levels/%s/%s' % (level, day.strftime('%Y/%m/%d'))
    b = _get(url)
    if not b.strip():
        raise ValueError('no puzzle')
    d = json.loads(b.decode('utf-8'))
    w = int(d['width'])
    cells = d['cells']
    h = len(cells) // w
    sol, circles, rebus = [], [], {}
    for i, c in enumerate(cells):
        a = (c.get('answer') or '').strip()
        if a:
            sol.append(a)
            if len(a) > 1:
                rebus[str(i)] = a.upper()
            if c.get('circle'):
                circles.append(i)
        else:
            sol.append('.')
    clue_at = {}
    for wd in d.get('words', []):
        idx = wd.get('indexes') or []
        if idx:
            clue_at[('A' if wd.get('direction', '').lower().startswith('a') else 'D', min(idx))] = _clean(wd.get('clue'))
    return _build(day.isoformat(), 'The Washington Post', _clean(d.get('title')), _clean(d.get('creator')),
                  _clean(d.get('copyright')), _clean(d.get('description')), w, h, sol, clue_at, circles, rebus)


def fetch_usa(day):
    url = 'http://picayune.uclick.com/comics/usaon/data/usaon%s-data.xml' % day.strftime('%y%m%d')
    b = _get(url).decode('utf-8-sig')
    x = ET.fromstring(b)
    v = lambda tag: urllib.parse.unquote((x.find(tag).get('v') if x.find(tag) is not None else '') or '')
    w, h = int(v('Width')), int(v('Height'))
    allans = v('AllAnswer')
    sol = ['.' if ch == '-' else ch for ch in allans]
    if len(sol) != w * h:
        raise ValueError('bad grid size')
    clue_at = {}
    for tag, dn in (('across', 'A'), ('down', 'D')):
        part = x.find(tag)
        if part is None:
            continue
        for e in part:
            clue_at[(dn, int(e.get('n')) - 1)] = _clean(urllib.parse.unquote(e.get('c') or ''))
    author = v('Author')
    if author.lower().startswith('by '):
        author = author[3:]
    return _build(day.isoformat(), 'USA Today', _clean(v('Title')), _clean(author), _clean(v('Copyright')),
                  '', w, h, sol, clue_at)


def parse_puz(b, day, source):
    """AcrossLite .puz (unscrambled)."""
    w, h = b[0x2C], b[0x2D]
    nclues = b[0x2E] | (b[0x2F] << 8)
    sol = b[0x34:0x34 + w * h].decode('latin-1')
    p = 0x34 + 2 * w * h
    parts = b[p:].split(b'\x00')
    s = [x.decode('latin-1') for x in parts]
    title, author, copyright = s[0], s[1], s[2]
    clues = s[3:3 + nclues]
    notes = s[3 + nclues] if len(s) > 3 + nclues else ''
    grid = ''.join('.' if ch in '.:' else ch for ch in sol)
    across, down = numbering(grid, w, h)
    order = sorted([(n, 0, i) for n, i, L in across] + [(n, 1, i) for n, i, L in down])
    clue_at = {}
    for k, (n, dr, i) in enumerate(order):
        if k < len(clues):
            clue_at[('A' if dr == 0 else 'D', i)] = _clean(clues[k])
    return _build(day.isoformat(), source, _clean(title), _clean(author), _clean(copyright), _clean(notes),
                  w, h, list(grid), clue_at)


def fetch(name, day):
    name = name.strip()
    if name == 'wapo_daily':
        return fetch_wapo('daily', day)
    if name == 'wapo_sunday':
        if day.isoweekday() != 7:
            raise ValueError('not Sunday')
        return fetch_wapo('sunday', day)
    if name == 'usa':
        return fetch_usa(day)
    if name.startswith('url:'):
        url = day.strftime(name[4:])
        return parse_puz(_get(url), day, urllib.parse.urlparse(url).netloc)
    raise ValueError('unknown source ' + name)


# ---------------------------------------------------------- puzzle files --
def puzzle_path(date):
    return os.path.join(puzzle_dir(), date + '.json')


def load_puzzle(date):
    with open(puzzle_path(date), encoding='utf-8') as f:
        return json.load(f)


def list_puzzles():
    out = []
    for fn in os.listdir(puzzle_dir()):
        if re.match(r'^\d{4}-\d\d-\d\d\.json$', fn):
            out.append(fn[:-5])
    return sorted(out, reverse=True)


def write_puzzle(p):
    tmp = puzzle_path(p['date']) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(p, f)
    os.replace(tmp, puzzle_path(p['date']))


# ------------------------------------------------------------------ saves --
def _save_file(user):
    return os.path.join(save_dir(), '%s.json' % re.sub(r'[^0-9A-Za-z_]', '_', str(user)))


def load_saves(user):
    try:
        with open(_save_file(user), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def write_saves(user, data):
    p = _save_file(user)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(p + '.tmp', p)


# ------------------------------------------------------------ scoreboard --
def _names_file():
    return os.path.join(save_dir(), 'names.json')


def load_names():
    try:
        with open(_names_file(), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def record_name(user, handle):
    """Remember the caller's handle for the scoreboard (save files are
    named by user number)."""
    n = load_names()
    if n.get(str(user)) == handle.replace('|', ''):
        return
    handle = handle.replace('|', '')
    n[str(user)] = handle
    p = _names_file()
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(n, f)
    os.replace(p + '.tmp', p)


def all_saves():
    out = {}
    d = save_dir()
    for fn in os.listdir(d):
        if fn.endswith('.json') and fn != 'names.json':
            try:
                with open(os.path.join(d, fn), encoding='utf-8') as f:
                    out[fn[:-5]] = json.load(f)
            except Exception:
                pass
    return out


# --------------------------------------------------------------- interbbs --
GAME = 'ssxword'
IBBS_KEY = os.path.join(HERE, 'ibbs.json')


def ibbs_on():
    c = settings()
    return c.getboolean('interbbs', 'enabled', fallback=False) and os.path.isfile(IBBS_KEY)


def ibbs_hub():
    return settings().get('interbbs', 'hub', fallback='https://games.shadowscope.org').rstrip('/')


def _ibbs_key():
    with open(IBBS_KEY, encoding='utf-8') as f:
        return json.load(f)


def _http(method, path, body=None, headers=None, timeout=8):
    req = urllib.request.Request(ibbs_hub() + path, data=body, method=method,
                                 headers=dict({'User-Agent': UA, 'Content-Type': 'application/json'}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode('utf-8')).get('error', '')
        except Exception:
            msg = ''
        raise RuntimeError('hub said %s %s' % (e.code, msg))


def puzzle_id(date, p=None):
    """Same day on two boards may be different puzzles (each sysop picks
    sources), so InterBBS scores are kept per day AND source."""
    if p is None:
        try:
            p = load_puzzle(date)
        except Exception:
            p = {}
    src = p.get('source_key') or p.get('source') or ''
    src = re.sub(r'[^a-z0-9_]', '', src.split(':')[0].lower().replace(' ', '_'))[:24]
    return date + (':' + src if src else '')


def ibbs_join(bbs, sysop):
    r = _http('POST', '/v1/enroll', json.dumps({'bbs': bbs, 'sysop': sysop}).encode())
    with open(IBBS_KEY, 'w', encoding='utf-8') as f:
        json.dump({'bbs_id': r['bbs_id'], 'secret': r['secret'], 'bbs': bbs}, f)
    return r


def score_rows(users=None, days=30):
    """This board's progress rows for the hub: every player (or just
    users) and every puzzle touched in the last `days` days."""
    names = load_names()
    cut = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    pids = {}
    rows = []
    for user, sv in all_saves().items():
        if users is not None and str(user) not in [str(u) for u in users]:
            continue
        name = names.get(str(user))
        if not name:
            continue
        for d, s in sv.items():
            if not isinstance(s, dict) or d < cut:
                continue
            f = s.get('fill', '')
            tot = sum(1 for c in f if c != '.')
            got = sum(1 for c in f if c not in '. ')
            done = bool(s.get('done'))
            if not done and not got:
                continue
            if d not in pids:
                pids[d] = puzzle_id(d)
            rows.append({'date': pids[d], 'player': name, 'pct': 100 if done else 100 * got // max(1, tot),
                         'secs': int(s.get('secs', 0)), 'done': done, 'reveals': len(s.get('revealed', []))})
    return rows


def ibbs_send(users=None, days=30):
    """Send scores to the hub (signed).  Returns the number stored."""
    k = _ibbs_key()
    rows = score_rows(users, days)
    total = 0
    for i in range(0, len(rows), 250):
        body = json.dumps({'game': GAME, 'scores': rows[i:i + 250]}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(k['secret'].encode(), ts.encode() + b'\n' + body, hashlib.sha256).hexdigest()
        r = _http('POST', '/v1/scores', body, {'X-BBS-Id': str(k['bbs_id']), 'X-Time': ts, 'X-Sig': sig})
        total += r.get('stored', 0)
    return total


def _cache_dir():
    d = os.path.join(HERE, 'ibbs_cache')
    os.makedirs(d, exist_ok=True)
    return d


def ibbs_board(pid, timeout=6):
    """InterBBS rows for one puzzle, and whether they are live (False =
    the hub could not be reached and this is the last saved copy)."""
    fn = os.path.join(_cache_dir(), re.sub(r'[^0-9A-Za-z_-]', '_', pid) + '.json')
    try:
        r = _http('GET', '/v1/board?' + urllib.parse.urlencode({'game': GAME, 'date': pid}), timeout=timeout)
        with open(fn + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(r, f)
        os.replace(fn + '.tmp', fn)
        return r.get('rows', []), True
    except Exception:
        try:
            with open(fn, encoding='utf-8') as f:
                return json.load(f).get('rows', []), False
        except Exception:
            return None, False
