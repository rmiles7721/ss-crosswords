# SS Crosswords

A daily crossword door for BBSes on Windows, from Shadowscope BBS. It runs on Mystic, and on other boards that write a DOOR32.SYS drop file. Full-screen ANSI in 16 colors, 256 colors or true color (each caller picks), a growing puzzle archive, saved progress, a scoreboard, and an optional InterBBS scoreboard shared with other boards.

## Get it

Download the zip from [Releases](../../releases) and follow [ssxword/README.TXT](ssxword/README.TXT). You need a BBS on Windows and Python 3.8 or newer; there are no other packages to install.

## Which boards

| Board | How it starts | Tested |
|---|---|---|
| Mystic 1.12 A49 | its own command line, or DOOR32.SYS | yes |
| Synchronet 3.21e | DOOR32.SYS by socket, or DOOR32.SYS, DOOR.SYS and DORINFOx.DEF by standard I/O | yes |
| Others that write DOOR32.SYS with a socket handle | DOOR32.SYS | not yet; please report back |

DOOR.SYS and DORINFOx.DEF do not say how to reach the caller, so they only work where the BBS passes the caller through standard input and output. FOSSIL, serial ports and DOS are not supported.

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

- `pydoors/`: the door (`ssxword.py`), its launcher (`run.py`), the drop file launcher for boards other than Mystic (`xwdoor.py`) and the caller connection code (`ssdoor.py`)
- `ssxword/`: settings, puzzle download and score code

All of it uses only Python's standard library.

## License

SS Crosswords is open source under the [MIT License](LICENSE). The license covers the door, not the puzzles it downloads.
