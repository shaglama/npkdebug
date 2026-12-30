#!/usr/bin/env python3
"""Makes src/live/syscall_names.npk: the system calls of 64-bit x86 by their numbers, with the groups that gdb puts them in (plan doc 03
§7, WP-27).

    scripts/gen_syscalls.py

The names are those of the kernel's header, /usr/include/x86_64-linux-gnu/asm/unistd_64.h. gdb says which of them it knows, for
its own list may be shorter or longer than that of the machine, and which are in each of its groups.
"""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADER = pathlib.Path("/usr/include/x86_64-linux-gnu/asm/unistd_64.h")


def gdb(commands):
    words = [w for c in commands for w in ("-ex", c)]
    return subprocess.run(["gdb", "-q", "-nx", "-batch", "-ex", "set width 0", "-ex", "set architecture i386:x86-64", *words], capture_output=True, text=True, check=True).stdout


def main():
    header = {int(n): name for name, n in re.findall(r"#define __NR_(\w+) (\d+)", HEADER.read_text())}
    known = {int(n): name for name, n in re.findall(r"\(syscall '(\w+)' \[(\d+)\]\)", gdb([f"catch syscall {n}" for n in range(600)]))}
    for n, name in sorted((header.items() | known.items()) - (header.items() & known.items())):
        print(f"only {'in the header' if n in header and header[n] == name else 'known to gdb'}: {n} {name}")
    groups = re.findall(r"group:(\w+)", gdb(["complete catch syscall group:"]))
    of = {n: [] for n in known}
    for g in groups:
        for n in re.findall(r"\[(\d+)\]", gdb([f"catch syscall group:{g}"])):
            of[int(n)].append(g)
    rows = [f"{known[n]}{''.join(' ' + g for g in of[n])}" if n in known else "" for n in range(max(known) + 1)]
    out = ["// The system calls of 64-bit x86 by their numbers, and behind each name the groups that it's in.", "//",
           "// Made by scripts/gen_syscalls.py from the kernel's header and gdb's answers (plan doc 03 §7, WP-27). Don't edit it; run that again.", "", "mod:syscall_names;", "",
           f"pub fixed int64:SYSCALL_ROWS = {len(rows)}i64;", f"pub fixed string[{len(rows)}]:SYSCALLS = ["]
    out += [f'    "{r}"' + ("," if i + 1 < len(rows) else "") for i, r in enumerate(rows)]
    out += ["];", f"pub fixed string[{len(groups)}]:SYSCALL_GROUPS = [{', '.join(chr(34) + g + chr(34) for g in groups)}];", f"pub fixed int64:SYSCALL_GROUP_COUNT = {len(groups)}i64;", ""]
    (ROOT / "src/live/syscall_names.npk").write_text("\n".join(out))
    print(f"{len(known)} system calls in {len(groups)} groups")


if __name__ == "__main__":
    main()
