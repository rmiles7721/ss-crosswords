# SS Crosswords

A daily crossword door for Mystic BBS on Windows, from Shadowscope BBS. Full-screen ANSI, a growing puzzle archive, saved progress, a scoreboard, and an optional InterBBS scoreboard shared with other boards.

This is a test release for a few boards.

## Get it

Download the zip from [Releases](../../releases) and follow [ssxword/README.TXT](ssxword/README.TXT). You need Mystic for Windows and Python 3.8 or newer; there are no other packages to install.

## Choose a puzzle source first

No puzzles are included and no source is switched on. Each sysop picks one in `ssxword.ini`. The puzzles belong to their authors and publishers, so check that your source allows the way you use it.

## InterBBS scores

Already joined with Gray Haven? Copy its `ibbs.json` into the `ssxword` folder instead of joining again, then set `enabled = yes` as below. One key serves every game.

Joining is one command, run in the `ssxword` folder:

```
python fetch.py --ibbs-join "Your BBS Name" "Your Handle"
```

It saves your board's own private key as `ibbs.json`. Never post that file. Then set `enabled = yes` under `[interbbs]` in `ssxword.ini`. Your scores show once the hub's sysop approves your board, so tell Captain Obvious you joined by leaving a message on bbs.shadowscope.com.

## What is here

- `pydoors/`: the door (`ssxword.py`), its launcher (`run.py`) and the caller connection code (`ssdoor.py`)
- `ssxword/`: settings, puzzle download and score code

All of it uses only Python's standard library.
