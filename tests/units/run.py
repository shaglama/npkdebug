#!/usr/bin/env python3
"""Gate `units` (AT-07): the parts of the program that can be called alone do what their tables say.

    tests/units/run.py [NAME...]

Each program NAME.npk here is built at -O0 and at -O2. It calls one part of npkdebug with inputs whose answers are known,
names what's wrong, and exits 0 if nothing is. What it needs around it is made in RUNS below. Afterwards nothing of it may
be left: no process, and no file outside its folder.
"""
import concurrent.futures
import lzma
import os
import pathlib
import random
import re
import signal
import subprocess
import sys
import tempfile
import time
import zlib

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


def unpack(program, folder):
    """Sections that objcopy has packed, and a file from xz. Some of them are then damaged."""
    at = pathlib.Path(folder)
    chance = random.Random(7)
    calls = harness.BUILT / "calls"
    # What repeats itself near and far, what never does, the bytes of a program, words of all kinds, rows that are nearly alike,
    # and letters as common as in a language, but in no order
    words = [chance.randbytes(chance.randrange(1, 9)) for _ in range(300)]
    letters = b"eeeeeeeettttttaaaaaoooooiiinnnsshhrrdlcumwfgypbvkjxqz    "
    data = (bytes(chance.choice(letters) for _ in range(90000)) + calls.read_bytes() + b"a" * 70000 + b"b" * (2 + 273 * 40) + chance.randbytes(30000) + bytes(range(256)) * 300 + calls.read_bytes()[:9000]
            + b"".join(chance.choice(words) for _ in range(40000)) + b"".join(i.to_bytes(4, "little") + b"row" + bytes([i % 7]) for i in range(20000)))
    (at / "data").write_bytes(data)
    good = []
    # In two steps: a section that's added isn't packed in the same go
    subprocess.run(["objcopy", "--add-section", ".debug_try=data", calls, "with-none"], cwd=folder, check=True, capture_output=True)
    good.append("with-none")
    for way in ("zlib", "zstd"):
        subprocess.run(["objcopy", f"--compress-debug-sections={way}", "with-none", f"with-{way}"], cwd=folder, check=True, capture_output=True)
        row = next(line for line in subprocess.run(["readelf", "-SW", f"with-{way}"], cwd=folder, check=True, capture_output=True, text=True).stdout.splitlines() if ".debug_try" in line)
        if " C " not in row:
            return [f"objcopy doesn't pack with {way}: {row}"]
        good.append(f"with-{way}")
    # How it was done before there was a flag for it: a name with a z, "ZLIB", and the size with its highest byte first
    (at / "old").write_bytes(b"ZLIB" + len(data).to_bytes(8, "big") + zlib.compress(data))
    subprocess.run(["objcopy", "--add-section", ".zdebug_try=old", calls, "with-old"], cwd=folder, check=True, capture_output=True)
    good.append("with-old")
    for name, more in (("plain", {}), ("other", dict(lc=0, lp=2, pb=0, dict_size=4096))):
        (at / f"{name}.xz").write_bytes(lzma.compress(data, check=lzma.CHECK_CRC32, filters=[dict(id=lzma.FILTER_LZMA2, preset=6, **more)]))
        good.append(f"{name}.xz")
    bad = []
    for i in range(90):
        source = good[1 + i % (len(good) - 1)]
        text = bytearray((at / source).read_bytes())
        for _ in range(chance.choice((1, 4, 30))):
            text[chance.randrange(64 if chance.random() < 0.1 else len(text) // 3, len(text))] = chance.randrange(256)
        bad.append(f"bad{i}-{source}")
        (at / bad[-1]).write_bytes(text[:chance.randrange(200, len(text))] if i % 7 == 0 else text)
    return [run(program, "data", *good, "--", *bad, folder=folder)]


def index(program, folder):
    """The rows of the index, against the same rules in another language on llvm-dwarfdump's listing."""
    dump = pathlib.Path(os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin"), "llvm-dwarfdump")
    into = {"DW_TAG_structure_type", "DW_TAG_class_type", "DW_TAG_union_type", "DW_TAG_interface_type"}
    types = {"DW_TAG_typedef", "DW_TAG_base_type", "DW_TAG_subrange_type", "DW_TAG_unspecified_type", "DW_TAG_template_alias"}
    wrong = []
    for name in INDEX_OF:
        path = harness.BUILT / name
        said = [subprocess.run([program, path, str(n)], cwd=folder, capture_output=True, text=True, errors="replace", timeout=60) for n in (0, 1, 5)]
        if any(r.returncode for r in said):
            wrong.append(f"{name}: exit codes {[r.returncode for r in said]}")
            continue
        if len({tuple(sorted(r.stdout.splitlines())) for r in said}) != 1:
            wrong.append(f"{name}: with several threads there are other rows")
        nodes, stack, plain = {}, [], False
        for part in re.split(r"\n(?=0x[0-9a-f]{8}: +(?:DW_TAG_|NULL))", subprocess.run([dump, "--debug-info", path], capture_output=True, text=True, check=True).stdout)[1:]:
            head = re.match(r"0x([0-9a-f]+):( +)(\w+)", part)
            if head[3] == "NULL":
                continue
            depth = (len(head[2]) - 1) // 2
            del stack[depth:]
            says = dict(re.findall(r"^ +DW_AT_(\w+)\t\((.*)", part, re.M))
            node = dict(at=int(head[1], 16), tag=head[3], says=says, above=stack[-1] if stack else None)
            if head[3] == "DW_TAG_compile_unit":
                plain = bool(re.match(r"DW_LANG_(C\d*|Mips_Assembler)\)", says.get("language", "")))
            node["plain"] = plain
            nodes[node["at"]] = node
            stack.append(node)

        def called(node):
            """Its name, and the entry that says it."""
            for _ in range(8):
                if '"' in node["says"].get("name", ""):
                    return re.match(r'"(.*)"\)$', node["says"]["name"])[1].replace('\\"', '"'), node
                # `typedef struct { ... } Named;` has a name for the linker, and no other: its length and itself
                own = re.match(r'"(\d+)(.*)"\)$', node["says"].get("linkage_name", ""))
                if node["tag"] in into and own and int(own[1]) == len(own[2]):
                    return own[2], node
                to = node["says"].get("specification") or node["says"].get("abstract_origin")
                if not to:
                    return None, node
                node = nodes[int(to.split()[0].rstrip(")"), 16)]
            return None, node

        def counts(node):
            says, tag, above = node["says"], node["tag"], node["above"]
            declared = "declaration" in says
            if tag == "DW_TAG_subprogram":
                return "f" if {"low_pc", "ranges", "inline"} & set(says) else None
            if tag in ("DW_TAG_variable", "DW_TAG_constant"):
                return "v" if {"location", "const_value"} & set(says) or not declared else None
            if tag == "DW_TAG_member":
                return "v" if "external" in says and {"location", "const_value"} & set(says) else None
            if tag in types:
                return None if declared else "t"
            if tag in into or tag == "DW_TAG_enumeration_type":
                return None if declared else "s"
            return {"DW_TAG_enumerator": "c", "DW_TAG_namespace": "n", "DW_TAG_module": "n"}.get(tag)

        def seen(node):
            """Whether the way from the unit to it leads through nothing but what's gone into."""
            up = node["above"]
            while up and up["tag"] != "DW_TAG_compile_unit":
                if not (up["tag"] in ("DW_TAG_namespace", "DW_TAG_module", "DW_TAG_enumeration_type") or up["tag"] in into and not up["plain"]):
                    return False
                up = up["above"]
            return up is not None

        want = []
        for node in nodes.values():
            kind = counts(node)
            text, sayer = called(node)
            if not kind or not text or not seen(node):
                continue
            chain, up = [text], sayer["above"]
            while up and up["tag"] != "DW_TAG_compile_unit":
                own = called(up)[0]
                # A class of C++ that's only declared has its functions in it all the same
                here = "declaration" not in up["says"] or up["tag"] in into and not up["plain"]
                if own and here and not (up["tag"] == "DW_TAG_enumeration_type" and "enum_class" not in up["says"]):
                    chain.insert(0, own)
                up = up["above"]
            want.append(f"{node['at']:x}\t{kind}\t{'::'.join(chain)}")
        got, want = set(said[0].stdout.splitlines()), set(want)
        wrong += [f"{name}: too much: {x}" for x in sorted(got - want)[:8]] + [f"{name}: missing: {x}" for x in sorted(want - got)[:8]]
    pathlib.Path(folder, "said").write_text(f"index: {len(INDEX_OF)} of {len(INDEX_OF)} checks hold\n")
    return wrong[:20]


def lines(program, folder):
    """Every row of the line tables, with llvm-dwarfdump's."""
    dump = pathlib.Path(os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin"), "llvm-dwarfdump")
    wrong, rows = [], 0
    for name in LINES_OF:
        path = harness.BUILT / name
        said = subprocess.run([program, path], cwd=folder, capture_output=True, text=True, timeout=60)
        want = []
        for table in re.split(r"^debug_line\[", subprocess.run([dump, "--debug-line", path], capture_output=True, text=True, check=True).stdout, flags=re.M)[1:]:
            version = int(re.search(r"version: (\d+)", table)[1])
            dirs = dict((int(n), t) for n, t in re.findall(r'^include_directories\[ *(\d+)\] = "(.*)"$', table, re.M))
            dirs.setdefault(0, str(harness.SOURCES))
            files = {}
            for n, text, d in re.findall(r'^file_names\[ *(\d+)\]:\n +name: "(.*)"\n +dir_index: (\d+)', table, re.M):
                files[int(n)] = os.path.normpath(os.path.join(dirs[0], dirs[int(d)], text))
            run_ = []
            for a, line, column, f, flags in re.findall(r"^0x([0-9a-f]{16}) +(\d+) +(\d+) +(\d+) +\d+ +\d+ +\d+ *(.*)$", table, re.M):
                ends = "end_sequence" in flags
                run_.append(f"{int(a, 16):x} {0 if ends else line} {column} {'s' * ('is_stmt' in flags)}{'p' * ('prologue_end' in flags)}{'b' * ('epilogue_begin' in flags)}{'e' * ends} {files.get(int(f), '')}")
                if ends:
                    if not run_[0].startswith("0 "):
                        want.append(run_)
                    run_ = []
        # Runs in the order of their addresses, for each unit
        got = said.stdout.splitlines()
        flat = [x for r in want for x in r]
        rows += len(flat)
        if said.returncode or sorted(got) != sorted(flat):
            more, less = sorted(set(got) - set(flat)), sorted(set(flat) - set(got))
            wrong.append(f"{name}: exit code {said.returncode}, {len(got)} rows, and there are {len(flat)}; too much: {more[:3]}; missing: {less[:3]}")
        at = [int(x.split()[0], 16) for x in got]
        if name != "parts" and at != sorted(at):
            wrong.append(f"{name}: the rows aren't in the order of their addresses")
    pathlib.Path(folder, "said").write_text(f"lines: {rows} of {rows} checks hold\n")
    return wrong[:20]


def patterns(program, folder):
    """Patterns made by chance, and what grep finds with them."""
    chance = random.Random(11)
    letters = "abc_ .*"
    lines_ = ["".join(chance.choice(letters + "ab" * 4) for _ in range(chance.randrange(0, 12))) for _ in range(150)] + ["int main(void)", "x+y", "a{2}", "[a]x", "foo food", "\\(back)\\"]

    def part(depth):
        roll = chance.random()
        if roll < 0.55 or depth > 1:
            text = chance.choice(["a", "b", "c", "_", ".", " ", "\\.", "\\*", "+", "?", "(", ")", "{", "|", "\\w", "\\W", "[ab]", "[^ab]", "[a-c]", "[]a]", "[[:alpha:]]", "[^[:space:]]"])
        elif roll < 0.65:
            text = "\\(" + ways(depth + 1) + "\\)"
        else:
            return chance.choice(["\\<", "\\>", "\\b", "\\B", "ab", "a", "b"])
        return text + chance.choice(["", "", "", "", "*", "\\+", "\\?", "\\{2\\}", "\\{1,2\\}", "\\{0,1\\}", "\\{2,\\}", "**"])

    def ways(depth):
        return "\\|".join(("^" if chance.random() < 0.1 and depth == 0 else "") + "".join(part(depth) for _ in range(chance.randrange(1, 4))) for _ in range(chance.choice((1, 1, 1, 2, 3))))

    tried = [ways(0) + chance.choice(["", "", "", "$"]) for _ in range(1500)] + ["[a", "a\\", "\\(a", "a\\)", "a\\{1", "\\(\\(a*\\)*\\)*b", "^$", "$", "^", "*a", "\\(*a\\)", "a*" * 30 + "b"]
    pathlib.Path(folder, "patterns").write_text("\n".join(tried) + "\n")
    pathlib.Path(folder, "lines").write_text("\n".join(lines_) + "\n")
    said = subprocess.run([program, "patterns", "lines"], cwd=folder, capture_output=True, text=True, timeout=60)
    if said.returncode:
        return [f"exit code {said.returncode}"]

    def grep(pattern):
        try:
            r = subprocess.run(["grep", "-n", "-e", pattern, "lines"], cwd=folder, capture_output=True, text=True, timeout=2, env={"LC_ALL": "C", "PATH": os.environ["PATH"]})
        except subprocess.TimeoutExpired:
            return None                             # grep tries all ways one after the other, and there may be too many
        return "!" if r.returncode > 1 else "".join(line.split(":")[0] + " " for line in r.stdout.splitlines())

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        want = list(pool.map(grep, tried))
    got = said.stdout.splitlines()
    wrong = [f"{p!r}: {g} and it should be {w}" for p, g, w in zip(tried, got, want) if w is not None and (g[:1] if g[:1] == "!" else g) != w]
    pathlib.Path(folder, "said").write_text(f"patterns: {len(tried)} of {len(tried)} checks hold\n")
    return wrong[:12] + ([f"{len(wrong)} of {len(tried)} are wrong"] if wrong else [])


def floats(program, folder):
    """Numbers and operations by chance, and what the processor and the C library make of them."""
    chance = random.Random(3)
    subprocess.run(["gcc", "-O0", "-ffp-contract=off", "-o", f"{folder}/c", ROOT / "tests/units/floats.c", "-lm"], check=True)
    rows = []
    for _ in range(4000):
        kind = chance.choice("sdx")
        reach = {"s": 44, "d": 320, "x": 600}[kind]

        def number():
            roll = chance.random()
            if roll < 0.1:
                return chance.choice(["0", "1", "-1", "0.5", "2", "3", "10", "100000", "1e5", "0.1", "-0.3", "123456789", "0.0001", "0.00001", "9.5", "99999.5", "inf"])
            sign = "-" if chance.random() < 0.4 else ""
            if roll < 0.55:
                return sign + f"{chance.randrange(10 ** chance.randrange(1, 9))}.{chance.randrange(10 ** chance.randrange(1, 9))}"
            return sign + f"{chance.randrange(1, 10)}.{chance.randrange(10 ** chance.randrange(1, 25))}e{chance.randrange(-reach, reach)}"

        rows.append(f"{kind} {number()} {number()} {chance.choice('+-*/')}")
    # Neighbours that round just at half, the smallest numbers there are, and those between
    rows += [f"d {a} {b} {op}" for a in ("4.9406564584124654e-324", "2.2250738585072014e-308", "1.7976931348623157e308", "9007199254740993", "0.5000000000000001") for b in ("0.5", "2", "3", "1e-10") for op in "+-*/"]
    rows += [f"s {a} {b} {op}" for a in ("1.40129846e-45", "1.17549435e-38", "3.40282347e38", "16777217", "8388609.5") for b in ("0.5", "2", "3", "1e-10") for op in "+-*/"]
    pathlib.Path(folder, "rows").write_text("\n".join(rows) + "\n")
    want = subprocess.run(["./c", "rows"], cwd=folder, capture_output=True, text=True, check=True).stdout.splitlines()
    said = subprocess.run([program, "rows"], cwd=folder, capture_output=True, text=True, timeout=60)
    if said.returncode:
        return [f"exit code {said.returncode}"]
    got = said.stdout.splitlines()

    def plain(line):
        # C says nan without what's in it, and the processor sets its sign as it likes
        return re.sub(r"-?nan(\(0x[0-9a-f]+\))?", "nan", line)
    wrong = [f"{r}\n  {g}\n  {w}" for r, g, w in zip(rows, got, want) if plain(g) != plain(w)]
    pathlib.Path(folder, "said").write_text(f"floats: {len(rows)} of {len(rows)} checks hold\n")
    return wrong[:6] + ([f"{len(wrong)} of {len(rows)} are wrong"] if wrong else []) + ([] if len(got) == len(want) == len(rows) else ["not all lines are there"])


def entries(program, folder):
    """Every entry of some programs, with what llvm-dwarfdump says of it."""
    dump = pathlib.Path(os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin"), "llvm-dwarfdump")
    wrong = []
    for name in ENTRIES_OF:
        path = harness.BUILT / name
        said = subprocess.run([program, path], cwd=folder, capture_output=True, text=True, errors="replace", timeout=60)
        if said.returncode:
            wrong.append(f"{name}: exit code {said.returncode}")
            continue
        want = []
        for part in re.split(r"\n(?=0x[0-9a-f]{8}: +DW_TAG_)", subprocess.run([dump, "--debug-info", "--debug-types", path], capture_output=True, text=True, check=True).stdout)[1:]:
            head = re.match(r"0x([0-9a-f]+):( +)(DW_TAG_\w+)", part)

            def says(attribute, pattern):
                m = re.search(rf"^ +DW_AT_{attribute}\t\({pattern}", part, re.M)
                return m[1] if m else "-"

            low, high, line = says("low_pc", "0x([0-9a-f]+)"), says("high_pc", "0x([0-9a-f]+)"), says("decl_line", r"(\d+)")
            kind = says("type", r"0x([0-9a-f]+)")
            want.append([format(int(head[1], 16), "x"), str((len(head[2]) - 1) // 2), head[3], says("name", r'"(.*)"\)$').replace('\\"', '"').replace("\\\\", "\\"),
                         *(x if x == "-" else format(int(x, 16), "x") for x in (low, high)), line if line == "-" else format(int(line), "x"),
                         kind if kind == "-" else "a signature" if len(kind) == 16 else format(int(kind, 16), "x"),
                         "-" if "DW_AT_ranges" not in part else "".join(f"{int(a, 16):x} {int(b, 16):x}," for a, b in re.findall(r"^ +\[0x([0-9a-f]+), 0x([0-9a-f]+)\)", part, re.M)
                                                                        if int(a, 16) and int(a, 16) != int(b, 16))])
        got = [line.split("\t") for line in said.stdout.splitlines()]
        numbers = {}
        for g, w in zip(got, want):
            # A tag's number and its name have to go together
            if numbers.setdefault(g[2], w[2]) != w[2]:
                wrong.append(f"{name}: tag {g[2]} is {w[2]} and {numbers[g[2]]}")
            if g[:2] + g[3:7] != w[:2] + w[3:7] or (g[7] != w[7] and w[7] != "a signature") or g[8] != w[8]:
                wrong.append(f"{name}: {g}\n   and it should be {w}")
        if len(got) != len(want):
            wrong.append(f"{name}: {len(got)} entries, and there are {len(want)}")
        wrong += [] if len(numbers) == len(set(numbers.values())) else [f"{name}: two numbers for one tag"]
    pathlib.Path(folder, "said").write_text(f"entries: {len(ENTRIES_OF)} of {len(ENTRIES_OF)} checks hold\n")
    return wrong[:20]


ENTRIES_OF = ("values", "values-dwarf3", "values-dwarf4", "values-types", "values-clang", "values-zstd", "values-packed", "classes", "calls", "threads", "macros", "fast", "pieces", "pieces-clang", "pieces-clang4", "parts", "plugin.so", "bare")
LINES_OF = [n for n in ENTRIES_OF if n != "bare"]
INDEX_OF = [n for n in ENTRIES_OF if n != "values-types"]
def names(program, folder):
    """Symbols of C++ and Rust: a table of what they stand for, and all of the C++ library, as c++filt reads them."""
    rows = [line.split("\t") for line in (ROOT / "tests/units/names.tsv").read_text().splitlines() if line and not line.startswith("#")]

    def read(symbols):
        pathlib.Path(folder, "symbols").write_text("\n".join(symbols) + "\n")
        return subprocess.run([program, "symbols"], cwd=folder, capture_output=True, text=True, timeout=60).stdout.splitlines()

    wrong = [f"{symbol}\n  is     {want}\n  and not {said}" for (symbol, want), said in zip(rows, read([r[0] for r in rows]), strict=True) if said != want]
    library = subprocess.run(["gcc", "-print-file-name=libstdc++.so.6"], capture_output=True, text=True, check=True).stdout.strip()
    listed = subprocess.run(["nm", "-D", "--defined-only", library], capture_output=True, text=True, check=True).stdout
    symbols = sorted({line.split()[2].split("@")[0] for line in listed.splitlines() if len(line.split()) == 3 and line.split()[2].startswith("_Z")})
    wanted = subprocess.run(["c++filt", "--no-verbose"], input="\n".join(symbols) + "\n", capture_output=True, text=True, check=True).stdout.splitlines()
    # Some are too new for it, and stay what they are
    wrong += [f"{symbol}\n  is     {want}\n  and not {said}" for symbol, want, said in zip(symbols, wanted, read(symbols), strict=True) if want not in (said, symbol)]
    pathlib.Path(folder, "said").write_text(f"{len(rows) + len(symbols)} names: all checks hold\n")
    return wrong[:12]


RUNS = {"io": io, "live": live, "unpack": unpack, "entries": entries, "index": index, "lines": lines, "patterns": patterns, "floats": floats, "names": names}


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
    harness.build_all(("calls", "bare", "threads", *ENTRIES_OF))
    with concurrent.futures.ThreadPoolExecutor() as pool:
        said = list(pool.map(one, [(n, level) for n in names for level in LEVELS]))
    print("\n".join(said))
    return 0 if all(" checks hold at " in s for s in said) else 1


if __name__ == "__main__":
    sys.exit(main())
