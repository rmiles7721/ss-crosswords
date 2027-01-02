SS Crosswords 1.2.0 - a daily crossword door for BBSes on Windows
Shadowscope BBS (bbs.shadowscope.com), January 2027
====================================================================

A full-screen, colourful crossword door.  A new puzzle is fetched every
night and every puzzle is kept, so callers can play any day from the
archive.  Progress saves as the caller types.  Scores can be shared with
other boards on an InterBBS scoreboard.

NEEDS
  A BBS on Windows, Python 3.8 or newer (python.org, tick "Add python.exe
  to PATH"), and callers with an 80-column ANSI terminal.  Nothing else
  to install.

TESTED ON
  Mystic 1.12 A49      Mystic's own command line, and DOOR32.SYS
  Synchronet 3.21e     DOOR32.SYS by socket (use this one), and
                       DOOR32.SYS, DOOR.SYS and DORINFOx.DEF by standard I/O
  Any other board that writes DOOR32.SYS with the caller's socket handle in
  it should work, but nobody has tried it yet.  Please say how it goes,
  in a message on bbs.shadowscope.com.
  Not tested: SSH callers, and any BBS on Linux.

INSTALL
  1. Unzip so the two folders sit side by side, for example
        C:\BBS\DOORS\PYDOORS     run.py, ssdoor.py, ssxword.py, xwdoor.py
        C:\BBS\DOORS\SSXWORD     xwlib.py, fetch.py, ssxword.ini
     The BBS needs write access to both.
  2. Pick your puzzle source in ssxword.ini (see PUZZLE SOURCES).
  3. Get the first puzzles (today and the last 7 days):
        python C:\BBS\DOORS\SSXWORD\fetch.py
     It prints what it downloaded and keeps a log in fetch.log.
  4. Run that same command every night from an event or your maint batch.
  5. Add the door to your BBS: the next section for Mystic, the one after
     it for every other board.

SETUP ON MYSTIC
     Add a menu command:
        Command  D3  (Exec DOOR32 program)
        Data     python C:\BBS\DOORS\PYDOORS\run.py ssxword %0 default %# %U
     %0 is the caller's connection, %# the permanent user number (names
     the save file) and %U the handle.  Use D3, not DS: on
     Shadowscope, Mystic crashed when this door ended under DS.
     Updating from 1.0?  Keep the command you have; nothing changed.

SETUP ON OTHER BOARDS (DOOR32.SYS)
  Have your BBS write a DOOR32.SYS drop file and run
        python C:\BBS\DOORS\PYDOORS\xwdoor.py <path to DOOR32.SYS>
  Give the full path, or just the folder DOOR32.SYS is in.  Each node needs
  its own drop file, so use your BBS's code for the node's path.  Run python
  directly and not from a batch file.

  Synchronet: in SCFG, External Programs, Online Programs, add a program:
        Command Line               python C:\BBS\DOORS\PYDOORS\xwdoor.py %f
        Multiple Concurrent Users  Yes
        I/O Method                 Socket
        Native Executable          Yes
        BBS Drop File Type         DOOR32.SYS
        Place Drop File In         Node Directory
     Keep the command line under 100 characters; Synchronet 3.21 cuts off
     a longer one and the door then does not start.

  OLDER DROP FILES.  DOOR.SYS and DORINFOx.DEF say who the caller is but not
  how to reach them.  They work only if your BBS can pass the caller through
  standard input and output ("Standard" I/O in Synchronet, with Native
  Executable = Yes and no echo).  Give the full path:
        python C:\BBS\DOORS\PYDOORS\xwdoor.py <path to DOOR.SYS>
  If your BBS has a code for the socket handle, put it after the path
  and standard I/O is not needed.
  They do not work through a FOSSIL driver, a serial port or DOS.

  GOOD TO KNOW
  - Saves are named by the user number in DOOR32.SYS (line 5) or DOOR.SYS
    (line 26).  DORINFOx.DEF has no number, so saves go by name.  Pick one
    kind of drop file and stay with it, or callers may lose their place.
  - The name in the drop file is shown on the scoreboards, and is sent to
    the InterBBS hub if you join.  DORINFOx.DEF often holds real names;
    set your BBS to write handles there, or use DOOR32.SYS.
  - The door keeps to the caller's time left (DOOR32.SYS line 9, DOOR.SYS
    line 19, DORINFOx.DEF line 12, in minutes).  When it runs out the caller
    is told, the puzzle is saved and they go back to the BBS.  0 counts as
    one minute.  No number there, or one below 0, means no limit.
    WWIV writes seconds in DOOR32.SYS, so its limit comes out too long.
    Mystic's own command line passes no time, so nothing is limited there.
  - A local log-in at the BBS computer itself cannot play.
  - The caller comes straight back to the menu?  Look in pydoors.log in
    PYDOORS; it says what was wrong with the drop file.

COLORS
  The first time a caller plays, the door shows samples and asks which
  colors their terminal can show:
        A  16 colors     every ANSI terminal; the screens are as before
        B  256 colors    the crossword as paper, with clue numbers in the
        C  True color    empty squares of puzzles up to 15 squares wide
  The answer is kept, and Colors on the menu changes it.  There is nothing
  for the sysop to set.  B and C use the codes ESC[38;5;n and
  ESC[38;2;r;g;b, which the BBS must pass on unchanged.
  Updating?  Only SSXWORD.PY in PYDOORS changed.  Settings, saves and
  scores stay as they are, and you can go back to the old file any time.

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
  colors\       one small file per caller: the colors they picked
  ibbs_cache\   last InterBBS boards seen
  fetch.log     what the nightly run did
  pydoors.log (in PYDOORS) is only made if the door hits an error.

KEYS IN THE DOOR
  arrows move, Space turns Across/Down, Tab/Enter/PgDn next word,
  Shift-Tab/PgUp previous word, Home/End word start/end,
  Backspace/Del erase,
  ! check (wrong squares red), # reveal a letter, ? help,
  / or Esc save and leave
