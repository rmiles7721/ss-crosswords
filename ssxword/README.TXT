SS Crosswords 1.0.1 - a daily crossword door for Mystic BBS (Windows)
Shadowscope BBS (bbs.shadowscope.com), December 2026
====================================================================

A full-screen, colourful crossword door.  A new puzzle is fetched every
night and every puzzle is kept, so callers can play any day from the
archive.  Progress saves as the caller types.  Scores can be shared with
other boards on an InterBBS scoreboard.

NEEDS
  Mystic BBS for Windows, Python 3.8 or newer (python.org, tick "Add
  python.exe to PATH"), and callers with an 80-column ANSI terminal.
  Nothing else to install.  Only tested on Mystic for Windows.

INSTALL
  1. Unzip so the two folders sit side by side, for example
        C:\BBS\DOORS\PYDOORS     run.py, ssdoor.py, ssxword.py
        C:\BBS\DOORS\SSXWORD     xwlib.py, fetch.py, ssxword.ini
     Mystic needs write access to both.
  2. Pick your puzzle source in ssxword.ini (next section).
  3. Get the first puzzles (today and the last 7 days):
        python C:\BBS\DOORS\SSXWORD\fetch.py
     It prints what it downloaded and keeps a log in fetch.log.
  4. Run that same command every night from an event or your maint batch.
  5. Add a menu command in Mystic:
        Command  D3  (Exec DOOR32 program)
        Data     python C:\BBS\DOORS\PYDOORS\run.py ssxword %0 default %# %U
     %0 is the caller's connection, %# the permanent user number (names
     the save file) and %U the handle.  Use D3, not DS: on
     Shadowscope, Mystic crashed when this door ended under DS.

PUZZLE SOURCES - PLEASE READ
  No puzzles come with this door, and no source is switched on.  Fill in
  both lines under [sources] in ssxword.ini.  The first source that has a
  puzzle for the day is used.  Example:
        daily  = usa
        sunday = usa
  Names you can use, separated by commas:
    wapo_daily   The Washington Post daily crossword
    wapo_sunday  The Washington Post Sunday crossword (21x21)
    usa          USA Today daily crossword
    url:<template>  any AcrossLite .puz on the web, with strftime codes,
                 e.g. url:https://example.com/xw/%Y%m%d.puz
  The puzzles belong to their authors and publishers.  The first three are
  read from web feeds the publishers' own pages use.  Nobody has cleared
  them for use on a BBS, and they may change or close.  It is up to you,
  the sysop, to make sure the source you pick allows the way you use it.

INTERBBS SCORES (nothing is sent until you join)
  ALREADY JOINED WITH GRAY HAVEN?  Don't join again; one key serves every
  game.  Copy ibbs.json from its folder into SSXWORD, skip step 1, and do
  steps 2 to 4.  If your board is already approved, skip step 3 too.

  1. In the SSXWORD folder, run this once with your own names:
        python fetch.py --ibbs-join "Your BBS Name" "Your Handle"
     The hub gives your board its own number and private key, saved as
     ibbs.json.  Keep that file private and don't copy it to another board.
  2. In ssxword.ini under [interbbs], set   enabled = yes
  3. Tell the hub's sysop, Captain Obvious, that you joined: leave a message
     on bbs.shadowscope.com.
     Your scores are kept but hidden until your board is approved.
  4. Send now to test:   python fetch.py --ibbs-send
     fetch.log should say how many score rows were sent.
  Sent for each player: handle, puzzle, percent done, time, solved or not,
  and letters revealed.  Scores go out after each game and every night.
  Callers press Tab on the Scoreboard for the InterBBS board.  Only
  players who did the same puzzle (same day AND same source) are ranked
  together, so agree on a source with the other boards.
  "that board name is already enrolled": use another name, or ask the hub's
  sysop.  To stop sharing, set   enabled = no

FILES IT MAKES (in SSXWORD)
  puzzles\      the archive: one YYYY-MM-DD.json per day
  saves\        one file per caller, and names.json with their handles
  ibbs_cache\   last InterBBS boards seen
  fetch.log     what the nightly run did
  pydoors.log (in PYDOORS) is only made if the door hits an error.

KEYS IN THE DOOR
  arrows move, Space turns Across/Down, Tab/Enter/PgDn next word,
  Shift-Tab/PgUp previous word, Home/End word start/end,
  Backspace/Del erase,
  ! check (wrong squares red), # reveal a letter, ? help,
  / or Esc save and leave
