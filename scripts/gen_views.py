#!/usr/bin/env python3
"""Puts src/view/libcxx.view and built_in.view into src/view/built_in.npk as a text, without their comments: npkdebug is one file, and has its
views in itself. The first view that fits a type counts, so those with the longer names come first.

    scripts/gen_views.py [--check]
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TO = ROOT / "src/view/built_in.npk"
lines = [line.strip() for name in ("libcxx", "built_in") for line in (ROOT / f"src/view/{name}.view").read_text().splitlines()]
lines = [line for line in lines if line and not line.startswith("#")]
text = "\\n".join(line.replace("\\", "\\\\").replace('"', '\\"') for line in lines) + "\\n"
made = f"""// How values of the types of C++'s and Rust's libraries are shown (plan doc 04 §7, WP-36).
//
// Made by scripts/gen_views.py from libcxx.view and built_in.view. Don't edit it.

mod:built_in;

pub fixed string:BUILT_IN_VIEWS = "{text}";
"""
if "--check" in sys.argv:
    if TO.read_text() != made:
        sys.exit(f"{TO.relative_to(ROOT)} isn't what scripts/gen_views.py makes")
else:
    TO.write_text(made)
