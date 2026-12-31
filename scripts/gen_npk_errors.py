#!/usr/bin/env python3
"""Makes src/lang/npk_errors.npk: the errors of Nitpick's prelude and library, with the numbers that a program has for them.

    scripts/gen_npk_errors.py [--check]

The prelude gives numbers to some of its errors, and a program has them with a minus. Every other error has the number that the compiler
makes of the name of its file and its own (`error_identity` in src/frontend/intern.npk, D-179). With --check the file isn't written but
compared, which the gate `plan` does.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "src/lang/npk_errors.npk"
NITPICK = ROOT / ".nitpick"


def identity(module, name):
    h = (3421887204 << 32) | 2216829733
    for c in f"{module}.{name}".encode():
        h = ((h ^ c) * 1099511628211) % 2**64
    return (h & 1073741822) + 1


def make():
    rows = {}
    for path in [NITPICK / "src/prelude/prelude.npk", *sorted((NITPICK / "lib").rglob("*.npk"))]:
        if "tests" in path.parts:
            continue
        for name, number in re.findall(r"^\s*(?:pub )?error:(\w+)(?: = (\d+)i32)?;", path.read_text(), re.M):
            code = -int(number) if number else identity(path.stem, name)
            rows.setdefault(code, name if path.stem == "prelude" else f"{path.stem}.{name}")
    rows = sorted(rows.items())
    return "\n".join(["// The errors of Nitpick's prelude and library, by the numbers that a program has for them (plan doc 04 §6, WP-34).", "//",
                      "// Made by scripts/gen_npk_errors.py from the pinned compiler's own files. Don't edit it.", "", "mod:npk_errors;", "",
                      f"pub fixed int64:NPK_ERROR_COUNT = {len(rows)}i64;",
                      f"pub fixed int32[{len(rows)}]:NPK_ERROR_NUMBERS = [", *(f"    {'0i32 - ' if n < 0 else ''}{abs(n)}i32{',' if i < len(rows) - 1 else ''}" for i, (n, _) in enumerate(rows)), "];",
                      f"pub fixed string[{len(rows)}]:NPK_ERROR_NAMES = [", *(f'    "{t}"{"," if i < len(rows) - 1 else ""}' for i, (_, t) in enumerate(rows)), "];", ""])


made = make()
if "--check" in sys.argv:
    if not OUT.exists() or OUT.read_text() != made:
        print(f"{OUT.relative_to(ROOT)} isn't what scripts/gen_npk_errors.py makes: run it again")
        sys.exit(1)
else:
    OUT.write_text(made)
