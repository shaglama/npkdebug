#!/usr/bin/env python3
"""Gate `planted` (AT-10): each of these faults in the source is found by the gate that's named for it.

    tests/planted.py [--few] [WORD...]

Each runs in a copy of the repository of its own, which shares the compiler and the compiled programs of the tests. With
--few only those marked so are tried: one for each part, for a push and for GitHub. A WORD picks those with it in their
file or their gate. Every package adds at least five for what it wrote (plan doc 06 §5.4).
"""
import concurrent.futures
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402

OURS = "scripts/build.sh -O2 src/npkdebug.npk build/npkdebug >/dev/null && "
GATES = {
    "seed": "tests/at01_seed.sh",
    "contracts": "tests/contracts/check_headers.py",
    "plan": "python3 tests/check_plan.py",
    "io": "tests/units/run.py io",
    "live": "tests/units/run.py live",
    "lines": "tests/units/run.py lines",
    "patterns": "tests/units/run.py patterns",
    "index": "tests/units/run.py index",
    "entries": "tests/units/run.py entries",
    "unpack": "tests/units/run.py unpack",
    "terminal": OURS + "tests/terminal.py",
    "symbols": OURS + "tests/symbols.py",
    "commands": OURS + "tests/commands.py",
    "thin": OURS + "tests/cases/run.py --pending tests/cases/pending.txt thin",
}
FEW = True
# file, what's there, what's put in its place, the gate, and whether it's one of the few
PLANTED = [
    # WP-01
    ("src/contracts/x64_spec.npk", "TRAP = 204u64", "TRAP = 205u64", "seed", FEW),
    ("src/contracts/dwarf_spec.npk", "c < 2u8) { last = i; }", "c < 4u8) { last = i; }", "seed"),
    ("src/contracts/x64_spec.npk", "if (len == 8u64) { code = 2u64; }", "", "contracts"),
    ("src/contracts/x64_spec.npk", "at: 32i64 + ((reg - ST0) * 16i64)", "at: 32i64 + ((reg - ST0) * 10i64)", "contracts"),
    ("src/contracts/linux_spec.npk", "SIGTRAP | 128i64", "SIGTRAP | 64i64", "contracts", FEW),
    ("src/contracts/session.npk", "    drop list_push(@s.stops, raw no_stop());\n", "", "contracts"),
    ("src/contracts/diag_catalog.npk", '"NPKDEBUG-FILE-003", severity: Severity.Warning', '"NPKDEBUG-FILE-003", severity: Severity.Error', "plan"),
    # WP-02
    ("src/io/errors.npk", "is (n < 0i64) : 0i64 - n : n", "n", "io", FEW),
    ("src/io/calls.npk", "sys(NR_RENAME, a.value.ptr, b.value.ptr)", "sys(NR_RENAME, b.value.ptr, a.value.ptr)", "io"),
    ("src/io/region.npk", "len: f.size }, len: f.size, mapped", "len: f.size }, len: f.size - 1i64, mapped", "io"),
    ("src/io/bytes.npk", "n > (r.ends - r.at)) {", "n > r.ends) {", "io", FEW),
    ("src/io/bytes.npk", "r.at = i + 1i64;", "r.at = i;", "io"),
    ("src/io/text.npk", "int64:last = s.len - p.len;", "int64:last = (s.len - p.len) - 1i64;", "io"),
    ("src/io/text.npk", "87u8 + x;", "86u8 + x;", "io"),
    ("src/io/paths.npk", 'if (b.len > base && !(raw same(last, "..")))', "if (b.len > base)", "io"),
    ("src/io/names.npk", "(t.used * 2i64) > t.slots.count", "t.used > (t.slots.count * 2i64)", "io"),
    # WP-03
    ("src/live/start.npk", "r = raw k_prctl(PR_SET_PDEATHSIG, 0i64);", "r = 0i64;", "live", FEW),
    ("src/live/start.npk", "r = raw k_ptrace(PTRACE_SINGLESTEP, process, 0i64, 0i64);", "r = 0i64 - 1i64;", "live"),
    ("src/live/start.npk", "drop put_byte(@b, 92u8); }", "}", "live"),
    ("src/live/memory.npk", "    if (file < 0i64) { pass 0i64; }\n    drop forget_memory(l);\n", "    if (file < 0i64) { pass 0i64; }\n", "live"),
    ("src/live/registers.npk", "if (s.changed_wide && r >= 0i64)", "if (false && r >= 0i64)", "live"),
    ("src/live/registers.npk", "(raw get64(s.held, WIDE_AT + X_COMPONENTS_AT)) | which);\n    } else", "raw get64(s.held, WIDE_AT + X_COMPONENTS_AT));\n    } else", "live"),
    ("src/live/processor.npk", "[2u64, 5u64, 6u64, 7u64, 9u64]", "[5u64, 2u64, 6u64, 7u64, 9u64]", "live"),
    ("src/live/traps.npk", "if (!(raw write_byte(l, process, at, 204u8)))", "if (!(raw write_byte(l, process, at, 144u8)))", "live", FEW),
    ("src/target/target.npk", "row.exit_code = status.code; }", "row.exit_code = 0i64; }", "live"),
    # WP-04
    ("src/cmd/running.npk", "== 0E5894855hexu32) { p = p + 4i64; }", "== 0E5894855hexu32) { p = p + 3i64; }", "thin", FEW),
    ("src/cmd/running.npk", "how.code =>! uint64, 8u64, 2i64)", "how.code =>! uint64, 8u64, 1i64)", "thin"),
    ("src/cmd/running.npk", "                drop set_traps(d, false);\n", "", "thin"),
    ("src/cmd/running.npk", "t.number != (n.value =>! int64)", "n.value == 0u64", "thin"),
    ("src/driver/cli.npk", "early: raw begins(key, \"i\"), text: move(value) });\n        } else if", "early: true, text: \"\" });\n        } else if", "thin"),
    # WP-06
    ("src/cmd/table.npk", "if (last.len == word.len) { pass id; }", "", "commands"),
    ("src/cmd/table.npk", "MOST_CHOICES = 95i64", "MOST_CHOICES = 40i64", "commands"),
    ("src/cmd/interp.npk", "if (bad) {\n            if (l.kind == LineKind.EndOfFile) { drop in_file(d, l.file, l.number); }\n            continue;", "if (bad) {\n            continue;", "commands", FEW),
    ("src/cmd/settings.npk", "if (how == 2i64) { drop keep(d, id, \"unlimited\", NO_LIMIT); pass NIL; }", "", "commands"),
    ("src/cmd/plain.npk", "pass v & 255i64;", "pass v & 63i64;", "commands"),
    ("src/cmd/complete.npk", "if (raw less(x, word)) { lo = mid + 1i64; } else { hi = mid; }", "lo = mid + 1i64;", "commands"),
    ("src/cmd/line_editor.npk", "if (all > 0i64 && (all % e.columns) == 0i64) { drop put(@e.out, \"\\r\\n\"); }", "", "terminal", FEW),
    ("src/cmd/line_editor.npk", "else if (to <= e.at && from_ < e.at) { e.killed = string_concat(gone, e.killed); }", "", "terminal"),
    ("src/cmd/line_editor.npk", "is (p == place) : at : s.len)", "s.len)", "terminal"),
    ("src/cmd/terminal.npk", "if (c == 68i64) { pass is (with_other) : KEY_WORD_LEFT : KEY_LEFT; }", "if (c == 68i64) { pass KEY_LEFT; }", "terminal"),
    ("src/cmd/help_texts.npk", "    \"kill\\x01", "    \"kil\\x01", "plan"),
    # WP-07
    ("src/image/symbols.npk", "pass at - s.symbols[k].address < s.symbols[k].size;", "pass at - s.symbols[k].address <= s.symbols[k].size;", "symbols", FEW),
    ("src/image/symbols.npk", "if (raw holds(s, other, at)) { pass SymbolId{ i: other }; }", "", "symbols"),
    ("src/image/symbols.npk", "(raw less(best_name, n))", "(raw less(n, best_name))", "symbols"),
    ("src/image/symbols.npk", "shift = (first_bit + (k * 11i64))", "shift = (first_bit + (k * 10i64))", "symbols"),
    ("src/image/jumps.npk", "+% 6u64)", "+% 5u64)", "symbols"),
    ("src/image/separate.npk", "0EDB88320hexu32", "0EDB88321hexu32", "symbols"),
    ("src/image/xz.npk", "z.state = is (z.state < 7i64) : 9i64 : 11i64;", "z.state = 9i64;", "unpack", FEW),
    ("src/image/xz.npk", "if (z.rep0 < 0i64 || z.rep0 >= at - first || len > ends - at) { pass false; }", "", "unpack"),
    ("src/image/image.npk", "n + len + ZSTD_ROOM + 64i64", "n + len + 64i64", "unpack"),
    ("src/image/image.npk", "        head = 12i64;\n", "", "unpack"),
    # WP-08
    ("src/dwarf/forms.npk", "raw table_entry(d.addresses, u.addresses_at, i, 8i64)", "raw table_entry(d.addresses, u.addresses_at, i, 4i64)", "entries", FEW),
    ("src/dwarf/forms.npk", "form == FORM_REF_SIG8 || form == FORM_REF_SUP8) { pass 8i64; }", "form == FORM_REF_SUP8) { pass 8i64; }", "entries"),
    ("src/dwarf/units.npk", "if (attribute == AT_SIBLING && form == FORM_REF4) { sibling = len; }", "if (attribute == AT_SIBLING) { sibling = 0i64; }", "entries"),
    ("src/dwarf/units.npk", "else if (n == AT_LOW_PC) { u.low = v.number; }", "", "entries"),
    ("src/dwarf/entries.npk", "if (x.tag == 0u64) { depth = depth - 1i64; }", "if (x.tag == 0u64) { depth = 0i64; }", "entries"),
    ("src/dwarf/ranges.npk", "drop add(out, base +% low, base +% high);", "drop add(out, low, high);", "entries"),
    ("src/dwarf/ranges.npk", "if (low == ~0u64) { base = high; continue; }", "", "entries"),
    # WP-09
    ("src/dwarf/index.npk", "counts = has_code || folded_only;", "counts = has_code;", "index", FEW),
    ("src/dwarf/index.npk", "passed = row < 0i64 || (what == What.Enum && !enum_class);", "passed = row < 0i64;", "index"),
    ("src/dwarf/index.npk", "&& x.from_ > from_) {", ") {", "index"),
    ("src/dwarf/index.npk", "((new_one + 1u64) << 32u64)", "(new_one << 32u64)", "index"),
    ("src/dwarf/index.npk", "if (next > r.at) { r.at = next; } else { drop skip_children(b, @r, @c.kinds, t, @u); }", "r.at = is (next > r.at) : next + 1i64 : r.at;", "index"),
    ("src/dwarf/index_threads.npk", "drop put_int(answers, (k * 64i64) + 32i64, u - first);", "drop put_int(answers, (k * 64i64) + 32i64, (u - first) / 2i64 + 1i64);", "index"),
    ("src/dwarf/index.npk", "if (!fits || (whole && in_row >= 0i64)) { continue; }", "if (fits) { continue; }", "index"),
    # WP-10
    ("src/dwarf/lines.npk", "LineStep:x = raw line_step(255i64,", "LineStep:x = raw line_step(254i64,", "lines", FEW),
    ("src/dwarf/lines.npk", "if (begins != 0u64 &&", "if (", "lines"),
    ("src/dwarf/lines.npk", "file = 1i64;\n            line = 1i64;\n            column = 0u64;", "line = 1i64;\n            column = 0u64;", "lines"),
    ("src/base/pattern.npk", "for (int64:n in (is (least == 0i64) : 1i64 : least)...most)", "for (int64:n in least...most)", "patterns", FEW),
    ("src/base/pattern.npk", "s.a = s.a & ~1024u64; }", "}", "commands"),
    ("src/base/pattern.npk", "holds = left_word && !right_word; }", "holds = !right_word; }", "patterns"),
    ("src/source/spots.npk", "if (o.line == r.line && o.file == r.file && !o.ends && o.statement) { continue; }", "", "commands"),
    ("src/source/spots.npk", "if (next == 0i64 || here_line < next) { next = here_line; }", "next = here_line;", "commands"),
    ("src/source/list.npk", "int64:first = line - (n / 2i64);", "int64:first = line - 5i64;", "commands"),
]


def copied(folder):
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    for name in files:
        if (ROOT / name).exists():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, folder / name)
    for shared in (".nitpick", ".tools"):
        if (ROOT / shared).exists():
            (folder / shared).symlink_to(ROOT / shared)
    shutil.copytree(harness.BUILT, folder / "build/programs")


def plant(fault):
    """What's wrong, or an empty text, and how long it took."""
    path, there, instead, gate = fault[:4]
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="npkdebug-planted-") as d:
        folder = pathlib.Path(d)
        copied(folder)
        subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
        text = (folder / path).read_text()
        if text.count(there) < 1:
            return f"{path}: there's no {there!r} any more", 0
        (folder / path).write_text(text.replace(there, instead, 1))
        r = subprocess.run(["bash", "-c", GATES[gate]], cwd=folder, capture_output=True, text=True, env={"LLVM_BIN": "/usr/lib/llvm-20/bin", **os.environ})
    said = r.stdout + r.stderr
    took = time.monotonic() - began
    if r.returncode == 0:
        return f"{path}: {there!r} as {instead!r} isn't found by {gate}", took
    if "NITPICK-" in said or "can't be compiled" in said:
        return f"{path}: {there!r} as {instead!r} isn't Nitpick:\n{said[-700:]}", took
    return "", took


def main():
    few, words = "--few" in sys.argv, [w for w in sys.argv[1:] if not w.startswith("--")]
    faults = [f for f in PLANTED if (not few or f[4:]) and (not words or any(w in f[0] or w == f[3] for w in words))]
    harness.build_all()
    # Each has several processes of its own
    with concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 3)) as pool:
        said = list(pool.map(plant, faults))
    bad = [wrong for wrong, _ in said if wrong]
    print("\n".join(bad) or f"each of {len(faults)} planted faults is found" + (f", and {len(PLANTED) - len(faults)} more weren't tried" if len(faults) < len(PLANTED) else ""))
    return 1 if bad or not faults else 0


if __name__ == "__main__":
    sys.exit(main())
