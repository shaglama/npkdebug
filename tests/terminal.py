#!/usr/bin/env python3
"""Types into npkdebug at a terminal, and compares what's on the screen then (AT-08).

    tests/terminal.py [--tool PROGRAM] [--show] [WORD...]

Each case is a row of keys. gdb and npkdebug get the same ones, each at a pseudo terminal of its own, and a small terminal
in here draws what they write. Both screens have to look the same. A few cases have keys that gdb doesn't know, or an
answer that's meant to be another one: these say themselves what has to be on the screen.
"""
import argparse
import concurrent.futures
import fcntl
import os
import pathlib
import pty
import re
import select
import signal
import struct
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "cases"))
import harness  # noqa: E402
import run  # noqa: E402

COLUMNS, LINES = 60, 20
UP, DOWN, RIGHT, LEFT, HOME, END, DEL = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D", "\x1b[H", "\x1b[F", "\x1b[3~"
WORD_LEFT, WORD_RIGHT = "\x1b[1;5D", "\x1b[1;5C"
WAIT = "\0"                 # until nothing more is written


def ctrl(c):
    return chr(ord(c) & 31)


def alt(c):
    return "\x1b" + c


# name, keys, and what npkdebug's screen has to contain if gdb isn't asked
CASES = [
    ("a_line_is_typed", ["echo one\\n\r"]),
    ("a_letter_in_the_middle", ["echo oe\\n", LEFT * 3, "n", "\r"]),
    ("the_ends_of_a_line", ["cho x\\n", HOME, "e", END, " \r", ctrl("a") + ctrl("k"), "echo y\\n", ctrl("a"), ctrl("f") * 5, ctrl("d"), "z", ctrl("e"), "\r"]),
    ("words", ["echo one two three\\n", alt("b"), alt("b"), "X", alt("f"), "Y", WORD_LEFT, "Z", WORD_RIGHT, WORD_RIGHT, "\r"]),
    ("what_was_cut_comes_back", ["echo one two", ctrl("w"), ctrl("w"), ctrl("y"), "\\n\r", "echo a b", ctrl("u"), "echo c ", ctrl("y"), "\\n\r"]),
    ("cut_to_the_end", ["echo one two", HOME, alt("f"), ctrl("k"), " x", ctrl("y"), "\\n\r"]),
    ("cut_words", ["echo one-two three", alt("\x7f"), alt("\x7f"), "2", HOME, alt("f"), alt("d"), ctrl("e"), ctrl("y"), "\\n\r"]),
    ("swap_and_change_letters", ["ehco abc def\\n", HOME, RIGHT * 2, ctrl("t"), END, alt("b"), alt("b"), alt("u"), alt("c"), "\r"]),
    ("undo", ["echo one", " two", ctrl("w"), ctrl("_"), "\\n\r"]),
    ("lines_from_before", ["echo 1\\n\r", "echo 2\\n\r", "new", UP, UP, "\r", UP, UP, UP, DOWN, "\r", "ec", UP, DOWN, "ho end\\n\r"]),
    ("an_empty_line_does_the_last_command_again", ["echo again\\n\r", "\r", "\r"]),
    ("a_comment_is_no_command", ["# nothing\r", "echo x\\n\r"]),
    ("search", ["echo apple\\n\r", "echo pear\\n\r", "echo plum\\n\r", ctrl("r"), "app", "\r", ctrl("r"), "p", ctrl("r"), ctrl("r"), WAIT, "\r"]),
    ("search_ends_with_a_key", ["echo apple\\n\r", "echo pear\\n\r", ctrl("r"), "apple", ctrl("e"), "x", "\r"]),
    ("search_is_given_up", ["echo apple\\n\r", "echo k", ctrl("r"), "app", ctrl("g"), "eep\\n\r"]),
    ("the_size_of_the_screen", ["show width\r", "show height\r", "set width 30\r", "show width\r", "set width 0\r", "show width\r"]),
    ("a_prompt_with_colours_and_two_lines", ["set extended-prompt \\w\\n\\[\\e[1m\\]\\f \\p{print elements}\\[\\e[0m\\]> \r", "echo oe\\n", LEFT * 3, "n", "\r", UP, HOME, WAIT, "\r", "set print elements 5\r", "echo x\\n\r"]),
    ("a_prompt_with_colours_of_ones_own", ["set prompt \\001\\033[1m\\002(x)\\001\\033[0m\\002 \r", "echo oe\\n", LEFT * 3, "n", "\r", "show prompt\r"]),
    ("a_line_goes_on_in_the_next_one", ["echo one \\\r", "two \\\r", "three\\n\r", UP, WAIT, "\r"]),
    ("a_line_that_goes_on_is_given_up", ["echo one \\\r", "two", ctrl("c"), WAIT, "echo three\\n\r"], ["(gdb) echo one \\\ntwo\nQuit\n(gdb) echo three\\n\nthree"]),
    ("a_long_line", ["echo " + "0123456789" * 9 + "\\n", HOME, RIGHT * 5, "abc", END, WAIT, "\r"]),
    ("a_line_that_just_fills_the_screen", ["echo above\\n\r", "echo " + "x" * (COLUMNS - 5 - len("(gdb) ") - 2) + "\\n", WAIT, "\x7f" * 3, "\\n\r"]),
    ("a_long_line_is_cut", ["echo " + "0123456789" * 9, ctrl("u"), "echo short\\n\r"]),
    ("completion_of_a_command", ["inf\t\t", ctrl("u"), "undis\t", ctrl("u"), "ech\tdone\\n\r"]),
    ("completion_shows_what_fits", ["info so\t", WAIT, "\t", WAIT, "\t", WAIT, ctrl("u"), "echo x\\n\r"]),
    ("completion_of_a_file", ["shell echo al\t", WAIT, "\t\t", WAIT, "h\t", WAIT, "\r"]),
    ("completion_of_a_folder", ["cd s\t", WAIT, "\r", "echo x\\n\r"]),
    ("completion_with_nothing", ["nosuch\t\t", ctrl("u"), "echo x\\n\r"]),
    ("completion_in_the_middle", ["xinfo", HOME, DEL, "\t", END, ctrl("u"), "echo x\\n\r"]),
    ("a_line_is_left", ["echo no", WAIT, ctrl("c"), WAIT, "echo yes\\n\r"], ["(gdb) echo no\nQuit\n(gdb) echo yes\\n\nyes"]),
    ("letters_of_all_kinds", ["echo Grüße €\\n", LEFT * 2, "\x7f", "x", HOME, "\r"]),
    ("wide_letters", ["echo 日本語\\n", LEFT * 3, "x", END, "\r"]),
    ("the_end", [WAIT, ctrl("d"), WAIT]),
    ("a_question", ["set confirm on\r", "delete\r", "echo x\\n\r"]),
    ("the_next_old_line", ["echo 1\\n\r", "echo 2\\n\r", "echo 3\\n\r", UP * 3, ctrl("o"), WAIT, ctrl("o"), WAIT, "\r"]),
    ("a_letter_as_it_is", ["echo a", ctrl("v"), "\t", "b\\n\r"], ["(gdb) echo a^Ib\\n\na       b"]),
    ("a_long_answer_stops", ["shell seq 1 3\r", "show print\r", WAIT, "\r", WAIT, "q\r", WAIT, "echo x\\n\r"],
     ["--Type <RET> for more, q to quit, c to continue without pagi\nng--q\n(gdb) echo x"]),
    ("keys_of_vi", ["echo one two\\n", WAIT, "\x1b", WAIT, "0wcwONE", "\x1b", WAIT, "$bbx", "u", "A!", WAIT, "\r"], ["vi"], ["ONE two"]),
]

# The same with a program at the terminal: whose keys they are, how the terminal is set, and what Ctrl-C means
WITH_A_PROGRAM = [
    ("a_program_stops_and_goes_on", ["break stop\r", "run a\r", "Ann\r", "up\r", "print name\r", "next\r", "continue\r", "echo x\\n\r"]),
    ("a_program_ends_and_begins_again", ["run\r", "run\r", "echo x\\n\r", "start\r", "kill\r", "echo y\\n\r"]),
    ("a_program_has_its_own_settings", ["break stop\r", "run k\r", "print 1\r", "finish\r", "print 2\r", "continue\r", "q", WAIT, "echo x\\n\r"]),
    ("a_prompt_with_the_place", ["set extended-prompt \\f \\f{level} \\f{pc} \\t \\t{name}> \r", "break stop\r", "run k\r", "up\r", "continue\r", "q", WAIT, "echo x\\n\r"]),
    ("a_function_is_called", ["break stop\r", "run a\r", "Bob\r", "print (int) puts(\"called\")\r", "print ask()\r", "Cy\r", "bt\r", "continue\r", "continue\r"]),
    ("ctrl_c_stops_the_program", ["run w\r", ctrl("c"), WAIT, "print signals\r", "signal 0\r", ctrl("c"), WAIT, "print signals\r", "signal SIGINT\r", "echo x\\n\r"]),
    ("ctrl_c_at_a_step", ["break wait_for\r", "run w\r", "next\r", "next\r", "next\r", "next\r", "next\r", WAIT, ctrl("c"), WAIT, "print signals\r", "echo x\\n\r"]),
    ("ctrl_c_ends_a_loop", ["set $i = 0\r", "while 1\r", "set $i = $i + 1\r", "end\r", ctrl("c"), WAIT, "print $i > 100\r", "echo x\\n\r"]),
    ("ctrl_c_ends_commands_of_ones_own", ["define again\r", "while 1\r", "echo\r", "end\r", "echo never\\n\r", "end\r", "again\r", ctrl("c"), WAIT, "echo x\\n\r"]),
    ("ctrl_c_at_a_question", ["set confirm on\r", "start\r", "kill\r", ctrl("c"), WAIT, "echo x\\n\r", "kill\r", "y\r"],
     ["Kill the program being debugged? (y or n) ^CQuit\n(gdb) echo x\\n\nx\n(gdb) kill\nKill the program being debugged? (y or n) y\n[Inferior 1 "]),
    # gdb lets the program go on at once, and there's no way out
    ("ctrl_c_ends_a_loop_that_goes_on", ["tbreak wait_for\r", "run w\r", "while 1\r", "continue\r", "end\r", ctrl("c"), WAIT, "print signals\r", "echo x\\n\r"],
     ["waiting?^C\nProgram received signal SIGINT, Interrupt.", "\n(gdb) print signals\n$1 = 0\n(gdb) echo x\\n\nx\n"]),
    # gdb writes into the line, and shows no prompt below
    ("a_half_typed_line_comes_again_below_a_stop", ["file {built}/going\r", "y\r", "run &\r", "shell (sleep 0.5; kill -USR1 $(pgrep -P $PPID -x going)) &\r", "echo half", WAIT, WAIT, WAIT, WAIT, " and half\\n\r", "bt -1\r"],
     ["\nProgram received signal SIGUSR1, User defined signal 1.\n", "\n(gdb) echo half and half\\n\nhalf and half\n", "in main () at going.c:"]),
    ("ctrl_c_at_the_prompt_leaves_a_program_alone", ["file {built}/going\r", "y\r", "run &\r", "echo half", ctrl("c"), WAIT, "info program\r", "interrupt\r", WAIT, "print count > 0\r"],
     ["(gdb) echo half", "Thread is now running.", "Program received signal SIGINT, Interrupt.", "$1 = 1"]),
    ("the_program_is_still_there_at_the_end", ["start\r", ctrl("d"), WAIT, "n\r", "echo x\\n\r"]),
]
# What gdb says of itself, and numbers of processes. Both screens are as wide, so a number has to stay as long as it is
OF_ITSELF = re.compile(r"\[Thread debugging using libthread_db enabled\]\nUsing host libthread_db library \"[^\"]*\"\.\n|(?<=process )\d+")


class Screen:
    """As much of a terminal as both programs use."""

    def __init__(self):
        self.rows, self.x, self.y, self.wait = [[]], 0, 0, False
        self.rest = ""

    def put(self, c):
        wide = 2 if re.match("[ᄀ-ᅟ⺀-꓏가-힣豈-﫿＀-｠]", c) else 1
        if self.wait or self.x + wide > COLUMNS:
            self.x, self.y, self.wait = 0, self.y + 1, False
        self.fill()
        row = self.rows[self.y]
        row += [" "] * (self.x - len(row))
        row[self.x:self.x + wide] = [c] + [""] * (wide - 1)
        self.x += wide
        if self.x == COLUMNS:
            self.x, self.wait = COLUMNS - 1, True

    def fill(self):
        while len(self.rows) <= self.y:
            self.rows.append([])

    def write(self, text):
        text = self.rest + text
        self.rest = ""
        i = 0
        while i < len(text):
            c = text[i]
            if c == "\x1b":
                m = re.compile(r"\x1b(?:\[([?]?)([\d;]*)([@-~])|[=>M78]|\][^\a]*\a|\([A-Z0-9])").match(text, i)
                if not m:
                    self.rest = text[i:]
                    return
                i = m.end()
                if m[3] and not m[1]:
                    self.control(m[3], [int(n) if n else 0 for n in m[2].split(";")])
                continue
            i += 1
            if c == "\r":
                self.x, self.wait = 0, False
            elif c == "\n":
                self.y, self.wait = self.y + 1, False
                self.fill()
            elif c == "\b":
                self.x, self.wait = max(0, self.x - (0 if self.wait else 1)), False
            elif c == "\t":
                self.x = min(COLUMNS - 1, (self.x // 8 + 1) * 8)
            elif c >= " ":
                self.put(c)

    def control(self, what, numbers):
        n = max(1, numbers[0])
        self.wait = False if what not in "m" else self.wait
        if what == "A":
            self.y = max(0, self.y - n)
        elif what == "B":
            self.y += n
            self.fill()
        elif what == "C":
            self.x = min(COLUMNS - 1, self.x + n)
        elif what == "D":
            self.x = max(0, self.x - n)
        elif what == "G":
            self.x = n - 1
        elif what == "K":
            self.fill()
            del self.rows[self.y][self.x:]
        elif what == "J":
            self.fill()
            if numbers[0] == 2:
                self.rows, self.y = [[]], 0
            else:
                del self.rows[self.y][self.x:]
                del self.rows[self.y + 1:]
        elif what == "P":
            self.fill()
            del self.rows[self.y][self.x:self.x + n]
        elif what == "@":
            self.fill()
            self.rows[self.y][self.x:self.x] = [" "] * n
        elif what == "H":
            self.x, self.y = 0, 0

    def text(self):
        return "\n".join("".join(r).rstrip() for r in self.rows).rstrip("\n")


def type_into(words, keys, folder, home, patience=1):
    """What's on the screen when all keys were typed, and what the program ended with."""
    process, file = pty.fork()
    if process == 0:
        # Whatever happens, this copy of the test mustn't go on as if it were the test
        try:
            os.chdir(folder)
            # Before the debugger begins, or it may find another size first and write its line anew
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", LINES, COLUMNS, 0, 0))
            env = {"PATH": os.environ["PATH"], "HOME": str(home), "TERM": "xterm", "LC_ALL": "C.UTF-8", "SHELL": "/bin/sh"}
            os.execvpe(words[0], words, env)
        finally:
            os._exit(127)
    screen = Screen()
    over = False
    rest = b""
    written = 0

    def read(quiet, until=None):
        """Reads until nothing has come for `quiet` seconds, or `until` is on the screen."""
        nonlocal over, rest, written
        limit = time.time() + 15
        while not over and time.time() < limit:
            if until and until(screen.text()):
                return
            if select.select([file], [], [], quiet if not until else 0.5)[0]:
                try:
                    got = os.read(file, 65536)
                except OSError:
                    got = b""
                if not got:
                    over = True
                    return
                written += len(got)
                got = rest + got
                cut = len(got)
                while cut and got[cut - 1] & 0xC0 == 0x80:
                    cut -= 1
                if cut and got[cut - 1] >= 0xC0 and len(got) - cut + 1 < (4 if got[cut - 1] >= 0xF0 else 3 if got[cut - 1] >= 0xE0 else 2):
                    cut -= 1
                else:
                    cut = len(got)
                rest = got[cut:]
                screen.write(got[:cut].decode("utf-8", "replace"))
            elif not until:
                return

    read(0, lambda t: t.endswith("(gdb)"))
    # One key after the other, as a person types
    for part in re.findall(r"\0|\x1b(?:\[[\d;]*[A-Za-z~]|[^\[\0])?|[\x01-\x1f\x7f]|[^\x00-\x1f\x7f]+", "".join(keys)):
        if over:
            break
        if part == WAIT:
            read(0.3 * patience)
            continue
        before = written
        os.write(file, part.encode())
        if part == "\r":
            # Until it asks again. Whatever is typed while a command runs, the terminal shows by itself
            limit = time.time() + 5
            while not over and time.time() < limit:
                read(0.02 * patience)
                if written > before and re.search(r"(\(gdb\)|\(y or n\)|--|\?|\n *>)$", screen.text()):
                    break
            continue
        limit = time.time() + 0.15 * patience
        while not over and written == before and time.time() < limit:
            read(0.01)
        read(0.005 * patience)
    # The last line says that all of it was done
    if not over and keys[-1] != WAIT:
        os.write(file, b"echo a\\ndone\\n\r")
        read(0, lambda t: "\ndone\n" in t)
        read(0.05)
    try:
        os.close(file)
        end = time.time() + 5
        while os.waitpid(process, os.WNOHANG)[0] == 0:
            if time.time() > end:
                os.kill(process, signal.SIGKILL)
                end += 100
            time.sleep(0.01)
    except (OSError, ChildProcessError):
        pass
    return screen.text()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    parser.add_argument("--show", action="store_true")
    parser.add_argument("words", nargs="*")
    a = parser.parse_args()
    a.tool = os.path.abspath(a.tool)
    if not os.access(a.tool, os.X_OK):
        parser.error(f"there's no {a.tool}")
    cases = [c for c in [*CASES, *WITH_A_PROGRAM] if not a.words or any(w in c[0] for w in a.words)]
    program = str(harness.build("typed"))
    harness.build("going")
    bad = 0

    def one(case, patience=1):
        name, keys, *more = case
        keys = [k.replace("{built}", str(harness.BUILT)) for k in keys]
        want = more[-1] if more else None
        given = [program] if case in WITH_A_PROGRAM else []
        with tempfile.TemporaryDirectory() as folder:
            home = pathlib.Path(folder, "home")
            home.mkdir()
            if len(more) == 2:
                (home / ".inputrc").write_text("set editing-mode vi\n")
            at = pathlib.Path(folder, "at")
            (at / "sub").mkdir(parents=True)
            for f in ("alpha", "alps", "beta"):
                (at / f).write_text("")
            ours = re.sub(re.escape(folder), "{dir}", type_into([a.tool, "-q", "-nx", "-iex", "set style enabled off", "-iex", "set prompt (gdb) ", "-iex", "set debug-file-directory /nonexistent", *given], keys, at, home, patience))
            if want:
                return name, "\n".join(want), ours, all(w in ours for w in want)
            theirs = re.sub(re.escape(folder), "{dir}", type_into([*run.GDB, "-q", "-nx", "-iex", "set style enabled off", *given], keys, at, home, patience))
            theirs, ours = OF_ITSELF.sub("", theirs), OF_ITSELF.sub("", ours)
            return name, theirs, ours, theirs == ours

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        said = list(pool.map(one, cases))
    # A busy machine can come between two keys. So what fails is tried once more, alone and with more time
    for case, (name, theirs, ours, good) in zip(cases, said):
        if not good:
            name, theirs, ours, good = one(case, 5)
        if a.show and good:
            print(f"== {name}\n{ours}")
        if not good:
            bad += 1
            print(f"{name}: the screens aren't the same\n--- wanted\n{theirs}\n--- npkdebug\n{ours}")
    print(f"{len(cases) - bad} of {len(cases)} cases at a terminal hold")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
