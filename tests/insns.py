#!/usr/bin/env python3
"""Gate `insns` (AT-13, plan doc 05 §3): each instruction has the length and the text that gdb gives it, in both ways of writing.

    tests/insns.py [--tool PROGRAM] [--all] [forms|random|code [FILE...]]

forms    each form of src/insn/table.npk with registers, addresses and numbers by chance
random   bytes by chance. Hardly any of that is code. Of 38,000 behind each kind of prefix one of 500 may differ. Of eight pieces of
         a megabyte, which are read from end to end, with more than five million answers, it's one of 100: a difference in length
         makes others behind it
code     all code of the C library, and a piece of gdb and of clang; or of FILE. llvm-objdump has to find the same lengths

--all shows every difference. Which instructions there are the table says; what they mean only gdb does.
"""
import argparse
import collections
import concurrent.futures
import pathlib
import random
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE, ROW, WIDTH = 35, 33, 32
FLAVORS = ("att", "intel")


def table():
    """The forms: the number of the line, and the values of the characters."""
    text = (ROOT / "src/insn/table.npk").read_text()
    lines = text[text.index("FORMS = [") :].split("\n")[1 : 19 * 256 + 1]
    for n, line in enumerate(lines):
        row = line.strip().rstrip(",")[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        for i in range(0, len(row), ROW):
            yield n, [ord(c) - BASE for c in row[i : i + ROW]]


def sample(line, c, rnd, last=None):
    """Bytes of this form: decode.npk says what each value means. `last` is an immediate of one byte."""
    group, code = line // 256, line % 256
    byte = lambda at: None if c[at] == 16 else c[at] * 16 + c[at + 1]
    modrm, pp, size, w, length, flags = c[1], c[6] & 3, c[7], c[8] // 5, c[8] % 5, c[11]
    memory = c[0] % 3 == 1 or (c[0] % 3 == 0 and modrm == 1 and rnd.random() < 0.5)
    operands = [(c[13 + 2 * k], c[14 + 2 * k]) for k in range(c[12])]
    vector = next((what // 14 for place, what in operands if place == 6), 0)
    # Three bits for each register, and those above them in the prefix
    r, x, b = (rnd.getrandbits(1) for _ in range(3))
    kinds = {what for place, what in operands if place in (1, 2, 3)}
    if kinds & {9, 10, 11, 12, 13, 14, 7, 8} or modrm == 10:
        r = b = 0
    body = b""
    if modrm == 10:
        body = bytes([byte(2)])
        x = 0
    elif modrm:
        reg = modrm - 2 if modrm >= 2 else rnd.randrange(4) if 11 in kinds else rnd.randrange(6) if 14 in kinds else rnd.randrange(8)
        r = 0 if modrm >= 2 else r
        if not memory:
            body, x = bytes([0xC0 | reg << 3 | (rnd.randrange(4) if 11 in kinds else rnd.randrange(8))]), 0
        else:
            mod, rm = rnd.randrange(3), 4 if vector else rnd.randrange(8)
            body = bytes([mod << 6 | reg << 3 | rm])
            base = rm
            if rm == 4:
                sib = rnd.randrange(256)
                body, base = body + bytes([sib]), sib & 7
            else:
                x = 0
            wide = 1 if mod == 1 else 4 if mod == 2 or base == 5 else 0
            body += rnd.randbytes(wide)
    elif not flags & 2:
        r = x = b = 0
    else:
        r = x = 0
    imms = b"".join(rnd.randbytes(1 << (k % 5) - 1) for k in c[23:25] if k) if last is None else bytes([last])
    if any(place == 10 for place, _ in operands):
        imms = rnd.randbytes(8) + imms
    tail = b"" if byte(4) is None else bytes([byte(4)])
    v = rnd.randrange(1, 16) if any(place == 4 for place, _ in operands) else 0
    if group < 4:
        front = (b"\x9b" if c[6] & 4 else b"") + (b"\x67" if flags & 1 else b"") + (b"\x66" if size == 1 or pp == 1 else b"") + {2: b"\xf3", 3: b"\xf2"}.get(pp, b"")
        rex = (8 if size == 3 else 0) | r << 2 | x << 1 | b
        front += (bytes([0x40 | rex]) if rex else b"") + (b"", b"\x0f", b"\x0f\x38", b"\x0f\x3a")[group]
        if code == 0x90 and flags & 2 and not b and size != 1:
            return None
    elif group < 9 or group >= 16:
        kind, map_ = (0xC4, (1, 2, 3, 5, 7)[group - 4]) if group < 9 else (0x8F, group - 8)
        front = bytes([kind, (1 - r) << 7 | (1 - x) << 6 | (1 - b) << 5 | map_, (w & 1) << 7 | (15 - v) << 3 | (length & 1) << 2 | pp])
    else:
        map_ = group - 8
        if map_ == 4:
            front = bytes([0x62, 0xF4, (w & 1) << 7 | (15 - v) << 3 | 4 | pp, byte(9) ^ 8])
        else:
            mask = rnd.randrange(1, 8) if vector else rnd.randrange(8) if not c[26] & 8 and map_ < 7 else 0
            ll = length if length < 4 else rnd.randrange(3)
            # Registers from 16 on, half of the time: the fifth bits of ModR/M's reg, its base, and vvvv or the index
            r4, b4, v4 = (rnd.random() < 0.5 for _ in range(3))
            v4 = v4 and (v > 0 or vector > 0)
            front = bytes([0x62, (1 - r) << 7 | (1 - x) << 6 | (1 - b) << 5 | (1 - r4) << 4 | b4 << 3 | map_, (w & 1) << 7 | (15 - v) << 3 | 4 | pp, ll << 5 | (16 if c[0] >= 6 else 0) | (1 - v4) << 3 | mask])
    return front + bytes([code]) + body + imms + tail


def program(samples, folder):
    (folder / "bytes").write_bytes(b"".join((s + b"\x90" * WIDTH)[:WIDTH] for s in samples))
    (folder / "s.S").write_text(f'.globl _start\n_start:\n.incbin "{folder}/bytes"\n')
    subprocess.run(["gcc", "-nostdlib", "-static", "-Wl,-Ttext=0x10000000", "-Wl,--build-id=none", "-s", "-o", folder / "s", folder / "s.S"], check=True)
    return folder / "s"


def said(tool, file, count, flavor, folder):
    """What a debugger says of each sample, and how long it is."""
    def part(p):
        script = folder / f"{pathlib.Path(tool).name}.{flavor}.{p}"
        script.write_text(f"set disassembly-flavor {flavor}\nset width 0\nset height 0\n" + "".join(f"x/2i {0x10000000 + i * WIDTH:#x}\n" for i in range(count * p // 6, count * (p + 1) // 6)))
        out = subprocess.run([tool, "-q", "-nx", "-batch", "-x", script, file], capture_output=True, text=True, timeout=300).stdout
        found = re.findall(r"^\s+(0x\w+):\t(.*)$", out, re.M)
        return [(text, int(behind[0], 16) - int(at, 16)) for (at, text), behind in zip(found[::2], found[1::2])]

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        answers = [x for p in pool.map(part, range(6)) for x in p]
    if len(answers) != count:
        raise SystemExit(f"insns: {tool} has {len(answers)} answers to {count} questions")
    return answers


def compared(samples, ours):
    """How many were asked, and what differs."""
    asked, wrong = 0, []
    with tempfile.TemporaryDirectory(prefix="npkdebug-insns-") as d:
        folder = pathlib.Path(d)
        file = program(samples, folder)
        for flavor in FLAVORS:
            for s, (x, n), (y, m) in zip(samples, said("gdb", file, len(samples), flavor, folder), said(ours, file, len(samples), flavor, folder)):
                asked += 1
                if x != y or n != m:
                    wrong.append((s.hex(), f"{x} ({n} bytes)", f"{y} ({m} bytes)"))
    return asked, wrong


def forms(ours):
    rnd = random.Random(2030)
    # Twice, so that most have been seen with memory of two kinds
    samples = [s for line, c in table() for _ in range(2) if (s := sample(line, c, rnd))]
    # Where the last byte is a part of the name, with each that may have one
    samples += [s for line, c in table() if c[31] for n in range(36) if (s := sample(line, c, rnd, n))]
    asked, wrong = compared(samples, ours)
    # A sample may name one register twice where the processor wants two, and gdb says so behind it
    partly = [w for w in wrong if "bad" in w[1] and not w[1].startswith("(bad)")]
    print(f"forms: of {len(partly)} gdb says that they're bad in one place, and npkdebug doesn't")
    return asked, [w for w in wrong if w not in partly]


def chance(ours):
    rnd = random.Random(1230)
    samples = [front + rnd.randbytes(16 - len(front)) for front in (b"", b"\x0f", b"\x66", b"\xf3\x0f", b"\x48", b"\xc5", b"\xc4", b"\x62") for _ in range(5000)]
    few = [(*compared(samples, ours), 500)]
    with tempfile.TemporaryDirectory(prefix="npkdebug-insns-") as d:
        def piece(seed):
            rnd, folder = random.Random(seed), pathlib.Path(d, str(seed))
            folder.mkdir()
            # More of the bytes that open the larger maps than there would be by chance
            block = bytearray(rnd.randbytes(1 << 20))
            for i in range(0, len(block), 8):
                block[i] = rnd.choice(b"\x0f\x0f\x0f\x66\x48\x41\xf2\xf3\xc5\xc4\x62\x62\xd5\x8f\x67\x64")
            asked, wrong, _ = in_a_row(program([bytes(block[i:i + WIDTH]) for i in range(0, len(block), WIDTH)], folder), 0x10000000, len(block), ours)
            return asked, wrong, 100

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            few += pool.map(piece, range(8))
    for n, (asked, wrong, allowed) in enumerate(few):
        print(f"random, part {n}: {len(wrong)} of {asked} differ, and {asked // allowed} may")
    return sum(n for n, _, _ in few), [x for asked, wrong, allowed in few if len(wrong) * allowed > asked for x in wrong]


def pieces(file, most):
    """The sections with code: name, address and length."""
    out = subprocess.run(["readelf", "-SW", file], capture_output=True, text=True, check=True).stdout
    for name, at, size in re.findall(r"\] (\.\S+) +PROGBITS +(\w+) \w+ (\w+) \w+ +AX", out):
        yield name, int(at, 16), min(int(size, 16), most)


def in_a_row(file, at, size, ours):
    """All instructions from an address on, in the words of both debuggers."""
    asked, wrong = 0, []
    for flavor in FLAVORS:
        def lines(tool):
            out = subprocess.run([tool, "-q", "-nx", "-batch", "-iex", "set debug-file-directory /nonexistent", "-ex", f"set disassembly-flavor {flavor}", "-ex", f"disassemble {at:#x},{at + size:#x}", file],
                                 capture_output=True, text=True, timeout=600).stdout
            return dict(re.findall(r"^   (0x\w+)(.*)$", out, re.M))

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            theirs, own = pool.map(lines, ("gdb", ours))
        asked += len(theirs)
        wrong += [(pathlib.Path(file).name, k + x, k + own.get(k, " isn't there")) for k, x in theirs.items() if own.get(k) != x]
        wrong += [(pathlib.Path(file).name, k + " isn't there", k + y) for k, y in own.items() if k not in theirs]
    return asked, wrong, own


def of_file(file, most, ours, objdump):
    """All code of a file, in the words of both debuggers, and where llvm-objdump finds instructions."""
    asked, wrong = 0, []
    for name, at, size in pieces(file, most):
        n, bad, own = in_a_row(file, at, size, ours)
        asked += n
        wrong += bad
        out = subprocess.run([objdump, "-d", "--no-show-raw-insn", f"--start-address={at:#x}", f"--stop-address={at + size:#x}", file], capture_output=True, text=True, check=True).stdout
        # There a prefix such as `lock` has a line of its own
        rows = re.findall(r"^ *([0-9a-f]+): *\t(\S+)(.*)$", out, re.M)
        places = {int(a, 16) for (a, _, _), (_, before, rest) in zip(rows, [("", "", ""), *rows]) if rest.strip() or before not in ("lock", "rep", "repne", "data16", "addr32", "notrack", "bnd", "cs", "ds", "es", "ss", "fs", "gs")}
        here = {int(a, 16) for a in own}
        asked += len(places)
        wrong += [(f"{pathlib.Path(file).name} {name}", f"llvm-objdump has an instruction at {a:#x}", "none") for a in sorted(places - here)]
    return asked, wrong


def code(ours, files):
    clang = "/usr/lib/llvm-20/bin/clang-20"
    todo = [(f, 1 << 40) for f in files] or [("/usr/lib/x86_64-linux-gnu/libc.so.6", 1 << 40), (subprocess.run(["which", "gdb"], capture_output=True, text=True, check=True).stdout.strip(), 1 << 20), (clang, 1 << 20)]
    asked, wrong = 0, []
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for n, bad in pool.map(lambda t: of_file(*t, ours, "/usr/lib/llvm-20/bin/llvm-objdump"), todo):
            asked += n
            wrong += bad
    return asked, wrong


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tool", default=str(ROOT / "build/npkdebug"))
    p.add_argument("--all", action="store_true")
    p.add_argument("part", nargs="?", choices=["forms", "random", "code"])
    p.add_argument("files", nargs="*")
    a = p.parse_args()
    ours, failed = str(pathlib.Path(a.tool).resolve()), False
    for name, ask in (("forms", lambda: forms(ours)), ("random", lambda: chance(ours)), ("code", lambda: code(ours, a.files))):
        if a.part and a.part != name:
            continue
        asked, wrong = ask()
        failed |= bool(wrong)
        kinds = collections.Counter(re.sub(r"0x[0-9a-f]+|\d+|%?[re]?[a-z]{2}\b", "N", x) for _, x, _ in wrong)
        for what, x, y in wrong[: None if a.all else 12]:
            print(f"{name}: {what}\n  should be {x}\n  and is    {y}")
        if kinds and a.all:
            print(kinds.most_common(12))
        print(f"{name}: {asked - len(wrong)} of {asked} have gdb's answer")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
