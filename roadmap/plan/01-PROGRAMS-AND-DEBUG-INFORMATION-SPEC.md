# 01 — What's Read: Programs, Debug Information, Instructions

Everything here comes from files that nobody trusts. A length, a place or a number from a file is checked against what's left before it's used, and a walk over a file always ends. What's damaged costs that part, with one warning, and never the session.

## 1. Files

`npkdebug` debugs ELF programs for x86-64 on Linux: `ET_EXEC`, `ET_DYN`, core files (`ET_CORE`), and it reads objects (`ET_REL`) for `disassemble` and `ptype`. Programs of 32 bits are refused by name (doc 06 §7).

| Part | What for |
| :--- | :--- |
| Program heads | what's loaded where; `PT_INTERP`, `PT_DYNAMIC`, `PT_GNU_RELRO`, `PT_NOTE` with the build ID |
| `.symtab`, `.dynsym` | names without debug information. The smallest symbol around an address wins; of equal ones a global one goes before a weak and a weak before a local one |
| `.gnu_debuglink`, build ID | where the debug information is, if it's in a file of its own |
| `.debug_*` | §2. Compressed ones (`SHF_COMPRESSED`) with zlib or zstd are unpacked when they're needed (`case:compressed_debug_information_is_read`, `case:debug_information_packed_with_zstd_is_read`) |
| `.eh_frame`, `.eh_frame_hdr`, `.debug_frame` | §10 |
| `.gnu_debugdata` | a small symbol table packed with LZMA. Its names are read, as gdb does |
| `.note.stapsdt` | probes that a program offers, among them those of the dynamic linker (doc 03 §9) |

**A file of its own** is looked for in this order: `/usr/lib/debug/.build-id/NN/REST.debug`, then the name in `.gnu_debuglink` beside the program, in `.debug` below that, and under `/usr/lib/debug` with the program's path. The build ID, or the CRC-32 of the link, has to fit; if not, it's not used, with a warning. `set debug-file-directory` changes the first folder (`case:debug_information_in_a_file_of_its_own`).

`npkdebug` never asks a server for debug information.

## 2. DWARF

Versions 2 to 5, in 32 and 64 bits, from GCC, Clang, npkcee, npkasm, NASM and rustc. The answers don't depend on how it's stored (`case:dwarf_3_says_the_same`, `case:dwarf_4_says_the_same`, `case:types_in_units_of_their_own`, `case:clang_says_the_same`).

- **Units** (`.debug_info`, `.debug_types`): head, abbreviations, then entries. Abbreviations are read once for each table and kept as rows: tag, children, and a list of attribute and form. An entry is walked by its forms; the length of a fixed run of forms is worked out once, so that entries that don't matter are skipped by adding.
- **All forms** of the five versions, and `DW_FORM_GNU_*` of split and shared information. An unknown form ends its unit, with its number in the warning.
- **Split units** (`-gsplit-dwarf`): the skeleton names a `.dwo` file. It's looked for in the `.dwp` package beside the program, then by its name below the compiler's folder, then beside the program (`case:split_debug_information_is_found`). What's in it becomes a unit of its own, with the addresses and the lines of the program, and an address leads to this unit and no longer to the skeleton. Packages are GNU's (version 2) and DWARF 5's; types may stand in units of their own in both. Without the file the unit has lines and no variables, and one warning says which files are missing (`case:lines_are_known_without_the_split_files`).
- **Shared information** (`.gnu_debugaltlink`, made by `dwz`) is read from the file that's named there, or from the one below `debug-file-directory` with that build number.
- **Ranges** come from `DW_AT_ranges` in `.debug_ranges` or `.debug_rnglists`, or from `low_pc` and `high_pc`.
- **Linked with `--gc-sections`**: what was dropped has the address 0 or -1. Such functions are as if they weren't there.

## 3. The index and the lines

**The index** says for each name which entries have it, and for each address which unit covers it. It's made when a program is loaded and isn't kept in files. That has to be quick enough: doc 05 §7 has the limit.

- Units are dealt out to threads by size. Each thread reads the entries that have names at the level of files, namespaces and types, and writes rows of 24 bytes: a hash of the name, the place of the entry, its kind, its language. The threads are joined, and rows are sorted by hash.
- `.debug_names` and `.gdb_index` aren't read. They lead to a unit whose entries are gone over all the same, and going over all of them is quick enough.
- Names aren't copied. A name that's asked for is hashed, and each row with this hash is compared with the text in the file.
- Until the index is ready a prompt can be shown: names wait, addresses don't.

**The line tables** (`.debug_line`, 2 to 5) of a unit are read when somebody asks for one of its files or addresses. They become two sorted lists, by address and by file and line.

- A breakpoint on a line goes to the lowest address of each block that begins with the line and `is_stmt`. A line without code means the next one that has some, in the same function (`case:a_line_without_code_means_the_next_one`).
- **The prologue** ends at the second line entry of the function, or at the first one marked `prologue_end`. With `-O2` and `DW_AT_location` lists, the function's first address is used if its arguments are known there.
- File names are compared by their ends: `calls.c`, `programs/calls.c` and the full path name the same file. Two files with the same end are both meant.

## 4. Names

A name is looked for from inside to outside: the block that the frame is in, the blocks around it, the function, for C++ the class and the namespaces, the file's own (`static`) names, and all global ones. Then come the same names in other files, and at last symbols without debug information, whose type isn't known (`case:symbols_without_debug_information`).

`FILE::NAME` and `FUNCTION::NAME` go to one place (`case:a_name_from_another_place`). Names of C++ and Rust are looked up as they're written, without spaces that don't matter, and with or without arguments and template parameters (`case:names_of_cpp`).

Patterns (`info functions`, `rbreak`) are POSIX basic expressions, as gdb's are: `\|` is the choice between two (`case:functions_variables_and_types_by_pattern`). `src/base/pattern.npk` matches them in linear time.

## 5. Types

A `TypeId` is a row: kind, size, name, and the first and number of its parts. Rows are made when they're asked for, once for each entry. A declaration (`struct s;`) is replaced by the definition from another file when somebody looks into it (`set opaque-type-resolution`).

- **Kinds**: numbers with and without a sign, characters, `bool`, floating point of 2, 4, 8, 10 and 16 bytes (`bfloat16` too), decimal and complex ones, enums and flags, pointers, references of both kinds, arrays with any number of dimensions and lengths known only at run time, functions, structures, unions, classes, members' pointers, `typedef`, qualifiers, and variants for Rust.
- **Bit fields** by `DW_AT_data_bit_offset`, and by the older `DW_AT_bit_offset`, which counts from the other end.
- `whatis` takes one `typedef` off, and `ptype` all of them at the outermost level (`case:whatis_names_and_ptype_opens`). `ptype/o` shows places, sizes and holes (`case:the_layout_of_a_structure`).
- An enum whose values are all single bits is shown as flags (`case:enums_are_names_or_flags_or_numbers`).

## 6. C++ and Rust

- **C++**: base classes also virtual ones, whose place is in the object's table; static members; member functions with overloads, chosen by the types of the arguments; operators and conversions that the program has; references that are looked through; `this` whose members have their short names; templates by name with parameters; anonymous namespaces and `inline` ones; the true type of an object from its table of virtual functions (`set print object`) (`case:objects_and_their_bases`, `case:this_is_an_object`).
- **Exceptions** are caught at `__cxa_throw`, `__cxa_begin_catch` and `__cxa_rethrow` of the C++ runtime (`case:exceptions_are_caught`).
- **Rust** writes values and types its own way: `Point {x: 1, y: -2}`, `Pair (3, 120 'x')`, `(7, true)`, `*mut i32`, `[u8; 3]` (`case:rust_values_are_written_as_in_rust`, `case:types_of_rust_are_opened`). To the debug information a tuple, a slice and a text are structures, and only their names and fields tell them from others: `&str` is a pointer with a length.
- **An enum of Rust** has a `DW_TAG_variant_part`: a member, often one that a variant uses itself, holds a number, and each variant says for which numbers it's there (`case:an_enum_shows_the_variant_that_is_there`). An object behind a trait, `&dyn Area`, is a pointer with a table of functions beside it. The variable that stands for the table names the type that it's for (`case:what_stands_behind_a_trait`).
- **The `main` of a program in Rust** has the mark `DW_AT_main_subprogram`. The one that the linker sees only starts it.
- **Names in symbols** of both, the older and the newer kind of Rust's among them, are made readable by the code of `../npkld/src/resolve/demangle.npk` and `rust_name.npk` (`case:names_of_cpp_are_made_readable`).

**What the linker has left out**, because nobody needed it, is still told of, at address 0 or at the highest one. Such functions and variables aren't there for anybody who asks.

Other languages in DWARF are shown by the rules of C, with their own names.

## 7. Where a value is

DWARF says it with a small program for a machine with a stack. All operations of version 5 and the `DW_OP_GNU_*` ones of GCC are known, among them pieces, implicit values and implicit pointers, `DW_OP_entry_value`, and thread-local places.

- **Limits**: 4,096 steps, 256 values on the stack, 16 nested calls. More is an error of that value, so that nothing goes on for ever.
- **A value may be gone**: `<optimized out>`, for the whole or for single pieces (`case:a_folded_function_is_a_frame`). It isn't an error, and what's left is shown.
- **The value at the entry** of a function is worked out from the caller's `DW_TAG_call_site_parameter` and shown as `x@entry` (`case:arguments_are_known_from_the_call`).
- **The caller's registers** are those that §10 restores, and what a call may have changed isn't guessed.
- **Thread-local variables**: the module's block from the dynamic linker's `dtv`, by the ABI's rules, without `libthread_db` (doc 03 §8).

## 8. Instructions

`src/insn/table.npk` is made by `scripts/gen_insns.py` from the table of `../npkasm/src/encode/insn_table.npk` (commit `b3d7f74`), which is checked against NASM. The script encodes a sample of each form, asks gdb what it is in both ways of writing, and learns from the answers what the operands are, where they come from, in which order they stand, which bits say nothing, and where a prefix makes nothing of an instruction. That gives 13,764 forms with 2,547 names, by prefix, map and opcode. So the table goes from bytes to gdb's words, and `AT-13` compares the lengths with `llvm-objdump` besides.

One decoder gives for an address: length, prefixes, operands, whether it's a call, a jump, a return or a system call, and where to. What's read and written is still to come with the packages that need it. Everything that needs to know an instruction uses this one: `disassemble`, `x/i`, steps over calls, made code, unwinding without information, and explaining a fault.

**Two texts**: AT&T's as gdb and `objdump` write it (default), and Intel's (`set disassembly-flavor intel`) (`case:disassemble_a_function`). `disassemble` has `/r`, `/b`, `/m` and `/s` with source. A place behind `rip` is worked out and shown with its symbol. Bytes that are no instruction are `(bad)`, and it goes on behind what the processor would have read of it, as in gdb.

## 9. Macros

`.debug_macro` (5, and GNU's for 4) and `.debug_macinfo` tell of definitions in the order in which the preprocessor met them, with marks where a file begins and ends. They're read when somebody asks for a macro at a place of the unit. What counts at a line of a file is the last event about a name in front of it: a definition counts in its own line already, and what an included file defines in the line behind the `#include`. Nothing says which of several inclusions of a file a place belongs to; as in gdb it's the one with the fewest files around it.

`print` and every other expression in C and C++ expands them, `macro expand` shows how, `info macro` says where from (`case:macros_are_expanded`). Those of `macro define` come before the program's. The expansion is that of C (`src/expr/macro_expand.npk`), with `#`, `##`, `__VA_OPT__` and GNU's `, ## args`. An error names what was typed, or what a macro made of it.

## 10. The way back up the stack

For an address in a function, in this order:

1. **`.eh_frame`** by the sorted table in `.eh_frame_hdr`, or **`.debug_frame`** if only that covers it. All rules of DWARF 5 and GNU's: registers, offsets, expressions, `DW_CFA_GNU_args_size`, signal frames (`S`), several rows for one function.
2. **A frame of a signal handler** is known by `S`, or by the two instructions of `__restore_rt`. The registers are in the kernel's structure on the stack (`case:a_handler_has_a_frame_below_it`).
3. **Without any information**: the instructions from the function's symbol to the address are walked, and pushes, `sub rsp` and `mov rbp, rsp` are followed. If that doesn't lead to an address behind a call instruction, `rbp` is tried as a frame pointer. If that fails too, the stack ends here.

The walk ends at `main` (`set backtrace past-main`), at a rule that says so, at an address of 0, at a frame that isn't above the last one (`Backtrace stopped: previous frame identical to this frame (corrupt stack?)`), and at `set backtrace limit`.

**Folded functions** are frames of their own, made from `DW_TAG_inlined_subroutine`, with the line of the call from `DW_AT_call_line`. **Calls that are jumps** at a function's end are filled in from call sites where only one way is possible, as gdb does.
