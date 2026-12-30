#!/usr/bin/env python3
"""Gate `proofs` (AT-09): what a solver decides of the contracts (plan doc 05 §8).

The pinned compiler writes down for each function of the contracts what has to hold: its `ensures`, the `requires` of
what it calls, and that no number overflows, no shift goes too far and no index is outside. The pinned Z3 looks for
numbers for which it doesn't; `unsat` says that there are none.

Then each contract is changed, and the code is, one at a time. A proof that still went through would prove nothing.

The functions that only move bits aren't here, for Z3 can't settle shifts by a variable amount among whole numbers.
tests/contracts/contracts.npk runs those over all that they can be given.
"""
import collections
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import tomllib

import turns

ROOT = pathlib.Path(__file__).resolve().parent.parent
X64, DWARF, LINUX = (f"src/contracts/{n}_spec.npk" for n in ("x64", "dwarf", "linux"))
# For each function how many statements of each kind there are at least. One that's assumed at its entry isn't proved
# there, but wherever it's called.
DUE = {
    "x64_spec.user_word": dict(ensures=5, bounds=1), "x64_spec.reg_from_dwarf": dict(ensures=15, bounds=2, overflow=10), "x64_spec.reg_from_insn": dict(ensures=1, bounds=1),
    "x64_spec.x_part": dict(overflow=3), "x64_spec.x_place": dict(requires=6, overflow=8), "x64_spec.watchable": {"div-zero": 1},
    "dwarf_spec.uleb": dict(ensures=2, bounds=1, overflow=1), "dwarf_spec.with_sign": {"overflow": 2, "shift-range": 2},
    "dwarf_spec.uleb_byte": {"overflow": 1, "shift-range": 1}, "dwarf_spec.line_step": {"ensures": 1, "overflow": 2, "div-zero": 1},
    "linux_spec.status_of": {"shift-range": 0},
}
# (file, function, what's there, what's put in its place). Each has to be refused.
CHANGES = [
    # the statements
    (X64, "user_word", "result < 27i64) {", "result < 26i64) {"),
    (X64, "user_word", "ensures (result >= 0i64 - 1i64", "ensures (result >= 0i64"),
    (X64, "reg_from_dwarf", "result < REG_COUNT) {", "result < FS_BASE) {"),
    (X64, "reg_from_insn", "result < 16i64) {", "result < 15i64) {"),
    (X64, "x_part", "&& n < 32i64 &&", "&& n < 9223372036854775807i64 &&"),
    (X64, "x_place", "x.zmm_high <= 65536i64", "x.zmm_high <= 65537i64"),
    (DWARF, "uleb", "result.len <= have) {", "result.len < have) {"),
    (DWARF, "with_sign", "n.len <= LEB_MOST) {", "n.len <= LEB_MOST) ensures result >= 0i64 {"),
    (DWARF, "uleb_byte", "requires i < 10u64 {", "requires i <= ~0u64 {"),
    (DWARF, "line_step", "&& line_range >= 1i64", "&& line_range >= 0i64"),
    (DWARF, "line_step", "result.address <= 254i64", "result.address <= 253i64"),
    (DWARF, "line_step", "result.line < line_base + line_range)", "result.line < (line_base + line_range) - 1i64)"),
    (DWARF, "line_step", "opcode_base >= 1i64", "opcode_base >= 0i64"),
    # and the code
    (X64, "user_word", "if (word >= 0i64 && word < 27i64)", "if (word >= 0i64 && word < 28i64)"),
    (X64, "user_word", "if (reg >= 0i64 && reg < 24i64)", "if (reg >= 0i64 && reg < 25i64)"),
    (X64, "reg_from_dwarf", "if (d < 17i64)", "if (d < 18i64)"),
    (X64, "reg_from_dwarf", "FROM_DWARF_49[d - 49i64]", "FROM_DWARF_49[d - 48i64]"),
    (X64, "reg_from_dwarf", "pass K0 + (d - 118i64);", "pass PKRU + (d - 118i64);"),
    (X64, "reg_from_insn", "r >= 0i64 && r < 16i64", "r >= 0i64 && r < 17i64"),
    (X64, "x_place", "if (reg < ZMM0H + 16i64) {", "if (reg < ZMM0H - 16i64) {"),
    (X64, "x_place", "if (reg < ST0 || reg > PKRU)", "if (reg > PKRU)"),
    (X64, "watchable", "if (len != 1u64 && len != 2u64 && len != 4u64 && len != 8u64) { pass false; }", ""),
    (DWARF, "uleb", "in 0i64...10i64)", "in 0i64...11i64)"),
    (DWARF, "uleb", "|| last >= have)", ")"),
    (DWARF, "with_sign", "bits > 63u64)", "bits > 64u64)"),
    (DWARF, "line_step", "line_base + (adjusted % line_range)", "line_base + adjusted"),
    (DWARF, "line_step", "opcode - opcode_base;", "opcode - (opcode_base - 1i64);"),
]
TRAPS = ("RequiresViolated EnsuresViolated IntOverflow OutOfBounds LimitViolated DecreasesViolated ShiftRange DivByZero DivOverflow "
         "HeapOom HeapBadRequest Unreachable WildLeak StackExhausted MachineFault").split()
SMALL = ('mod:small;\n%sfunc:main = int32(cstring[]:_~argv) { exit 0i32; };\n'
         "func:failsafe = int32(Error:e) {\n    pick (e) {\n" + "".join(f"        ({t}) {{ exit 3i32; }},\n" for t in TRAPS) + "        (*) { exit 3i32; }\n    }\n    exit 3i32;\n};\n")
OPTIONS = tomllib.loads((ROOT / ".nitpick/nitpick.toml").read_text())["verify"]["z3-options"] + ["-smt2"]


def fail(what):
    raise SystemExit(f"FAILED: {what}")


def decide(z3, folder, pool, wanted):
    """What Z3 says of the statements of each function in `wanted`: {function: [(kind, line, is it assumed, answer)]}.

    `folder` has the modules that they're in. The compiler takes some seconds for what's always there, so it runs once.
    """
    # Of a changed module only a mark is imported, for its functions have the names of the others
    uses = "".join(f'use "./{m}.npk".{"{MARK_" + m + "}" if m.startswith("changed") else "*"};\n' for m in sorted({name.split(".")[0] for name in wanted}))
    (folder / "small.npk").write_text(SMALL.replace("%s", uses))
    r = subprocess.run([ROOT / ".nitpick/build/npkc", folder / "small.npk", "-o", folder / "x.ll", "--obligations", folder / "o", "--extra-picky=no-wildx"], capture_output=True, text=True)
    if r.returncode:
        fail(f"npkc ends with {r.returncode}: {r.stderr[-900:]}")
    rows = {(x[0], int(x[1])): x for x in (line.split("\t") for line in (folder / "o/rows.txt").read_text().splitlines())}
    files = {}
    for line in (folder / "o/index.txt").read_text().splitlines():
        number, name = line.split("\t")[:2]
        files[name.strip('@"').removeprefix("npk.").removesuffix(".body")] = number

    def ask(name):
        if name not in files:
            return []
        file = folder / "o" / f"{files[name]}.smt2"
        text = file.read_text()
        # `; o3 ensures DIGEST 12:5`, and one answer for each that the compiler hasn't decided itself
        asked = [(int(n), kind, place) for n, kind, place, more in re.findall(r"(?m)^; o(\d+) (\S+) \S+ (\S+)(.*)$", text) if "checker" not in more]
        with turns.turn():
            r = subprocess.run([z3, *OPTIONS, file], capture_output=True, text=True, env={}, timeout=60)
        answers = r.stdout.split()
        if r.returncode or not len(answers) == len(asked) == text.count("(check-sat)"):
            fail(f"{name}: {len(asked)} questions, and Z3 says {r.stdout[:300]!r}")
        return [(kind, place, kind == "requires" and rows[files[name], n][7] == "guard", a) for (n, kind, place), a in zip(asked, answers)]

    return dict(zip(wanted, pool.map(ask, wanted)))


def open_ones(said, due):
    """What isn't proved, and what's missing."""
    bad = [f"{name}: {kind} at {place}: {a}" for name, rows in said.items() for kind, place, assumed, a in rows if a != "unsat" and not assumed]
    for name, kinds in due.items():
        have = collections.Counter(kind for kind, _, assumed, _ in said.get(name, []) if not assumed)
        bad += [f"{name}: {have[kind]} statements `{kind}`, and at least {n} are due" for kind, n in kinds.items() if have[kind] < n]
    return bad


def changed(number, path, name, there, instead):
    """The module's text with one change in one function, under a name of its own."""
    module = f"changed{number}"
    text = (ROOT / path).read_text()
    start = text.index(f"func:{name} = ")
    end = text.index("\n};\n", start)
    if there not in text[start:end]:
        return module, None
    text = text[:start] + text[start:end].replace(there, instead, 1) + text[end:]
    return module, re.sub(r"(?m)^mod:\w+;", f"mod:{module};\npub fixed int64:MARK_{module} = 0i64;", text, count=1)


def main():
    z3 = subprocess.run([ROOT / "scripts/z3.sh"], capture_output=True, text=True)
    if z3.returncode:
        fail(z3.stderr)
    z3 = z3.stdout.strip()
    with tempfile.TemporaryDirectory(prefix="npkdebug-proofs-") as d, concurrent.futures.ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        folder = pathlib.Path(d)
        for f in (X64, DWARF, LINUX):
            (folder / pathlib.Path(f).name).write_text((ROOT / f).read_text())
        whose = []
        for number, (path, name, there, instead) in enumerate(CHANGES):
            module, text = changed(number, path, name, there, instead)
            whose.append(f"{module}.{name}" if text else None)
            if text:
                (folder / f"{module}.npk").write_text(text)
        said = decide(z3, folder, pool, [*DUE, *filter(None, whose)])
    ours = {name: said[name] for name in DUE}
    bad = open_ones(ours, DUE)
    for full, (_, name, there, instead) in zip(whose, CHANGES):
        if full is None:
            bad.append(f"{name}: the change {there!r} has no place there")
        # refused by an example, and not for want of time
        elif not any(x.endswith(": sat") for x in open_ones({full: said[full]}, {})):
            bad.append(f"{name}: {there!r} as {instead!r} is still proved: {said[full]}")
    proved = sum(not assumed for rows in ours.values() for _, _, assumed, _ in rows)
    print("\n".join(bad) or f"{proved} statements about {len(DUE)} functions are proved, and each of {len(CHANGES)} changes is refused")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
