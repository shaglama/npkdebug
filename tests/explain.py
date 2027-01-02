#!/usr/bin/env python3
"""Gate `explain` (AT-23): for each program that fails, `explain` names the cause (plan doc 04 §5).

    tests/explain.py [--tool TOOL] [--record] [WORD...]

The programs are in tests/explain/*.txt: a line `== NAME OPTIONS`, the source, a line `--`, and the answer with the holes of the cases
({addr}, {far}, {n}, {*}). OPTIONS are for the compiler, which is the system's unless the first one is clang or clang++. Lines that begin
with `> ` in front of the answer are said to npkdebug instead of `run`.

Each program is explained while it stands there, and a second time from a core file that npkdebug writes at the same place: the answer
has to be the same, unless a line `core:` says what comes then. Both are done without the C library's debug information, and if this machine
has some, with it too. With --record the answers as they are go into the files: read them before you believe them. A WORD picks the
programs with it in their name or their file.

What `--report=json` writes about each of them says the same as `explain`, and fits docs/report.schema.json. What else can be in a report
is tried with tests/programs/ends.c, locked.c and traps.npk.
"""
import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import resource
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests/cases")]
import harness  # noqa: E402
from schema import misfit  # noqa: E402

TEXTS = ROOT / "tests/explain"
BUILT = ROOT / "build/explain"
LIMIT = 120                                              # seconds for one talk
HAS_DEBUG = pathlib.Path("/usr/lib/debug/.build-id").is_dir()
MARK = "@@here@@"
CLANGS = list(pathlib.Path("/usr/lib/llvm-20/lib/clang/20/lib/linux").glob("libclang_rt.asan-*.a"))
# Sanitizers are to end a program in a way that somebody can look at
ENV = {**os.environ, "ASAN_OPTIONS": "abort_on_error=1", "UBSAN_OPTIONS": "halt_on_error=1:abort_on_error=1", "TSAN_OPTIONS": "halt_on_error=1:abort_on_error=1", "MSAN_OPTIONS": "abort_on_error=1"}
SCHEMA = json.loads((ROOT / "docs/report.schema.json").read_text())


class Program:
    def __init__(self, file, name, options, source, rest):
        self.file, self.name, self.source = file, name, source
        self.options = options.split()
        lines = rest.split("\n")
        self.before = [x[2:] for x in lines if x.startswith("> ")]
        said = [x for x in lines if x and not x.startswith("> ")]
        cut = said.index("core:") if "core:" in said else len(said)
        self.answer, self.core = said[:cut], said[cut + 1:]
        self.has_core = cut != len(said)

    def build(self):
        """The program, made anew if its source or its options have changed."""
        BUILT.mkdir(parents=True, exist_ok=True)
        stem, end = self.name.rsplit(".", 1)
        options = list(self.options)
        compiler = options.pop(0) + "-20" if options[:1] in (["clang"], ["clang++"]) else {"c": "gcc", "cc": "g++"}[end]
        if not any(x.startswith("-O") for x in options):
            options.insert(0, "-O0")
        last = [x for x in options if x.startswith("-l")]
        command = [compiler, "-g", "-w", "-march=x86-64", *[x for x in options if x not in last], self.name, "-o", stem, *last]
        mark = " ".join(command) + "\n" + self.source
        stamp = BUILT / f".{stem}"
        if not stamp.exists() or stamp.read_text() != mark:
            (BUILT / self.name).write_text(self.source)
            subprocess.run(command, cwd=BUILT, check=True, capture_output=True, text=True)
            stamp.write_text(mark)
        return stem


    def lacks(self):
        """Whether the program needs Clang's own library for its sanitizers, and that isn't here: GitHub's machines don't have it."""
        finds = [x for x in self.options if x.startswith("-fsanitize=")]
        return bool(finds) and self.options[0].startswith("clang") and not any("trap" in x for x in self.options) and not CLANGS


def read_programs(words=()):
    out = []
    for path in sorted(TEXTS.glob("*.txt")):
        for m in re.finditer(r"^== (\S+)([^\n]*)\n(.*?)^--\n(.*?)(?=^== |\Z)", path.read_text(), re.M | re.S):
            p = Program(path, *m.groups())
            if not words or any(w in p.name or w == path.stem for w in words):
                out.append(p)
    return out


def asked(tool, stem, commands, more=(), bare=True):
    """What's said behind the mark, and the lines on stderr that are npkdebug's own trouble."""
    line = [*tool, "-q", "-nx", "-batch"]
    if bare:
        line += ["-iex", "set debug-file-directory /nonexistent"]
    for c in commands:
        line += ["-ex", c]
    done = subprocess.run([*line, stem, *more], cwd=BUILT, env=ENV, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=LIMIT)
    said = done.stdout.split(MARK + "\n")
    answer = said[1].rstrip("\n").split("\n") if len(said) > 1 else ["(it never came to explain)", *done.stdout.splitlines()[-4:]]
    trouble = [x for x in done.stderr.splitlines() if "npkdebug:" in x or "can't be written" in x]
    return [x.rstrip() for x in answer] + trouble


def tried(tool, program):
    """A list of pairs: which way, and what it said."""
    stem = program.build()
    before = program.before or ["run"]
    ways = []
    with tempfile.TemporaryDirectory() as folder:
        core = f"{folder}/core"
        mark = f"echo {MARK}\\n"
        for bare in ([True, False] if HAS_DEBUG else [True]):
            how = "" if bare else " with the C library's debug information"
            ways.append(("as it stands there" + how, asked(tool, stem, [*before, mark, "explain", mark, f"generate-core-file {core}"], bare=bare)))
            if os.path.exists(core):
                ways.append(("from a core file" + how, asked(tool, stem, [mark, "explain"], [core], bare=bare)))
                if bare:
                    ways.append(("in the report about a core file", in_words(reported(tool, ["-c", core, stem])[0])))
                os.unlink(core)
    if not program.before:
        r = reported(tool, [stem])[0]
        if isinstance(r, str) or "explanation" in r:          # of some nothing is left
            ways.append(("in the report", in_words(r)))
    return ways


# --- reports ------------------------------------------------------------------------------------------------------------------------------------


def read_report(out, trouble):
    """The report, or what's wrong with it as a text."""
    try:
        said = json.loads(out)
    except ValueError as e:
        return f"it isn't JSON: {e}: {out[:300]!r} {trouble[-300:]}"
    wrong = misfit(SCHEMA, said, SCHEMA["$defs"], "the report")
    return wrong or said


def reported(tool, words, folder=BUILT):
    """A report, and what the program itself has written."""
    line = [*tool, "-nx", "-iex", "set debug-file-directory /nonexistent", "--report=json", *words]
    done = subprocess.run(line, cwd=folder, env=ENV, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=LIMIT)
    return read_report(done.stdout, done.stderr), done.stderr, done.returncode


def in_words(report):
    """What a report says of the cause, as `explain` would put it."""
    if isinstance(report, str) or "explanation" not in report:
        return [str(report)[:400]]
    return [report["explanation"]["summary"], *["  " + x for x in report["explanation"]["details"]]]


def waited_for(tool, words, until, how):
    """The report of a program that doesn't end by itself: npkdebug gets a signal when the program has said `until`."""
    line = [*tool, "-nx", "-iex", "set debug-file-directory /nonexistent", "--report=json", *words]
    with subprocess.Popen(line, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, start_new_session=True) as p:
        watch = threading.Timer(LIMIT, p.kill)
        watch.start()
        for x in p.stderr:
            if until in x:
                break
        time.sleep(0.3)
        p.send_signal(how)
        out, trouble = p.communicate()
        watch.cancel()
    return read_report(out, trouble)


def more_reports(tool):
    """What the reports say of programs that end in other ways. The answer is a list of what's wrong."""
    wrong = []

    def check(what, report, *facts):
        for name, want in facts:
            there = report
            for step in name.split(".") if name else []:
                there = there[int(step)] if isinstance(there, list) and int(step) < len(there) else there.get(step) if isinstance(there, dict) else None
            try:
                good = bool(want(there)) if callable(want) else there == want
            except (TypeError, AttributeError, KeyError):         # something isn't there at all
                good = False
            if not good:
                wrong.append(f"the report about {what}: {name} is {there!r}" + (f", and not {want!r}" if not callable(want) else "") + (f" ({report[:300]})" if isinstance(report, str) else ""))

    ends, locked, traps = (str(harness.build(x)) for x in ("ends", "locked", "traps"))
    r, said, code = reported(tool, [ends, "exit", "two words", "a'quote", "--report=json"])
    check("a program that ends by itself", r, ("end", {"how": "exit", "code": 3}), ("arguments", ["exit", "two words", "a'quote", "--report=json"]), ("explanation", None), ("threads", None))
    if code != 0 or "argument 2 is two words\nargument 3 is a'quote\nargument 4 is --report=json\n" not in said:
        wrong.append(f"the report about a program that ends by itself: exit code {code}, and the program wrote {said!r}")
    r, _, code = reported(tool, ["--return-child-result", ends])
    check("its exit code", code, ("", lambda _: code == 3))
    r, said, code = reported(tool, ["/nowhere/to/be/found"])
    check("a program that isn't there", r, ("end.how", "not started"), ("end.why", lambda x: "No such file" in x))
    check("what npkdebug ends with", code, ("", lambda _: code == 1))
    r, _, _ = reported(tool, [ends, "handled"])
    check("faults with a handler", r, ("end", {"how": "exit", "code": 3}), ("handled.count", 2), ("handled.signal", "SIGSEGV"), ("handled.cause", "null-pointer"), ("handled.summary", lambda x: x.startswith("SIGSEGV: look_at (ends.c:11) reads 4 bytes at address 0x0")))
    r, _, _ = reported(tool, [ends, "both"])
    check("a fault after others", r, ("end.how", "signal"), ("end.meaning", "Segmentation fault"), ("handled.count", 2), ("explanation.address", "0x10"), ("threads.0.frames.0.function", "look_at"), ("threads.0.frames.0.arguments.0", {"name": "p", "type": "const int *", "value": "0x10"}),
          ("threads.0.frames.0.source.first", 8), ("threads.0.frames.1.locals.0.name", "how"))
    r, _, _ = reported(tool, [ends, "ignored"])
    check("a signal that's ignored", r, ("end", {"how": "exit", "code": 3}), ("handled", None))
    r, _, _ = reported(tool, [ends, "killed"])
    check("a program that's killed", r, ("end.how", "signal"), ("end.signal", "SIGKILL"), ("threads", None))
    r, _, _ = reported(tool, ["-ex", "break look_at", ends, "both"])
    check("a breakpoint", r, ("end", {"how": "stopped"}), ("explanation.cause", "none"))
    for how in (signal.SIGINT, signal.SIGTERM):
        r = waited_for(tool, [locked, "now"], "now", how)
        check(f"threads that wait for each other, asked with {how.name}", r, ("end", {"how": "interrupted"}), ("explanation.cause", "deadlock"), ("deadlock", lambda x: x.startswith("Threads 2 and 3 wait for each other")), ("waiting.0.for", "end of a thread"), ("waiting.0.owner", 2), ("waiting.1.for", "mutex"), ("waiting.1.owner", 3),
              ("threads.1.frames", lambda x: any(f.get("function") == "move" and f["locals"] == [] and len(f["arguments"]) == 2 for f in x)))
    r, _, _ = reported(tool, [traps])
    check("a trap of Nitpick", r, ("end", {"how": "trap", "trap": "OutOfBounds"}), ("explanation.summary", lambda x: x == "OutOfBounds: npk.traps.third (near traps.npk:4) uses an index that's out of bounds."))
    with subprocess.Popen([ends, "waits"], stdout=subprocess.PIPE, text=True) as p:
        while p.stdout.readline() not in ("ready\n", ""):
            pass
        try:
            r, _, _ = reported(tool, ["-p", str(p.pid)])
        except subprocess.TimeoutExpired:
            r = "it never came"
        check("a process that runs already", r, ("end", {"how": "stopped"}), ("process", p.pid), ("explanation.cause", "none"), ("threads.0.frames", lambda x: any(f.get("function") == "main" for f in x)))
        time.sleep(0.1)
        if p.poll() is not None:
            wrong.append("the process that npkdebug wrote a report about is gone")
        p.kill()
    return wrong


def holes(lines, stem):
    """An answer as it goes into the file: what's another one on another machine becomes a hole."""
    out = []
    for x in lines:
        x = re.sub(r"0x7ff[0-9a-f]{9}\b", "{far}", x)
        x = re.sub(r"0x555[0-9a-f]{9}\b", "{addr}", x)
        x = re.sub(r"\bprocess \d+", "process {n}", x)
        out.append(x)
    return out


def main():
    # The answers say how large a full stack is, and not every machine gives a program the same
    resource.setrlimit(resource.RLIMIT_STACK, (8 << 20, resource.getrlimit(resource.RLIMIT_STACK)[1]))
    ask = argparse.ArgumentParser()
    ask.add_argument("--tool", default="build/npkdebug")
    ask.add_argument("--record", action="store_true")
    ask.add_argument("words", nargs="*")
    a = ask.parse_args()
    tool = [str((ROOT / a.tool).resolve()) if "/" in a.tool else a.tool]
    programs = read_programs(a.words)
    assert programs or "report" in a.words, "no program has such a name"
    assert len({p.name.rsplit(".", 1)[0] for p in programs}) == len(programs), "two programs have the same name"
    left_out = [p.name for p in programs if p.lacks()]
    programs = [p for p in programs if not p.lacks()]
    bad = 0

    def one(p):
        try:
            return tried(tool, p)
        except subprocess.CalledProcessError as e:
            return [("when it's compiled", [e.stderr])]
        except subprocess.TimeoutExpired:
            return [("in time", [f"(no end after {LIMIT} seconds)"])]

    with concurrent.futures.ThreadPoolExecutor(max(4, (os.cpu_count() or 4) // 2)) as pool:
        others = pool.submit(more_reports, tool) if not a.record and (not a.words or "report" in a.words) else None
        for p, ways in zip(programs, pool.map(one, programs)):
            if a.record:
                text = p.file.read_text()
                live = holes(ways[0][1], p.name)
                # Somebody may have put more holes into it
                live = p.answer if p.answer and harness.fits(p.answer, ways[0][1]) else live
                body = "".join(f"> {x}\n" for x in p.before) + "\n".join(live) + "\n"
                other = [w for how, w in ways if "from a core" in how]
                if other and not harness.fits(live, other[0]):
                    body += "core:\n" + "\n".join(p.core if p.has_core and harness.fits(p.core, other[0]) else holes(other[0], p.name)) + "\n"
                head = text.index(f"== {p.name}")
                cut = text.index("\n--\n", head) + 4
                end = text.find("\n== ", cut - 1)
                text = text[:cut] + body + (text[end + 1:] if end >= 0 else "")
                p.file.write_text(text)
                continue
            if not p.answer:
                print(f"{p.name}: nobody has written down the answer yet")
                bad += 1
                continue
            for how, said in ways:
                want = p.core if p.has_core and "core" in how else p.answer
                if not harness.fits(want, said):
                    bad += 1
                    print(f"{p.file.name}: {p.name}, {how}\n    it should say:")
                    print("".join(f"      {x}\n" for x in want) + "    it says:")
                    print("".join(f"      {x}\n" for x in said))
        for x in others.result() if others else []:
            bad += 1
            print(x)
    if a.record:
        print(f"explain: the answers of {len(programs)} programs are written down")
        return 0
    if left_out:
        print(f"without Clang's sanitizers these can't be tried: {' '.join(left_out)}")
    print(f"explain: {len(programs)} programs, each from where it stands and from a core file: " + ("each has its cause named" if not bad else f"{bad} answers are others"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
