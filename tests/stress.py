#!/usr/bin/env python3
"""Many things at once: threads, signals, processes, coming and going (AT-16, plan doc 05 §6).

    tests/stress.py [--tool PROGRAM] [threads|signals|storm|forks|attach|killed|asked]...

tests/programs/busy.c counts itself whether all went right, so nothing here depends on another debugger.

threads  200 threads that come and go pass a breakpoint, with and without a condition: every pass is counted, none twice
signals  a thousand signals a second come from outside while the program is stepped, and every step goes to the next line
storm    the next signal is there before the last one's handler is done, and steps get somewhere all the same, recorded or not
forks    a hundred children, by fork, vfork and execve, are let go, and no trap is in them; then forty are followed, one after the other
attach   500 times to a program with three threads that adds up. It's right at the end, and nothing of ours is left in it
killed   npkdebug is killed at a random moment: what it started ends too, and what it was attached to and what stood still goes on
asked    somebody asks npkdebug to stop or to end, at a random moment: it does, and a program that was there before goes on
"""
import argparse
import concurrent.futures
import os
import pathlib
import random
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402

LIMIT = 300
QUIET = ["set width 0", "set height 0", "set confirm off", "set print thread-events off", "set print inferior-events off"]


def words(tool, commands, program):
    return [tool, "-q", "-nx", "-batch", *(w for c in QUIET + commands for w in ("-ex", c)), *program]


def said_by(tool, commands, *program):
    r = subprocess.run(words(tool, commands, ["--args", *program] if program else []), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=LIMIT)
    return r.stdout


def expect(name, said, *wanted):
    """What's missing in an answer."""
    return [f"{name}: {w!r} isn't there, but\n" + "".join(f"      {line}\n" for line in said.splitlines()[-12:]) for w in wanted if not re.search(w, said)]


# --- threads -------------------------------------------------------------------------------------------------------------------


def threads(tool, busy):
    def one(kind):
        if kind == "all":
            return expect("threads", said_by(tool, ["break pass", "ignore 1 100000", "run", "info breakpoints"], busy, "threads"), r"passed 200 odd 100\n", r"already hit 200 times")
        if kind == "some":
            return expect("threads with a condition", said_by(tool, ["break pass if n % 2 == 1", "ignore 1 100000", "run", "info breakpoints"], busy, "threads"), r"passed 200 odd 100\n", r"already hit 100 times")
        if kind == "crowd":
            # Most of the time the others stand right in front of the breakpoint, and have still to come by it
            source = (ROOT / "tests/programs/crowd.c").read_text().splitlines()
            line = next(i for i, text in enumerate(source, 1) if "++*" in text)
            return expect("a crowd", said_by(tool, [f"break {line}", "ignore 1 100000", "run", "info breakpoints"], str(harness.build("crowd"))), r"passed 4000\n", r"already hit 4000 times")
        # Each stop is a stop of the user's, who goes on
        said = said_by(tool, ["break pass", "run", *["continue"] * 200], busy, "threads")
        n = [int(x) for x in re.findall(r"hit Breakpoint 1, pass \(n=(\d+)\)", said)]
        return expect("threads one by one", said, r"passed 200 odd 100\n") + ([] if sorted(n) == list(range(200)) else [f"threads one by one: these came: {sorted(n)}"])

    # Now and then the news of a new thread come in another order, so it's done often, and several at a time
    kinds = ["all", "some", "each", "crowd"] * 3 + ["each"] * 200
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return len(kinds), [x for bad in pool.map(one, kinds) for x in bad]


# --- signals --------------------------------------------------------------------------------------------------------------------


def signals(tool, busy):
    def one(command):
        commands = ["handle SIGUSR1 nostop noprint pass", "break 73", "run", "print $_inferior", "delete", *[command] * 300, "break 77", "continue", "kill"]
        source = (ROOT / "tests/programs/busy.c").read_text().splitlines()
        first = next(i for i, line in enumerate(source, 1) if "even += i;" in line)
        last = next(i for i, line in enumerate(source, 1) if '"even %d' in line)
        commands = [c.replace("break 73", f"break {first}").replace("break 77", f"break {last}") for c in commands]
        with tempfile.TemporaryFile("w+") as out:
            p = subprocess.Popen(words(tool, [*commands[:-1], "next", "continue"], ["--args", busy, "steps"]), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
            over = threading.Event()

            def send():
                # The program is the child of npkdebug that runs this file
                child = None
                while not over.is_set():
                    if child is None:
                        for n in pathlib.Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text().split() if p.poll() is None else []:
                            try:
                                if os.readlink(f"/proc/{n}/exe") == busy:
                                    child = int(n)
                            except OSError:
                                pass
                    else:
                        try:
                            os.kill(child, signal.SIGUSR1)
                        except OSError:
                            return
                    time.sleep(0.001)

            # Not before the program has its handler: the breakpoint is behind that
            def when_ready():
                while not over.is_set():
                    out.flush()
                    if b"$1 = 1" in os.pread(out.fileno(), 1 << 20, 0):
                        return send()
                    time.sleep(0.005)

            sender = threading.Thread(target=when_ready)
            sender.start()
            try:
                p.wait(LIMIT)
            finally:
                over.set()
                sender.join()
                p.kill()
            out.seek(0)
            said = out.read()
        lines = [int(x) for x in re.findall(r"(?m)^(\d+)\t", said.split("$1 = 1", 1)[-1])]
        lines = lines[:300]
        turn = [first + 1, first + 2, first - 1, first]
        wrong = [i for i, line in enumerate(lines) if line != turn[i % 4]]
        bad = expect(f"signals with {command}", said, r"even 4950 odd 9900 passed 100 heard some\n")
        if len(lines) != 300 or wrong:
            bad.append(f"signals with {command}: {len(lines)} steps, and number {wrong[0] if wrong else '-'} went to line {lines[wrong[0]] if wrong else '-'}")
        return bad

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        return 2, [x for bad in pool.map(one, ["next", "step"]) for x in bad]


# --- a storm of signals ---------------------------------------------------------------------------------------------------------

STEPS = 60


def storm(tool, busy):
    """The next signal is there before the last one's handler is done. Each step has to get somewhere all the same."""
    def one(kind):
        source = (ROOT / "tests/programs/busy.c").read_text().splitlines()
        line = next(i for i, text in enumerate(source, 1) if "passed += i;" in text)
        if kind == "recorded":
            before, after = ["record"], ["reverse-stepi", "stepi", "record stop"]
        else:
            before, after = [], []
        commands = ["handle SIGALRM nostop noprint pass", f"break {line} if i == 3", "run", *before, *["set $was = $pc", "stepi", r'printf "gone on %d\n", $pc != $was'] * STEPS, "print heard < 5000", *after, "delete", "continue"]
        said = said_by(tool, commands, busy, "storm")
        n = said.count("gone on 1\n")
        return expect(f"a storm, {kind}", said, r"= 1\n(?s:.*)passed 4950 heard some\n") + ([] if n == STEPS else [f"a storm, {kind}: {n} of {STEPS} steps went on"])

    kinds = ["as it is", "recorded"] * 3
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        return len(kinds), [x for bad in pool.map(one, kinds) for x in bad]


# --- forks ----------------------------------------------------------------------------------------------------------------------


def forks(tool, busy):
    out = expect("children that are let go", said_by(tool, ["break in_child", "break threads", "watch passed", "run"], busy, "breed"), r"good 100\n", r"exited normally\]")
    said = said_by(tool, ["set follow-fork-mode child", "break in_child", "run", "print $_inferior"], busy, "line", "40")
    # The last of them ends by itself, and all others behind it
    out += expect("children that are followed", said, r"\[Inferior 41 \(process \d+\) exited with code 07\]", r"\$1 = 41\n")
    # What npkdebug started and then let go has no debug register left either
    said = said_by(tool, ["break steps", "run", "watch passed", "continue", "delete", "detach"], busy, "steps")
    out += expect("a program that was started and let go", said, r"even 4950 odd 9900 passed 100 heard none")
    # The parent gets its memory back without a trap, and says so when npkdebug has let it go
    said = said_by(tool, ["set follow-fork-mode child", "break borrow", "run", "continue"], str(harness.build("lends")))
    out += expect("a parent whose memory was borrowed", said, r"(?m)^3 8 2$")
    said = said_by(tool, ["set detach-on-fork off", "set schedule-multiple on", "break in_child", "run", *["continue", "inferior 1", "continue"] * 12], busy, "breed")
    numbers = re.findall(r"Thread (\d+)\.1 \"busy\" hit Breakpoint 1\.\d+, in_child \(n=(\d+)\)", said)
    if len(set(numbers)) < 4:
        out += [f"children beside their parent: only these stopped: {numbers}\n{said[-900:]}"]
    return 5, out


# --- attach --------------------------------------------------------------------------------------------------------------------------


def text_of(program):
    """Where the code of a program stands, and what the file has there."""
    head = subprocess.run(["readelf", "-WS", program], capture_output=True, text=True).stdout
    at, offset, size = re.search(r"\.text\s+PROGBITS\s+(\w+)\s+(\w+)\s+(\w+)", head).groups()
    data = pathlib.Path(program).read_bytes()
    return int(at, 16), data[int(offset, 16):int(offset, 16) + int(size, 16)]


def attach(tool, busy):
    times = 50
    address, code = text_of(busy)

    def one(n):
        p = subprocess.Popen([busy, "sums"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
        try:
            each = int(p.stdout.readline().split()[1])
            # In some rounds the program goes on for a moment, with traps in it, and in the last one with a watched variable
            loop = [f"attach {p.pid}", "detach", f"attach {p.pid}", "tbreak one_round", "continue", "bt 1", "detach", f"attach {p.pid}", "break one_round if x == 77777", "stepi", "nexti", "delete", "detach"]
            commands = [c for _ in range(times // 3) for c in loop] + [f"attach {p.pid}", "watch watched", "break one_round", "continue", "detach"]
            said = said_by(tool, commands)
            bad = []
            if said.count("detached]") + 0 not in (0, times // 3 * 3 + 1):
                bad.append(f"attach {n}: it was let go {said.count('detached]')} times")
            wrong = [line for line in said.splitlines() if re.search(r"ptrace|not being run|exited|terminated|Cannot|warning", line)]
            if wrong:
                bad.append(f"attach {n}: {wrong[:3]}")
            time.sleep(0.05)
            if p.poll() is not None:
                return bad + [f"attach {n}: it ended with {p.returncode}, after\n{said[-600:]}"]
            status = pathlib.Path(f"/proc/{p.pid}/status").read_text()
            if "TracerPid:\t0\n" not in status or "State:\tt" in status or "State:\tT" in status:
                bad.append(f"attach {n}: somebody still holds it")
            with open(f"/proc/{p.pid}/mem", "rb", 0) as memory:
                memory.seek(address)
                if memory.read(len(code)) != code:
                    bad.append(f"attach {n}: its code has changed")
            # A debug register that's left would end it here
            p.send_signal(signal.SIGTERM)
            said = p.communicate(timeout=60)[0]
            r = re.search(r"rounds (\d+) total (\d+) watched 3", said)
            if p.returncode or not r or int(r[1]) * each % 2**64 != int(r[2]):
                bad.append(f"attach {n}: it ended with {p.returncode} and said {said!r}")
            return bad
        finally:
            p.kill()

    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        return 10, [x for bad in pool.map(one, range(10)) for x in bad]


# --- killed ----------------------------------------------------------------------------------------------------------------------------


def killed(tool, busy):
    def one(n):
        chance = random.Random(n)
        started = n % 2 == 0
        with tempfile.TemporaryDirectory() as folder:
            mark = f"{folder}/busy-{n}"
            os.link(busy, mark) if os.stat(busy).st_dev == os.stat(folder).st_dev else pathlib.Path(mark).write_bytes(pathlib.Path(busy).read_bytes())
            os.chmod(mark, 0o755)
            pathlib.Path(folder, "continue").write_text("while 1\ncontinue\nend\n")
            other = None if started else subprocess.Popen([mark, "sums"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
            try:
                if other:
                    each = int(other.stdout.readline().split()[1])
                    # It has gone some way, and stands still now. While it goes, a trap of ours may be on its way, and nobody could help
                    way = chance.choice([["stepi"] * 3, ["break one_round", "continue"], ["break one_round", "continue", "next"], ["watch watched", "break one_round", "continue", "continue"], ["print one_round()"], []])
                    commands = [f"attach {other.pid}", *way, "echo ready\\n", "shell sleep 5"]
                else:
                    commands = ["break one_round", "run", f"source {folder}/continue"]
                p = subprocess.Popen(words(tool, commands, [] if other else ["--args", mark, "sums"]), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if other else subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if other:
                    while p.stdout.readline() not in (b"ready\n", b""):
                        pass
                time.sleep(chance.uniform(0, 0.1 if other else 0.7))
                p.kill()
                p.wait()
                if other:
                    p.stdout.close()
                time.sleep(0.2)
                if other:
                    status = pathlib.Path(f"/proc/{other.pid}/status").read_text()
                    other.send_signal(signal.SIGTERM)
                    said = other.communicate(timeout=60)[0]
                    r = re.search(r"rounds (\d+) total (\d+) watched 3", said)
                    if "TracerPid:\t0\n" not in status or not r or int(r[1]) * each % 2**64 != int(r[2]):
                        return [f"killed {n}: the program that npkdebug was attached to ended with {other.returncode} and said {said!r}"]
                    return []
                for _ in range(50):
                    left = [q for q in os.listdir("/proc") if q.isdigit() and is_at(q, mark)]
                    if not left:
                        return []
                    time.sleep(0.1)
                return [f"killed {n}: what npkdebug started is still there: {left}"]
            finally:
                if other:
                    other.kill()

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        return 30, [x for bad in pool.map(one, range(30)) for x in bad]


def is_at(process, path):
    try:
        return os.readlink(f"/proc/{process}/exe").split(" (deleted)")[0] == path
    except OSError:
        return False


# --- asked to end ----------------------------------------------------------------------------------------------------------------------


def asked(tool, busy):
    """Ctrl-C from elsewhere ends what a script does, and the other two signals end npkdebug, at any moment. A program that was there before goes on, also if it runs just then."""
    def one(n):
        chance = random.Random(n)
        with tempfile.TemporaryDirectory() as folder:
            pathlib.Path(folder, "continue").write_text("while 1\ncontinue\nend\n")
            pathlib.Path(folder, "count").write_text("set $i = 0\nwhile 1\nset $i = $i + 1\nend\n")
            other = subprocess.Popen([busy, "sums"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
            p = None
            try:
                each = int(other.stdout.readline().split()[1])
                way = chance.choice([["continue"], ["break one_round", f"source {folder}/continue"], ["break one_round if 0", "continue"], ["watch watched", "continue"], [f"source {folder}/count"], ["break one_round if 0", f"source {folder}/continue"]])
                # On its own, so that a signal that it sends to the wrong ones hits nobody else
                p = subprocess.Popen(words(tool, [f"attach {other.pid}", *way], []), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
                time.sleep(chance.uniform(0.15, 0.7))
                which = [signal.SIGTERM, signal.SIGHUP, signal.SIGINT][n % 3]
                # A script that lets the program go on does so again, so Ctrl-C is pressed until it's a command that it meets
                for _ in range(200):
                    p.send_signal(which)
                    try:
                        said = p.communicate(timeout=0.1)[0]
                        break
                    except subprocess.TimeoutExpired:
                        said = None
                if said is None:
                    p.kill()
                    return [f"asked {n}: npkdebug goes on after {which.name} with {way}"]
                if which != signal.SIGINT and p.returncode != 128 + which:
                    return [f"asked {n}: npkdebug ends with {p.returncode} after {which.name}: {said[-300:]!r}"]
                status = pathlib.Path(f"/proc/{other.pid}/status").read_text()
                other.send_signal(signal.SIGTERM)
                said = other.communicate(timeout=60)[0]
                r = re.search(r"rounds (\d+) total (\d+) watched 3", said)
                if "TracerPid:\t0\n" not in status or not r or int(r[1]) * each % 2**64 != int(r[2]):
                    return [f"asked {n}: after {which.name} with {way} the program ended with {other.returncode} and said {said!r}"]
                return []
            finally:
                other.kill()
                if p:
                    p.kill()

    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        return 200, [x for bad in pool.map(one, range(200)) for x in bad]


PARTS = {"threads": threads, "signals": signals, "storm": storm, "forks": forks, "attach": attach, "killed": killed, "asked": asked}


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    ask.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    ask.add_argument("parts", nargs="*")
    want = ask.parse_args()
    tool, busy = os.path.abspath(want.tool), str(harness.build("busy"))
    if any(p not in PARTS for p in want.parts):
        ask.error(f"the parts are {', '.join(PARTS)}")
    failed = False
    for name in want.parts or PARTS:
        begin = time.time()
        try:
            n, wrong = PARTS[name](tool, busy)
        except subprocess.TimeoutExpired as e:
            n, wrong = 1, [f"{name}: no end after {e.timeout} seconds, with {(e.stdout or b'')[-300:]!r}"]
        for line in wrong[:8]:
            print("  " + line)
        print(f"{name}: {n} runs, {len(wrong)} of them wrong, {time.time() - begin:.0f} s")
        failed = failed or bool(wrong)
    return failed


if __name__ == "__main__":
    sys.exit(main())
