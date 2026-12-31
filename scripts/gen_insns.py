#!/usr/bin/env python3
"""Makes src/insn/table.npk: what each sequence of bytes is (plan doc 01 §8, WP-20).

    scripts/gen_insns.py [NPKASM]        NPKASM is a clone of github.com/shaglama/npkasm, ../npkasm by itself

npkasm has a table of all forms of all instructions, from names to bytes, checked against NASM. This script encodes a sample of
each form, asks gdb what it is, once in the words of AT&T and once in Intel's, and takes from the answers which operands there are,
where they come from, and in which order they're written. So the table goes from bytes to gdb's words, and says nothing that gdb
doesn't say.

What it leaves out, and why:
- forms that 64-bit code doesn't have
- forms for which gdb says (bad): those of processors that never came, or that lost them
- a second name for the same bytes: gdb has one
- the nops that NASM can write with any number for an opcode
"""
import collections
import concurrent.futures
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Beside this repository, also when this is a worktree somewhere below it
BESIDE = next((up / "npkasm" for up in ROOT.parents if (up / "npkasm/src/encode/insn_table.npk").exists()), ROOT / "../npkasm")
FROM = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else BESIDE).resolve()
BASE = 35                       # a cell is a character whose code is this much more than its value

# --- npkasm's rows, whose cells src/contracts/encoder_spec.npk there explains -----------------------------------------------------
Row = collections.namedtuple("Row", "name modes ops places enc pp wait map opcode modrm spare tail imms opsize asize w l marks bcst flags last sib")


def rows():
    text = (FROM / "src/encode/insn_table.npk").read_text()
    for m in re.finditer(r'^    "([a-z0-9_]+) ((?:[^"\\]|\\.)*)"', text, re.M):
        cells = m[2].replace('\\"', '"').replace("\\\\", "\\")
        for i in range(0, len(cells), 34):
            c = [ord(x) - BASE for x in cells[i:i + 34]]
            n = c[2]
            yield Row(m[1], c[0], tuple(c[3:3 + n]), tuple(c[8:8 + n]), c[13], c[14] & 3, c[14] >> 2, c[15], c[16] * 16 + c[17], c[18], c[19] * 16 + c[20], c[21] & 1,
                      tuple(x for x in c[22:24] if x), c[24], c[25] & 3, c[26] & 1, c[26] >> 1 & 3, c[29], c[30], c[31], c[32], c[33] & 32)


AT_REG, AT_RM, AT_VVVV, AT_LOW3, AT_IS4 = 1, 2, 3, 4, 5
LEGACY, VEX, EVEX, XOP, REX2 = range(5)
ONLY_REGISTERS = {1, 2, 3, 4, 5, 24, 26, 27, 28, 37, 42, 43, 44, 45, 46, 47, 48, 49, *range(53, 72)}
ONLY_MEMORY = {*range(11, 24), 50, 51, 52}
GROUPS = {(0, 0): 0, (0, 1): 1, (0, 2): 2, (0, 3): 3, (1, 1): 4, (1, 2): 5, (1, 3): 6, (1, 5): 7, (1, 7): 8, (2, 1): 9, (2, 2): 10, (2, 3): 11, (2, 4): 12, (2, 5): 13, (2, 6): 14, (2, 7): 15,
          (3, 8): 16, (3, 9): 17, (3, 10): 18}
# The bytes of an immediate, by npkasm's kind of it, and how many there are
FIELDS = {1: 1, 2: 1, 3: 2, 4: 4, 5: 4, 6: 8, 7: 1, 8: 2, 9: 4, 10: 1, 11: 1, 12: 1}
VALUES = {1: b"\x5a", 2: b"\x34\x12", 4: b"\x78\x56\x34\x12", 8: bytes([0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11])}
# The same with the sign set: gdb shows how far it extends that
MINUS = {1: b"\x80", 2: b"\x00\x80", 4: b"\x00\x00\x00\x80", 8: bytes(7) + b"\x80"}
# Numbers that no operand has by itself, so that each says where it comes from: rbx, rdi, rbp, and xmm6 in the last byte
REG, RM, V, IS4, INDEX = 3, 7, 5, 6, 1


def in_rm(r):
    return next((o for o, a in zip(r.ops, r.places) if a == AT_RM), None)


def encoded(r, memory, w=None, l=None, b=0, imm=None, mask=0, short=False, wrong=False):
    """A sample's bytes, or None if there's none of this kind. `wrong` has it with memory where a register belongs, or the reverse."""
    rm = in_rm(r)
    if (memory and (rm is None or rm in ONLY_REGISTERS) or not memory and rm in ONLY_MEMORY) and not wrong:
        return None
    w, l = r.w if w is None else w, r.l if l is None else l
    # Whoever gathers from the places of a vector needs a mask
    mask = mask or (memory and rm in (50, 51, 52))
    low = AT_LOW3 in r.places
    field = r.modrm - 2 if 2 <= r.modrm <= 9 else REG
    if r.modrm == 10:
        body = bytes([r.spare])
    elif not r.modrm:
        body = b""
    elif memory and (rm in (50, 51, 52) or r.sib):
        body = bytes([0x44 | field << 3, INDEX << 3 | RM, 0x10])
    else:
        body = bytes([(0x40 if memory else 0xC0) | field << 3 | RM]) + (b"\x10" if memory else b"")
    values = MINUS if imm == "minus" else VALUES
    tail = b"".join(values[FIELDS[k]] if imm in (None, "minus") or FIELDS[k] > 1 else bytes([imm]) for k in r.imms)
    if len(r.imms) == 2 and len(tail) == 2:
        tail = tail[:1] + bytes([tail[1] + 1])                  # so that each is known by its value
    if 20 in r.ops:
        tail += VALUES[8]
    if AT_IS4 in r.places:
        tail = tail[:-1] + bytes([IS4 << 4 | (tail[-1] & 15 if tail else 0)])
    if r.tail:
        tail += bytes([r.spare])
    code = r.opcode + (RM if low else 0)
    v = V if AT_VVVV in r.places else 0
    if r.enc == LEGACY:
        out = b"\x9b" if r.wait else b""
        out += b"\x67" if r.asize == 2 else b""
        out += b"\x66" if short or r.pp == 1 or r.opsize == 1 and not r.flags & 64 else b""
        out += {2: b"\xf3", 3: b"\xf2"}.get(r.pp, b"") + (b"\x48" if w else b"") + (b"", b"\x0f", b"\x0f\x38", b"\x0f\x3a")[r.map]
    elif r.enc in (VEX, XOP):
        out = bytes([0xC4 if r.enc == VEX else 0x8F, 0xE0 | r.map, w << 7 | (~v & 15) << 3 | (l & 1) << 2 | r.pp])
    else:
        out = bytes([0x62, 0xF0 | r.map, w << 7 | (~v & 15) << 3 | 4 | r.pp, r.last ^ 8 if r.map == 4 else l << 5 | b << 4 | 8 | mask])
    return out + bytes([code]) + body + tail


# --- asking gdb -------------------------------------------------------------------------------------------------------------------------
WIDTH = 32


def ask(samples, flavor, lengths=None):
    """What gdb says of each sample. `lengths` gets how many bytes it takes for it."""
    with tempfile.TemporaryDirectory(prefix="npkdebug-insns-") as d:
        folder = pathlib.Path(d)
        (folder / "bytes").write_bytes(b"".join((s + b"\x90" * WIDTH)[:WIDTH] for s in samples))
        (folder / "s.S").write_text(f'.globl _start\n_start:\n.incbin "{folder}/bytes"\n')
        subprocess.run(["gcc", "-nostdlib", "-static", "-Wl,-Ttext=0x10000000", "-Wl,--build-id=none", "-s", "-o", folder / "s", folder / "s.S"], check=True)

        def one(part):
            low, high = len(samples) * part // 8, len(samples) * (part + 1) // 8
            script = folder / f"{part}.gdb"
            script.write_text(f"set disassembly-flavor {flavor}\nset width 0\nset height 0\n" + "".join(f"x/2i {0x10000000 + i * WIDTH:#x}\n" for i in range(low, high)))
            said = subprocess.run(["gdb", "-q", "-nx", "-batch", "-x", script, folder / "s"], capture_output=True, text=True).stdout
            found = re.findall(r"^\s+(0x\w+):\t(.*)$", said, re.M)
            return [(text, int(behind[0], 16) - int(at, 16)) for (at, text), behind in zip(found[::2], found[1::2])]

        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            out = [x for part in pool.map(one, range(8)) for x in part]
    assert len(out) == len(samples), (len(out), len(samples))
    if lengths is not None:
        lengths += [n for _, n in out]
    return [text for text, _ in out]


PREFIX = re.compile(r"(lock|repz|repnz|rep|data16|addr32|cs|ds|es|ss|fs|gs|bnd|notrack|\{evex\}|\{vex\}|rex(\.[WRXB]+)?)$")


def taken_apart(text):
    """The prefixes, the name, and the operands."""
    text = re.sub(r" +# .*", "", re.sub(r"\((8087|287) only\)", r"(\1~only)", text))
    words, front = text.split(), []
    while words and PREFIX.match(words[0]):
        front.append(words.pop(0))
    name = words.pop(0).replace("~", " ") if words else ""
    out, depth, now = [], 0, ""
    for c in " ".join(words):
        depth += (c in "([{") - (c in ")]}")
        if c == "," and depth == 0:
            out.append(now)
            now = ""
        else:
            now += c
    return front, name, [x.strip() for x in [*out, now] if x.strip()]


# --- what an operand is -------------------------------------------------------------------------------------------------------------------
# Its place (the list) and what it is there: a class of registers, a size of memory, or one of FIXED. The decoder has the same numbers.
PLACES = ["none", "reg", "rm", "low", "vvvv", "last", "memory", "immediate", "second", "target", "address", "fixed", "flags", "round", "sae"]
CLASSES = ["b", "w", "d", "q", "x", "y", "z", "m", "k", "c", "t", "n", "T", "f", "s"]
SIZES = ["", "BYTE PTR", "WORD PTR", "DWORD PTR", "QWORD PTR", "FWORD PTR", "TBYTE PTR", "OWORD PTR", "XMMWORD PTR", "YMMWORD PTR", "ZMMWORD PTR", "WORD BCST", "DWORD BCST", "QWORD BCST"]
FIXED = []                      # each in both ways of writing
NUMBERS = {}
for kind, names in (("q", "rax rcx rdx rbx rsp rbp rsi rdi"), ("d", "eax ecx edx ebx esp ebp esi edi"), ("w", "ax cx dx bx sp bp si di"), ("b", "al cl dl bl spl bpl sil dil"), ("b", "al cl dl bl ah ch dh bh"),
                    ("s", "es cs ss ds fs gs ? ?")):
    NUMBERS.update({n: (kind, i) for i, n in enumerate(names.split())})
for front, kind in (("xmm", "x"), ("ymm", "y"), ("zmm", "z"), ("mm", "m"), ("k", "k"), ("cr", "c"), ("db", "t"), ("dr", "t"), ("bnd", "n"), ("tmm", "T")):
    NUMBERS.update({f"{front}{i}": (kind, i) for i in range(8)})
NUMBERS.update({f"st({i})": ("f", i) for i in range(8)}, st=("f", 0))


def understood(text, r, memory, att):
    """(place, what, more) of one operand, or None. `more` is a value, or how far a byte's displacement counts."""
    bare = re.sub(r"\{(1to\d+|%?k1)\}$", "", text)
    star = bare.lstrip("*")
    if text == "(bad)" or re.fullmatch(r"\[..\]", text):
        return ("fixed", text.replace("[", "$0x" if att else "0x").replace("]", ""), 0)
    if text.startswith("{"):
        return ("round" if "-sae" in text else "sae" if text == "{sae}" else "flags", 0, 0)
    name = star[1:] if att and star.startswith("%") and ":" not in star else star if not att else ""
    if name in NUMBERS:
        kind, n = NUMBERS[name]
        at = [p for p, there in (("reg", r.modrm == 1 and n == REG), ("rm", 0 < r.modrm < 10 and not memory and n == RM), ("low", AT_LOW3 in r.places and n == RM), ("vvvv", AT_VVVV in r.places and n == V),
                                 ("last", AT_IS4 in r.places and n == IS4)) if there]
        assert len(at) < 2, (text, r)
        return (at[0], CLASSES.index(kind), 0) if at else ("fixed", name, 0)
    if m := re.fullmatch(r"\$(0x[0-9a-f]+|\d+)" if att else r"(0x[0-9a-f]+|\d+)", bare):
        return ("immediate", 0, int(m[1], 0))
    if att:
        if m := re.fullmatch(r"(0x[0-9a-f]+)\(%[re]di(,%\w+,\d)?\)", star):
            return ("memory", 0, int(m[1], 0) // 16)
        if m := re.fullmatch(r"(%ds:)?(0x[0-9a-f]+)", star):
            return ("address", 0, int(m[2], 0))
    else:
        if m := re.fullmatch(r"(\w+ (?:PTR|BCST) )?(?:ds:)?\[[re]di(\+[xyz]mm1\*1|\+[re]cx\*\d)?\+(0x[0-9a-f]+)\]", bare):
            vector = {"x": 1, "y": 2, "z": 3}.get((m[2] or "+-")[1], 0)
            return ("memory", SIZES.index((m[1] or "").strip()) + len(SIZES) * vector, int(m[3], 0) // 16)
        if m := re.fullmatch(r"(\w+ PTR )?ds:(0x[0-9a-f]+)", bare):
            return ("address", SIZES.index((m[1] or "").strip()), int(m[2], 0))
    return ("fixed", star, 0) if re.search(r"[\[(]", star) else None


def shape(r, memory, text, att):
    """The operands of a text, or None if there's one that isn't understood."""
    out, parts = [], []
    for x in taken_apart(text)[2]:
        # `{dfv=of, cf} %bl,%dil`: the flags stand in front, without a comma
        if m := re.fullmatch(r"(\{dfv=[^}]*\}) *(.+)", x):
            parts.append(m[1])
            x = m[2]
        # Intel's words have the rounding right behind an operand. The decoder's text puts no comma there
        m = re.fullmatch(r"([^{]+)(\{(?:r\w-)?sae\})", x)
        parts += [m[1], m[2]] if m else [x]
    for x in parts:
        o = understood(x, r, memory, att)
        if o is None:
            return None
        out.append(o)
    # Immediates by the order of their fields
    fields = [int.from_bytes(VALUES[FIELDS[k]], "little") for k in r.imms]
    if len(fields) == 2 and fields[0] == fields[1]:
        fields[1] += 1
    seen = 0
    for i, o in enumerate(out):
        if o[0] == "immediate":
            if r.imms and 7 <= r.imms[0] <= 9:
                out[i] = ("target", 0, 0)
            elif not r.imms and o[2] == 1 or len(fields) == 0:
                out[i] = ("fixed", "$1" if att else "1", 0)
            else:
                out[i] = ("immediate" if len(fields) < 2 or o[2] == fields[0] else "second", 0, o[2])
                seen += 1
        if o[0] == "address" and r.imms and 7 <= r.imms[0] <= 9:
            out[i] = ("target", 0, 0)
    return out


# --- the forms ----------------------------------------------------------------------------------------------------------------------------
ANY = 4
NOT_TAKEN = 9                   # in the place of a displacement's size: only the first byte of the opcode is counted, or one more
Form = collections.namedtuple("Form", "group opcode low modrm second tail memory pp wait size w l b last address32 att intel operands turned imms shift times evex vex masks tells")


def main():
    table = [r for r in rows() if r.modes & 4 and r.enc != REX2 and not (r.name == "xchg" and r.modrm == 10) and not (r.name.startswith("enter") and r.tail) and 10 not in r.places]
    # npkasm writes these two without the operands that the processor reads
    table = [r._replace(modrm=1, ops=(3, 8), places=(AT_REG, AT_RM)) if r.name in ("ud0", "ud1", "ud2b") else r for r in table]
    # Two fields that no manual has, and every processor takes for the one beside them
    table += [r._replace(modrm=r.modrm + 2) for r in table if r.enc == LEGACY and r.map == 0 and r.modrm == 6 and 0xC0 <= r.opcode <= 0xD3]
    table += [r._replace(modrm=r.modrm + 1) for r in table if r.enc == LEGACY and r.map == 0 and r.modrm == 2 and r.opcode in (0xF6, 0xF7)]
    # With a 66 a jump has a distance of two bytes, at least for gdb
    table += [r._replace(opsize=1, imms=(8,)) for r in table if r.enc == LEGACY and r.imms == (9,) and (r.map == 0 and r.opcode in (0xE8, 0xE9) or r.map == 1 and r.opcode >> 4 == 8)]
    # Prefetching has a field too that only some of these have a name for
    table += [r._replace(modrm=n) for r in table if r.name == "prefetch" and r.modrm == 2 for n in range(5, 10)]
    # `sete` doesn't look at the field that says nothing
    table = [r._replace(modrm=1) if r.enc == LEGACY and r.map == 1 and r.opcode >> 4 == 9 else r for r in table]
    # What VIA's processors had for ciphers and hashes, with each repeat
    via = next(r for r in table if r.enc == LEGACY and r.map == 1 and r.opcode == 0xA7)
    table = [r for r in table if not (r.enc == LEGACY and r.map == 1 and r.opcode in (0xA6, 0xA7))]
    table += [via._replace(name="via", opcode=code, modrm=10, spare=spare, pp=pp, l=0) for code in (0xA6, 0xA7) for spare in range(0xC0, 0x100, 8) for pp in (0, 2, 3)]
    lost = collections.Counter()

    def forms_of(samples, short=False):
        """samples: (row, memory, w, l, b, imm)"""
        code = [encoded(r, m, w, l, b, i, short=short) for r, m, w, l, b, i in samples]
        lengths = []
        att, intel = ask(code, "att", lengths), ask(code, "intel")
        for (r, memory, w, l, b, imm), s, a, i, n in zip(samples, code, att, intel, lengths):
            front, name, _ = taken_apart(a)
            if n != len(s) and "(bad)" not in a:
                lost["gdb takes another number of bytes"] += 1
                yield None
                continue
            if "(bad)" in a or "-bad}" in a or not name:
                lost["(bad)"] += 1
                yield None
                continue
            legacy = r.enc == LEGACY
            if r.name.startswith("hint_nop") and not name.startswith("nop"):
                lost["a nop that has got a meaning"] += 1
                yield None
                continue
            if legacy and any(x.startswith("rex") for x in front) or "data16" in front or "addr32" in front:
                lost["a prefix that says nothing"] += 1
                yield None
                continue
            x, y = shape(r, memory, a, True), shape(r, memory, i, False)
            if x is None or y is None:
                raise SystemExit(f"{r.name} {s.hex()}: {a!r} {i!r} isn't understood")
            yield r, memory, w, l, b, imm, front, name, taken_apart(i)[1], x, y, s, a, i

    def misplaced(samples):
        """`lea (bad),%eax`: memory where only a register can be, or the reverse. gdb counts one byte behind the prefixes,
        and takes the next one for an immediate."""
        code = [encoded(r, m, wrong=True) for r, m in samples]
        lengths = []
        att, intel = ask(code, "att", lengths), ask(code, "intel")
        for (r, m), s, a, i, n in zip(samples, code, att, intel, lengths):
            front, name, parts = taken_apart(a)
            before = len(re.match(rb"[\x66\x67\xf2\xf3]*[\x40-\x4f]?", s, re.S)[0])
            if "(bad)" not in parts or n != before + 1 + len(r.imms) or r.imms and (len(r.imms) > 1 or f"$0x{r.opcode:x}" not in parts) or "data16" in front or any(x.startswith("rex") for x in front):
                continue
            if r.imms:
                a, i = (re.sub(rf"\$?0x{r.opcode:x}\b", f"[{r.opcode:x}]", t) for t in (a, i))
            x, y = shape(r, m, a, True), shape(r, m, i, False)
            if x is not None and y is not None:
                yield r, m, r.w, r.l, 0, None, front, name, taken_apart(i)[1], x, y, s, a, i

    def minus_of(samples):
        code = [encoded(r, m, w, l, b, i) for r, m, w, l, b, i in samples]
        return zip(code, ask(code, "att"))

    def form(told, any_w=False, any_l=False, size=None):
        r, memory, w, l, b, imm, front, name, intel, x, y, s, a, i = told
        legacy = r.enc == LEGACY
        if r.pp > 1 and (said := {"repz", "repnz"} & set(front)):
            name, intel = (f"{min(said)} {n}" for n in (name, intel))       # the prefix belongs to it, and is told all the same
        # What only AT&T's words have counts as well: `monitor %rax,%ecx,%edx`
        shown, turned = y, True
        places = [(o[0], o[1] if o[0] == "fixed" else 0) for o in x]
        simple = [o[0] for o in y]
        if [p for p, _ in places] == simple and len(x) > 1:
            turned = False
        flags_first = simple[:1] == ["flags"]
        operands = tuple((PLACES.index(o[0]), o[1] if o[0] != "fixed" else o[1]) for o in y)
        both = tuple((PLACES.index(o[0]), o[1]) for o in x)
        shift = next((o[2] for o in y if o[0] == "memory"), 1)
        times = next((int(m) for m in re.findall(r"\{1to(\d+)\}", a)), 0)
        if size is None:
            size = 0 if not legacy else 1 if r.opsize == 1 and not r.flags & 64 else 3 if r.w else 2 if r.opsize == 2 else 0
        return Form(GROUPS[(r.enc, r.map)], r.opcode, AT_LOW3 in r.places, r.modrm, r.spare if r.modrm == 10 else -1, r.spare if r.tail else -1, 1 if memory else 2 if in_rm(r) is not None else 0,
                    r.pp, r.wait, size, ANY if legacy or any_w else w, ANY if legacy or any_l else l, b if r.enc == EVEX and r.map != 4 else 0, r.last if r.enc == EVEX and r.map == 4 else -1, r.asize == 2, name, intel,
                    (operands, both), turned, tuple(FIELDS[k] for k in r.imms) or (1,) * (AT_IS4 in r.places), shift, times, "{evex}" in front, "{vex}" in front, bool(r.marks & 1), "{1to" in i)
    # First as they are, with memory and with a register
    plain = [(r, m, r.w, r.l, 0, None) for r in table for m in (False, True) if encoded(r, m) is not None]
    first, extra = collections.OrderedDict(), collections.OrderedDict()
    for t in forms_of(plain):
        if t:
            first.setdefault(form(t)[:15], t)
    print(f"{len(plain)} samples, {len(first)} forms, left out: {dict(lost)}", file=sys.stderr)
    # A 66 or W may change a register, though npkasm's table says nothing of them
    for short, wide, size in ((True, 0, 1), (False, 1, 3)):
        some = [t for t in first.values() if t[0].enc == LEGACY and form(t).size in (0, 2) and t[0].pp != 1 and form(t)[:15][:9] + (size,) + form(t)[:15][10:] not in first]
        for t, new in zip(some, forms_of([(t[0], t[1], wide, t[3], 0, None) for t in some], short)):
            if new and (new[6:11] != t[6:11]):
                sized = form(new, size=size)
                extra.setdefault(sized[:15], sized)
    # W and L may say nothing: then another value gives the same text, and no other form has it
    lost.clear()
    more = [(k, t, "w") for k, t in first.items() if t[0].enc != LEGACY] + [(k, t, "l") for k, t in first.items() if t[0].enc != LEGACY and not (t[0].enc == EVEX and t[0].map == 4)]
    other = [(t[0], t[1], 1 - t[2] if what == "w" else t[2], (0 if t[3] else 1) if what == "l" else t[3], 0, None) for k, t, what in more]
    free = {k: set() for k in first}
    for (k, t, what), o in zip(more, forms_of(other)):
        if o and (o[6], o[7], o[8], o[9], o[10]) == (t[6], t[7], t[8], t[9], t[10]):
            free[k].add(what)
    def masked(ts):
        """Whether gdb takes a mask: more often than the processor does. 2 if it says that it's bad."""
        said = ask([encoded(t[0], t[1], t[2], t[3], t[4], t[5], mask=2) if t[0].enc == EVEX and t[0].map != 4 else b"\x90" for t in ts], "att")
        return [0 if a.startswith("(bad)") or "{%k2}" not in a else 2 if "/(bad)" in a else 1 for a in said]

    forms = [form(t, "w" in free[k], "l" in free[k])._replace(masks=m) for (k, t), m in zip(first.items(), masked(first.values()))] + list(extra.values())
    # What gdb calls bad in one place only
    forms += [form(t)._replace(shift=1 << NOT_TAKEN + len(t[0].imms), imms=()) for t in misplaced([(r, m) for r in table if in_rm(r) is not None and r.enc == LEGACY for m in (False, True) if encoded(r, m) is None])]
    others = [(code, field, pp) for code in (0xA6, 0xA7) for field in range(8) for pp in (0, 2, 3)]
    forms += [Form(1, code, False, 2 + field, -1, -1, 0, pp, 0, 0, ANY, ANY, 0, -1, False, a.split()[0], a.split()[0], (((PLACES.index("fixed"), "(bad)"),),) * 2, True, (), 1 << NOT_TAKEN, 0, False, False, False, False)
              for (code, field, pp), a in zip(others, ask([b"  \xf3\xf2"[pp:pp + (pp > 0)] + bytes([0x0F, code, 0xC1 | field << 3]) for code, field, pp in others], "att")) if re.fullmatch(r"[a-z0-9-]+ +\(bad\)", a)]
    # `inc` and `dec` were REX prefixes for so long that only REX2 finds them again
    forms += [Form(0, code, True, 0, -1, -1, 0, 0, 0, size, ANY, ANY, 0, -1, False, name, name, (((PLACES.index("low"), CLASSES.index(kind)),),) * 2, True, (), 1, 0, False, False, False, False)
              for name, code in (("inc", 0x40), ("dec", 0x48)) for size, kind in ((1, "w"), (2, "d"), (3, "q"))]
    # The one jump to an address of eight bytes, which REX2 made of a `movabs`
    forms.append(Form(0, 0xA1, False, 0, -1, -1, 0, 0, 0, 0, ANY, ANY, 0, -1, False, "jmpabs", "jmpabs", (((PLACES.index("immediate"), 0),),) * 2, True, (8,), 1, 0, False, False, False, False))
    # Fields of the old floating point that nobody has taken, for which gdb shows the address
    fields = [(code, field) for code in range(0xD8, 0xE0) for field in range(8)]
    forms += [Form(0, code, False, 2 + field, -1, -1, 1, 0, 0, 0, ANY, ANY, 0, -1, False, "(bad)", "(bad)", (((PLACES.index("memory"), 0),),) * 2, True, (), 1, 0, False, False, False, False)
              for (code, field), a in zip(fields, ask([bytes([code, 0x47 | field << 3, 0x10]) for code, field in fields], "att")) if a == "(bad) 0x10(%rdi)"]
    # EVEX with b: the element of an address counts for all, or the rounding is said, or that exceptions are silent
    bs = [(r, m, r.w, r.l, 1, None) for r in {t[0]: 0 for t in first.values()} if r.enc == EVEX and r.map != 4 for m in (False, True) if encoded(r, m) is not None and (r.bcst if m else r.marks & 12)]
    told_b = [t for t in forms_of(bs) if t]
    forms += [form(t, False, not t[1])._replace(masks=m) for t, m in zip(told_b, masked(told_b))]
    # A byte at the end that's a part of the name
    named = [t for t in first.values() if tuple(FIELDS[k] for k in t[0].imms) == (1,) and 7 not in t[0].imms and AT_IS4 not in t[0].places]
    named += [t for t in told_b if tuple(FIELDS[k] for k in t[0].imms) == (1,)]
    trial = [(r, m, w, l, b, n) for r, m, w, l, b, *_ in named for n in range(8)]
    changing = {}
    for (r, m, w, l, b, n), t in zip(trial, forms_of(trial)):
        k = (r, m, w, l, b)
        if t and (t[7], t[8]) != changing.setdefault(k, (t[7], t[8])):
            changing[k] = None
    whole = [(*k, n) for k, v in changing.items() if v is None for n in range(256)]
    general = {(t[0], t[1], t[2], t[3], t[4]): t for t in named}
    words = collections.defaultdict(dict)
    for q, t in zip(whole, forms_of(whole)):
        if t and t[7] != general[q[:5]][7]:
            words[q[:5]][q[5]] = t[7]
    # `vcmpps` with 1 is `vcmpltps`: what stands in the middle depends on the byte, and is the same for many names
    lists, special = {}, {}
    for k, by_number in words.items():
        t = general[k]
        for cut in range(len(t[7]), 0, -1):
            if all(n.startswith(t[7][:cut]) and n.endswith(t[7][cut:]) for n in by_number.values()):
                break
        else:
            raise SystemExit(f"{t[7]} has no pattern: {by_number}")
        middle = tuple((n, x[cut:len(x) - len(t[7]) + cut]) for n, x in sorted(by_number.items()))
        special[form(t)[:15]] = (lists.setdefault(middle, len(lists)) + 1, cut)
    # How wide an immediate is shown, by the bytes of a negative one
    first_all = [*first.values(), *told_b]
    signs = [t for t in first_all if t[0].imms and not 7 <= t[0].imms[0] <= 9]
    widths = {}
    for t, (code, a) in zip(signs, minus_of([(r, m, w, l, b, "minus") for r, m, w, l, b, *_ in signs])):
        shown = [int(x, 16) for x in re.findall(r"\$(0x[0-9a-f]+)", a)]
        wide = []
        for k in t[0].imms:
            n = FIELDS[k]
            low = int.from_bytes(MINUS[n], "little")
            wide.append(max((w for w in (1, 2, 4, 8) if (low - (1 << 8 * n) if w > n else low) % (1 << 8 * w) in shown), default=n))
        widths[form(t)[:15]] = tuple(wide)
    # The same for the forms as they're written, where W or L may say nothing
    known = [(k, form(t, "w" in free[k], "l" in free[k])[:15]) for k, t in first.items()] + [(form(t)[:15], form(t, False, not t[1])[:15]) for t in told_b]
    for by_form in (special, widths):
        by_form.update({new: by_form[k] for k, new in known if k in by_form})
    print(f"{len(extra)} more by the size, {len(told_b)} forms with b, {len(special)} where the last byte is a part of the name, by {len(lists)} lists, left out: {dict(lost)}", file=sys.stderr)
    return forms, special, lists, widths


def spoilt():
    """Where a 66, F3 or F2, or that there's none of them, makes nothing of an instruction: (map, opcode, prefix, memory or a
    register, the field, whether a REX is told). gdb doesn't tell the prefixes of these, and a REX shows whether that's so."""
    asked = [(m, code, pp, mod, field) for m in (1, 2, 3) for code in range(256) if m > 1 or code not in (0x01, 0x0F, 0x38, 0x3A) for pp in range(4) for mod in (0x40, 0xC0) for field in range(8)]
    front = lambda m, code, pp: b"\x48\x66\xf3\xf2"[pp:pp + 1] + (b"", b"\x0f", b"\x0f\x38", b"\x0f\x3a")[m] + bytes([code])
    lengths, bad = [], collections.defaultdict(set)
    for (m, code, pp, mod, field), a, n in zip(asked, ask([front(m, code, pp) + bytes([mod | field << 3 | RM, 0x10]) for m, code, pp, mod, field in asked], "att", lengths), lengths):
        if a == "(bad)" and n == len(front(m, code, pp)):
            bad[m, code, pp].add((mod, field))
    # A few tell their REX all the same
    keys = [(*k, mod, field) for k, those in bad.items() if k[2] for mod, field in those]
    told = {k for k, a in zip(keys, ask([front(*k[:3])[:1] + b"\x48" + front(*k[:3])[1:] + bytes([k[3] | k[4] << 3 | RM, 0x10]) for k in keys], "att")) if a == "rex.W (bad)"}
    for k, those in bad.items():
        for tells in (False, True):
            some = {(mod, f) for mod, f in those if ((*k, mod, f) in told) == tells}
            if len(some) == 16:
                yield *k, 0, 0, tells
                continue
            for mod in (0x40, 0xC0):
                fields = sorted(f for x, f in some if x == mod)
                for modrm in [0] if len(fields) == 8 else [2 + f for f in fields]:
                    yield *k, 1 if mod == 0x40 else 2, modrm, tells


# --- the table ----------------------------------------------------------------------------------------------------------------------------------
def log2(n):
    assert n & (n - 1) == 0, n
    return n.bit_length() - 1


def written(forms, special, lists, widths):
    names = {n: i for i, n in enumerate(sorted({"(bad)"} | {f.att for f in forms} | {f.intel for f in forms}))}
    assert names["(bad)"] == 0
    fixed = {}
    buckets = collections.defaultdict(list)
    seen = set()
    for f in forms:
        if f[:15] in seen:
            continue
        seen.add(f[:15])
        intel, att = ([o for o in ops if PLACES[o[0]] != "flags"] for ops in f.operands)
        # AT&T writes the same operands the other way round, but for two instructions, and a few have some that Intel leaves out
        same = len(att) > 1 and [o[0] for o in att] == [o[0] for o in intel] and f.att.startswith(("enter", "extrq", "insertq"))
        att = att if same else att[::-1]
        if not intel:
            intel = [(PLACES.index("fixed"), "")] * len(att)
        # In AT&T's words the rounding of a conversion from a register stands behind that
        swapped = [o[0] for o in att] != [o[0] for o in intel] and len(att) > 1
        if swapped:
            att[-1], att[-2] = att[-2], att[-1]
        ops = [(PLACES.index("flags"), 0)] if any(PLACES[o[0]] == "flags" for o in f.operands[0]) else []
        assert [o[0] for o in att] == [o[0] for o in intel], (f, att, intel)
        for a, b in zip(att, intel):
            ops.append((a[0], fixed.setdefault((a[1], b[1]), len(fixed)) if PLACES[a[0]] == "fixed" else b[1]))
        assert len(ops) <= 5, f
        ops += [(0, 0)] * (5 - len(ops))
        number, cut = special.get(f[:15], (0, 0))
        two = lambda v: [16, 0] if v < 0 else [v >> 4, v & 15]
        # The bytes of each immediate, and how many are shown
        imms = [*(1 + log2(n) + 5 * log2(w) for n, w in zip(f.imms, (8 if f.imms != (2,) else 2,) if any(PLACES[o[0]] == "target" for o in f.operands[0]) else widths.get(f[:15], f.imms))), 0, 0][:2]
        cells = [f.memory + 3 * (0 if f.group < 9 or f.group == 12 else 1 + f.b), f.modrm, *two(f.second), *two(f.tail), f.pp | f.wait << 2, f.size, f.w * 5 + f.l, *two(f.last),
                 (f.att == "jmpabs") << 6 | f.address32 | f.low << 1 | same << 2 | f.evex << 3 | f.vex << 4 | swapped << 5, sum(1 for o in ops if o[0]), *(x for o in ops for x in o), *imms, log2(f.shift), log2(f.times or 1) | (not f.masks) << 3 | f.tells << 4 | (f.masks == 2) << 5,
                 *divmod(names[f.att], 90), *divmod(names[f.intel], 90), number, cut]
        assert len(cells) == ROW and all(0 <= c < 90 for c in cells), (f, cells)
        # The most particular ones are tried first
        rank = (f.tail < 0, f.pp == 0, f.modrm != 10, f.modrm < 2, {1: 0, 3: 1, 2: 2, 0: 3}[f.size], not f.address32)
        for low in range(8 if f.low else 1):
            buckets[f.group * 256 + f.opcode + low].append((rank, "".join(chr(BASE + c) for c in cells)))
    # These have no name of their own, and stand behind the forms that have such a prefix
    for m, code, pp, memory, modrm, told in spoilt():
        cells = [memory, modrm, 16, 0, 16, 0, pp, 0, 5 * ANY + ANY, 16, 0] + [0] * 15 + [int(told)] + [0] * (ROW - 27)
        buckets[m * 256 + code].append(((True, pp == 0, True, True, 4, True), "".join(chr(BASE + c) for c in cells)))
    text = lambda t: '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'
    commit = subprocess.run(["git", "-C", FROM, "log", "-1", "--format=%h"], capture_output=True, text=True).stdout.strip()
    out = ["// What each sequence of bytes is: the forms of all instructions that 64-bit code has.", "//",
           f"// Made by scripts/gen_insns.py from npkasm's table (src/encode/insn_table.npk, commit {commit}) and from gdb's answers. Don't edit",
           "// it; change the script and run it again. A line has the forms of one opcode, " + f"{ROW} characters each, whose values are their codes less {BASE}.",
           "// decode.npk says what stands where.", "", "mod:table;", ""]
    def array(name, comment, values):
        out.append(f"// {comment}")
        out.append(f"pub fixed string[{len(values)}]:{name} = [")
        out.extend(f"    {text(v)}," for v in values[:-1])
        out.append(f"    {text(values[-1])}")
        out.append("];")
    array("FORMS", "By the kind of prefix and the map, 256 for each", ["".join(r for _, r in sorted(buckets[k], key=lambda x: x[0])) for k in range(19 * 256)])
    array("INSN_NAMES", "In the order of the alphabet", list(names))
    array("FIXED_ATT", "Operands that an instruction always has, as AT&T writes them", [a if a[0] in "$(-" or a[:1].isdigit() else "%" + a for a, _ in fixed])
    array("FIXED_INTEL", "The same as Intel writes them; an empty one isn't written", [b for _, b in fixed])
    rows_of = ["" for _ in lists]
    for middle, n in lists.items():
        by = dict(middle)
        rows_of[n] = "|".join(by.get(i, "") for i in range(max(by) + 1))
    array("COMPARISONS", "What stands in the middle of a name by the last byte", rows_of)
    print(f"{len(seen)} forms, {len(names)} names, {len(fixed)} fixed operands", file=sys.stderr)
    return "\n".join(out) + "\n"


ROW = 33

if __name__ == "__main__":
    (ROOT / "src/insn/table.npk").write_text(written(*main()))
