#!/usr/bin/env python3
"""What npkdebug knows of a program is what others read in it (AT-11, plan doc 05 §3).

    tests/dwarf.py [--tool PROGRAM] [--count N] [--first N] [--all] [programs|types|values|numbers]...

programs  the programs of the tests, by llvm-dwarfdump: each function begins and ends where it should, each address has its line, each
          structure its size and each member its place, and each variable of a file its address
types     N files that tests/type_maker.py makes, by GCC and by Clang, in DWARF 2 to 5: sizes and places are those that the compiler has
          put into the program itself
values    the same files: their types and values look as in gdb, in every format
numbers   300,000 numbers with random bits look as the C library prints them
"""
import argparse
import collections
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
import run  # noqa: E402
import type_maker  # noqa: E402

DUMP = os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin") + "/llvm-dwarfdump"
SETTINGS = ["set prompt", "set width 0", "set height 0", "set print elements 30", "set confirm off"]
MARK = "\x01"
# Programs with debug information that the linker has seen. Of split ones llvm-dwarfdump only shows the frame
LEFT_OUT = re.compile(r"(parted|definitions-split|values-split|calls-stripped|calls-symbols|.*\.so$|.*-libcxx$|traps|errors|chosen).*")


def ask(tool, program, questions, lines=()):
    """The answers, one for each question."""
    with tempfile.NamedTemporaryFile("w", suffix=".cmd", dir=os.environ.get("TMPDIR")) as f:
        f.write("\n".join([*SETTINGS, *lines, *(f"echo \\001\\n\n{q}" for q in questions)]) + "\necho \\001\\n\n")
        f.flush()
        # An error ends a script, and not what's typed
        with open(f.name) as commands:
            r = subprocess.run([*tool, "-q", "-nx", str(program)], stdin=commands, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "LC_ALL": "C.UTF-8", "TERM": "dumb"}, timeout=600)
    said = [a.replace("(gdb) ", "").strip("\n") for a in r.stdout.decode("utf-8", "replace").split(MARK + "\n")[1:]]
    return said[:len(questions)] + [f"(nothing, and it ended with {r.returncode})"] * (len(questions) - len(said))


# --- llvm-dwarfdump -----------------------------------------------------------------------------------------------------------------------


class Entry:
    def __init__(self, at, tag):
        self.at, self.tag, self.says, self.children, self.parent = at, tag, {}, [], None


def entries(program):
    """All entries of a program, by their places."""
    text = subprocess.run([DUMP, "--debug-info", program], capture_output=True, text=True, errors="replace", check=True).stdout
    all_, open_ = {}, []
    now = None
    for line in text.splitlines():
        m = re.match(r"(0x[0-9a-f]{8}): ( *)(DW_TAG_\w+|NULL)", line)
        if m:
            depth = len(m[2]) // 2
            del open_[depth:]
            if m[3] == "NULL":
                now = None
                continue
            now = all_[int(m[1], 16)] = Entry(int(m[1], 16), m[3][7:])
            if open_:
                now.parent = open_[-1]
                now.parent.children.append(now)
            open_.append(now)
            continue
        m = re.match(r"\s+DW_AT_(\w+)\s*\((.*)", line)
        if m and now:
            now.says[m[1]] = m[2].rstrip(")") if m[2].count("(") < m[2].count(")") else m[2]
            last = m[1]
        elif now and now.says and re.match(r"\s+\[0x", line):
            now.says[last] = now.says[last] + " " + line.strip().rstrip(")")
    return all_


def number(text):
    m = re.search(r"-?(?:0x[0-9a-f]+|\d+)", text or "")
    return int(m[0], 0) if m else None


def quoted(text):
    m = re.search(r'"(.*)"', text or "")
    return m[1] if m else ""


def name_of(all_, e, depth=0, word="name"):
    if word in e.says:
        return quoted(e.says[word])
    for a in ("abstract_origin", "specification"):
        if a in e.says and depth < 5:
            to = all_.get(number(e.says[a]))
            if to:
                return name_of(all_, to, depth + 1, word)
    return ""


def pieces(e):
    """The addresses of an entry: from, and up to."""
    if "ranges" in e.says:
        return [(int(a, 16), int(b, 16)) for a, b in re.findall(r"\[(0x[0-9a-f]+), (0x[0-9a-f]+)\)", e.says["ranges"])]
    low, high = number(e.says.get("low_pc")), number(e.says.get("high_pc"))
    return [(low, high)] if low and high and high > low else []


def line_rows(program):
    """The line of each address where there's no doubt about it: no other row of the address has another line, and the line doesn't begin
    with a row that isn't the beginning of a statement. How that's read is gdb's affair, and compared with gdb (`maintenance info line-table`)."""
    text = subprocess.run([DUMP, "--debug-line", program], capture_output=True, text=True, errors="replace", check=True).stdout
    code = [(int(m[1], 16), int(m[1], 16) + int(m[2], 16)) for m in re.finditer(r"PROGBITS +([0-9a-f]+) [0-9a-f]+ ([0-9a-f]+) \d+ +AX", subprocess.run(["readelf", "-SW", program], capture_output=True, text=True).stdout)]
    rows, before = collections.defaultdict(set), None
    for line in text.splitlines():
        m = re.match(r"(0x[0-9a-f]{16})\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(?:\d+\s+)?(.*)", line)
        if not m:
            before = None
            continue
        at, number_ = int(m[1], 16), int(m[2])
        starts = before[1] if before and before[0] == number_ else "is_stmt" in m[7]
        # What the linker has dropped stays there, with an address where no code is
        if any(a <= at < b for a, b in code):
            rows[at].add(number_ if starts and "end_sequence" not in m[7] else None)
        before = number_, starts
    return {at: next(iter(all_)) for at, all_ in rows.items() if len(all_) == 1 and None not in all_}


# --- the parts ----------------------------------------------------------------------------------------------------------------------------


def about_program(tool, name):
    """What's asked about one program, what it should say, and what it says."""
    program = harness.build(name)
    all_ = entries(program)
    lines = line_rows(program)
    symbols = collections.defaultdict(set)                    # what's at an address
    for line in subprocess.run(["nm", program], capture_output=True, text=True).stdout.splitlines():
        words = line.split()
        if len(words) == 3:
            symbols[int(words[0], 16)].add(words[2].split("@")[0])
    rows = []                                                 # question, what has to be in the answer, and what it's about
    seen, sizes = set(), collections.defaultdict(set)
    for e in all_.values():
        if e.tag in ("structure_type", "union_type", "class_type") and "byte_size" in e.says and "declaration" not in e.says and name_of(all_, e):
            sizes[name_of(all_, e)].add(number(e.says["byte_size"]))
    types = {name_of(all_, e) for e in all_.values() if e.tag in ("structure_type", "class_type", "union_type", "enumeration_type")}
    for e in all_.values():
        own = name_of(all_, e)
        top = e.parent is not None and e.parent.tag in ("compile_unit", "namespace")
        language = e
        while language.parent:
            language = language.parent
        plain = re.search(r"_C(89|99|11|17|23)?\b", language.says.get("language", "")) is not None
        if plain and e.tag in ("subprogram", "variable"):
            own = name_of(all_, e, word="linkage_name") or own          # `asm ("other")`: that's its name in the program
        if e.tag == "subprogram" and own:
            for low, high in pieces(e):
                if low not in lines:
                    continue
                # A function folded into it at the very beginning has other lines
                rows.append((f"info line *{low:#x}", rf"(Line {lines[low]} of |Address 0x0*{low:x} ).*", f"the line of {own}"))
                bare = re.escape(own.split("<")[0])
                # `asm ("other")` gives one that nobody else sees another name, and only the symbols say so. Where there are several,
                # any of them will do
                there = symbols[low]
                one = "|".join(map(re.escape, there)) if own in there and len(there) > 1 else bare
                rows.append((f"info symbol {low:#x}", rf".*({one}).*" if plain and (own in there or not there) else r".*", f"the name of {own}"))
                if plain:
                    rows.append((f"print {own}", rf"(?s).*0x0*[0-9a-f]+ <{bare}.*|.*ambiguous.*|.*optimized.*|No symbol .*", f"the function {own}"))
        elif e.tag in ("structure_type", "union_type") and plain and top and own and "byte_size" in e.says and "declaration" not in e.says and len(sizes[own]) == 1 and own not in seen:
            seen.add(own)
            word = "struct" if e.tag == "structure_type" else "union"
            rows.append((f"print sizeof({word} {own})", rf"\$\d+ = {number(e.says['byte_size'])}", f"the size of {word} {own}"))
            for m in e.children:
                if m.tag != "member" or not name_of(all_, m) or "bit_size" in m.says:
                    continue
                at = number(m.says.get("data_member_location")) or 0
                rows.append((f"print/d (long)&(({word} {own} *)0)->{name_of(all_, m)}", rf"\$\d+ = {at}", f"the place of {own}.{name_of(all_, m)}"))
        elif e.tag == "variable" and top and plain and own and own not in seen and "location" in e.says:
            m = re.fullmatch(r"DW_OP_addr (0x[0-9a-f]+)", e.says["location"])
            # A name that several files have may mean any of these, a type of C++ too
            if m and int(m[1], 16) and own not in types and sum(x.tag == "variable" and own in (name_of(all_, x), name_of(all_, x, word="linkage_name")) for x in all_.values()) == 1:
                seen.add(own)
                rows.append((f"print &{own}", rf".*0x0*{int(m[1], 16):x}( <.*)?", f"the address of {own}"))
    some = sorted(lines)[:: max(1, len(lines) // 400)]
    rows += [(f"info line *{a:#x}", rf"(Line {lines[a]} of .*|Address 0x0*{a:x} .*)" if lines[a] else r".*", f"the line of {a:#x}") for a in some]
    rows = list(dict.fromkeys(rows))
    answers = ask(tool, program, [q for q, _, _ in rows])
    return len(rows), [(f"{name}: {what}: {q}", wanted, a) for (q, wanted, what), a in zip(rows, answers) if not re.fullmatch(wanted, a)]


def made(folder, i):
    """File number i, as a program."""
    source, program = folder / f"t{i}.c", folder / f"t{i}"
    source.write_text(type_maker.Maker(i).file())
    compiler = ["gcc"] if i % 2 == 0 else [os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin") + "/clang"]
    subprocess.run([*compiler, "-march=x86-64", "-w", f"-gdwarf-{2 + i // 2 % 4}", "-O0", "-no-pie", source, "-o", program], check=True, capture_output=True)
    return program


def about_types(tool, folder, i):
    program = made(folder, i)
    rows = []
    for line in subprocess.run([program], capture_output=True, text=True, check=True).stdout.splitlines():
        m = re.fullmatch(r"size (.*) (\d+)", line)
        if m:
            rows.append((f"print sizeof({m[1]})", m[2]))
            continue
        whole, member, at = re.fullmatch(r"at (\w+ \w+)\.(.*) (\d+)", line).groups()
        rows.append((f"print/d (long)&(({whole} *)0)->{member}", at))
    answers = ask(tool, program, [q for q, _ in rows])
    return len(rows), [(f"{i}: {q}", f"$N = {n}", a) for (q, n), a in zip(rows, answers) if not re.fullmatch(rf"\$\d+ = {n}", a)]


# What gdb does otherwise, and why
EXPLAINED = [
    (r"ptype/o .*", lambda theirs, mine: "does not work with dynamic types" in theirs, "gdb has no layout for a structure with an array without a length"),
    (r"ptype/o .*", lambda theirs, mine: re.sub(r"/\*.*?\*/", "", theirs).split() == re.sub(r"/\*.*?\*/", "", mine).split(), "in an array of structures gdb counts on from the structure that it showed before"),
    (r"ptype .*", lambda theirs, mine: "max-value-size" in theirs, "a type takes up no memory"),
    (r".*", lambda theirs, mine: re.sub(r"<completed> ?", "<completed.0> ", theirs).replace(" }", "}").replace(" ,", ",").strip() == mine.strip() or "<completed>" in theirs, "`completed.0` isn't a name of Ada (doc 02 §9)"),
    (r".*", lambda theirs, mine: "<incomplete sequence" in theirs, "gdb loses the character in front of one that's cut in two"),
    (r"(print|output).*", lambda theirs, mine: "Value cannot be represented as integer of 8 bytes" in theirs, "gdb can't read a bit field that lies in nine bytes"),
    (r"print \(.*\)0", lambda theirs, mine: "it ended with" in theirs or "Fatal signal" in theirs or theirs == "", "gdb crashes"),
]


def about_values(tool, folder, i):
    program = made(folder, i)
    maker = type_maker.Maker(i)
    maker.file()
    rows = []
    for k, whole in enumerate(maker.members):
        rows += [f"ptype/o {whole}", f"ptype {whole}", f"whatis u{k}.v", f"print &u{k}.v", f"output u{k}.v", *(f"print{f} u{k}.v" for f in ("", "/x", "/d", "/c", "/t", "/o", "/f", "/z", "/a", "/s", "/u"))]
        for m in maker.members[whole][:8]:
            rows += [f"ptype u{k}.v.{m}", f"whatis u{k}.v.{m}", f"print u{k}.v.{m}", f"print &u{k}.v.{m}", f"print sizeof(u{k}.v.{m})"]
    for n in maker.names:
        rows += [f"ptype {n}", f"whatis {n}", f"print sizeof({n})", f"print ({n} *)0", f"print ({n})0"]
    theirs, mine = ask(run.GDB, program, rows), ask(tool, program, rows)
    strip = [re.sub(r"(?m)^\$\d+ = ", "$N = ", a) for a in theirs], [re.sub(r"(?m)^\$\d+ = ", "$N = ", a) for a in mine]
    return len(rows), [(f"{i}: {q}", a, b) for q, a, b in zip(rows, *strip) if a != b and not any(re.fullmatch(p, q) and fits(a, b) for p, fits, _ in EXPLAINED)]


NUMBERS = r'''
#include <stdio.h>
#include <string.h>
#include <stdint.h>
enum { COUNT = 25000 };
float f[COUNT];
double d[COUNT];
long double l[COUNT];
static uint64_t seed = %d;
static uint64_t next(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed; }
static void made(void) {}
int main(int argc, char **argv)
{
    for (int i = 0; i < COUNT; i++) {
        uint32_t a = next(); uint64_t b = next(), c = next(); uint16_t e = next();
        // Some near to those that people write
        if (i %% 4 == 1) { f[i] = (int32_t)a / 1000.0f; d[i] = (int64_t)(b >> 20) / 1000.0; l[i] = (int32_t)c / 1000.0L; continue; }
        if (i %% 4 == 2) { f[i] = (int8_t)a; d[i] = (int32_t)b; l[i] = (int64_t)c; continue; }
        memcpy(&f[i], &a, 4);
        memcpy(&d[i], &b, 8);
        if (e & 0x7fff) c |= 1ull << 63; else c &= ~(1ull << 63);
        memcpy(&l[i], &c, 8);
        memcpy((char *)&l[i] + 8, &e, 2);
    }
    made();
    if (argc > 1) {
        for (int i = 0; i < COUNT; i++) printf("%%.9g\n", f[i]);
        for (int i = 0; i < COUNT; i++) printf("%%.17g\n", d[i]);
        for (int i = 0; i < COUNT; i++) printf("%%.21Lg\n", l[i]);
    }
    return 0;
}
'''


def about_numbers(tool, folder, i):
    source, program = folder / f"n{i}.c", folder / f"n{i}"
    source.write_text(NUMBERS % (i * 7919 + 1))
    subprocess.run(["gcc", "-march=x86-64", "-g", "-O0", "-no-pie", source, "-o", program], check=True, capture_output=True)
    wanted = subprocess.run([program, "x"], capture_output=True, text=True, check=True).stdout.split()
    said = ask(tool, program, ["break made", "run", *(f"output {a}" for a in "fdl")], ["set print elements unlimited", "set print repeats unlimited", "set max-value-size unlimited"])[2:]
    mine = [n for a in said for n in a.strip().strip("{}").split(", ")]
    # What's no number has its bits behind it in gdb
    fits = [a == b or ("nan" in a and b.split("(")[0] == a) for a, b in zip(wanted, mine)]
    return len(wanted), [(f"{i}: number {k}", wanted[k], mine[k]) for k in range(len(wanted)) if k >= len(mine) or not fits[k]] if len(mine) == len(wanted) else [(f"{i}: all numbers", str(len(wanted)), said[0][:200])]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--all", action="store_true", help="show every difference, and not only the first twelve")
    parser.add_argument("parts", nargs="*")
    a = parser.parse_args()
    tool, bad = [os.path.abspath(a.tool)], 0
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as folder, concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 2)) as pool:
        folder = pathlib.Path(folder)
        for part in a.parts or ["programs", "types", "values", "numbers"]:
            if part == "programs":
                names = [n for n in harness.PROGRAMS if not LEFT_OUT.fullmatch(n)]
                results = list(pool.map(lambda n: about_program(tool, n), names))
                about = f"{len(names)} programs"
            elif part == "numbers":
                results = list(pool.map(lambda i: about_numbers(tool, folder, i), range(a.first, a.first + max(1, a.count // 50))))
                about = "bits"
            else:
                f = about_types if part == "types" else about_values
                results = list(pool.map(lambda i: f(tool, folder, i), range(a.first, a.first + a.count)))
                about = f"{a.count} files of types"
            wrong = [w for _, more in results for w in more]
            for question, wanted, said in wrong if a.all else wrong[:12]:
                i = next((i for i, (x, y) in enumerate(zip(wanted, said)) if x != y), 0) if part == "values" else 0
                i = max(0, i - 60)
                print(f"{part}: {question}\n  it should say: {wanted[i:i + 300]!r}\n  it says:       {said[i:i + 300]!r}")
            asked = sum(n for n, _ in results)
            print(f"{part}: {asked - len(wrong)} of {asked} answers about {about} are right")
            bad += len(wrong) + (asked == 0)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
