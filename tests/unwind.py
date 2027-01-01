#!/usr/bin/env python3
"""The caller is right at every single instruction (AT-14, plan doc 05 §3).

    tests/unwind.py [--tool PROGRAM] [--steps N] [PROGRAM...]

A program of the tests is stepped through from the first instruction of main on. At each step npkdebug says where the caller goes on,
with which stack pointer, and what rbx, rbp and r12 to r15 hold there. All of that is known: a shadow stack keeps what these registers
held at each call, and where the call goes back to. So nothing here depends on another debugger.

An exception leaves several functions at once, and a function that ended with a jump has no place on the stack: both are in here.

Programs are those whose rules are in .eh_frame, and the C library behind them, and some without any rules, where the instructions are
all that says it.
"""
import argparse
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402

NAMES = ["pc", "sp", "rbx", "rbp", "r12", "r13", "r14", "r15"]
SCRIPT = """set width 0
set height 0
set confirm off
set startup-with-shell off
set language c
set backtrace past-main on
define look
  printf "@ %lx %lx %lx %lx %lx %lx %lx %lx %lx\\n", $pc, $sp, $rbx, $rbp, $r12, $r13, $r14, $r15, {long}$sp
end
break *main
run
set $n = 0
while $n < STEPS
  look
  set $s = $sp
  up-silently
  while $sp == $s
    up-silently
  end
  look
  up-silently
  look
  select-frame 0
  stepi
  set $n = $n + 1
end
"""
# With -g or without, from -O0 to -O2, by three compilers, and the library's own code behind them
WITH_RULES = ["calls", "values", "fast", "aligned", "parts", "pieces", "pieces-clang", "calls-static", "classes", "overloads", "thrown", "library-fast", "rusty", "rusty-fast", "folded-2", "tails", "crowd", "large", "left-out", "kinds", "wide", "typed", "boxes"]
# Nobody says anything of their stack. gdb is wrong near the ends of their functions
WITHOUT_RULES = ["calls-ruleless", "values-ruleless", "fast-ruleless", "beginnings"]


def states(tool, program, steps):
    """What was said at each step: the registers of the innermost frame, of its caller, and of the one behind that."""
    with tempfile.NamedTemporaryFile("w", suffix=".cmd", dir=os.environ.get("TMPDIR")) as f:
        f.write(SCRIPT.replace("STEPS", str(steps)))
        f.flush()
        r = subprocess.run([tool, "-q", "-nx", "-batch", "-x", f.name, str(program)], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=900)
    rows = [[int(w, 16) for w in m[1].split()] for m in re.finditer(r"(?m)@ ([0-9a-f]+(?: [0-9a-f]+){8})$", r.stdout)]
    return list(zip(rows[::3], rows[1::3], rows[2::3])), (r.stdout + r.stderr)[-300:]


def shown(tool, program, step):
    """What's there at a step: the instructions around it, the stack, and what npkdebug makes of it. Another machine's C library is hard to come by."""
    words = ["set width 0", "set height 0", "set startup-with-shell off", "set backtrace past-main on", "break *main", "run", f"stepi {step}", "x/12gx $sp-64",
             "printf \"rbp %lx r10 %lx\\n\", $rbp, $r10", "backtrace 3", "info frame", "info symbol $pc", "x/20xb $pc-20", "x/3i $pc"]
    r = subprocess.run([tool, "-q", "-nx", "-batch", *(w for c in words for w in ("-ex", c)), str(program)], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=300)
    return "    " + r.stdout[r.stdout.find("Breakpoint 1,"):].strip().replace("\n", "\n    ")


def about(tool, name, steps):
    program = harness.build(name)
    rows, last = states(tool, program, steps)
    if len(rows) < 20:
        return 0, [(name, 0, "at least twenty steps", last)]
    first = rows[0][0]
    shadow = [(first[8], first[1] + 8, *first[2:8])]           # where it goes back to, with which stack pointer, and with what in the registers
    wrong, before, asked = [], None, 0
    for step, (now, caller, further) in enumerate(rows):
        pc, sp, top = now[0], now[1], now[8]
        if before:
            if sp == before[1] - 8 and 0 < top - before[0] <= 15 and pc != top:
                shadow.append((top, sp + 8, *before[2:8]))
            # What jumps out over several frames, as an exception does, leaves them all
            while shadow and sp >= shadow[-1][1]:
                shadow.pop()
        if not shadow:
            break                                             # main is done
        before = now
        asked += 1
        wanted = shadow[-1]
        said = tuple(caller[:8])
        # A function whose last call was a jump is shown, though it isn't on the stack any more. Its own caller is the one that's known
        if said[1] == wanted[1] - 8:
            said = tuple(further[:8])
        if said != wanted:
            what = [f"{n} is {a:#x} and not {b:#x}" for n, a, b in zip(NAMES, said, wanted) if a != b]
            wrong.append((name, step, f"at {pc:#x}, the caller's " + ", ".join(what), ""))
    return asked, wrong


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    parser.add_argument("--steps", type=int, default=3000)
    parser.add_argument("--all", action="store_true", help="show everything that's wrong")
    parser.add_argument("programs", nargs="*")
    a = parser.parse_args()
    tool, names = os.path.abspath(a.tool), a.programs or WITH_RULES + WITHOUT_RULES
    with concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 2)) as pool:
        results = list(pool.map(lambda n: about(tool, n, a.steps), names))
    wrong = [w for _, more in results for w in more]
    for name, step, what, more in wrong if a.all else wrong[:20]:
        print(f"{name}, step {step}: {what} {more}".rstrip())
    for name, step, _, more in wrong[:1]:
        if not more:
            print(shown(tool, harness.build(name), step))
    asked = sum(n for n, _ in results)
    print(f"unwind: the caller is right at {asked - len(wrong)} of {asked} instructions in {len(names)} programs")
    return 1 if wrong or not asked else 0


if __name__ == "__main__":
    sys.exit(main())
