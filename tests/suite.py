#!/usr/bin/env python3
"""Gate `suite` (AT-15): what the suite's own tools make can be debugged as well as what GCC makes.

    tests/suite.py [--tool PROGRAM] [--all] [--only WORD,...]

The C programs of the tests are compiled by npkcee with the same options as by GCC and linked by npkld, and one is
assembled by npkasm (scripts/suite.sh builds the three at the commits of tests/tools.toml). Then gdb and npkdebug have the
same talks about them as about GCC's programs (tests/talks.py), and give the same answers. Where they don't, it's named
below with the reason.
"""
import argparse
import os
import re
import subprocess
import sys
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "cases")]
import commands  # noqa: E402
import harness  # noqa: E402
import run  # noqa: E402
import talks  # noqa: E402

TOOLS = "../../.tools/suite"
NPKCEE = f"{TOOLS}/npkcee/build/npkcee --ld-path={{ld}}"
LLVM = "/usr/lib/llvm-20/bin"

# A talk, a command in it and why gdb says something else
EXPLAINED = [
    (r"programs calls 2", r"run|info breakpoints|info files", "a place that was switched off is on again for gdb when its program starts second"),
    (r"watching watched", r"continue", "the frame is gone at the last instruction, and gdb takes what lies there then for the new value"),
    (r"programs family 19", r"next|step|info threads", "after a fork on the way gdb forgets in the child where the step was to end"),
    (r"placeless", r"continue", "gdb takes a call for the end of the block"),
    (r"lists scopes-fast", r"info scope nested", "it's in several places, and gdb takes any"),
    (r"lists computed", r"info scope count", "it's in several places, and gdb takes any"),
    (r"parted-fast", r"info scope .*|info locals|bt full|print .*", "gdb forgets what the addresses of a split unit's location lists count from (doc 02 §9)"),
    (r"insns (calls|scopes)", r"info locals", "variables without a value have junk that's another one in each run"),
    (r"tape 7", r"reverse-stepi", "back over a jump gdb leaves the register where the jump has led to (doc 02 §9)"),
    (r"tape asked 4", r"reverse-continue", "gdb goes back into a function that the program itself has never called (doc 02 §9)"),
    (r"tape asked 5", r"until", "backwards, gdb looks for a line behind this one and comes to the beginning (doc 02 §9)"),
    (r"tape sudden 3", r"reverse-stepi|stepi|info registers rip", "where a signal came, gdb has the same instruction twice (doc 02 §9)"),
    (r"tape sudden 9", r"reverse-stepi?|stepi|info registers rip", "backwards, gdb doesn't go over a handler (doc 02 §9)"),
]


# What npkcee doesn't take, and why
NOT_TAKEN = {"renamed.c": "a static inline function has the name that the linker knows another one by"}


def made_by_npkcee():
    """The programs that GCC compiles from C alone, as npkcee makes them: a name, and what a program is in the harness."""
    ld = harness.ROOT / ".tools/suite/npkld/build/npkld"
    out = {}
    for name, (source, command) in harness.PROGRAMS.items():
        if source.split("/")[-1] in NOT_TAKEN:
            continue
        if source.endswith(".c") and command.startswith(harness.CC) and " c++ " not in command and not name.endswith(".so"):
            out[name] = source, command.replace(harness.CC, NPKCEE.format(ld=ld)).replace(" -Wall", " -w")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    parser.add_argument("--all", action="store_true", help="show every difference, and not only the first twelve")
    parser.add_argument("--only")
    a = parser.parse_args()
    subprocess.run(["scripts/suite.sh"], cwd=harness.ROOT, check=True, env={"LLVM_BIN": LLVM, **os.environ})
    os.environ["PATH"] = f"{LLVM}:{os.environ['PATH']}"        # npkcee looks for LLVM there

    ours = made_by_npkcee()
    harness.PROGRAMS.update({f"npkcee-{n}": p for n, p in ours.items()})
    harness.PROGRAMS["squares"] = "squares.asm", f"sh -c '{TOOLS}/npkasm/build/npkasm -f elf64 -g {{src}} -o {{out}}.o && {harness.CC} -no-pie {{out}}.o -o {{out}}'"
    harness.LOADED.update({f"npkcee-{n}": libraries for n, libraries in harness.LOADED.items()})
    plain = harness.build
    harness.build = lambda name: plain(f"npkcee-{name}" if name in ours else name)

    # gdb takes the last part of `main.next` for an index of Ada (doc 02 §9)
    even = talks.even
    talks.even = lambda name, text: even(name, text.replace("main[next]", "main.next") if name.endswith("squares") else text)
    talks.TALKS = {
        **{n: t for n, t in talks.TALKS.items() if t[0] in ours},
        "partly gone": ("placeless", talks.questions("partly-gone")),
        "lists squares": ("squares", talks.lists("squares")), "disassembled squares": ("squares", talks.disassembled("squares")), "addresses squares": ("squares", talks.addresses("squares")),
        "insns squares": ("squares", talks.by_instructions("*main", 90)), "step squares": ("squares", talks.by_lines("main", 45, "step")), "next squares": ("squares", talks.by_lines("square", 25, "next")),
        "places squares": ("squares", talks.places(60)),
    }
    if a.only:
        talks.TALKS = {n: t for n, t in talks.TALKS.items() if any(w in n for w in a.only.split(","))}
    asked, wrong = commands.talks([a.tool, *run.GDB[-2:]])
    unexplained = [w for w in wrong if not any(re.fullmatch(f"{t}: ({c})", w[0]) for t, c, _ in EXPLAINED)]
    explained, wrong = len(wrong) - len(unexplained), unexplained
    for command, theirs, mine in wrong if a.all else wrong[:12]:
        x, y = commands.apart(theirs, mine)
        print(f"{command}\n  gdb:      {x}\n  npkdebug: {y}")
    if commands.CUT:
        print(f"gdb can't record to the end, for this machine's libraries have instructions that it doesn't know: {', '.join(sorted(set(commands.CUT)))}")
    print(f"{asked - len(wrong)} of {asked} have gdb's answer or one that's explained ({explained}), in {len(talks.TALKS)} talks about programs of npkcee, npkasm and npkld")
    return 1 if wrong or not asked else 0


if __name__ == "__main__":
    sys.exit(main())
