#!/usr/bin/env python3
"""Gate `self-test` (AT-03): the cases notice a debugger that's wrong.

Each of FAULTS stands between a case and gdb, and changes what's asked or what's said. The case that's named for it
has to fail then, and the same case has to hold when nothing is changed. The harness itself gets some odd input too.
"""
import concurrent.futures
import os
import pathlib
import subprocess
import sys
import tempfile

import harness
import run

# What a wrapper does to gdb's arguments (`words`) or to its output (`text`), and a case that has to notice.
FAULTS = [
    ("a value is wrong", "text = text.replace(b'= 41', b'= 42')", "an_expression_has_a_type_without_a_running_program"),
    ("a sign is lost", "text = text.replace(b'= -300', b'= 300')", "numbers_are_printed_by_their_type"),
    ("a frame is missing", "text = b'\\n'.join(x for x in text.split(b'\\n') if not x.startswith(b'#2'))", "a_backtrace_names_functions_arguments_and_lines"),
    ("a line is off by one", "text = text.replace(b'calls.c:8', b'calls.c:9')", "a_condition_decides"),
    ("a condition is ignored", "words = [w.split(' if ')[0] for w in words]", "a_condition_decides"),
    ("next is step", "words = ['step' if w == 'next' else w for w in words]", "next_goes_over_a_recursion"),
    ("a watchpoint stops too often", "words = [w.replace('watch kept if kept > 4', 'watch kept') for w in words]", "a_condition_on_a_watchpoint"),
    ("an answer has a line too many", "text = text.replace(b'$1 = ', b'(yes)\\n$1 = ')", "enums_are_names_or_flags_or_numbers"),
    ("an answer comes twice", "text = text.replace(b'type = place\\n', b'type = place\\ntype = place\\n')", "whatis_names_and_ptype_opens"),
    ("it says nothing", "text = b''", "enums_are_names_or_flags_or_numbers"),
    ("it dies on the way", "words = [w.replace('print here', 'quit') for w in words]", "structures_show_their_fields"),
    ("it doesn't end", "words = [w.replace('print here', 'shell sleep 60') for w in words]", "structures_show_their_fields"),
    ("an error is swallowed", "errors = b''.join(x for x in errors.splitlines(True) if x.startswith(b'-=-'))", "the_input_of_an_expression_can_be_wrong"),
    ("an error is made up", "errors = errors.replace(b'-=-=-4-=-=-\\n', b'-=-=-4-=-=-\\nNo.\\n')", "enums_are_names_or_flags_or_numbers"),
    ("nothing is built yet", "errors = errors.replace(b'-=-\\n', b'-=-\\nnpkdebug doesn\\'t have it yet\\n')", "watching_what_is_not_there"),
    ("a fault ends with code 1", "code = 1", "enums_are_names_or_flags_or_numbers"),
]
WRAPPER = """#!/usr/bin/env python3
import subprocess, sys
words, code = sys.argv[1:], None
{before}
r = subprocess.run({tool!r} + words, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
text, errors = r.stdout, r.stderr
{after}
sys.stdout.buffer.write(text)
sys.stderr.buffer.write(errors)
sys.exit(r.returncode if code is None else code)
"""


def main():
    cases = harness.load()
    used = [cases[name] for _, _, name in FAULTS]
    harness.build_all({c.program for c in used if c.program})
    bad = []
    with tempfile.TemporaryDirectory(prefix="npkdebug-faults-") as folder:
        def wrapper(i, change):
            path = pathlib.Path(folder, str(i))
            before = change.startswith("words")
            path.write_text(WRAPPER.format(tool=run.GDB, before=change if before else "", after="" if before else change))
            path.chmod(0o755)
            return [str(path)]

        # All are written before the first one runs: a program that's still open for writing can't be started.
        plain = [("", name, wrapper("none-" + name, "pass")) for name in sorted({name for _, _, name in FAULTS})]
        faulty = [(what, name, wrapper(i, change)) for i, (what, change, name) in enumerate(FAULTS)]
        with concurrent.futures.ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
            for (what, name, _), wrong in zip(plain + faulty, pool.map(lambda t: harness.try_case(t[2], cases[t[1]], 10 if t[0] == "it doesn't end" else harness.LIMIT)[0], plain + faulty)):
                if wrong and not what:
                    bad.append(f"{name} should hold when nothing is changed: {wrong}")
                elif what and not wrong:
                    bad.append(f"{name} doesn't notice that {what}")

        # A case that's said to fail, and passes, is a fault too
        pending = pathlib.Path(folder, "list")
        pending.write_text("numbers_are_printed_by_their_type\n")
        r = subprocess.run([sys.executable, run.__file__, "--tool", wrapper("pending", "pass")[0], "--pending", str(pending), "numbers_are_printed_by_their_type"],
                           capture_output=True, text=True)
        if r.returncode != 1 or "take it off" not in r.stdout:
            bad.append(f"a case that passes stays on the list of those that can't: {r.stdout}{r.stderr}")

    # The rules for answers
    for want, got, right in [
        (["a {addr} b"], ["a 0x4011a6 b"], True), (["a {addr} b"], ["a 4011a6 b"], False), (["{far}"], ["0x7ffff7c9e4a2"], True), (["{far}"], ["0x77c9e4a2"], False), (["{n}"], ["12"], True), (["{n}"], ["x"], False),
        (["{...}", "end"], ["1", "2", "end"], True), (["{...}", "end"], ["end"], True), (["{...}", "end"], ["1", "2"], False),
        (["a{*}"], ["a b c"], True), (["a{*}"], ["a", "b"], False), (["a.c"], ["abc"], False),
        (["a {n}    b"], ["a 12 b"], True), (["a b"], ["a  b"], False), (["a   {addr}"], ["a  0x1"], False), (["  Id   Target Id     Frame"], ["  Id   Target Id  Frame"], True),
        (["  a"], [" a"], False), (["{n}\t{n}"], ["1\t2"], True), (["{n}\t{n}"], ["1 2"], False), ([], ["a"], False), (["a"], [], False),
    ]:
        if harness.fits(want, got) != right:
            bad.append(f"{want} and {got} should {'' if right else 'not '}fit")
    for text in ("> print 1\n", "== Big\n", "== a\nprogram: nosuch\n> run\n", "== a\ndiffers: Q why\n> run\n", "== a\n>> run\nhello\n"):
        with tempfile.NamedTemporaryFile("w", suffix=".talk") as f:
            f.write(text)
            f.flush()
            try:
                harness.parse(pathlib.Path(f.name))
                bad.append(f"{text!r} is taken for a good file of cases")
            except SystemExit:
                pass
    print("\n".join(bad) or f"the cases notice each of {len(FAULTS)} faulty debuggers")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
