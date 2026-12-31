#!/usr/bin/env python3
"""Names addresses in many programs, and compares with gdb (AT-08).

    tests/symbols.py [--tool PROGRAM] [--each N] [--seed N] [PROGRAM...]

For each program, gdb and npkdebug say what's at the starts, in the middle and just behind a few hundred of its symbols,
and at places by chance. The programs are those of tests/programs, npkdebug itself, some of the system's, and copies of
one whose names are somewhere else: in a file beside it, in one that its build number leads to, and packed inside of it.
"""
import argparse
import concurrent.futures
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "cases"))
import harness  # noqa: E402
import run  # noqa: E402

BUILT = ["calls", "calls-pie", "calls-stripped", "calls-symbols", "calls-static", "values", "values-zstd", "values-packed", "classes", "plugin.so", "traps", "nested"]
SYSTEM = ["/bin/sh", "/usr/bin/python3", "/usr/bin/gdb", "/lib/x86_64-linux-gnu/libc.so.6", "/lib64/ld-linux-x86-64.so.2", "/usr/lib/x86_64-linux-gnu/libstdc++.so.6"]


def copies(folder):
    """Programs whose names are somewhere else."""
    whole = harness.BUILT / "calls"

    def do(*words, **more):
        return subprocess.run(words, check=True, cwd=folder, capture_output=True, text=True, **more).stdout

    do("objcopy", "--only-keep-debug", whole, "names.debug")
    do("objcopy", "--strip-all", "--add-gnu-debuglink=names.debug", whole, "beside")
    (folder / "below/.debug").mkdir(parents=True)
    shutil.copy(folder / "beside", folder / "below/below")
    shutil.copy(folder / "names.debug", folder / "below/.debug/names.debug")
    # As Fedora does it: the functions that aren't among the dynamic symbols, packed
    names = {line.split()[0] for line in do("nm", "--format=posix", "--defined-only", whole).splitlines() if line.split()[1] in "Tt"}
    names -= {line.split()[0] for line in do("nm", "-D", "--format=posix", "--defined-only", whole).splitlines()}
    (folder / "keep").write_text("\n".join(sorted(names)) + "\n")
    do("objcopy", "-S", "--keep-symbols=keep", "names.debug", "few")
    do("xz", "-k", "few")
    do("objcopy", "--strip-all", "--add-section", ".gnu_debugdata=few.xz", whole, "packed")
    # A file with the right name and other bytes is none that belongs to it
    (folder / "wrong").mkdir()
    shutil.copy(folder / "beside", folder / "wrong/wrong")
    (folder / "wrong/names.debug").write_bytes((folder / "names.debug").read_bytes() + b"\0")
    return [folder / "beside", folder / "below/below", folder / "packed", folder / "wrong/wrong"]


def places(program, each, chance):
    """Addresses to ask for."""
    rows = [(int(m[1], 16), int(m[2])) for m in re.finditer(r"^ *\d+: ([0-9a-f]{16}) +(\d+) (?:FUNC|OBJECT|NOTYPE|IFUNC|GNU_IFUNC) ", subprocess.run(
        ["readelf", "-sW", program], capture_output=True, text=True).stdout, re.M)]
    parts = [(int(m[1], 16), int(m[2], 16)) for m in re.finditer(r"^ *\[ *\d+\] \S+ +(?:PROGBITS|NOBITS) +([0-9a-f]{16}) [0-9a-f]+ ([0-9a-f]+)", subprocess.run(
        ["readelf", "-SW", program], capture_output=True, text=True).stdout, re.M) if int(m[1], 16)]
    out = [0, 1]
    for start, size in chance.sample(rows, min(len(rows), each)):
        out += [start, start + size // 2, start + size, max(0, start - 1)]
    for start, size in parts:
        out += [start, max(0, start - 1), start + size, start + size - 1] + [start + chance.randrange(max(1, size)) for _ in range(8)]
    return out


def ask(tool, program, commands):
    words = [*tool, "-q", "-nx", "-batch"]
    with tempfile.NamedTemporaryFile("w", suffix=".gdb") as f:
        f.write("\n".join(commands) + "\n")
        f.flush()
        r = subprocess.run([*words, "-x", f.name, program], capture_output=True, text=True, timeout=100, cwd="/")
    return r.stdout.splitlines() + [line for line in r.stderr.splitlines() if not line.startswith("warning: ")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    parser.add_argument("--each", type=int, default=150)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("programs", nargs="*")
    a = parser.parse_args()
    harness.build_all(BUILT)
    with tempfile.TemporaryDirectory() as folder:
        programs = a.programs or [harness.BUILT / p for p in BUILT] + [harness.ROOT / "build/npkdebug"] + [p for p in SYSTEM if pathlib.Path(p).exists()] + copies(pathlib.Path(folder))

        def one(program):
            commands = [f"info symbol {p:#x}" for p in places(program, a.each, random.Random(a.seed))] + ["info files"]
            with concurrent.futures.ThreadPoolExecutor(2) as two:
                theirs, ours = two.map(lambda t: ask(t, program, commands), ([*run.GDB, "-iex", "set print demangle off"], [a.tool, *run.GDB[-2:], "-iex", "set print demangle off"]))
            wrong = [(c, x, y) for c, x, y in zip(commands, theirs, ours) if x != y]
            if len(theirs) != len(ours) and not wrong:
                wrong = [("the number of lines", str(len(theirs)), str(len(ours)))]
            return len(commands), wrong

        bad = asked = 0
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            for program, (n, wrong) in zip(programs, pool.map(one, programs)):
                asked += n
                bad += len(wrong)
                for command, x, y in wrong[:6]:
                    print(f"{program}: {command}\n  gdb: {x}\n  npkdebug: {y}")
                if len(wrong) > 6:
                    print(f"{program}: and {len(wrong) - 6} more")
    print(f"{asked - bad} of {asked} questions about {len(programs)} programs have gdb's answer")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
