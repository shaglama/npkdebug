#!/usr/bin/env python3
"""Makes src/cmd/gdb_names.npk: every command and setting that gdb has, for npkdebug to know by name.

    scripts/gen_commands.py [--check]

What's asked of gdb: the names of its commands with their short forms (`help all`), and for each setting that the ledger
(roadmap/plan/commands.tsv) gives to a package its value at the start, the values that it takes (`complete set X`), and
the sentence of `show X`. That's asked twice, with another value set the second time, so that the place of the value in
the sentence shows itself. With --check the file isn't written but compared, which the gate `plan` does.
"""
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import run  # noqa: E402

OUT = ROOT / "src/cmd/gdb_names.npk"
GDB = [*run.GDB, "-q", "-nx", "-batch"]
FIRST = ["-ex", "set width 0", "-ex", "set height 0"]
HOLE = "\x01"
# What depends on where gdb runs, or isn't gdb's to say here
OWN_VALUE = {
    "history filename": "", "debug-file-directory": "/usr/lib/debug", "prompt": "(npkdebug) ", "cwd": "", "environment": "", "width": "80", "height": "24",
    "confirm": "on", "listsize": "10", "language": "auto", "check range": "auto", "case-sensitive": "auto",
    "logging enabled": "off", "mem inaccessible-by-default": "on",
    "radix": "10", "output-radix": "10", "host-charset": "auto", "target-charset": "auto", "target-wide-charset": "auto", "sysroot": "", "disassembler-options": "",
    "architecture": "auto", "solib-search-path": "", "history size": "256", "editing": "off", "style enabled": "off", "charset": "auto", "data-directory": "", "print sevenbit-strings": "off",
    "auto-load safe-path": "",
}


# The same for sentences
OWN_SENTENCE = {
    "disable-randomization": f"Disabling randomization of debuggee's virtual address space is {HOLE}.",
    "cwd": f"Current working directory that will be used when starting the inferior is \"{HOLE}\".\x02\x03You have not set the inferior's current working directory.\n"
           "The inferior will inherit npkdebug's cwd if native debugging, or the remote\nserver's cwd if remote debugging.",
    "architecture": f"The target architecture is set to \"{HOLE}\".\x02auto\x03The target architecture is set to \"auto\" (currently \"i386:x86-64\").",
}
OWN_SENTENCE["auto-load safe-path"] = (f"List of directories from which it is safe to auto-load files is {HOLE}.\x02/\x03Auto-load files are safe to load from any directory."
                                       "\x02\x03There is no directory from which it is safe to auto-load files.")
OWN_SENTENCE["history filename"] = f"The filename in which to record the command history is \"{HOLE}\"."
OWN_SENTENCE["auto-load local-gdbinit"] = (f"Auto-loading of .npkdebuginit script from current directory is {HOLE}.")
# Without a recording gdb doesn't take the other direction, and goes on saying the first
OWN_SENTENCE["exec-direction"] = f"The setting exec-direction is \"{HOLE}\".\x02forward\x03Forward.\x02reverse\x03Reverse."
# Names that gdb knows and doesn't list any more. They take part in what a short name could mean.
OLD = ["flushregs", "info auto-load-scripts", "save-tracepoints", "tabset", "target record"]


def ask(commands):
    """What gdb says to each of the commands, in one run."""
    words = [*GDB, *FIRST]
    for i, command in enumerate(commands):
        words += ["-ex", f"echo @@{i}@@\\n"] + [w for c in command.split("\0") for w in ("-ex", c)]
    said = subprocess.run([*words, "-ex", "echo @@end@@\\n"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd="/", env=dict(os.environ, LC_ALL="C.UTF-8", TERM="xterm-256color")).stdout
    parts = re.split(r"@@(\d+|end)@@\n", said)
    out = dict(zip(parts[1::2], parts[2::2]))
    return [out.get(str(i), "").rstrip("\n") for i in range(len(commands))]


def ask_all(commands, size=60):
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        return [a for part in pool.map(ask, [commands[i:i + size] for i in range(0, len(commands), size)]) for a in part]


def ask_apart(names, commands):
    """For each setting its commands. Most settings have nothing to do with each other, and the others get a gdb of their own."""
    alone = [i for i, n in enumerate(names) if re.match(r"width|height|logging|language|radix|input-radix|output-radix|args|cwd|architecture|osabi|charset|record|style enabled|prompt|annotate|history|print", n)]
    rest = [i for i in range(len(names)) if i not in alone]
    said = dict(zip(alone, ask_all([commands[i] for i in alone], 1))) | dict(zip(rest, ask_all([commands[i] for i in rest], 25)))
    return [said[i] for i in range(len(names))]


def ledger():
    rows = {}
    for line in (ROOT / "roadmap/plan/commands.tsv").read_text().splitlines():
        if not line.startswith("#"):
            name, *rest = line.split("\t")
            rows[name] = rest

    def entry(command):
        if command in OLD:
            return ["out", "inside"]
        command = re.sub("^show ", "set ", command)
        words = command.split(" ")
        return rows[next(n for n in [command] + [" ".join(words[:i]) + " *" for i in range(len(words) - 1, 0, -1)] if n in rows)]
    return entry


def own_commands():
    """Those that gdb doesn't have, or doesn't tell of."""
    return [line.split("\t")[0] for line in (ROOT / "roadmap/plan/commands.tsv").read_text().splitlines() if line.endswith(("\town", "\tuntold"))]


def commands_of_gdb():
    said = ask(["help all"])[0]
    return {names[0]: names[1:] for names in (m[1].split(", ") for m in re.finditer(r"^([^ \n].*?) -- ", said, re.M))}


def hidden():
    """Names that gdb doesn't offer when it completes a word, such as `inf` and `brea`."""
    heads = sorted({" ".join(n.split(" ")[:-1]) for names in known.items() for n in (names[0], *names[1])} - {""})
    asked = ["complete " + h + (" " if h else "") for h in ["", *heads]]
    offered = {line for said in ask_all(["set max-completions unlimited"] + asked) for line in said.split("\n")}
    return {n for names in known.items() for n in names[1] if n not in offered}


def hole(first, second, a, b):
    """The sentence with a hole where the value stands, from two sentences with the values `a` and `b`. None if there's no such place."""
    for m in re.finditer(re.escape(a), first) if a else []:
        if first[:m.start()] + b + first[m.end():] == second:
            return first[:m.start()] + HOLE + first[m.end():]
    if not a:
        for i in range(len(first) + 1):
            if first[:i] + b + first[i:] == second:
                return first[:i] + HOLE + first[i:]
    return None


def settings(names):
    """Rows (name, kind, value at the start, values, sentence, what else). gdb's words about a wrong value and about none tell the kind."""
    sentences = ask_all([f"show {n}" for n in names])
    tries = ["qqzz", "", "0", "-1", "-5"]
    replies = ask_apart(names, ["\0".join(f"echo ##\\n\0set {n} {t}\0echo ##\\n\0show {n}" for t in tries) for n in names])
    rows, again = [], []
    for name, sentence, reply in zip(names, sentences, replies):
        parts = [t.strip("\n") for t in re.split(r"^##\n", reply + "\n", flags=re.M)[1:]]
        said = {t: (parts[2 * i], parts[2 * i + 1]) for i, t in enumerate(tries)} if len(parts) == 2 * len(tries) else {t: ("", sentence) for t in tries}
        wrong, none = said["qqzz"][0], said[""][0]
        if name == "auto-load" or "must be followed by the name of a subcommand" in none or none.startswith("List of ") or wrong.startswith("Undefined set "):
            continue                                    # a group: its parts have rows of their own
        choices = re.search(r"Valid arguments are (.*)\.$", none, re.S)
        takes, more = [], []
        if '"on" or "off" expected' in wrong:
            kind, takes = "Switch", ["off", "on"]
        elif '"on", "off" or "auto" expected' in wrong:
            kind, takes = "Tri", ["auto", "off", "on"]
        elif wrong.startswith("Expected integer at"):
            kind, takes = "Colour", re.findall(r'"(\w+)"', none)
        elif choices:
            kind, takes = "Choice", choices[1].split(", ")
        elif "No symbol" in wrong:
            kind = "Count" if "unlimited" in none else "Number"
            takes = [w for w in re.findall(r'"([^"]+)"', none) if w != "unlimited"]
            for value in ("0", "-1", "-5"):
                if said[value][0]:
                    continue                            # out of range
                more.append(("=" if "unlimited" in said[value][1] else "") + value)
        else:
            kind = "Text"
            more = [none] if none.startswith("Argument required") else []
        rows.append([name, kind, None, takes, sentence, more])
    # What's said for each value that there is, or for two that show where a value stands
    asked = []
    for name, kind, _, takes, _, _ in rows:
        tries = {"Switch": ["on", "off"], "Tri": takes, "Number": ["77", "78", "0", "1"], "Choice": takes, "Colour": ["red", "blue"], "Count": ["77", "78", "unlimited", "0", "1", *takes], "Text": ["77", "78", "qqq", "rrr"]}[kind]
        asked.append([(v, f"set {name} {v}\0echo ##\\n\0show {name}") for v in tries])
    said = ask_apart([row[0] for row in rows], ["\0".join(f"echo ##\\n\0{c}" for _, c in tries) for tries in asked])
    for i, row in enumerate(rows):
        name, kind, _, takes, start_sentence, _ = row
        parts = [t.strip("\n") for t in re.split(r"^##\n", said[i] + "\n", flags=re.M)[1:]]
        by_value = dict(zip([v for v, _ in asked[i]], parts[1::2]))
        if "=0" in row[5]:
            by_value.pop("0", None)                  # that's `unlimited`
        pairs = [("qqq", "rrr"), ("77", "78")] if kind == "Text" else [("77", "78")] if kind in ("Count", "Number") else [("red", "blue")] if kind == "Colour" else [(takes[0], takes[1])] if len(takes) > 1 else []
        template = None
        for v, w in pairs:
            if not template and v in by_value and w in by_value and by_value[v] != by_value[w]:
                template = hole(by_value[v], by_value[w], v, w)
        if kind in ("Text", "Colour"):
            by_value = {}                            # they were only there to find the place
        # The value at the start is what stands in the gap, or the one with the same sentence
        start = None
        if template:
            before, _, behind = template.partition(HOLE)
            if start_sentence.startswith(before) and start_sentence.endswith(behind) and len(start_sentence) >= len(before + behind):
                start = start_sentence[len(before):len(start_sentence) - len(behind)]
        if start is None or (kind in ("Switch", "Tri", "Choice") and start not in takes):
            start = next((v for v, t in by_value.items() if t == start_sentence), None)
        if start is None and kind in ("Switch", "Tri", "Choice"):
            start = next((v for v in takes if re.search(rf"\b{re.escape(v)}\b", start_sentence)), None)
        if start is None:
            now = re.search(r'"([^"]*)"\.?$', start_sentence) or re.search(r"(?:is|are|to|in) ([^\s\"]+?)\.?$", start_sentence)
            start = now[1] if now else ""
        start = OWN_VALUE.get(name, start)
        if kind == "Choice" and start not in takes and takes:
            start = "auto" if "auto" in takes else takes[0]
        row[2] = start
        if not template:
            template = f"The setting {name} is \"{HOLE}\"."
        special = {v: t for v, t in by_value.items() if v not in ("77", "78") and t != template.replace(HOLE, v) and t}
        if start not in special and start_sentence and name not in OWN_VALUE and start_sentence != template.replace(HOLE, start):
            special[start] = start_sentence
        row[4] = OWN_SENTENCE[name] if name in OWN_SENTENCE else template + "".join(f"\x02{v}\x03{t}" for v, t in special.items())
    return rows


def text(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace(HOLE, "\\x01").replace("\x02", "\\x02").replace("\x03", "\\x03") + '"'


def constant(prefix, name):
    odd = {"+": "PLUS", "-": "MINUS", "<": "LESS", ">": "MORE", "!": "BANG", "|": "BAR"}
    return prefix + "_" + re.sub(r"[^A-Z0-9]", "_", odd.get(name, name).upper())


known = {}


def make():
    known.update(commands_of_gdb())
    known.update({n: [] for n in [*OLD, *own_commands()]})
    entry = ledger()
    # Commands: those with a name of their own. The settings have a table for themselves.
    commands = sorted(n for n in known if not re.match(r"(set|show) ", n))
    names = sorted(n[4:] for n in known if n.startswith("set ") and entry(n)[0] != "out" and "show " + n[4:] in known)
    rows = settings(names)
    out_settings = sorted({n[4:] for n in known if re.match("set ", n) and entry(n)[0] == "out"})
    lines = ["// Every command and setting of gdb 17.1 by name, and the commands that are npkdebug's own (plan doc 02 §2 and §11, WP-06).", "//",
             "// Made by scripts/gen_commands.py from what gdb says of itself, and from roadmap/plan/commands.tsv. Don't edit it: change",
             "// the ledger or the script and run it again. The gate `plan` looks that it's up to date.", "", "mod:gdb_names;", "",
             f"pub fixed int64:COMMAND_COUNT = {len(commands)}i64;", f"pub fixed int64:SETTING_COUNT = {len(rows)}i64;", ""]
    lines += [f"pub fixed int64:{constant('C', n)} = {i}i64;" for i, n in enumerate(commands) if n not in OLD] + [""]
    lines += [f"pub fixed int64:{constant('S', r[0])} = {i}i64;" for i, r in enumerate(rows)] + [""]
    shy = hidden()
    lines += ["// A command, its other names behind commas, and behind a bar the package that brings it, or why it's left out. A name with",
              "// ~ in front is known, but isn't offered when a word is completed. `own` stands behind the package of one that gdb doesn't have"]
    lines += [f"pub fixed string[{len(commands)}]:COMMANDS = ["] + [f"    {text(','.join([n, *(('~' if a in shy else '') + a for a in known[n])]) + '|' + ' '.join(w for w in entry(n) if w != 'untold'))}{',' if i < len(commands) - 1 else ''}" for i, n in enumerate(commands)] + ["];", ""]
    lines += ["// A setting, its kind, its value at the start, the values that it takes, its package, and: for numbers which of 0, -1 and",
              "// other negative ones it takes, with = in front if that means `unlimited`; for text what's said if there's none"]
    lines += [f"pub fixed string[{len(rows)}]:SETTINGS = ["]
    lines += [f"    {text('|'.join([n, kind, start, ' '.join(takes), entry('set ' + n)[0], ' '.join(more)]))}{',' if i < len(rows) - 1 else ''}" for i, (n, kind, start, takes, _, more) in enumerate(rows)] + ["];", ""]
    lines += ["// The sentence of `show`, with the value in the place of \\x01. Behind it, each time after a \\x02, a value that has another",
              "// sentence, a \\x03, and that one"]
    lines += [f"pub fixed string[{len(rows)}]:SENTENCES = ["] + [f"    {text(r[4])}{',' if i < len(rows) - 1 else ''}" for i, r in enumerate(rows)] + ["];", ""]
    lines += ["// Settings that are left out, and why"]
    lines += [f"pub fixed string[{len(out_settings)}]:SETTINGS_OUT = ["] + [f"    {text(n + '|' + entry('set ' + n)[1])}{',' if i < len(out_settings) - 1 else ''}" for i, n in enumerate(out_settings)] + ["];"]
    lines += [f"pub fixed int64:SETTINGS_OUT_COUNT = {len(out_settings)}i64;"]
    short = sorted((a[4:], n[4:]) for n, others in known.items() if n.startswith("set ") for a in others if a.startswith("set "))
    lines += ["", "// Short names of settings and of their groups, and what they stand for"]
    lines += [f"pub fixed string[{len(short)}]:SETTINGS_SHORT = ["] + [f"    {text(a + '|' + n)}{',' if i < len(short) - 1 else ''}" for i, (a, n) in enumerate(short)] + ["];"]
    lines += [f"pub fixed int64:SETTINGS_SHORT_COUNT = {len(short)}i64;"]
    return "\n".join(lines) + "\n"


def main():
    made = make()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != made:
            print(f"{OUT.relative_to(ROOT)} isn't what scripts/gen_commands.py makes: run it again")
            return 1
        return 0
    OUT.write_text(made)
    print(f"{OUT.relative_to(ROOT)}: {made.count('pub fixed int64:C_')} commands and {made.count('pub fixed int64:S_')} settings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
