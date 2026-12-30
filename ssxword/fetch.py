# fetch.py - SS Crosswords nightly maintenance
#   python fetch.py            today + any missing days in the backfill window
#   python fetch.py 2026-12-19 one day
#   python fetch.py --ibbs-join "BBS Name" "Sysop"   join the InterBBS hub (once)
#   python fetch.py --ibbs-send                      send scores to the hub now
# Puzzles are kept in puzzles\YYYY-MM-DD.json (the archive).  Log: fetch.log
import sys, os, datetime, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xwlib

LOG = os.path.join(xwlib.HERE, 'fetch.log')


def log(s):
    line = '%s %s' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), s)
    print(line)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def get_day(cfg, day):
    key = 'sunday' if day.isoweekday() == 7 else 'daily'
    names = [n.strip() for n in cfg.get('sources', key, fallback='').split(',') if n.strip()]
    for n in names:
        try:
            p = xwlib.fetch(n, day)
            p['source_key'] = n
            xwlib.write_puzzle(p)
            log('%s %s OK: %s (%dx%d) by %s' % (day, n, p['title'], p['w'], p['h'], p['author']))
            return True
        except Exception as e:
            log('%s %s: %s' % (day, n, e))
    log('%s no puzzle from any source' % day)
    return False


def ibbs_send():
    if not xwlib.ibbs_on():
        return
    try:
        n = xwlib.ibbs_send(days=30)
        log('InterBBS: %d score rows sent to %s' % (n, xwlib.ibbs_hub()))
    except Exception as e:
        log('InterBBS send failed: %s' % e)


def main():
    cfg = xwlib.settings()
    if len(sys.argv) > 1 and sys.argv[1] == '--ibbs-join':
        if len(sys.argv) < 3:
            print('usage: python fetch.py --ibbs-join "Your BBS Name" "Your Handle"')
            return
        if os.path.isfile(xwlib.IBBS_KEY):
            print('ibbs.json already exists - this board has joined.  Delete it only if you mean to join again.')
            return
        r = xwlib.ibbs_join(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else '')
        log('InterBBS: joined %s as board %s (%s)' % (xwlib.ibbs_hub(), r.get('bbs_id'), r.get('status')))
        print(r.get('note', ''))
        print('Now set  enabled = yes  under [interbbs] in ssxword.ini.')
        return
    if len(sys.argv) > 1 and sys.argv[1] == '--ibbs-send':
        ibbs_send()
        return
    if len(sys.argv) > 1:
        get_day(cfg, datetime.date.fromisoformat(sys.argv[1]))
        return
    today = datetime.date.today()
    back = cfg.getint('archive', 'backfill_days', fallback=7)
    have = set(xwlib.list_puzzles())
    for k in range(back, -1, -1):
        d = today - datetime.timedelta(days=k)
        if d.isoformat() not in have:
            get_day(cfg, d)
    keep = cfg.getint('archive', 'keep_days', fallback=0)
    if keep > 0:
        cut = (today - datetime.timedelta(days=keep)).isoformat()
        for d in xwlib.list_puzzles():
            if d < cut:
                os.remove(xwlib.puzzle_path(d))
                log('%s removed (older than %d days)' % (d, keep))
    ibbs_send()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        log('ERROR\n' + traceback.format_exc())
