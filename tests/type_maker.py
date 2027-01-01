#!/usr/bin/env python3
"""Makes C files with types of all sorts, by numbers: the same number makes the same file (AT-11, plan doc 05 §3).

    tests/type_maker.py NUMBER

Each file has a few structures and unions, one within another, with bit fields, arrays, pointers to functions, members without a name, and
with sizes and places that somebody asked for. For each there's a variable full of odd bytes. The program itself prints what its compiler
thinks of them: `size NAME N` and `at NAME.member N`.
"""
import random
import sys

NUMBERS = ["char", "signed char", "unsigned char", "short", "unsigned short", "int", "unsigned int", "long", "unsigned long", "long long", "unsigned long long", "_Bool", "float", "double", "long double", "__int128", "unsigned __int128", "_Complex double", "_Complex float", "_Float16"]
FIELDS = {"char": 8, "signed char": 8, "unsigned char": 8, "short": 16, "unsigned short": 16, "int": 32, "unsigned int": 32, "long": 64, "unsigned long": 64, "_Bool": 1, "long long": 64}


class Maker:
    def __init__(self, number):
        self.chance = random.Random(number)
        self.out, self.names, self.structures, self.count = [], [], [], 0
        self.members = {}                                     # of each structure: what offsetof can be asked about

    def name(self, front):
        self.count += 1
        return f"{front}{self.count}"

    def of_any(self, depth):
        """A type, as what stands in front of a name and behind it."""
        c = self.chance
        kind = c.randrange(12)
        if kind < 5 or depth > 3:
            return c.choice(NUMBERS), ""
        if kind == 5 and self.names:
            return c.choice(self.names), ""
        if kind in (6, 7):
            front, behind = self.of_any(depth + 1)
            if behind.startswith("["):
                return f"{front} (*", f"){behind}"
            return f"{front} *" + c.choice(["", "", "const ", "volatile "]), behind
        if kind == 8:
            front, behind = self.of_any(depth + 2)
            if behind.startswith(")"):
                return front, behind
            return front, "".join(f"[{c.choice([1, 2, 3, 3, 7])}]" for _ in range(c.choice([1, 1, 2, 3]))) + behind
        if kind == 9:
            takes = ", ".join(c.choice(["int", "char *", "double", "void *", *self.names[:2]]) for _ in range(c.randrange(4))) or "void"
            return c.choice(["int", "void", "char *", "double"]) + " (*", f")({takes}" + c.choice(["", ", ..."] if takes != "void" else [""]) + ")"
        if kind == 10 and self.structures:
            return c.choice(self.structures), ""
        return c.choice(["const ", "volatile ", ""]) + c.choice(NUMBERS[:10]), ""

    def enumeration(self):
        c, name = self.chance, self.name("E")
        rows, value = [], 0
        for _ in range(c.choice([1, 3, 5, 9])):
            own = self.name("K")
            if c.random() < 0.4:
                value = c.choice([0, 1, 2, 4, 8, 16, -1, 100, 2147483647, 65536])
                rows.append(f"{own} = {value}")
            else:
                rows.append(own)
        if "2147483647" in " ".join(rows):
            rows = [r if "=" in r else f"{r} = {i}" for i, r in enumerate(rows)]
        self.out.append(f"enum {name} {{ {', '.join(rows)} }};")
        self.names.append(f"enum {name}")

    def other_name(self):
        front, behind = self.of_any(1)
        name = self.name("T")
        self.out.append(f"typedef {front} {name}{behind};")
        self.names.append(name)

    def body(self, depth, indent):
        """The members of a structure, and those among them that have a place of their own."""
        c, lines, places = self.chance, [], []
        for _ in range(c.choice([1, 2, 3, 4, 6, 9])):
            kind = c.randrange(10)
            if kind == 0 and depth < 3:
                word = c.choice(["struct", "union"])
                inner, own = self.body(depth + 1, indent + "    ")
                name = self.name("m") if c.random() < 0.5 else ""
                more = f"[{c.choice([1, 2, 3])}]" if name and c.random() < 0.3 else ""
                lines.append(f"{indent}{word} {{\n{inner}\n{indent}}}{' ' + name if name else ''}{more};")
                places += [f"{name}{'[0]' if more else ''}.{o}" if name else o for o in own] + ([name] if name else [])
            elif kind in (1, 2, 3):
                for _ in range(c.choice([1, 2, 4])):
                    t = c.choice(list(FIELDS))
                    width = c.randrange(1, FIELDS[t] + 1)
                    if c.random() < 0.1:
                        lines.append(f"{indent}{t} : {c.choice([0, width])};")
                    else:
                        lines.append(f"{indent}{t} {self.name('b')} : {width};")
            else:
                front, behind = self.of_any(1)
                name = self.name("m")
                aligned = f" __attribute__((aligned({c.choice([1, 2, 8, 16, 32])})))" if c.random() < 0.06 else ""
                lines.append(f"{indent}{front} {name}{behind}{aligned};")
                places.append(name)
        if not places:                                         # one without any member with a name may have no size at all
            places = [self.name("m")]
            lines.append(f"{indent}{c.choice(NUMBERS[:10])} {places[0]};")
        return "\n".join(lines), places

    def structure(self):
        c = self.chance
        word, name = c.choice(["struct", "struct", "struct", "union"]), self.name("S")
        inner, places = self.body(0, "    ")
        open_ = self.name("m") if word == "struct" and places and c.random() < 0.1 else ""
        if open_:
            inner += f"\n    {c.choice(['int', 'char', 'short'])} {open_}[];"
        packed = c.choice(["", "", "", "", " __attribute__((packed))", " __attribute__((aligned(64)))"])
        self.out.append(f"{word} {name} {{\n{inner}\n}}{packed};")
        whole = f"{word} {name}"
        self.members[whole] = places
        if not open_:
            self.structures.append(whole)

    def file(self):
        c = self.chance
        self.out.append(f'// Made by tests/type_maker.py\n#include <stdio.h>\n#include <stddef.h>')
        for _ in range(c.choice([1, 2, 3])):
            self.enumeration()
        for _ in range(c.choice([4, 6, 9])):
            c.choice([self.structure, self.structure, self.structure, self.other_name, self.enumeration])()
        self.structure()
        rows = []
        for i, whole in enumerate(self.members):
            odd = ", ".join(f"[{c.randrange(1, 500)} % sizeof({whole})] = {c.randrange(256)}" for _ in range(12))
            self.out.append(f"union {{ unsigned char raw[sizeof({whole})]; {whole} v; }} u{i} = {{ .raw = {{ [0 ... sizeof({whole}) - 1] = {c.choice([0, 0, 0x5A, 0xFF, 1])}, {odd} }} }};")
            rows.append(f'    printf("size {whole} %zu\\n", sizeof({whole}));')
            rows += [f'    printf("at {whole}.{m} %zu\\n", offsetof({whole}, {m}));' for m in self.members[whole]]
        self.out.append("int main(void)\n{\n" + "\n".join(rows) + "\n    return 0;\n}")
        return "\n".join(self.out) + "\n"


if __name__ == "__main__":
    print(Maker(int(sys.argv[1])).file(), end="")
