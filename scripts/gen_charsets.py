#!/usr/bin/env python3
"""Makes src/value/charset_tables.npk: which character each byte is, for all character sets that have one byte for each.

    scripts/gen_charsets.py [--check]

The names are those that gdb takes for `set target-charset`, and what the bytes mean the C library says (`iconv`). A set with
several bytes for a character isn't among them, but for UTF-8, which npkdebug knows without a table. With --check the file isn't written
but compared, which the gate `plan` does.
"""
import ctypes
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "src/value/charset_tables.npk"
NONE = 0xFFFD                    # what a byte is that means nothing
FAILED = ctypes.c_size_t(-1).value


def one_by_one(libc, name):
    """The character of each byte, or None if some of them need another one behind them."""
    way = libc.iconv_open(b"UTF-32LE", name.encode())
    if way in (None, ctypes.c_void_p(-1).value):
        raise SystemExit(f"the C library doesn't know {name}")
    out = []
    for byte in range(256):
        libc.iconv(way, None, None, None, None)
        given, room = ctypes.create_string_buffer(bytes([byte]), 1), ctypes.create_string_buffer(64)
        at, left = ctypes.c_void_p(ctypes.addressof(given)), ctypes.c_size_t(1)
        to, free = ctypes.c_void_p(ctypes.addressof(room)), ctypes.c_size_t(64)
        said = libc.iconv(way, ctypes.byref(at), ctypes.byref(left), ctypes.byref(to), ctypes.byref(free))
        if said == FAILED:
            if ctypes.get_errno() == 22:                     # EINVAL: there's more to come
                out = None
                break
            out.append(NONE)
            continue
        libc.iconv(way, None, None, ctypes.byref(to), ctypes.byref(free))         # some wait whether an accent follows
        out.append(int.from_bytes(room.raw[:4], "little") if free.value <= 60 else NONE)
    libc.iconv_close(way)
    return out


def text():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.iconv_open.restype, libc.iconv_open.argtypes = ctypes.c_void_p, [ctypes.c_char_p] * 2
    libc.iconv.restype, libc.iconv.argtypes = ctypes.c_size_t, [ctypes.c_void_p] * 5
    libc.iconv_close.argtypes = [ctypes.c_void_p]
    names = re.search(r'"target-charset\|Choice\|auto\|auto ([^|]*)\|', (ROOT / "src/cmd/gdb_names.npk").read_text())[1].split()
    tables = {}
    for name in names:
        row = one_by_one(libc, name)
        if row:
            tables.setdefault(tuple(row), []).append(name)
    rows = []
    for row, own in tables.items():
        # Most have ASCII in their lower half, and that isn't written down each time
        plain = row[:128] == tuple(range(128))
        signs = "".join(f"\\x{c:02x}" if c < 32 or c == 127 or chr(c) in '"\\' else chr(c) for c in row[128 if plain else 0:])
        rows.append(f'    "{" ".join(own)}\\x01{"A" if plain else "F"}{signs}",')
    return "\n".join(["// Character sets with one byte for each character. Made by scripts/gen_charsets.py.", "//", "// A row has the names of a set, \\x01, and the characters of its bytes: all 256 behind an F, or those from 128 on behind an A, if the",
                      "// others are ASCII. U+FFFD stands for a byte that means nothing.", "", "mod:charset_tables;", "",
                      f"pub fixed int64:CHARSET_COUNT = {len(rows)}i64;", f"pub fixed string[{len(rows)}]:CHARSETS = [", *rows, "];", ""])


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        if FILE.read_text() != text():
            raise SystemExit(f"{FILE.name} isn't what the C library says")
    else:
        FILE.write_text(text())
