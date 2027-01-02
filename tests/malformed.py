#!/usr/bin/env python3
"""Damaged files end with an answer or an error, and with nothing worse (AT-12, plan doc 05 §5).

    tests/malformed.py [--tool PROGRAM] [--count N] [--first N] [--keep N] [SORT...]

Each number makes one input, always the same one: a file of some sort, and what's done to it. Bytes are changed, missing, doubled and
swapped, fields get values at their limits, and references lead to where they come from. Then npkdebug is asked about all that it has to
do with. It may find errors, but it doesn't crash, needs no more than 5 seconds and 512 MiB, and leaves no file behind.

--keep N    only writes the files of input N into build/malformed/N and says how npkdebug is called

programs    a program or its debug information, of versions 2 to 5, from GCC, Clang and rustc, packed, with macros, or of Nitpick's compiler
split       its .dwo file, the package of those, or what it shares with another one
rules       how the stack is gone up, while the program itself is whole and runs
cores       a core file
tapes       a recording that was kept in a file
scripts     commands, written down
views       how values are shown
expressions two hundred expressions, of which hardly one makes sense
talks       what an editor says in the Debug Adapter Protocol, and a front end in gdb/MI

A damaged program is never run.
"""
import argparse
import concurrent.futures
import json
import multiprocessing
import os
import pathlib
import random
import resource
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402

SECONDS, MEGABYTES = 5, 512
SETTINGS = ["set width 0", "set height 0", "set confirm off", "set max-completions 50"]


# --- what's in a file ---------------------------------------------------------------------------------------------------------------------


def sections(data):
    """The sections of an ELF file: name, place and length. Nothing, if it isn't one."""
    try:
        at, each, count, names = struct.unpack_from("<Q", data, 40)[0], *struct.unpack_from("<HHH", data, 58)
        rows = [struct.unpack_from("<IIQQQQ", data, at + i * each) for i in range(count)]
        texts = rows[names][4]
        return [(data[texts + r[0]:data.index(b"\0", texts + r[0])].decode(), r[4], r[5]) for r in rows if r[1] not in (0, 8) and r[5]] + [("headers", at, each * count), ("head", 0, 64)]
    except (struct.error, ValueError, IndexError, UnicodeDecodeError, OverflowError):
        return []


def places(data, wanted, chance):
    """Where the damage goes: most of the time into one of the sections that matter, or anywhere."""
    there = [s for s in sections(data) if any(s[0].startswith(w) for w in wanted)] if wanted else []
    if there and chance.random() < 0.9:
        _, at, size = chance.choice(there)
        size = min(size, len(data) - at)
        # Heads are where most goes wrong
        return at, min(size, chance.choice([16, 64, 256, 4096, size])) if size > 0 else 1
    return 0, len(data)


LIMITS = [0, 1, 0x7F, 0x80, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0xFFFFFFF0, 0xFFFFFFFE, 0x7FFFFFFFFFFFFFFF, 0x8000000000000000, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFF0]


def damaged(data, wanted, chance):
    data = bytearray(data)
    for _ in range(chance.choice([1, 1, 1, 2, 3, 8, 30])):
        if len(data) < 2:
            break
        at, size = places(bytes(data), wanted, chance)
        size = max(1, size)
        i = min(at + chance.randrange(size), len(data) - 1)
        way = chance.randrange(9)
        if way == 0:
            data[i] = chance.randrange(256)
        elif way == 1:
            data[i] ^= 1 << chance.randrange(8)
        elif way == 2:                                        # cut short
            if chance.random() < 0.3:
                del data[i:]
        elif way == 3:                                        # a piece is missing
            del data[i:i + chance.choice([1, 2, 4, 8, 100])]
        elif way == 4:                                        # or there twice
            piece = data[i:i + chance.choice([1, 4, 16, 300])]
            data[i:i] = piece
        elif way == 5:                                        # two change places
            n, k = chance.choice([1, 4, 8, 24]), min(at + chance.randrange(size), len(data) - 1)
            a, b = bytes(data[i:i + n]), bytes(data[k:k + n])
            data[i:i + len(b)], data[k:k + len(a)] = b, a
        elif way == 6:                                        # a field at its limit
            n = chance.choice([1, 2, 4, 8])
            data[i:i + n] = (chance.choice(LIMITS) & ((1 << (8 * n)) - 1)).to_bytes(n, "little")
        elif way == 7:                                        # a reference to somewhere near, or to itself
            to = chance.choice([i - at, max(0, i - at - chance.randrange(64)), chance.randrange(size), 0, 11, 12])
            data[i:i + 4] = (to & 0xFFFFFFFF).to_bytes(4, "little")
        else:                                                 # all ones, or nothing, for a while
            n = chance.choice([3, 10, 40])
            data[i:i + n] = bytes([chance.choice([0, 255, 128, 1])]) * n
    return bytes(data)


def damaged_text(text, chance):
    """Lines of a text: some gone, doubled, mixed, cut, with odd characters in them."""
    lines = text.split("\n")
    for _ in range(chance.choice([1, 2, 5, 12])):
        i = chance.randrange(len(lines))
        way = chance.randrange(8)
        line = lines[i]
        k = chance.randrange(len(line) + 1)
        if way == 0:
            del lines[i]
            lines = lines or [""]
        elif way == 1:
            lines.insert(chance.randrange(len(lines)), line)
        elif way == 2:
            lines[i] = line[:k]
        elif way == 3:
            lines[i] = line[:k] + chance.choice(["(", ")", '"', "'", "\\", "$", "*", "{", "}", "[", "]", "::", "<", "\x00", "\xff", "é", "\t", "%n", "@", "`", "#", ",", "-", "99999999999999999999", "-1", "0x", "..."]) + line[k:]
        elif way == 4:
            lines[i] = line[k:] + line[:k]
        elif way == 5:
            other = chance.choice(lines)
            lines[i] = line[:k] + other[chance.randrange(len(other) + 1):]
        elif way == 6:
            lines[i] = line + line[k:] * chance.choice([1, 20, 2000])
        else:
            words = line.split(" ")
            chance.shuffle(words)
            lines[i] = " ".join(words)
        # A line that's made longer again and again would soon fill the memory
        lines[i % len(lines)] = lines[i % len(lines)][:100000]
    return "\n".join(lines)


# --- what's asked -------------------------------------------------------------------------------------------------------------------------

# Nothing here runs the program
ABOUT_PROGRAM = ["info files", "info functions a", "info variables a", "info types a", "info sources", "list main", "info line main", "info scope main", "break main", "info breakpoints", "disassemble /s main",
                 "ptype struct pair", "print sizeof(struct pair)", "whatis main", "print main", "info address main", "info symbol main", "x/12i main", "x/8xb &main", "print *&names", "print names", "info macro FIRST",
                 "macro expand TWICE(FIRST)", "info source", "maintenance info line-table", "complete print m", "complete break m", "rbreak ^tw", "info types .", "info functions .", "info variables .", "list 1,20", "info line 7",
                 "ptype pair", "print all", "ptype all", "ptype int", "info symbol 0x401136", "info sharedlibrary", "add-symbol-file {it} 0x10000"]
WHILE_IT_RUNS = ["break add", "break leaf", "run", "bt", "info frame", "info registers rip", "up", "info frame", "info locals", "up 3", "info args", "down", "finish", "next", "step", "bt full", "bt -3", "x/4i $pc", "until", "frame function main", "stepi 20", "bt", "kill"]
ABOUT_CORE = ["info threads", "bt 20", "info registers", "info auxv", "info proc mappings", "info files", "x/40xb $sp", "print $_siginfo", "info sharedlibrary", "thread apply all bt 5", "info locals", "up", "info frame", "print $_exitcode", "x/20i $pc", "info proc", "info signals", "p/x $xmm0", "info all-registers"]
ABOUT_TAPE = ["info record", "continue", "reverse-continue", "stepi 40", "reverse-stepi 5", "next", "reverse-next", "step 3", "reverse-step", "finish", "reverse-finish", "bt 20", "info registers", "x/40xb $sp", "info proc mappings", "info sharedlibrary", "print $_siginfo", "goto-bookmark end",
              "record goto begin", "break leaf", "break handler", "watch *(int *) $sp", "print leaf(2)", "set $rax = 5", "print $_exitcode", "checkpoint", "info threads", "record save again", "detach", "kill", "record stop", "handle SIGUSR1 nostop", "info auxv"]
SCRIPT = """set $i = 0
while $i < 5
  print $i * 3
  if $i % 2 == 0
    printf "%d %s\\n", $i, "even"
  else
    echo odd\\n
  end
  set $i = $i + 1
end
define twice
  print $arg0 * 2
  if $argc > 1
    twice $arg1
  end
end
twice 4 5
document twice
Doubles numbers.
end
help twice
break add if a > 2
commands
  silent
  print a
  continue
end
tbreak leaf
info breakpoints
ptype struct { int a; char b[3]; }
print {int [3]} &matrix
print/x (char) 65 + 'a' * 2 - sizeof (long)
list add,+3
info line 12
set print pretty on
show print pretty
display/i main
info display
x/4xw main
print $_strlen("abc") + $_gdb_setting("width")
python print(1)
alias pp = print
pp 1.5e300 * 1e10
print -elements 3 -- "abcdef"
macro define F(a, b) a ## b + #a
print F(1, 2)
complete info b
eval "print %d", 4 + 4
output 1 + 2
skip function add
info skip
catch syscall write
save breakpoints saved.txt
source saved.txt
"""
VIEWS = (ROOT / "tests/programs/containers.view").read_text() if (ROOT / "tests/programs/containers.view").exists() else ""
DEBUG = [".debug_info", ".debug_abbrev", ".debug_line", ".debug_str", ".debug_rnglists", ".debug_loclists", ".debug_ranges", ".debug_loc", ".debug_macro", ".debug_macinfo", ".debug_types", ".debug_addr", ".debug_cu_index", ".debug_tu_index", ".debug_str_offsets"]
LINKS = [".symtab", ".strtab", ".dynsym", ".dynstr", ".dynamic", ".rela", ".gnu", ".note", ".eh_frame", ".plt", ".got", ".debug_names", ".gdb_index", ".npk", "headers", "head"]
PROGRAMS = ["calls", "values", "values-dwarf4", "values-dwarf3", "values-types", "values-clang", "values-packed", "values-zstd", "fast", "pieces", "pieces-clang", "classes", "overloads", "folded-2", "calls-static", "calls-stripped", "definitions", "definitions-4", "definitions-old", "rusty", "traps", "errors", "library", "threads", "macros"]
SPLIT = [("parted", "-parted.dwo"), ("parted-fast", "-parted.dwo"), ("parted-4", "-parted_two.dwo"), ("parted-types", "-parted.dwo"), ("parted-types5", "-parted.dwo"), ("parted-packed", ".dwp"), ("parted-packed4", ".dwp"), ("parted-many", ".dwp"), ("parted-shared", ".common")]
RUNS = ["calls", "values", "fast", "parts", "threads"]


def asked(commands):
    return [w for c in commands for w in ("-ex", c)]


def dap_talk(program):
    steps = [("initialize", {"adapterID": "x", "linesStartAt1": True}), ("launch", {"program": program}), ("setBreakpoints", {"source": {"path": "calls.c"}, "breakpoints": [{"line": 12}]}), ("setFunctionBreakpoints", {"breakpoints": [{"name": "leaf"}]}),
             ("configurationDone", {}), ("threads", {}), ("stackTrace", {"threadId": 1}), ("scopes", {"frameId": 1}), ("variables", {"variablesReference": 1}), ("evaluate", {"expression": "1+2", "frameId": 1}), ("next", {"threadId": 1}), ("disassemble", {"memoryReference": "0x401136", "instructionCount": 5}),
             ("readMemory", {"memoryReference": "0x401136", "count": 16}), ("disconnect", {"terminateDebuggee": True})]
    return [json.dumps({"seq": i + 1, "type": "request", "command": c, "arguments": a}) for i, (c, a) in enumerate(steps)]


MI_TALK = """-gdb-version
1-file-list-exec-source-files
-break-insert main
-break-insert -t -c "1 == 1" leaf
2-exec-run
-stack-list-frames
-stack-list-variables --all-values
-var-create - * 1+2
-var-create x * $sp
-var-list-children --all-values x
-data-evaluate-expression "1 + 2"
-data-read-memory-bytes $sp 16
-data-list-register-values x 0 1 2
-data-disassemble -s $pc -e "$pc + 20" -- 0
-thread-info
-exec-next
-exec-continue
-interpreter-exec console "info breakpoints"
-gdb-exit
"""


EVENTS_AT = 21          # the word that says how many events there are, and then come as many times
EVENT_WORDS = 20


def damaged_tape(data, chance):
    """Nearly all that a wrong recording could do harm with is in its words, eight bytes each (src/tape/format.npk)."""
    if chance.random() < 0.15:
        return damaged(data, [], chance)
    data = bytearray(data)
    at, count = struct.unpack_from("<QQ", data, 24)
    events, = struct.unpack_from("<Q", data, at + 8 * EVENTS_AT)
    first = EVENTS_AT + 1
    signals = [i for i in range(first, first + events * EVENT_WORDS, EVENT_WORDS) if struct.unpack_from("<Q", data, at + 8 * i)[0]]          # all that aren't system calls
    for _ in range(chance.choice([1, 1, 1, 1, 1, 2, 3, 8])):
        # The numbers of parts, of pieces of memory and of events are spread thinly among the events themselves
        i = at + 8 * chance.choice([chance.randrange(count), chance.randrange(min(count, 60)), count - 1 - chance.randrange(min(count, 3000))])
        if signals and chance.random() < 0.4:
            i = at + 8 * (chance.choice(signals) + chance.randrange(EVENT_WORDS))
        if chance.random() < 0.05:
            i = chance.choice([16, 24, 32])
        word, = struct.unpack_from("<Q", data, i)
        other, = struct.unpack_from("<Q", data, at + 8 * chance.randrange(count))
        word = chance.choice([chance.choice(LIMITS), other, word + chance.choice([1, 8, 4096, -1, -8, -4096]), word ^ (1 << chance.randrange(64)), len(data) - chance.choice([0, 1, 8, 200]), 0, 1, 2])
        struct.pack_into("<Q", data, i, word & 0xFFFFFFFFFFFFFFFF)
    return bytes(data)


class Input:
    """One input: the files that it needs, and how npkdebug is called."""

    def __init__(self, number, sorts, folder):
        chance = random.Random(number)
        self.sort = sorts[number % len(sorts)]
        self.folder, self.stdin, self.typed = folder, b"", False
        getattr(self, self.sort)(chance)

    def write(self, name, data):
        path = self.folder / name
        path.write_bytes(data)
        return path

    def programs(self, chance):
        name = chance.choice(PROGRAMS)
        data = harness.build(name).read_bytes()
        it = self.write("it", damaged(data, chance.choice([DEBUG, DEBUG, LINKS, []]), chance))
        self.words = [*asked([c.format(it=it) for c in chance.sample(ABOUT_PROGRAM, 14)]), str(it)]
        self.what = name

    def split(self, chance):
        name, end = chance.choice(SPLIT)
        built = harness.build(name)
        # The program names its files with the whole path, so the good one is given and the other file lies beside it
        self.write("it", built.read_bytes())
        other = damaged(pathlib.Path(str(built) + end).read_bytes(), chance.choice([DEBUG, DEBUG, LINKS, []]), chance)
        it = self.folder / "it"
        if end == ".dwp":
            self.write("it.dwp", other)
        else:
            data = it.read_bytes()
            # The name has room for a shorter one, and the rest of it is zeros
            path = str(self.write("o", other)).encode()
            old = (str(built) + end).encode()
            i = data.find(old + b"\0")
            while i >= 0 and len(path) <= len(old):
                data = data[:i] + path + b"\0" * (len(old) - len(path)) + data[i + len(old):]
                i = data.find(old + b"\0", i + 1)
            it.write_bytes(data)
        self.words = [*asked([c.format(it=it) for c in chance.sample(ABOUT_PROGRAM, 14)]), str(it)]
        self.what = name + end

    def rules(self, chance):
        name = chance.choice(RUNS)
        good = harness.build(name)
        data = good.read_bytes()
        it = self.write("it", damaged(data, chance.choice([[".eh_frame"], [".eh_frame", ".debug_frame"], DEBUG, [".symtab"]]), chance))
        self.words = asked([f"exec-file {good}", f"symbol-file {it}", *WHILE_IT_RUNS[:2], "break *0x401136", *WHILE_IT_RUNS[2:]])
        self.what = name

    def cores(self, chance):
        program, core = chance.choice(CORES)
        bad = self.write("core", damaged(core.read_bytes(), chance.choice([["head"], []]), chance) if chance.random() < 0.7 else damaged(core.read_bytes()[:4096], [], chance) + core.read_bytes()[4096:])
        self.words = [*asked([*chance.sample(ABOUT_CORE, 10)]), str(program), str(bad)]
        self.what = core.name

    def tapes(self, chance):
        program, tape = chance.choice(TAPES)
        bad = self.write("tape", damaged_tape(tape.read_bytes(), chance))
        self.words = ["-tape", str(bad), *asked(["continue", "reverse-continue", *chance.sample(ABOUT_TAPE, 10)]), str(program)]
        self.what = tape.name

    def scripts(self, chance):
        path = self.write("script", damaged_text(SCRIPT, chance).encode("utf-8", "surrogateescape"))
        self.words = ["-x", str(path), str(harness.build("values"))]
        self.what = "script"

    def views(self, chance):
        path = self.write("it.view", damaged_text(VIEWS, chance).encode("utf-8", "surrogateescape"))
        self.words = [*asked(["break show", "run", "up", f"source {path}", "info views", "info locals", "print all", "up", "info locals"]), str(harness.build("containers"))]
        self.what = "views"

    def talks(self, chance):
        program = str(harness.build("calls"))
        if chance.random() < 0.5:
            said = b""
            for text in damaged_text("\n".join(dap_talk(program)), chance).split("\n"):
                body = text.encode("utf-8", "surrogateescape")
                n = len(body) if chance.random() < 0.97 else chance.choice([0, 1, len(body) + 1, len(body) - 1, 10 ** 12, -5])
                said += b"Content-Length: %d\r\n\r\n" % n + body
            self.stdin = said if chance.random() < 0.7 else damaged(said, [], chance)
            self.words = ["-i=dap"]
            self.what = "dap"
        else:
            self.stdin = damaged_text(MI_TALK, chance).encode("utf-8", "surrogateescape")
            self.words = ["-i=mi", program]
            self.what = "mi"


    def expressions(self, chance):
        good = [c[6:] for c in (ROOT / "tests/questions/oddities.txt").read_text().splitlines() + WORTH if c.startswith("print ")]
        texts = []
        for _ in range(200):
            way = chance.randrange(4)
            if way == 0:
                t = " ".join(chance.choice(PARTS) for _ in range(chance.choice([1, 2, 4, 8, 20])))
            elif way == 1:
                t = damaged_text(chance.choice(good), chance).replace("\n", " ")
            elif way == 2:
                t = "".join(chance.choice(PARTS) + chance.choice(["", " "]) for _ in range(chance.choice([3, 9])))
            else:                                             # one within another
                t = chance.choice(good)
                for _ in range(chance.choice([1, 3, 10])):
                    t = chance.choice(["({})", "-{}", "*{}", "&{}", "sizeof({})", "(char){}", "{} + {}", "{}[1]", "{}.x", "{{int}}{}", "{} ? {} : 1", "$a = {}", "f({}, {})", "!{}", "{}@3"]).replace("{}", t)[:3000].replace("{{", "{").replace("}}", "}")
            texts.append(chance.choice(["print ", "print ", "print/x ", "ptype ", "whatis ", "output ", "print &", "x/2x ", "display ", "set var "]) + t)
        # By a file, for a zero or an end of line can't be in a word
        path = self.write("script", "\n".join(f"{c}" for c in texts).replace("\x00", "").encode("utf-8", "surrogateescape"))
        self.stdin = path.read_bytes()
        name = chance.choice(["values", "oddities", "classes", "rusty", "definitions"])
        self.words = [*asked(["break main", "run"] if chance.random() < 0.3 else []), str(harness.build(name))]
        self.typed = True
        self.what = name


PARTS = ["(", ")", "[", "]", "{", "}", "+", "-", "*", "/", "%", "&", "|", "^", "~", "!", "<", ">", "=", "==", "<=", "&&", "||", "<<", ">>", "->", ".", "::", ",", "?", ":", "@", "$", "$1", "$$", "$rip", "$a", "1", "0", "0x1f", "1.5", "1e400", "'a'", '"text"', "'", '"', "\\", "sizeof", "int", "char", "struct", "unsigned", "long",
         "double", "main", "all", "counter", "values", "const", "void", "__typeof__", "_Complex", "this", "operator", "template", "<int>", "099", "1u", "1.5f", "0b12", "if", "$_siginfo", "$_exitcode", "$_strlen", "\u00e9", "99999999999999999999", "-9223372036854775808", "{int}", "{int [3]}", "%n", "#", "`", ";", "\t", "//", "/*", "L'x'", "u8"]
WORTH = ["print " + e for e in ["all", "&all", "*&all", "all.name", "counter + 1", "matrix[1][2]", "words[0]@3", "show", "*show", "sizeof(struct pair)", "(long)&counter", "{int [3]}&matrix", "counter == 41 && !0", "$rip", "$_", "main", "(char)65", "-1 / 0", "1 << 70", "1.0 / 3", "'values.c'::counter", "counter ? 1 : 2", "$a = $b = 3", "~counter++", "&matrix[1]", "shop::stock", "Item::made"]]
SORTS = ["programs", "split", "rules", "cores", "tapes", "scripts", "views", "expressions", "talks"]
CORES = []
TAPES = []


def make_cores(tool, folder):
    """Core files of a few programs that stand somewhere, written by npkdebug."""
    for name, place in (("calls", "leaf"), ("threads", "main"), ("values", "show")):
        program, path = harness.build(name), folder / f"core.{name}"
        subprocess.run([tool, "-q", "-nx", "-batch", *asked([f"break {place}", "run", f"generate-core-file {path}"]), str(program)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, cwd=folder)
        if path.exists():
            CORES.append((program, path))
    assert CORES, "no core file could be written"


def make_tapes(tool, folder):
    """Recordings of a few programs, with signals, calls and changes by hand."""
    for name, commands in (("calls", ["break leaf", "run", "record", "continue 2", "set $rax = 7", "next 3"]), ("signals", ["break main", "run", "record", "continue", "continue", "continue"]),
                           ("sudden", ["handle SIGALRM stop print", "break main", "run x", "record", "continue", "continue"])):
        program, path = harness.build(name), folder / f"tape.{name}"
        subprocess.run([tool, "-q", "-nx", "-batch", *asked([*commands, f"record save {path}"]), str(program)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, cwd=folder)
        if path.exists():
            TAPES.append((program, path))
    assert len(TAPES) == 3, "no recording could be written"


def limited():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (4 * SECONDS, 4 * SECONDS + 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))


def tried(tool, number, sorts, folder):
    """What went wrong with an input, or nothing."""
    x = Input(number, sorts, folder)
    before = {p.name for p in folder.iterdir()}
    words = [tool, "-q", "-nx", *([] if x.typed else ["-batch"]), *asked(SETTINGS), *x.words]
    env = {"PATH": "/usr/bin:/bin", "HOME": str(folder), "LC_ALL": "C.UTF-8", "TERM": "dumb"}
    began = time.monotonic()
    p = subprocess.Popen(words, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=folder, env=env, start_new_session=True, preexec_fn=limited)
    late = threading.Event()

    def stop():
        late.set()
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    watch = threading.Timer(LATE, stop)
    watch.start()
    asked_to_end = []

    def interrupt():
        # A script may have become a loop without an end, or a program that's played, and then it's Ctrl-C that ends it
        while p.returncode is None and not late.is_set():
            asked_to_end.append(1)
            os.kill(p.pid, signal.SIGINT)
            time.sleep(0.5)
    press = threading.Timer(4, interrupt)
    if x.sort in ("scripts", "tapes"):
        press.start()
    said = []

    def listen():
        said.append(p.stdout.read(8 << 20))
        while p.stdout.read(1 << 20):                         # nobody needs more, but npkdebug wants to get rid of it
            pass
    reader = threading.Thread(target=listen)
    reader.start()
    try:
        p.stdin.write(x.stdin)
        p.stdin.close()
    except (BrokenPipeError, ConnectionResetError):
        pass
    reader.join()
    _, state, used = os.wait4(p.pid, 0)
    watch.cancel()
    press.cancel()
    p.returncode = os.waitstatus_to_exitcode(state)
    p.stdout.close()
    try:
        os.killpg(p.pid, signal.SIGKILL)                      # a program that it started and lost
        left = True
    except ProcessLookupError:
        left = False
    seconds, text = used.ru_utime + used.ru_stime, (said or [b""])[0].decode("utf-8", "replace")
    wrong = []
    if late.is_set():
        wrong.append(f"it hadn't ended after {LATE} seconds")
    elif p.returncode not in (0, 1):
        wrong.append(f"it ended with {p.returncode}")
    if seconds > SECONDS and not asked_to_end:
        wrong.append(f"it took {seconds:.1f} seconds")
    if used.ru_maxrss > MEGABYTES << 10:
        wrong.append(f"it took {used.ru_maxrss >> 10} MiB")
    if left and not late.is_set():
        wrong.append("a program that it started still ran")
    more = {q.name for q in folder.iterdir()} - before - {"saved.txt"}
    if more - {"again"} and x.sort not in ("scripts", "talks"):
        wrong.append(f"it left {', '.join(sorted(more - {'again'}))} behind")
    if not wrong:
        return ""
    last = [line for line in text.splitlines() if line.strip()][-2:]
    return f"{number} ({x.sort}, {x.what}): {' and '.join(wrong)}, after {time.monotonic() - began:.1f} s\n    " + "\n    ".join(line[:300] for line in last)


LATE = 30
SHARE = 500
HERE = {}


def begun(tool, sorts, top, cores, tapes):
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))        # whatever goes wrong here mustn't take the machine's memory
    HERE.update(tool=tool, sorts=sorts, top=top)
    CORES[:] = cores
    TAPES[:] = tapes


def one(number):
    folder = HERE["top"] / str(number)
    folder.mkdir()
    try:
        return tried(HERE["tool"], number, HERE["sorts"], folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    parser.add_argument("--count", type=int, default=int(os.environ.get("MALFORMED_COUNT", 5000)))
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--keep", type=int)
    parser.add_argument("sorts", nargs="*")
    a = parser.parse_args()
    sorts = a.sorts or SORTS
    tool = os.path.abspath(a.tool)
    harness.build_all([*PROGRAMS, *(n for n, _ in SPLIT), *RUNS, "containers", "oddities"])
    with tempfile.TemporaryDirectory(prefix="m", dir=os.environ.get("TMPDIR")) as top:
        top = pathlib.Path(top)
        make_cores(tool, top)
        if "tapes" in sorts:
            make_tapes(tool, top)
        if a.keep is not None:
            folder = ROOT / "build/malformed" / str(a.keep)
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            for i, (program, core) in enumerate(CORES):
                shutil.copy(core, folder / core.name)
                CORES[i] = (program, folder / core.name)
            for i, (program, tape) in enumerate(TAPES):
                shutil.copy(tape, folder / tape.name)
                TAPES[i] = (program, folder / tape.name)
            x = Input(a.keep, sorts, folder)
            (folder / "stdin").write_bytes(x.stdin)
            print(" ".join("'" + w.replace("'", "'\\''") + "'" if set(w) - set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_=./") else w for w in [tool, "-q", "-nx", *([] if x.typed else ["-batch"]), *asked(SETTINGS), *x.words]) + f" < {folder}/stdin")
            return 0

        # What a process takes at most counts from before it became another program, so none of those that start it may be large. They get
        # a limited share each: with `max_tasks_per_child` a pool of few workers never ends (Python's issue 115634)
        workers = int(os.environ.get("JOBS", 0)) or max(2, len(os.sched_getaffinity(0)) - 2)
        bad = []
        for first in range(a.first, a.first + a.count, SHARE * workers):
            some = range(first, min(first + SHARE * workers, a.first + a.count))
            with concurrent.futures.ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"), initializer=begun, initargs=(tool, sorts, top, CORES, TAPES)) as pool:
                bad += [wrong for wrong in pool.map(one, some, chunksize=10) if wrong]
    print("\n".join(bad[:40]))
    print(f"{a.count - len(bad)} of {a.count} damaged inputs end with an answer or an error")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
