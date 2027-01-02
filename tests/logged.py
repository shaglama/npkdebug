#!/usr/bin/env python3
"""What npkdebug answers about a recording is what the program has noted itself (AT-21, plan doc 04 §4, doc 05 §9).

    tests/logged.py [--tool PROGRAM] [--count N] [--seed N] [--show]

tests/programs/logged.c changes its variables in all sorts of ways, and notes each change: the line, and the value before and after it.
Its functions note their calls. Each of N numbers has it do something else. It's recorded, in every third round with values that were
changed by hand in between, and then `values`, `last-write`, `first`, `last`, `calls`, `when` and `goto` are asked, from the end, from
places in the past, and from a file that the recording was saved to. Every answer is held against the notes.

And nobody has to wait for an answer: in tests/programs/long_way.c there's so much to look through that it takes long, and Ctrl-C ends
that at any moment. The program stands where it stood then.
"""
import argparse
import concurrent.futures
import os
import pathlib
import queue
import random
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests/cases")]
import harness  # noqa: E402
import turns  # noqa: E402

LIMIT = float(os.environ.get("LOGGED_LIMIT", "60"))          # seconds for one answer
NUMBER = r"(-?\d+(?:\.\d+)?(?:e\+\d+)?)"
NAMES = ["whole", "wide", "small", "group.second[1]", "real"]
KEPT, ENTERS, LEAVES = 5, 6, 7
BY_HAND = 7654321


class Wrong(Exception):
    pass


class Talk:
    """A debugger that's asked one thing after the other."""

    def __init__(self, tool, where, *words):
        self.p = subprocess.Popen([tool, "-q", "-nx", *words], cwd=where, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
        self.lines, self.asked, self.all = queue.Queue(), 0, []
        threading.Thread(target=self.reads, daemon=True).start()
        for c in "set width 0", "set height 0", "set confirm off", "set print elements unlimited", "handle SIGUSR1 nostop noprint pass":
            self.ask(c)

    def reads(self):
        for line in self.p.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def ask(self, *commands):
        """What's said to them."""
        self.asked += 1
        mark, said = f"## {self.asked}\n", ""
        self.p.stdin.write("".join(c + "\n" for c in commands) + f"echo \\n{mark[:-1]}\\n\n")
        while not said.endswith("\n" + mark):
            try:
                line = self.lines.get(timeout=LIMIT)
            except queue.Empty:
                raise Wrong(f"no answer to {commands} after {LIMIT:.0f} seconds: {said[-400:]!r}") from None
            if line is None:
                raise Wrong(f"it ends at {commands}: {said[-400:]!r}")
            said += line
        said = re.sub(r"(?m)^(\((gdb|npkdebug)\) ?)+", "", said[:-len(mark)])
        self.all.append("".join(f"> {c}\n" for c in commands) + said)
        return said.strip("\n")

    def number(self, what):
        said = self.ask(f'printf "%ld\\n", (long) ({what})')
        if not re.fullmatch(r"-?\d+", said):
            raise Wrong(f"{what} should be a number and is {said!r}")
        return int(said)

    def ends(self):
        self.p.kill()
        self.p.wait()


def whole(text):
    return int(text) if re.fullmatch(r"-?\d+", text) else int(float(text))


def notes_of(text):
    return [tuple(map(int, n)) for n in re.findall(r"(?m)^note (\S+) (\S+) (\S+) (\S+) (\S+)$", text)]


def rows_of(said):
    """The rows of `values`: whether the program stands there, the place, the number, and who has given it."""
    return [(m[1] == "*", m[2], whole(m[3]), m[4]) for m in re.finditer(rf"(?m)^([ *]) (\d+\.\d+) +{NUMBER}(?: '[^']*(?:'')?')? +(.*)$", said)]


class Round:
    """One recording and what's asked about it."""

    def __init__(self, tool, seed, where, by_hand):
        self.chance = random.Random(seed)
        self.tool, self.seed, self.where = tool, seed, where
        self.words = f"{seed} {self.chance.choice([20, 60, 150])}"
        self.hands = sorted(self.chance.sample(range(2, 19), 3)) if by_hand else []
        self.answers = 0

    def begins(self, talk, out, *then):
        """The program runs up to its end, with what's changed by hand. Gives how many notes there were at each of those changes."""
        talk.ask("break ready", f"run {self.words} > {out}", *then, "delete")
        changed = []
        if self.hands:
            talk.ask("break changes")
            for i, n in enumerate(self.hands):
                talk.ask(f"continue {n - (self.hands[i - 1] if i else 0)}")
                was = talk.number("whole")
                talk.ask(f"set var whole = {BY_HAND + 1000 * i}")
                changed.append((talk.number("count"), was, BY_HAND + 1000 * i))
        talk.ask("delete", "break done", "continue")
        return changed

    def learns(self):
        """What the program notes when nobody records it."""
        talk = Talk(self.tool, self.where, str(harness.build("logged")))
        try:
            self.changed = self.begins(talk, "plain")
            talk.ask("delete", "continue")
        finally:
            talk.ends()
        self.notes = notes_of((self.where / "plain").read_text())
        if not self.notes:
            raise Wrong("the program has noted nothing")
        # For each variable: how many notes there were, the line, the value before, and the one after
        self.of = {name: [(i, n[1], n[3], n[4]) for i, n in enumerate(self.notes) if n[0] == k] for k, name in enumerate(NAMES)}
        self.of["whole"] = sorted(self.of["whole"] + [(c, None, was, now) for c, was, now in self.changed], key=lambda x: (x[0], x[1] is not None))

    def should(self, what, said, is_so):
        self.answers += 1
        if not is_so:
            raise Wrong(f"{what}: {said}")

    def values(self, talk, name, expected=None, began=0):
        """Gives the places of the changes."""
        said = talk.ask(f"values {name}")
        rows, changes = rows_of(said), self.of[name] if expected is None else expected
        if not changes:
            self.should(f"values {name} without a change", said, said == f"{name} has had only one value: {began}" or len(rows) == 1)
            return []
        self.should(f"values {name}", f"{said}\n    should be {changes}", [r[2] for r in rows[1:]] == [c[3] for c in changes] and rows[0][1:3] == ("0.0", began))
        for r, c in zip(rows[1:], changes):
            good = r[3] == "by hand" if c[1] is None else c[1] == 0 or r[3].endswith(f" at logged.c:{c[1]}")
            self.should(f"values {name}, the line", f"{r} should be {c}", good)
        return [r[1] for r in rows[1:]]

    def last_writes(self, talk, name, count, most):
        """Back from one change to the one before, from where there are `count` notes."""
        left = [c for c in self.of[name] if c[0] < count]
        # It may stand right behind a change that isn't noted yet
        now = talk.number(name)
        for c in self.of[name]:
            if c[0] == count and now != (left[-1][3] if left else 0):
                left.append(c)
        for c in left[::-1][:most]:
            said = talk.ask(f"last-write {name}")
            m = re.match(re.escape(name) + rf" is {NUMBER}.* here, and (the next instruction makes it|the system call makes it|it was changed by hand to) {NUMBER}", said)
            self.should(f"last-write {name}", f"{said}\n    should be {c}", m and (whole(m[1]), whole(m[3])) == c[2:] and (m[2].startswith("it was") == (c[1] is None)))
            self.should(f"last-write {name}, the line", f"{said}\n    should be {c}", not c[1] or f"logged.c:{c[1]}\n" in said)
            self.should(f"last-write {name}, the place", f"{talk.number('count')} notes and not {c}", talk.number("count") == c[0] and talk.number(name) == c[2])
        if len(left) <= most:
            said = talk.ask(f"last-write {name}")
            self.should(f"last-write {name} at the beginning", said, said.startswith(f"{name} has been 0") and said.endswith("since the recording began."))

    def where_it_holds(self, talk, name):
        changes = self.of[name]
        if not changes:
            return
        v = self.chance.choice(changes)[3]
        first = (0, 0, 0, 0) if v == 0 else next(c for c in changes if c[3] == v)
        talk.ask(f"first if {name} == {v}")
        self.should(f"first if {name} == {v}", f"{talk.number('count')} notes, {name} is {talk.number(name)}; should be {first}", talk.number("count") == first[0] and talk.number(name) == v)
        last = max(i for i, c in enumerate(changes) if c[3] == v)
        end = changes[last + 1][0] if last + 1 < len(changes) else len(self.notes)
        talk.ask(f"last if {name} == {v}")
        self.should(f"last if {name} == {v}", f"{talk.number('count')} notes, {name} is {talk.number(name)}; should be {end}", talk.number("count") == end and talk.number(name) == v)
        said = talk.ask(f"first if {name} == 123123")
        self.should(f"first if {name} == 123123", said, said == f"{name} == 123123 never holds in the recording.")

    def expression(self, talk):
        """Something that only single steps can watch."""
        whole, small, was, changes = 0, 0, 0, []
        everything = sorted([(i, 1, n[0], n[1], n[4]) for i, n in enumerate(self.notes) if n[0] in (0, 2)] + [(c, 0, 0, None, now) for c, _, now in self.changed])
        for i, _, what, line, now in everything:
            whole, small = (now, small) if what == 0 else (whole, now)
            if whole * 2 + small != was:
                changes.append((i, line, was, whole * 2 + small))
                was = whole * 2 + small
        self.values(talk, "whole * 2 + small", changes)

    def calls(self, talk):
        entered, depth = [], 0
        for i, n in enumerate(self.notes):
            if n[0] == ENTERS:
                entered.append([i, n[2], n[3], n[4], depth, None])
                depth += 1
            if n[0] == LEAVES:
                depth -= 1
                next(e for e in entered if e[1] == n[2])[5] = n[4]
        said = talk.ask("calls deep")
        if not entered:
            self.should("calls deep without one", said, "never" in said or "no call" in said)
            return
        found = [(m.start(2) - m.start(), int(m[2]), int(m[3]), int(m[4]), m[1]) for m in re.finditer(r"(?m)^(\d+\.\d+) +deep \(n=(-?\d+), with=(-?\d+)\) = (-?\d+), from \w+ at logged\.c:\d+$", said)]
        least = min((f[0] for f in found), default=0)
        self.should("calls deep", f"{said}\n    should be {entered}", [((f[0] - least) // 2, *f[1:4]) for f in found] == [(e[4], e[2], e[3], e[5]) for e in entered])
        for f, e in self.chance.sample(list(zip(found, entered)), min(3, len(found))):
            talk.ask(f"goto {f[4]}")
            self.should(f"goto {f[4]}, a call", f"{talk.number('count')} notes, and should be {e}", talk.number("count") == e[0] and talk.number("n") == e[2])
        n = self.chance.choice(entered)[2]
        for word, e in ("first", next(e for e in entered if e[2] == n)), ("last", next(e for e in entered[::-1] if e[2] == n)):
            talk.ask(f"{word} deep if n == {n}")
            self.should(f"{word} deep if n == {n}", f"{talk.number('count')} notes, and should be {e}", talk.number("count") == e[0] and talk.number("n") == n)

    def variable(self, talk):
        """The values of a variable of a function that's just being called."""
        talk.ask("goto 0.0", "delete", "break looks", f"continue {self.chance.randrange(1, 4)}", "delete", "up")
        if not talk.ask("info frame").count(" in deep "):
            return
        call = talk.number("call")
        expected = [n for n in self.notes if n[0] == KEPT and n[2] == call]
        before = talk.number("count")
        said = talk.ask("values kept")
        rows = rows_of(said)
        # What lay in its place may have been the first value already
        good = [r[2] for r in rows][-len(expected):] == [n[4] for n in expected] and len(rows) - len(expected) <= 1 or [r[2] for r in rows] == [n[4] for n in expected[1:]]
        self.should(f"values kept of call {call}", f"{said}\n    should be {expected}", good)
        self.should("values kept leaves the program where it is", said, talk.number("count") == before and talk.number("call") == call)
        now = [n for i, n in enumerate(self.notes[:before]) if n[0] == KEPT and n[2] == call]
        said = talk.ask("last-write kept")
        if len(now) > 1:
            self.should(f"last-write kept of call {call}", f"{said}\n    should be {now[-1]}", f"kept is {now[-1][3]} here, and the next instruction makes it {now[-1][4]}." in said and talk.number("call") == call)

    def places(self, talk):
        """From anywhere to anywhere."""
        state = 'printf "%lx %lx %lx %lx %lx %lx %d %ld\\n", $pc, $sp, $rax, $rcx, $rdx, $rdi, count, wide'
        known = {}
        for _ in range(4):
            talk.ask("goto 0.0", "delete", "break tell", f"continue {self.chance.randrange(1, max(2, len(self.notes)))}", "delete", f"stepi {self.chance.randrange(1, 60)}")
            m = re.match(r"The program stands at (\d+\.\d+)[.,]", talk.ask("when"))
            self.should("when", talk.all[-1], m)
            known[m[1]] = talk.ask(state)
            self.should("when says the same once more", talk.all[-2], m[1] in talk.ask("when"))
        for place in self.chance.sample(sorted(known), len(known)):
            talk.ask(f"goto {place}")
            self.should(f"goto {place}", f"{talk.ask(state)} and should be {known[place]}", talk.ask(state) == known[place])
            self.should(f"when after goto {place}", talk.ask("when"), f" {place}" in talk.ask("when"))

    def questions(self, talk):
        todo = [lambda n=n: self.values(talk, n) for n in NAMES] + [lambda n=n: self.where_it_holds(talk, n) for n in NAMES]
        todo += [lambda: self.expression(talk), lambda: self.calls(talk), lambda: self.variable(talk), lambda: self.places(talk), lambda: self.last_writes(talk, self.chance.choice(NAMES), talk.number("count"), 4)]
        for name in self.chance.sample(NAMES, 2):
            self.last_writes(talk, name, len(self.notes), 1000 if name == "small" else 12)
            talk.ask("goto-bookmark end")
        for name in NAMES:
            places = self.values(talk, name)
            for k in self.chance.sample(range(len(places)), min(3, len(places))):
                talk.ask(f"goto {places[k]}")
                c = self.of[name][k]
                self.should(f"goto {places[k]}", f"{talk.number('count')} notes, {name} is {talk.number(name)}, and should be {c}", talk.number("count") == c[0] and talk.number(name) == c[3])
        self.chance.shuffle(todo)
        for one in todo:
            one()

    def run(self):
        self.learns()
        talk = Talk(self.tool, self.where, str(harness.build("logged")))
        try:
            changed = self.begins(talk, "out", "record")
            self.should("the same without a recording", f"{changed}", changed == self.changed)
            self.questions(talk)
            stops = talk.ask("info breakpoints")
            self.should("no stop is left", stops, stops == "No breakpoints, watchpoints, tracepoints, or catchpoints." or "done" in stops)
            talk.ask("record save tape", "goto-bookmark end", "delete", "continue")
            self.should("the program does the same", talk.all[-1], notes_of((self.where / "out").read_text()) == self.notes)
            talk.ends()
            talk = Talk(self.tool, self.where, "-tape", "tape")
            talk.ask("goto-bookmark end")
            self.questions(talk)
        except Wrong as e:
            return f"logged {self.words}{' by hand' if self.hands else ''}: {e}", self.answers, talk.all
        finally:
            talk.ends()
        return "", self.answers, talk.all


def tried(tool, seed, by_hand, show):
    with turns.turn(), tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as where:
        r = Round(tool, seed, pathlib.Path(where), by_hand)
        try:
            wrong, n, said = r.run()
        except Wrong as e:
            wrong, n, said = f"logged {r.words}: {e}", r.answers, []
        if show:
            print("\n".join(said))
        return wrong, n


LONG = ["last-write total", "calls round_over", "values total", "first total == 3", "last-write rounds if rounds == 2", "reverse-continue"]


def given_up(tool, seed):
    """What's wrong with questions that nobody waits for, and how many were asked."""
    chance, t = random.Random(seed), None
    try:
        t = Talk(tool, harness.BUILT, harness.BUILT / "long_way")
        t.ask("break main", "run")
        t.ask("record", "break 17", "continue")
        t.ask("delete", "watch total if total == 3")
        stands = t.ask("frame", "print total", "print rounds").replace("$", "")
        for n in range(8):
            question = LONG[(seed + n) % len(LONG)]
            stop = threading.Timer(chance.choice([0.01, 0.1, 0.5, 1.5]) * (1 + chance.random()), t.p.send_signal, [signal.SIGINT])
            stop.start()
            began = time.monotonic()
            said = t.ask(question)
            stop.join()
            if "Quit" not in said and time.monotonic() - began > 20:
                raise Wrong(f"{question} isn't given up: {said[-300:]!r}")
            # It may have been answered before, and then the next one is given up
            t.ask("echo")
            if question == "reverse-continue" and "Quit" not in said:
                t.ask("goto end")
            now = re.sub(r"(?m)^\$?\d+ = ", "", t.ask("frame", "print total", "print rounds"))
            if now != re.sub(r"(?m)^\$?\d+ = ", "", stands):
                raise Wrong(f"after {question} it stands elsewhere: {now!r}, and before {stands!r}")
        return None, 8
    except Wrong as e:
        return f"long_way {seed}: {e}\n" + "".join(t.all[-4:] if t else []), 0
    finally:
        if t:
            t.ends()


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--show", action="store_true")
    a = parser.parse_args()
    tool = os.path.abspath(a.tool)
    harness.build("logged")
    harness.build("long_way")
    with concurrent.futures.ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        left = list(pool.map(lambda seed: given_up(tool, seed), range(a.seed, a.seed + max(1, a.count // 5))))
        results = list(pool.map(lambda seed: tried(tool, seed, seed % 3 == 0, a.show), range(a.seed, a.seed + a.count)))
    wrong = [w for w, _ in results + left if w]
    for w in wrong[:20]:
        print(w[:3000])
    good = sum(not w for w, _ in results)
    print(f"logged: {good} of {len(results)} recordings are as the program noted, with {sum(n for _, n in results)} answers, and {sum(n for _, n in left)} questions of {8 * len(left)} are given up when asked to")
    return 1 if wrong or not results else 0


if __name__ == "__main__":
    sys.exit(main())
