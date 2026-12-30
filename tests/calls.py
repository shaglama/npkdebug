"""Calls 540 functions with random parameters, for the part `calls` of tests/commands.py (WP-19).

Each function compares what it got with what it should get, counts what's wrong, and gives back a value that's known too. So
it takes a C compiler to say where arguments and results go, and nobody else.
"""
import random
import subprocess

import harness

COUNT = 500
OLD = 40
PLAIN = ["char", "signed char", "unsigned char", "short", "unsigned short", "int", "unsigned int", "long", "unsigned long", "long long", "_Bool", "float", "double", "long double", "__int128", "char *",
         "enum few", "_Complex float", "_Complex double"]
WEIGHTS = [2, 1, 1, 2, 1, 4, 2, 4, 2, 1, 1, 4, 6, 2, 1, 3, 1, 1, 1]


def constant(kind, chance):
    if kind == "_Bool":
        return str(chance.randrange(2))
    if kind == "enum few":
        return chance.choice(["ONE", "TWO", "MANY"])
    if kind == "char *":
        return chance.choice(["texts", "texts + 3", "0"])
    if kind in ("float", "double", "long double"):
        return f"{chance.randrange(-1000, 1000) / 8}{ {'float': 'f', 'long double': 'l'}.get(kind, '')}"
    if kind.startswith("_Complex"):
        end = "f" if "float" in kind else ""
        return f"{chance.randrange(1, 100) / 4}{end} + {chance.randrange(1, 100) / 4}{end} * 1.0{end}i"
    if kind == "__int128":
        return f"((__int128){chance.randrange(1, 1 << 40)} << 60) + {chance.randrange(1 << 30)}"
    bits = {"char": 7, "signed char": 7, "unsigned char": 8, "short": 15, "unsigned short": 16, "int": 31, "unsigned int": 32}.get(kind, 62)
    value = chance.randrange(1 << bits)
    if not kind.startswith("unsigned") and chance.random() < 0.4:
        value = -value
    return str(value) + ("" if bits < 32 else "ul" if value >= 0 else "l")


def program(chance):
    out = ["#include <string.h>", "enum few { ONE = 1, TWO, MANY = 100000 }; char texts[] = \"some text\"; int bad, calls;",
           "typedef float four __attribute__((vector_size(16))); typedef double two __attribute__((vector_size(16)));"]
    structs = []
    for n in range(60):
        fields, values = [], []
        for k in range(chance.choice([1, 1, 2, 2, 3, 4, 6])):
            inner = chance.random()
            if structs and inner < 0.15:
                name, value = chance.choice(structs)
                fields.append(f"{name} f{k};")
                values.append(value)
            elif inner < 0.35:
                kind, size = chance.choice(["char", "short", "int", "float", "double", "long"]), chance.choice([1, 2, 3, 4])
                fields.append(f"{kind} f{k}[{size}];")
                values.append("{" + ", ".join(constant(kind, chance) for _ in range(size)) + "}")
            elif inner < 0.42:
                fields.append(f"int f{k} : {chance.choice([3, 7, 12, 20])};")
                values.append(str(chance.randrange(-4, 4)))
            else:
                kind = chance.choices(PLAIN, WEIGHTS)[0]
                fields.append(f"{kind} f{k};" if not kind.endswith("*") else f"char *f{k};")
                values.append(constant(kind, chance))
        packed = " __attribute__((packed))" if chance.random() < 0.25 else ""
        out.append(f"typedef struct {{ {' '.join(fields)} }}{packed} s{n};")
        structs.append((f"s{n}", "{" + ", ".join(values) + "}"))
    asked = []

    def some():
        pick = chance.random()
        if pick < 0.35:
            return chance.choice(structs)
        if pick < 0.39:
            return "four", "{1.5f, -2, 3, 0.25f}"
        kind = chance.choices(PLAIN, WEIGHTS)[0]
        return kind, constant(kind, chance)

    # The old way to write a function doesn't tell its callers the types, so small numbers and `float` come as `int` and `double`
    old_kinds = ["float", "char", "short", "float", "double", "int", "unsigned char", "long"]
    for n in range(COUNT, COUNT + OLD):
        given = [(kind, constant(kind, chance)) for kind in chance.choices(old_kinds, k=chance.choice([1, 2, 3, 5, 9]))]
        for k, (kind, v) in enumerate(given):
            out.append(f"{kind} a{n}_{k} = {v};")
        checks = " ".join(f"bad += p{k} != a{n}_{k};" for k in range(len(given)))
        out.append(f"float r{n} = {n}.5f; __attribute__((noinline)) float f{n}({', '.join(f'p{k}' for k in range(len(given)))}) {' '.join(f'{kind} p{k};' for k, (kind, _) in enumerate(given))} {{ calls++; {checks} return r{n}; }}")
        asked.append((n, len(given)))
    for n in range(COUNT):
        given = [some() for _ in range(chance.choice([0, 1, 2, 3, 4, 6, 8, 12]))]
        back, value = some()
        for k, (kind, v) in enumerate(given):
            out.append(f"{kind} a{n}_{k} = {v};")
        out.append(f"{back} r{n} = {value};")
        # Without the bytes between its fields, for nobody copies those
        checks = " ".join(f"bad += differs_{n}_{k}(&p{k}, &a{n}_{k});" for k in range(len(given)))
        for k, (kind, _) in enumerate(given):
            out.append(f"static int differs_{n}_{k}({kind} *x, {kind} *y) {{ {kind} c = *x; {kind} d = *y; return {same(kind)}; }}")
        out.append(f"__attribute__((noinline)) {back} f{n}({', '.join(f'{kind} p{k}' for k, (kind, _) in enumerate(given)) or 'void'}) {{ calls++; {checks} return r{n}; }}")
        asked.append((n, len(given)))
    out.append("int main(void) { return bad; }")
    return "\n".join(out) + "\n", asked


def same(kind):
    if kind.startswith("s") and kind[1:].isdigit():
        return "!__extension__({ union { " + kind + " s; unsigned char b[sizeof(" + kind + ")]; } u = {.s = c}, v = {.s = d}; __builtin_clear_padding(&u.s); __builtin_clear_padding(&v.s); !memcmp(u.b, v.b, sizeof u.b); })"
    if kind == "four":
        return "memcmp(&c, &d, sizeof c) != 0"
    return "c != d"


def run(tool, folder):
    """How many calls there were, and what's wrong: the call, what it gave, and what it should give."""
    text, asked = program(random.Random(20261230))
    (folder / "calls.c").write_text(text)
    for level in ("-O0", "-O2"):
        subprocess.run(["gcc", "-std=gnu17", "-g", level, "-w", "-no-pie", "-o", f"calls{level}", "calls.c"], cwd=folder, check=True)
    wrong = []
    for level in ("-O0", "-O2"):
        lines = ["set width 0", "set print elements unlimited", "break main", "run"]
        for n, count in asked:
            lines += [f"echo @{n}:", f"output f{n}({', '.join(f'a{n}_{k}' for k in range(count))})", "echo \\n", f"echo @{n}:", f"output r{n}", "echo \\n", f"echo bad{n}:", "output bad", "echo \\n", "set variable bad = 0"]
        lines += ["output calls", "echo \\n"]
        (folder / "asked").write_text("\n".join(lines) + "\n")
        said = subprocess.run([*tool, "-q", "-nx", "-batch", "-x", "asked", f"calls{level}"], cwd=folder, capture_output=True, text=True, timeout=250, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "SHELL": "/bin/sh", "HOME": str(folder)})
        rows = [line for line in said.stdout.splitlines() if line.startswith(("@", "bad"))]
        if len(rows) != 3 * (COUNT + OLD):
            wrong.append((f"calls {level}: it ends early", f"{3 * (COUNT + OLD)} rows", f"{len(rows)} rows, {said.stdout[-200:]!r} {said.stderr[-300:]!r}"))
        for i in range(0, len(rows) - 2, 3):
            got, want, bad = rows[i:i + 3]
            if got != want:
                wrong.append((f"calls {level}: the result of f{asked[i // 3][0]}", want, got))
            if not bad.endswith(":0"):
                wrong.append((f"calls {level}: the arguments of f{asked[i // 3][0]}", "all are right", f"{bad!r}"))
        if not wrong and said.stdout.split()[-1] != str(COUNT + OLD):
            wrong.append((f"calls {level}: how often a function was called", str(COUNT + OLD), said.stdout.split()[-1]))
    return 4 * (COUNT + OLD), wrong
