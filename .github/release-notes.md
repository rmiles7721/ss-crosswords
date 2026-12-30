Test release for a few boards. Needs a BBS on Windows and Python 3.8 or newer.

**New in 1.1.0:** SS Crosswords now runs on boards other than Mystic. It reads a DOOR32.SYS drop file, and also DOOR.SYS or DORINFOx.DEF on boards that pass the caller through standard input and output. When the time left in the drop file runs out, the puzzle is saved and the caller goes back to the BBS.

Tested on Mystic 1.12 A49 and Synchronet 3.21e. Other boards that write DOOR32.SYS with the caller's socket handle should work but have not been tried, so please report back.

**Already running it on Mystic?** Keep your menu command; nothing about it changed, and your settings, saves and scores are not affected. You only need this version if you want DOOR32.SYS. To update, copy `ssxword.py` and `xwdoor.py` into your `pydoors` folder.

1. Download the `ss-crosswords` zip below and unzip it into your doors folder.
2. Follow `ssxword/README.TXT`. Choose a puzzle source in `ssxword.ini` first; none is switched on.
3. To share scores, join the InterBBS hub with the one command in that file. Your scores show after the hub's sysop approves your board.
