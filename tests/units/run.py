#!/usr/bin/env python3
"""Gate `units` (AT-07): the parts of the program that can be called alone do what their tables say.

    tests/units/run.py [NAME...]

Each program NAME.npk here is built at -O0 and at -O2. It calls one part of npkdebug with inputs whose answers are known,
names what's wrong, and exits 0 if nothing is. What it needs around it is made in RUNS below. Afterwards nothing of it may
be left: no process, and no file outside its folder.
"""
import concurrent.futures
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402
import turns  # noqa: E402

LEVELS = ("-O0", "-O2")
FAULT = 95          # what `failsafe` of these programs answers to a bus error


def run(program, *args, folder, want=0, env=None):
    """What's wrong, or an empty text."""
    with open(f"{folder}/said", "a+b") as out:
        p = subprocess.Popen([program, *map(str, args)], cwd=folder, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True,
                             env=dict(os.environ, **(env or {})))
        try:
            code = p.wait(60)
        except subprocess.TimeoutExpired:
            code = "no end after 60 seconds"
        left = subprocess.run(["pgrep", "-s", str(p.pid)], capture_output=True, text=True).stdout.split()
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        out.seek(0)
        said = out.read().decode("utf-8", "backslashreplace")
    if code != want:
        return f"exit code {code}, and it should be {want}\n{said[-3000:]}"
    # What was let go may still be there for a moment. It isn't in this session's group any more.
    return f"it leaves {len(left)} processes behind" if code == 0 and len(left) > 2 else ""


def io(program, folder):
    long = pathlib.Path(folder, "long")
    long.write_bytes(b"A" * 9000)
    inside = pathlib.Path(folder, "inside")
    inside.mkdir()
    return [run(program, inside.resolve(), folder=folder), run(program, "cut", long, folder=folder, want=FAULT),
            "" if not any(inside.iterdir()) else "it leaves files behind"]


def live(program, folder):
    calls, bare, threads = (harness.build(name) for name in ("calls", "bare", "threads"))

    def address(path, name):
        return next(int(line.split()[0], 16) for line in subprocess.run(["nm", path], capture_output=True, text=True, check=True).stdout.splitlines() if line.split()[-1] == name)

    wrong = [run(program, calls, address(calls, "leaf"), address(calls, "total"), bare, address(bare, "again"), folder,
                 threads, address(threads, "meet"), folder=folder)]
    # Two programs were let go, and one of them writes its line when its debugger has ended long ago
    for name, line in (("written", "sum 139, 6, 7, 2.5, alone\n"), ("late", "late\n")):
        path = pathlib.Path(folder, name)
        for _ in range(100):
            if path.exists() and path.stat().st_size:
                break
            time.sleep(0.05)
        if not path.exists() or path.read_text() != line:
            wrong.append(f"the program that was let go, and was to write '{name}', didn't go on")
    return wrong


RUNS = {"io": io, "live": live}


def one(job):
    name, level = job
    program = ROOT / f"build/units/{name}{level}"
    with turns.turn():
        r = subprocess.run([ROOT / "scripts/build.sh", level, f"tests/units/{name}.npk", program.relative_to(ROOT)], cwd=ROOT, capture_output=True, text=True,
                       env={"LLVM_BIN": "/usr/lib/llvm-20/bin", **os.environ})
    if r.returncode:
        return f"{name} can't be built at {level}:\n{(r.stdout + r.stderr)[-3000:]}"
    with turns.turn(), tempfile.TemporaryDirectory(prefix="npkdebug-units-") as folder:
        wrong = [w for w in RUNS[name](program, folder) if w]
        said = pathlib.Path(folder, "said").read_text(errors="replace").splitlines()
    return f"{name} {level}: " + "\n".join(wrong) if wrong else next((line for line in said if "checks hold" in line), name) + f" at {level}"


def main():
    names = sys.argv[1:] or list(RUNS)
    there = {p.stem for p in (ROOT / "tests/units").glob("*.npk")} - {"check"}
    if there != set(RUNS):
        print(f"programs without a run, or runs without a program: {sorted(there ^ set(RUNS))}")
        return 1
    # Before anybody has a turn: who has one mustn't wait for another
    harness.build_all(("calls", "bare", "threads"))
    with concurrent.futures.ThreadPoolExecutor() as pool:
        said = list(pool.map(one, [(n, level) for n in names for level in LEVELS]))
    print("\n".join(said))
    return 0 if all(" checks hold at " in s for s in said) else 1


if __name__ == "__main__":
    sys.exit(main())
