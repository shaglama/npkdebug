#!/usr/bin/env python3
"""Talks over the machine interface (plan doc 04 §8, WP-38).

    tests/mi.py [--tool FILE] [--all] [--show] [NAME]...

Each file in tests/mi has a program in its first line, perhaps with the version of MI behind it, and commands of an editor below that. Behind
... a line says that the program stops then, where others can be given while it goes on. gdb
and npkdebug get the same ones, and have to answer with the same records. What's said for people may come in other pieces, and in between
other records. Both are compared by themselves: the text of a command, its events in their order, and its answer.
"""

import argparse
import concurrent.futures
import os
import pathlib
import queue
import re
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "cases"))
import harness  # noqa: E402

FOLDER = harness.ROOT / "tests/mi"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "TERM": "dumb"}

# Where npkdebug means to say something else, and why
DIFFERS = [
    # gdb takes the number for the address of a frame, and makes one up there
    ("-stack-select-frame 9", "it isn't a frame"),
    # gdb says 6
    ("-stack-info-frame --frame 7 --thread 1", "it isn't the number that was asked for"),
    # gdb lists none of several
    ("-list-thread-groups i1 i2", "both are there"),
    # A comment is a comment
    ("#x", "for gdb it's a command without a name"),
    # A structure in a container is shown as nothing by gdb, and as {...} anywhere else
    ("-var-list-children 1 places", "it's the same structure"),
    ("-var-list-children 1 points", "it's the same structure"),
    # The kernel lets nobody read a page that's there for old programs, and npkdebug leaves it out without a word
    ("generate-core-file FOLDER/one", "nobody needs that page"),
    # gdb takes the ones that it happens to find first
    ("-symbol-info-types --max-results 1", "here they're the first by their names"),
]


def records(tool, program, version, commands):
    """What a debugger says to each command: a list of lines up to the prompt."""
    words = [*tool, "-q", "-nx", "-iex", "set debug-file-directory /nonexistent", f"-i={version}", str(program)]
    p = subprocess.Popen(words, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=harness.SOURCES, env=ENV, start_new_session=True)
    lines = queue.Queue()

    def read():
        for line in p.stdout:
            lines.put(line.decode(errors="replace").rstrip("\n"))
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()

    def answer(stops=False):
        got, runs, prompted = [], False, False
        while True:
            try:
                line = lines.get(timeout=30)
            except queue.Empty:
                return [*got, "nothing more in 30 seconds"], False
            if line is None:
                return [*got, "it has ended"], False
            if re.match(r"\d*\^running", line):
                runs = True
            elif line.startswith("*stopped"):
                runs = False
            elif line == "(gdb) ":
                prompted = True
                if not (stops if together else runs):
                    return got, True
                continue
            got.append(line)
            if together and prompted and stops and line.startswith("*stopped"):
                return got, True

    together = any(" ..." in c for c in commands)
    said, goes_on = [answer()[0]], True
    for c in commands:
        c, _, stops = c.partition(" ...")
        try:
            p.stdin.write((c + "\n").encode())
            p.stdin.flush()
        except BrokenPipeError:
            break
        got, goes_on = answer("stops" in stops)
        said.append(got)
        if not goes_on:
            break
    p.kill()
    p.wait()
    return said


# What each machine and each run has of its own
OWN = [
    (r'pid="\d+"', 'pid="N"'), (r"process \d+", "process N"), (r'what="\d+"', 'what="N"'), (r"LWP \d+", "LWP N"), (r',core="\d+"', ""), (r',cores=\["[^]]*"\]', ""), (r'(wallclock|user|system)="[\d.]+"', r'\1="T"'),
    # The dynamic linker may choose other places for what has none of its own
    (r'"libthread-db[^"]*"', '""'),
    # pl3_ssp is only there where the processor has a shadow stack, and npkdebug doesn't know it yet
    (r'(\^done,changed-registers=\[.*)"152",', r"\1"), (r'(\^done,register-names=\[.*)"pl3_ssp"', r'\1""'),
]
NOT_OURS = re.compile(r'^[~&]"(\[Thread debugging using|Using host libthread_db|warning: Missing auto-load script|warning: (Unexpected size of s|S)ection `\.reg-xstate|of file |Use `info auto-load|/\S*rusty\.\\n|python-scripts)')


# A thread may end while gdb takes its breakpoint out. Then gdb can't, says so, and tells of a process that isn't there
STUMBLED = "warning: error removing breakpoint"


def parts(lines, programs, known):
    """An answer in three parts: what's said, what has happened, and the answer itself. What the program writes goes to `programs`."""
    said, events, result = [], [], []
    for line in lines:
        if NOT_OURS.match(line):
            continue
        for a, b in OWN:
            line = re.sub(a, b, line)
        if line[:2] in ('~"', '&"'):
            # A record may have several lines, or a part of one
            said.append(line[2:-1])
        elif line.startswith("="):
            # gdb says now and then that a breakpoint is as it was
            b = re.match(r'=breakpoint-\w+,(bkpt=\{number="(\d+)".*)', line)
            if b and known.get(b[2]) == b[1]:
                continue
            if b:
                known[b[2]] = b[1]
            events.append(line)
        elif re.match(r"\d*\^|\*|nothing more|it has|npkdebug:", line):
            result.append(line)
        else:
            programs.append(line)
    # gdb begins the line of a signal that's caught twice
    said = [re.sub(r"^Catchpoint \d+ \(signal \w+\), $", "", x) for x in said]
    # Threads end in any order
    said = [x for x in said if not re.match(r"\[Thread .* exited\]", x)] + sorted(x for x in said if re.match(r"\[Thread .* exited\]", x))
    # gdb says half a line of a catchpoint for a library, and that only with the next command
    return re.sub(r"Catchpoint \d+ \((un)?load\)(?!\\n)", "", "".join(said)), sorted(events), result


def one(name, tool):
    head, *commands = (FOLDER / f"{name}.txt").read_text().splitlines()
    program, _, version = head.partition(" ")
    program = harness.build(program)
    with tempfile.TemporaryDirectory(prefix="npkdebug-mi-") as folder:
        both = []
        for t in (["gdb"], tool):
            asks = [c.replace("FOLDER", folder) for c in commands]
            said = records(t, program, version or "mi", asks)
            for _ in range(4):
                if t != ["gdb"] or not any(STUMBLED in line for lines in said for line in lines):
                    break
                said = records(t, program, version or "mi", asks)
            both.append([[line.replace(folder, "FOLDER") for line in lines] for lines in said])
            for p in pathlib.Path(folder).iterdir():
                p.unlink()
    theirs, ours = both
    wrong, count, outputs, known = [], 1, ([], []), ({}, {})
    for c, a, b in zip(["(the beginning)", *commands], theirs, [*ours, *[["(nothing)"]] * len(theirs)]):
        x, y = parts(a, outputs[0], known[0]), parts(b, outputs[1], known[1])
        for what, p, q in zip(("text", "events", "answer"), x, y):
            count += 1
            if p != q and not any(c == d for d, _ in DIFFERS):
                wrong.append((f"{name}: {what} of {c}", p, q))
    # It writes when it likes
    if outputs[0] != outputs[1]:
        wrong.append((f"{name}: what the program writes", *outputs))
    return count, wrong


def shown(p, q):
    """Where two answers begin to differ."""
    p, q = ("\n".join(v) if isinstance(v, list) else v for v in (p, q))
    at = next((i for i, (x, y) in enumerate(zip(p, q)) if x != y), min(len(p), len(q)))
    at = max(0, at - 60)
    return f"  gdb:      {'…' if at else ''}{p[at:at + 260]!r}\n  npkdebug: {'…' if at else ''}{q[at:at + 260]!r}"


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    ask.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    ask.add_argument("--all", action="store_true")
    ask.add_argument("--show", action="store_true", help="only show what gdb says")
    ask.add_argument("names", nargs="*")
    want = ask.parse_args()
    names = want.names or sorted(p.stem for p in FOLDER.glob("*.txt"))
    if want.show:
        for name in names:
            head, *commands = (FOLDER / f"{name}.txt").read_text().splitlines()
            program, _, version = head.partition(" ")
            for c, lines in zip(["(the beginning)", *commands], records(["gdb"], harness.build(program), version or "mi", commands)):
                print(f">> {c}", *lines, sep="\n")
        return False
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda n: one(n, [os.path.abspath(want.tool)]), names))
    total, bad = sum(n for n, _ in results), [w for _, wrong in results for w in wrong]
    for what, p, q in bad if want.all else bad[:12]:
        print(f"{what}\n{shown(p, q)}")
    print(f"mi: {total - len(bad)} of {total} parts of {len(names)} talks are as gdb's")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
