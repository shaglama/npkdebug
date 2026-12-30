// Names inside of names, at one place, without a size, and behind each other's end: for tests/symbols.py.
.macro name n, kind=notype, size=0
.type \n, @\kind
.size \n, \size
\n:
.endm
.text
.globl _start
_start:
.skip 0x20, 0x90
name outer, function, 0x100
.skip 0x10, 0x90
name ina, function, 8
.skip 0x10, 0x90
name inb, function, 8
.skip 0x10, 0x90
name zero
.skip 0x10, 0x90
name inc, function, 8
name ind, function, 4
.skip 0x100, 0x90
name big, function, 0x80
.skip 0x10, 0x90
name mid, function, 0x40
.skip 0x10, 0x90
name low, function, 8
.skip 0x100, 0x90
name before, function, 0x40
.skip 0x10, 0x90
name label
.skip 4, 0x90
name behind_label, function, 4
.skip 0x100, 0x90
name twoa, function, 4
name twob, function, 0x20
name twoc, function, 0
.skip 0x30, 0x90
name thing, object, 8
.skip 0x40, 0x90
.section .data
name d1, object, 0x20
.skip 0x10
name d2, object, 4
.skip 0x40
.globl shared
name shared
.weak shared_too
name shared_too, object, 8
.skip 8
