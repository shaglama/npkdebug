#!/usr/bin/env python3
"""AT-20: what the program runs for npkdebug does what it would have done without (plan doc 04 §2).

    tests/made.py [--tool TOOL] [--seed N] [--count N] [PART...]

`moved`   each form of instruction does the same in made code as in place, for 100 random states of the registers and the memory, or is
          refused. The bytes are those of tests/insns.py. What's compared: all registers, wide ones too, the flags, the memory, where it
          goes on, and the signals with their addresses.
`conditions`  5,000 random conditions in functions of GCC and Clang stop at the same passes, with the same errors, whether the program works
          them out or npkdebug does, and gdb says the same of each tenth program.
`threads` no pass is lost or counted twice with 16 threads, signals all the time and a child.
`left`    a program that was let go has the code, the memory and the files that it had before.
`speed`   a false condition takes less than a microsecond.
"""
import argparse
import collections
import concurrent.futures
import os
import pathlib
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests/cases")]
import insns  # noqa: E402

LLVM = os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin")
QUIET = ["-q", "-nx", "-batch", "-ex", "set debug-file-directory /nonexistent", "-ex", "set width 0", "-ex", "set height 0", "-ex", "set confirm off"]
HERE = ROOT / "tests/made"

# --- moved ---------------------------------------------------------------------------------------------------------------------------------

ARENA, CELL, LOCAL_PAD = 0x10000000, 64, 44
CELLS = 0x500000
PART = 100
# These give another answer each time or on each processor, say where the code is, or change what a program stands on. A far jump to
# wherever random memory says may run on in 32 bits
LEFT_OUT = re.compile(
    r"^(rdtscp?|rdrand\w*|rdseed\w*|rdpid|rdpmc|rdpru|cpuid|xgetbv|xsetbv|f?xsave\w*|xrstors?\w*|fn?save|fn?stenv|popf\w*|iret\w*|sys\w+|int\w*|icebp|ud1\w*|"
    r"(rd|wr)[fg]sbase\w*|swapgs|xbegin|xabort|xend|xtest|u?monitor\w*|u?mwait\w*|tpause|clzero|encl\w*|encls|enclv|vm(call|launch|resume|xoff|xon|func|ptr\w+|clear\w*|read\w*|write\w*|load|save|run|mcall|gexit)|senduipi|uiret|clui|stui|testui|"
    r"incssp\w*|rdssp\w*|saveprevssp|rstorssp|\w*clrssbsy|setssbsy|wru?ss\w*|ptwrite\w*|pconfig|hreset|tile\w*|t\w*cfg|tdp\w+|s[gil]dt\w*|str\w?|smsw\w*|lsl\w*|"
    r"l(jmp|call|ret)\w*|l[defgs]s\w*|loadiwkey|aes\w*kl|rex64|data16|addr32|cs|ds|es|fs|gs|ss|lock|wait|rep\w*|xacquire|xrelease)$")
NEW_SEGMENT = re.compile(r"^(mov\w*\s.*,\s*|pop\w*\s+)%([defgs]s|cs)$")
JUMPS = re.compile(r"^(j\w+|call\w*|loop\w*)\s+0x")


class Near(random.Random):
    """Distances are short and some addresses are good ones, so that something happens."""
    def randbytes(self, n):
        if n == 4 and self.random() < 0.8:
            return struct.pack("<i", self.randrange(-600, 600))
        if n == 8 and self.random() < 0.5:
            return struct.pack("<Q", ARENA + 1024 + self.randrange(2048))
        return super().randbytes(n)


def texts(samples, folder):
    """What llvm-objdump says of each, and how long each is."""
    file = insns.program(samples, folder)
    out = subprocess.run([f"{LLVM}/llvm-objdump", "-d", "--print-imm-hex", "-M", "att", file], capture_output=True, text=True, check=True).stdout
    found = {}
    for line in out.splitlines():
        m = re.match(r"\s*([0-9a-f]+): ([0-9a-f]{2}(?: [0-9a-f]{2})*)\s+(.*)", line)
        if m:
            at = int(m[1], 16) - ARENA
            if at % insns.WIDTH == 0:
                found[at // insns.WIDTH] = (len(m[2].split()), " ".join(m[3].split()))
    return [found.get(i, (0, "<unknown>")) for i in range(len(samples))]


# Instructions that leave the flags alone, with one byte up to four
FILLERS = [b"\x90", b"\x66\x90", b"\x4d\x89\xdb", b"\x4d\x8d\x52\x01", b"\x41\x91", b"\x0f\x1f\x00", b"\x4d\x0f\xc8"]
CONDITIONS = ["$rax == 0x1234567812345678", "$rcx + $rdx == 0x1234567812345678", "$rsp == 1", "$r11 - $r10 == 0x3141592653589793 && $rsi", "*(long *) 0x10000400 == 0x1234567812345677"]


def cell(i, code, text, rnd):
    """The bytes of a cell: maybe something in front, the instruction, maybe something behind, and a jump to the end."""
    front = rnd.choice(FILLERS) if rnd.random() < 0.5 else b""
    at = CELLS + i * CELL + len(front)
    after = at + len(code)
    if JUMPS.match(text):
        if b"\x66" in code[:2] or b"\x67" in code[:2]:
            return None
        # A long jump leads to one of the pads, and a short one within the cell
        if len(code) >= 5:
            code = code[:-4] + b"PAD%c" % rnd.randrange(16)
        else:
            code = code[:-1] + bytes([LOCAL_PAD - len(front) - len(code)])
    m = re.search(r"(-?0x[0-9a-f]+)\(%[re]ip\)", text)
    if m:
        k = code.find(struct.pack("<i", int(m[1], 16)), 1)
        if k < 0:
            return None
        code = code[:k] + struct.pack("<i", ARENA + 1024 + rnd.randrange(2048) - after) + code[k + 4 :]
    behind = rnd.choice(FILLERS) if rnd.random() < 0.3 else b""
    return front, code, behind


def cells_file(cells, file):
    lines = ['        .section .cells, "ax", @progbits', "        .balign 4096"]
    for i, (front, code, behind) in enumerate(cells):
        lines += [f"        .type cell_{i}, @function", f"cell_{i}:", "        .cfi_startproc"]
        for part in (front, code, behind):
            if part[-4:-1] == b"PAD":
                lines.append("        .byte " + ", ".join(map(str, part[:-4])) if len(part) > 4 else "")
                lines.append(f"        .long pads + {part[-1] * 16} - . - 4")
            elif part:
                lines.append("        .byte " + ", ".join(map(str, part)))
        lines += ["        jmp back", f"        .org cell_{i} + {LOCAL_PAD}, 0x90", "        jmp pads + 16", f"        .org cell_{i} + {CELL}, 0x90", "        .cfi_endproc", f"        .size cell_{i}, {CELL}"]
    lines += ["        .section .rodata", "        .balign 8", "        .globl cell_table, cell_count", "cell_table:"]
    lines += [f"        .quad cell_{i}" for i in range(len(cells))] + [f"cell_count: .quad {len(cells)}", '        .section .note.GNU-stack, "", @progbits']
    file.write_text("\n".join(lines) + "\n")


def build_cells(cells, folder, above):
    cells_file(cells, folder / "cells.S")
    subprocess.run(["gcc", "-O1", "-g", *(["-fPIE", "-pie", "-Wl,-z,notext"] if above else ["-no-pie"]), f"-Wl,--section-start=.cells={CELLS:#x}", "-Wl,-z,now", "-o", folder / "cells", HERE / "cells.c", HERE / "around.S", folder / "cells.S"], check=True)


def moved_part(job):
    tool, cells, rounds, seed, folder, above = job
    folder.mkdir()
    build_cells([c for _, _, c in cells], folder, above)
    program = folder / "cells"
    for _ in range(2):
        plain = subprocess.run(["setarch", "-R", program, str(rounds), str(seed), folder / "ways"], capture_output=True, text=True, timeout=300)
        if plain.returncode:
            return [f"the cells alone end with {plain.returncode}"], collections.Counter(), 0
    rnd = random.Random(seed)
    script = ["set breakpoint condition-evaluation target", "handle SIGSEGV SIGBUS SIGFPE SIGILL nostop noprint pass"]
    script += [f"break *cell_{i} if {rnd.choice(CONDITIONS)}" for i in range(len(cells))]
    script += ["break finished", f"run {rounds} {seed} {folder}/ways > {folder}/out", "info conditions", "continue"]
    (folder / "script").write_text("\n".join(script) + "\n")
    said = subprocess.run([tool, *QUIET, "-x", folder / "script", program], capture_output=True, text=True, timeout=600)
    theirs, ours = plain.stdout.splitlines(), (folder / "out").read_text().splitlines() if (folder / "out").exists() else []
    bad = []
    if "Breakpoint" not in said.stdout or "finished ()" not in said.stdout:
        bad.append("it doesn't come to the end: " + (said.stdout + said.stderr)[-300:])
    why, made = collections.Counter(), 0
    how = dict(re.findall(r"^Breakpoint (\d+): (.*)$", said.stdout, re.M))
    if ours[-1:] != theirs[-1:]:
        bad.append(f"{folder.name}: the last line is {ours[-1:]}, not {theirs[-1:]}")
    for i, (line, text, _) in enumerate(cells):
        words = how.get(str(i + 1), "nothing is said of it")
        if "the program works it out itself" in words:
            made += 1
        else:
            why[re.sub(r"^npkdebug works it out, because |\.$", "", words)] += 1
        if i >= len(ours) or ours[i] != theirs[i]:
            bad.append(f"{folder.name}: cell {i}, {text} ({words})" + ("" if i < len(ours) else ": nothing"))
    if not bad and not KEEP:
        shutil.rmtree(folder)
    return bad, why, made


def moved(tool, seed, count, folder):
    rnd = Near(seed)
    rows = [(line, insns.sample(line, c, rnd)) for line, c in insns.table()]
    rows = [(line, s) for line, s in rows if s is not None and len(s) <= insns.WIDTH]
    if count:
        rows = rnd.sample(rows, min(count, len(rows)))
    (folder / "texts").mkdir()
    cells, out = [], 0
    for (line, code), (size, text) in zip(rows, texts([s for _, s in rows], folder / "texts")):
        name = text.split(" ")[0]
        if size != len(code) or "unknown" in text or LEFT_OUT.match(name) or NEW_SEGMENT.match(text):
            out += 1
            continue
        c = cell(len(cells) % PART, code, text, rnd)
        if c is None:
            out += 1
            continue
        cells.append((line, text, c))
    jobs = [(tool, cells[i : i + PART], 100, seed + i, folder / f"p{i // PART}", False) for i in range(0, len(cells), PART)]
    # Calls and jumps once more where an address doesn't fit into 32 bits: made code needs two instructions to leave one behind there
    far = [x for x in cells if re.match(r"(call|jmp)", x[1]) and "ip)" not in x[1]]
    jobs += [(tool, far[i : i + PART], 100, seed + i, folder / f"far{i // PART}", True) for i in range(0, len(far), PART)]
    bad, why, made = [], collections.Counter(), 0
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for b, w, m in pool.map(moved_part, jobs):
            bad += b
            why += w
            made += m
    for words, n in why.most_common():
        print(f"  {n:5} not made: {words}")
    print(f"moved: {len(cells)} instructions, and {len(far)} calls and jumps once more further up, {made} of them in made code, {out} left out, {len(bad)} do something else there")
    return bad

# --- conditions ------------------------------------------------------------------------------------------------------------------------------

LOOPS = 50
ROUNDS = 16
WAYS = [["gcc", "-O0"], ["gcc", "-O1"], ["gcc", "-O2"], [f"{LLVM}/clang", "-O0"], ["gcc", "-O0", "-fno-pie", "-no-pie", "-fomit-frame-pointer"], [f"{LLVM}/clang", "-O1"]]
NUMBERS = ["n", "n", "n", "wide", "small", "sum", "k", "total", "far_away", "hidden_", "table[2]", "numbers[0]", "numbers[n & 3]", "table[k & 7]", "*numbers", "it->value", "it->value", "it->half", "it->byte",
           "it->sign", "it->good", "it->three", "it->five", "it->wide", "it->kind", "it->in.x", "it->in.y[1]", "it->in.y[k & 1]", "it->both.whole", "it->both.parts[2]", "it->name[5]", "(*it).name[n & 7]",
           "items[3].value", "items[n & 7].half", "(it + 0)->byte", "sizeof(struct item)", "sizeof it->name", "MANY", "LESS", "$eax", "$rcx", "$dl", "$rsp", "$own"]
RISKY = ["it->next->value", "it->next->next->wide", "*it->to", "*nowhere", "n / (n & 3)", "wide % it->value", "numbers[far_away]", "it->ratio", "part", "it->next->name[1]"]
POINTERS = ["it", "it->next", "&items[n & 7]", "items + 2", "numbers", "&table[3]", "table + k % 8", "it->to", "nowhere", "&it->value", "it->name", "(char *) it", "(long *) numbers", "&n", "f0", "main"]
LITERALS = ["0", "1", "2", "3", "5", "7", "-1", "-3", "10", "100", "255", "256", "0x7f", "0xff", "0x80000000", "4294967296", "0x8000000000000000", "1u", "3l", "7ul", "'a'", "'m'", "'\\n'", "65535"]
TYPES = ["int", "unsigned", "char", "unsigned char", "signed char", "short", "unsigned short", "long", "unsigned long", "_Bool", "enum kind", "long long"]
COMPARE = ["==", "!=", "<", ">", "<=", ">="]


class Conditions:
    """Functions with the same names in them, and conditions about these."""
    def __init__(self, seed):
        self.r, self.pointers = random.Random(seed), [*POINTERS]

    def source(self):
        r, out, where = self.r, [], []
        for i in range(LOOPS):
            lines = [f"__attribute__((noinline)) int f{i}(struct item *it, int n, long wide, unsigned char small, const int *numbers)", "{", f"    int sum = n {r.choice('+-^&')} small, k = {r.randint(0, 40)};"]
            for _ in range(r.randint(2, 6)):
                v, w = r.choice(["sum", "k"]), r.choice(["n", "small", "k", "sum", "it->value", "numbers[1]", "(int) wide", "it->byte", "table[k & 7]"])
                lines.append("    " + r.choice([f"{v} += {w};", f"{v} ^= {w} * 3;", f"if ({w} > {r.randint(0, 20)}) {v}++;", f"{v} = {v} > {w} ? {w} : {v} + 1;", f"sink = {w};", f"for (int j = 0; j < 2; j++) {v} -= {w} >> j;",
                                                f"{v} = (int)(wide >> (k & 31));", f"if (it->next) {v} += it->next->value;", f"*(volatile int *) &total = {v};"]))
            lines += ["    sink = sum;", "    return sum + k;", "}"]
            out += lines
            where.append((i, len(lines)))
        text = (HERE / "loops.c.in").read_text()
        front = text[: text.index("FUNCTIONS\n")].count("\n") + 1
        places, at = [], front
        for i, n in where:
            places.append(f"loops.c:{at + r.randint(2, n - 2)}" if r.random() < 0.7 else f"f{i}")
            at += n
        return text.replace("FUNCTIONS\n", "\n".join(out) + "\n").replace("NAMES", ", ".join(f"f{i}" for i in range(LOOPS))), places

    def pointer(self):
        r = self.r
        p = r.choice(self.pointers)
        return r.choice([p, p, p, f"({p} + {r.randint(0, 3)})" if p not in ("f0", "main") else p])

    def number(self, depth):
        r = self.r
        way = r.random()
        if depth <= 0 or way < 0.25:
            return r.choice(RISKY) if r.random() < 0.06 else r.choice(LITERALS) if r.random() < 0.35 else r.choice(NUMBERS)
        a = self.number(depth - 1)
        if way < 0.35:
            return r.choice("-~!+") + r.choice([f"({a})", f" {a}"])
        if way < 0.47:
            return f"({r.choice(TYPES)}) ({a})"
        if way < 0.52:
            return f"({self.pointer()} {r.choice(COMPARE + ['=='] * 3)} {self.pointer()})"
        b = self.number(depth - 1)
        if way < 0.58:
            return f"({a} {r.choice(['<<', '>>'])} ({b} & {r.choice([7, 31])}))"
        if way < 0.66:
            return f"({a} {r.choice('/%')} {r.choice([b, str(r.randint(1, 9)), str(-r.randint(1, 9))])})"
        if way < 0.8:
            return f"({a} {r.choice(COMPARE)} {b})"
        if way < 0.86:
            return f"({a} {r.choice(['&&', '||'])} {b})"
        return f"({a} {r.choice('+-*&|^')} {b})"

    def condition(self):
        r = self.r
        way, depth = r.random(), r.choice([0, 1, 1, 2, 2, 3])
        if way < 0.6:
            return f"{self.number(depth)} {r.choice(COMPARE)} {self.number(r.choice([0, 0, 1]))}"
        if way < 0.75:
            return f"{self.number(1)} {r.choice(COMPARE)} {self.number(0)} {r.choice(['&&', '||'])} {self.number(1)} {r.choice(COMPARE)} {self.number(0)}"
        if way < 0.82:
            return f"{self.pointer()} {r.choice(['==', '!=', '<'])} {self.pointer()}"
        return self.number(depth)


def stops(tool, way, places, conditions, program, rounds):
    """Each pass where a breakpoint stops, and what's said of the conditions."""
    script = ["set $own = 5", *([f"set breakpoint condition-evaluation {way}"] if way else [])]
    for i, (place, c) in enumerate(zip(places, conditions)):
        script += [f"break {place} if {c}", "commands", "silent", f'printf "at {i} %d %d\\n", $_hit_bpnum, turn', "continue", "end"]
    script += ["break finished", f"run {rounds}", "echo @@\\n", "info breakpoints", "echo @@\\n"] + (["info conditions"] if way == "target" else [])
    file = program.parent / f"script.{way}.{pathlib.Path(tool).name}"
    file.write_text("\n".join(script) + "\n")
    said = subprocess.run([tool, *QUIET, "-ex", "set disable-randomization on", "-x", file, program], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
    return said.stdout


def conditions_job(job):
    tool, seed, folder, asks_gdb = job
    folder.mkdir()
    make = Conditions(seed)
    text, places = make.source()
    (folder / "loops.c").write_text(text)
    way = make.r.choice(WAYS)
    subprocess.run([*way, "-g", "-w", "-march=x86-64", "-Wl,-z,now", "loops.c", "-o", "loops"], cwd=folder, check=True)
    if way[1] != "-O0":
        make.pointers.remove("&n")
    conditions = [make.condition() for _ in range(LOOPS)]
    return folder.name, way, places, conditions, {w: stops(t, w, places, conditions, folder / "loops", ROUNDS) for t, w in [(tool, "host"), (tool, "target"), *([("gdb", "")] if asks_gdb else [])]}


def plain(said):
    """What has to be the same: each stop, each error, and how often each was hit."""
    said = re.sub(r"(?m)^(\[Thread debugging|Using host libthread_db|Breakpoint \d+ at |\[Inferior).*\n", "", said.split("\n@@\n")[0] + said.split("@@\n")[1] if said.count("@@\n") > 1 else said)
    return re.sub(r" \((host|target) evals\)", "", said).splitlines()


def without_gone(ours, theirs):
    """Both without the stops where gdb says that something was optimized out, and npkdebug doesn't: gdb asks the side of && and || too
    that doesn't count (case:what_does_not_count_is_not_asked), and so it counts more hits."""
    gone, left, rest, i = "value has been optimized out", [], [], 0
    ours, theirs = ([x for x in lines if "already hit" not in x] for lines in (ours, theirs))
    while theirs:
        if theirs[1:2] == [gone] and ours[i : i + 3] != theirs[:3]:
            # Here it may stop all the same, for the condition holds, or for another error
            here = ours[i : i + 3]
            i += 1 if here[:1] == theirs[2:3] else 3 if here[:1] == theirs[:1] and here[2:] == theirs[2:3] else 0
            theirs = theirs[3:]
            continue
        left += ours[i : i + 1]
        rest += theirs[:1]
        theirs, i = theirs[1:], i + 1
    return left + ours[i:], rest


def conditions(tool, seed, count, folder):
    jobs = [(tool, seed * 1000 + i, folder / f"c{i}", i % 10 == 0) for i in range((count or 5000) // LOOPS)]
    bad, why, made, passes, asked = [], collections.Counter(), 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for name, way, places, conditions, out in pool.map(conditions_job, jobs):
            host = plain(out["host"])
            passes += sum(line.startswith("at ") for line in host)
            how = re.findall(r"(?m)^Breakpoint (\d+): (.*)$", out["target"].split("@@\n")[-1])
            for n, words in how:
                if "the program works it out itself" in words:
                    made += 1
                else:
                    why[re.sub(r"^npkdebug works it out, because |\.$", "", words)] += 1
            if "@@" not in out["host"]:
                bad.append(f"{name}: it doesn't come to the end: {out['host'][-300:]}")
            for other in ("target", ""):
                if other not in out:
                    continue
                asked += other == ""
                theirs, ours = plain(out[other]), host
                if not other and "value has been optimized out" in theirs:
                    ours, theirs = without_gone(ours, theirs)
                if theirs != ours:
                    k = next((k for k, (a, b) in enumerate(zip(ours, theirs)) if a != b), min(len(ours), len(theirs)))
                    words = " | ".join(ours[max(0, k - 1) : k + 2]), " | ".join(theirs[max(0, k - 1) : k + 2])
                    numbers = sorted({int(m) for w in words for m in re.findall(r"at (\d+) ", w)})
                    bad.append(f"{name} ({' '.join(way[:2])}), {'made code' if other else 'gdb'}:\n    {words[1]}\n    and not\n    {words[0]}" + "".join(f"\n    {n}: {places[n]} if {conditions[n]}" for n in numbers))
            if not bad and not KEEP:
                shutil.rmtree(folder / name)
    for words, n in why.most_common():
        print(f"  {n:5} not made: {words}")
    print(f"conditions: {len(jobs) * LOOPS}, {made} of them in made code, {passes} stops, {asked * LOOPS} asked of gdb too, {len(bad)} differ")
    return bad


# --- threads, signals and children --------------------------------------------------------------------------------------------------------------

ITSELF = r"^Breakpoint 1: the program works it out itself\."
# What's asked, which of the program's words are given, and what has to be said, in this order
RUNS = [
    ("one pass of 800,000", "t", ["break work if i == 49999 && who == 1", "run", "info breakpoints", "continue"],
     ["hit Breakpoint 1, work", "already hit 1 time$", "^sum 20005866656 hits 400000 alarms none"]),
    ("the same among signals", "st", ["break work if i == 49999 && who == 1", "run", "info breakpoints", "continue"],
     ["hit Breakpoint 1, work", "already hit 1 time$", "^sum 20005866656 hits 400000 alarms some"]),
    ("every pass is counted", "st", ["break work", "ignore 1 10000000", "run", "info breakpoints"],
     ["^sum 20005866656 hits 400000 alarms some", "already hit 800000 times"]),
    ("those of one thread are counted", "t", ["break work if who == 2", "ignore 1 10000000", "run", "info breakpoints"],
     ["^sum 20005866656 hits 400000 alarms none", "already hit 50000 times", "ignore next 9950000 hits"]),
    ("a number of passes are ignored", "t", ["break work if who == 3", "ignore 1 777", "run", "print i", "print who", "info breakpoints", "continue 100", "print i", "delete", "continue"],
     ["hit Breakpoint 1, work", "= 777$", "= 3$", "already hit 778 times", "hit Breakpoint 1, work", "= 877$", "^sum 20005866656 hits 400000"]),
    ("a child", "stf", ["break work if i != 1 || who != 16 || rounds == 7", "ignore 1 10000000", "run", "info breakpoints"],
     ["^the child is clean, and has 1250041666", "^sum 20005866656 hits 400500 alarms some", "already hit 800999 times"]),
    ("a child that's followed", "tf", ["set follow-fork-mode child", "break work if who == 1 && i == 49998 && $_inferior == 2", "run", "info breakpoints", "continue"],
     ["hit Breakpoint 1, work|^Thread 2.1|Breakpoint 1, work", "already hit 1 time$", "and has 1250041666"]),
    ("one thread's breakpoint", "st", ["break main", "run", "break rang if alarms < 0", "tbreak runs", "continue", "print $th = $_thread", "print $w = (long) p", "break work thread 2 if i == 40000", "continue", "print who", "print i", "info breakpoints", "continue"],
     ["hit Breakpoint 4, work", "= 40000$", "already hit 1 time$", "^sum 20005866656 hits 400000 alarms some"]),
    ("two places right behind each other", "t", ["tbreak main", "run", "break *work if who == 5 && i == 123", "x/3i work", "break *$_ if who == 6 && i == 456", "break work if who == 7 && i == 789", "continue", "continue", "continue", "info conditions", "continue"],
     ["hit Breakpoint [234], ", "hit Breakpoint [234], ", "hit Breakpoint [234], ", "^Breakpoint 3: the program works it out itself", "^sum 20005866656 hits 400000"]),
    ("one where the other's jump would be", "t 1000", ["tbreak main", "run", "break *work if who == 5 && i == 123", "x/2i work", "break *$_ if who == 6 && i == 456", "continue", "continue", "info conditions", "continue"],
     ["hit Breakpoint [23], ", "hit Breakpoint [23], ", "^Breakpoint 2: npkdebug works it out, because there's another breakpoint where the jump would be", "^Breakpoint 3: the program works it out itself", "^sum 8117328 hits 8000"]),
    ("a null pointer in the condition", "", ["break work if n->next->value == 77", "run", "print i", "info breakpoints", "delete", "continue"],
     ["Error in testing condition for breakpoint 1:", "Cannot access memory at address 0x0", "Breakpoint 1, work", "= 2$", "already hit 1 time", "^sum 1249991666"]),
]


def run_job(job):
    tool, program, turn, (name, words, commands, wants) = job
    script = ["set print thread-events off", "handle SIGALRM nostop noprint pass", "set breakpoint condition-evaluation target", f"set args {words or 0}"]
    said = subprocess.run([tool, *QUIET, *[x for c in script + commands + ["info conditions"] for x in ("-ex", c)], program], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=300)
    text, at, missing = said.stdout, 0, []
    for w in wants:
        m = re.compile(w, re.M).search(text, at)
        if m is None:
            missing.append(w)
        else:
            at = m.end()
    return [f"{name} (time {turn + 1}): nothing says {missing[0]!r}:\n" + "\n".join("    " + line for line in text.splitlines()[-30:])] if missing else []


def counts(folder):
    program = folder / "counts"
    subprocess.run(["gcc", "-g", "-O1", "-Wl,-z,now", HERE / "counts.c", "-o", program], check=True)
    return program


def threads(tool, seed, count, folder):
    program = counts(folder)
    jobs = [(tool, program, turn, r) for turn in range(5) for r in RUNS]
    with concurrent.futures.ThreadPoolExecutor(max(2, WORKERS // 2)) as pool:
        bad = [b for some in pool.map(run_job, jobs) for b in some]
    print(f"threads: {len(RUNS)} talks with 16 threads, signals and children, {len(jobs)} times in all, {len(bad)} go wrong")
    return bad


# --- what's left ------------------------------------------------------------------------------------------------------------------------------------

def state_of(process):
    """All that a debugger could leave in a program: its mappings, its code, its files and how signals are treated."""
    maps = pathlib.Path(f"/proc/{process}/maps").read_text().splitlines()
    code = []
    with open(f"/proc/{process}/mem", "rb") as memory:
        for line in maps:
            m = re.match(r"([0-9a-f]+)-([0-9a-f]+) (\S+) .*", line)
            if "x" in m[3] and "vsyscall" not in line:
                memory.seek(int(m[1], 16))
                code.append((line, memory.read(int(m[2], 16) - int(m[1], 16))))
    status = [x for x in pathlib.Path(f"/proc/{process}/status").read_text().splitlines() if re.match(r"Sig(Blk|Ign|Cgt)|Threads|TracerPid", x)]
    return dict(maps=[re.sub(r"\s+", " ", x) for x in maps], code=code, files=sorted(os.listdir(f"/proc/{process}/fd")), status=status)


def left(tool, seed, count, folder):
    program, bad = counts(folder), []
    ends = {"detach": ["detach"], "the end of the debugger": [], "delete first": ["delete", "detach"], "detach amid a stop": ["condition 1 i == 100", "continue", "detach"],
            "a recording begins": ["record", "stepi 20", "record stop", "detach"]}
    for name, last in ends.items():
        target = subprocess.Popen([program, "sw", "20000"], stdout=subprocess.PIPE, text=True)
        target.stdout.readline()
        before = state_of(target.pid)
        while "SigBlk:\t0000000000000000" not in before["status"]:
            before = state_of(target.pid)
        ask = ["handle SIGALRM nostop noprint pass", "set breakpoint condition-evaluation target", f"attach {target.pid}", "break work if i == 19999 && ++$passes == 3", "condition 1 i == 19999", "ignore 1 3", "continue", "info conditions", "info breakpoints", *last]
        said = subprocess.run([tool, *QUIET, *[x for c in ask for x in ("-ex", c)], program], capture_output=True, text=True, timeout=120)
        text = said.stdout + said.stderr
        if "the program works it out itself" not in text or "already hit 4 times" not in text:
            bad.append(f"{name}: it didn't come to made code:\n{text[-1500:]}")
        if "shares memory" in text:
            bad.append(f"{name}: what made code has in the program is in the way of a recording")
        # A signal is blocked while its handler runs, and that may be right now
        for _ in range(50):
            after = state_of(target.pid)
            if after["status"] == before["status"]:
                break
            time.sleep(0.01)
        for what in before:
            if before[what] != after[what]:
                bad.append(f"{name}: the {what} aren't what they were" + (": " + " | ".join(sorted(set(before[what]) ^ set(after[what]))) if what != "code" else ""))
        target.terminate()
        end = target.communicate(timeout=60)[0]
        if "alarms some, and it's clean" not in end or target.returncode != 0:
            bad.append(f"{name}: at the end the program says {end!r}, and its code is {target.returncode}")
    print(f"left: {len(ends)} ways to let a program go, {len(bad)} leave something")
    return bad


# --- speed --------------------------------------------------------------------------------------------------------------------------------------------

def speed(tool, seed, count, folder):
    """A false condition takes less than a microsecond (doc 05 §7). Nobody has asked for it here: it has to come by itself."""
    program, best = counts(folder), {}
    rounds = 5000000
    for _ in range(3):
        for name, c in [("alone", []), ("condition", ["break work if who == 7 && i > 3"]), ("count", ["break work", "ignore 1 2000000000"])]:
            began = time.monotonic()
            said = subprocess.run([tool, *QUIET, *[x for w in c for x in ("-ex", w)], "-ex", f"run '' {rounds}", program], capture_output=True, text=True, timeout=120)
            best[name] = min(best.get(name, 1e9), time.monotonic() - began)
            if "sum 12499999166666 hits 2500000" not in said.stdout:
                return [f"speed: it doesn't say its sum:\n{said.stdout[-600:]}"]
    took = {n: (best[n] - best["alone"]) / rounds * 1e9 for n in ("condition", "count")}
    print(f"speed: a false condition takes {took['condition']:.0f} ns, and counting {took['count']:.0f} ns")
    return [f"speed: {n} takes {t:.0f} ns, and that's too long" for n, t in took.items() if t > 1000]


WORKERS = min(8, os.cpu_count() or 1)
KEEP = False
PARTS = {"moved": moved, "conditions": conditions, "threads": threads, "left": left, "speed": speed}


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    ask.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    ask.add_argument("--seed", type=int, default=1)
    ask.add_argument("--count", type=int, default=0)
    ask.add_argument("--keep", help="a folder for what's made")
    ask.add_argument("parts", nargs="*")
    want = ask.parse_args()
    global KEEP
    KEEP = bool(want.keep)
    bad = []
    with tempfile.TemporaryDirectory(prefix="npkdebug-made-") as made:
        folder = pathlib.Path(want.keep or made)
        for name in want.parts or PARTS:
            (folder / name).mkdir(parents=True)
            bad += PARTS[name](os.path.abspath(want.tool), want.seed, want.count, folder / name)
    for line in bad[:40]:
        print("  " + line)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
