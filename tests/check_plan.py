#!/usr/bin/env python3
"""Gate `plan` (AT-04): the plan, the cases, the scripts and the other documents agree.

- Every package has its files for itself, a card, gates that exist, and only what's there before it.
  What's `done` has all of its files. Checkpoints cover all packages, and one that's `done` has only such.
- Every gate has a package that adds it. scripts/verify_all.sh has those of all packages that are done, and
  no others, and docs/TESTING.md and the workflow name them.
- The ledger has every command that gdb has, and no other, each with a package or a reason; the documents
  count them right.
- Doc 02 §9 lists just the cases that gdb does otherwise. A case that a document names is there.
- The codes in doc 02 §10 are numbered without a gap, are those of the program with the same severity, and each
  that the documents name is one of them.
- Each command that npkdebug has or gets has a help text, and no other.
- Links and paths in all documents lead somewhere, or a package is going to make them.

With --self-test it then plants a fault for each of these in a copy, and has to find it there. The first half is npkar's, commit f6a4779.
"""
import collections
import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/cases"))
import harness  # noqa: E402
import run  # noqa: E402

PLAN = ROOT / "roadmap/plan"
faults = []


def fault(where, what):
    faults.append(f"{where}: {what}")


def read(path):
    return (ROOT / path).read_text()


def tracked():
    """The files of the repository, also those that aren't committed yet."""
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [name for name in out.splitlines() if (ROOT / name).exists()]


FILES = tracked()
DOCS = [name for name in FILES if name.endswith(".md")]
WORK, CARDS = (next(PLAN.glob(f"{n}-*.md")).read_text() for n in ("06", "07"))
RULES = next(PLAN.glob("02-*.md")).read_text()


def rows(text, first):
    """The cells of the rows whose first cell begins with `first`."""
    for line in text.splitlines():
        if line.startswith("| ") and line[2:].lstrip("*`").startswith(first):
            yield [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def code(cell):
    return re.findall(r"`([^`]+)`", cell)


def expand(cell):
    """Names of packages or gates in a cell, `A`..`B` written out."""
    out = []
    for a, b in re.findall(r"`((?:WP|AT)-\d\d)`(?:(?:\.\.| to )`((?:WP|AT)-\d\d)`)?", cell):
        kind, low = a.split("-")
        out += [f"{kind}-{n:02}" for n in range(int(low), int((b or a).split("-")[1]) + 1)]
    return out


# --- packages and checkpoints -----------------------------------------------------------

packages = {}
for cells in rows(WORK.split("## 3. ")[1].split("## 4. ")[0], "WP-"):
    if len(cells) != 7:
        fault("doc 06 §3", f"a row with {len(cells)} cells: {cells[0]}")
        continue
    ports = re.fullmatch(r"`(.*) -> (.*)`", cells[4])
    take, give = ([p for p in side.split(", ") if p != "NONE"] for side in ports.groups()) if ports else ([], [])
    packages[code(cells[0])[0]] = dict(stage=int(cells[1]), done=code(cells[2]) == ["done"], state=code(cells[2]), files=code(cells[3]), take=take,
                                       give=give, after=expand(cells[5]), gates=expand(cells[6]))
if list(packages) != [f"WP-{n:02}" for n in range(len(packages))]:
    fault("doc 06 §3", f"the packages aren't numbered one by one: {list(packages)}")

owners, givers = {}, {}
for name, p in packages.items():
    if p["state"] not in (["done"], ["open"]):
        fault(name, f"its state is {p['state']}, and only done and open are known")
    for path in p["files"]:
        for other, owner in owners.items():
            nested = (other.endswith("/") and path.startswith(other)) or (path.endswith("/") and other.startswith(path))
            if path == other or (nested and "tests/cases/pending.txt" not in (path, other)):
                fault(name, f"{path} belongs to {owner} already")
        owners[path] = name
        if p["done"] and not (ROOT / path).exists():
            fault(name, f"it's done, but there's no {path}")
    for port in p["give"]:
        if port in givers:
            fault(name, f"{port} comes from {givers[port]} already")
        givers[port] = name


def before(name):
    """All packages that are done when `name` begins."""
    out, todo = set(), list(packages[name]["after"])
    while todo:
        n = todo.pop()
        if n not in out and n in packages:
            out.add(n)
            todo += packages[n]["after"]
    return out


for name, p in packages.items():
    for other in p["after"]:
        if other not in packages or other >= name:
            fault(name, f"it comes after {other}, which isn't before it")
        elif p["done"] and not packages[other]["done"]:
            fault(name, f"it's done, but {other} isn't")
    for port in p["take"]:
        if givers.get(port) not in before(name):
            fault(name, f"it takes {port}, but {givers.get(port, 'nobody')} isn't among those before it")

PORTS = next(PLAN.glob("00-*.md")).read_text()
catalog = list(rows(PORTS.split("## 4. ")[1].split("## 5. ")[0], "PORT-"))
for cells in catalog:
    port, owner, path = code(cells[0])[0], code(cells[2])[0], code(cells[3])[0]
    if givers.get(port) != owner:
        fault("doc 00 §4", f"{port} is said to come from {owner}, and doc 06 §3 says {givers.get(port)}")
    if path not in packages.get(owner, {}).get("files", []):
        fault("doc 00 §4", f"{path} of {port} isn't {owner}'s")
if f"{len(catalog)} ports" not in PORTS or len(catalog) != len(givers):
    fault("doc 00 §4", f"it has {len(catalog)} ports, and doc 06 §3 has {len(givers)}")

points = list(rows(WORK.split("## 2. ")[1].split("## 3. ")[0], "CP-"))
last = -1
for cells in points:
    end = int(expand(cells[1])[-1][3:])
    if end <= last:
        fault(cells[0], "it doesn't come after the one before it")
    if code(cells[3]) == ["done"] and not all(packages[f"WP-{n:02}"]["done"] for n in range(end + 1)):
        fault(cells[0], "it's done, but not all of its packages are")
    last = end
if last != len(packages) - 1:
    fault("doc 06 §2", "the last checkpoint isn't at the last package")
for what, number in (("Work Packages", len(packages)), ("Checkpoints", len(points)), ("Stages", max(p["stage"] for p in packages.values()))):
    if f"{number} {what}" not in WORK.splitlines()[0]:
        fault("doc 06", f"its title should say {number} {what}")

# --- cards ---------------------------------------------------------------------------------

cards = dict(re.findall(r"^### (WP-\d\d) — .*?\n(.*?)(?=^#|\Z)", CARDS, re.M | re.S))
if list(cards) != list(packages):
    fault("doc 07", f"cards and packages differ: {sorted(set(cards) ^ set(packages)) or 'in their order'}")
for name, text in cards.items():
    for part in ["**Do.**", "**Done when**"] + (["**Read.**"] if name != "WP-00" else []) + (["**As built.**"] if packages.get(name, {}).get("done") else []):
        if part not in text:
            fault(f"doc 07, {name}", f"there's no {part}")

# --- gates ---------------------------------------------------------------------------------

gates = {}
for cells in rows(WORK.split("## 4. ")[1].split("## 5. ")[0], "AT-"):
    names = code(cells[1])
    if " to " in cells[1]:
        stem = names[0].rstrip("0123456789")
        names = [f"{stem}{n}" for n in range(int(names[0][len(stem):]), int(names[1][len(stem):]) + 1)]
    gates[code(cells[0])[0]] = dict(names=names, by=code(cells[2])[0])
if list(gates) != [f"AT-{n:02}" for n in range(1, len(gates) + 1)] or f"{len(gates)} Gates" not in WORK.splitlines()[0]:
    fault("doc 06 §4", f"the gates aren't numbered one by one, or the title has another number than {len(gates)}")
for name, p in packages.items():
    for gate in p["gates"]:
        if gate not in gates:
            fault(name, f"there's no gate {gate}")
        elif gates[gate]["by"] > name:
            fault(name, f"{gate} is made later, by {gates[gate]['by']}")
for gate, g in gates.items():
    if gate not in packages.get(g["by"], {}).get("gates", []):
        fault(gate, f"{g['by']} is said to add it, but doesn't name it")

listed = subprocess.run(["bash", ROOT / "scripts/verify_all.sh", "--list"], capture_output=True, text=True).stdout.splitlines()
have = {line.split()[0]: line for line in listed}
due = {n: gate for gate, g in gates.items() for n in g["names"] if packages.get(g["by"], {}).get("done")}
for name in due.keys() - have.keys():
    fault("scripts/verify_all.sh", f"there's no gate {name}, though {gates[due[name]]['by']} is done")
for name, line in have.items():
    gate = next((gate for gate, g in gates.items() if name in g["names"]), None)
    if gate is None:
        fault("scripts/verify_all.sh", f"doc 06 §4 has no gate {name}")
    elif gate not in line:
        fault("scripts/verify_all.sh", f"{name} is {gate}, and the list doesn't say so")
    if f"`{name}`" not in read("docs/TESTING.md"):
        fault("docs/TESTING.md", f"it doesn't name the gate {name}")
workflow = read(".github/workflows/ci.yml")
for name in re.findall(r"--skip (\S+)", workflow):
    if name not in have:
        fault(".github/workflows/ci.yml", f"it leaves out {name}, which there isn't")
    if not re.search(rf"^#\s+{re.escape(name)}\b", workflow, re.M):
        fault(".github/workflows/ci.yml", f"its head doesn't say why {name} is left out")
shares = re.findall(r"run: planted, part: (\d+)/(\d+)", workflow)
if sorted(shares) != [(str(i + 1), str(len(shares))) for i in range(len(shares))] or not shares:
    fault(".github/workflows/ci.yml", "its machines don't share all planted faults")

# --- the help ---

helped = {re.split(r"\\x01", m)[0] for m in re.findall(r'^    "((?:[^"\\]|\\.)*)",?$', read("src/cmd/help_texts.npk"), re.M)}
named = {m[0]: m[1] for m in re.findall(r'^    "([^,|"]+)[^|"]*\|{1,2}(WP-\d+(?: own)?|out[^"]*)"', read("src/cmd/gdb_names.npk").split("]:SETTINGS")[0], re.M)}
for name in sorted({n for n, why in named.items() if why.startswith("WP")} ^ helped):
    fault("src/cmd/help_texts.npk", f"{name} has no help" if name in named else f"there's help for {name}, which is no command of npkdebug's")

# --- the ledger ------------------------------------------------------------------------------

LEDGER = "roadmap/plan/commands.tsv"
REASONS = {"other", "inside", "python", "old"}
ledger = {}
for number, line in enumerate(read(LEDGER).splitlines(), 1):
    if line.startswith("#"):
        continue
    name, where, *why = line.split("\t")
    if name in ledger:
        fault(f"{LEDGER}:{number}", f"{name} is there twice")
    if why in (["own"], ["untold"]) and where in packages:
        ledger[name] = [where, *why]
        continue
    if (where == "out") != bool(why) or (why and why[0] not in REASONS) or (where != "out" and where not in packages):
        fault(f"{LEDGER}:{number}", f"{name} has neither a package that there is, nor a reason: {where} {' '.join(why)}")
    ledger[name] = [where, *why]


def entry(command):
    """The row of the ledger that counts for a command."""
    command = re.sub("^show ", "set ", command)
    words = command.split(" ")
    return next((n for n in [command] + [" ".join(words[:i]) + " *" for i in range(len(words) - 1, 0, -1)] if n in ledger), None)


said = subprocess.run([*run.GDB, "-q", "-nx", "-batch", "-ex", "set width 0", "-ex", "help all"], capture_output=True, text=True, env=dict(os.environ, LC_ALL="C.UTF-8")).stdout
commands = {m[1].split(",")[0] for m in re.finditer(r"^([^ \n].*?) -- ", said, re.M)}
if len(commands) < 1000:
    fault("gdb", f"it names only {len(commands)} commands")
for command in sorted(commands):
    if entry(command) is None:
        fault(LEDGER, f"gdb's {command} isn't there")
own = {name for name, row in ledger.items() if row[-1] == "own"}
untold = {name for name, row in ledger.items() if row[-1] == "untold"}
for name in sorted(untold):
    if "Undefined" in subprocess.run([*run.GDB, "-q", "-nx", "-batch", "-ex", f"help {name}"], capture_output=True, text=True).stderr:
        fault(LEDGER, f"{name} is there, and gdb has no such command")
for name in sorted(ledger.keys() - {entry(c) for c in commands} - own - untold):
    fault(LEDGER, f"{name} is there, and gdb has no such command")
for name in sorted(own & commands):
    fault(LEDGER, f"{name} is said to be npkdebug's own, and gdb has it")
for name in sorted(untold & commands):
    fault(LEDGER, f"gdb does tell of {name}")
counts = collections.Counter(ledger[entry(c)][-1] if ledger[entry(c)][0] == "out" else "in" for c in commands if entry(c))
TOLD = [f"{len(commands):,}", f"{counts['in']:,} are brought and {len(commands) - counts['in']} are left out", f"{counts['inside']} about gdb's insides",
        f"{counts['other']} for other processors", f"{counts['python']} for Python", f"{counts['old']} old ones"]
for words in TOLD:
    if words not in RULES.split("## 11. ")[1]:
        fault("doc 02 §11", f"it should say {words}")
for name in ("README.md", "roadmap/plan/README.md"):
    if f"{counts['in']:,}" not in read(name) or f"{len(commands):,}" not in read(name):
        fault(name, f"it should say that {counts['in']:,} of {len(commands):,} commands are planned")

# --- cases and codes ------------------------------------------------------------------------

CASES = harness.load()
table = {}
for cells in rows(RULES.split("## 9. ")[1].split("## 10. ")[0], "case:"):
    table[code(cells[0])[0].removeprefix("case:")] = cells[1]
marked = {name: case.differs[0] for name, case in CASES.items() if case.differs}
for name in sorted(marked.keys() - table.keys()):
    fault("doc 02 §9", f"gdb differs in the case {name}, and there's no row for it")
for name in sorted(table.keys() - marked.keys()):
    fault("doc 02 §9", f"there's a row for {name}, but no such case, or gdb doesn't differ there")
for name in sorted(table.keys() & marked.keys()):
    if table[name] != marked[name]:
        fault("doc 02 §9", f"{name} has the reason {table[name]}, and the case says {marked[name]}")

codes = [code(cells[0])[0] for cells in rows(RULES.split("## 10. ")[1], "NPKDEBUG-")]
severities = {code(cells[0])[0]: cells[1] for cells in rows(RULES.split("## 10. ")[1], "NPKDEBUG-")}
if packages["WP-01"]["done"]:
    built = dict(re.findall(r'name: "(NPKDEBUG-[A-Z]+-\d{3})", severity: Severity\.(\w+), text: "[^"]+"', read("src/contracts/diag_catalog.npk")))
    for c in sorted(severities.keys() | built.keys()):
        if severities.get(c) != built.get(c):
            fault("src/contracts/diag_catalog.npk", f"{c} is {built.get(c, 'missing')}, and doc 02 §10 says {severities.get(c, 'nothing')}")
by_kind = collections.defaultdict(list)
for c in codes:
    by_kind[c[:-4]].append(int(c[-3:]))
for kind, numbers in by_kind.items():
    if numbers != list(range(1, len(numbers) + 1)):
        fault("doc 02 §10", f"{kind} has the numbers {numbers}")

# --- all documents ----------------------------------------------------------------------------


def slugs(text):
    seen = collections.Counter()
    for heading in re.findall(r"^#+ (.*)$", re.sub(r"^```.*?^```$", "", text, flags=re.M | re.S), re.M):
        plain = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", plain.lower()).replace(" ", "-")
        yield slug if not seen[slug] else f"{slug}-{seen[slug]}"
        seen[slug] += 1


PATH = re.compile(r"(?:src|tests|scripts|docs|roadmap|research|\.github)/[\w./-]*")
number = len(CASES)
for name in DOCS:
    text, folder = read(name), (ROOT / name).parent
    for link in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"https?:", link):
            continue
        path, _, anchor = link.partition("#")
        target = (folder / path).resolve() if path else ROOT / name
        if not target.exists():
            fault(name, f"the link {link} leads nowhere")
        elif anchor and anchor not in slugs(target.read_text()):
            fault(name, f"{link}: there's no such heading")
    for case in re.findall(r"case:(\w+)", text):
        if case not in CASES:
            fault(name, f"there's no case {case}")
    for c in re.findall(r"NPKDEBUG-[A-Z]+-\d{3}", text):
        if c not in codes:
            fault(name, f"doc 02 §10 has no {c}")
    for wp in re.findall(r"WP-\d\d", text):
        if wp not in packages:
            fault(name, f"there's no package {wp}")
    for span in re.findall(r"`([^`\n]+)`", text):
        if "../" in span or "npkrt.ll" in span or " > " in span:
            continue  # another repository's, or an example
        for path in PATH.findall(span):
            path = path.rstrip(".")
            if (ROOT / path).exists() or any(path == o or (o.endswith("/") and path.startswith(o)) or (path.endswith("/") and o.startswith(path)) for o in owners):
                continue
            fault(name, f"there's no {path}, and no package makes it")
    for told in re.findall(r"\b(\d+) (?:cases|small talks)\b", text):
        if int(told) > 100 and int(told) != number:
            fault(name, f"it says {told} cases, and there are {number}")
    for told in re.findall(r"\b(\d+) of them show where npkdebug does better", text):
        if int(told) != len(table):
            fault(name, f"it says that {told} cases show a difference, and there are {len(table)}")

# --- faults on purpose --------------------------------------------------------------------------------

D0, D2, D6, D7 = ("roadmap/plan/" + n for n in ("00-ARCHITECTURE-AND-NITPICK-STRESS-MATRIX.md", "02-COMMANDS-AND-ANSWERS-SPEC.md",
                                                   "06-MASTER-PARALLEL-EXECUTION-PLAN.md", "07-WORK-PACKAGE-CARDS.md"))
# file, what's there, what's put in its place, and words that the checker has to say about it
PLANTED = [
    (D6, "`src/cmd/find.npk`, `src/cmd/dump.npk`", "`src/cmd/find.npk`, `src/insn/insn_text.npk`", "belongs to WP-18"),
    (D6, "| `WP-56` | 10 | `open` |", "| `WP-56` | 10 | `done` |", "there's no tests/trophies/rung4_large.py"),
    (D6, "`PORT-04, PORT-08 -> PORT-09`", "`PORT-04, PORT-10 -> PORT-09`", "it takes PORT-10"),
    (D6, "| the ladder; version 0.1.0 | `open` |", "| the ladder; version 0.1.0 | `done` |", "not all of its packages"),
    (D0, "| `WP-20` | `src/insn/decode.npk` |", "| `WP-21` | `src/insn/decode.npk` |", "PORT-10 is said to come from WP-21"),
    (D6, "58 Work Packages", "57 Work Packages", "58 Work Packages"),
    (D6, "| `AT-12` | `malformed` | `WP-14` |", "| `AT-12` | `malformed` | `WP-15` |", "WP-15 is said to add it"),
    (D6, "| `AT-04` | `plan` |", "| `AT-04` | `plans` |", "no gate plans"),
    (D7, "### WP-13 — Split", "### WP-31 — Split", "WP-13"),
    (D7, "**Do.** `serve.npk`:", "`serve.npk`:", "there's no **Do.**"),
    (D2, "| `case:nitpick_names_are_whole` | C |", "| `case:nitpick_names_are_whole` | A |", "the case says C"),
    (D2, "| `case:recording_knows_every_instruction` | D |", "| `case:registers_are_values` | D |", "there's no row for it"),
    (D2, "| `NPKDEBUG-RUN-005` | Error | no register for that, or it can't be set |\n", "", "NPKDEBUG-RUN"),
    (D2, "(`case:find_searches_memory`)", "(`case:find_searches_the_moon`)", "no case find_searches_the_moon"),
    ("src/contracts/diag_catalog.npk", "NPKDEBUG-TAPE-003\", severity: Severity.Fatal", "NPKDEBUG-TAPE-003\", severity: Severity.Error", "NPKDEBUG-TAPE-003 is Error"),
    (LEDGER, "rbreak\tWP-24\n", "", "gdb's rbreak isn't there"),
    (LEDGER, "rbreak\tWP-24\n", "rbreak\tWP-24\nrbreek\tWP-24\n", "gdb has no such command"),
    (LEDGER, "guile\tout\tpython\n", "guile\tout\n", "guile has neither"),
    (LEDGER, "\nstop\tWP-37\n", "\nstop\tout\told\n", "are left out"),
    ("src/cmd/help_texts.npk", '    "until\\x01', '    "untill\\x01', "until has no help"),
    ("tests/cases/nitpick.talk", "differs: C it takes the last part of a Nitpick name for an index\n", "", "gdb doesn't differ there"),
    ("scripts/verify_all.sh", "|AT-01: ", "|AT-02: ", "seed is AT-01"),
    (".github/workflows/ci.yml", "--skip nikos", "--skip nikos --skip seed", "why seed is left out"),
    (".github/workflows/ci.yml", "part: 3/4", "part: 2/4", "don't share all planted faults"),
    ("docs/TESTING.md", "| `seed` | AT-01 |", "| `sead` | AT-01 |", "doesn't name the gate seed"),
    ("docs/TESTING.md", "(#writing-a-case)", "(#writing-cases)", "no such heading"),
    ("README.md", "(docs/TESTING.md)", "(docs/TESTS.md)", "leads nowhere"),
    ("README.md", f"{number} cases: small talks", f"{number - 1} cases: small talks", f"it says {number - 1} cases"),
    ("README.md", f"{len(table)} of them show", f"{len(table) + 1} of them show", f"it says that {len(table) + 1} cases"),
    ("AGENTS.md", "`scripts/build.sh` is", "`scripts/make.sh` is", "there's no scripts/make.sh"),
]


def plant(numbered):
    """One fault in a copy of its own. An empty text if it's found."""
    name, there, instead, words = numbered
    with tempfile.TemporaryDirectory(prefix="npkdebug-plan-") as folder:
        copy = pathlib.Path(folder)
        for f in FILES:
            (copy / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, copy / f)
        subprocess.run(["git", "init", "-q"], cwd=copy, check=True)
        text = (copy / name).read_text()
        (copy / name).write_text(text.replace(there, instead))
        r = subprocess.run([sys.executable, copy / "tests/check_plan.py"], capture_output=True, text=True)
        if there in text and r.returncode == 1 and words in r.stdout:
            return ""
        return f"planted in {name}, and not found: {instead!r}\n{r.stdout[-600:]}{r.stderr[-600:]}"


print("\n".join(faults) or f"{len(packages)} packages, {len(gates)} gates, {len(points)} checkpoints, {len(commands)} commands, {len(table)} differences and {len(DOCS)} documents agree")
if faults:
    sys.exit(1)
if "--self-test" in sys.argv:
    # On GitHub only a few of the faults of tests/planted.py are planted each time. So a change of the code mustn't leave one without its place
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests/cases")]
    import planted  # noqa: E402
    gone = [f"tests/planted.py: there's no {there!r} any more in {path}" for path, there, *_ in planted.PLANTED if there not in read(path)]
    if gone:
        print("\n".join(gone))
        sys.exit(1)
    # These take a while and ask gdb a lot, so they're done once, and not in each copy
    for words in (["scripts/gen_commands.py", "--check"], ["scripts/gen_printable.py", "--check"], ["scripts/gen_signals.py", "--check"], ["scripts/gen_npk_errors.py", "--check"], ["scripts/gen_views.py", "--check"], ["scripts/gen_charsets.py", "--check"], ["tests/views.py", "--self-test"]):
        r = subprocess.run([sys.executable, *words], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout + r.stderr)
            sys.exit(1)
    with concurrent.futures.ThreadPoolExecutor(min(8, len(os.sched_getaffinity(0)))) as pool:
        missed = [m for m in pool.map(plant, PLANTED) if m]
    print("\n".join(missed) or f"each of {len(PLANTED)} planted faults is found")
    sys.exit(1 if missed else 0)
