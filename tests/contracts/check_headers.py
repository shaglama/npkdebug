#!/usr/bin/env python3
"""Gate `contracts` (AT-06): the numbers in src/contracts are those of the rest of the world.

- elf_spec.npk and linux_spec.npk: each constant is compared with the C headers.
- dwarf_spec.npk: llvm-dwarfdump gives the name of each tag, attribute, form, operation, encoding, language and rule,
  and readelf that of some operations and rules that LLVM doesn't know. For the families in UNASKED they have no way
  to show a name; they're from the standard, and are counted as such.
- x64_spec.npk: tests/contracts/contracts.npk prints what it says of each register. The numbers and names are compared
  with gdb, the places with <sys/user.h> and with what the processor says of itself, DWARF's counting with
  readelf, and that of instructions with objdump.

gdb shows only the registers of the machine that it runs on. So it's asked for the machine's description, gets back one
with everything that's missing there, and numbers the registers of that.

The program is built at -O0 and at -O2, checks its own part, and has to print the same both times.
"""
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/cases"))
import run  # noqa: E402

LLVM = pathlib.Path(os.environ.get("LLVM_BIN", "/usr/lib/llvm-20/bin"))
bad = []


def out_of(words, may_fail=False, **more):
    r = subprocess.run([str(w) for w in words], capture_output=True, text=True, **more)
    if r.returncode and not may_fail:
        raise SystemExit(f"{words[0]} ends with {r.returncode}: {r.stdout[-500:]}{r.stderr[-1500:]}")
    return r.stdout


def constants(name):
    """Name and value of each `pub fixed` number of a file."""
    found = {}
    for m in re.finditer(r"^pub fixed u?int64:(\w+)\s*= (.*?);", (ROOT / "src/contracts" / name).read_text(), re.M):
        text = re.sub(r"\b0([0-9A-F]+)hexu64", r"0x\1", m[2])
        text = re.sub(r"\b(\d+)[iu]64", r"\1", text)
        if m[1] in found:
            bad.append(f"{name}: {m[1]} is there twice")
        if re.fullmatch(r"[0-9a-fx -]+", text, re.I):
            found[m[1]] = eval(text)  # digits and a minus
    return found


# --- the C headers -----------------------------------------------------------------------------------------------

HEADERS = "elf.h sys/ptrace.h sys/wait.h signal.h sys/personality.h sys/prctl.h errno.h sys/user.h cpuid.h stddef.h stdio.h".split()
OTHER = {"WALL": "__WALL", "ELF_MAGIC": "0x464C457F", "EHDR_LEN": "sizeof(Elf64_Ehdr)", "PHDR_LEN": "sizeof(Elf64_Phdr)", "SHDR_LEN": "sizeof(Elf64_Shdr)",
         "SYM_LEN": "sizeof(Elf64_Sym)", "DYN_LEN": "sizeof(Elf64_Dyn)", "NHDR_LEN": "sizeof(Elf64_Nhdr)"}
FLOATS = dict(fctrl="cwd", fstat="swd", ftag="ftw", fop="fop", fioff="rip", fooff="rdp", mxcsr="mxcsr", **{f"st{n}": f"st_space[{4 * n}]" for n in range(8)}, **{f"xmm{n}": f"xmm_space[{4 * n}]" for n in range(16)})
USER = "rax rbx rcx rdx rsi rdi rbp rsp r8 r9 r10 r11 r12 r13 r14 r15 rip eflags cs ss ds es fs gs fs_base gs_base orig_rax".split()


def ask_c(folder):
    names = {n: v for f in ("elf_spec.npk", "linux_spec.npk") for n, v in constants(f).items()}
    lines = [f'printf("const {n} %lld\\n", (long long)({OTHER.get(n, re.sub("^AUX_", "AT_", n))}));' for n in names]
    lines += [f'printf("user {n} %zu\\n", offsetof(struct user_regs_struct, {n}) / 8);' for n in USER]
    lines += [f'printf("float {n} %zu\\n", offsetof(struct user_fpregs_struct, {f}));' for n, f in FLOATS.items()]
    lines += ['printf("user_regs %zu debug_regs %zu\\n", sizeof(struct user_regs_struct), offsetof(struct user, u_debugreg));',
              'unsigned a, b, c, d; for (int i = 2; i < 10; i++) { a = b = 0; __get_cpuid_count(13, i, &a, &b, &c, &d); printf("part %d %u %u\\n", i, b, a); }']
    source = pathlib.Path(folder, "ask.c")
    source.write_text("#define _GNU_SOURCE\n" + "".join(f"#include <{h}>\n" for h in HEADERS) + "int main(void) {\n" + "\n".join(lines) + "\nreturn 0; }\n")
    out_of(["gcc", "-w", source, "-o", f"{folder}/ask"])
    told = [line.split() for line in out_of([f"{folder}/ask"]).splitlines()]
    values = {t[1]: int(t[2]) for t in told if t[0] == "const"}
    for n, v in names.items():
        if values[n] != v:
            bad.append(f"{n} is {v}, and the C headers say {values[n]}")
    parts = {int(t[1]): (int(t[2]), int(t[3])) for t in told if t[0] == "part"}
    return dict(count=len(names), user={t[1]: int(t[2]) for t in told if t[0] == "user"}, floats={t[1]: int(t[2]) for t in told if t[0] == "float"},
                sizes=next(" ".join(t) for t in told if t[0] == "user_regs"), parts=parts)


# --- DWARF ----------------------------------------------------------------------------------------------------------

UNASKED = ("UT", "LNS", "LNE", "LNCT", "RLE", "LLE", "MACRO", "IDX", "INL", "EH_PE")
UNHEARD = {"OP_XDEREF_TYPE"}                                       # neither of the two knows it
FOR_READELF = {"CFA_GNU_NEGATIVE_OFFSET_EXTENDED"}                # LLVM stops when it meets that


def uleb(n):
    out = []
    while True:
        n, low = n >> 7, n & 127
        out.append(low | (128 if n else 0))
        if not n:
            return out


def dump(folder, name, text, *options):
    path = pathlib.Path(folder, name + ".s")
    path.write_text(text)
    out_of(["gcc", "-c", path, "-o", path.with_suffix(".o")])
    # It gives each rule's name, and an exit code of 1 for frames that make no sense as a whole, as ours don't.
    return out_of([LLVM / "llvm-dwarfdump", *options, path.with_suffix(".o")], may_fail="--eh-frame" in options)


def as_bytes(values):
    return ".byte " + ",".join(map(str, values)) + "\n"


def ask_dwarfdump(folder):
    ours = {k: v for k, v in constants("dwarf_spec.npk").items() if k != "LEB_MOST"}
    family = {k: next(p for p in ("TAG", "AT", "FORM", "OP", "ATE", "LANG", "CFA", *UNASKED) if k.startswith(p + "_")) for k in ours}
    by = {f: [k for k in ours if family[k] == f and k not in UNHEARD | FOR_READELF] for f in set(family.values())}
    # A table of abbreviations with one row for each tag, attribute and form, then entries with one value each.
    rows, abbrevs = [], []
    for key in by["TAG"] + by["AT"] + by["FORM"]:
        rows.append(key)
        tag, attribute, form = ours[key] if family[key] == "TAG" else 0x34, ours[key] if family[key] == "AT" else 3, ours[key] if family[key] == "FORM" else 0x0B
        abbrevs += uleb(len(rows)) + uleb(tag) + [0] + uleb(attribute) + uleb(form) + ([0] if form == 0x21 else []) + [0, 0]
    unit, entry = len(rows) + 1, len(rows) + 2
    abbrevs += uleb(unit) + uleb(0x11) + [1, 0, 0]
    abbrevs += uleb(entry) + uleb(0x34) + [0] + uleb(2) + uleb(0x18) + uleb(0x3E) + [0x0B] + uleb(0x13) + [0x05, 0, 0, 0]
    entries, asked = uleb(unit), []
    values = by["OP"] + by["ATE"] + by["LANG"]
    for key in values:
        op, encoding, language = (ours[key] if family[key] == f else 0x96 if f == "OP" else 1 for f in ("OP", "ATE", "LANG"))
        entries += uleb(entry) + uleb(12) + [op] + [0] * 11 + [encoding, language & 255, language >> 8]
        asked.append(key)
    text = '.section .debug_abbrev,"",@progbits\n' + as_bytes(abbrevs) + '.section .debug_info,"",@progbits\n.long 2f-1f\n1: .short 5\n.byte 1,8\n.long 0\n' + as_bytes(entries + [0]) + "2:\n"
    said = dump(folder, "info", text, "--debug-abbrev", "--debug-info")
    table = re.findall(r"^\[\d+\] (\S+)\s+DW_CHILDREN_\w+\n\t(\S+)\s+(\S+)", said, re.M)
    told = {key: row[("TAG", "AT", "FORM").index(family[key])] for key, row in zip(rows, table)}
    for key, (op, encoding, language) in zip(asked, re.findall(r"DW_AT_location\s+\((.*?)\)?\n\s+DW_AT_encoding\s+\((.*?)\)\n\s+DW_AT_language\s+\((.*?)\)", said)):
        told[key] = {"OP": re.split(r"[ ,()]", op)[0], "ATE": encoding, "LANG": language}[family[key]]
    # A frame for each rule. What's behind it are zeros, which are DW_CFA_nop.
    frames = "".join(f"f{i}: .cfi_startproc\n.cfi_escape 0xa\n.cfi_escape {ours[key]},0,0,0,0,0,0,0,0,0\nnop\n.cfi_endproc\n" for i, key in enumerate(by["CFA"]))
    parts = dump(folder, "frames", ".text\n" + frames, "--eh-frame").split(" FDE ")[1:]
    for key, part in zip(by["CFA"], parts):
        rules = re.findall(r"DW_CFA_\w+", part)
        told[key] = rules[1] if len(rules) > 1 else "nothing"
    # The second opinion, for what LLVM couldn't name
    left = [k for k in by["OP"] if told.get(k, "<").startswith("<")]
    entries = [1] + sum(([2, 12, ours[k]] + [0] * 11 for k in left), []) + [0]
    path = pathlib.Path(folder, "second.s")
    path.write_text('.section .debug_abbrev,"",@progbits\n' + as_bytes([1, 0x11, 1, 0, 0, 2, 0x34, 0, 2, 0x18, 0, 0, 0])
                    + '.section .debug_info,"",@progbits\n.long 2f-1f\n1: .short 5\n.byte 1,8\n.long 0\n' + as_bytes(entries) + "2:\n.text\n"
                    + "".join(f"g{n}: .cfi_startproc\n.cfi_escape 5,{n},1\nnop\n.cfi_endproc\n" for n in range(126))
                    + "".join(f"h{n}: .cfi_startproc\n.cfi_escape {ours[k]},3,1\nnop\n.cfi_endproc\n" for n, k in enumerate(FOR_READELF)))
    out_of(["gcc", "-c", path, "-o", path.with_suffix(".o")])
    said = out_of(["readelf", "-wi", path.with_suffix(".o")])
    told |= {k: name for k, name in zip(left, re.findall(r"DW_AT_location .*?\((DW_OP_\w+|\()", said))}
    said = out_of(["readelf", "-wf", path.with_suffix(".o")]).split(" FDE ")[1:]
    # Which register has which number
    registers = [(re.search(r"DW_CFA_offset_extended: r\d+ \(([\w.]+)\)", part) or [0, "none"])[1].replace(".", "_") for part in said[:126]]
    told |= {k: (re.search(r"DW_CFA_\w+", part) or ["nothing"])[0] for k, part in zip(FOR_READELF, said[126:])}
    count = 0
    for key in ours:
        if family[key] in UNASKED or key in UNHEARD:
            continue
        name = told.get(key, "nothing")
        count += 1
        if name.upper() != "DW_" + key:
            bad.append(f"{key} is {ours[key]:#x}, and the tools call that {name}")
    return dict(count=count, unasked=len(ours) - count, registers=registers)


# --- the registers -------------------------------------------------------------------------------------------------------


# What a processor can have beyond the first ones: feature, then registers with their bits and types
FEATURES = {
    "avx": [(f"ymm{n}h", 128, "uint128") for n in range(16)],
    "avx512": [(f"k{n}", 64, "uint64") for n in range(8)] + [(f"zmm{n}h", 256, "two") for n in range(32)]
    + [(f"{r}", 128, "uint128") for n in range(16, 32) for r in (f"xmm{n}", f"ymm{n}h")],
    "pkeys": [("pkru", 32, "uint32")],
    "pl3_ssp": [("pl3_ssp", 64, "data_ptr")],
}
OWN_SET = {"pl3_ssp"}         # neither in user_regs_struct nor in the area of XSAVE

# The parts of XSAVE's area behind the old 512 bytes: number for `cpuid`, size, and for each of its registers the
# place in it and the length. The order is that of the arguments of contracts.npk.
PARTS = {
    2: (256, {f"ymm{n}h": (16 * n, 16) for n in range(16)}),
    5: (64, {f"k{n}": (8 * n, 8) for n in range(8)}),
    6: (512, {f"zmm{n}h": (32 * n, 32) for n in range(16)}),
    7: (1024, {f"{r}": (64 * (n - 16) + more, size) for n in range(16, 32) for r, more, size in ((f"xmm{n}", 0, 16), (f"ymm{n}h", 16, 16), (f"zmm{n}h", 32, 32))}),
    9: (8, {"pkru": (0, 4)}),
}
# Processors that have less, or put it somewhere else. The program is told the layout, so all can be tried anywhere.
OTHER_LAYOUTS = [(0, 0, 0, 0, 0), (576, 0, 0, 0, 0), (576, 0, 0, 0, 832), (576, 1088, 1152, 1664, 0), (576, 832, 896, 1408, 2432)]


def ask_gdb(folder, without=()):
    pathlib.Path(folder, "one.s").write_text(".globl _start\n_start: nop\nnop\n")
    out_of(["gcc", "-nostdlib", "-static", f"{folder}/one.s", "-o", f"{folder}/one"])
    gdb = [*run.GDB, "-q", "-nx", "-batch"]
    said = out_of([*gdb, "-ex", "starti", "-ex", "maint print xml-tdesc", f"{folder}/one"])
    machine = said[said.index("<?xml"):]
    for name in without:                                    # to try what a smaller machine would give
        machine = re.sub(rf'  <feature name="org.gnu.gdb.i386.{name}">.*?</feature>\n', "", machine, flags=re.S)
    more = "".join(f'<feature name="org.gnu.gdb.i386.{name}"><vector id="two" type="uint128" count="2"/>'
                   + "".join(f'<reg name="{r}" bitsize="{bits}" type="{kind}"/>' for r, bits, kind in registers) + "</feature>\n"
                   for name, registers in FEATURES.items() if f"i386.{name}\"" not in machine)
    pathlib.Path(folder, "all.xml").write_text(machine.replace("</target>", more + "</target>"))
    said = out_of([*gdb, "-ex", f"set tdesc filename {folder}/all.xml", "-ex", "maint print registers"])
    rows = [line.split() for line in said.splitlines()]
    return {int(r[1]): (r[0], int(r[4])) for r in rows if len(r) > 5 and r[1].isdigit() and r[4].isdigit() and int(r[1]) < 156 and int(r[4])}


def ask_objdump(folder):
    """The names of registers 0 to 15 in an instruction: mov %rax, REGISTER."""
    path = pathlib.Path(folder, "sixteen.s")
    path.write_text("".join(as_bytes([0x48 | n >> 3, 0x89, 0xC0 | n & 7]) for n in range(16)))
    out_of(["gcc", "-c", path, "-o", path.with_suffix(".o")])
    return re.findall(r"mov\s+%rax,%(\w+)", out_of(["objdump", "-d", path.with_suffix(".o")]))


def compile_ours(level):
    out_of([ROOT / "scripts/build.sh", level, "tests/contracts/contracts.npk", f"build/contracts{level}"], cwd=ROOT, env=dict(os.environ, LLVM_BIN=str(LLVM)))


def ours(layout):
    """What contracts.npk prints for a processor with this layout, and its registers by number."""
    said = [out_of([ROOT / f"build/contracts{level}", *layout]) for level in ("-O0", "-O2")]
    if said[0] != said[1]:
        bad.append("contracts.npk says something else at -O2 than at -O0")
    return said[1], {int(m[1]): dict(user=int(m[2]), at=int(m[3]), len=int(m[4]), name=m[5]) for m in re.finditer(r"^reg (\d+) user (-?\d+) at (\d+) len (\d+) name (\w*)$", said[1], re.M)}


def check_places(layout, regs, number, c):
    """Each register is where this layout has it, or nowhere if it has none."""
    due = {name: (part + at, size) if part else (0, 0) for part, (_, registers) in zip(layout, PARTS.values()) for name, (at, size) in registers.items()}
    for name, place in due.items():
        got = regs[number[name]]
        if (got["at"], got["len"]) != place:
            bad.append(f"with the layout {layout}, {name} is said to be at {got['at']} with {got['len']} bytes, and it's at {place[0]} with {place[1]}")
    for name, at in c["floats"].items():
        if regs[number[name]]["at"] != at:
            bad.append(f"{name} is at {at} of user_fpregs_struct, and at {regs[number[name]]['at']} here")
    for name, got in ((r["name"], r) for r in regs.values() if r["name"]):
        if got["user"] < 0 and not got["len"] and name not in OWN_SET and name not in due:
            bad.append(f"nothing says where {name} is")


def check_registers(c, dwarf, gdb, insns):
    layout = [c["parts"][part][0] for part in PARTS]
    said, regs = ours(layout)
    if len(regs) != 156:
        raise SystemExit(f"contracts.npk names {len(regs)} registers, and there are 156")
    number = {r["name"]: n for n, r in regs.items() if r["name"]}
    if set(number) != {name for name, _ in gdb.values()}:
        raise SystemExit(f"only here or only for gdb: {sorted(set(number) ^ {name for name, _ in gdb.values()})}")
    for n, (name, size) in gdb.items():
        if regs[n]["name"] != name:
            bad.append(f"register {n} is {name} for gdb, and {regs[n]['name']!r} here")
        elif regs[n]["len"] > size:
            bad.append(f"{name} has {size} bytes for gdb, and {regs[n]['len']} here")
    for name, word in c["user"].items():
        if regs[number[name]]["user"] != word:
            bad.append(f"{name} is word {word} of user_regs_struct, and {regs[number[name]]['user']} here")
    if sum(r["user"] >= 0 for r in regs.values()) != len(c["user"]):
        bad.append("a register is said to be in user_regs_struct, and it isn't")
    for part, (size, _) in PARTS.items():
        if c["parts"][part][0] and c["parts"][part][1] != size:
            bad.append(f"part {part} of the XSAVE area has {c['parts'][part][1]} bytes on this processor, and {size} here")
    check_places(layout, regs, number, c)
    for other in OTHER_LAYOUTS:
        check_places(other, ours(other)[1], number, c)
    if c["sizes"] not in said:
        bad.append(f"<sys/user.h> says {c['sizes']}")
    # In the ways of counting of DWARF and of instructions
    mine = {int(m[1]): int(m[2]) for m in re.finditer(r"^dwarf (\d+) reg (-?\d+)$", said, re.M)}
    same = {"rflags": "eflags", "fcw": "fctrl", "fsw": "fstat"}
    for n, name in enumerate(dwarf):
        name = re.sub(r"^mm(\d)$", r"st\1", same.get(name, name))
        if name in number and mine[n] != number[name]:
            bad.append(f"DWARF's register {n} is {name}, and here it's {regs[mine[n]]['name'] if mine[n] >= 0 else 'none'}")
        elif name not in number and mine[n] >= 0:
            bad.append(f"DWARF's register {n} is {regs[mine[n]]['name']} here, and readelf says {name}")
    mine = {int(m[1]): int(m[2]) for m in re.finditer(r"^insn (\d+) reg (\d+)$", said, re.M)}
    for n, name in enumerate(insns):
        if regs[mine[n]]["name"] != name:
            bad.append(f"register {n} of an instruction is {name}, and here it's {regs[mine[n]]['name']}")
    if len(insns) != 16 or len(gdb) != 150 or sum(name in number for name in dwarf) < 50:
        bad.append("a source of the registers' names says too little")
    return layout, len(gdb)


def main():
    with tempfile.TemporaryDirectory(prefix="npkdebug-contracts-") as folder, concurrent.futures.ThreadPoolExecutor() as pool:
        jobs = [pool.submit(f, folder) for f in (ask_c, ask_dwarfdump, ask_gdb, ask_objdump)]
        list(pool.map(compile_ours, ("-O0", "-O2")))
        c, dwarf, gdb, insns = (job.result() for job in jobs)
        layout, known = check_registers(c, dwarf["registers"], gdb, insns)
    print("\n".join(bad) or f"{c['count']} constants are those of the C headers, {dwarf['count']} those of llvm-dwarfdump and readelf, and {dwarf['unasked']} more are the standard's; "
          f"{known} registers are where gdb, the headers and this processor have them, and on {len(OTHER_LAYOUTS)} others (XSAVE here: {', '.join(map(str, layout))})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
