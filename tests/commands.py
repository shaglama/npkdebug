#!/usr/bin/env python3
"""Asks gdb and npkdebug the same small things and compares every word, errors too (AT-08).

    tests/commands.py [--tool PROGRAM] [--all] [--only WORD,...] [names|settings|lines|talks|typed|ways|narrow|libraries|beginnings|calls|threads|cores|strings|kept]

names      what each beginning of each command's name means, about three thousand of them, by `help`
settings   what each setting says at the start, takes and refuses, and says then
lines      the rows of LINES below, each in one run
talks      long talks about values, types, memory and places to stop (tests/talks.py), each in one run
typed      the same talks as somebody would type them, on a screen of 80 columns: more is said then, and long lines break
ways       280 commands that are typed, and that stand in a command of the user's, where less is said and nothing is asked
narrow     long lines on screens of many widths
libraries  what npkdebug says of containers, with the C++ library of GCC and with that of LLVM
beginnings the files with settings that are read at the start
calls      540 functions with random parameters, called at -O0 and -O2 (tests/calls.py)
threads    programs whose threads come and go, 80 times
cores      core files that gdb, npkdebug and the kernel wrote, each read by both, and damaged ones
strings    800 texts made at random, with runs, UTF-8 and bytes that are no characters
kept       the talks about recordings, where the recording goes into a file and out of it again before the first step back

With --only just those talks are had that have one of the WORDs in their names.

The cases are for people to read, and an error there is in words of one's own. Here the words count. Where npkdebug says
something else on purpose, it's named below with the reason.
"""
import argparse
import concurrent.futures
import contextlib
import ctypes
import itertools
import os
import pathlib
import pty
import random
import re
import signal
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import threading as threading_
import time
import tty

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "cases"))
import harness  # noqa: E402
import run  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import calls as calls_  # noqa: E402
import talks as talks_  # noqa: E402

NAMES = (harness.ROOT / "src/cmd/gdb_names.npk").read_text()
ENV = dict(os.environ, TERM="xterm-256color", LC_ALL="C.UTF-8", EDITOR="echo EDIT")


def table(name):
    part = NAMES[NAMES.index(f"]:{name} = ["):]
    return re.findall(r'^    "((?:[^"\\]|\\.)*)",?$', part[:part.index("\n];")], re.M)


def ask(tool, commands, program=(), folder="/", size=250):
    """What's said to each of the commands. What stands behind <<< are the answers to what a command asks, with a | between them."""
    def some(part):
        part, answers = zip(*((c.split(" <<< ") + [None])[:2] for c in part))
        typed = "".join(a.replace("|", "\n") + "\n" for a in answers if a is not None)
        words = [*tool, "-q", "-nx", "-batch"]
        for i, c in enumerate(part):
            words += ["-ex", f"echo @@{i}@@\\n", "-ex", c]
        try:
            said = subprocess.run([*words, *program], input=typed, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                                  env=ENV, cwd=folder, timeout=400).stdout      # gdb alone takes 90 seconds for some
        except subprocess.TimeoutExpired as late:
            said = (late.stdout or b"").decode(errors="replace") + f"(no end after 400 seconds: {' '.join(tool)})"
        parts = re.split(r"@@(\d+)@@\n", said)
        out = dict(zip(parts[1::2], parts[2::2]))
        return [out.get(str(i), "(nothing)") for i in range(len(part))]

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return [x for part in pool.map(some, [commands[i:i + size] for i in range(0, len(commands), size)]) for x in part]


def compared(ours, commands, names, allowed=lambda command, theirs, ours: False, **more):
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        theirs, mine = pool.map(lambda t: ask(t, commands, **more), (run.GDB, ours))
    return len(commands), [(n, x, y) for n, c, x, y in zip(names, commands, theirs, mine) if x != y and not allowed(c, x, y)]


# --- names --------------------------------------------------------------------------------------------------------------

# `help` counts gdb's classes of commands too, and what's typed as a command doesn't
CLASSES = {"al", "ali", "alia", "fil", "ru", "te"}


def names(ours):
    beginnings = set()
    for row in table("COMMANDS"):
        if row.startswith("pipe,") or row.endswith(" own"):
            continue
        for name in row.split("|", 1)[0].replace("~", "").split(","):
            head, _, last = name.rpartition(" ")
            if head.split(" ")[0] == "maintenance" or name in ("!",):
                continue
            beginnings |= {(head + " " if head else "") + last[:k] for k in range(1, len(last) + 1)}

    def first(text):
        """What it is: unclear or unknown, in gdb's words, or a command."""
        line = text.split("\n")[0]
        return line if re.match("Ambiguous|Undefined", line) else "a command"

    def allowed(command, theirs, ours):
        # What's left out says so, and names only what isn't
        return first(theirs) == first(ours) or command[5:] in CLASSES or ours.startswith("npkdebug doesn't have")

    beginnings = sorted(beginnings)
    return compared(ours, ["help " + b for b in beginnings], beginnings, allowed)


# --- settings ------------------------------------------------------------------------------------------------------------

# Set in this test, or gdb's words depend on where it runs or on what belongs to a later package
NOT_ASKED = re.compile(r"(args|language|environment|prompt|extended-prompt|logging .*|style enabled|width|height|debug-file-directory|history .*|cwd|sysroot|data-directory|interactive-mode"
                       r"|remote .*|radix|.*charset|architecture|osabi|agent|directories|exec-direction|range-stepping|substitute-path"
                       r"|trace-.*|record .*|auto-load .*|tui .*|breakpoint condition-evaluation)$")
VALUES = {
    "Switch": ["on", "off", "1", "0", "yes", "no", "enable", "disable", "", "x", "o"], "Tri": ["on", "off", "auto", "1", "0", "-1", "a", "au", "yes", "nosuch", ""],
    "Count": ["5", "1", "0", "unlimited", "-1", "-7", "x", "u", "3000000000", ""], "Number": ["5", "0", "-1", "-3", "x", ""], "Text": ["abc"],
    "Colour": ["red", "none", "7", "300", "x", "bl", "r", "#12", "-1", ""],
}


def settings(ours):
    commands = []
    for row in table("SETTINGS"):
        name, kind, _, takes, *_ = row.split("|")
        if NOT_ASKED.match(name):
            continue
        commands.append(f"show {name}")
        for value in VALUES.get(kind) or takes.split(" ") + ["nosuch", ""]:
            commands += [f"set {name} {value}".rstrip(), f"show {name}"]
    return compared(ours, commands, commands)


# --- lines ---------------------------------------------------------------------------------------------------------------

LINES = """
source nested ;; echo still\\n
source joined
source
source nothing
info nosuch x ;; nosuch x ;; show nosuch x ;; show nosuch ;; in ;; a ;; info t ;; %x ;; p5 ;; 123 ;; +5 ;; >x ;; kill x ;; delete b ;; frame a ;; skip f ;; tui x ;; layout x
info symbol ;; info symbol 0x401176 ;; x/4xb ;; info symbol nosuch
cd sub ;; pwd ;; pwd x ;; cd x y ;; cd /tmp ;; pwd
shell exit 3 ;; !echo hi ;; shell
echo ;; echo   two  blanks   ;; echo a\\ ;; echo b\\061\\\\x\\"\\n ;; echo \\351\\303\\251\\n ;; echo c \\ ;; echo d\\ e\\n ;; echo \\t\\a\\e[0m\\n ;; echo \\8\\400\\n
show environment NOSUCH ;; set environment A = b c ;; show environment A ;; set environment A=b=c ;; show environment A ;; set environment A b=c ;; show environment A ;; unset environment A ;; show environment A ;; set environment
set args a b ;; show args ;; set args ;; show args
set ;; set confirm ;; show confirm ;; with confirm off -- show confirm ;; show confirm ;; with confirm x -- show confirm ;; with ;; with confirm ;; with nosuch 1 -- pwd
info b ;; info b 3 ;; info registers ;; backtrace ;; run ;; continue ;; kill ;; delete 5
file nothing ;; file sub ;; symbol-file nothing ;; exec-file nothing ;; add-symbol-file ;; file text ;; symbol-file text
fil nothing ;; breakp nosuch ;; stat ;; inte ;; fi ;; star ;; ste ;; de ;; co ;; info fr ;; maint info s ;; sh ;; pr ;; us ;; sta ;; con
alias ;; alias zz ;; alias zz = nosuch ;; alias p = print ;; alias set zz = set print elements ;; alias a b = print ;; alias zz yy = info files ;; alias 9x! = print ;; alias print = echo
alias spe = set print elements ;; spe 5 ;; show print elements ;; alias zz = info symbol ;; zz 0 ;; complete z ;; alias yy = zz ;; yy 0 ;; alias info zz = info symbol ;; info zz 0 ;; complete info z
alias -a zz = echo ;; complete z ;; zz a b\\n ;; alias zz = pwd ;; z ;; alias hi = echo hi ;; hi you\\n ;; alias -- s4=x/4xb ;; s4 0x10
complete info sh ;; complete set pri ;; complete show print ele ;; complete set confirm o ;; complete set confirm  ;; complete set follow-fork-mode  ;; complete set print elements  ;; complete undis ;; complete unset en ;; complete show ver ;; complete nosuch
complete file al ;; complete file  ;; complete cd s ;; complete run al ;; complete shell al ;; complete echo a ;; complete delete  ;; complete info frame  ;; complete set print ma
show language ;; set language c ;; show language ;; set language nosuch ;; set language ;; set language c++ ;; show language
@ calls
info symbol main ;; info symbol 0x40117a ;; info symbol 0 ;; info symbol nosuch ;; info files ;; symbol-file ;; info files
file ;; info files ;; info symbol main
exec-file ;; info files ;; info symbol main ;; run
x/8xb main ;; x/4xb 0 ;; x/4xb 0x404028 ;; x/16xb 0x404018
complete info registers ri ;; complete x/4xb tot ;; complete print total+le ;; complete info symbol to ;; complete break le ;; complete b le ;; complete tb le ;; complete set var to ;; complete frame function le ;; complete info scope le ;; complete until le ;; complete print tot
alias s8 = x/8xb ;; s8 main
@ calls-stripped
info symbol main ;; info files
@ calls
list
list ;; list ;; list ;; list
list leaf ;; list ;; list - ;; list -
list 40, ;; list ;; list
list 1 ;; list -
list 5 ;; list 5 ;; list 1 ;; list
list ,20 ;; list ;; list -
list +
list -
list 5,3 ;; list 3,3 ;; list calls.c:leaf ;; list leaf,+2 ;; list 10,+2
list , ;; list 8 9 ;; list nosuch.c:3 ;; list calls.c:nosuch ;; list nosuch
list *leaf ;; list *0x401181 ;; list *0x10
list 100 ;; list ;; list 44 ;; list
list calls.c:5,6 ;; list down ;; list leaf,down ;; list 20,22 ;; list programs/calls.c:3 ;; list 'calls.c':3 ;; list "calls.c:3"
set listsize 3 ;; list 20 ;; list ;; list - ;; set listsize unlimited ;; list 40 ;; set listsize 0 ;; list 3
info line ;; info line 100 ;; info line *0x401180 ;; info line *0x401181 ;; info line *0x10 ;; info line 1 ;; info line 7 ;; info line 8 ;; info line nosuch
info line 22 ;; info line ;; info line main ;; info line ;; info line calls.c:21 ;; info line leaf ;; info line +1
info source ;; list 1,1 ;; info source
search nosuch( ;; search ^int ;; search ;; reverse-search ^int ;; search [ ;; list 44 ;; search int ;; reverse-search int ;; list
list 1,1 ;; search ^}. ;; search ^}[^x] ;; search ^}\\W ;; search ^}$ ;; search ^}[[:space:]]
list 1,2 ;; search struct large ;; forward-search leaf ;; reverse-search include
directory /tmp:/usr ;; show directories ;; directory ;; show directories ;; directory nosuch ;; show directories ;; set directories /a:/b ;; show directories ;; directory /tmp ;; show directories
unset substitute-path /x ;; set substitute-path a b ;; set substitute-path a c ;; show substitute-path ;; show substitute-path a ;; unset substitute-path a ;; show substitute-path ;; set substitute-path x ;; unset substitute-path x y ;; set substitute-path
@ parts
@ parts
list helper ;; list parts_one.c:helper,+1 ;; info line 5 ;; list parts.h:13 ;; info source ;; list parts_two.c:3,4 ;; list 5,6 ;; list helper,3 ;; list 1,helper ;; info line 9 ;; info line parts_two.c:9
list in_a_header ;; list counter ;; info line parts.c:8 ;; info line one ;; info line main ;; list -5 ;; list +5 ;; list -3 ;; list +2
@ calls-symbols
list ;; list leaf ;; info line leaf ;; info line 5 ;; info source ;; list nosuch
""".strip().split("\n")
FILES = {"nested": "echo out\\n\nsource inner\necho never\\n\n", "inner": "echo in\\n\n\nnosuch\n", "joined": "echo one \\\ntwo\\n\n  # a comment\n   echo three\\n\n", "text": "no program\n",
         "alpha": "", "alps": "", "beta": "", "sub/inside": ""}


def lines(ours):
    program, rows = (), []
    for line in LINES:
        if line.startswith("@ "):
            program = (str(harness.build(line[2:])),)
        else:
            rows.append((program, line))
    wrong, asked = [], 0
    with tempfile.TemporaryDirectory() as folder, concurrent.futures.ThreadPoolExecutor(6) as pool:
        for name, text in FILES.items():
            path = pathlib.Path(folder, name)
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        for n, bad in pool.map(lambda r: compared(ours, r[1].split(" ;; "), r[1].split(" ;; "), program=r[0], folder=folder), rows):
            asked += n
            wrong += bad
    return asked, wrong


QUESTION = r"\[y/n\]: |field number of choice: |you want to explore in '.*?': |Press enter to return to \w+ \w+: "


WRITES = re.compile("files of memory|logging")


CUT = []            # talks that gdb couldn't have to their end


def up_to(name, theirs):
    """How many answers count. Where gdb's recorder meets an instruction that it doesn't know, which the C library may have for newer processors, gdb stands elsewhere from there on."""
    n = next((i for i, t in enumerate(theirs) if re.search(r"Process\s+record\s+does\s+not\s+support\s+(VEX\s+)?instruction", t)), len(theirs))
    if n < len(theirs):
        CUT.append(name)
    return n


def talks(ours):
    def one(name):
        program, talk = talks_.TALKS[name]
        commands = [*talks_.SETUP, *talk()]
        def told(tool):
            # Some write files, and other tests may be at the same talk just now
            with tempfile.TemporaryDirectory(prefix="npkdebug-talk-") if WRITES.match(name) else contextlib.nullcontext(harness.SOURCES) as folder:
                answers = ask(tool, commands, program=(str(harness.build(program)),), folder=str(folder), size=len(commands))
            return [talks_.plain(re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern})\n", "", t)) for t in answers]

        allowed = [p for p, _ in [*talks_.ALLOWED, *talks_.ALLOWED_IN.get(name, [])]]
        def differ():
            return [i for i, c in enumerate(commands[:up_to(name, theirs)]) if talks_.even(name, theirs[i]) != talks_.even(name, mine[i]) and not any(re.fullmatch(p, c) for p in allowed)]

        theirs, mine = told(run.GDB), told(ours)
        bad = differ()
        if bad:
            # On rare occasions gdb falls silent in the middle of a talk. Asked again, it answers. What npkdebug said counts
            theirs = told(run.GDB)
            bad = differ()
        # Who gives too many answers or too few gives the wrong ones to all questions behind them
        for i, c in enumerate(commands):
            if c.startswith("explore") and len(re.findall(QUESTION, theirs[i])) != (len(c.split(" <<< ")[1].split("|")) if " <<< " in c else 0):
                raise SystemExit(f"tests/questions: in the talk {name}, gdb asks for another number of answers to {c!r}")
        return len(commands), [(f"{name}: {commands[i]}", theirs[i], mine[i]) for i in bad]

    asked, wrong = 0, []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for n, bad in pool.map(one, talks_.TALKS):
            asked += n
            wrong += bad
    return asked, wrong


# --- typed --------------------------------------------------------------------------------------------------------------


def at_a_screen(words, text, folder, env=None):
    """What a program writes when a terminal shows it. What it reads comes from a pipe."""
    ours, theirs = pty.openpty()
    tty.setraw(theirs)
    process = subprocess.Popen(words, stdin=subprocess.PIPE, stdout=theirs, stderr=theirs, env=env or ENV, cwd=folder, start_new_session=True)
    os.close(theirs)
    said = []

    def read():
        while True:
            try:
                part = os.read(ours, 1 << 16)
            except OSError:
                return
            if not part:
                return
            said.append(part)

    reader = threading_.Thread(target=read)
    reader.start()
    try:
        process.communicate(text.encode(), timeout=400)
    finally:
        process.kill()
        reader.join(20)
        os.close(ours)
    return b"".join(said).decode(errors="replace")


def painted(text, exact=False):
    """A text without the signs for a terminal, and which colour each part of it has: where it begins and ends, and how it looks.
    A colour with a number below 8 is the one with that name, unless it's to be exact."""
    plain, parts, look, at = [], [], (), 0
    for piece in re.split(r"(\x1b\[[\d;]*m)", text):
        if piece.startswith("\x1b["):
            numbers, now = [int(n or 0) for n in piece[2:-1].split(";")], dict(look)
            while numbers:
                n = numbers.pop(0)
                if n in (38, 48):
                    many = 2 if numbers[0] == 5 else 4
                    now[n] = tuple(numbers[:many])
                    del numbers[:many]
                    if many == 2 and now[n][1] < 8 and not exact:
                        now[n] = (n - 8 + now[n][1],)
                elif n == 0:
                    now = {}
                elif n in (1, 2):
                    now[22] = n
                elif n == 4:
                    now[24] = n
                elif n in (22, 23, 24, 27, 39, 49):
                    now.pop(n - 1 if n in (39, 49) else n, None)
                else:
                    now[38 if n < 40 else 48] = (n,)
            look = tuple(sorted(now.items()))
        elif piece:
            if look:
                parts.append((at, at + len(piece), look))
            plain.append(piece)
            at += len(piece)
    plain, whole = "".join(plain), []
    for a, b, how in parts:
        # Nobody sees which colour a blank has
        a, b = a + len(plain[a:b]) - len(plain[a:b].lstrip()), b - len(plain[a:b]) + len(plain[a:b].rstrip())
        if a >= b:
            continue
        if whole and whole[-1][2] == how and not plain[whole[-1][1]:a].strip():
            whole[-1] = (whole[-1][0], b, how)
        else:
            whole.append((a, b, how))
    return plain, whole


def without_source(text, parts):
    """The same without the colours inside of source lines."""
    lines = [(m.start(1), m.end(1)) for m in re.finditer(r"(?m)^(?:0x[0-9a-f]+\t)?\d+\t(.*)$", text)]
    return text, [p for p in parts if not any(a <= p[0] < b for a, b in lines)]


def shown_colours(text, parts):
    """For people: what has which colour."""
    names = {30: "black", 31: "red", 32: "green", 33: "yellow", 34: "blue", 35: "magenta", 36: "cyan", 37: "white"}
    def name(how):
        return ",".join(({1: "bold", 2: "dim", 4: "underlined"}[v] if k in (22, 24) else ("on " if k == 48 else "") + (names.get(v[0]) or str(v))) for k, v in how)
    return " ".join(f"{name(how)}[{text[a:b]}]" for a, b, how in parts)


def type_in(tool, commands, program, folder=harness.SOURCES):
    """What's said to each of the commands when somebody types them, one after the other, and not with -batch."""
    text = ""
    for i, c in enumerate(commands):
        c, *answers = c.split(" <<< ")
        text += f"echo @@{i}@@\\n\n{c}\n" + "".join(a.replace("|", "\n") + "\n" for a in answers)
    said = at_a_screen([*tool, "-q", "-nx", program], text, folder)
    said = re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern}|\[Thread debugging using libthread_db enabled\])\n", "", re.sub(r"\((gdb|npkdebug)\) ", "", said))
    parts = re.split(r"@@(\d+)@@\n", said)
    out = dict(zip(parts[1::2], parts[2::2]))
    return [re.sub(r"(fork returned pid) \d+", r"\1 N", out.get(str(i), "(nothing)")) for i in range(len(commands))]


# Those read from standard input themselves, or write files that the other debugger writes too
# Programs in Rust and in assembly, whose source has colours by rules of our own (front/highlight.npk)
OWN_COLOURS = re.compile(r"rusty|bare$|beginnings$|assembled")
NOT_TYPED = re.compile(r"explore|surroundings|files of memory|logging")


def typed(ours):
    def one(name):
        program, talk = talks_.TALKS[name]
        # Of Rust's names some give way to a `?` in `even`, and then the lines aren't as long any more
        commands = [c if c != "set width 0" or "rusty" in name else "set width 80" for c in [*talks_.SETUP, *talk()]]
        def told(tool):
            both = [painted(x) for x in type_in(tool, commands, str(harness.build(program)))]
            # Of some warnings of gdb about itself, only the sign is left
            return [re.sub("⚠️ (?!warning)", "", talks_.even(name, talks_.plain(x))) for x, _ in both], both

        allowed = [p for p, _ in [*talks_.ALLOWED, *talks_.ALLOWED_IN.get(name, [])]]
        (theirs, their_colours), (mine, our_colours) = told(run.GDB), told(ours)
        if theirs != mine:
            theirs, their_colours = told(run.GDB)              # it may have fallen silent, as in the talks
        commands = commands[:up_to(name, theirs)]
        bad = [(f"{name}: {c}", x, y) for c, x, y in zip(commands, theirs, mine) if x != y and not any(re.fullmatch(p, c) for p in allowed)]
        # The colours count where the texts are the same letter by letter
        if OWN_COLOURS.match(program):
            their_colours, our_colours = ([without_source(*x) for x in both] for both in (their_colours, our_colours))
        for c, (x, a), (y, b) in zip(commands, their_colours, our_colours):
            if x == y and a != b:
                bad.append((f"{name}: colours of {c}", shown_colours(x, a), shown_colours(y, b)))
        return len(commands), bad

    asked, wrong = 0, []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for n, bad in pool.map(one, [t for t in talks_.TALKS if not NOT_TYPED.match(t)]):
            asked += n
            wrong += bad
    return asked, wrong


def ways(ours):
    asked = []
    for part in (harness.ROOT / "tests/questions/typed-or-not.txt").read_text().replace("PROGRAMS/", str(harness.BUILT) + "/").split("---\n"):
        head, *commands = part.strip().split("\n")
        program, _, before = head.partition(": ")
        asked += [(program, before.split("; ") if before else [], c, own) for c in commands for own in (False, True)]

    def one(question):
        program, before, command, own = question
        with tempfile.TemporaryDirectory(prefix="npkdebug-ways-") as folder:
            def told(tool):
                lines = ["define mine", command, "end", "mine"] if own else [command]
                said = type_in(tool, ["\n".join(["set width 0", "set height 0", *before]), "\n".join(lines)], str(harness.build(program)), folder)[1]
                said = re.sub(r"\[Thread debugging using libthread_db enabled\]\n", "", said.split("A debugging session is active.")[0])
                return re.sub(r"\n+", "\n", talks_.plain(said).lstrip(">"))

            # Where a colour begins and ends counts as it looks, and not as it's written
            x, y = (without_source(*painted(told(t))) for t in (run.GDB, ours))
        what = f"{command!r} {'in a command' if own else 'typed'} after {before}"
        if x[0] != y[0]:
            return [(what, x[0], y[0])]
        return [("colours of " + what, shown_colours(*x), shown_colours(*y))] if x != y else []

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return len(asked), [x for bad in pool.map(one, asked) for x in bad]


def narrow(ours):
    chance, commands = random.Random(5), ["set height 0", "set width 0", "break main", "run"]
    for _ in range(40):
        lengths = [chance.randint(1, 60) for _ in range(4)]
        for width in (10, 12, 15, 20, 23, 30, 37):
            commands += ["set width 0", *(f"set var lengths[{k}] = 1ULL << {n - 1}" for k, n in enumerate(lengths)), f"set width {width}", "output/t lengths"]
    commands += ["set width 0", "delete"]
    questions = (harness.ROOT / "tests/questions/wide.txt").read_text().split("\n")[:-1]
    for width in (0, 25, 30, 40, 50, 60, 72, 80, 100, 132):
        commands += [f"set width {width}", *questions, "kill", "delete"]
    program = str(harness.build("wide"))
    # Only where lines break counts here. Whether gdb puts signs for a colour around nothing is nobody's affair
    theirs, mine = ([painted(talks_.plain(x))[0] for x in type_in(t, commands, program)] for t in (run.GDB, ours))
    return len(commands), [(f"narrow: {c}", x, y) for c, x, y in zip(commands, theirs, mine) if x != y]


# What's made otherwise in LLVM's library, or has more to say in GCC's
OTHERWISE = {
    "containers": "fixed fixed_words nothing complex_ call no_call wrapped no_exception type no_thread hash_it".split()         # shown as they're made
    + "chain no_chain chain_words tick error no_error condition text_pointer".split()                                            # their names are said
    + ["path"],                                                                                                                  # GCC's keeps its parts
    "wrapped": "us ss pi l lr vr st rr ps pvs".split() + "at_root two slash dots host dir deep several opath".split() + ["now"],  # a clock that counts microseconds
}


def libraries(ours):
    """The same programs with the C++ libraries of GCC and of LLVM: npkdebug has to show the same for both. What it says of GCC's is compared with gdb in the talks."""
    asked, wrong = 0, []
    for program, questions in ("containers", "views-values"), ("wrapped", "views-inside"):
        commands = [line for line in (harness.ROOT / f"tests/questions/{questions}.txt").read_text().splitlines() if line != "info locals"]
        def told(name):
            answers = ask(ours, ["set width 0", *commands], program=(str(harness.build(name)),), folder=str(harness.SOURCES))[1:]
            return [re.sub(r"0x[0-9a-f]+", "0x?", talks_.plain(t)) for t in answers]

        for command, x, y in zip(commands, told(program), told(program + "-libcxx")):
            if command.startswith("print "):
                asked += 1
                if (x == y) == (command.split()[1] in OTHERWISE[program]):
                    wrong.append((f"libraries: {command}", x, y))
    return asked, wrong


def beginnings(ours):
    """The files with settings that are read at the start: which of them, when, and what's said if one isn't safe. npkdebug's have other names."""
    with tempfile.TemporaryDirectory(prefix="npkdebug-beginnings-") as folder:
        root, program = pathlib.Path(folder), str(harness.build("calls"))
        own, here = "echo own\\n\nset listsize 3\n", "echo here\\n\nprint sizeof(int)\nbreak leaf\n"
        def told(tool, names, own_text, where, words):
            for path in (root / "home", root / "work"):
                shutil.rmtree(path, ignore_errors=True)
                path.mkdir()
            home = root / "home" / names[where]
            home.parent.mkdir(parents=True, exist_ok=True)
            home.write_text(own_text.replace("WORK", str(root / "work")))
            (root / "work" / names[0]).write_text(here)
            words = [w.replace("WORK", str(root / "work")) for w in words]
            env = {"PATH": os.environ["PATH"], "HOME": str(root / "home"), "LC_ALL": "C.UTF-8", "TERM": "dumb", "SHELL": "/bin/sh"}
            said = subprocess.run([tool, "-q", *words, program], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=root / "work", timeout=60).stdout
            said = re.sub(r"(?s)warning: File \"[^\n]*(auto-loading has been declined|isn't read).*?\n(ex\n|$|Num )", r"(not read)\n\2", said)
            return re.sub(r"\.(gdbinit|npkdebuginit)|\.config/(gdb/gdbinit|npkdebug/init)", "INIT", said.replace("(gdb)", "(npkdebug)"))

        last = ["-ex", "echo ex\\n", "-ex", "show listsize", "-ex", "info auto-load local-gdbinit", "-ex", "info breakpoints"]
        ways = [(own_text, where, [*first, *last]) for own_text in (own, own + "add-auto-load-safe-path WORK\n", own + "add-auto-load-safe-path WORK/\n", own + "add-auto-load-safe-path /nowhere:WORK\n", own + "set auto-load safe-path /\n",
                                                                   own + "set auto-load local-gdbinit off\n", "nosuch\n" + own, own + "add-auto-load-safe-path\n")
                for where in (1, 2) for first in ([], ["-batch"], ["-nh"], ["-nx"], ["-iex", "echo iex\\n"], ["-iex", "set auto-load safe-path WORK"])]
        wrong = []
        for own_text, where, words in ways:
            x, y = told("gdb", (".gdbinit", ".gdbinit", ".config/gdb/gdbinit"), own_text, where, words), told(ours[0], (".npkdebuginit", ".npkdebuginit", ".config/npkdebug/init"), own_text, where, words)
            if x != y:
                wrong.append((f"beginnings: {own_text!r} in {('', 'HOME', '.config')[where]}, {' '.join(words[:len(words) - len(last)])}", x, y))
        return len(ways), wrong


# What's behind npkdebug's name. Each is a run of its own, in the folder of the programs
OPTIONS = r"""
-batch -s calls -ex 'info files'
-batch -s calls -e scopes -ex 'info files' -ex 'break leaf'
-batch -se calls -ex 'info line leaf'
-batch -d /tmp -d /usr calls -ex 'show directories'
-batch -cd /tmp -ex pwd
-batch -cd /nosuch -ex pwd
-batch-silent calls -ex 'run' -ex 'print 1' -ex 'nosuch'
-batch-silent calls -ex run
-batch -return-child-result calls -ex run
-batch --return-child-result calls -ex 'break leaf' -ex run -ex kill
-batch --return-child-result calls
-batch -readnever calls -ex 'info line leaf' -ex 'break leaf' -ex run -ex bt
-batch -readnow calls -ex 'info line leaf'
-batch -write -ex 'show write'
-batch nosuch
-batch -s nosuch
-batch -e nosuch
-batch -c nosuch
-batch -cd /nosuch
-batch -cd /nosuch calls
-batch -s nosuch -e calls
-batch -s calls -e nosuch
-batch 999999
-batch 0
-batch -pid x
-batch -pid 12x
-batch -pid 0
-batch -pid -1
-batch calls 12x
-batch calls 999999 -ex pwd
-batch -tty /dev/null calls -ex run -ex 'show inferior-tty'
-batch calls -ex 'set inferior-tty /tmp/nosuch' -ex run
-batch calls -ex 'set inferior-tty /dev/null' -ex 'break leaf' -ex run -ex 'call (int)puts("x")' -ex continue -ex 'set inferior-tty' -ex 'delete' -ex run
-batch -ex 'tty /dev/null' -ex 'show inferior-tty' calls -ex run
-batch -x nosuch calls
-batch nosuch -ex 'print 1'
-batch calls nosuch -ex 'print 1'
calls -readnow
calls -s scopes
-s scopes
-readnever calls
-batch --args calls a 'b c' -ex 'show args'
-batch calls -ex 'info line leaf' -ex nosuch
-batch calls -ex nosuch -ex 'print 1'
-ex 'quit 5'
-batch -ex 'quit 5'
-batch -ex 'quit'
-batch -pid=999999999
calls 999999
-batch values -ex 'set target-charset EBCDIC-US' -ex 'print "\301"' -ex "print 'A'" -ex 'print "AB"' -ex 'print (char)0xc1' -ex 'break show' -ex run -ex 'print words[0]' -ex 'x/s words[1]'
-batch values -ex 'set target-charset 500' -ex 'show target-charset' -ex 'print "\301"' -ex 'print sizeof("ab")' -ex 'print/x "AZ09"'
-batch calls -ex 'set startup-with-shell off' -ex 'run >x' -ex 'set args $HOME' -ex run
""".strip().split("\n")


def options(ours):
    """What a start with options says, and which number it ends with."""
    def told(tool, line):
        r = subprocess.run([*tool, *shlex.split(line)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=dict(ENV, TERM="dumb"), cwd=harness.BUILT, timeout=100)
        said = re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern})\n", "", r.stdout.replace("(gdb)", "(npkdebug)"))
        return f"{talks_.plain(said)}\nIt ends with {r.returncode}"

    for name in ("calls", "scopes", "values"):
        harness.build(name)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        both = list(pool.map(lambda line: (line, told([*run.GDB, "-q", "-nx"], line), told([ours[0], "-q", "-nx"], line)), OPTIONS))
    return len(OPTIONS), [(line, x, y) for line, x, y in both if x != y]


def refused(ours):
    """What's said to somebody who answers each question with no. The answers come from a pipe, which `set interactive-mode on` takes for a person."""
    parts = (harness.ROOT / "tests/questions/answered-no.txt").read_text().replace("PROGRAMS/", str(harness.BUILT) + "/").split("---\n")
    program = str(harness.build("calls"))
    for name in ("fast", "values"):
        harness.build(name)

    def told(tool, part):
        said = subprocess.run([*tool, "-q", "-nx", program], input=part, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(ENV, TERM="dumb"), cwd=harness.SOURCES, timeout=100).stdout
        return talks_.plain(re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern})\n", "", said.replace("(npkdebug)", "(gdb)"))).split("(gdb) ")

    asked, wrong = 0, []
    for part in parts:
        theirs, mine = told(run.GDB, part), told(ours, part)
        asked += len(theirs)
        wrong += [(f"refused: answer {i}", x, y) for i, (x, y) in enumerate(itertools.zip_longest(theirs, mine, fillvalue="(nothing)")) if x != y]
    return asked, wrong


def deep(ours):
    """Expressions with many thousand parts. One beside the other they count as in gdb, and too many inside each other are an error."""
    long = ["1" + " + 1" * 50000, "1" + ", 1" * 50000, "7" + " * 1 - 0" * 20000, "1" + " && 1" * 20000, "$a = 1" + ", $a = $a + 1" * 9000]
    nested = [f(n) for n in (3000, 60000) for f in (lambda n: "(" * n + "1" + ")" * n, lambda n: "- " * n + "1", lambda n: "!" * n + "1", lambda n: "*" * n + "1", lambda n: "1 ? " * n + "1" + " : 0" * n, lambda n: "$a = " * n + "1",
                                                    lambda n: "(int)" * n + "1", lambda n: "$a" + "[0]" * n, lambda n: "$a" + ".b" * n, lambda n: "sizeof " * n + "1", lambda n: "1" + " + (1" * n + ")" * n, lambda n: "(" * n, lambda n: "{" * n)]
    wrong = []
    with tempfile.TemporaryDirectory(prefix="npkdebug-deep-") as folder:
        def said(tool, program, e):
            path = pathlib.Path(folder, f"{abs(hash((e, program, tool[0])))}.gdb")
            path.write_text(f"print {e}\necho @@@\n")
            words = [*tool, "-q", "-nx", "-batch", "-ex", f"source {path}", "-ex", "echo @@still here", str(harness.build(program))]
            r = subprocess.run(words, capture_output=True, text=True, env=ENV, errors="replace", timeout=120)
            return (r.stdout.split("@@")[0].strip(), "@@still here" in r.stdout, r.stderr.replace(str(path), "FILE")[:300])

        for e in long:
            theirs, mine = said(["gdb"], "calls", e), said(ours, "calls", e)
            if theirs != mine:
                wrong.append((f"deep: print {e[:30]}…", str(theirs)[:200], str(mine)[:200]))
        for program in ("calls", "rusty"):
            for e in nested:
                there, goes_on, _ = said(ours, program, e)
                if not goes_on:
                    wrong.append((f"deep: in {program}: print {e[:30]}…", "(it goes on)", there or "it has ended"))
    return len(long) + 2 * len(nested), wrong


OWN_RECORDED = harness.ROOT / "tests/questions/own-colours.txt"


def headers(ours):
    """What colours source text has: the headers of the system, 30 as C and 30 as C++."""
    wrong, asked = [], 0
    with tempfile.TemporaryDirectory(prefix="npkdebug-headers-") as d:
        for suffix, compiler, folder, pattern in (("c", "gcc", "/usr/include", "*.h"), ("cc", "g++", "/usr/include/c++/15", "*")):
            files = [p for p in sorted(pathlib.Path(folder).glob(pattern)) if p.is_file() and 3000 < p.stat().st_size < 200000]
            files = files[::max(1, len(files) // 30)][:30]
            source = pathlib.Path(d, f"all.{suffix}")
            source.write_text("".join(f'#line 1 "{f}"\nint f{i}(void) {{ return 0; }}\n' for i, f in enumerate(files)) + "int main(void) { return 0; }\n")
            subprocess.run([compiler, "-g", source, "-o", source.with_suffix("")], check=True)
            commands = ["set style enabled on", "set listsize unlimited"]
            for i, f in enumerate(files):
                commands += [f"echo @@{i}@@\\n", f"list '{f}':1,100000"]
            words = ["-q", "-nx", "-batch", *(w for c in commands for w in ("-ex", c)), str(source.with_suffix(""))]
            theirs, mine = ([[painted(line) for line in part.split("\n")] for part in re.split(r"@@\d+@@\n", at_a_screen([*tool, *words], "", d))[1:]] for tool in (run.GDB, ours))
            for f, x, y in zip(files, theirs, mine):
                asked += len(x)
                wrong += [(f"headers: {f}: {a[0][:60]}", shown_colours(*a), shown_colours(*b)) for a, b in itertools.zip_longest(x, y, fillvalue=("", [])) if a != b]
    return asked, wrong


PR_SET_PTRACER, PR_SET_PTRACER_ANY = 0x59616D61, -1


class Talk:
    """A debugger that gets one command after the other, while its program goes on."""

    def __init__(self, tool, program):
        self.process = subprocess.Popen([*tool, "-q", "-nx", "-iex", "set debug-file-directory /nonexistent", "-iex", "set width 0", "-iex", "set prompt (gdb) ", str(program)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, env=ENV, cwd=harness.SOURCES, start_new_session=True)
        self.said, self.at = b"", 0
        self.guest = None                           # a program that lets everybody attach to it
        self.program = program
        self.lock = threading_.Condition()
        threading_.Thread(target=self.read, daemon=True).start()

    def read(self):
        while part := os.read(self.process.stdout.fileno(), 1 << 16):
            with self.lock:
                self.said += part
                self.lock.notify()
        with self.lock:
            self.said += b"@@@@over@@@@"
            self.lock.notify()

    def ask(self, command, stops):
        """Its answer. With `stops` the one that it gives when the program has stopped belongs to it."""
        done = f"@@{self.at}@@".encode()
        if "{pid}" in command:
            if not self.guest:
                self.guest = subprocess.Popen([self.program], preexec_fn=lambda: ctypes.CDLL(None).prctl(PR_SET_PTRACER, ctypes.c_ulong(PR_SET_PTRACER_ANY), 0, 0, 0))
                time.sleep(0.2)
            command = command.replace("{pid}", str(self.guest.pid))
        end = re.compile(rb"(?m:^)(\(gdb\) )*(0x\w+\t)?\d+\t.*\n|\n(\(gdb\) )*\[Inferior .*\]\n|@@@@over@@@@|no longer exists|from /\S+\n|\?\? \(\)\n" if stops else re.escape(done) + rb"|@@@@over@@@@")
        self.process.stdin.write(command.encode() + b"\n" + (b"" if stops else b"echo " + done + b"\\n\n"))
        self.process.stdin.flush()
        with self.lock:
            begin = self.at_end = getattr(self, "at_end", 0)
            if not self.lock.wait_for(lambda: end.search(self.said, begin), 60):
                return "(no answer in 60 seconds)"
            self.at_end = end.search(self.said, begin).end()
            said = self.said[begin:self.at_end]
        self.at += 1
        return re.sub(r"@@\d+@@\n?|\(gdb\) |\[Thread debugging.*\n|Using host libthread.*\n", "", said.decode(errors="replace")).strip("\n")

    def end(self):
        """Ends the debugger, and a program that it let go."""
        for p in pathlib.Path("/proc").glob("[0-9]*/stat"):
            try:
                if int(p.read_text().rsplit(")", 1)[1].split()[3]) == self.process.pid:
                    os.kill(int(p.parent.name), signal.SIGKILL)
            except (OSError, IndexError):
                pass                                # it has ended meanwhile
        self.process.wait()
        if self.guest:
            self.guest.kill()
            self.guest.wait()


def background(ours):
    """What's said and done while the program goes on. Behind ... a line says that the program stops then."""
    questions = (harness.ROOT / "tests/questions/background.txt").read_text().splitlines()
    talks_now = [Talk(t, harness.build("going")) for t in (["gdb"], ours)]
    wrong, count = [], 0
    try:
        for q in questions:
            command, _, stops = q.partition(" ...")
            # Each has a guest of its own, and gdb says which libraries it reads
            x, y = (re.sub(r"Thread 0x7\w+|Reading symbols from /\S*\.\.\.\n(\(No debugging symbols found in .*\)\n?)?", lambda m: "Thread" if m[0][0] == "T" else "", talks_.plain(t.ask(command, "stops" in stops))).rstrip("\n") for t in talks_now)
            count += 1
            if command.startswith("run"):
                time.sleep(0.3)                     # what's said before the program has its libraries is chance
            # gdb forgets what was there when somebody writes to it meanwhile
            if x.replace("<unreadable>", "1") != y or "(no answer" in y:
                wrong.append((f"background: {q}", x, y))
            if "(no answer" in x + y:
                break                               # whatever is asked now isn't what it says
    finally:
        for t in talks_now:
            t.end()
    return count, wrong


# Each kind of terminal, and what COLORTERM says of it. The last two are made here
TERMINALS = [("xterm", ""), ("xterm", "truecolor"), ("xterm", "yes"), ("xterm-256color", ""), ("xterm-256color", "24bit"), ("vt100", ""), ("vt100", "truecolor"), ("dumb", ""), ("nosuch", ""), ("", ""), (None, ""), ("sixteen", ""),
             ("many", "")]
SIXTEEN = "sixteen|sixteen colours, colors#16, pairs#64, use=xterm,\nmany|as many as there are, colors#0x1000000, pairs#0x10000, use=xterm,\n"


def terminals(ours):
    """A colour that a terminal doesn't have becomes the nearest that it has."""
    some = random.Random(1)
    wanted = ["none", "black", "red", "white", *map(str, range(0, 256, 5)), "7", "8", "9", "16", *("#%06x" % some.randrange(1 << 24) for _ in range(60)), "#010101", "#de382b", "#808080", "#FFFFFF"]
    words = ["-ex", "show style enabled", "-ex", "set style enabled on"]
    for c in wanted:
        for ground in ("foreground", "background"):
            words += ["-ex", f"set style filename {ground} {c}", "-ex", f"show style filename {ground}", "-ex", "info line leaf"]
    count, wrong = 0, []
    with tempfile.TemporaryDirectory(prefix="npkdebug-terminals-") as folder:
        (pathlib.Path(folder) / "kinds").write_text(SIXTEEN)
        subprocess.run(["tic", "-x", "-o", folder, f"{folder}/kinds"], check=True)

        def told(asked):
            tool, (kind, more) = asked
            env = {**ENV, "TERM": kind, "COLORTERM": more, "TERMINFO": folder, "HOME": folder}
            said = at_a_screen([*tool, "-q", "-nx", "-batch", *words, str(harness.build("calls"))], "", harness.SOURCES, {k: v for k, v in env.items() if v is not None})
            return said.splitlines()

        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            both = list(pool.map(told, [(tool, t) for t in TERMINALS for tool in (["gdb"], ours)]))
    for t, theirs, mine in zip(TERMINALS, both[::2], both[1::2]):
        x, y = [painted(a, True) for a in theirs], [painted(b, True) for b in mine]
        count += len(x)
        wrong += [(f"terminals: {t}", shown_colours(*a), shown_colours(*b)) for a, b in itertools.zip_longest(x, y, fillvalue=("(nothing)", [])) if a != b]
    return count, wrong


def own_colours(ours):
    """Source in Rust, assembly and Nitpick, whose colours go by rules of our own: tests/questions/own-colours.txt has what they should be."""
    names = ["tokens.rs", "tokens.S", "tokens.npk"]
    words = [w for c in ("set style enabled on", "set listsize unlimited", *(f"list {n}:1,100" for n in names)) for w in ("-ex", c)]
    said = at_a_screen([*ours, "-q", "-nx", "-batch", *words, str(harness.build("coloured"))], "", harness.SOURCES)
    mine = [f"{text}\n    {shown_colours(text, [p for p in parts if p[0] > text.index(chr(9))])}" for text, parts in map(painted, said.splitlines()) if "\t" in text and not text.startswith("⚠")]
    if OWN_RECORDED.is_file():
        want = re.split(r"\n(?=\d)", OWN_RECORDED.read_text().rstrip("\n"))
        return len(want), [("own colours", x, y) for x, y in itertools.zip_longest(want, mine, fillvalue="(nothing)") if x != y]
    OWN_RECORDED.write_text("\n".join(mine) + "\n")
    raise SystemExit(f"{OWN_RECORDED} is new. Read it")


def threads(ours):
    """The same programs 40 times each: their threads come, stop and go in another order each time, and this
    is always the same."""
    talks_of = {
        "threads": (["break work", "run", *["continue"] * 3], {"exited normally]": 1, "[New Thread": 2, "hit Breakpoint 1, work": 2, "[Switching to Thread": 2, "shared 31": 1}),
        # Who writes to a watched variable is the one that stops
        "threads watched": (["break main", "run", "watch shared", *["continue"] * 5], {"hit Hardware watchpoint 2: shared": 3, "meet () at threads.c:8": 1, "at threads.c:17": 2, "New value = 31": 1, "exited normally]": 1}),
        # Here the first thread leaves before all others
        "leaving": (["break count", "run", "print n", "continue", "continue", "print n", "continue"], {"exited normally]": 1, "[New Thread": 3, "hit Breakpoint 1, count (n=1)": 3, "$2 = 1": 1}),
    }

    def one(asked):
        name, n = asked
        commands, want = talks_of[name]
        try:
            said = subprocess.run([*ours, "-q", "-nx", "-batch", *(w for c in commands for w in ("-ex", c)), str(harness.build(name.split()[0]))], capture_output=True, text=True, timeout=30).stdout
        except subprocess.TimeoutExpired:
            return [(f"{name} {n}", "it ends", "it doesn't in 30 seconds")]
        return [(f"{name} {n}: {text!r}", str(count), str(said.count(text))) for text, count in want.items() if said.count(text) != count]

    runs = [(name, n) for name in talks_of for n in range(40)]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return len(runs), [w for bad in pool.map(one, runs) for w in bad]


# How each program comes to where it ends, and what's asked about its core file
WIDE = re.compile(r"(k\d|[xyz]mm\d+|pkru|mxcsr|pl3_ssp|Invalid register|[a-z0-9_]+ +<unavailable>)")
CORES = {
    "signals fault": ["handle SIGUSR1 nostop noprint", "handle SIGUSR2 nostop noprint", "run"], "threads": ["break 16", "run", "continue"], "calls-pie": ["break leaf", "run"], "fast": ["break last", "run"],
    "spaces": ["break look", "run"], "registers": ["break 60", "run"], "values": ["break main", "run"], "bare": ["starti", "stepi 3"], "calls-static": ["break leaf", "run"], "folded-2": ["break main", "run", "step 6"],
}
ASKED = ["info threads", "bt", "thread apply all bt", "info frame", "info registers", "info registers mxcsr st0 xmm1 fs_base ymm3 k1", "info all-registers", "info locals", "info args", "x/8i $pc", "x/64xb $sp", "x/16xg $sp",
         "info sharedlibrary", "info auxv", "info proc", "info proc mappings", "info proc stat", "info files", "print $_siginfo", "print $_", "info inferiors", "info program", "up", "info locals", "print $sp", "frame 0", "info symbol $pc",
         "info line *$pc", "disassemble $pc,+30", "print $rip = 5", "set var *(char *)$sp = 1", "print *(char *)0", "stepi", "next", "continue", "finish", "until", "print getpid()", "call (int)getpid()", "checkpoint", "break main", "info breakpoints",
         "generate-core-file x", "kill", "thread 2", "bt 1", "print/x $rsp", "x/2xg $sp", "detach", "bt", "info inferiors", "info registers rip"]


def cores(ours):
    ulimit = "ulimit -c unlimited; "

    def written(row):
        """The core files of one program, by who wrote them."""
        folder, (what, way) = row
        name, *args = what.split()
        program = str(harness.build(name))
        out = {}
        for who, tool in (("gdb", run.GDB), ("npkdebug", ours)):
            path = f"{folder}/{name}.{who}"
            subprocess.run([*tool, "-q", "-nx", "-batch", *(w for c in [*way, f"generate-core-file {path}"] for w in ("-ex", c)), "--args", program, *args], stdin=subprocess.DEVNULL, capture_output=True, env=ENV, timeout=120)
            out[who] = path
        return program, what, out

    def one(row):
        program, what, who, path = row
        said = [ask(tool, [f"core-file {path}", *ASKED], program=(program,), size=len(ASKED) + 1) for tool in (run.GDB, ours)]
        rows = [(f"{what}, by {who}: {c}", *(talks_.plain(re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern})\n", "", t)) for t in pair)) for c, *pair in zip(["core-file", *ASKED], *said)]
        # Some processors keep the wide registers in an area of a size that gdb doesn't know. Then it leaves them out, also those of
        # its own files, or has no values for them (doc 02 §9)
        there = [ask(tool, [f"core-file {path}", "info registers xmm1 ymm1 k1 pl3_ssp"], program=(program,), size=2)[-1] for tool in (run.GDB, ours)]
        if ".reg-xstate" in said[0][0] or len(re.findall(r"(?m)^(ymm1|k1) ", there[0])) < len(re.findall(r"(?m)^(ymm1|k1) ", there[1])):
            blind.add(who)
            rows = [(c, *("".join(sorted(line for line in re.sub(r"(?m)^warning: .*\.reg-xstate/.*\n", "", t).splitlines(True) if not (" registers" in c or "all-registers" in c) or not WIDE.match(line))) for t in pair))
                    for c, *pair in rows]
        # gdb's own file lacks the stack of a thread (doc 02 §9). It takes the whole command line for the name of the program, and doesn't
        # know a thread's address in a static program
        def allowed(r):
            theirs, mine = (re.sub(r"Thread 0x\w+ \(LWP N\)", "LWP N", re.sub(r" +", " ", x)) for x in r[1:])
            return who == "gdb" and what == "threads" or r[0].endswith("info proc") and args_of(r[1]) == r[2] or name_of(what) == "calls-static" and theirs == mine
        return len(rows), [r for r in rows if r[1] != r[2] and not allowed(r)]

    def args_of(said):
        return re.sub(r"^exe = '(\S+) [^']*'", r"exe = '\1'", said)

    def name_of(what):
        return what.split()[0]

    def damaged(row):
        """A file that's cut short, or has other bytes, is read as far as it goes, or refused."""
        number, path = row
        chance = random.Random(number)
        data = bytearray(pathlib.Path(path).read_bytes()[:400000])
        if number % 3 == 0:
            del data[chance.randrange(len(data)):]
        for _ in range(chance.randrange(1, 40) if data else 0):
            at = chance.randrange(min(len(data), 20000 if number % 2 else 1200))
            data[at] = chance.choice([0, 255, 127, 1, chance.randrange(256)])
        bad = pathlib.Path(f"{path}.{number}")
        bad.write_bytes(data)
        try:
            r = subprocess.run([*ours, "-q", "-nx", "-batch", *(w for c in [f"core-file {bad}", "info threads", "bt 20", "info registers", "info auxv", "info proc mappings", "info files", "x/40xb $sp", "print $_siginfo", "info sharedlibrary"] for w in ("-ex", c))],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=ENV, timeout=60)
            said, ended = r.stdout, r.returncode
        except subprocess.TimeoutExpired:
            said, ended = "", "no end after 60 seconds"
        bad.unlink()
        return [] if ended in (0, 1) and "something is wrong in npkdebug itself" not in said else [(f"damaged file {number} of {path}", "an end", f"{ended}: {said[-300:]}")]

    def relaid(path):
        """The registers are the same if the file comes from another kind of processor, whose wide ones lie elsewhere."""
        data = pathlib.Path(path).read_bytes()
        heads = struct.unpack_from("<Q", data, 32)[0]
        kind, _, at, _, _, size = next(h for h in (struct.unpack_from("<IIQQQQ", data, heads + i * 56) for i in range(struct.unpack_from("<H", data, 56)[0])) if h[0] == 4)
        notes, end = [], at + size
        while at < end:
            name, length, number = struct.unpack_from("<III", data, at)
            body = at + 12 + ((name + 3) & ~3)
            notes.append((number, data[at + 12:at + 12 + name], data[body:body + length]))
            at = body + ((length + 3) & ~3)
        parts = {p: (where, n) for number, _, body in notes if number == 0x205 for p, _, where, n in struct.iter_unpack("<4I", body)}
        ways = {"amd": ({2: 576, 5: 832, 6: 896, 7: 1408, 9: 2432}, 2440), "amd without keys": ({2: 576, 5: 832, 6: 896, 7: 1408}, 2432), "avx": ({2: 576}, 832), "intel": ({2: 576, 5: 1088, 6: 1152, 7: 1664, 9: 2688}, 2696)}
        asked_ = [f"print {w}" for w in ("$mxcsr", "$xmm1", "$ymm1", "$ymm15", "$zmm1", "$zmm20", "$k1", "$k7", "$pkru")]
        known = dict(zip(asked_, ask(ours, [f"core-file {path}", *asked_], size=20)[1:]))
        needs = {"$ymm1": 2, "$ymm15": 2, "$zmm1": 6, "$zmm20": 7, "$k1": 5, "$k7": 5, "$pkru": 9}
        bad, n = [], 0
        for way, (places, length) in ways.items():
            for said in (True, False):
                new = []
                for number, name, body in notes:
                    if number == 0x202:
                        x = bytearray(body[:576]) + bytes(length - 576)
                        for p, where in places.items():
                            if p in parts:
                                x[where:where + parts[p][1]] = body[parts[p][0]:parts[p][0] + parts[p][1]]
                        body = bytes(x)
                    if number == 0x205:
                        if not said:
                            continue
                        body = b"".join(struct.pack("<4I", p, 0, where, parts[p][1]) for p, where in places.items() if p in parts)
                    new.append(struct.pack("<III", len(name), len(body), number) + name + bytes(-len(name) % 4) + body + bytes(-len(body) % 4))
                # Only the head, one segment and the notes: there's no memory to ask for
                text = b"".join(new)
                out = pathlib.Path(f"{path}.relaid")
                out.write_bytes(data[:32] + struct.pack("<Q", 64) + data[40:56] + struct.pack("<H", 1) + data[58:64] + struct.pack("<IIQQQQQQ", 4, 4, 120, 0, 0, len(text), 0, 4) + text)
                for c, x in zip(asked_, ask(ours, [f"core-file {out}", *asked_], size=20)[1:]):
                    part = needs.get(c.split()[1])
                    if part is None or part in places and part in parts:
                        n += 1
                        if re.sub(r"^\$\d+ = ", "", x) != re.sub(r"^\$\d+ = ", "", known[c]):
                            bad.append((f"registers laid out as on {way}, {'said' if said else 'not said'}: {c}", known[c], x))
        return n, bad

    blind = set()
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as folder, concurrent.futures.ThreadPoolExecutor(6) as pool:
        made = list(pool.map(written, [(folder, row) for row in CORES.items()]))
        # The kernel writes one too, if this machine lets it, or its service keeps it
        rows = [(program, what, who, path) for program, what, files in made for who, path in files.items()]
        subprocess.run(["bash", "-c", ulimit + f"cd {folder}; {made[0][0]} fault"], stdin=subprocess.DEVNULL, capture_output=True)
        rows += [(made[0][0], "signals fault", "the kernel", str(p)) for p in pathlib.Path(folder).glob("core*")]
        asked, wrong = 0, []
        for n, bad in pool.map(one, rows):
            asked += n
            wrong += bad
        for bad in pool.map(damaged, [(i, made[i % 2][2]["npkdebug"]) for i in range(120)]):
            asked += 1
            wrong += bad
        n, bad = relaid(made[0][2]["npkdebug"])
        asked += n
        wrong += bad
    if blind:
        print(f"cores: gdb can't read this processor's wide registers from the files by {' and '.join(sorted(blind))}, so they weren't compared")
    return asked, wrong


def strings(ours):
    """Texts made at random: runs, characters of several bytes, bytes that are none, and an end at every place."""
    chance, count = random.Random(5), 800

    def one():
        out = []
        while len(out) < 300:
            roll = chance.random()
            if roll < 0.35:
                out += [0] * chance.choice([1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 15, 16, 20])
            elif roll < 0.6:
                out += [chance.randrange(32, 127) for _ in range(chance.randrange(1, 12))]
            elif roll < 0.7:
                out += [chance.randrange(32, 127)] * chance.randrange(8, 20)
            elif roll < 0.85:
                out += list(chr(chance.choice([0xE4, 0x724, 0x20AC, 0x1F600, 0x378, 0x300, 0x85, 0xA0])).encode())
            else:
                out += [chance.randrange(128, 256) for _ in range(chance.randrange(1, 6))]
        return out[:chance.choice([300, 250, 210, 202, 201, 200, 40, 7])]

    def signs(text):
        """One after the other, so that it doesn't matter how they're put together, and what comes behind them."""
        front, sign, end = text.partition("<incomplete sequence")
        out = []
        for one, times, many in re.findall(r"""'(\\\d{3}|\\.|.)' <repeats (\d+) times>|"((?:\\\d{3}|\\.|[^"\\])*)\"""", front):
            out += [one] * int(times) if times else re.findall(r"\\\d{3}|\\.|.", many)
        return out, sign + end

    def same(theirs, mine):
        """gdb leaves out what stands in front of an incomplete character (doc 02 §9)."""
        (x, end), (y, other) = signs(theirs), signs(mine)
        more = y[len(x):]                              # one character, which may be shown as several bytes
        return end != "" and end == other and x == y[:len(x)] and (len(more) == 1 or 1 < len(more) <= 4 and all(re.fullmatch(r"\\\d{3}", m) for m in more))

    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as folder:
        source = "".join(f"{chance.choice(['char', 'unsigned char'])} a{i}[] = {{{', '.join(f'(char){x}' for x in one())}}};\n" for i in range(count))
        pathlib.Path(folder, "texts.c").write_text(source + "int main(void) { return 0; }\n")
        subprocess.run(["gcc", "-w", "-g", "texts.c", "-o", "texts"], cwd=folder, check=True)
        commands = [c for i in range(count) for c in ([f"print a{i}"] if i % 4 else ["set print elements 20", f"print a{i}", "set print elements 200"])]
        theirs, mine = (ask(tool, commands, program=("texts",), folder=folder, size=len(commands)) for tool in (run.GDB, ours))
    rows = [(c, talks_.plain(x), talks_.plain(y)) for c, x, y in zip(commands, theirs, mine)]
    return len(rows), [r for r in rows if r[1] != r[2] and not same(*r[1:])]


def calls(ours):
    with tempfile.TemporaryDirectory() as folder:
        return calls_.run(ours, pathlib.Path(folder))


# --- kept ---------------------------------------------------------------------------------------------------------------

GOES_BACK = re.compile(r"reverse-|r(s|n|c|si|ni)$|record goto|goto-bookmark")
# What belongs to the recording that was there before
TAKES_ALONG = re.compile(r"bookmark|set exec-direction|record stop|kill")


def kept(ours):
    """The same talk twice, and both times npkdebug answers: from memory, and from a file. That's until the program would go on behind the recording, or something is changed."""
    def even(text):
        text = talks_.plain(text).replace("record-core", "record-full").replace("Following forward execution will be added to history.\n", "").replace("Record mode:", "Replay mode:")
        return re.sub(r"(Current|Highest|Lowest) .*\n|.* instructions.*\n", "", text)

    def one(name):
        program, talk = talks_.TALKS[name]
        commands = [*talks_.SETUP, *talk()]
        begun = next((i for i, c in enumerate(commands) if re.fullmatch(r"(target )?rec(ord)?( full|-full)?", c)), len(commands))
        at = next((i for i, c in enumerate(commands) if i > begun and GOES_BACK.match(c)), None)
        if at is None or any(TAKES_ALONG.match(c) for c in commands[begun:at]):
            return 0, []
        with tempfile.TemporaryDirectory(prefix="npkdebug-kept-") as folder:
            again = [f"record save {folder}/kept", "kill", f"record full restore {folder}/kept", "record goto end"]
            more = {"program": (str(harness.build(program)),), "folder": str(harness.SOURCES), "size": len(commands) + 4}
            live, filed = ask(ours, commands, **more), ask(ours, [*commands[:at], *again, *commands[at:]], **more)
        if "Saved recording" not in filed[at]:
            return 1, [(f"{name}: record save", "Saved recording", filed[at])]
        bad, was_back = [], False
        for i in range(at, len(commands)):
            # The program itself stands at the end still, and records on
            if not was_back and not GOES_BACK.match(commands[i]) and "Reached end" in filed[i + 4] and "Reached end" not in live[i]:
                break
            was_back |= bool(GOES_BACK.match(commands[i])) and not re.search("Reached end|Already at", live[i])
            if re.search("nothing in it can be changed|without a process to debug|the program can't go on from here", filed[i + 4]):
                break
            if even(live[i]) != even(filed[i + 4]):
                bad.append((f"{name}: {commands[i]}", live[i], filed[i + 4]))
            if "Following forward execution" in live[i]:
                break
        return i - at, bad

    asked, wrong = 0, []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for n, bad in pool.map(one, [n for n in talks_.TALKS if n.startswith("tape")]):
            asked += n
            wrong += bad
    return asked, wrong


def apart(theirs, ours):
    """Two answers from the first line on that differs, for a long one is the same for most of its length."""
    a, b = theirs.split("\n"), ours.split("\n")
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    # Also a line may be long
    x, y = "\n".join(a[n:]), "\n".join(b[n:])
    k = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    k = max(0, k - 150)
    where = "" if n == 0 else f"(line {n + 1}) "
    return where + repr(x[k:k + 400]), where + repr(y[k:k + 400])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    parser.add_argument("--all", action="store_true", help="show every difference, and not only the first twelve")
    parser.add_argument("--only")
    parser.add_argument("parts", nargs="*")
    a = parser.parse_args()
    if a.only:
        talks_.TALKS = {k: v for k, v in talks_.TALKS.items() if any(w in k for w in a.only.split(","))}
        assert talks_.TALKS, f"no talk has {a.only} in its name"
    parts = {"names": names, "settings": settings, "lines": lines, "talks": talks, "typed": typed, "ways": ways, "narrow": narrow, "libraries": libraries, "beginnings": beginnings, "options": options, "refused": refused, "deep": deep, "headers": headers, "own": own_colours, "terminals": terminals, "background": background, "calls": calls, "threads": threads, "cores": cores, "strings": strings, "kept": kept}
    bad = 0
    chosen = a.parts or list(parts)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for part, (asked, wrong) in zip(chosen, pool.map(lambda p: parts[p]([os.path.abspath(a.tool) if "/" in a.tool else a.tool, *run.GDB[-2:]]), chosen)):
            bad += len(wrong)
            for command, theirs, ours in wrong if a.all else wrong[:12]:
                x, y = apart(theirs, ours)
                print(f"{part}: {command}\n  {'memory:   ' if part == 'kept' else 'gdb:      '}{x}\n  {'file:     ' if part == 'kept' else 'npkdebug: '}{y}")
            print(f"{part}: {asked - len(wrong)} of {asked} have {'the same answer from a file' if part == 'kept' else 'gdb' + chr(39) + 's answer'}")
    if CUT:
        print(f"gdb can't record to the end, for this machine's libraries have instructions that it doesn't know: {', '.join(sorted(set(CUT)))}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
