#!/usr/bin/env python3
"""Has the talks of tests/cases with a debugger and compares what it says (AT-03, AT-10).

    tests/cases/run.py [--tool gdb|npkdebug|PATH] [--pending FILE] [--list] [WORD...]

Only cases with one of the WORDs in their name or file are tried, or all. Where a case says that gdb differs, gdb
has to fail it. With --pending, the cases that FILE names have to fail and all others to pass.

With --dirty, the stack of each program is full of junk when it starts. An answer that's another one then shows a
variable that has no value yet, and would be another one on another machine too. Where gdb says something else than
the case, npkdebug is asked.

    tests/cases/run.py --record FILE.talk

has them with gdb and prints the file with gdb's answers put in, for somebody who writes new cases and then reads
every answer. Answers that are there already stay. --tool has another debugger answer, for what gdb does in another way.
"""
import argparse
import concurrent.futures
import os
import pathlib
import re
import shutil
import sys
import time

import harness

# Each gdb would start a thread for every processor, and many of them run side by side here. And what it knows of the
# C library's insides depends on the packages of a machine, so it's told not to look.
GDB = ["gdb", "-iex", "maint set worker-threads 0", "-iex", "set debug-file-directory /nonexistent"]
OURS = [str(harness.ROOT / "build/npkdebug"), "-iex", "set debug-file-directory /nonexistent"]


def holes(line):
    """An answer without what's different each time: addresses, and the numbers of processes and threads."""
    line = re.sub(r"0x(?:4[0-9a-f]{5}|[57][0-9a-f]{11}|0000(?:0000[0-9a-f]{8}|7fff[0-9a-f]{8}|5555[0-9a-f]{8}))\b", "{addr}", line)
    line = re.sub(r"0x20[0-9a-f]{4}\b", "{addr}", line)        # where a Nitpick program stands
    return re.sub(r"\b(process|LWP) \d+", r"\1 {n}", line)


def record(path, tool):
    cases = {case.name: case for case in harness.parse(pathlib.Path(path))}
    harness.build_all({p for case in cases.values() for p in (case.program, case.beside) if p} | {"plugin.so", "plain.so"})
    with concurrent.futures.ThreadPoolExecutor() as pool:
        said = dict(zip(cases, pool.map(lambda case: harness.try_case(tool, case)[1], cases.values())))
    case = None
    lines = pathlib.Path(path).read_text().splitlines()
    for i, line in enumerate(lines):
        if line.startswith("|"):
            continue
        print(line)
        if line.startswith("== "):
            case, step = cases[line[3:].strip()], 0
        elif line.startswith((">> ", "> ")):
            out, err = said[case.name][step]
            step += 1
            following = lines[i + 1] if i + 1 < len(lines) else ""
            while following.startswith("|"):
                i += 1
                following = lines[i + 1] if i + 1 < len(lines) else ""
                print(lines[i])
            if line.startswith("> ") and (not following or following.startswith((">", "=="))):
                for x in out or []:
                    x = x.replace(str(harness.BUILT), "{built}").replace(str(harness.SOURCES), "{dir}")
                    print(holes(x))
                if err:
                    print("! " + err[0].replace(str(harness.BUILT), "{built}").replace(str(harness.SOURCES), "{dir}"))


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    ask.add_argument("--tool", default="npkdebug")
    ask.add_argument("--pending")
    ask.add_argument("--record")
    ask.add_argument("--list", action="store_true")
    ask.add_argument("--dirty", action="store_true")
    ask.add_argument("words", nargs="*")
    want = ask.parse_args()
    tool = {"gdb": GDB, "npkdebug": OURS}.get(want.tool) or [os.path.abspath(want.tool) if "/" in want.tool else want.tool, *(OURS[1:] if "npkdebug" in want.tool.rsplit("/", 1)[-1] else [])]       # each talk has a folder of its own
    if want.record:
        return record(want.record, tool if "--tool" in sys.argv else GDB)
    cases = {n: c for n, c in harness.load().items() if not want.words or any(w in n or w in c.file for w in want.words)}
    if want.list:
        for name, case in cases.items():
            print(f"{case.file + ':' + str(case.line):24} {name}" + (f"   (gdb: {case.differs})" if case.differs else ""))
        return 0
    if not cases:
        print("no case has such a name")
        return 2
    if not shutil.which(tool[0]):
        print(f"there's no {tool[0]}")
        return 2
    pending = set(pathlib.Path(want.pending).read_text().split()) if want.pending else set()
    if want.dirty and want.tool == "gdb":
        # What gdb gets wrong shows nothing about the program
        pending |= set((harness.ROOT / "tests/cases/pending.txt").read_text().split())
        cases = {n: c for n, c in cases.items() if not (c.differs and n in pending)}
    unknown = pending - harness.load().keys()
    harness.build_all({p for case in cases.values() for p in (case.program, case.beside) if p} | {"plugin.so", "plain.so"})
    if want.dirty:
        harness.SETTINGS.append(f"set environment LD_PRELOAD {harness.build('dirt.so')}")
    bad = [f"{want.pending} names {name}, and there's no such case" for name in sorted(unknown)]
    slow = []

    def one(case):
        began = time.monotonic()
        wrong, _ = harness.try_case(OURS if want.dirty and want.tool == "gdb" and case.differs else tool, case)
        slow.append((time.monotonic() - began, case.name))
        return wrong

    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("JOBS", 0)) or len(os.sched_getaffinity(0))) as pool:
        for (name, case), wrong in zip(cases.items(), pool.map(one, cases.values())):
            should_fail = name in pending and not want.dirty if want.tool != "gdb" else bool(case.differs) and not want.dirty
            if want.tool == "gdb" and case.differs and " at times: " in case.differs:
                continue
            if wrong and not should_fail:
                bad.append(f"{case.file}:{case.line}: {name}: {wrong}")
            elif not wrong and should_fail:
                bad.append(f"{case.file}:{case.line}: {name} passes, and it's said to fail" + (f" ({case.differs})" if want.tool == "gdb" else f": take it off {want.pending}"))
    print("\n".join(bad + [f"{name} takes {t:.1f} seconds" for t, name in sorted(slow, reverse=True)[:3] if t > 10]))
    differ = sum(bool(case.differs) and " at times: " not in case.differs for case in cases.values())
    note = f", {differ} of them by failing as they say" if want.tool == "gdb" and differ and not want.dirty else f", {len(pending)} of them pending" if want.pending else ""
    print(f"{len(cases) - len(bad)} of {len(cases)} cases hold{note}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
