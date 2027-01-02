"""The cases: small talks with a debugger whose right answers are known (plan doc 05 §2, docs/TESTING.md).

A file NAME.talk has any number of them:

    == a_name_that_says_what_holds
    program: calls one two          the program of tests/programs, and its arguments
    differs: C why gdb is wrong     only where npkdebug has to do something else than gdb (plan doc 02 §9)
    >> break leaf                   a command whose answer doesn't matter here
    > print n                       a command, and below it all that it has to say
    $1 = 0
    > print nosuch
    ! No symbol "nosuch" in current context.      an error: there has to be one, in words of one's own
    > source {script}               a command that reads the lines below it that begin with |
    | print 5
    $2 = 5

In an answer {addr} is a number such as 0x4011a6, {far} a whole address in a library or on the stack, {n} one such as 1234, {*} the rest of a word or line,
{dir} the folder of the sources, and a line {...} any number of lines. Empty lines around an answer don't count.
In a line with a process's number, and in the head of a table of such lines, several blanks are as good as any other
number of them: how wide a column is depends on the numbers in it. Everywhere else each blank counts.
"""
import concurrent.futures
import dataclasses
import fcntl
import hashlib
import os
import pathlib
import re
import shlex
import signal
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import turns  # noqa: E402

SOURCES = ROOT / "tests/programs"
# Who starts the tests in the background may have them ignore Ctrl-C, and all programs would inherit that
if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
    signal.signal(signal.SIGINT, signal.default_int_handler)
BUILT = ROOT / "build/programs"
LIMIT = 40          # seconds for one talk. None needs more than two, but the machine may have other work

# --- the programs --------------------------------------------------------------------------------------

# The processor is always named: Ubuntu's GCC for newer machines, which GitHub's have, makes other code by itself.
CC, CXX = "gcc -march=x86-64", "g++ -march=x86-64"
C = CC + " -g -O0 -Wall -no-pie {src} -o {out}"
PROGRAMS = {
    "values": ("values.c", C), "calls": ("calls.c", C), "backs": ("backs.c", C), "rounds": ("rounds.c", C + " -Wl,-z,now"), "leftovers": ("leftovers.c", C), "flags": ("flags.c", C), "flickering": ("flickering.c", C + " -Wl,-z,now"), "crowded": ("crowded.c", C + " -Wl,-z,now"), "queued": ("queued.c", C + " -Wl,-z,now"), "guarded": ("guarded.c", C), "taken": ("taken.c", C + " -Wl,-z,now"), "sudden": ("sudden.c", C), "watched": ("watched.c", C), "signals": ("signals.c", C),
    "threads": ("threads.c", C), "leaving": ("leaving.c", C), "forks": ("forks.c", C), "passes": ("passes.c", C), "sworn": ("sworn.c", C), "loads": ("loads.c", C),
    "calls-pie": ("calls.c", CC + " -g -O0 -pie -fPIE {src} -o {out}"),
    "calls-static": ("calls.c", CC + " -g -O0 -static {src} -o {out}"),
    "calls-stripped": ("calls.c", CC + " -O0 -no-pie -s {src} -o {out}"),
    "calls-symbols": ("calls.c", CC + " -O0 -no-pie {src} -o {out}"),
    "values-dwarf4": ("values.c", CC + " -gdwarf-4 -O0 -no-pie {src} -o {out}"),
    "values-dwarf3": ("values.c", CC + " -gdwarf-3 -gstrict-dwarf -O0 -no-pie {src} -o {out}"),
    "values-split": ("values.c", CC + " -g -gsplit-dwarf -O0 -no-pie {src} -o {out}"),
    "values-packed": ("values.c", CC + " -g -gz=zlib -O0 -no-pie {src} -o {out}"),
    "values-zstd": ("values.c", CC + " -g -gz=zstd -O0 -no-pie {src} -o {out}"),
    "values-types": ("values.c", CC + " -g -fdebug-types-section -O0 -no-pie {src} -o {out}"),
    "values-clang": ("values.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O0 -no-pie -w {src} -o {out}"),
    "fast": ("fast.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    # Bound at the start: where the dynamic linker does that later it saves registers, and some processors leave other bits there each time.
    # Nobody reads them, but tests/tape.py compares all memory. flickering.c is about that
    "logged": ("logged.c", C + " -Wl,-z,now"), "long_way": ("long_way.c", C + " -Wl,-z,now"), "answers": ("answers.c", C + " -Wl,-z,now"),
    "outside": ("outside.c", CC + " -g -O0 -Wall -Wno-unused-result -no-pie -Wl,-z,now {src} -o {out}"),
    "outside-clang": ("outside.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -no-pie -Wl,-z,now -w {src} -o {out}"),
    "refused": ("refused.c", C),
    "aligned": ("aligned.c", CC + " -g -O2 -fno-stack-protector -no-pie {src} -o {out}"),
    "parts": ("parts.c", CC + " -g -O0 -no-pie {src} parts_one.c parts_two.c -o {out}"),
    "pieces": ("pieces.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "casts": ("casts.c", C), "placeless": ("placeless.c", CC + " -g -O2 -no-pie {src} -o {out}"), "twice": ("twice.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "within": ("within.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "pieces-clang": ("pieces.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -no-pie -w {src} -o {out}"),
    "pieces-clang4": ("pieces.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -gdwarf-4 -O2 -ffunction-sections -fdebug-ranges-base-address -no-pie -w {src} -o {out}"),
    # Debug information that isn't all in the program: split off, packed by both tools that do that, shared with another program, or missing
    **{f"parted{n}": ("parted.c", CC + f" {how} -no-pie {{src}} parted_two.c -o {{out}}") for n, how in (("", "-g -O0 -gsplit-dwarf"), ("-fast", "-g -O2 -gsplit-dwarf"), ("-4", "-gdwarf-4 -O2 -gsplit-dwarf"),
                                                                                                     ("-types", "-x c++ -gdwarf-4 -O1 -gsplit-dwarf -fdebug-types-section"), ("-types5", "-x c++ -gdwarf-5 -O0 -gsplit-dwarf -fdebug-types-section"))},
    "parted-packed": ("parted.c", "sh -c '/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -gsplit-dwarf -no-pie {src} parted_two.c -o {out} && /usr/lib/llvm-20/bin/llvm-dwp -e {out} -o {out}.dwp && rm {out}-*.dwo'"),
    "parted-packed4": ("parted.c", "sh -c '" + CC + " -x c++ -gdwarf-4 -O1 -gsplit-dwarf -fdebug-types-section -no-pie {src} parted_two.c -o {out} && ../../scripts/packers.sh dwp -e {out} -o {out}.dwp && rm {out}-*.dwo'"),
    "parted-many": ("parted_many.c", "sh -c 'for i in 0 1 2 3; do for k in 0 1 2 3 4 5 6 7 8 9; do /usr/lib/llvm-20/bin/clang -march=x86-64 -g -O0 -gsplit-dwarf -DPART=$i$k -c {src} -o {out}-$i$k.o || exit 1; done; done; "
                    "gcc -no-pie {out}-*.o -o {out} && /usr/lib/llvm-20/bin/llvm-dwp -e {out} -o {out}.dwp && rm {out}-*'"),
    "parted-missing": ("parted.c", "sh -c '" + CC + " -g -O0 -gsplit-dwarf -no-pie {src} parted_two.c -o {out} && rm {out}-*.dwo'"),
    "parted-shared": ("parted.c", "sh -c '" + CC + " -g -O1 -no-pie {src} parted_two.c -o {out} && " + CC + " -g -O2 -no-pie {src} parted_two.c -o {out}.other && ../../scripts/packers.sh dwz -m {out}.common {out} {out}.other'"),
    "parted-alone": ("parted.c", "sh -c '" + CC + " -g -O1 -no-pie {src} parted_two.c -o {out} && ../../scripts/packers.sh dwz {out}'"),
    # Macros, in each of the ways in which they're written down
    **{f"definitions{n}": ("definitions.c", CC + f" {how} -O0 -no-pie -DFROM_LINE=3 -DBARE '-DWITH_ARGUMENTS(a, b)=a + b' {{src}} -o {{out}}")
       for n, how in (("", "-g3"), ("-4", "-g3 -gdwarf-4"), ("-old", "-g3 -gdwarf-4 -gstrict-dwarf"), ("-split", "-g3 -gsplit-dwarf"))},
    "definitions-clang": ("definitions.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -fdebug-macro -O0 -no-pie -w -DFROM_LINE=3 -DBARE '-DWITH_ARGUMENTS(a, b)=a + b' {src} -o {out}"),
    "tongues": ("tongues.cc", "sh -c '" + CC + " -g -O0 -c tongues_part.c -o {out}.o && " + CC.replace("gcc", "g++") + " -g -O0 -no-pie {src} {out}.o -o {out}'"),
    "oddities": ("oddities.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "renamed": ("renamed.c", CC + " -g -O0 -no-pie {src} -o {out}"), "renamed-fast": ("renamed.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "renamed-clang": ("renamed.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O0 -no-pie -w {src} -o {out}"),
    # With a frame pointer, where the compiler follows each variable, and where it doesn't
    **{f"framed{n}": ("framed.c", CC + f" -g {how} -no-pie {{src}} framed_lists.c framed_plain.c -o {{out}}") for n, how in (("", "-O2 -fno-omit-frame-pointer"), ("-4", "-O1 -gdwarf-4 -fno-omit-frame-pointer"), ("-2", "-O2 -gdwarf-2 -fno-omit-frame-pointer"), ("-blind", "-O2 -fno-omit-frame-pointer -fno-var-tracking"), ("-less", "-O2"), ("-O0", "-O0"))},
    "framed-clang": ("framed.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -fno-omit-frame-pointer -no-pie -w {src} framed_lists.c framed_plain.c -o {out}"),
    # Without any rules for the stack
    "calls-ruleless": ("calls.c", CC + " -g -O0 -fno-asynchronous-unwind-tables -fno-unwind-tables -no-pie {src} -o {out}"),
    "values-ruleless": ("values.c", CC + " -O2 -fno-omit-frame-pointer -fno-asynchronous-unwind-tables -fno-unwind-tables -no-pie -w {src} -o {out}"),
    "fast-ruleless": ("fast.c", CC + " -O2 -fno-asynchronous-unwind-tables -fno-unwind-tables -no-pie {src} -o {out}"),
    "rooms": ("south/room.c", CC + " -g -O0 -no-pie {src} north/room.c -o {out}"),
    "macros": ("macros.c", CC + " -g3 -O0 -no-pie {src} -o {out}"),
    "classes": ("classes.cc", CXX + " -g -O0 -no-pie {src} -o {out}"),
    **{n: (f"{n}.cc", CXX + " -std=c++20 -g -O0 -no-pie {src} -o {out}") for n in ("objects", "shapes", "members", "tables", "thrown", "given", "overloads", "library", "containers", "wrapped", "constness", "arguments", "boxes", "unreadable")},
    # Names of C come first in the debug information, and mustn't be taken for classes
    "virtually": ("virtually.cc", CXX + " -std=c++20 -g -O0 -no-pie -w -x c virtually_names.c -x none {src} -lstdc++ -o {out}"),
    **{f"{n}-fast": (f"{n}.cc", CXX + " -std=c++20 -g -O2 -no-pie {src} -o {out}") for n in ("library", "references", "objects")},
    "objects-clang": ("objects.cc", "/usr/lib/llvm-20/bin/clang++ -std=c++20 -march=x86-64 -g -O0 -no-pie {src} -o {out}"),
    "arguments-clang": ("arguments.cc", "/usr/lib/llvm-20/bin/clang++ -std=c++20 -march=x86-64 -g -O0 -no-pie -w {src} -o {out}"),
    "tables-clang": ("tables.cc", "/usr/lib/llvm-20/bin/clang++ -std=c++20 -march=x86-64 -g -O0 -no-pie {src} -o {out}"),
    "shapes-types": ("shapes.cc", CXX + " -std=c++20 -g -gdwarf-4 -fdebug-types-section -O0 -no-pie {src} -o {out}"),
    "rusty": ("rusty.rs", "../../scripts/rustc.sh --edition 2021 -g -o {out} {src}"),
    "rusty-fast": ("rusty.rs", "../../scripts/rustc.sh --edition 2021 -g -O -o {out} {src}"),
    "rusty-v0": ("rusty.rs", "../../scripts/rustc.sh --edition 2021 -g -C symbol-mangling-version=v0 -o {out} {src}"),
    "bare": ("bare.S", CC + " -g -nostdlib -static {src} -o {out}"),
    "kinds": ("kinds.c", CC + " -std=gnu23 -g -O0 -no-pie {src} -o {out}"),
    "twins": ("twins.c", "sh -c '" + CC + " -g -O2 -shared -fPIC twins_library.c twins_own.c -o {out}.so && " + CC + " -g -O2 -no-pie {src} twins_own.c {out}.so -o {out}'"),
    "parts-again": ("parts.c", CC + " -g -O0 -no-pie {src} parts_one.c parts_two.c -o {out}"),
    "folded": ("folded.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "folded-1": ("folded.c", CC + " -g -O1 -no-pie {src} -o {out}"),
    "folded-2": ("folded.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "folded-clang": ("folded.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -no-pie {src} -o {out}"),
    "registers": ("registers.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "scopes": ("scopes.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "scopes-fast": ("scopes.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "wide": ("wide.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "computed": ("computed.c", CC + " -g -O2 -no-pie {src} -o {out}"),
    "scopes-clang": ("scopes.c", "/usr/lib/llvm-20/bin/clang -march=x86-64 -g -O2 -no-pie {src} -o {out}"),
    "nested": ("nested.S", CC + " -nostdlib -static -no-pie {src} -o {out}"),
    "layouts": ("layouts.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "beginnings": ("beginnings.S", CC + " -g -no-pie {src} -o {out}"),
    "assembled": ("assembled.c", CC + " -g -O0 -no-pie {src} assembled_part.S -o {out}"),
    "assembled-cpp": ("assembled.cc", CXX + " -g -O0 -no-pie {src} assembled_part.S -o {out}"),
    "flagged": ("flagged.c", C + " -Wl,-z,now"),
    "resting": ("resting.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "chosen": ("chosen.c", CC + " -g -O0 -no-pie -Wl,-z,lazy {src} -o {out}"),
    "chosen-bare": ("chosen.c", CC + " -O0 -no-pie -Wl,-z,now {src} -o {out}"),
    "spaces": ("spaces.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "counter.so": ("counter.c", CC + " -g -O0 -shared -fPIC {src} -o {out}"),
    "plugin.so": ("plugin.c", CC + " -g -shared -fPIC {src} -o {out}"),
    "plain.so": ("plugin.c", CC + " -shared -fPIC {src} -o {out}"),
    "lending-late.so": ("lending_library.c", CC + " -Dlent=late -g -O0 -shared -fPIC {src} -o {out}"),
    "lending-far.so": ("lending_library.c", CC + " -Dlent=far -g -O0 -shared -fPIC {src} -o {out}"),
    "lending-near.so": ("lending_library.c", CC + " -Dlent=near -O0 -shared -fPIC -ftls-model=initial-exec {src} -o {out}"),
    "dirt.so": ("dirt.c", CC + " -shared -fPIC {src} -o {out}"),
    "family": ("family.c", C),
    "lends": ("lends.c", C),
    "reads": ("reads.c", C),
    "busy": ("busy.c", C), "going": ("going.c", C), "talking": ("talking.c", C), "crowd": ("crowd.c", C.replace("-O0", "-O1")), "sizes": ("sizes.c", C), "large": ("large.c", CC + " -g -O0 -no-pie -w {src} -o {out}"), "left-out": ("left_out.c", CC + " -g -O0 -no-pie -ffunction-sections -fdata-sections -Wl,--gc-sections {src} -o {out}"),
   
    "named": ("named.c", CC + " -g -O0 -no-pie -w {src} -o {out}"), "explored": ("explored.c", CC + " -g -O0 -no-pie -w {src} -o {out}"), "explored-too": ("explored_too.cc", CXX + " -g -O0 -no-pie -w {src} -o {out}"),
    "holds": ("holds.rs", "../../scripts/rustc.sh --edition 2021 -g -o {out} {src}"),
    **{f"{n}-libcxx": (f"{n}.cc", "../../scripts/clangxx.sh -std=c++20 -march=x86-64 -g -O0 -no-pie -w {src} -o {out}") for n in ("containers", "wrapped")},
    "mixed": ("mixed.cc", CXX + " -g -O0 -no-pie -w {src} -x c mixed_part.c -x none -o {out}"),
    "typed": ("typed.c", C),
    "coloured": ("coloured.c", C),
    "coloured-cpp": ("coloured.cc", CXX + " -g -O0 -no-pie {src} -o {out}"),
    "stays": ("stays.c", C),
    "cancelled": ("cancelled.c", C),
    "pointed": ("pointed.c", C),
    "tails": ("tails.c", CC + " -g -O2 -no-pie -Wl,-z,lazy {src} -o {out}"),
    "doubles": ("doubles.c", CC + " -O0 -no-pie {src} doubles_a.c doubles_b.c -o {out}"),
    "lending": ("lending.c", "sh -c '" + CC + " -g -O0 -shared -fPIC lending_library.c -o {out}.so && " + CC + " -g -O0 -no-pie {src} {out}.so -o {out}'"),
    "handled": ("handled.c", CC + " -g -O0 -no-pie {src} -o {out}"),
    "traps": ("traps.npk", "scripts/build.sh -O0 {src} {out}"),
    "ends": ("ends.c", "gcc -g -O0 {src} -o {out}"),
    "locked": ("locked.c", "gcc -g -O0 -pthread {src} -o {out}"),
    "errors": ("errors.npk", "scripts/build.sh -O0 {src} {out}"),
    "errors-fast": ("errors.npk", "scripts/build.sh -O2 {src} {out}"),
}

# The libraries that a program loads by itself while it runs. Without them it would do something else, and so would the debuggers
LOADED = {"spaces": ["counter.so"], "loads": ["plugin.so"], "lending": ["lending-late.so", "lending-far.so", "lending-near.so"]}


def build(name):
    """The program's path. It's made anew when its source, the command or the compiler's pin has changed."""
    for library in LOADED.get(name, ()):
        build(library)
    source, command = PROGRAMS[name]
    out = BUILT / name
    path = SOURCES / source
    nitpick = path.suffix == ".npk"
    more = b"".join(p.read_bytes() for p in sorted(SOURCES.glob(path.stem + "[_.]*")) if p != path)
    text = path.read_bytes() + more + command.encode() + ((ROOT / "tests/tools.toml").read_bytes() if nitpick else b"")
    stamp, mark = BUILT / f".{name}.made", hashlib.sha256(text).hexdigest()
    BUILT.mkdir(parents=True, exist_ok=True)
    # Several gates run side by side and want the same programs. The first one makes it, and the others wait.
    with open(BUILT / f".{name}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if out.exists() and stamp.exists() and stamp.read_text() == mark:
            # Git writes a source anew when it goes from one branch to another, and a debugger warns of one that's younger than its program
            # The same goes for its library and its other sources
            sources = [path, *SOURCES.glob(path.stem + "[_.]*")]
            for made in [out, *BUILT.glob(name + ".*")]:
                if made.stat().st_mtime < max(p.stat().st_mtime for p in sources):
                    os.utime(made)
            return out
        stamp.unlink(missing_ok=True)
        # The compiler runs beside the source, so that the debug information has the short name.
        words = [w.format(src=path if nitpick else source, out=out) for w in shlex.split(command)]
        with turns.turn():
            r = subprocess.run(words, cwd=ROOT if nitpick else SOURCES, env={"LLVM_BIN": "/usr/lib/llvm-20/bin", **os.environ}, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"tests/programs/{source} can't be compiled for {name}:\n{r.stdout}{r.stderr}")
        stamp.write_text(mark)
    return out


def build_all(names=PROGRAMS):
    with concurrent.futures.ThreadPoolExecutor() as pool:
        list(pool.map(build, names))


# --- the talks ------------------------------------------------------------------------------------------


@dataclasses.dataclass
class Step:
    command: str
    counts: bool            # its answer is compared
    says: list              # lines
    error: str = None
    script: str = ""


@dataclasses.dataclass
class Case:
    name: str
    file: str
    line: int
    program: str = ""
    args: list = dataclasses.field(default_factory=list)
    differs: str = ""       # letter and reason, if gdb does something else
    beside: str = ""        # a program that runs already. `{pid}` in a command is its number
    stays: bool = True      # and it has to be there afterwards, unless `ends` stands behind its name
    steps: list = dataclasses.field(default_factory=list)


def parse(path):
    out, case = [], None
    for number, line in enumerate(path.read_text().splitlines(), 1):
        where = f"{path.name}:{number}"
        if line.startswith("== "):
            case = Case(line[3:].strip(), path.name, number)
            if not re.fullmatch(r"[a-z0-9_]+", case.name):
                raise SystemExit(f"{where}: a case can't be called {case.name!r}")
            out.append(case)
        elif case is None:
            if line and not line.startswith("#"):
                raise SystemExit(f"{where}: this is in front of the first case")
        elif line.startswith((">> ", "> ")):
            mark, _, command = line.partition(" ")
            case.steps.append(Step(command, mark == ">", []))
        elif not case.steps:
            key, _, value = line.partition(": ")
            if key == "program" and value.split()[0] in PROGRAMS:
                case.program, *case.args = value.split()
            elif key == "beside" and value.split()[0] in PROGRAMS:
                case.beside, case.stays = value.split()[0], value.split()[1:] != ["ends"]
            elif key == "differs" and re.match(r"[A-E] \S", value):
                case.differs = value
            elif line:
                raise SystemExit(f"{where}: {line!r} is neither a program that there is, nor a difference")
        elif line.startswith("|"):
            case.steps[-1].script += line[2:] + "\n"
        elif line.startswith("! "):
            case.steps[-1].error = line[2:]
        elif case.steps[-1].counts:
            case.steps[-1].says.append(line)
        elif line:
            raise SystemExit(f"{where}: an answer to a command with >>, whose answer doesn't count")
    for case in out:
        for step in case.steps:
            step.says = trim(step.says)
    return out


def trim(lines):
    lines = [line.rstrip() for line in lines]
    while lines and not lines[0]:
        lines = lines[1:]
    while lines and not lines[-1]:
        lines = lines[:-1]
    return lines


def load():
    cases = [case for path in sorted((ROOT / "tests/cases").glob("*.talk")) for case in parse(path)]
    names = [case.name for case in cases]
    for name in names:
        if names.count(name) > 1:
            raise SystemExit(f"there's more than one case {name}")
    return {case.name: case for case in cases}


# --- one talk with a debugger ----------------------------------------------------------------------------

MARK = "-=-=-{}-=-=-"
SETTINGS = ["set width 0", "set height 0", "set confirm off"]
# What gdb says of itself and not of the program (plan doc 02 §9, letter E).
OF_ITSELF = re.compile(r"\[Thread debugging using libthread_db enabled\]|Using host libthread_db library .*|"
                       r"warning: Error disabling address space randomization: .*|warning: could not find '\.gnu_debugaltlink' file.*")


def talk(tool, case, folder, limit):
    """What the debugger says to each command: a list of (output, errors), and how it ended."""
    beside = subprocess.Popen([str(BUILT / case.beside)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, start_new_session=True) if case.beside else None
    if beside:
        beside.stdout.readline()                               # it says when it's ready
    try:
        said, ended = talk_with(tool, case, folder, limit, str(beside.pid) if beside else "")
        if beside and case.stays:
            ended = left_behind(beside) or ended
        return said, ended
    finally:
        if beside:
            beside.kill()
            beside.wait()
            beside.stdout.close()


def left_behind(process):
    """What's wrong with a program that somebody was attached to: it has to go on as if nothing had been."""
    if process.poll() is not None:
        return f"the program beside has ended with {process.returncode}"
    said = dict(line.split(":", 1) for line in pathlib.Path(f"/proc/{process.pid}/status").read_text().splitlines())
    if said["TracerPid"].strip() != "0" or said["State"].split()[0] not in "SR":
        return f"the program beside is left with state {said['State'].strip()} and tracer {said['TracerPid'].strip()}"
    return ""


def talk_with(tool, case, folder, limit, number):
    words = [*tool, "-q", "-nx", "-batch"]
    for command in SETTINGS:
        words += ["-ex", command]
    for i, step in enumerate(case.steps):
        words += ["-ex", f"echo {MARK.format(i)}\\n", "-ex", f"shell echo {MARK.format(i)} >&2", "-ex", step.command.replace("{pid}", number).replace("{built}", str(BUILT)).replace("{dir}", str(SOURCES)).replace("{script}", f"{folder}/{i}.gdb")]
        if step.script:
            pathlib.Path(f"{folder}/{i}.gdb").write_text(step.script)
    words += ["-ex", f"echo {MARK.format('end')}\\n", "-ex", f"shell echo {MARK.format('end')} >&2"]
    if case.program:
        words += ["--args", str(BUILT / case.program), *(a.replace("{built}", str(BUILT)) for a in case.args)]
    env = {"PATH": os.environ["PATH"], "HOME": folder, "TERM": "dumb", "LC_ALL": "C.UTF-8", "SHELL": "/bin/sh", "DEBUGINFOD_URLS": ""}
    with open(f"{folder}/out", "a+b") as out, open(f"{folder}/err", "a+b") as err:
        # In a group of its own, so that nothing stays behind. Files and not pipes, for the same
        # reason, and opened for appending: a checkpoint of gdb sets back the position in what its program has open.
        p = subprocess.Popen(words, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        try:
            ended = f"exit code {p.wait(limit)}"
        except subprocess.TimeoutExpired:
            ended = f"no end after {limit} seconds"
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        parts = []
        for f in (out, err):
            f.seek(0)
            parts.append(split(f.read().decode("utf-8", "backslashreplace"), len(case.steps)))
    return list(zip(*parts)), ended


def split(text, count):
    """The lines behind each mark. A mark that isn't there leaves None."""
    out = [None] * count
    pieces = re.split(MARK.format(r"(\d+|end)") + r"\n", text)
    for number, body in zip(pieces[1::2], pieces[2::2]):
        if number != "end":
            out[int(number)] = trim([line for line in body.split("\n") if not OF_ITSELF.fullmatch(line)])
    last = max((i for i in range(count) if out[i] is not None), default=None)
    if last is not None and (len(pieces) < 2 or pieces[-2] != "end"):
        out[last].append("(and here the talk ends too early)")
    # What npkdebug forgot to give back is only noticed when it ends
    if last is not None and "something is wrong in npkdebug itself" in pieces[-1]:
        out[last].append("(and npkdebug has a defect when it ends)")
    return out


HOLES = {"{addr}": r"0x[0-9a-f]+", "{far}": r"0x7[0-9a-f]{11}", "{n}": r"\d+", "{*}": r".*", "{dir}": re.escape(str(SOURCES)), "{built}": re.escape(str(BUILT))}

PARTS = re.compile(r"(\{(?:addr|far|n|\*|dir|built)\}|(?<=\S)  +(?=\S))")


TABLE = re.compile(r"\{n\}|^\s*(?:Id|Num) +(?:Active +)?(?:Target Id|Description) ")


def fits(want, got):
    """Whether the lines `got` are what `want` says."""
    pattern = ""
    for line in want:
        loose = TABLE.search(line) is not None
        if line == "{...}":
            pattern += r"(?:.*\n)*?"
        else:
            pattern += "".join(HOLES.get(p) or (" +" if loose and len(p) > 1 and not p.strip(" ") else re.escape(p)) for p in PARTS.split(line)) + r"\n"
    return re.fullmatch(pattern, "".join(line + "\n" for line in got)) is not None


# How npkdebug refuses a command that it doesn't have (plan doc 02 §11). That's never the error that a case asks for.
NOT_YET = "npkdebug doesn't have"


def judge(case, said, ended):
    """What's wrong, or an empty text."""
    for step, (out, err) in zip(case.steps, said):
        if out is None or err is None:
            return f"it never came to \"{step.command}\" ({ended})"
        if out and out[-1].startswith("(and here"):
            return f"it ended at \"{step.command}\" ({ended})\n" + "\n".join("    " + line for line in out + err)
        if any(e.startswith(NOT_YET) for e in err):
            return f"\"{step.command}\" isn't built yet"
        if step.counts:
            if not fits(step.says, out):
                show = ["    it should say:"] + ["      " + x for x in step.says] + ["    it says:"] + ["      " + x for x in out + ["! " + e for e in err]]
                return f"\"{step.command}\"\n" + "\n".join(show)
            if step.error is not None and not err:
                return f"\"{step.command}\" has to be an error, and none is reported"
            # Where gdb does otherwise, the words are our own
            if case.differs and step.error and not fits([step.error, "{...}"], err):
                return f"\"{step.command}\" reports another error: {err[0]}"
            if step.error is None and err and not any("warning" in e for e in err[:1]):
                return f"\"{step.command}\" reports an error: {err[0]}"
    return "" if ended == "exit code 0" or case.steps[-1].error is not None else ended


def try_case(tool, case, limit=LIMIT):
    with turns.turn(), tempfile.TemporaryDirectory(prefix="npkdebug-case-") as folder:
        said, ended = talk(tool, case, folder, limit)
        return judge(case, said, ended), said
