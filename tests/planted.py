#!/usr/bin/env python3
"""Gate `planted` (AT-10): each of these faults in the source is found by the gate that's named for it.

    tests/planted.py [--few] [WORD...]

Each runs in a copy of the repository of its own, which shares the compiler and the compiled programs of the tests. With
--few only those marked so are tried: one for each part, for a push and for GitHub. A WORD picks those with it in their
file or their gate. With PLANTED_PART=2/4 in the environment only the second quarter of them is tried, so that machines can
share them. Every package adds at least five for what it wrote (plan doc 06 §5.4).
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

OURS = "scripts/build.sh -O0 src/npkdebug.npk build/npkdebug >/dev/null && "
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
    "commands": OURS + "tests/commands.py names settings lines",
    "talks": OURS + "tests/commands.py talks",
    "calls": OURS + "tests/commands.py calls",
    "threads": OURS + "tests/commands.py threads",
    "cases": OURS + "tests/cases/run.py --pending tests/cases/pending.txt",
    "cores": OURS + "tests/commands.py cores",
    "strings": OURS + "tests/commands.py strings",
    "random": OURS + "tests/diff_gdb.py --count 0",
    "floats": "tests/units/run.py floats",
    "names": "tests/units/run.py names",
    "insns": OURS + "tests/insns.py",
    "stress": OURS + "tests/stress.py",
    "steps": OURS + "tests/cases/run.py a_step_ends a_function_may",
    "rust": OURS + "tests/cases/run.py rust.talk",
    "nitpick": OURS + "tests/cases/run.py nitpick.talk",
    "files": OURS + "tests/cases/run.py files.talk",
    "oddities": OURS + "tests/cases/run.py oddities.talk",
    "dwarf": OURS + "tests/dwarf.py --count 60",
    "malformed": OURS + "tests/malformed.py --count 1500",
    "unwind": OURS + "tests/unwind.py --steps 1500",
    "suite": OURS + "tests/suite.py",
    "views": OURS + "tests/cases/run.py views.talk",
    "reverse": OURS + "tests/cases/run.py reverse.talk",
    "tape": OURS + "tests/tape.py",
    "libraries": OURS + "tests/commands.py libraries",
    "beginnings": OURS + "tests/commands.py beginnings",
    "hand": OURS + "tests/commands.py typed",
    "ways": OURS + "tests/commands.py ways",
    "narrow": OURS + "tests/commands.py narrow",
    "options": OURS + "tests/commands.py options",
    "mi": OURS + "tests/mi.py",
    "background": OURS + "tests/commands.py background",
    "dap": OURS + "tests/dap.py",
    "deep": OURS + "tests/commands.py deep",
    "headers": OURS + "tests/commands.py headers",
    "own": OURS + "tests/commands.py own",
    "terminals": OURS + "tests/commands.py terminals",
    "refused": OURS + "tests/commands.py refused",
    "set": OURS + "tests/commands.py --only settings talks",
    "typed": OURS + "tests/terminal.py a_program ctrl_c a_function a_half the_program",
    "ended": OURS + "tests/stress.py asked",
    "thin": OURS + "tests/cases/run.py --pending tests/cases/pending.txt thin",
}
FEW = True
# file, what's there, what's put in its place, the gate, and whether it's one of the few
PLANTED = [
    # WP-01
    ("src/contracts/x64_spec.npk", "TRAP = 204u64", "TRAP = 205u64", "seed", FEW),
    ("src/contracts/dwarf_spec.npk", "c < 2u8 || c == 127u8) { last = i; }", "c < 4u8 || c == 127u8) { last = i; }", "seed"),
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
    ("src/run/going.npk", "how.code =>! uint64, 8u64, 1i64)", "how.code =>! uint64, 10u64, 1i64)", "cases"),
    ("src/driver/cli.npk", "early: raw begins(key, \"i\"), text: move(value) });\n        } else if", "early: true, text: \"\" });\n        } else if", "thin"),
    # WP-06
    ("src/cmd/table.npk", "if (last.len == word.len) { pass id; }", "", "commands"),
    ("src/cmd/table.npk", "MOST_CHOICES = 95i64", "MOST_CHOICES = 40i64", "commands"),
    ("src/cmd/interp.npk", "        if (l.kind == LineKind.AfterCommand) { drop in_file(d, l.file, l.number); }\n        pass NIL;", "        pass NIL;", "commands", FEW),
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
    ("src/dwarf/index.npk", "if (!fits) { continue; }\n        if (whole", "if (fits) { continue; }\n        if (whole", "index"),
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
    # WP-11
    ("src/value/print_type.npk", "carried = carried | (raw quality_bits(d, x));                    // a constant", "                    // a constant", "talks"),
    ("src/value/print_type.npk", "else if (said_ == 0i64 && !m.no_words) { drop put(@o, \"void\"); }", "else if (said_ == 0i64) { drop put(@o, \"void\"); }", "talks"),
    ("src/value/print_type.npk", "        due = due +% 1i64;\n", "", "talks"),
    ("src/value/floats.npk", "first_bit: true, digits: 21i64", "first_bit: true, digits: 20i64", "floats", FEW),
    ("src/value/floats.npk", "scale = scale - 4i64; }", "scale = scale - 1i64; }", "talks"),
    ("src/value/layout.npk", "if (ends > 0i64 && ends < at) { drop put_hole(d, o, at - ends, \"hole\"); }", "", "talks layouts", FEW),
    ("src/value/layout.npk", "base + (is (union_) : 0i64 : at), hex, within); }", "base, hex, within); }", "talks"),
    # WP-12
    ("src/dwarf/places.npk", "pc >= low && pc < high) { pass e; }", "pc >= low && pc <= high) { pass e; }", "talks"),
    ("src/expr/scene.npk", "        i = i - 1i64;\n        Meaning:m = raw look_up_in", "        i = i - 1i64;\n        if (i > 0i64) { continue; }\n        Meaning:m = raw look_up_in", "talks"),
    ("src/expr/scene.npk", "is (x.entry.of.i == s.in_unit.i) : 0i64 : ", "", "talks"),
    ("src/expr/scene.npk", "((n.value =>! int64) -% p.at) +% 1i64;", "(n.value =>! int64) -% p.at;", "talks"),
    ("src/expr/scene.npk", "if (rank < best_rank)", "if (rank <= best_rank)", "talks"),
    # WP-15
    ("src/value/print_value.npk", "if (same_ > turn && s.how == Decoded.Good", "if (same_ >= turn && s.how == Decoded.Good", "talks values", FEW),
    ("src/value/print_value.npk", "if (behind_hex && (raw is_hex_digit(c)))", "if (false)", "talks"),
    ("src/value/print_value.npk", "left_ = left_ & ~p.at;", "", "talks"),
    ("src/value/print_value.npk", "if (name.len == 0i64 && most >= 0i64) { l.max_depth = most + 1i64; }", "", "talks"),
    ("src/value/print_value.npk", "shown = shown + turn;\n        } else", "shown = shown + 1i64;\n        } else", "talks"),
    ("src/value/value.npk", "{ if (((v >> ((n - 1i64) =>! uint128)) & 1u128) == 1u128) { v = v | ~mask; } }", "{ }", "talks"),
    ("src/value/value.npk", "if (((given =>! uint128) & ~mask) != 0u128 && high != ~(mask >> 1u128)) { drop cut_warning(d, n); }", "", "talks"),
    ("src/value/register_value.npk", "{ pass raw face(i, 1i64, 1i64, FaceType.Whole8); }", "{ pass raw face(i, 0i64, 1i64, FaceType.Whole8); }", "talks"),
    # WP-16 and WP-17
    ("src/expr/parser.npk", "int64:y = raw infix(d, r, k.n + 1i64);", "int64:y = raw infix(d, r, k.n);", "talks expressions", FEW),
    ("src/expr/parser.npk", "if (c == 64u8) { pass Rank{ n: 10i64,", "if (c == 64u8) { pass Rank{ n: 13i64,", "talks"),
    ("src/expr/parser.npk", "else if (longs == 0i64 && v <= 4294967295u128 && (unsigned_ || !decimal))", "else if (longs == 0i64 && v <= 4294967295u128)", "talks"),
    ("src/value/arith.npk", "if (la < 4i64) { la = 4i64; ua = false; }", "if (la < 4i64) { la = 4i64; }", "talks"),
    ("src/value/arith.npk", "pass raw value_of_int(d, T_LONG, by / (step =>! int64));", "pass raw value_of_int(d, T_LONG, by);", "talks"),
    ("src/expr/eval.npk", "if (yes == (x.op == Op.Either)) {", "if (false) {", "talks"),
    # WP-18
    ("src/cmd/examine.npk", "is (words.len == 0i64 && d.vals.last_count != 0i64) : d.vals.last_count : 1i64", "1i64", "talks"),
    ("src/cmd/examine.npk", "own.format = is (format == 120u8) : 122u8 : format;", "own.format = format;", "talks memory", FEW),
    ("src/cmd/display.npk", "if (!(raw frame_for(d, x.block, @s.frame))) { pass NIL; }", "discard(raw frame_for(d, x.block, @s.frame));", "talks displays", FEW),
    ("src/cmd/find.npk", "drop block_copy(b, 0i64, b, PIECE, kept);", "", "talks"),
    ("src/cmd/find.npk", "int64:done = ((x.at -% here_) =>! int64) + 1i64;", "int64:done = ((x.at -% here_) =>! int64) + len;", "talks"),
    ("src/cmd/dump.npk", "if (low + (now =>! uint64) > 65535u64) { now = (65536u64 - low) =>! int64; }", "", "talks"),
    ("src/cmd/dump.npk", "if (!some) { continue; }", "", "talks"),
    ("src/cmd/regions.npk", "if (r.way == (is (to_write) : Way_.ReadOnly : Way_.WriteOnly)) { pass done; }", "", "talks"),
    ("src/value/value.npk", "    if (!(raw change_memory(d, at, d.vals.room, d.s.values[v.i].bytes_at, n))) { pass NO_VALUE; }\n", "", "talks"),
    ("src/expr/call.npk", "target = raw chosen_function(d, target);", "", "talks"),
    ("src/cmd/printing.npk", "if (x.precision > ds.len)", "if (x.precision >= 99i64)", "talks"),
    # WP-22 and WP-23
    ("src/stack/rules.npk", "if (here_ > address) { break; } continue; }", "if (here_ >= address) { break; } continue; }", "talks insns calls", FEW),
    ("src/stack/rules.npk", "if (kept.count == 0i64) { break; } <-x = raw list_pop(@kept);", "if (kept.count == 0i64) { break; }", "talks"),
    ("src/stack/frames.npk", "uint64:look = pc.value -% (is (f.interrupted) : 0u64 : 1u64);", "uint64:look = pc.value;", "talks"),
    ("src/stack/frames.npk", "        if (!framed) { x.base = x.base +% 8u64; }\n", "", "talks"),
    ("src/stack/frames.npk", "is (raw at_return(d, pc.value)) : raw no_steps(sp.value) :", "is (false) : raw no_steps(sp.value) :", "talks"),
    ("src/stack/frames.npk", "if (before.cfa < d.frames[inner].cfa || same_) {", "if (same_) {", "talks"),
    ("src/dwarf/places.npk", "if (goal != callee.start +% c.bias) { pass none; }", "", "talks"),
    ("src/cmd/framing.npk", "exact: h.address == h.line.low && h.line.statement && ", "exact: h.address == h.line.low && ", "talks"),
    # WP-24
    ("src/run/prologue.npk", "{ pass at.line.high +% bias; }", "{ pass p; }", "talks step calls", FEW),
    ("src/run/stops.npk", "if (seen) { continue; }", "", "talks"),
    ("src/run/stops.npk", "t.hits = t.hits + 1i64;\n    if (t.ignore > 0i64) {", "if (t.ignore > 0i64) {", "cases"),
    ("src/run/stops.npk", "if (t.enable_count == 0i64) { t.enabled = false; }", "if (t.enable_count <= 1i64) { t.enabled = false; }", "cases"),
    ("src/source/spots.npk", "if (raw goes_elsewhere(d, l, i)) { continue; }", "", "talks"),
    ("src/run/going.npk", "        if (one || (d.s.threads[t.i].told_at == pc && (raw wants_trap(d, t, pc)) && (d.s.threads[t.i].signal == 0i64 || meanwhile))) {", "        if (one) {", "cases"),
    ("src/run/going.npk", "is (w.passed) : s.code : 0i64", "s.code", "cases"),
    # WP-19
    ("src/value/abi.npk", "if (((at + q.at) % own) != 0i64) { c.first = Class.Memory; pass NIL; }", "", "calls"),
    ("src/value/abi.npk", "if (a == Class.Whole || b == Class.Whole) { pass Class.Whole; }", "if (a == Class.Whole && b == Class.Whole) { pass Class.Whole; }", "calls", FEW),
    ("src/expr/call.npk", "sp = (sp -% (is (d.run.reserved > 128i64) : d.run.reserved =>! uint64 : 128u64)) & ~15u64;", "sp = sp & ~15u64;", "talks"),
    ("src/expr/call.npk", "    drop set_reg(d, RBP, sp);", "", "talks"),
    ("src/value/abi.npk", "if (q.bit_len == 0i32 && (q.at % o) != 0i64) { pass 1i64; }\n            if (o > most) { most = o; }\n        }\n        pass is ((x.size % most) != 0i64) : 1i64 : most;", "if (o > most) { most = o; }\n        }\n        pass most;", "calls"),
    ("src/expr/call.npk", "d.s.values[v.i].len < 8i64) { pass raw cast_to(d, raw known_type(d, T_DOUBLE), v); }", "d.s.values[v.i].len < 4i64) { pass raw cast_to(d, raw known_type(d, T_DOUBLE), v); }", "calls"),
    ("src/expr/call.npk", "whole + need_whole > 6i64 || real + need_real > 8i64;", "whole + need_whole > 7i64 || real + need_real > 8i64;", "calls"),
    # WP-25
    ("src/run/steps.npk", "if ((raw rsp(d)) >= above) { d.run.why = Why.Step; pass true; }", "d.run.why = Why.Step; pass true;", "talks next folded", FEW),
    ("src/run/steps.npk", "if ((raw called_at(d, e)) != b.line) { pass true; }", "", "talks"),
    ("src/run/steps.npk", "if (until_ && lines && b.function != 0u64) { b.low = b.function; }", "", "talks"),
    ("src/run/steps.npk", "if (!back && (raw has_called(d, pc, sp))) {", "if (false && (raw has_called(d, pc, sp))) {", "talks"),
    ("src/dwarf/lines.npk", "bool:joined = !ends && (", "bool:joined = false && (", "talks"),
    ("src/stack/jumped.npk", "if (ways != 1i64) {", "if (true) {", "talks"),
    ("src/run/steps.npk", "if (at_row && within.at == b.within.at && within.of.i == b.within.of.i) { b.low = h.line.low +% bias; b.high = h.line.high +% bias; continue; }", "", "talks"),
    ("src/run/steps.npk", "b.line = is (at_row) : 0i64 : h.line.line;\n            b.within", "b.line = h.line.line;\n            b.within", "talks"),
    ("src/dwarf/scopes.npk", "{ if (named >= pieces[i].low && named < pieces[i].high) { pass named; } }", "{ pass named; }", "talks"),
    ("src/source/spots.npk", "bool:empty = start == 0u64 || pieces.count == 0i64;", "bool:empty = start == 0u64;", "talks"),
    ("src/dwarf/describe.npk", "drop put_operations(d, o, w, bias, b, at, at, ends, 0i64);", "drop put_operations(d, o, w, bias, b, 0i64, at, ends, 0i64);", "talks"),
    ("src/cmd/names.npk", "if (l.global_[a] != l.global_[b]) {", "if (false) {", "talks lists", FEW),
    ("src/cmd/names.npk", "if (places[n - 1i64] == at) { if (!(raw less(name, names[n - 1i64]))) { break; } }", "", "talks"),
    ("src/image/symbols.npk", "if (!known) { drop list_push(@more, y); }", "", "talks"),
    ("src/run/prologue.npk", "if (next == 0EC8348hexu32) { p = p + 4i64; }", "if (next == 0EC8348hexu32) { }", "talks"),
    ("src/run/going.npk", "{ d.run.goal_function = g.function; pass true; }", "{ pass true; }", "talks"),
    # WP-28
    ("src/live/libraries.npk", "if (n == 1i64) { continue; }", "", "cases"),
    ("src/live/libraries.npk", "if (raw caught(d, @went, false)) { stays = true; }", "", "cases"),
    ("src/live/libraries.npk", "        drop forget_with_debug(d, ImageId{ i: x.image });\n", "", "talks"),
    ("src/live/libraries.npk", "    drop renew_stops(d);\n", "", "cases", FEW),
    ("src/run/stops.npk", "if (gone) { List<Spot>:nowhere", "if (false) { List<Spot>:nowhere", "cases"),
    ("src/image/probes.npk", "at = (ends + 3i64) & ~3i64;", "at = ends;", "talks"),
    ("src/live/libraries.npk", "    if (!some || d.run.nobody_told) { pass NIL; }", "    pass NIL;", "talks"),
    ("src/run/stops.npk", "            t.enabled = false;\n            d.s.stops[i] = t;\n            lost = true;", "            lost = true;", "talks"),
    # WP-20 and WP-29
    ("src/live/registers.npk", "tag = is (power == 32767u64) : 2u64", "tag = is (power == 32767u64) : 1u64", "talks registers", FEW),
    ("src/cmd/registers.npk", "if (group == 2i64) { pass r == ORIG_RAX; }", "", "talks"),
    ("src/value/signal_value.npk", "drop part_at(d, @p, \"si_utime\", clock, 12i64);", "drop part_at(d, @p, \"si_utime\", clock, 16i64);", "talks"),
    ("src/run/going.npk", "            drop let_go(d, t, how);", "            drop let_go(d, t, Going.On);", "threads", FEW),
    ("src/run/going.npk", "if (raw has_ended(d, process)) { pass raw t_news_now(@d.g, process); }", "if (false) { pass raw t_news_now(@d.g, process); }", "threads"),
    ("src/live/memory.npk", "    if (got == n) { pass got; }\n", "    if (got == n || got == 0i64 - ESRCH) { pass got; }\n", "threads"),
    # WP-23, WP-24, WP-28, WP-29 and WP-37
    ("src/cmd/script.npk", "int64:to = is (loop_ >= 0i64) : loop_ + (is (again) : 1i64 : 0i64) : block;", "int64:to = is (loop_ >= 0i64) : loop_ + 1i64 : block;", "talks script loops", FEW),
    ("src/cmd/script.npk", "if (d.own[front].busy) { pass false; }", "", "talks script hooks"),
    ("src/cmd/script.npk", "(raw opens(line)) == Opens.Words) { own = 1i64; }", "(raw opens(line)) == Opens.Words) { }", "talks script loops"),
    ("src/cmd/interp.npk", "if (l.kind == LineKind.AtStop && l.number != d.goings) { pass NIL; }", "", "talks script stops", FEW),
    ("src/cmd/interp.npk", "if (l.kind == LineKind.HookDone) { d.own[l.number].busy = false; pass NIL; }", "if (l.kind == LineKind.HookDone) { pass NIL; }", "talks script hooks"),
    ("src/cmd/going_commands.npk", "if (!silent && told < 0i64) { told = i; }", "if (told < 0i64) { told = i; }", "talks script stops"),
    ("src/cmd/threads.npk", "if (d.goings == goings) { drop back_to_level(d, level); }", "", "talks script frames", FEW),
    ("src/cmd/threads.npk", "if (!same_one) { break; }", "", "cases"),
    ("src/cmd/names.npk", "if (twice) { continue; }", "", "talks stubs"),
    ("src/cmd/threads.npk", "    if (!upward) { for (int64:i in 0i64...(rows.count / 2i64))", "    if (upward) { for (int64:i in 0i64...(rows.count / 2i64))", "talks script threads"),
    ("src/cmd/threads.npk", "    drop back_to_level(d, level);\n    pass NIL;\n};\nfunc:back_to", "    pass NIL;\n};\nfunc:back_to", "talks script threads"),
    ("src/cmd/names.npk", "if (first == 0i64) { first = d.s.last_stop_number; d.run.in_batch = true; }", "if (first == 0i64) { first = d.s.last_stop_number; }", "talks script stops"),
    ("src/live/libraries.npk", "x.space = space;", "", "talks spaces", FEW),
    ("src/live/libraries.npk", "if (x.space == space) { known = i; } else { twin = i; }", "known = i;", "talks spaces"),
    ("src/live/libraries.npk", "if (elsewhere) { continue; }", "", "talks spaces"),
    ("src/image/symbols.npk", "pass raw symbol_named(s, f, string_concat(name, \"@plt\"));", "pass n;", "talks stubs"),
    ("src/run/stops.npk", "if (to != 0u64) { drop note_chosen(d, d.run.resolving[i], to); }", "", "talks chosen"),
    ("src/source/spots.npk", "if (raw begins(raw section_name(@d.s, @d.f, c), \".plt\")) { continue; }", "", "talks chosen"),
    ("src/cmd/probing.npk", "int64:row = (ends - 1i64) - (k - at);", "int64:row = k;", "talks probes"),
    # WP-20
    ("src/insn/decode.npk", "x.base = is (rm == 4i64) : NO_REGISTER : IS_RIP;", "x.base = is (rm == 4i64) : IS_RIP : NO_REGISTER;", "insns forms", FEW),
    ("src/insn/decode.npk", "y.disp = y.disp * (1i64 << (raw form_cell(x.line, row, F_SHIFT)));", "", "insns forms"),
    ("src/insn/decode.npk", "x.vvvv = 15i64 - ((third >> 3i64) & 15i64);", "x.vvvv = 7i64 - ((third >> 3i64) & 7i64);", "insns forms"),
    ("src/insn/decode.npk", "if ((flags & FLAG_ADDRESS32) != 0i64 && !x.address32) { pass false; }", "", "insns forms"),
    ("src/insn/decode.npk", "if (!has_v && x.vvvv != 0i64) { pass true; }", "", "insns random"),
    ("src/insn/decode.npk", "pass is ((raw cell(x, F_IMMS)) % 5i64 == 2i64) : to & 65535u64 : to;", "pass to;", "insns forms"),
    ("src/insn/table.npk", "|ord|eq_uq|nge|ngt|", "|ord|nge|eq_uq|ngt|", "insns forms"),
    # WP-21
    ("src/insn/insn_text.npk", "if (last && (raw elides_lock(x, c == 0F3hexu8)))", "if (last && (raw elides_lock(x, true)))", "insns random"),
    ("src/insn/insn_text.npk", "if (swapped && k >= count - 2i64) { k = (count - 1i64) - (k - (count - 2i64)); }", "", "insns forms", FEW),
    ("src/insn/insn_text.npk", "if (c == 0F2hexu8 && (raw is_jump(x))) { drop put(o, \"bnd \"); continue; }", "", "insns random"),
    ("src/insn/insn_text.npk", "bool:shorter = x.length != 2i64 ||", "bool:shorter = x.length == 0i64 ||", "insns forms"),
    ("src/insn/insn_text.npk", "pass x.scale != 1i64 || (x.base", "pass x.scale == 1i64 || (x.base", "insns forms"),
    ("src/cmd/disassemble.npk", "if (all[all.count - 1i64].low != at) { break; } drop list_truncate(@all, all.count - 1i64);", "break;", "talks disassembled pieces"),
    ("src/cmd/disassemble.npk", "if (how.function && at >= how.ends) { }\n    else if", "if", "talks disassembled fast"),
    ("src/cmd/disassemble.npk", "else if (s.file == file && s.line > line) {", "else if (false) {", "talks disassembled calls"),
    ("src/cmd/framing.npk", "if (!at.calls) { drop show_line_code(d, f, at.file, at.line); }", "drop show_line_code(d, f, at.file, at.line);", "talks disassembled folded-2"),
    # WP-26
    ("src/run/watched.npk", "d.run.slots[i].len == n && d.run.slots[i].bits == bits", "d.run.slots[i].len == n", "talks watching watched", FEW),
    ("src/run/watched.npk", "    if (at >= 0i64) { drop take_places(d, i); }\n    Seen:how", "    Seen:how", "talks watching pointed"),
    ("src/run/watched.npk", "if (all[i].at < all[next].at) { next = i; }", "if (all[i].at > all[next].at) { next = i; }", "talks watching watched"),
    ("src/run/watched.npk", "if (d.run.slots.count >= SLOTS) { drop list_truncate(@d.run.slots, before); pass false; }", "if (d.run.slots.count >= SLOTS) { pass false; }", "talks watching watched"),
    ("src/run/stops.npk", "(raw t_register(@d.s, @d.g, d.s.here_thread, RSP)).first < w.cfa) { pass false; }", "false) { pass false; }", "talks watching calls"),
    ("src/run/stops.npk", "if (d.run.in_condition) { pass false; }", "", "talks watching calls"),
    ("src/run/going.npk", "(raw written_by_kernel(d)) || (raw catches_call(", "(raw catches_call(", "cases", FEW),
    ("src/run/going.npk", "if (v == Verdict.Done && (raw needs_steps(d))) {", "if (false) {", "talks watching"),
    ("src/cmd/going_commands.npk", "if (t.number > d.s.stops[d.run.hits[last]].number) { continue; }", "", "talks watching"),
    # WP-27
    ("src/run/stops.npk", "pass kind == StopKind.CatchCall || (n != SIGTRAP && n != SIGINT);", "pass kind == StopKind.CatchCall;", "talks signals", FEW),
    ("src/run/going.npk", "pass is ((raw watches_memory(d)) || (raw catches_calls(d))) : Going.ToCall : Going.On;", "pass is (raw watches_memory(d)) : Going.ToCall : Going.On;", "talks system calls", FEW),
    ("src/live/trace.npk", "(<-begins) = op == 1u8;", "(<-begins) = op == 2u8;", "talks system calls"),
    ("src/cmd/going_commands.npk", "if (n >= 1i64 && n <= 15i64) { pass n - 1i64; }", "if (n >= 1i64 && n <= 15i64) { pass raw signal_row(n); }", "talks signals"),
    ("src/live/libraries.npk", "for (int64:i in 32i64...34i64) {", "for (int64:i in 34i64...36i64) {", "cases"),
    ("src/cmd/going_commands.npk", "if (number != 0i64) { d.run.signal = number; d.run.why = Why.Signal; }", "", "talks signals"),
    ("src/cmd/complete.npk", "int64:colon = is (raw begins(word, \"group:\")) : 6i64 : is (raw begins(word, \"g:\")) : 2i64 : 0i64;", "int64:colon = is (raw begins(word, \"group:\")) : 6i64 : 0i64;", "talks system calls"),
    # What the talks about instructions found besides: signals amid steps, stubs, names in several files
    ("src/run/going.npk", "if (code == ENTERED) { d.run.entered = true; }", "", "talks handlers", FEW),
    ("src/run/steps.npk", "if ((raw rip(d)) != pc) { pass true; }", "", "cases"),
    ("src/run/steps.npk", "if (!(raw has_line(d, now))) { pass true; }\n            back = true;", "back = true;", "talks by signal"),
    ("src/run/steps.npk", "(<-there) = d.s.symbols[n.symbol.i].kind != SymbolKind.Resolver;", "(<-there) = true;", "talks tails"),
    ("src/run/stops.npk", "if (raw has_memory_at(d, l.address)) { l.fits = true;", "if (true) { l.fits = true;", "talks no memory", FEW),
    ("src/run/stops.npk", "if (l.inferior == own && (l.inserted || l.fits)) { l.inserted = false; l.fits = false;", "if (l.inferior == own && l.inserted) { l.inserted = false;", "talks no memory"),
    ("src/run/stops.npk", "if (how == Again.Stays) { pass NIL; }", "pass NIL;", "talks moved"),
    ("src/source/spots.npk", "x.kind != NodeKind.Constant && x.kind != NodeKind.Unary", "x.kind != NodeKind.Constant && x.kind != NodeKind.Register && x.kind != NodeKind.Unary", "cases"),
    ("src/image/symbols.npk", "if (s.symbols[n.symbol.i].rank < 2u8) { pass n; }", "pass n;", "talks doubles"),
    ("src/expr/parser.npk", "if (fits) { fits = (raw tag_at(d, m.entry)) == TAG_FORMAL_PARAMETER; }", "", "talks tails"),
    ("src/run/prologue.npk", "pass n == LANG_MIPS_ASSEMBLER || n == LANG_ASSEMBLY;", "pass false;", "talks disassembled beginnings"),
    # WP-30
    ("src/image/image.npk", " || s.images[c.image.i].file < 0i64", "", "talks programs"),
    ("src/run/stops.npk", "if (o.address < l.address || (o.address == l.address && o.inferior <= l.inferior)) { break; }", "if (o.inferior <= l.inferior) { break; }", "talks programs"),
    ("src/run/spaces.npk", "    drop copy_texts(@d.run.inferiors[to].environment, @d.environment);\n    pass NIL;", "    pass NIL;", "talks programs"),
    ("src/run/forks.npk", "if (l.inserted && l.inferior == own) { drop clean_child(d, id, l.address, l.covered); }", "", "stress forks"),
    ("src/run/forks.npk", "if (l.inserted && l.inferior == own) { discard(raw t_untrap(@d.s, @d.g, p, l.address, l.covered));", "if (l.inserted && l.inferior == own) {", "stress forks"),
    ("src/run/forks.npk", "{ discard(raw t_set_debug(@d.s, @d.g, t, 7i64, 0u64)); d.run.armed[i] = 0u64; }", "{ d.run.armed[i] = 0u64; }", "stress forks"),
    ("src/run/going.npk", "if (!(raw is_taped(@d.g, t.task)) && (raw is_behind_trap(d, i))) {", "if (false) {", "stress attach", FEW),
    ("src/run/going.npk", "bool:no_news = raw has_come_again(d, t, at);", "bool:no_news = false;", "talks arriving"),
    ("src/run/going.npk", "    drop rest_easily(d);\n", "", "stress killed"),
    ("src/cmd/plain.npk", "    drop settle_all(d);\n", "", "stress killed"),
    ("src/run/checkpoints.npk", "COPY_OF_US = 32785i64", "COPY_OF_US = 17i64", "cases"),
    ("src/run/checkpoints.npk", "        drop set_files(d, to);\n", "", "cases"),
    ("src/target/target.npk", "if (signal != 0i64 && !(raw stands_at_signal(@g.live, task))) {", "if (false) {", "cases", FEW),
    # WP-31
    ("src/target/core.npk", "if (got == 0i64) { got = raw read_mapped(c, address, to, to_at + done, n - done); }", "", "cores", FEW),
    ("src/target/core.npk", "general_at: at + 112i64", "general_at: at + 104i64", "cores"),
    ("src/target/core.npk", "if (body > ends || size > ends - body) { break; }", "", "cores"),
    ("src/target/core.npk", "if (!same_) { drop file_free(@f);", "if (false) { drop file_free(@f);", "cases"),
    ("src/target/core_out.npk", "drop put_note(o, \"LINUX\", NT_X86_XSTATE, b);", "drop buf_clear(b);", "cores", FEW),
    ("src/target/core_out.npk", "drop put_number(@b, task =>! uint64, 4i64);", "drop put_number(@b, id =>! uint64, 4i64);", "cores"),
    ("src/target/core_out.npk", "drop put_number(@b, p.offset / (PAGE =>! uint64), 8i64);", "drop put_number(@b, p.offset, 8i64);", "cores"),
    ("src/target/core.npk", "if (len == 2432i64 || len == 2440i64)", "if (len == 2432i64)", "cores"),
    ("src/value/print_value.npk", "shown = shown + same_;", "shown = shown + turn;", "strings"),
    # What the random talks found
    ("src/value/value.npk", "if (!(raw same_bytes(d.vals.room, d.s.values[back.i].bytes_at, d.vals.room, d.s.values[v.i].bytes_at, d.s.values[v.i].len))) {", "if (false) {", "talks casts"),
    ("src/expr/eval.npk", "d.s.values[v.i].whereabouts != Whereabouts.Memory && !(raw is_reference_kind(raw value_kind(d, v)));", "false;", "talks placeless", FEW),
    ("src/cmd/breaks.npk", "if (last < first) { drop bad_word(d, \"Inverted\", of_place, \"range at \", w); pass none; }", "", "talks numbers"),
    ("src/run/steps.npk", "further = around.at == b.within.at && around.of.i == b.within.of.i;", "further = true;", "random"),
    ("src/run/stops.npk", "bool:unfit = !(raw condition_fits(d, c, l.address, l.function));", "bool:unfit = false;", "talks"),
    ("src/dwarf/lines.npk", "if (!ends && !statement && address == marked_at && has_mark && shown != last_file) { continue; }", "", "random"),
    ("src/cmd/display.npk", "Scene:s = x.made_in;", "Scene:s = raw scene_here(d);", "talks displays"),
    ("src/run/going.npk", "            if (raw wants_trap(d, t, pc)) { d.s.threads[t.i].told_at = pc; if (raw hit_at(d, pc)) { stays = true; } }\n", "", "random"),
    ("src/run/going.npk", "raw one_step(d, t, one || (raw needs_steps(d)), meanwhile)", "raw one_step(d, t, one, meanwhile)", "talks watching", FEW),
    ("src/run/steps.npk", "{ b.high = behind +% bias; }", "{ }", "random"),
    ("src/run/stops.npk", "    if ((raw function_start(@d.dw, @w, p.entry)) == address) { pass true; }\n", "", "random"),
    ("src/run/stops.npk", "    if (named.of.i != 0i64) { pass s; }\n", "", "cases"),
    ("src/run/going.npk", "    if (!(raw take_early(d, task))) {\n        News:n", "    if (true) {\n        News:n", "stress threads"),
    # WP-32
    ("src/lang/cpp.npk", "raw said_bytes(place), true, x.address)", "raw said_bytes(place), true, x.address +% 8u64)", "talks objects casts", FEW),
    ("src/lang/cpp_casts.npk", "if ((only_open && !p.open) ||", "if ((only_open && p.open) ||", "talks objects casts"),
    ("src/lang/overloads.npk", "better = nowhere_worse && somewhere;", "better = !nowhere_worse;", "talks objects calls"),
    ("src/lang/overloads.npk", "                at = raw get64(b, 0i64);\n", "", "talks tables"),
    ("src/lang/canonical.npk", 'if (constant) { drop put(o, " const"); }', "", "talks library types"),
    ("src/lang/cpp_types.npk", "uint64:wanted = is (turn == 0i64)", "uint64:wanted = is (turn == 1i64)", "talks library types"),
    ("src/lang/exceptions.npk", "raw argument_words(p.arguments, 1i64)", "raw argument_words(p.arguments, 0i64)", "talks thrown"),
    ("src/expr/call.npk", "if (copy != 0u64) {", "if (copy == 1u64) {", "talks given"),
    ("src/expr/call.npk", "if (last.symbol.i != 0i64 && d.s.symbols", "if (last.symbol.i < 0i64 && d.s.symbols", "talks thrown"),
    ("src/lang/signatures.npk", "    if (name.len < asked.len) {", "    if (name.len < 0i64) {", "talks objects names", FEW),
    ("src/dwarf/index.npk", "if (kind == NameKind.Tag && target >= 0i64) {", "if (kind == NameKind.Tag && target < 0i64) {", "talks shapes-types"),
    ("src/cmd/framing.npk", "if (!data.said) { has_entry = false; }", "if (!data.said) { }", "talks references"),
    ("src/run/going.npk", ".physical].cfa > g.above &&", ".physical].cfa < g.above &&", "steps"),
    ("src/lang/mangled_name.npk", '"std::istream"', '"std::stream"', "names", FEW),
    # WP-33
    ("src/lang/rust.npk", "else if (told >= c.low && told <= c.high)", "else if (told > c.low && told <= c.high)", "rust", FEW),
    ("src/lang/rust_call.npk", "to + p.b.at, d.vals.room, from_ + 8i64,", "to + p.b.at, d.vals.room, from_,", "rust"),
    ("src/lang/rust_call.npk", "if (holder >= 0i64) { if (k != holder)", "if (holder >= 0i64) { if (k == holder)", "rust"),
    ("src/lang/rust_work.npk", "if (high > (w.len => int128))", "if (high < (w.len => int128))", "talks rusty expressions"),
    ("src/lang/rust_expr.npk", "v = (v << 4u32) | (one =>! uint32);", "v = (v << 3u32) | (one =>! uint32);", "talks rusty expressions"),
    ("src/lang/language.npk", "d.main_name = raw scoped_name(d, x.entry);", "", "rust"),
    ("src/dwarf/index.npk", "{ pass address == 0u64 || address >= ~1u64; }", "{ pass address >= ~1u64; }", "talks left out", FEW),
    ("src/dwarf/lines.npk", "if (f.shown.i == own.i || f.last.i == u.i)", "if (true)", "talks step rusty-fast"),
    ("src/run/prologue.npk", '"clang "))', '"clank "))', "talks step rusty"),
    ("src/value/value.npk", "elements > most / each ||", "elements < most / each ||", "talks large 8,large 9"),
    ("src/cmd/values.npk", "    if (goes_on) { d.vals.last_format = a.format; }\n", "", "talks letters"),
    ("src/cmd/stepping.npk", "    d.beyond_main = true;\n", "", "talks letters"),
    ("src/source/files.npk", "(u.i != 0i64 && d.missing_unit.i != u.i)", "false", "talks step rusty"),
    # WP-34
    ("src/lang/npk.npk", "at = is (s.ends > s.at && s.ends < ends) : s.ends : s.at", "at = is (false) : s.ends : s.at", "nitpick"),
    ("src/lang/npk.npk", "if (known != 0i32 && s.failure != known) { pass 0i32; }", "", "nitpick"),
    ("src/lang/npk.npk", "*% 1099511628211u64; }\n    pass ((h", "*% 1099511628213u64; }\n    pass ((h", "nitpick", FEW),
    ("src/lang/npk.npk", "if (raw same(own, name)) { pass true; }", "", "nitpick"),
    ("src/lang/npk.npk", "x.depth = (raw get8(b, i + 2i64)) => int64;", "x.depth = 92i64;", "nitpick"),
    ("src/lang/npk.npk", "if ((raw symbol_at(@d.s, @d.f, d.npk.sites[i].at +% d.s.images[x.image.i].bias, true)).address == function) { pass true; }", "pass true;", "nitpick"),
    ("src/lang/npk.npk", "if (own.len > 0i64 && declared.hashes[i] != 0u64)", "if (false)", "nitpick"),
    ("src/run/stops.npk", "is (raw is_npk_catch(t.kind)) : raw is_wanted_trap(d, raw stop_text(d, t.place))", "is (raw is_npk_catch(t.kind)) : true", "nitpick"),
    ("src/cmd/going_commands.npk", "if (t.kind == StopKind.CatchTrap) { drop choose_failed(d); }", "", "nitpick"),
    ("src/cmd/framing.npk", '" near " : " at "', '" at " : " at "', "nitpick"),
    ("src/source/spots.npk", "if (nearby) { if (raw has_place_in(d, out, x.address)) { continue; } }", "if (nearby) { continue; }", "nitpick"),
    # WP-35
    ("src/run/prologue.npk", "if (r.behind_prologue) { pass r.address +% bias; }", "", "suite placeless"),
    ("src/dwarf/types.npk", "if (last.len > 0i64) { drop put_byte(@o, 32u8); drop put(@o, last); }", "", "suite kinds"),
    ("src/value/value.npk", "if (!(raw fetched_whole(d, v))) { pass NO_VALUE; }", "if (!(raw fetched(d, v))) { pass NO_VALUE; }", "suite partly gone"),
    ("src/expr/eval.npk", "if (!quiet) { drop say_no_entry(d, x.frame); }", "", "suite tails"),
    ("src/cmd/disassemble.npk", "if (next > 0i64 && next < first) { first = next; }", "", "talks instructions", FEW),
    ("src/cmd/stepping.npk", "bits = (bits & mask) |", "bits = bits |", "talks sizes"),
    ("src/source/spots.npk", "is (line == 0i64) : 15i64 : line", "is (line == 0i64) : 10i64 : line", "talks offsets"),
    ("src/expr/eval.npk", "if (quiet) { if (raw is_refused(d, t, x)) { pass NO_VALUE; } }", "", "suite elsewhere"),
    # WP-36
    ("src/contracts/dwarf_spec.npk", "c < 2u8 || c == 127u8) { last = i; }", "c < 2u8) { last = i; }", "io"),
    ("src/view/show.npk", "if (bits == marked) {", "if (false) {", "views"),
    ("src/view/parse.npk", "pass !inside;", "pass true;", "views"),
    ("src/view/show.npk", "if (d.failed || !one) { pass false; }", "if (d.failed || one) { pass false; }", "views", FEW),
    ("src/view/bound.npk", "if (q == 0u64 || (raw pointer_at(d, pointers, q, 0i64)) == at || d.failed) { break; }", "if (q == 0u64 || d.failed) { break; }", "libraries", FEW),
    ("src/view/bound.npk", "if (raw has_member(d, x.type, \"_M_head_impl\", 0i64)) { pass", "if (false) { pass", "talks views values"),
    ("src/view/built_in.npk", "weak count {c->_M_weak_count - 1}", "weak count {c->_M_weak_count}", "talks views values"),
    ("src/cmd/exploring.npk", "if (text.len > 1i64 && (raw byte_at(text, 0i64)) == 48u8) { pass 0i64 - 1i64; }", "", "talks explored"),
    ("src/cmd/exploring.npk", "if (closed == e.len - 1i64) { pass raw copy_of(e); }", "", "talks explored"),
    ("src/lang/canonical.npk", "if (behind == 40u8 && (raw is_star(before))) { continue; }", "", "talks arguments"),
    ("src/lang/short_names.npk", "(raw is_arg(a, 3i64, pair_))) : 2i64 : all", "(raw is_arg(a, 3i64, pair_))) : 3i64 : all", "talks views types"),
    ("src/cmd/names.npk", "            d.types.words_of = r.entry.of;\n", "", "talks mixed"),
    ("src/expr/eval.npk", "quiet && !(raw only_reads(d, t, asked))", "quiet", "talks named"),
    ("src/lang/overloads.npk", "is (has == wants) : 0i64", "is (has != wants) : 0i64", "talks constness"),
    ("src/value/arith.npk", "pass raw without_names(d, t); };", "pass t; };", "talks named"),
    # WP-37
    ("src/live/foreground.npk", "    drop hand_over(f, f.group);\n", "", "typed", FEW),
    ("src/live/foreground.npk", "if (f.has_theirs) { discard(raw k_ioctl(0i64, TCSETSW, f.ours.at + THEIRS)); }", "", "typed"),
    ("src/live/interrupts.npk", "0FAhexu8, 00Fhexu8,", "0FEhexu8, 00Fhexu8,", "ended"),
    ("src/cmd/interp.npk", "    discard(raw was_left(d));   ", "    ", "typed"),
    ("src/cmd/interp.npk", "if (signal != ASKED_TO_STOP) { d.quit = true; d.ended_by = signal; }", "", "ended"),
    ("src/cmd/interp.npk", "if (d.lines[i].kind == LineKind.Loop) { outermost = i; break; }", "", "typed"),
    ("src/cmd/beginning.npk", "if (raw is_safe(d, path)) {", "if (true) {", "beginnings", FEW),
    ("src/cmd/beginning.npk", "|| (raw begins(path, string_concat(one, \"/\")))", "", "beginnings"),
    ("src/cmd/inside.npk", "if (x.joined) { continue; }", "", "talks tables of lines"),
    ("src/cmd/inside.npk", "d.shown.first + ((raw page(d)) / 2i64)", "d.shown.first", "talks surroundings"),
    # WP-37, typed
    ("src/cmd/table.npk", "place = is (d.column > 0i64) : d.out.len : 0i64 - 1i64;", "place = d.out.len;", "narrow", FEW),
    ("src/cmd/table.npk", "if (takes && d.column + width >= d.wrap_width) {", "if (takes && d.column + width > d.wrap_width) {", "narrow"),
    ("src/cmd/framing.npk", "    d.wrap_width = 0i64;\n    drop put_shown(d, o, v, l, \"\");", "    drop put_shown(d, o, v, l, \"\");", "hand views"),
    ("src/cmd/framing.npk", "    d.wrap_indent = indent;\n", "", "hand views"),
    ("src/value/print_type.npk", "is (whole) : 4i64 : 8i64", "4i64", "hand library"),
    ("src/cmd/table.npk", "d.lines[d.lines.count - 1i64].typed = d.by_hand;", "", "ways", FEW),
    ("src/cmd/typed.npk", "if (!d.by_hand) { pass true; }", "", "ways"),
    ("src/cmd/breaks.npk", "x.entry.at < least.at)) { least", "x.entry.at > least.at)) { least", "hand objects"),
    ("src/cmd/files.npk", "        d.s.images[i].kind = ImageKind.Debug;\n", "", "ways"),
    ("src/cmd/files.npk", "    m.bare = true;\n    m.symbol_count = 0i64;\n    m.debug = names;", "    m.symbol_count = 0i64;\n    m.debug = names;", "ways"),
    ("src/source/spots.npk", "if (quote != 0u8 && c == quote) { quote = 0u8; continue; }", "", "ways"),
    ("src/cmd/interp.npk", "    d.screen_lines = lines;\n    drop set_value(d, S_WIDTH, raw numbered(\"\", columns));", "    d.screen_lines = lines;", "terminal"),
    ("src/cmd/interp.npk", "while (raw ends_in(<-text, \"\\\\\")) unbounded {", "while (false) unbounded {", "terminal"),
    # WP-37, what settings do
    ("src/run/stops.npk", "    if (d.run.why == Why.Trap) { d.run.why = before; }\n", "", "set", FEW),
    ("src/cmd/settings.npk", "    else if (id == S_DPRINTF_STYLE || id == S_DPRINTF_FUNCTION || id == S_DPRINTF_CHANNEL) { drop renew_dprintfs(d); }\n", "", "set"),
    ("src/run/going.npk", "        d.run.too_late = true;\n", "", "set"),
    ("src/run/stops.npk", "d.run.told_already = true; ", "", "set"),
    ("src/cmd/settings.npk", "if (e == 0i64) { break; }\n        drop put_byte(@o, e =>! uint8);", "drop put_byte(@o, e =>! uint8);", "set"),
    ("src/expr/scene.npk", "if (raw same_letters(raw said_text(own), name)) { pass raw copy_of(raw said_text(own)); }", "", "set"),
    ("src/cmd/framing.npk", "if (named) { drop say(d, \"Stack frame at \"); } else {", "if (false) { } else {", "set"),
    ("src/npkdebug.npk", "if (d.failed && !d.s.options.is_process) { core = move(which); }", "", "options"),
    ("src/npkdebug.npk", "d.s.last_result = is (d.failed) : EXIT_FAILED : EXIT_OK; }\n    drop say_error(d);", "}\n    drop say_error(d);", "options"),
    ("src/cmd/typed.npk", "if (!answer && otherwise.len > 0i64) {", "if (!answer) {", "refused"),
    ("src/lang/cpp_types.npk", "    d.types.nested = is (levels < 0i64) : levels : levels - 1i64;\n", "", "set"),
    ("src/lang/cpp_types.npk", "            d.types.itself = raw type_of(d, DieRef{ of: e.of, at: c.at });\n            drop put_opened(d, o, d.types.itself,", "            drop put_opened(d, o, raw type_of(d, DieRef{ of: e.of, at: c.at }),", "set"),
    ("src/live/libraries.npk", "    for (int64:i in 0i64...d.run.libraries.count) { int64:m = d.run.libraries[i].image; if (m != 0i64) {", "    for (int64:m in 1i64...d.s.images.count) { if (d.s.images[m].kind == ImageKind.Library) {", "set"),
    ("src/cmd/breaks.npk", "if (raw same(own, names[k])) { continue; } }", "}", "set"),
    ("src/cmd/table.npk", "((typed && d.by_hand) || (raw is_on(d, S_VERBOSE)))", "(typed && d.by_hand)", "set"),
    ("src/cmd/line_editor.npk", "if (c == 27u8 && (raw byte_at(p, i + 1i64)) == 91u8) {", "if (false) {", "terminal prompt"),
    ("src/cmd/line_editor.npk", "        last_line = i + 1i64;\n", "", "terminal prompt"),
    # WP-29, threads that stand right in front of a breakpoint
    ("src/run/going.npk", "d.s.threads[i].told_at == at && ", "", "stress threads", FEW),
    # WP-38, MI
    ("src/front/records.npk", "if (last != 123i8 && last != 91i8) {", "if (last != 123i8) {", "mi", FEW),
    ("src/front/events.npk", "if (d.front.let_go || d.front.quiet) { break; }", "if (d.front.let_go) { break; }", "mi"),
    ("src/front/mi_variables.npk", "        if (cfa > own) { break; }\n", "        if (cfa > own) { pass f; }\n", "mi"),
    ("src/front/mi_variables.npk", "pass is (to == TypeKind.Function || to == TypeKind.Void)", "pass is (to == TypeKind.Function)", "mi"),
    ("src/front/mi_rows.npk", "if (d.front.version > 2i64) { drop open_list(o, \"locations\"); }", "if (d.front.version > 3i64) { drop open_list(o, \"locations\"); }", "mi"),
    ("src/front/mi_data.npk", "d.front.registers[i] = raw copy_of(now);", "", "mi"),
    ("src/view/show.npk", "if (d.views.to >= 0i64 && d.views.seen >= d.views.to) { d.views.more = true; s.full = true; pass false; }", "if (d.views.to >= 0i64 && d.views.seen > d.views.to) { d.views.more = true; s.full = true; pass false; }", "mi"),
    ("src/cmd/interp.npk", "if (d.quit || d.s.here_process.i != process.i) { d.run.given_up = true; pass NIL; }", "if (d.quit) { d.run.given_up = true; pass NIL; }", "background"),
    ("src/cmd/interp.npk", "        d.run.picked_inferior = now;\n", "", "background"),
    ("src/cmd/interp.npk", "{ drop rest_meanwhile(d); drop enter_inferior(d, d.run.picked_inferior); }", "{ }", "background"),
    ("src/cmd/interp.npk", "    if (d.run.meanwhile && !(raw can_look_on(m.id))) { drop rest_meanwhile(d); }\n", "", "background", FEW),
    ("src/run/going.npk", "    if (d.s.threads[t.i].state == RunState.Running && t.i < d.run.bases.count) { pass d.run.bases[t.i]; }\n", "", "background"),
    ("src/cmd/inferiors.npk", "    if (d.run.background) { drop go_on(d); pass NIL; }", "", "background"),
    ("src/cmd/line_editor.npk", "last_find: raw copy_of(e.last_find), goes_on: e.goes_on };", "last_find: raw copy_of(e.last_find), goes_on: false };", "typed"),
    ("src/cmd/breaks.npk", "if (w >= 0i64 && (raw is_present(d))) {", "if (w >= 0i64 && (raw runs(d))) {", "background"),
    # WP-39
    ("src/front/json.npk", "        if (c == 34u8 || c == 92u8) { drop put_byte(o, 92u8); drop put_byte(o, c); }\n        else if (c == 10u8)", "        if (c == 92u8) { drop put_byte(o, 92u8); drop put_byte(o, c); }\n        else if (c == 10u8)", "dap"),
    ("src/front/json.npk", "(second - 56320i64); i = i + 6i64; }", "(second - 56320i64); i = i + 4i64; }", "dap"),
    ("src/front/dap_breaks.npk", "d.dap.stops[k].number); d.dap.stops[k].named = true; }", "d.dap.stops[k].number); }", "dap", FEW),
    ("src/front/dap_data.npk", "        missing = (0i64 - skip) - n;\n", "", "dap"),
    ("src/front/dap_events.npk", "    drop json_list_over(@o);\n    }\n    d.front.reason", "    }\n    d.front.reason", "dap"),
    ("src/front/dap_values.npk", "        if ((raw is_parameter(d, names[k])) != parameters ||", "        if ((raw is_parameter(d, names[k])) == parameters ||", "dap"),
    ("src/live/start.npk", "if (raw ends_in(how, \"n\")) {", "if (false) {", "dap"),
    ("src/run/going.npk", "if (d.run.pauses) { d.run.pauses = false; d.run.why = Why.Step;", "if (d.run.pauses) { d.run.pauses = false; d.run.why = Why.Signal;", "dap"),
    ("src/dwarf/types.npk", "x.has_sign = d.s.types[own.i].has_sign; }", "}", "talks given"),
    ("src/expr/parser.npk", "        if (n >= 800i64) { pass true; }\n", "", "deep"),
    # WP-25, a step in the first function of a program
    ("src/run/steps.npk", "if (!back && b.outermost && kind == StepKind.Over && (raw has_called(d, pc, sp))) { d.run.why = Why.Step; pass true; }", "", "talks interpreter"),
    # WP-40, colours
    ("src/front/highlight.npk", "is (raw begins(rest, \"L\")) : 1i64 : ", "", "headers", FEW),
    ("src/front/highlight.npk", "|| !(raw is_alpha(raw byte_at(t, three)))) { pass e; }", "|| !(raw starts_word(raw byte_at(t, three)))) { pass e; }", "headers"),
    ("src/front/highlight.npk", "deep = deep + 1u8; i = i + 2i64; }", "i = i + 2i64; }", "own"),
    ("src/front/colours.npk", "    if (mixes) { pass MIXED + (raw mixed(colour)); }\n", "", "terminals", FEW),
    ("src/front/colours.npk", "        if (far < least) {", "        if (far <= least) {", "terminals"),
    ("src/front/colours.npk", "raw colour_among_16(colour)", "raw nearest(colour, 0i64, 16i64)", "terminals"),
    ("src/front/colours.npk", "                n = is (size == 4i64) : (raw int32_at(f.held, numbers + 52i64)) => int64 : ", "                n = ", "terminals"),
    ("src/source/files.npk", "    drop show_controls(d, from_);\n", "", "talks coloured"),
    ("src/expr/helpers.npk", "        d.uncoloured = true;\n", "", "hand placeless"),
    ("src/io/text.npk", "width - (raw shown_len(b, from))", "width - (b.len - from)", "hand styles"),
    # Split debug information, and files with two names
    ("src/dwarf/units.npk", "    if (u.i > d.first_unit) {\n", "    if (u.i > 1i64) {\n", "talks parted"),
    ("src/dwarf/split.npk", "    d.addresses = own.addresses;\n    d.lines = own.lines;\n", "    d.lines = own.lines;\n", "talks parted"),
    ("src/dwarf/split.npk", "            drop put_together(s, f, l.image, \".debug_types.dwo\");\n", "", "talks parted"),
    ("src/dwarf/split.npk", "        at = (at + step) % slots;\n", "        at = at + 1u64;\n", "talks many"),
    ("src/dwarf/split.npk", "    d.text_offsets = raw share_of(p, row, whole.text_offsets, S_TEXT_OFFSETS);\n", "", "talks parted"),
    ("src/dwarf/split.npk", "        g.files[row].is_shared = true;\n", "", "talks parted", 1),
    ("src/stack/jumped.npk", "    string:name = raw linkage_name(d, to);\n", "    string:name = \"\";\n", "talks parted"),
    ("src/run/prologue.npk", "    if (f.entry.of.i == 0i64) { within = ", "    if (f.entry.of.i < 0i64) { within = ", "files"),
    ("src/source/list.npk", "(raw same_file(d, (<-l)[k].file, x.file))) { there", "(<-l)[k].file == x.file) { there", "talks parted"),
    ("src/source/list.npk", "    pass (raw less(one, other)) || ", "    pass ", "talks rooms"),
    ("src/source/list.npk", "if (x.by_line && told[k] == d.src.files[x.file].first) { again", "if (x.by_line) { again", "talks rooms"),
    ("src/expr/scene.npk", "    s.listed = s.in_unit.i != 0i64;\n", "", "talks tongues"),
    ("src/run/stops.npk", " && blocks[k].of.i == block.of.i", "", "talks many"),
    # Macros
    ("src/dwarf/macros.npk", "        if (m.files[inner].line >= line || ", "        if (m.files[inner].line > line || ", "talks definitions"),
    ("src/dwarf/macros.npk", "better = m.files[i].depth < m.files[p.file].depth;", "better = false;", "talks definitions"),
    ("src/dwarf/macros.npk", "    if (!x.named) { x.named = true; m.files[x.of].file = file; pass NIL; }\n", "", "talks definitions"),
    ("src/dwarf/macros.npk", "{ pass is (e.defines) : i : 0i64 - 1i64; }", "{ if (e.defines) { pass i; } }", "talks definitions", 1),
    ("src/expr/macro_expand.npk", "        if (raw hides(e, t.hide, name)) { drop list_push(out, t); continue; }\n", "", "talks definitions"),
    ("src/expr/macro_expand.npk", "        if (at_comma && a.count == 0i64) { drop list_truncate(out, (<-out).count - 1i64); continue; }\n", "", "talks definitions"),
    ("src/expr/macro_expand.npk", "{ drop put_byte(@b, 32u8); }\n        }\n        int64:from_", "{ }\n        }\n        int64:from_", "talks definitions"),
    ("src/expr/parser.npk", "        more = s.given_to - s.to;\n", "        more = 0i64;\n", "talks definitions"),
    # Second opinions, and damaged files
    ("src/value/print_value.npk", "if (k == TypeKind.Complex && (!has_format || depth > 0i64)) {", "if (k == TypeKind.Complex && !has_format) {", "dwarf values"),
    ("src/value/print_type.npk", " && !(gave_way && next == 42u8);", ";", "talks oddities"),
    ("src/value/layout.npk", "level + 4i64, 0i64, hex, true); }", "level + 4i64, base + at, hex, true); }", "oddities"),
    ("src/value/floats.npk", "exponent: is (e == 0i64) : 0i64 - 1i64 : 0i64, bits: 0u128 }; }", "exponent: 0i64, bits: 0u128 }; }", "talks oddities"),
    ("src/expr/eval.npk", "if (x.type.i == 0i64 && x.c != 0i64) { x.type = raw type_of_node(d, t, x.c);", "if (x.type.i == 0i64 && x.c != 0i64) { x.type = raw type_of_node(d, t, x.a);", "talks oddities"),
    ("src/dwarf/types.npk", "- from_top) - (p.bit_len => int64));", "- from_top));", "dwarf values"),
    ("src/dwarf/forms.npk", "    if (at > b.len - each) { pass 0u64; }\n", "", "malformed programs", 1),
    ("src/expr/eval.npk", "    if (!(raw frame_again(d, x.frame))) { pass NO_VALUE; }\n", "", "malformed expressions"),
    ("src/value/floats.npk", "        if (apart < 1048576u128) { break; }\n", "        if (apart == 0u128) { break; }\n        if (y.e < 0i64 - 100i64) { k = k + 1i64; }\n", "dwarf numbers"),
    # The stack, and functions by other names
    ("src/stack/frames.npk", "            x.back = x.back +% 8u64;\n", "            x.back = x.back +% 16u64;\n", "unwind values-ruleless"),
    ("src/stack/rules.npk", "if (kept.count == 0i64) { break; } <-x = raw list_pop(@kept);", "if (kept.count == 0i64) { break; } discard(raw list_pop(@kept));", "unwind rusty thrown boxes classes", 1),
    ("src/stack/frames.npk", "(at >= cfa || at +% 128u64 < sp.value)", "at +% 128u64 < sp.value", "unwind aligned", 1),
    ("src/dwarf/index.npk", "            if (for_linker.what == Said.Text && for_linker.len > 0i64) { name = for_linker; }\n", "", "talks renamed"),
    ("src/run/prologue.npk", "if ((raw begins(raw maker_of(d, h), \"GNU \")) && (raw has_place_lists(@d.s, @d.dw, h.in_unit))) { pass start; }", "", "talks framed"),
    ("src/dwarf/split.npk", "        if (at > whole.len || len > whole.len - at) { pass NO_BLOCK; }\n", "", "malformed split", 1),
    # WP-46
    ("src/tape/call_table.npk", '"0 1r"', '"0 -"', "tape files", FEW),
    ("src/tape/call_table.npk", '"318 0r"', '"318 -"', "tape chance"),
    ("src/tape/recorder.npk", "        if (gave > 0i64 && (raw lends(l, x, number, was))) { drop note_lent_pages(l, x); }\n", "", "tape children"),
    ("src/tape/recorder.npk", "e.wide = raw keep_wide(l, x, x.task, @len); e.wide_len = len;", "e.wide_len = len;", "tape wide"),
    ("src/tape/handling.npk", "    drop copies_have_all(l, x, task);\n", "", "tape memory"),
    # WP-47
    ("src/tape/player.npk", "        if (x.next == x.stop_at) { pass raw tell(x, raw event_status(TAPE_EVENT)); }\n", "", "tape alarms"),
    ("src/tape/player.npk", "(e.e & 16896u64) | 50u64", "(e.e & 16896u64) | 34u64", "tape memory"),
    ("src/tape/place.npk", "int64:other = raw other_register(u, v, calls);", "int64:other = is (b.process == 0i64) : SAME : raw other_register(u, v, calls);", "reverse"),
    ("src/tape/player.npk", "        if (e.kind == EventKind.Asked && s.code == 11i64) { drop comes_about(l, x); pass raw is_done(l, x, n); }\n", "", "tape ticking"),
    ("src/tape/task.npk", "if (k == U_FLAGS) { u = u & ~65792u64; v = v & ~65792u64; }", "", "tape sorting"),
    ("src/tape/task.npk", "    drop put8(code, 10i64, 144u8);\n", "    drop put8(code, 10i64, raw get8(code, 2i64));\n", "reverse"),
    ("src/tape/place.npk", "is (lives_from > p.from_ && lives_from < p.to) : lives_from : p.from_;", "p.from_;", "reverse"),
    ("src/tape/place.npk", "if (other >= 0i64 || calls) { pass other; }", "if (other >= 0i64) { pass other; }", "reverse"),
    ("src/tape/player.npk", "if (what != U_RIP) { x.missed = what; }", "", "reverse"),
    # WP-48
    ("src/run/going.npk", "drop give_signal(d, t, d.g.tape.live_signal); d.g.tape.live_waits = false;", "d.g.tape.live_waits = false;", "reverse"),
    ("src/run/going.npk", "            drop give_signal(d, t, 0i64);\n", "", "reverse"),
    ("src/run/back.npk", "a = raw with_what_is_in_front(d, b);", "a = b;", "talks tape back", FEW),
    ("src/run/back.npk", "{ w.moved = raw has_past(d, w); pass false; }\n            to = raw end_of_part(@d.g.tape, to.section - 1i64);\n        }\n        home", "{ pass false; }\n            to = raw end_of_part(@d.g.tape, to.section - 1i64);\n        }\n        home", "talks tape back"),
    ("src/run/back.npk", "left_ = true; w.elsewhere = true;", "left_ = true;", "talks tape back"),
    ("src/run/back.npk", "if (!links && (raw is_linking(d, now))) {", "if (false) {", "talks tape library"),
    ("src/run/back.npk", "if (!w.by_hand && now +% 2u64 != pc && (raw ends_handler(d, now))) {", "if (false) {", "reverse"),
    ("src/run/back.npk", "    if ((raw pc_here(d, w)) == function && (raw sp_here(d, w)) == sp) { home", "    if (false) { home", "talks tape library"),
    ("src/run/back.npk", "if (raw is_signal_first(d, signal_)) { drop counts_back(d, @c, false); found = false; }", "if (raw is_signal_first(d, signal_)) { found = false; }", "talks tape signals"),
    ("src/run/back.npk", " || (event == d.g.tape.next && !d.g.tape.at_signal)", " || event == d.g.tape.next", "talks tape signals"),
    ("src/run/back.npk", "!e.handled && (raw stands_behind(x, e))) : x.next - 1i64", "!e.handled && (raw stands_behind(x, e))) : x.next", "talks tape signals"),
    ("src/run/back.npk", "if (s.said && !s.stops) { d.run.signal", "if (false) { d.run.signal", "talks tape signals"),
    ("src/tape/player.npk", "if (raw is_closest(l, x, x.player, raw stands_as(goal))) { what = SAME; }", "if (false) { }", "reverse"),
    ("src/tape/player.npk", "if (raw is_closest(l, x, x.player, raw at_signal_of(x.next))) { what = SAME; }", "if (false) { }", "reverse", FEW),
    ("src/tape/place.npk", "    pass !closer;\n", "    pass true;\n", "reverse"),
    ("src/tape/place.npk", "r = is (leftovers && !(raw are_leftovers(u, v))) : most : r + 1i64;", "r = r + 1i64;", "reverse"),
    ("src/tape/player.npk", "raw tell(x, raw tell_step(l, x, true))", "raw tell(x, raw tell_step(l, x, false))", "reverse"),
    ("src/tape/recorder.npk", "    if (!handled && !told) {", "    if (!handled) {", "talks tape signals"),
    ("src/tape/recorder.npk", "            drop put64(anew, U_RIP, (raw get64(anew, U_RIP)) -% 2u64);\n", "", "talks tape sudden"),
    ("src/tape/player.npk", "(is (by_trap) : raw is_shared_trap(x) : x.steps && !was_over && x.events[x.next].stood)", "false", "talks tape arriving", FEW),
    ("src/tape/player.npk", "pass is (s.stood) : s.number : 0i64;", "pass s.number;", "talks tape signals"),
    ("src/tape/player.npk", "if (x.steps || (raw read_memory(l, x.player, at, c, 0i64, 1i64)) != 1i64 || (raw get8(c, 0i64)) != 204u8) {", "if (true) {", "talks tape signals"),
    ("src/tape/recorder.npk", "    if (raw is_trap_ahead(l, x)) { pass false; }\n", "", "reverse"),
    ("src/tape/recorder.npk", "    if (e.after == 0i64 || ", "    if (e.kind != EventKind.Call || ", "reverse"),
    ("src/tape/place.npk", "        if (x.apart[i].changes >= OFTEN_ENOUGH) { pass true; }\n", "", "reverse"),
    ("src/tape/held.npk", "fixed int64:FIRST_OF_MANY = 32i64;", "fixed int64:FIRST_OF_MANY = 65i64;", "reverse"),
    ("src/tape/held.npk", "        if (code < 0i64 && code != SI_TKILL) {", "        if (false) {", "reverse"),
    ("src/tape/held.npk", "{ for (int64:i in 0i64...x.held_signals.count) { if (x.held_signals[i].signal == signal) { pass i; } } pass 0i64 - 1i64; };", "{ int64:n = 0i64 - 1i64; for (int64:i in 0i64...x.held_signals.count) { if (x.held_signals[i].signal == signal) { n = i; } } pass n; };", "reverse"),
    ("src/run/going.npk", "code == TRAP_BRKPT) && !(raw wants_trap(d, t, raw register_of(d, t, RIP)))) { pass", "code == TRAP_BRKPT)) { pass", "reverse"),
    ("src/tape/recorder.npk", "            if (!ahead) { discard(raw interrupt(l, x.task)); }", "            discard(raw interrupt(l, x.task));", "reverse"),
    ("src/tape/recorder.npk", "    if (!(raw get_regs(x.task, regs)) || (raw same_regs(regs, raw went_from(x)))) { pass true; }\n", "    if (!(raw get_regs(x.task, regs))) { pass true; }\n", "talks tape arriving"),
    ("src/tape/recorder.npk", "        e.stood = raw same_regs(raw regs_in(e.before), raw went_from(x));\n", "", "talks tape arriving"),
    ("src/run/back.npk", "!part_ends && from_.next == to.next && (raw same_state(@d.g.live, @d.g.tape, from_.process, to.process))", "false", "reverse"),
    ("src/run/back.npk", "    d.g.tape.at_signal = false;\n", "", "talks tape signals"),
    ("src/run/back.npk", "        if (i == d.g.tape.next && d.run.why == Why.Place && (raw stands_in_front(@d.g.tape, e))) { continue; }\n", "", "talks tape arriving"),
    ("src/run/going.npk", "        if (d.run.looks_back) { pass false; } ", "", "talks tape signals"),
    ("src/run/going.npk", "        pass !w.stops;\n", "        pass true;\n", "talks tape signals"),
    ("src/run/going.npk", "                discard(raw hit_at(d, at));\n                drop forget_hits(d);\n", "", "talks arriving"),
    ("src/run/steps.npk", "|| !(raw only_breaks_hit(d))) { pass false; }", "|| true) { pass false; }", "talks arriving"),
    ("src/run/back.npk", "begins, first_part && !ends_, to,", "begins, false, to,", "talks tape stops", FEW),
    ("src/run/back.npk", "{ found = raw stops_behind_change(d, @w, to.section); }", "{ }", "talks tape stops"),
    ("src/run/back.npk", "if (!same_line || amid) {", "if (!same_line) {", "suite tape"),
    ("src/run/back.npk", " || (raw pc_of(d, w)) < low) { pass true; }", ") { pass true; }", "reverse"),
    ("src/run/back.npk", "{ w.moved = true; pass false; } }\n    drop settle_all(d);", "{ } }\n    drop settle_all(d);", "talks tape stops"),
    ("src/run/back.npk", "is_alone = i > 0i64 && w.taken < 2i64;", "is_alone = i > 0i64;", "talks tape stops"),
    ("src/run/going.npk", "                if (!one && (raw is_hit_here(d, t))) { pass Verdict.Stay; }\n", "", "talks tape stops"),
    ("src/cmd/tape_commands.npk", "    pass (raw same_entry(within, d.run.from_within)) && ", "    pass ", "reverse"),
    ("src/front/dap_events.npk", "supportsStepBack", "supportsStepBac", "dap"),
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
        # "talks folded,step" has only the talks with these words, for all of them take a minute, and "insns forms" only that part
        name, _, only = gate.partition(" ")
        r = subprocess.run(["bash", "-c", GATES[name] + (f" {'' if name in ('insns', 'stress', 'dwarf', 'malformed', 'unwind', 'tape') else '--only '}'{only}'" if only else "")], cwd=folder, capture_output=True, text=True, env={"LLVM_BIN": "/usr/lib/llvm-20/bin", **os.environ},
                           start_new_session=True)            # a signal that goes astray hits nobody else
    said = r.stdout + r.stderr
    took = time.monotonic() - began
    if r.returncode == 0:
        return f"{path}: {there!r} as {instead!r} isn't found by {gate}", took
    if "NITPICK-" in said or "can't be compiled" in said:
        return f"{path}: {there!r} as {instead!r} isn't Nitpick:\n{said[-700:]}", took
    return "", took


def main():
    if [w for w in sys.argv[1:] if w.startswith("-") and w != "--few"]:
        print(__doc__)
        return 2
    few, words = "--few" in sys.argv, [w for w in sys.argv[1:] if not w.startswith("--")]
    faults = [f for f in PLANTED if (not few or f[4:]) and (not words or any(w in f[0] or w == f[3].split(" ")[0] for w in words))]
    part, parts = (int(n) for n in (os.environ.get("PLANTED_PART") or "1/1").split("/"))
    faults = faults[part - 1::parts]
    harness.build_all()
    # Each has several processes of its own
    with concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 3)) as pool:
        said = list(pool.map(plant, faults))
    bad = [wrong for wrong, _ in said if wrong]
    print("\n".join(bad) or f"each of {len(faults)} planted faults is found" + (f", and {len(PLANTED) - len(faults)} more weren't tried here" if len(faults) < len(PLANTED) else ""))
    return 1 if bad or not faults else 0


if __name__ == "__main__":
    sys.exit(main())
