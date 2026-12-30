#!/usr/bin/env python3
"""Writes src/live/signal_names.npk: the signals in gdb's order, with what gdb does about each and the kernel's number.

    scripts/gen_signals.py [--check]

The names, the answers of `info signals` and the words come from the gdb that stands beside us, the numbers from the
C library. With --check nothing is written, and it's an error if the file would change.
"""
import pathlib
import re
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "src/live/signal_names.npk"
HEAD = """// The signals in the order of `info signals`: name, whether the program stops, whether it's said, whether the program gets it,
// the kernel's number or -1, and what it means (doc 03 §7, WP-27). Made by scripts/gen_signals.py from what gdb answers.

mod:signal_names;

"""


def rows():
    text = subprocess.run(["gdb", "-q", "-nx", "-batch", "-ex", "info signals"], capture_output=True, text=True, check=True).stdout
    for line in text.splitlines():
        m = re.match(r"(\S+)\s+(Yes|No)\t(Yes|No)\t(Yes|No)\t\t(.*)$", line)
        if not m:
            continue
        name = m.group(1)
        number = getattr(signal, name, None)
        if number is None:
            rt = re.fullmatch(r"SIG(\d+)", name)
            number = int(rt.group(1)) if rt and int(rt.group(1)) <= 64 else -1
        # Two names for one number: the kernel's own is SIGIO
        if name == "SIGPOLL":
            number = -1
        yield "|".join([name, m.group(2)[0] + m.group(3)[0] + m.group(4)[0], str(int(number)), m.group(5)])


def main():
    all_rows = list(rows())
    text = HEAD + "pub fixed int64:SIGNAL_ROWS = %di64;\npub fixed string[%d]:SIGNALS = [\n" % (len(all_rows), len(all_rows))
    text += ",\n".join('    "%s"' % row for row in all_rows) + "\n];\n"
    if "--check" in sys.argv[1:]:
        if not FILE.exists() or FILE.read_text() != text:
            sys.exit("%s isn't what scripts/gen_signals.py makes" % FILE.relative_to(ROOT))
        return
    FILE.write_text(text)


main()
