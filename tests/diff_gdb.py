#!/usr/bin/env python3
"""Random talks about random programs, had with gdb and with npkdebug (AT-15, plan doc 05 §4).

    tests/diff_gdb.py [--tool PROGRAM] [--count N] [--from SEED] [--show SEED]

A program is made at random: functions that call each other, loops, structures, arrays, pointers. Then 5 to 40 commands that fit it:
breakpoints with conditions, steps, frames, expressions, changes of values, watched values. Both debuggers have to say the same. A
number makes a talk, so the same number makes the same one again. Of a talk that differs, only what's needed to see it is shown.
With --count 0 only those are had that have found something before.
"""
import argparse
import concurrent.futures
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent / "cases")]
import harness  # noqa: E402
import run  # noqa: E402
import talks as talks_  # noqa: E402

ENV = dict(os.environ, TERM="xterm-256color", LC_ALL="C.UTF-8")
TALKS_EACH = 8          # so many talks about one program
SCALARS = ["int", "unsigned", "long", "unsigned long", "short", "char", "unsigned char", "signed char", "long long", "float", "double", "_Bool"]
WHOLE = ["int", "unsigned", "long", "short", "char", "unsigned char"]
# Talks that have found something once. They're had each time, in front of the others
FOUND = [3830, 5107, 6099, 6335, 10504, 11634, 12204, 20180, 20639, 20953, 21109, 21287, 21577, 21740, 21912, 22722, 22898, 23564, 23711, 24251, 24755, 24988, 24989, 25112, 26031, 26625, 27457, 27748,
         28729, 28732, 28784, 28844, 31497, 33599, 33765]
WAYS = [("gcc", "-O0"), ("gcc", "-O0"), ("gcc", "-O0"), ("gcc", "-Og"), ("gcc", "-O1"), ("gcc", "-O2"), ("/usr/lib/llvm-20/bin/clang", "-O0")]


class Program:
    """A program in C, with what's needed to ask about it."""

    def __init__(self, seed):
        self.r = random.Random(seed)
        self.lines, self.structs, self.globals, self.functions = [], [], [], []
        self.compiler = self.r.choice(WAYS)
        self.make()

    # --- types and values ---------------------------------------------------------------------------------------------------

    def value(self, kind):
        r = self.r
        if kind in ("float", "double"):
            return r.choice(["0.5", "-1.25", "3.0", "100.125", "1e10", "0.0"])
        if kind == "_Bool":
            return r.choice("01")
        if kind == "char":
            return r.choice(["'a'", "'z'", "'0'", "10", "0", "'\\\\'"])
        if "unsigned" in kind:
            return str(r.choice([0, 1, 7, 200, 255]))
        return str(r.choice([0, 1, -1, 5, 42, -17, 100]))

    def structure(self, n):
        r, fields = self.r, []
        for i in range(r.randint(1, 5)):
            name = f"{r.choice('abcdefgh')}{i}"
            way = r.random()
            if way < 0.55:
                fields.append((name, r.choice(SCALARS), "scalar", 0))
            elif way < 0.7:
                fields.append((name, r.choice(WHOLE), "array", r.randint(1, 5)))
            elif way < 0.8:
                fields.append((name, "char", "array", r.randint(2, 12)))
            elif way < 0.88 and self.structs:
                fields.append((name, r.choice(self.structs)[0], "inner", 0))
            elif way < 0.95:
                fields.append((name, "unsigned", "bits", r.randint(1, 12)))
            else:
                fields.append((name, f"struct s{n}", "pointer", 0))
        kind = "union" if r.random() < 0.12 and not any(f[2] in ("inner", "pointer") for f in fields) else "struct"
        self.structs.append((f"{kind} s{n}", fields))
        self.add(f"{kind} s{n} {{")
        for name, t, how, size in fields:
            self.add(f"    {t.replace(f'struct s{n}', f'{kind} s{n}')} {'*' if how == 'pointer' else ''}{name}{f'[{size}]' if how == 'array' else f' : {size}' if how == 'bits' else ''};")
        self.add("};")

    def initial(self, struct):
        out = []
        for name, t, how, size in struct[1][:1 if struct[0].startswith("union") else None]:
            if how == "array":
                out.append('"' + "".join(self.r.choice("abxyz 0") for _ in range(self.r.randint(0, size - 1))) + '"' if t == "char" else "{" + ", ".join(self.value(t) for _ in range(self.r.randint(1, size))) + "}")
            elif how == "inner":
                out.append(self.initial(next(s for s in self.structs if s[0] == t)))
            elif how == "pointer":
                out.append("0")
            elif how == "bits":
                out.append(str(self.r.randint(0, 2 ** size - 1)))
            else:
                out.append(self.value(t))
        return "{" + ", ".join(out) + "}"

    def add(self, line):
        self.lines.append(line)

    # --- functions ------------------------------------------------------------------------------------------------------------

    def number(self, names, depth=0):
        """An expression of whole numbers that can't go wrong."""
        r = self.r
        if depth > 2 or r.random() < 0.35:
            return r.choice(names) if names and r.random() < 0.75 else str(r.randint(0, 30))
        a, b = self.number(names, depth + 1), self.number(names, depth + 1)
        return r.choice([f"({a} + {b})", f"({a} * {b})", f"({a} ^ {b})", f"({a} & {b})", f"({a} % {r.randint(2, 9)})", f"({a} > {b})", f"({a} >> {r.randint(0, 5)})", f"(~{a})", f"({a} ? {b} : 3)"])

    def body(self, n, names, indent, room):
        """Statements. `names` are unsigned variables that can be changed."""
        r, pad = self.r, "    " * indent
        for _ in range(r.randint(1, 4 if indent == 1 else 2)):
            way = r.random()
            if way < 0.4 or indent > 3:
                self.add(f"{pad}{r.choice(names)} {r.choice(['=', '+=', '^=', '='])} {self.number(names)};")
            elif way < 0.5 and self.arrays:
                name, size = r.choice(self.arrays)
                self.add(f"{pad}{name}[{r.choice(names)} % {size}] = {self.number(names)};")
            elif way < 0.6 and self.records:
                name, field = r.choice(self.records)
                self.add(f"{pad}{name}.{field} = {self.number(names)};")
            elif way < 0.72:
                self.add(f"{pad}if ({self.number(names)}) {{")
                self.body(n, names, indent + 1, room)
                if r.random() < 0.5:
                    self.add(f"{pad}}} else {{")
                    self.body(n, names, indent + 1, room)
                self.add(f"{pad}}}")
            elif way < 0.84:
                i = f"i{indent}_{len(self.lines)}"
                self.add(f"{pad}for (unsigned {i} = 0; {i} < {r.randint(1, 4)}; {i}++) {{")
                self.body(n, names, indent + 1, room)
                self.add(f"{pad}}}")
            elif way < 0.95 and n + 1 < room:
                to = r.randint(n + 1, room - 1)
                self.add(f"{pad}{r.choice(names)} += f{to}({', '.join(self.number(names) for _ in range(self.takes[to]))});")
            else:
                self.add(f"{pad}{r.choice(names)}++;")

    def function(self, n, room):
        r = self.r
        kinds = [r.choice(WHOLE) if r.random() < 0.6 else "unsigned" for _ in range(self.takes[n])]
        self.add(f"{r.choice(['static ', '', ''])}unsigned f{n}({', '.join(f'{k} p{i}' for i, k in enumerate(kinds)) or 'void'})")
        self.add("{")
        first = len(self.lines)
        names, extra, self.arrays, self.records = [], [], [], []
        for i in range(r.randint(1, 4)):
            names.append(f"v{i}")
            self.add(f"    unsigned v{i} = {r.choice([f'p{k}' for k in range(len(kinds))] + [str(r.randint(0, 50))])};")
        for i in range(r.randint(0, 3)):
            way = r.random()
            if way < 0.4 and self.structs:
                s = r.choice(self.structs)
                self.add(f"    {s[0]} s{i} = {self.initial(s)};")
                extra.append((f"s{i}", s))
                self.records += [(f"s{i}", f[0]) for f in s[1] if f[2] in ("scalar", "bits") and f[1] not in ("float", "double")]
            elif way < 0.7:
                size = r.randint(2, 6)
                self.add(f"    {r.choice(WHOLE)} a{i}[{size}] = {{{', '.join(str(r.randint(0, 9)) for _ in range(size))}}};")
                self.arrays.append((f"a{i}", size))
                extra.append((f"a{i}", "array"))
            else:
                t = r.choice(SCALARS)
                self.add(f"    {t} x{i} = {self.value(t)};")
                extra.append((f"x{i}", t))
        if self.numbers and r.random() < 0.7:
            self.add(f"    unsigned *q = &{r.choice(self.numbers)};")
            extra.append(("q", "pointer"))
            self.add("    *q += 1;")
        self.body(n, names + self.numbers[:1], 1, room)
        self.add(f"    return {' + '.join(names)}{''.join(f' + (unsigned){name}[0]' for name, _ in self.arrays)};")
        self.add("}")
        self.functions.append(dict(name=f"f{n}", first=first, last=len(self.lines), args=[f"p{i}" for i in range(len(kinds))], locals=names, extra=extra))

    def make(self):
        r = self.r
        self.add("#include <stdio.h>")
        for n in range(r.randint(0, 3)):
            self.structure(n)
        if r.random() < 0.4:
            self.add("enum colour { RED, GREEN = 3, BLUE };")
            self.add(f"enum colour paint = {r.choice(['RED', 'GREEN', 'BLUE'])};")
            self.globals.append(("paint", "enum"))
        for i, s in enumerate(self.structs):
            if r.random() < 0.8:
                self.add(f"{s[0]} g{i} = {self.initial(s)};")
                self.globals.append((f"g{i}", s))
                if r.random() < 0.6:
                    self.add(f"{s[0]} *to{i} = &g{i};")
                    self.globals.append((f"(*to{i})", s))
        self.numbers = []
        for i in range(r.randint(1, 3)):
            self.add(f"{r.choice(['static ', ''])}unsigned n{i} = {r.randint(0, 99)};")
            self.numbers.append(f"n{i}")
        for i in range(r.randint(0, 2)):
            t, size = r.choice(SCALARS[:11]), r.randint(2, 8)
            self.add(f"{t} row{i}[{size}] = {{{', '.join(self.value(t) for _ in range(size))}}};")
            self.globals.append((f"row{i}", "array"))
        self.add(f'char text[] = "{r.choice(["hello", "", "aaaaaaaaaaaaaaaa", "one two"])}";')
        self.globals += [("text", "array")] + [(n, "unsigned") for n in self.numbers]
        room = r.randint(2, 6)
        self.takes = [r.randint(0, 3) for _ in range(room)]
        self.add("".join(f"unsigned f{n}({', '.join(['unsigned'] * 0)}); " for n in []))
        for n in reversed(range(room)):
            self.function(n, room)
        self.add("int main(int argc, char **argv)")
        self.add("{")
        first = len(self.lines)
        self.add("    unsigned total = argc;")
        for n in range(room):
            if r.random() < 0.8 or n == 0:
                self.add(f"    total += f{n}({', '.join(str(r.randint(0, 20)) for _ in range(self.takes[n]))});")
        self.add('    printf("%u\\n", total);')
        self.add("    return total % 7;")
        self.add("}")
        self.functions.append(dict(name="main", first=first, last=len(self.lines), args=["argc", "argv"], locals=["total"], extra=[]))

    def build(self, folder):
        source, out = folder / "made.c", folder / "made"
        source.write_text("\n".join(self.lines) + "\n")
        compiler, level = self.compiler
        r = subprocess.run([compiler, "-march=x86-64", "-g", level, "-w", "-no-pie", "made.c", "-o", "made"], cwd=folder, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"the program can't be compiled:\n{r.stderr[:2000]}")
        return out


# --- what's said ----------------------------------------------------------------------------------------------------------------------


class Talk:
    def __init__(self, program, seed):
        self.p, self.r = program, random.Random(seed)
        self.breaks, self.shown = 0, 0

    def path(self, name, kind):
        """Something in a variable."""
        r = self.r
        if isinstance(kind, tuple) and r.random() < 0.7:
            field = r.choice(kind[1])
            to = f"{name}.{field[0]}"
            if field[2] == "array" and r.random() < 0.5:
                return f"{to}[{r.randrange(field[3])}]"
            if field[2] == "inner":
                return self.path(to, next(s for s in self.p.structs if s[0] == field[1]))
            return to
        if kind == "array" and r.random() < 0.5:
            return f"{name}[{r.randint(0, 2)}]"
        if kind == "pointer" and r.random() < 0.6:
            return f"*{name}"
        return name

    def variable(self):
        r = self.r
        if r.random() < 0.45:
            return self.path(*r.choice(self.p.globals))
        f = r.choice(self.p.functions)
        return self.path(*r.choice([(n, "unsigned") for n in f["args"] + f["locals"]] + f["extra"]))

    def number(self):
        r = self.r
        return r.choice([r.choice(self.p.numbers), r.choice(["v0", "v1", "p0"]), str(r.randint(0, 40))])

    def expression(self):
        r, v = self.r, self.variable()
        way = r.random()
        if way < 0.45:
            return v
        w = self.number()
        return r.choice([f"{v} + {w}", f"{v} == {w}", f"&{v}", f"sizeof({v})", f"(char){w}", f"{w} * 3 - {self.number()}", f"-{w}", f"!{v}", f"{w} % 5", f"(long){v}", f"{w} > 3 && {self.number()} < 9", f"*&{v}", f"{v}, {w}", f"{w} / 2.5",
                         f"(unsigned char){w}", f"{r.choice(self.p.functions)['name']}", f"&{r.choice(self.p.functions)['name']}", "$", "$$2", "$rip", "$sp", "$pc", f"$x = {w}", "$x", f"text[{r.randint(0, 6)}]@3", f"{w} << 3", f"~{w}", f"({w} ? {v} : {v})"])

    def dump(self):
        """Memory in one of the many forms of `x`, where each has the format and the size of the last one if it names none."""
        r = self.r
        form = r.choice(["", "", "2", "3", "5"]) + r.choice(["", "", "x", "d", "u", "o", "t", "a", "c", "z", "f", "s", "i"]) + r.choice(["", "", "b", "h", "w", "g"])
        return r.choice(["x", f"x/{form}" if form else "x"]) + r.choice(["", f" &{r.choice(self.p.numbers)}", f" &{r.choice(self.p.numbers)}", " text", " $pc", " $sp"])

    def place(self):
        r = self.r
        f = r.choice(self.p.functions)
        return r.choice([f["name"], str(r.randint(f["first"], f["last"])), str(r.randint(f["first"], f["last"])), f"made.c:{r.randint(f['first'], f['last'])}", f"made.c:{f['name']}", f"*{f['name']}"])

    def command(self):
        r = self.r
        way = r.random()
        if way < 0.12:
            self.breaks += 1
            word = r.choice(["break", "break", "break", "tbreak", "hbreak"])
            return f"{word} {self.place()}" + (f" if {self.number()} {r.choice(['==', '>', '<', '!='])} {self.number()}" if r.random() < 0.25 else "")
        if way < 0.2:
            n = r.randint(1, max(1, self.breaks))
            return r.choice([f"delete {n}", f"disable {n}", f"enable {n}", f"enable once {n}", f"ignore {n} {r.randint(0, 3)}", f"condition {n} {self.number()} > 5", f"condition {n}", "info breakpoints", "info breakpoints"])
        if way < 0.52:
            return r.choice(["continue", "continue", "next", "next", "next", "next", "step", "step", "step", "step", "finish", "until", "stepi", "nexti", f"next {r.randint(2, 4)}", f"step {r.randint(2, 4)}", f"stepi {r.randint(2, 9)}",
                             f"advance {self.place()}", f"until {self.place()}", "up-silently", f"continue {r.randint(1, 3)}"])
        if way < 0.72:
            words = r.choice(["print", "print", "print", "print/x", "print/d", "print/t", "print/c", "output", "whatis", "ptype", "print/s", "print/a", "print/z", "print/u", "print/o", "print -pretty --"]) + " " + self.expression()
            # gdb uses up a number of the history before it finds that it can't do that (doc 02 §9)
            return re.sub(r"^print/[acz] (f\d+|main)$", r"print \1", words)
        if way < 0.88:
            return r.choice(["bt", "bt", "bt full", "bt 1", "bt -1", "info locals", "info locals", "info args", "up", "down", "frame", "frame 1", "frame 0", "info frame", "info source", "info line", "list", "list", "list -", f"list {self.place()}",
                             f"info line {self.place()}", "x/3i $pc", "x/4xw $sp", "x/2xg $sp", "info registers rip", "info registers rax rdx eflags", "info symbol $pc", "info display", "info program", f"info scope {self.place()}", f"info address {self.variable()}",
                             f"x/2dw &{r.choice(self.p.numbers)}", "x/s text", self.dump(), self.dump(), "disassemble $pc,+12", "print $_", "print $_exitcode", "print $bpnum"])
        if way < 0.94:
            v = r.choice([r.choice(self.p.numbers), self.variable()])
            return r.choice([f"set var {v} = {self.number()}", f"print {v} = {self.number()}", f"print {r.choice(self.p.numbers)}++", f"print {r.choice(self.p.numbers)} += 3"])
        if way < 0.97:
            f = r.randrange(len(self.p.takes))
            return r.choice(["print", "call"]) + f" f{f}({', '.join(self.number() for _ in range(self.p.takes[f]))})"
        self.shown += 1
        return r.choice([f"display {self.variable()}", f"display/x {self.number()}", f"undisplay {r.randint(1, max(1, self.shown))}", f"watch {r.choice(self.p.numbers)}", f"watch {self.variable()}", "tbreak main", "run"])

    def commands(self):
        r = self.r
        start = [f"break {self.place()}" for _ in range(r.randint(1, 2))]
        self.breaks = len(start)
        first = [self.command() for _ in range(r.randint(0, 2))]
        return start + first + ["run"] + [self.command() for _ in range(r.randint(5, 40))]


def said(tool, commands, folder):
    """What's said to each of the commands."""
    words = [*tool, "-q", "-nx", "-batch"]
    for c in ["set width 0", "set height 0", "set confirm off"]:
        words += ["-ex", c]
    for i, c in enumerate(commands):
        words += ["-ex", f"echo @@{i}@@\\n", "-ex", c]
    try:
        text = subprocess.run([*words, "made"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=ENV, cwd=folder, timeout=60).stdout
    except subprocess.TimeoutExpired as e:
        text = (e.stdout or b"").decode(errors="replace") + "(no end after 60 seconds)\n"
    parts = re.split(r"@@(\d+)@@\n", text)
    out = dict(zip(parts[1::2], parts[2::2]))
    return [talks_.plain(re.sub(rf"(?m)^(?:{harness.OF_ITSELF.pattern})\n", "", out.get(str(i), "(nothing)\n"))) for i in range(len(commands))]


# What gdb does otherwise for a reason that doc 02 §9 or tests/talks.py names
def without_entries(text):
    """Frames without what's told of the values that parameters had at the entry."""
    text = re.sub(r"\b(\w+)=([^=,()]+), \1@entry=[^,()]+", r"\1=\2", text)
    return re.sub(r"\b(\w+)=\1@entry=", r"\1=", text)


def is_known(command, theirs, ours, called):
    # npkdebug knows the value at the entry also of a function that's folded in elsewhere, and works with 64 bits where gdb takes 32
    # (doc 02 §9)
    if "@entry" in ours and re.fullmatch(re.escape(without_entries(theirs)).replace(re.escape("<optimized out>"), r"(<optimized out>|[^,()]+)"), without_entries(ours)):
        return True
    if re.sub(r"\b(\w+)=\1@entry=[^,()]+", r"\1=", ours) == re.sub(r"\b(\w+)=\1@entry=[^,()]+", r"\1=", theirs):
        return True
    # It cuts numbers off from the names of symbols, for a language whose copies of names have them
    if re.sub(r"(?<=[a-z])\.\d+(?=\W)", "", ours) == re.sub(r"(?<=[a-z])\.\d+(?=\W)", "", theirs):
        return True
    # gdb assigns to a structure or an array that isn't there, and says nothing
    if re.fullmatch(r"set var [as]\d+[\w.\[\]]* = .*", command) and "not an lvalue" in ours and not theirs:
        return True
    # It puts them all in after each command, and says so when there are too many. npkdebug says it when the program is to go on
    if "Could not insert hardware" in theirs and (theirs.startswith(ours) or "Could not insert hardware" in ours):
        return True
    # It lists the places of a watched value that it looks at after each instruction, without saying where they are
    if command == "info breakpoints" and re.sub(r"(?m)^\d+\.\d+ +y {10,}\S.*\n", "", theirs) == ours:
        return True
    if re.sub(r"(?m)^warning: Watchpoint condition cannot be tested in the current scope\n", "", theirs) == ours:
        return True
    # A small argument fills the lower half of its register at least, by its sign, for some compilers count on that
    if called and command.startswith("info registers rax rdx"):
        # What gdb leaves in the rest of these two is from the argument in front
        return re.sub(r"(?m)^r[ad]x.*\n", "", ours) == re.sub(r"(?m)^r[ad]x.*\n", "", theirs)
    # Where a breakpoint that's switched off stands at the end of a step, it has no reason for the stop
    if command == "info program" and ours == theirs + "It stopped after being stepped.\n":
        return True
    # It leaves out the character in front of an incomplete one
    broken = re.compile(r'("(\\\d{3}|\\.|[^"\\])*", )?<incomplete sequence')
    if broken.sub("<incomplete sequence", ours) == broken.sub("<incomplete sequence", theirs):
        return True
    # It knows only after a while where a file lies
    if command == "info source" and theirs == re.sub(r"(?m)^Located in .*\n", "", ours):
        return True
    # The order of a function's places is by chance too
    if re.fullmatch(r"info line (made\.c:)?f\d", command) and sorted(ours.split("\n")) == sorted(theirs.split("\n")):
        return True
    # It works both sides of `2 > 3 && x` out, also where the first one decides
    if theirs == "value has been optimized out\n" and re.match(r"(print|output)\b.*(&&|\|\|)", command) and re.fullmatch(r"(\$ = )?[01]\n?", ours):
        return True
    # npkdebug has the address of a function also where it's shown as one
    if theirs.endswith("Value can't be converted to integer.\n") and "/a " in command and re.fullmatch(r"(\$ = )?0x\w+ <f\d>\n?", ours):
        return True
    # What a function gets that's called by hand is in no place yet at its first instruction, so there's junk
    if called and "Breakpoint" in theirs and re.sub(r"\bp\d=[^,)]+", "", theirs) == re.sub(r"\bp\d=[^,)]+", "", ours):
        return True
    # gdb gives up at DW_OP_GNU_uninit
    if command.startswith("info scope") and "Corrupted DWARF2 expression" in theirs:
        return True
    # It loses count of its own places, and warns of that
    if re.sub(r"(?m)^warning: location number not found for breakpoint .*\n", "", theirs) == ours:
        return True
    # It takes the variables of a function that is folded in where the one of the breakpoint begins (doc 02 §9)
    if re.sub(r"\AError in testing condition for breakpoint \d+:\nNo frame is currently executing in specified block\n", "", theirs) == ours:
        return True
    return any(re.fullmatch(p, command) for p, _ in talks_.ALLOWED)


# From here on the two go different ways for such a reason: gdb gives up a watchpoint while its variable has no value yet, and works
# `break *f1` out again at each start, though f1 is folded in and has a name only there. A `finish` that couldn't begin leaves its
# breakpoint behind. For a bit field it takes a debug register more than it needs
PARTING = re.compile("Could not insert hardware|Error evaluating expression for watchpoint|Error in re-setting breakpoint|Cannot insert breakpoint 0")


def difference(ours, commands, folder):
    """The first command that both answer in other ways, with the answers, or None."""
    theirs = said(run.GDB, commands, folder)
    called, at_entry = False, set()
    for i, (c, x, y) in enumerate(zip(commands, theirs, said(ours, commands, folder))):
        if x != y and PARTING.search(x) and not PARTING.search(y):
            return None
        # On a busy machine gdb may still be at it, for instance at a variable that's compared after each instruction
        if "(no end after" in x and "(no end after" not in y:
            return None
        # The processor passes a debug register by right behind a stop at one, and gdb doesn't see that where it calls a function
        if x != y and re.match(r"(print|call|output) f\d|info registers", c) and any(k.startswith("hbreak") for k in commands[:i]):
            return None
        # A breakpoint that's to be ignored is counted twice if one of several steps ends where it stands
        if x != y and "Breakpoint " in x and re.match(r"(step|next|stepi|nexti) \d", c) and any(re.match(r"(continue|ignore .*) \d", k) for k in commands[:i]):
            return None
        # Of a function's several places gdb takes the one whose description happens to lie first in its own memory
        m = re.fullmatch(r"info scope (?:made\.c:)?(f\d)", c)
        if x != y and m and "locations)" in said(run.GDB, [f"break {m[1]}"], folder)[0]:
            continue
        # gdb assigns to a structure or an array that isn't there, and keeps its value in the history
        if x != y and "not an lvalue" in y and "<optimized out>" in x and re.fullmatch(r"print [as]\d+[\w.\[\]]* = .*", c):
            return None
        # A value that only npkdebug can work out: that at the entry of a function that's folded in elsewhere. What a function does
        # with it is something that gdb doesn't see
        at_entry |= set(re.findall(r"(\w+)=\1@entry=", y)) - set(re.findall(r"(\w+)=\1@entry=", x))
        if x == "value has been optimized out\n" and x != y and at_entry & set(re.findall(r"\w+", c)):
            if re.match(r"(print|call|output) f\d\(", c):
                return None
            continue
        if x != y and not is_known(c, x, y, called):
            # Junk on the stack is another one each time, so gdb doesn't always agree with itself
            again = said(run.GDB, commands, folder)
            return (c, x, y) if again[:i + 1] == theirs[:i + 1] else None
        called = called or "while in a function called" in y
    return None


def smaller(ours, commands, folder):
    """As few of the commands as still show a difference."""
    found = difference(ours, commands, folder)
    commands = commands[:commands.index(found[0]) + 1] if found and found[0] in commands else commands
    step = max(1, len(commands) // 2)
    while step:
        i = 0
        while i < len(commands):
            fewer = commands[:i] + commands[i + step:]
            if fewer and difference(ours, fewer, folder):
                commands = fewer
            else:
                i += step
        step //= 2
    return commands


def one(ours, seed, show):
    """The talks about one program. What differs, in words."""
    out = []
    with tempfile.TemporaryDirectory(prefix="npkdebug-made-") as name:
        folder = pathlib.Path(name)
        program = Program(seed)
        program.build(folder)
        for k in range(TALKS_EACH):
            number = seed * TALKS_EACH + k
            if show is not None and number != show:
                continue
            commands = Talk(program, number).commands()
            found = difference(ours, commands, folder)
            if not found:
                continue
            fewer = smaller(ours, commands, folder)
            c, x, y = difference(ours, fewer, folder) or found
            out.append(f"talk {number} ({' '.join(program.compiler).rsplit('/', 1)[-1]}): {' ;; '.join(fewer)}\n  gdb:      {x[:500]!r}\n  npkdebug: {y[:500]!r}")
            if show is not None:
                out.append("\n".join(f"{i:3} {line}" for i, line in enumerate(program.lines, 1)))
    return out


def main():
    ask = argparse.ArgumentParser(usage=__doc__)
    ask.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    ask.add_argument("--count", type=int, default=int(os.environ.get("RANDOM_TALKS", 300)))
    ask.add_argument("--from", dest="first", type=int, default=0)
    ask.add_argument("--show", type=int)
    want = ask.parse_args()
    ours = [os.path.abspath(want.tool), *run.OURS[1:]]
    seeds = [want.show // TALKS_EACH] if want.show is not None else range(want.first // TALKS_EACH, (want.first + want.count + TALKS_EACH - 1) // TALKS_EACH)
    rows = [(seed, want.show) for seed in seeds]
    if want.show is None and want.first == 0:
        rows = [(n // TALKS_EACH, n) for n in FOUND] + rows
    began, wrong = time.time(), []
    with concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 2)) as pool:
        for bad in pool.map(lambda row: one(ours, *row), rows):
            wrong += bad
            for text in bad:
                print(text, flush=True)
    count = sum(TALKS_EACH if number is None else 1 for _, number in rows)
    print(f"talks: {count - len([w for w in wrong if w.startswith('talk ')])} of {count} random talks are the same, {time.time() - began:.0f} s")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
