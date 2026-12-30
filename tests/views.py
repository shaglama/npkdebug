#!/usr/bin/env python3
"""Finds views of texts that are gone (part of AT-04, called by check_plan.py).

    tests/views.py [--self-test] [FILE...]

Some functions hand out a view: a text that lies inside of another one, which somebody else owns. If that one was only
made for the call, it ends with the statement, and the view shows freed memory. The compiler doesn't see it, for a view is
made of an address. So here every statement is looked at that keeps or returns a view of something that a call has made.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMMENT = re.compile(r"//[^\n]*|\"(?:[^\"\\]|\\.)*\"")


def views_of(texts):
    """Functions that return a string or a slice without owning it: they build it out of an address, or cut another view."""
    bodies = {}
    for text in texts:
        for m in re.finditer(r"func:(\w+) = (?:string|uint8\[\])\(", text):
            at = start = text.index("{", m.end())
            depth = 0
            while True:
                depth += {"{": 1, "}": -1}.get(text[at], 0)
                at += 1
                if depth == 0:
                    break
            bodies[m[1]] = COMMENT.sub('""', text[start:at])
    found = set()
    while True:
        more = {n for n, body in bodies.items() if n not in found
                and any(re.match(r"\s*(?:string_from_bytes|#wild_slice)\b", e) or (c := re.match(r"\s*raw (\w+)\(", e)) and c[1] in found
                        for e in re.findall(r"\bpass ([^;]*);", body))}
        if not more:
            return found
        found |= more


def first_argument(call):
    """`raw f(raw g(x), y)` -> ("f", "raw g(x)"), or None if it's no call."""
    m = re.match(r"\s*(?:raw |drop )?(\w+)\(", call)
    if not m:
        return None
    depth, start = 0, m.end()
    for i in range(start, len(call)):
        c = call[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return m[1], call[start:i]
            depth -= 1
        elif c == "," and depth == 0:
            return m[1], call[start:i]
    return None


def look(path, text, views):
    out = []
    clean = COMMENT.sub(lambda m: '""' + " " * (len(m[0]) - 2) if m[0].startswith('"') else " " * len(m[0]), text)
    for m in re.finditer(r"(?:\b(?:string|uint8\[\]):\w+ = |\bpass )([^;]*);", clean):
        call, seen = m[1], False
        while (c := first_argument(call)) and c[0] in views:
            call, seen = c[1], True
        if seen and (c := first_argument(call)) and c[0] not in views and not re.match(r"\s*@", call):
            out.append(f"{path}:{clean.count(chr(10), 0, m.start()) + 1}: a view of what `{c[0]}` has made, which is gone behind this statement")
    # And one that's kept in a row: the text that it lies in may go before the row does
    for m in re.finditer(r"[{,] (\w+): raw (\w+)\(", clean):
        if m[2] in views:
            out.append(f"{path}:{clean.count(chr(10), 0, m.start()) + 1}: `{m[1]}` keeps a view that `{m[2]}` gives, and not a text of its own")
    return out


SAMPLES = [
    (1, "string:a = raw folder_of(raw followed(own));"), (1, "pass raw trim(string_concat(a, b));"), (1, "Row{ name: raw part(s, 1i64, 2i64) }"),
    (0, "string:a = raw copy_of(raw folder_of(real));"), (0, "string:a = raw trim(line);"), (0, "Row{ name: raw copy_of(raw part(s, 1i64, 2i64)) }"),
    (0, "// string:a = raw trim(raw followed(own));"), (0, "drop say(d, raw trim(raw followed(own)));"),
]


def main():
    files = [pathlib.Path(a) for a in sys.argv[1:] if a != "--self-test"] or sorted((ROOT / "src").rglob("*.npk"))
    texts = {f: f.read_text() for f in files}
    views = views_of([(ROOT / p).read_text() for p in map(str, sorted((ROOT / "src").rglob("*.npk")))])
    bad = [line for f, t in texts.items() for line in look(f.relative_to(ROOT) if f.is_relative_to(ROOT) else f, t, views)]
    if "--self-test" in sys.argv:
        bad += [f"{text!r} isn't seen as it should be" for want, text in SAMPLES if len(look("sample", text, views)) != want]
    print("\n".join(bad) or f"no view in {len(files)} files outlives its text")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
