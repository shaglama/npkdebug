#!/usr/bin/env python3
"""A recording plays as it was made, forwards and backwards (AT-21, plan doc 05 §9).

    tests/tape.py [--tool PROGRAM] [--show] [WORD...]

Each program is recorded up to its end. Then npkdebug goes back to the beginning, plays it again five times, and goes back once more
from stop to stop. Each time it has to come by the same places with the same registers, and at up to twenty of them a core file says
that all memory is the same too. At random places an instruction back and one forward lead to where it was, and ninety of them forward
one by one and back again lead by the same registers. What the program has written is there once, however often it's played.

Then the recording is saved, and another npkdebug opens the file, where there's no program any more. It plays it forwards and backwards,
and has to come by the same places with the same registers and the same memory.

tests/programs/outside.c brings in what comes from outside, one way after the other, and stops where it knows more. Programs of the
system stop at each of their system calls, from their first instruction on. What can't be recorded is named, and the program goes on.

With WORDs only programs with one of them in their name are tried. --show prints what was typed and what came of it.
"""
import argparse
import concurrent.futures
import hashlib
import os
import pathlib
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests/cases")]
import harness  # noqa: E402
import turns  # noqa: E402

LIMIT = int(os.environ.get("TAPE_LIMIT", "900"))         # seconds for one program
WAYS = ["clocks", "ticking", "chance", "memory", "files", "children", "sockets", "waiting", "alarms", "seldom", "faults", "wanted", "wide", "sorting"]
# In the folder that `folder` makes
SYSTEM = {
    "true": "true", "echo": "echo one two", "cat": "cat text", "sort": "sort --parallel=1 -r text", "sort-n": "sort --parallel=1 -n numbers", "wc": "wc text numbers", "date": "date -u +%s.%N", "env": "env",
    "id": "id", "stat": "stat text", "ls": "ls -la", "uname": "uname -a", "seq": "seq 1 3000", "head": "head -n 5 numbers", "tail": "tail -n 5 numbers", "md5sum": "md5sum text numbers",
    "sha256sum": "sha256sum text", "base64": "base64 text", "od": "od -x -N 1600 text", "printf": "printf %08.3f 3.25", "find": "find . -name 'te*'", "grep": "grep -n o text", "sed": "sed s/o/0/g text",
    "awk": "awk '{s+=$1}END{print(s)}' numbers", "tr": "tr a-z A-Z", "df": "df .", "expr": "expr 6 '*' 7", "cut": "cut -c 1-3 text", "shuf": "shuf -n 3 numbers", "sleep": "sleep 0.01", "mktemp": "mktemp -u",
    "gzip": "gzip -c text", "diff": "diff text numbers", "cmp": "cmp text text", "tac": "tac text", "nl": "nl text", "sh": "sh -c 'for i in 1 2 3; do echo $i; done; x=$(echo inner); echo $x'",
}
REFUSED = {"thread": "a second thread", "shared": "memory that it shares with others", "program": "another program in its place", "unknown": "system call 1000"}

SETUP = """set width 0
set height 0
set confirm off
set pagination off
handle all nostop noprint pass
"""
# A string in an expression would have npkdebug call malloc in the program, as gdb does. So there are only numbers here: core files 0-N
# are of the program itself, 1-N of the first time that it's played, and 2-N of the way back.
# `here` says whether the program stands at a place that's looked at, and `look` what it knows there
PLACES = SETUP + """break main
run WORDS > OUT
delete
record
break place
define here
  set $here = $pc == $at
end
define look
  printf "\\n@ %d %lx %lx %lx %lx %lx %lx %lx %lx\\n", places, known, $pc, $sp, $rbp, $rdi, $rbx, $r12, came_at
end
define made
  eval "set $made_%d_%lx = 1", places, $sp
end
define is_made
  eval "set $is_made = !$_isvoid($made_%d_%lx)", places, $sp
end
set $at = 0
define begins
  continue
  set $at = $pc
  here
end
"""
CALLS = SETUP + """starti WORDS > OUT
record
catch syscall
define here
  set $here = (*(unsigned short *) ($pc - 2)) == 0x50f
end
define look
  printf "\\n@ %ld %lx %lx %lx %lx %lx %lx %lx\\n", $orig_rax, $rax, $pc, $sp, $rbp, $rdi, $rsi, $rdx
end
define made
end
define is_made
  set $is_made = 1
end
define begins
  continue
  here
end
"""
# A step goes over a whole handler if its signal isn't worth a stop. So for single steps all of them are
WALKS = """define forwards
  set $n = 0
  begins
  while $here
    look
    if $argc
      if $arg0 == 0 || $arg0 == 3
        made
      end
    end
    if $n % EVERY == 0 && $argc
      eval "gcore CORES/%d-%d", $arg0, $n
    end
    set $n = $n + 1
    continue
    here
  end
end
define backwards
  reverse-continue
  here
  while $here
    look
    is_made
    if $is_made
      if $n % EVERY == 1 || EVERY == 1
        eval "gcore CORES/2-%d", $n - 1
      end
      set $n = $n - 1
    end
    reverse-continue
    here
  end
end
define state
  printf "\\n= %lx %lx %lx %lx %lx %lx %lx %lx %lx", $rip, $rsp, $rbp, $rax, $rbx, $rcx, $rdx, $rsi, $rdi
  printf " %lx %lx %lx %lx %lx %lx %lx %lx %lx %lx %lx\\n", $r8, $r9, $r10, $r11, $r12, $r13, $r14, $r15, $eflags & ~0x10000, *(long *) $sp, *(long *) ($sp - 8)
end
define walk
  handle all stop
  set $k = 0
  while $k < 90
    state
    stepi
    set $k = $k + 1
  end
  echo \\n## and back\\n
  while $k > 0
    reverse-stepi
    state
    set $k = $k - 1
  end
  handle all nostop noprint
end
define there
  handle all stop
  stepi $arg0
  state
  reverse-stepi
  stepi
  state
  handle all nostop noprint
end
"""


def folder(where):
    """The files that the system's programs are about."""
    (where / "text").write_text("".join(f"line {i} of some words that go on\n" for i in range(300)))
    (where / "numbers").write_text("".join(f"{i * 7919 % 1000}\n" for i in range(1000)))
    return where


def script(words, kind, every, cores, out, seed):
    """All that's typed: recorded, back to the beginning, five times forwards, back from stop to stop, and here and there."""
    chance = random.Random(seed)
    lines = [(PLACES if kind == "places" else CALLS) + WALKS, "echo \\n## recorded\\n", 'forwards 0', "echo \\n## rewound\\n", "record goto begin" if kind == "calls" else "delete\nreverse-continue\nbreak place"]
    for turn in range(5):
        lines += [f"echo \\n## played {turn}\\n", 'forwards 1' if turn == 0 else "forwards"]
        if turn < 4:
            lines += ["echo \\n## rewound\\n", "delete", "reverse-continue", "break place" if kind == "places" else "catch syscall"]
    lines += ["echo \\n## back\\n", "backwards", "echo \\n## here and there\\n"]
    for _ in range(50):
        lines += ["continue", "here", "if $here"] + [f"  there {chance.randrange(1, 40)}" for _ in range(4)] + ["end"]
    for _ in range(5):
        lines += ["record goto begin", f"continue {chance.randrange(1, 12)}", "echo \\n## step by step\\n", "walk"]
    lines += ["echo \\n## done\\n", "record save tape", "kill"]
    return "\n".join(lines).replace("EVERY", str(every)).replace("CORES", str(cores)).replace("OUT", str(out)).replace("WORDS", words) + "\n"


def script_of_file(kind, every, cores, seed):
    """What's typed to who opens the file: forwards, back from stop to stop, and here and there."""
    chance = random.Random(f"{seed} from a file")
    lines = [SETUP + (PLACES if kind == "places" else CALLS).partition("record\n")[2] + WALKS, "echo \\n## played\\n", "forwards 3", "echo \\n## back\\n", "backwards", "echo \\n## here and there\\n"]
    for _ in range(10):
        lines += ["continue", "here", "if $here"] + [f"  there {chance.randrange(1, 40)}" for _ in range(4)] + ["end"]
    lines += ["record goto begin", f"continue {chance.randrange(1, 12)}", "echo \\n## step by step\\n", "walk", "echo \\n## done\\n", "record stop"]
    return "\n".join(lines).replace("EVERY", str(every)).replace("gcore CORES/2-", f"gcore {cores}/4-").replace("CORES", str(cores)) + "\n"


def parts_of(said):
    """What was said under each heading, and the headings that come more than once as a list."""
    parts = {}
    for piece in re.split(r"(?m)^## ", said)[1:]:
        name, _, text = piece.partition("\n")
        parts.setdefault(name, []).append(text)
    return parts


def memory_of(core):
    """What's in a core file: the registers, and something short for each page of memory that the program may write."""
    b = core.read_bytes()
    at, size, count = struct.unpack_from("<Q", b, 32)[0], *struct.unpack_from("<HH", b, 54)
    found = {}
    for i in range(count):
        kind, flags, offset, address, _, length, _, _ = struct.unpack_from("<IIQQQQQQ", b, at + i * size)
        if kind == 1 and flags & 2:
            for p in range(0, length, 4096):
                found[f"page {address + p:#x}"] = hash(b[offset + p:offset + p + 4096])
        if kind == 4:
            p = offset
            while p < offset + length:
                named, long, what = struct.unpack_from("<III", b, p)
                body = p + 12 + (named + 3 & ~3)
                if what == 1:                                       # NT_PRSTATUS, without the number of the last system call
                    registers = bytearray(b[body + 112:body + 112 + 216])
                    registers[120:128] = bytes(8)
                    found["the registers"] = registers.hex()
                if what == 0x202:                                   # NT_X86_XSTATE
                    # Without the note which of them are in use: for one that's 0 the processor may say either
                    found["the wide registers"] = hashlib.sha256(b[body:body + 512] + b[body + 576:body + long]).hexdigest()
                p = body + (long + 3 & ~3)
    return found


class Memories:
    """What's in the core files of a folder. Each one is read when the next has begun, and then it's deleted: together they'd be large."""

    def __init__(self, where):
        self.where, self.found, self.over = where, {}, threading.Event()
        self.thread = threading.Thread(target=self.look)

    def look(self):
        while not self.over.wait(0.05):
            self.take(1)
        self.take(0)

    def take(self, but):
        files = sorted((p.stat().st_mtime_ns, p) for p in self.where.glob("[0-4]-*"))
        for _, p in files[:len(files) - but]:
            self.found[p.name] = memory_of(p)
            p.unlink()

    def __enter__(self):
        self.thread.start()
        return self.found

    def __exit__(self, *_):
        self.over.set()
        self.thread.join()


def apart(states):
    """Without those that are the same as the one before: a step that only tells of a signal leads nowhere."""
    return [s for i, s in enumerate(states) if i == 0 or s != states[i - 1]]


def told_again(made, back):
    """The way back without the stops that the way forward hasn't, and what's wrong with those. A signal may come at a breakpoint that was
    told a moment ago. Then the program comes by it once more behind the handler, and nobody hears of it. On the way back that's a stop
    like any other, as in gdb. And when it has come by there, the next signal may have come already."""
    due, waits, number = [], None, -1
    for s in made:
        due.append((s, False))
        words = s.split()
        if waits is None or int(words[0]) != number:
            waits, number = words, int(words[0])
        elif words[8] == waits[2]:
            # It has the number of the place that waits, and came there. So that hasn't gone on yet
            number += 1
            due.append(([str(number), *waits[2:8]], True))
    others, wrong, rest = [], [], list(back)
    for s, silent in reversed(due):
        if not silent:
            others += rest[:1]
            del rest[:1]
        elif rest and [rest[0].split()[0], *rest[0].split()[2:8]] == s:
            del rest[:1]
        else:
            wrong.append(f"the program comes by once more at {' '.join(s)!r}, and on the way back there's {rest[:1]}")
            break
    return others + rest, wrong


def first_difference(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f"stop {i + 1} is {y!r} and not {x!r}"
    return f"there are {len(b)} stops and not {len(a)}"


def tried(tool, name, command, kind, seed, show):
    """What's wrong with one program, as a list, and how many places were looked at."""
    with turns.turn(), tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as where:
        where = folder(pathlib.Path(where))
        program, _, words = command.partition(" ")
        plain = subprocess.run(["/bin/sh", "-c", "exec " + command], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=60)
        known = re.search(r"(\d+)$", plain.stdout.strip()) if kind == "places" else None
        every = max(1, -(-int(known[1]) // 20)) if known else 23
        (where / "typed").write_text(script(words, kind, every, where, where / "out", seed))
        began = time.monotonic()
        try:
            with Memories(where) as memories:
                r = subprocess.run([tool, "-q", "-nx", "-batch", "-ex", "set startup-with-shell on", "-x", "typed", shutil.which(program)], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=LIMIT)
                again = None
                if (where / "tape").exists():
                    (where / "typed").write_text(script_of_file(kind, every, where, seed))
                    again = subprocess.run([tool, "-q", "-nx", "-batch", "-tape", "tape", "-x", "typed"], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=LIMIT)
        except subprocess.TimeoutExpired as e:
            return [f"{name}: it goes on for more than {LIMIT} seconds: {(e.stdout or b'')[-300:]!r}"], 0
        # Of the C library there's no source here
        plainly = lambda text: re.sub(r"(?m)^(warning: )?\d+\t\S+: No such file or directory\n", "", text)
        r.stderr = plainly(r.stderr)
        said = r.stdout + r.stderr + (again.stdout + again.stderr if again else "")
        if show:
            print(said)
        parts = parts_of(r.stdout)
        wrong = []
        if r.returncode or "done" not in parts:
            return [f"{name}: it ends with {r.returncode}: {said[-300:]}"], 0
        if r.stderr.strip():
            wrong.append(f"{name}: {r.stderr.strip()[:400]}")
        stops = {k: [re.findall(r"(?m)^@ (.*)$", t) for t in v] for k, v in parts.items()}
        made = stops["recorded"][0]
        # Some systems have a `sort` that works with threads. Up to there it plays like the others
        threads = kind == "calls" and "The program wants a second thread" in parts["recorded"][0]
        if len(made) < 3 or ("inferior program stopped" not in parts["recorded"][0] and not threads):
            wrong.append(f"{name}: it isn't recorded up to its end: {parts['recorded'][0][-400:]}")
        for k, v in stops.items():
            if k.startswith("played") and v[0] != made:
                wrong.append(f"{name}, {k}: {first_difference(made, v[0])}")
        back, more = told_again(made, stops["back"][0]) if kind == "places" else (stops["back"][0], [])
        wrong += [f"{name}, back: {w}" for w in more]
        if back != made[::-1]:
            wrong.append(f"{name}, back: {first_difference(made[::-1], back)}")
        # And from the file
        filed = parts_of(again.stdout) if again else {}
        if not again or again.returncode or "done" not in filed or plainly(again.stderr).strip():
            return wrong + [f"{name}, from the file: {(again.stdout + again.stderr)[-500:] if again else 'there is none: ' + r.stdout[-300:]}"], len(made)
        for k, should in ("played", made), ("back", made[::-1]):
            there, more = re.findall(r"(?m)^@ (.*)$", filed[k][0]), []
            if k == "back" and kind == "places":
                there, more = told_again(made, there)
            wrong += [f"{name}, {k} from the file: {w}" for w in more]
            if there != should:
                wrong.append(f"{name}, {k} from the file: {first_difference(should, there)}")
        cores = 0
        for n in sorted(int(name[2:]) for name in memories if name[0] == "0"):
            good = memories[f"0-{n}"]
            for other, which in (f"1-{n}", f"stop {n + 1} played"), (f"2-{n}", f"stop {n + 1} on the way back"):
                if other not in memories:
                    wrong.append(f"{name}: there's no core file of {which}")
                    continue
                cores += 1
                there = memories[other]
                bad = [k for k in sorted(good.keys() | there.keys()) if good.get(k) != there.get(k)]
                if bad:
                    wrong.append(f"{name}, {which}: {', '.join(bad[:4])} isn't what it was")
            for other, which in (f"3-{n}", f"stop {n + 1} from the file"), (f"4-{n}", f"stop {n + 1} on the way back from the file"):
                # There's more in these, for what was a file's is the process's own now
                there = memories.get(other, {})
                cores += 1
                bad = [k for k in sorted(good) if good[k] != there.get(k)]
                if bad:
                    wrong.append(f"{name}, {which}: {', '.join(bad[:4])} isn't what it was")
        for which, text in ("", parts["here and there"][0]), (", from the file", filed["here and there"][0]):
            states = re.findall(r"(?m)^= (.*)$", text)
            for i in range(0, len(states) - 1, 2):
                if states[i] != states[i + 1]:
                    wrong.append(f"{name}{which}: an instruction back and one forward lead from\n    {states[i]}\n    to\n    {states[i + 1]}")
                    break
        for there, back in zip(parts["step by step"] + filed["step by step"], parts["and back"] + filed["and back"]):
            ways = [re.findall(r"(?m)^= (.*)$", t) for t in (there, back)]
            # Begun amid a system call, the way back ends in front of its instruction
            if ways[0] and ways[0][0].split()[3] == "ffffffffffffffda":
                ways = [ways[0][1:], ways[1][:-1]]
            steps, back = apart(ways[0])[::-1], apart(ways[1])
            # The last step of all may only have told of a signal
            if len(steps) > 1 and back and back[0] == steps[1]:
                steps = steps[1:]
            if not steps or back[:len(steps)] != steps:
                wrong.append(f"{name}, step by step: {first_difference(steps, back)}")
        if kind == "places":
            out = (where / "out").read_text(errors="replace") if (where / "out").exists() else ""
            if out.count("\n") != 1:
                wrong.append(f"{name}: what it has written once is {out!r} now")
        took = time.monotonic() - began
        if show or took > 60:
            print(f"{name}: {len(made)} stops, {cores} core files, {len(states) // 2} steps back and forth, {took:.1f} s")
        return wrong, len(made)


def refused(tool, way):
    """What can't be recorded is named, and the program does what it does without a recording."""
    program = harness.build("refused")
    words = ["set confirm off", "break main", "run", "record", "continue", "record stop", "continue"]
    r = subprocess.run([tool, "-q", "-nx", "-batch", *(w for c in words for w in ("-ex", c)), "--args", program, way], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=60)
    wanted = f"The program wants {REFUSED[way]}, and that can't be recorded" if way in REFUSED else "Process record: inferior program stopped."
    wrong = []
    if wanted not in r.stdout:
        wrong.append(f"refused {way}: it doesn't say {wanted!r}: {r.stdout[-500:]}{r.stderr[-300:]}")
    if r.stdout.count("it did 7") != 1 or "exited normally" not in r.stdout:
        wrong.append(f"refused {way}: it doesn't go on as without a recording: {r.stdout[-500:]}{r.stderr[-300:]}")
    return wrong, 1


def stepped_back(tool, name, number, show):
    """An instruction back shortly behind many places that are far from everything that's on the tape. npkdebug comes closer with shorter and
    shorter times then, and how far it gets in one of them is chance. Where both have only one processor, it stayed where it was for ever
    once in about fifteen times."""
    here = sorted(os.sched_getaffinity(0))
    here = {here[number * len(here) // 8]}
    words = ["set confirm off", "handle all nostop noprint pass", "break main", "run memory > /dev/null", "delete", "record", "continue", "reverse-continue", "break place"]
    there = ["continue"]
    for far in (5, 39, 24, 2):
        there += ["handle all stop", f"stepi {far}", 'printf "\\n= %lx %lx\\n", $pc, $sp', "reverse-stepi", "stepi", 'printf "\\n= %lx %lx\\n", $pc, $sp', "handle all nostop noprint"]
    for _ in range(3):
        words += there * 12 + ["delete", "reverse-continue", "break place"]
    with turns.turn(), tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as where:
        (pathlib.Path(where) / "typed").write_text("\n".join(words) + "\n")
        began = time.monotonic()
        try:
            r = subprocess.run([tool, "-q", "-nx", "-batch", "-x", "typed", harness.build("outside")], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=LIMIT, preexec_fn=lambda: os.sched_setaffinity(0, here))
        except subprocess.TimeoutExpired as e:
            return [f"{name}: it goes on for more than {LIMIT} seconds: {(e.stdout or b'')[-300:]!r}"], 0
        took = time.monotonic() - began
    if show:
        print(r.stdout + r.stderr)
    places = re.findall(r"(?m)^= (.*)$", r.stdout)
    wrong = [] if len(places) == 288 and r.returncode == 0 else [f"{name}: it has been at {len(places)} places and not 288: {(r.stdout + r.stderr)[-300:]}"]
    wrong += [f"{name}: an instruction back and one forward lead from {x} to {y}" for x, y in zip(places[::2], places[1::2]) if x != y]
    if show or took > 60:
        print(f"{name}: {took:.1f} s")
    return wrong, len(places) // 2


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    parser.add_argument("--show", action="store_true")
    parser.add_argument("words", nargs="*")
    a = parser.parse_args()
    tool = os.path.abspath(a.tool)
    jobs = {}
    for built in ("outside", "outside-clang"):
        for way in WAYS:
            jobs[f"{built} {way}"] = lambda n, b=built, w=way: tried(tool, n, f"{harness.build(b)} {w}", "places", n, a.show)
    for name, command in SYSTEM.items():
        jobs[name] = lambda n, c=command: tried(tool, n, c, "calls", n, a.show)
    for i in range(8):
        jobs[f"stepped back {i + 1}"] = lambda n, i=i: stepped_back(tool, n, i, a.show)
    for way in [*REFUSED, "ring"]:
        jobs[f"refused {way}"] = lambda n, w=way: refused(tool, w)
    chosen = {n: j for n, j in jobs.items() if not a.words or any(w in n for w in a.words)}
    with concurrent.futures.ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        results = list(pool.map(lambda n: chosen[n](n), chosen))
    wrong = [w for more, _ in results for w in more]
    for more, _ in results:
        print("\n".join(more[:3] + [f"    and {len(more) - 3} more"] * (len(more) > 3)), end="\n" if more else "")
    print(f"tape: {len(chosen) - len({w.split(':')[0].split(',')[0] for w in wrong})} of {len(chosen)} programs play as they were recorded, with {sum(n for _, n in results)} stops")
    return 1 if wrong or not chosen else 0


if __name__ == "__main__":
    sys.exit(main())
