#!/usr/bin/env python3
"""Makes src/value/printable.npk: which characters can be shown.

    scripts/gen_printable.py [--check]

That's for the C library to say, for gdb asks it too (`iswprint` in the locale C.UTF-8): characters that nobody has given a meaning
yet, and those that only steer, are shown by their numbers. With --check the file isn't written but compared, which the gate `plan` does.
"""
import ctypes
import pathlib
import sys

FILE = pathlib.Path(__file__).resolve().parent.parent / "src/value/printable.npk"


def ranges():
    libc = ctypes.CDLL(None)
    libc.setlocale.restype = ctypes.c_char_p
    if not libc.setlocale(6, b"C.UTF-8"):
        raise SystemExit("there's no locale C.UTF-8")
    out, begin = [], None
    for c in range(32, 0x110001):
        good = c < 0x110000 and libc.iswprint(ctypes.c_uint(c)) != 0
        if good and begin is None:
            begin = c
        if not good and begin is not None:
            out.append((begin, c - 1))
            begin = None
    return out


def text():
    found = ranges()
    lines = ["// The characters that can be shown, as the C library has them: from, to, from, to. Made by scripts/gen_printable.py.", "", "mod:printable;", "",
             f"fixed int64:RANGES = {len(found)}i64;", f"fixed uint32[{2 * len(found)}]:SHOWN = ["]
    numbers = [f"{n}u32" for pair in found for n in pair]
    lines += ["    " + ", ".join(numbers[i:i + 16]) + ("," if i + 16 < len(numbers) else "") for i in range(0, len(numbers), 16)]
    lines += ["];", "", "pub func:can_be_shown = bool(uint32:c) never fails {", "    int64:low = 0i64;", "    int64:high = RANGES;",
              "    while (low < high) decreases high - low {", "        int64:middle = (low + high) / 2i64;", "        if (c > SHOWN[(middle * 2i64) + 1i64]) { low = middle + 1i64; } else { high = middle; }", "    }",
              "    if (low >= RANGES) { pass false; }", "    pass c >= SHOWN[low * 2i64];", "};", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        if FILE.read_text() != text():
            raise SystemExit(f"{FILE.name} isn't what the C library says")
    else:
        FILE.write_text(text())
