# 07 — Work Package Cards

One card for each package of [doc 06 §3](./06-MASTER-PARALLEL-EXECUTION-PLAN.md). The routine that all of them follow is doc 06 §5, and isn't repeated here.

- **Read**: what to know before you begin. `../npkld` and the like are the sister repositories; take code from them as doc README §3 says.
- **Do**: the steps, in order. Each is a commit or a few.
- **Done when**: what has to hold beyond doc 06 §5.4.
- **As built**: written at the end. What's other than planned, and what the next one should know.

---

## Stage 0

### WP-00 — The plan, the tools, the cases

**Do.** The documents; pins and scripts; the seed and the tracer; the cases with gdb's answers; the ledger; CI and its red proof; the description on GitHub.

**Done when** all gates of Stage 0 are green on GitHub, and each was red for a planted fault.

**As built.** Every answer in the cases was recorded from gdb and then read. That changed the plan in many places: `print/x` of a `double` shows its bits, gdb without a program thinks in 32 bits, its recorder doesn't survive a `printf`. Three answers held only on a machine with glibc's debug information; so gdb runs without looking for any. A checkpoint of gdb sets back the position in a file that it shares with its program, so the harness opens its files for appending. On GitHub two cases failed at first: Ubuntu's GCC for newer processors (`amd64v3`) has the same version and makes other code. So the programs are compiled with `-march=x86-64`. Later five cases turned out to show variables without a value, which were 0 here and mostly there; `cases-dirty` puts junk on the stack to find such ones.

---

## Stage 1 — Contracts and the thin path

### WP-01 — Contracts

**Read.** Doc 00 §3, §4; doc 01 §5, §10; doc 02 §10. `../npkld/src/contracts/` for the style, above all `elf64_spec.npk`, `diag_catalog.npk` and `session.npk`. `tests/seed/seed.npk`.

**Do.**
1. `handles.npk`: the typed numbers of doc 00 §3, each `{ int64:i; }`, with a constant for none (0). `DieRef` has a unit and a place in it.
2. `x64_spec.npk` (`PORT-01`): registers with their places in `user_regs_struct`, in the XSAVE area as the processor lays it out, in DWARF's counting, in gdb's, and in an instruction. Move the seed's functions for traps and watches here and let the seed `use` them.
3. `dwarf_spec.npk`, `elf_spec.npk`, `linux_spec.npk`: constants, what a word of `waitpid` says, and the seed's numbers of variable length and steps of a line table. Each function has `requires` for its domain and `ensures` for what doc 05 §8 lists.
4. `rows.npk`: `Image`, `Symbol`, `Unit`, `Type`, `Value`, `Frame`, `Thread`, `Process`, `Stop`, `Location`.
5. `diag_catalog.npk`: one row for each code of doc 02 §10. `session.npk` (`PORT-02`): `Options` for doc 02 §1, and `Session` with the tables.
6. `tests/contracts/`: a program that checks the packing and the empty handles, and `check_headers.py`, which compares constants with the C headers and, for DWARF, with the names that `llvm-dwarfdump` and `readelf` give them. Gate `contracts`.
7. `tests/check_plan.py`: compare the catalog with doc 02 §10.

**Done when** the seed prints the same line as before and NIKOS still finds nothing.

**As built.** The names of DWARF's numbers were taken from `llvm-dwarfdump`, by asking it for each number, and compared once with a second library. No tool names 82 of them; 65 of these agree with that library. The other 17, those of macros and of `.debug_names`, nobody has compared yet: `WP-13` and `WP-09` are the first to use them. Where the wide registers are isn't in the contracts: Intel and AMD differ, so `x_place` is told the processor's layout, and `WP-03` has to find it out (doc 03 §3). A register has gdb's number, which is what the remote protocol needs. GitHub's machine had a register that this one hasn't, `pl3_ssp`; so the gate gives gdb a description of a processor that has everything. Nitpick has keywords where a debugger wants names: `unit`, `stack`, `pid`, `tid`, `thread`, `where`, `limit`, `old`. So a row says `of`, `sp`, `id`, `task`, `only_thread`, `place`.

### WP-02 — System calls, files, text

**Read.** Doc 00 §5, §7. `../npkmake/src/sys/sys_ext.npk`, `../npkld/src/io/region.npk`, `cursor.npk`, `paths.npk`. In `.nitpick/lib`: `nsys.npk`, `nproc.npk`, `nio.npk`. `tests/seed/tracer.npk`.

**Do.**
1. `errors.npk`: the number of a kernel's error, in this one place, and its words.
2. `calls.npk` (`PORT-03`): a typed wrapper for `ptrace` in each of its uses, `wait4`, `process_vm_readv` and `writev`, `pread`, `pwrite`, `poll`, `signalfd`, `kill`, `tgkill`, `prctl`, `personality`, `setpgid`, `tcsetpgrp`, `ioctl` for terminals, `execve`, `mmap`, `socket` and its kin, `memfd_create`. An interrupted call is made again.
3. `region.npk`: a file as a mapped range that checks each access. `bytes.npk`: numbers of 8 to 64 bits and of variable length, texts that end in 0.
4. `names.npk`: names of any bytes in one growing buffer, each a number. `text.npk`: output in large pieces, for text, MI and JSON. `paths.npk`: joining, the last part, following links.
5. `tests/units/`: small programs that call these with tables of inputs and answers, and a runner that builds them at both levels. Gate `units`.

**Done when** `ESRCH`, `EPERM` and `EIO` are told apart, and a file cut short while it's mapped ends the unit test with a message.

**As built.** A call gives what the kernel gives: 0 or more, or the error's number, negative. So nobody needs Nitpick's `Error` for it. The kernel wants addresses as numbers, in structures too, and Nitpick gives none for its own memory: what goes to the kernel lies in blocks (`block.npk`), pages whose address is known and whose bytes are checked. A reader (`Cur` in `bytes.npk`) that comes to its end is bad from there on and gives zeros, so a loop asks once and not at each step. A file cut short ends in `failsafe` with `MachineFault`, which can't say which file it was.

### WP-03 — A live program

**Read.** Doc 03 §1 to §4. `ptrace(2)` in full. `tests/seed/tracer.npk`.

**Do.**
1. `target.npk` (`PORT-04`): the questions of doc 03 §1, and `pick` over the five kinds, of which four answer "not yet".
2. `start.npk`: both sides of doc 03 §2, with the pipe that carries a failure back.
3. `trace.npk`: options, going on, one step, events. `wait.npk`: the loop of doc 03 §3 for one thread, with the terminal.
4. `registers.npk`: general and extended ones by `GETREGSET`, kept until the program goes on; the layout of the wide ones by `cpuid` in a child of our own. `memory.npk`: reading in pages, writing, what's hidden.
5. `traps.npk`: put in, take out, step over, `rip` back by one, a foreign `int3`.

**Done when** the unit tests start a program with arguments, stop it at a place, read and change a register and memory, let it go on, and see it end; one that can't be started says why; and nothing is left of any of them.

**As built.** The child is traced with `PTRACE_SEIZE`, so threads can be stopped without a signal. It says that it's ready first: whoever traced it earlier would take its own `execve` into npkdebug for the program's. After the last `execve` one step is taken that runs no instruction (doc 03 §5), so that the next one does. `cpuid` is run in a child that's npkdebug itself. `t_go` answers `-ESRCH` for a thread that was killed; its end is still to be waited for. `news_from` waits for one task or for anybody; `wait_for_any` can wait for the terminal or a front end as well, and nobody uses that yet.

### WP-04 — The thin path

**Read.** Doc 02 §1, §6. `../npkld/src/npkld.npk` for `main` and `failsafe`.

**Do.**
1. `src/npkdebug.npk`: `main`, the start's other side, `failsafe` with every arm, exit codes of doc 00 §3.
2. `cli.npk`: `-batch`, `-ex`, `-q`, `-nx`, `--args`. The commands `break FUNCTION`, `run`, `continue`, `backtrace` by frame pointers, `info registers`, `x/xb`, `echo`, `shell`, `kill`, `quit`, by a short list that WP-06 replaces. All else is refused by name with `NPKDEBUG-CLI-005`.
3. Names from `.symtab`, read in the simplest way.
4. `scripts/verify_all.sh`: build `build/npkdebug` and `build/npkdebug-O0` first, side by side.
5. Write `tests/cases/pending.txt` with all cases that fail now, one name a line, sorted. Let `self_test.py` check that a passing case on the list is a failure. Gates `cases` and `cases-O0`.

**Done when** at least five cases pass, among them `case:a_stack_without_debug_information` up to its `finish`, or a smaller one like it that's new.

**As built.** Six new cases in `thin.talk`, recorded from gdb without debug information; five cases pass. Some cases ask for nothing but errors, and a debugger that has nothing passed them. So the harness takes no "npkdebug doesn't have" for an answer. The names, the stack by frame pointers and the commands are all in `src/npkdebug.npk`, for others to take apart: `WP-06` the commands, `WP-07` the names, `WP-23` the stack, `WP-24` the breakpoints. A shell's command runs in a child like the program's, without being traced. `kill` has to ask for the end of every thread, or the kernel never tells of the program's.

### WP-05 — Proofs and planted faults

**Read.** Doc 05 §8. `../npkmake/tests/proofs.py` and `planted.py`. `npkc --obligations` in `.nitpick/meta/specs/VERIFICATION_REFERENCE.md`.

**Do.**
1. `tests/proofs.py`: let the compiler write down what has to hold in `x64_spec.npk` and `dwarf_spec.npk`, let Z3 decide it, and count what was decided. Then change each contract, and one line of each function, and see the proof fail. Gate `proofs`.
2. `tests/planted.py`: copies the source, puts one change in, runs the gate that should find it. At least 25 for Stage 1. In CI ten of them run.
3. `docs/FINDINGS.md`: the compiler's points from research and doc 06 §8, each with a small program.

**Done when** both gates have been red for a contract that was weakened by hand.

**As built.** Z3 comes as a program, with its checksum in `tests/tools.toml`. 81 statements about 11 functions are proved. Z3 can't settle shifts by a variable amount among whole numbers, so the three functions that only move bits run over all that they can be given, in `tests/contracts/contracts.npk`: each bit that comes out depends on those at the same place, so words of zeros and of ones stand for all. The compiler takes over four seconds to write down what it always does, so all changed versions go into one run, each as a module of its own. Of the first 30 planted faults six weren't found. Two changed nothing, and four were gaps in the tests, among them that nobody noticed whether a program that's let go outlives its debugger.

**Checkpoint CP-1.** Follow doc 06 §5.5.

---

## Stage 2 — What's in the files

### WP-06 — The language of commands

**Read.** Doc 02 §2, §10, §11. `commands.tsv`.

**Do.**
1. `scripts/gen_commands.py` makes `gdb_names.npk` from the ledger and from what gdb says of itself, so that each name is known, with its package or its reason. `tests/check_plan.py` checks that the file is the script's.
2. `table.npk` (`PORT-13`): the desk that commands work at, and their names. `interp.npk` takes one line after the other.
3. `settings.npk`: kinds of settings, `show` sentences, `with`. `help.npk`: a line and a paragraph for each command, in our own words.
4. `complete.npk`, and `line_editor.npk` with keys, history and search, on a terminal that's put back in any case.

**Done when** the cases of `commands.talk` pass that need no program, every command of the ledger answers, and the editor passes a talk through a pseudo terminal.

**As built.** A module for a group of commands has one function, `X_command(d, id, words)`, which says whether the command is its own; `interp.npk` asks one after the other. So a new package adds a module and one line there. There's no `text.npk`: MI and DAP will read the session's rows, not the text. gdb names the kind of each setting itself, by what it says to a wrong value, to none, to 0 and to -1, and `gen_commands.py` asks it for the sentence of every value. `tests/commands.py` compares over six thousand answers word for word, for the cases only ask that there's an error, in words of one's own. The editor is compared with gdb's by typing the same keys at two terminals and looking at both screens (`tests/terminal.py`), which found in a minute what no table of keys would have. A view of a text (`part`, `trim`, `folder_of`) that a call had only just made showed freed memory; `tests/views.py` finds such statements, and `plan` runs it.

### WP-07 — Programs and symbols

**Read.** Doc 01 §1. `../npkld/src/input/elf_reader.npk`, `../npkld/src/io/inflate.npk`, `zstd.npk`.

**Do.** `image.npk` (`PORT-05`), `elf.npk`, `symbols.npk` with both ways of looking, `separate.npk`, unpacking, `xz.npk` for `.gnu_debugdata`. `file`, `symbol-file`, `add-symbol-file`, `info files`, `info symbol`.

**Done when** a table of 2 million symbols is ready in 0.2 s, and the file of `case:debug_information_in_a_file_of_its_own` is found. (The case itself also asks for lines, `WP-10`.)

**As built.** Symbols are dealt out by 11 bits at a time, each as one word of address, rank and number: 2 million in the order of a linker take 0.21 s of a processor, and gdb 4.4 s. Asked about ten thousand addresses in 23 programs (`tests/symbols.py`), gdb showed rules that no document has: a name ends where its size says; without a size it counts only if no other one has the place; one step back is looked at and no more; of two at one place the last in the alphabet wins. The entries of `.plt` and `.got` get names from their relocations (`jumps.npk`). gdb also takes every name for Ada's (`main.cold` becomes `main[cold]`, `foo__bar` becomes `foo.bar`); npkdebug doesn't (doc 02 §9). An image and the file with its debug information are looked up together, for a stripped program keeps names that the packed table of Fedora leaves out. For later: looking for a name goes over all symbols, 0.3 s for 2 million; `WP-52` can do better.

### WP-08 — Units and entries

**Read.** Doc 01 §2. The DWARF 5 standard, chapter 7. `../npkld/src/input/dwarf_bytes.npk`.

**Do.** `forms.npk` for all forms; `units.npk` with heads and abbreviations; `entries.npk` with a walk that knows children, siblings and what to skip; `ranges.npk`. Every walk has a measure that ends it.

**Done when** the unit test walks all entries of the values programs and counts what `llvm-dwarfdump` counts.

**As built.** `tests/units/run.py entries` compares more than the count: place, depth, tag, name, addresses, line, type and ranges of every entry in 17 programs, from DWARF 2 to 5, and where each sibling begins. `Walk` has all that's needed to read a unit; `say` reads any attribute into a `Saying`, whose texts and bytes are addresses in the mapped file. A first planted fault showed that `objcopy` doesn't pack a section that it adds in the same run, so that a test of `WP-07` had tested nothing: look at what a tool made before you test with it.

### WP-09 — The index

**Read.** Doc 00 §5, doc 01 §3. `.nitpick/meta/specs/CONCURRENCY_REFERENCE.md` on `thread`, joins and leases. `../npkmake` has none of it; this is the suite's first program with threads.

**Do.**
1. `index.npk` (`PORT-06`) with one thread: rows, sorting, looking up by name and address.
2. `index_threads.npk`: units dealt out by size, an arena for each thread, joining.
3. Settle what becomes of the program if a thread reads a mapped file that has got shorter.

**Done when** the index is the same with one thread and with sixteen, and the generator's large program is ready in the time of doc 05 §7.

**As built.** One pass over all units makes the rows: 90,000 functions in 37 ms, and with four threads in half of that. `.debug_names` and `.gdb_index` aren't read, for that would save little: they lead to a unit, whose entries have to be gone over all the same, and this pass goes over 480 MB a second with one thread. `save gdb-index` has moved to `WP-52`. A small program's index is made when somebody asks for a name; from 4 MB of debug information on `main` has it made at once, by up to eight threads, because only an `async` function can begin any. They begin each other one inside of the other, for a loop would wait for each (docs/FINDINGS.md, 8). They run while no program does, and what we started ends with us, so a fault in one of them leaves nothing behind.

### WP-10 — Lines and source

**Read.** Doc 01 §3, doc 02 §8. `../npkld/src/input/line_table.npk`. `../nitpick-regex` for patterns, or `../npkld/src/resolve/name_rules.npk`.

**Do.** `lines.npk`, `files.npk` with folders and substitutes, `list.npk`, `pattern.npk`. `list`, `info line`, `info source`, `info sources`, `search`, `directory`.

**Done when** the cases of `source.talk` pass, but for `info scope`.

**As built.** `lines.npk` has the rows of a unit by address and all source files once, by their full names; `tests/units/run.py lines` compares 1,800 rows with `llvm-dwarfdump`. `spots.npk` reads places as people write them, for `list`, `info line` and later `break`. `pattern.npk` follows all ways through a pattern side by side, so none takes longer than its length times the text's; 1,500 patterns made by chance find what `grep` finds, and one of them sent `grep` into minutes. Two answers of gdb aren't copied: `info line` of a header's line repeats a place, and `list` of a variable also shows where it's only declared. The cases `list_follows_the_program` and `lines_have_addresses` wait for `WP-24` and `WP-12`.

### WP-11 — Types

**Read.** Doc 01 §5.

**Do.** `types.npk`, `print_type.npk`, `layout.npk`. `ptype`, `whatis` of types and names, `info types`.

**Done when** `case:types_by_their_names` and `case:the_layout_of_a_structure` pass, but for `print`.

**As built so far.** Types are rows that are made when somebody asks for one, and their parts when somebody asks for those. `ptype` opens a structure, one without a name inside of it, and no more: gdb counts so. `ptype/o` leaves out the room that gdb finds in some unions, for there is none.

### WP-12 — Names and places of values

**Read.** Doc 01 §4, §7.

**Do.** `scopes.npk`: blocks, functions, names from inside to outside. `places.npk` (`PORT-07`): DWARF's machine with its limits, lists of places, pieces, values at the entry. `names.npk` in `cmd/`: `info functions`, `variables`, `scope`, `address`, `locals`, `args`.

**Done when** the unit test has every operation once, and an expression that goes round in a circle ends with an error.

**As built so far.** `scene.npk` finds what a name means, from the innermost block outwards; `places.npk` runs DWARF's machine, also for values at the entry of a function, which count only if the call names this very function. gdb knows nothing of a function that was folded into all its callers but its copies, so `print` of it is an error and `break` stops in each copy. Where a variable is, `describe.npk` says in gdb's words, down to DWARF's operations. A variable that the program only declares, such as `stdout`, has a row in the index too, for its type. Unit tests of each operation are still to come.

### WP-13 — Split information and macros

**Read.** Doc 01 §2, §9. `../npkcee/src/pp/macro_expand.npk`.

**Do.** `split.npk` for `.dwo`, `.dwp` and `.gnu_debugaltlink`; `macros.npk` with the state of a file at a line; `macro_expand.npk`. `macro`, `info macro`, `info macros`.

**Done when** `case:split_debug_information_is_found` passes as far as there's `print`, and a `.dwo` that's missing costs one warning.

**As built.** `split.npk` gives each split unit a row of its own among the files of debug information, whose sections are those of the `.dwo` file but for addresses, lines and the old lists of ranges. So nothing else has to know of it: an address leads to the split unit, and names are found there. The file itself leaves no image behind, only its bytes; a program with 1,500 `.dwo` files is loaded in 0.14 s with 27 MB, and by gdb in 0.46 s with 137 MB. A unit in a package is found by the hash in its table. Test programs are split by GCC and Clang, in versions 4 and 5, with types in units of their own, and packed by `llvm-dwp` and GNU's `dwp`; `dwz` shares information between two of them. `llvm-dwp` of LLVM 20 never ends on GCC's files of version 5, so nobody's answers are known for these. On the way, a line that's compiled into many units became as many places as it has in gdb, and the file that `list` shows now says which of several names is meant.

`src/dwarf/macros.npk` keeps a unit's macros as events with a table of their names, and `src/expr/macro_expand.npk` was written anew instead of taken from npkcee: here a text goes in and a text comes out, blanks included, and each piece of it knows which part of the given text it stands for. `src/cmd/macro_commands.npk` has the commands. In SQLite with `-g3`, all 38,000 lines of `info macros` and the like are those of gdb, and `print SQLITE_OK` takes 0.07 s and 24 MB from start to end (gdb 0.26 s and 74 MB). `macro expand-once` says, as gdb does, that there's no such thing yet.

### WP-14 — Second opinion and damaged files

**Read.** Doc 05 §3, §5. `../npkld/tests/` for its random and damaged inputs.

**Do.** `tests/type_maker.py` makes C files with random types; `tests/dwarf.py` compares what `npkdebug` knows of a program with `llvm-dwarfdump` and `readelf`; `tests/malformed.py`. Gates `dwarf`, `malformed`.

**Done when** 100,000 damaged inputs cause no crash, no hang and no more memory than allowed.

**As built.** Each number makes one input, always the same, so that a failure can be had again with `--keep`. A damaged program is never run; for the stack a whole one runs, with the rules of a damaged one. Random types found what no talk had: complex numbers within something and in formats, `char x[]` at the end of a structure, members of arrays of structures in `ptype/o`, `(__typeof__(x))y`, and bits that are no `long double`. gdb itself crashes when it casts a number to `_Complex double` by another name. Systems don't have libraries with debug information any more, so the gate has none.

**Checkpoint CP-2.** Follow doc 06 §5.5.

---

## Stage 3 — Values

### WP-15 — How values look

**Read.** Doc 02 §4. All of `values.talk`. `../npkcee/src/sema/softfloat.npk`.

**Do.** `value.npk` (`PORT-08`), `formats.npk`, `floats.npk` with the shortest digits rule of doc 02 §4 for five sizes, `strings.npk`, `print_value.npk`, `history.npk`.

**Done when** a million random `float`, `double` and `long double` look as gdb's `printf` and `print` say, in a comparison with `printf` of the C library.

**As built so far.** `tests/talks.py` has long talks with gdb and with npkdebug and compares every word: 75 of them, with over 24,000 answers. It found more in a day than reading gdb's manual did in a week of planning. What stays different is listed there with its reason. Of all characters behind a number in hexadecimal only the first is written as a number too. 1.5 million random numbers are printed as the C library prints them (gate `dwarf`), by numbers near to the exact ones and with a bound for the error; only where that leaves a doubt the exact way is taken.

### WP-16 — From text to a tree

**Read.** Doc 02 §3. `case:the_input_of_an_expression_can_be_wrong`.

**Do.** `lexer.npk`, `parser.npk` by precedence, `type_names.npk` for casts and `sizeof`, where a name decides whether it's a type. Trees are rows in a table, with a limit to their depth.

**Done when** the unit test has 300 expressions with their trees, and 100,000 random texts end with a tree or an error.

**As built so far.** The tree is built by precedence, and names are looked up on the way, for only they tell a cast from a product. `sizeof` takes a type in brackets only. 400,000 random texts end with a tree or an error (gate `malformed`); they found that an expression that changes memory twice lost its frames.

### WP-17 — From a tree to a value

**Read.** Doc 02 §3. `expressions.talk`. `../npkcee/src/sema/operators.npk`, `convert.npk`.

**Do.** `numbers.npk` with C's conversions and gdb's ways, `eval.npk` (`PORT-09`), `assign.npk`, `variables.npk` for `$name` and registers, `functions.npk` for `$_strlen` and the like. `print`, `output`, `set var`, `whatis EXPR`.

**Done when** `expressions.talk`, `types.talk` and `values.talk` pass, but for calls into the program.

**As built so far.** `$_siginfo` has a type of its own, for the program may know nothing of signals. The functions of the debugger are values that can be printed but not changed. Of gdb's variables those for probes, traces and exceptions are missing.

### WP-18 — Memory

**Read.** Doc 02 §5. `memory.talk`.

**Do.** `x`, `display`, `find`, `dump`, `append`, `restore`, `compare-sections`, `mem`.

**Done when** `memory.talk` passes, but for `x/i`.

**As built.** The files of `dump` are gdb's, byte for byte, in all five formats; Tektronix' leaves lines of zeros out, and its last pages come first. `restore` reads three of them. A text or a list in braces that's asked for its address goes into the program, with the program's own `malloc`. `compare-sections` of a program that was moved compares it where it is, and gdb where it isn't. `x/i` comes with `WP-21`.

### WP-19 — Calls into the program

**Read.** Doc 03 §12. The System V ABI on classes. `../npkcee/src/abi/sysv.npk`.

**Do.** `abi.npk`: where arguments and results go. `call.npk`: the frame, the trap at the end, what happens if it stops or dies on the way.

**Done when** 500 random signatures, made by `tests/type_maker.py`, get their arguments and give back their results.

**As built so far.** `tests/calls.py` calls 540 functions with random parameters, at `-O0` and `-O2`; each compares what it gets with what it should get. 40 of them are written the old way, which has no types for its callers. That a structure is packed isn't said anywhere; its members show it. A function comes back to a trap on the stack, as with gdb. Where the stack holds no code that's a fault at a known address, and as good. If a call was given up and comes back later, all is put back without a word.

**Checkpoint CP-3.** Follow doc 06 §5.5.

---

## Stage 4 — Instructions and the stack

### WP-20 — From bytes to an instruction

**Read.** Doc 01 §8. `../npkasm/src/contracts/encoder_spec.npk` on what a row means, `../npkasm/src/encode/insn_table.npk`. Intel's manual, volume 2, chapter 2 and appendix A.

**Do.**
1. `scripts/gen_insns.py`: the table by prefix, map and opcode, from npkasm's. It says which forms it leaves out and why.
2. `decode.npk` (`PORT-10`): prefixes with REX, REX2, VEX, EVEX and XOP; ModRM, SIB, displacement and immediate; length; what's read, written and jumped to.

**Done when** every form of npkasm's table goes from bytes back to the same instruction and operands.

**As built so far.** Every form goes back to gdb's words, and all code of the C library, gdb and Clang does. The table is text in the program, one line for each prefix, map and opcode, so nothing has to be made at the start: the first instruction takes no longer than the others. All of the C library takes 1.1 seconds, and gdb needs 3.5. What an instruction reads and writes isn't there yet; whoever needs it first (`WP-44`, `WP-50`) adds it to `PORT-10`.

The commands about registers have gdb's groups. GitHub's machine has a smaller processor than this one, and there npkdebug saw no `ymm`. The likely reason, which couldn't be tried here: `cpuid` was stepped over, and in a virtual machine the trap of such a step may get lost. Now a trap stands behind it, and the unit test compares the answer with the parts that the kernel names. A register that the processor has and the program doesn't use, such as `pl3_ssp`, is `<unavailable>`.

### WP-21 — The text of instructions

**Read.** `code.talk`. `objdump --help` on the ways of writing.

**Do.** `insn_text.npk` for both ways of writing, with suffixes only where they're needed, `disassemble.npk` with its letters, `x/i`, `disassemble-next-line`, a second opinion in `tests/insns.py`. Gate `insns`.

**Done when** all code of `clang-20`, `libc.so.6` and gdb itself has the same lengths as with `llvm-objdump`, and the same text as with gdb.

**As built.** gdb's own answers taught the table what no manual says: which prefix is told, and how; that `xacquire` stands only in front of what can be locked; how much of an unknown instruction is skipped. Random bytes in a row found more than single ones, for a difference in length shifts all that follows. What still differs there are bytes that are no instruction, or that REX2 makes strange.

`disassemble /m` goes by the rows of the line table, each up to the next one, and not by the lines where a step would stop. A frame that stands at the call of a folded function shows no code with `disassemble-next-line`.

The talks for this package go through whole programs by instructions, and most of what they found was elsewhere: `break send` missed the C library's `send`, a step out of a stub stopped inside of the linker, a step into a signal's handler was taken for a `SIGTRAP`, and a breakpoint without memory below it let the program run away. All of that is repaired, with talks of its own (`handlers`, `by signal`, `tails`, `doubles`, `no memory`).

### WP-22 — The way back up

**Read.** Doc 01 §10. The DWARF 5 standard, §6.4. `../npkld/src/input/eh_split.npk`.

**Do.** `rules.npk` from both sections, `unwind.npk`, `guess.npk`; `tests/unwind.py` with its shadow stack. Gate `unwind`.

**Done when** the caller is right at every single instruction of the tests' programs, prologues, epilogues, stubs and handlers included.

**As built so far.** The rules of both sections are read, and code without any is seen through by its first instructions, as gdb does: registers pushed, room made once, or a frame pointer. `tests/programs/beginnings.S` has one of each kind. The gate `unwind` steps through 26 programs, into the C library too, and a shadow stack knows the caller: all of 57,000 places are right, in programs without any rules too. For those, what leads from here to the next `ret` is followed first, since that's certain, and only then the function's beginning. With the C library's debug information the gate also showed that gdb calls a function in C as the linker does, that `break malloc` has to find it all the same, and that a breakpoint stands at the very first instruction if GCC has followed the variables of that file.

### WP-23 — Frames

**Read.** Doc 02 §6. `stack.talk`, `fast.talk`.

**Do.** `frames.npk` (`PORT-11`), `folded.npk`, `show.npk`, `cmd/frames.npk`: `bt` with all options, `frame`, `up`, `down`, `info frame`, `frame apply`, `faas`.

**Done when** the frames of `stack.talk` and `fast.talk` are gdb's, as far as breakpoints get there.

**As built so far.** Frames of functions that were folded in, of handlers, of our own calls, and of functions whose last call was a jump. `frame apply` and `faas` do a command in each, and end when it lets the frame go; those and `thread apply` are in `cmd/threads.npk`.

**Checkpoint CP-4.** Follow doc 06 §5.5.

---

## Stage 5 — Control

### WP-24 — Breakpoints

**Read.** Doc 02 §7, doc 03 §4. `breakpoints.talk`.

**Do.** `where.npk` from text to addresses, `stops.npk` (`PORT-12`) with locations and what's decided at a stop, `conditions.npk`, `cmd/breakpoints.npk`. Debug registers for `hbreak`.

**Done when** `breakpoints.talk` passes, but for `watch` and scripts.

**As built so far.** A place is looked up again when a library comes or goes and when the program's file changes. Conditions, counters, commands, `dprintf`, `rbreak`, `save` and `clear` are there; `hbreak` uses ordinary traps so far. A name without debug information means every function that has it, in each library and in each version, and the program's own stub as long as the library isn't there. Where a resolver chooses the function, a stop of our own waits at the end of the resolver, or the program's table already says what was chosen.

### WP-25 — Steps

**Read.** Doc 03 §5. `stepping.talk`.

**Do.** `ways_out.npk` finds a line's exits; `steps.npk` has one plan for all commands of the table; `skip.npk`; values returned, `return`, `jump`.

**Done when** `next` over a line that turns a million times takes as many stops as the line has exits.

**As built so far.** `step` and `next` go by single instructions and run over calls at full speed. Hard were rows of the line table that are no statements, and functions folded in that go on in several pieces: the talks `step folded-2` and `step pieces` have them all.

### WP-26 — Watching

**Read.** Doc 03 §6. `watching.talk`. Intel's manual, volume 3, on debug registers.

**Do.** `watched.npk` takes an expression apart, compares, ends with a frame, and deals the four registers out over all threads; stepping as the last resort until `WP-51`.

**Done when** `watching.talk` passes, but for the kernel's writes.

**As built.** What an expression depends on isn't worked out from its words: the values that are read while it's evaluated are noted, and looked after from then on. So `*p` goes along with `p`, and `a > 1 && b > 2` looks at `b` once that matters. `hbreak` has the same registers. While something is watched, the program stops at the start and end of each system call, and what the kernel wrote is found there. When a thread's system call ends, another one may have written a moment ago and its trap is still on the way: debug register 6 of that thread says so, and the stop is its own.

Without the processor, each instruction is a step. That takes 5 µs, about half of gdb's time. The talks are in `tests/questions/`, where a talk is a file with a command on each line.

### WP-27 — Signals and system calls

**Read.** Doc 03 §7. `signals.talk`. `signal(7)`, `sigaction(2)`.

**Do.** `signals.npk` with `handle`'s table; `scripts/gen_syscalls.py` makes `syscall_names.npk`; both stops of a call, and the compared watches.

**Done when** `signals.talk` passes, and `case:the_kernel_writes_into_watched_memory` too.

**As built.** gdb counts signals from 1 to 15 in an order of its own: 10 is `SIGBUS`, and the kernel's 10 is `SIGUSR1`. So `handle 10`, `signal 10` and `catch signal 10` mean gdb's. As soon as the C library is there, `SIG32` and `SIG33` pass without a word, for it cancels threads with them. The names and groups of system calls are those that gdb answers with; which end of a call a thread has stopped at is asked of the kernel (`PTRACE_GET_SYSCALL_INFO`), so nobody has to count. `catch signal all` doesn't stop at npkdebug's own traps, as gdb does at its own ones in the dynamic linker.

### WP-28 — Shared libraries

**Read.** Doc 03 §9. `libraries.talk`. `rtld-audit(7)`, `<link.h>`.

**Do.** `probes.npk`, `libraries.npk` with namespaces, waiting breakpoints, `catch load`, `sysroot`, the `vdso`.

**Done when** `libraries.talk` passes with glibc, and a program with musl does the same.

**As built so far.** The dynamic linker has probes for each change of its list (`probes.npk`), and stops of our own wait at three of them, where gdb's wait too. `info sharedlibrary`, `sharedlibrary`, `catch load` and `catch unload` are there, also with several lists of the linker (`dlmopen`), and `info probes` and `break -probe`.

### WP-29 — Threads

**Read.** Doc 03 §3, §8. `threads.talk`.

**Do.** Many threads in the loop of `WP-03`; all stop, `scheduler-locking`, `non-stop`; stepping over a trap beside others; `thread_local.npk`.

**Done when** `threads.talk` passes 200 times in a row under load.

**As built so far.** All threads are stopped before anybody looks at one of them. The first thread's end is told only when all others are gone, so it's waited for last. A thread that was asked to stop may have stopped for something else already; its stop then comes when it's stepping. `tests/commands.py threads` runs one program 80 times for that. `info threads`, `thread`, `thread apply`, `thread name` and `thread find` are there. What goes on in the background is heard in `hear()`: it asks the kernel without waiting, and `wait_meanwhile()` waits for a signal or a line. `do_meanwhile()` does one command, and `rest_meanwhile()` stops all threads for those that need it. `tests/commands.py background` asks 151 questions while a program runs. `src/live/thread_local.npk` finds the variables that each thread has for itself, also those of libraries that are loaded later, and those that only the linker's names tell of. `non-stop` is still to come.

### WP-30 — Processes

**Read.** Doc 03 §8, §10. `processes.talk`. `proc(5)`.

**Do.** `forks.npk`, `inferiors.npk`, `attach.npk`, `proc.npk`, `tests/stress.py`. Gate `stress`.

**Done when** 500 times `attach` and `detach` leave no trace.

**As built.** What belongs to a program is in `src/run/spaces.npk`: its process, its files, its arguments and environment. The rows of another program's files stay in the tables, but are out of sight, so nobody else has to know that there are several. A breakpoint has its places in all of them, and each place says which program it's in. Processes that a fork made share their files until one becomes another program; a program that `vfork` made borrows memory, and our traps are taken out for the lender before it goes on.

`attach` seizes and doesn't send a signal, so a stopped program stays stopped. A thread that was asked to stop may have run into a trap a moment before, and the kernel tells that second: it's asked for (`PTRACE_PEEKSIGINFO`). While a program that was there before us stands still, nothing is left to do for it: registers are written, debug registers are off, and no thread stands at the signal of a trap. So it goes on unharmed if `npkdebug` is killed then, which it doesn't after gdb.

`checkpoint` has the program make a copy of itself with a system call (`src/run/checkpoints.npk`). The copy is no child of the program, and its places in open files come back with it.

### WP-31 — Core files, random talks

**Read.** Doc 03 §10, doc 05 §4. `core(5)`.

**Do.** `core.npk`, `core_out.npk`; `tests/diff_gdb.py`. Gate `talks`.

**Done when** gdb reads our core files and we read gdb's and the kernel's, and 10,000 random talks are the same.

**As built.** A core file is a program that stands still: its registers and its memory come from `core.npk`, and all other code asks as if it ran. Nothing in the file is believed, and one that's cut short is read as far as it goes. What it leaves out because it's in a file is read from that file, as long as its first 1,024 bytes are the same. `generate-core-file` goes by `/proc/PID/smaps` and the filter that the kernel uses, writes the registers of all threads as the kernel would, and `gdb` shows the same of it as of the living program. Each processor lays its wide registers out in its own way, and a note says how (`NT_X86_XSAVE_LAYOUT`, as newer kernels write it). Parts at the end that hold nothing, such as those of AMX, are left out, for gdb reads only sizes that it knows.

`tests/diff_gdb.py` makes a program of functions, loops, structures, unions, arrays and pointers, has it compiled by GCC or Clang at one of four levels, and has eight talks about it. Of a talk that differs it looks for the shortest part that still does. Over 30,000 talks found what no list of questions had. Two of the faults would have cost a user hours: a breakpoint was passed by when the instruction in front of it wrote a watched value without changing it, and also when it stood right behind a stop while a value was watched step by step. Most others were about functions that the compiler has folded in: where they begin, which line that is, and what a condition's variables mean there. Talks that found something are had each time (`FOUND`), and what gdb does otherwise for a reason is named there with the reason.

Which characters of a text are shown is for the C library to say, for gdb asks it too: `scripts/gen_printable.py` makes the table.

**Checkpoint CP-5.** Follow doc 06 §5.5.

---

## Stage 6 — Languages

### WP-32 — C++

**Read.** Doc 01 §6. `classes.talk`. The Itanium C++ ABI on tables of virtual functions and names. `../npkld/src/resolve/demangle.npk`.

**Do.** `demangle.npk` from npkld, with its commit; `cpp_names.npk` for looking up; `cpp.npk` for objects, bases, references and exceptions; `overloads.npk`.

**Done when** `classes.talk` passes, but for the standard library's types.

**As built.** Names come first: `name_store.npk` keeps the scopes of a unit, `cpp_names.npk` says what an entry is called with all of them, `cpp_scope.npk` finds what a name means where somebody stands, through `using`, other names for namespaces, `inline` ones and the bases of a class. `canonical.npk` has one way of writing for what compilers, the linker's names and people write differently, and `signatures.npk` finds functions by their parameters. Inside a class, `cpp_types.npk` writes the parameters of its template and its own typedefs instead of what they stand for, in the order that gdb was seen to go by.

`cpp.npk` has the parts of an object: static members, bases, those that the object's table places, pointers to members. `cpp_casts.npk` finds the whole object behind a pointer, which `set print object`, `dynamic_cast`, `typeid` and `info vtbl` need. `overloads.npk` chooses among functions, methods and operators. What a function takes by value is copied and ended by its own class if that has a way of its own to do it, as the C++ ABI wants, and such objects lie below the stack (`run.reserved`) while others are called. An exception that nobody catches in a function called by hand stops at `std::terminate`, and everything is as before.

Exceptions are caught at the probes of the C++ library, whose arguments are also `$_probe_arg0` and so on, and `$_exception` is what flies. A step, `finish`, `until` and `advance` also end where an exception that passes over them is caught: the goal is the place where the library begins to catch, and it counts if the handler's frame is far enough out. `language.npk` says which language counts, for `set language` too.

`complete_names.npk` has what Tab offers of a program, in C too: variables that are seen here, members of what stands in front of a dot, types, values and whole signatures, also from the middle of a name, as `Item::co`.

GCC says nothing about the place of a destructor in the table, so `ptype` writes `virtual` in front of one only for Clang's code, as gdb does. A name such as `numbers<int>` may as well be a comparison: it's a template only if there's one with that name.

### WP-33 — Rust

**Read.** Doc 01 §6. `rustc`'s debug information, by looking at it with `llvm-dwarfdump`. `../npkld/src/resolve/rust_name.npk`.

**Do.** First a program in Rust and its cases, with gdb's answers; the compiler comes pinned from Ubuntu's archive. Then `rust.npk` and `rust_expr.npk`.

**Done when** at least ten new cases hold.

**As built.** `scripts/rustc.sh` fetches Ubuntu's `rustc` 1.93.1 with its library into `.tools/`, by the checksums of `tests/tools.toml`, and installs nothing. `tests/programs/rusty.rs` has something of everything, and is also built with `-O` and with the newer names of symbols.

`rust.npk` tells tuples, texts and slices from other structures, finds the variant of an enum that's there, and writes types and values. Trouble with a text or an enum stands in its place, and what's around it is shown. `rust_expr.npk` reads expressions into the same tree as those of C: `step`, `expect` and `assignment` of the parser lead there if the language is Rust. `rust_work.npk` works out what C doesn't have, and gives numbers the types that Rust has for them. A name is looked for where the program stands, then everywhere: `Option<u32>` is good if there's one of that name, and what belongs to the crate of `main` comes first. A function or a variable needs one of its modules in an expression, or `print shelf` would find a function where the variable is gone. `rust_call.npk` has the ways into and out of functions (doc 03 §12).

`step` halts in a function of `rustc` at the first line behind its beginning that isn't above that in the file. That's what gdb does if the name of the compiler begins with `clang`.

Walks through optimized Rust found things that C has as well: a file goes by the name that each unit gives it; what the linker left out isn't there; a parameter of a folded function may be known by a variable beside it; `return` leaves `main` too; `x` and `print/r` go on with the letter of `print`; and of an array that's larger than `max-value-size` the beginning is shown.

`Vec`, `String` and `HashMap` are shown as they're made, until WP-36 has views for them.

### WP-34 — Nitpick

**Read.** Doc 04 §6. `nitpick.talk`. In `.nitpick/meta/specs/`: `TYPE_REFERENCE.md` on layouts, `runtime/npkrt.ll` on `%npk.exec`.

**Do.** `scripts/gen_npk_errors.py` makes `npk_errors.npk`; `npk.npk` for names, traps, `failsafe`, chains and lines nearby. The language's own values and expressions wait for the compiler's debug information.

**Done when** `npkdebug` names function and cause of a planted trap in each of the five sisters.

**As built.** `npk.npk` finds the places in the code that name themselves, and makes rows of lines of them, which hang on the program's image and not on a unit. `here_at` answers with them if nothing better is there, so breakpoints, steps, `list` and frames know them without more ado. A line whose place has no unit is one that's only near, and that's what the frames say.

`catch trap` and `catch failsafe` are breakpoints at `npk_trap` and `npk_failsafe`, like those that C++ has for its exceptions. An error's number at a trap is in the first argument. For `info error-chain` it's the one that all places with the origin's number agree on, since one line may be able to fail in several ways.

These are commands of our own: `commands.tsv` has them with the reason `own`, and `find_command` takes one only if gdb has none that begins so.

Tried on copies of the five sisters with a trap planted in each: an index, a division, a sum, a difference and an `Unreachable`. Each time function, line and cause were named. 600 programs with damaged tables, symbols and code found no fault.

`npk_expr.npk` isn't there: the compiler writes no debug information yet, so there are no variables that an expression could name (doc 04 §6).

### WP-35 — The suite

**Read.** `../npkcee/tests/debug.py`, `../npkasm/src/emit/debug_sections.npk`.

**Do.** `tests/suite.py`: the cases' programs compiled by npkcee and linked by npkld, and one assembled by npkasm, at the commits of their `main`, pinned here. The long talks with these programs too.

**Done when** each difference to GCC's program is explained by the compiler, or is a fault with an entry in doc 06 §8.

**As built.** `scripts/suite.sh` builds the three from their pinned commits with our own compiler, in under a minute. npkcee takes GCC's options, so each program is made with the same ones, and `tests/suite.py` has all talks about C with them. npkasm reads NASM's language, which no compiler of the suite writes, so it has a program of its own, `squares.asm`.

npkcee makes its code with LLVM, but calls itself by its own name, and gdb goes by names. At first 546 of 29,192 answers were different, and all of them were ours to repair:

- LLVM's line tables say where a function's own work begins. That counts whoever wrote them, not only for Clang.
- What a compiler calls a type of numbers is put in order: `unsigned __int128` is `unsigned int __int128`.
- Values that are partly nowhere: a function doesn't take them, a new value for such a part is lost, and a variable of the debugger remembers what's missing.
- `n@entry` says why nobody knows it: the compiler wrote nothing of the call, or there's no caller.
- `return` writes only the bytes of the result, and the rest of the register stays.
- `x/-2i` goes back over what fills up the space between functions. `disassemble /s` begins further up if its first line was begun elsewhere.
- `whatis` refuses what `print` refuses for data without debug information.
- `break +`, `break -` and lines in front of the first.

Ten answers are gdb's own mistakes or have junk from the stack in them, and are named in `EXPLAINED` of `tests/suite.py`.

### WP-36 — Views

**Read.** Doc 04 §7. What gdb says of the types there, for each of them first as a case.

**Do.** `parse.npk`, `show.npk`, `built_in.view`. `info pretty-printer`, `explore`.

**Done when** all views of doc 04 §7 have a case, and a list that comes back to itself ends.

**As built.** `parse.npk` reads the statements into rows, `show.npk` finds the view of a type and writes what it says, and `bound.npk` gives an expression the names of the view. The expressions are read once for each value and worked out for each part. `gen_views.py` puts `libcxx.view` and `built_in.view` into the program as one text.

Every variable of a program with a hundred containers was shown to gdb with GCC's printers, with all settings of `print`, and with damage done to the containers. Then the same program was compiled with LLVM's library, where npkdebug has to say the same as before (`tests/commands.py libraries`). That program brought a fault to light that no other had: `std::numeric_limits<long>::min()` is written in ten bytes, and npkdebug took it for damage and read nothing more of the whole file.

Around it these came right as well:

- Names of templates are written as gdb does, whoever compiled them: `Fn<int(char)>`, `UL<int, 3ul>`, `Ch<(char)97>`, `Many<int const* const*>`.
- What an operator gives has the type itself and not another name for it: `whatis -k` is `int`. `whatis x ? f : d` looks at `x`.
- `info types`, `info functions` and `info variables` write each name in the language of its own file.
- `restrict` is `__restrict__` in C++. Members with one name in two bases are told apart also if they lie at one address.
- Of a constant and another method with one name, the object decides.
- `Box<[T]>` and `Box<str>` of Rust are a slice and a text.

`explore` is `exploring.npk`. Its questions are answered by the lines of the input, in order, and what's left of them are commands again.

**Checkpoint CP-6.** Follow doc 06 §5.5.

---

## Stage 7 — Interfaces

### WP-37 — Scripts

**Read.** Doc 02 §2. `scripts.talk`.

**Do.** `script.npk`, `printf.npk`, `logging.npk`, `shell.npk` with `pipe`.

**Done when** `scripts.talk` passes, and `commands.talk` is empty of pending cases.

**As built.** All lines that are still to be done are on one list, and nothing calls the interpreter for a block: behind the lines of a loop, a hook or a command of the user's stands one that says what comes then. So an error leaves the list in order, and loops cost no memory. The commands of a breakpoint come when the command that led there is done, as with gdb. `printf` is in `cmd/printing.npk`, `shell` in `cmd/plain.npk`, and the files with settings in `cmd/beginning.npk`. `cmd/inside.npk` has small commands that no package had taken: `maintenance info sections` and `line-table`, `info main`, `edit`, `path`.

The first time that somebody ran a program at a real terminal, npkdebug ended at the next prompt: the terminal was still the program's. `live/foreground.npk` gives it away and takes it back, with its settings. And Ctrl-C ended npkdebug, when a command worked or when the program had another terminal. A handler of a few instructions notes it now, and passes it on to the program that runs. `tests/terminal.py` types at a program too since then, and `tests/stress.py asked` sends signals at random moments.

All tests had asked in batches, where gdb says less. When the same talks were typed, more than 2,000 answers differed: a "typed" command says what it did and asks before something is lost, one in a script doesn't, and lines break where the screen ends. `Line.typed` in `cmd/table.npk` knows which it is. Who writes a long line says with `may_break` where it can break, and `break_lines` does it when it's written out, by a rule that was measured with 280 lines of chosen lengths. The talks are typed in every run now (`tests/commands.py typed`, `ways`, `narrow`). `exec-file` and `symbol-file` keep the program and its names apart, and names of files can have quotes and options.

Many settings were taken and shown, and nothing came of them. Each has been tried with a program where it matters. Those that `npkdebug` doesn't do yet or never will are refused now, the others work: bases of numbers, `case-sensitive`, `step-mode`, `observer` and `may-…`, `dprintf-style`, `stop-on-solib-events`, `inferior-tty`, the character sets. `scripts/gen_charsets.py` asks the C library what each byte is in the 229 sets that have one byte for a character. A condition or a `dprintf` whose function comes by the same breakpoint calls itself without an end, also in gdb; `condition_of` and `in_print` in `run_store.npk` let such a call pass. `cmd/prompts.npk` works out `extended-prompt`. A list of the settings that no line of the source looks at found the rest: `nested-type-limit`, `multiple-symbols`, `suppress-cli-notifications`, `verbose`, `raw-frame-arguments`, `trust-readonly-sections`, `interactive-mode` and the timeouts of called functions, which `live/interrupts.npk` ends with a SIGALRM. What's left on that list belongs to later packages (colours, remote, traces, recordings), is about how gdb works inside, or makes no difference here. The options of the command line are compared with gdb's, with the exit codes. Of the planted faults, four had lost their place in the source, and nobody had noticed, for GitHub tries only a few: the gate `plan` looks at that now.

### WP-38 — MI

**Read.** Doc 04 §8. gdb's manual on the machine interface.

**Do.** First the talks in `tests/mi/`, at least 60, with gdb's answers. Then `mi.npk` and `mi_variables.npk`. Gate `mi`.

**Done when** an editor that speaks MI can debug `calls` without noticing.

**As built.** Nobody in the core knows of MI. `events.npk` compares threads, programs, libraries, breakpoints and settings with what was told last, whenever something is written, and tells what's different. Only going on, stopping and changed memory are told by those who do it. The commands use the functions that a person's commands use, or those commands themselves, and write their answers with `records.npk`. Variable objects keep their words and the frame that they belong to, and are worked out anew each time. After `-enable-pretty-printing` a container's parts come from its view, one by one (`parts_by_view` in `view/show.npk`).

`tests/mi.py` gives both debuggers the same 20 talks and compares 2,630 parts of their answers: what's said, what has happened, and the record itself. The talks also found that `next` in a program's first function ended too early, and that `tcatch load` was called temporary. With `mi-async`, and after `-exec-continue &`, commands are answered while the program goes on.

### WP-39 — DAP

**Read.** Doc 04 §8. The protocol's specification and its schema.

**Do.** First the talks in `tests/dap/`, at least 40. Then `json.npk` and `dap.npk`. Gate `dap`.

**Done when** VS Code's own test client gets through a session.

**As built.** The program always goes on in the background, so `adapter_waits()` listens to it, to the editor and to what the program writes at the same time. A request uses the same functions as a person's command. `dap_events.npk` compares what's there with what was told, as for MI. Whatever can be opened gets a number in `holders`: a value in memory is read again when it's opened, any other is kept in `ValueStore.held`, and all numbers go when the program goes on. The program writes to a pair of pseudo-terminal files that npkdebug holds, for through a pipe its lines would come late, and reads from `/dev/null`. `pause` stops all threads with `PTRACE_INTERRUPT`, so no signal is needed.

`tests/dap.py` has 36 talks with both debuggers and compares 497 answers. Each message is checked against the protocol's schema, which gdb's own messages don't always fit. Messages that make no sense found that `1 + 1 + …` with 5,000 parts ended npkdebug, and the talks that an `enum class` with a sign was shown without it. VS Code's test client wasn't tried: it needs Node.

### WP-40 — The full screen

**Read.** Doc 04 §8. `../nitpick-tui` for terminals.

**Do.** `screen.npk`, `windows.npk`, `colours.npk`. Tests draw into a table of characters and compare it.

**Done when** a terminal is as it was after every way to end, a crash included.

**As built, the colours.** Who writes a name or an address puts two marks around it, and `show_colours` makes colours of them when the text is written out: so widths, broken lines and logs don't count them. `highlight.npk` goes through a source line letter by letter. Its rules for C and C++ were measured with gdb, and 60 headers of the system have the same colours in both, all 35,243 lines (`tests/commands.py headers`). The typed talks compare colours too, and `terminals` asks 13 kinds of terminal for colours that they don't have.

### WP-41 — The remote's client

**Read.** Doc 03 §11. gdb's manual on the remote protocol. `../nitpick-sockets`.

**Do.** `packets.npk`, `remote.npk`, `remote_files.npk`, `tests/remote.py` with `gdbserver` and QEMU. Gate `remote`.

**Done when** a breakpoint in a kernel under QEMU is hit, and random packets do no harm.

### WP-42 — The remote's server

**Read.** Doc 03 §11.

**Do.** `serve.npk`: `--serve`, for gdb and for ourselves.

**Done when** the cases pass over it, from both.

**Checkpoint CP-7.** Follow doc 06 §5.5.

---

## Stage 8 — Beyond

### WP-43 — Made code

**Read.** Doc 04 §2. `../npkasm/src/encode/x86_64.npk`.

**Do.** `page.npk`: a page in the program, and its end. `bytes.npk`: the few instructions that we make. `moved.npk`: an instruction at another address. Contracts for all distances, and their proofs. `tests/made.py`. Gate `made`.

**Done when** each form of the table does the same moved as in place, for 100 random states of the registers, or is refused.

**As built.** The stopped program asks the kernel for the page itself. What the program counts lies beside it, in a file without a name that both have, so `npkdebug` reads that while the program runs. 12,700 forms do the same there as in place, and so do the signals that they bring about. Refused are those that tell where they stand, that repeat themselves, far jumps, and what isn't an instruction. The first version took `movhlps` for a load of memory, and only the comparison of all wide registers told so.

### WP-44 — Conditions in the program

**Read.** Doc 04 §2, and the rules there for when it's not allowed.

**Do.** `condition.npk` from a tree to code; `places.npk` decides whether a jump fits; counting; faults inside; `set breakpoint condition-evaluation`.

**Done when** 5,000 random conditions stop at the same passes as with a trap, also with 16 threads, and the limit of doc 05 §7 is kept.

**As built.** `gates.npk` makes the gates, puts them in and takes them out, and leads threads out of them. Doc 04 §2 says what a thread, a handler, a child or a recorder sees of it: nothing. Counting for `ignore`, and a breakpoint for one thread, are done by the program as well. Beside what was wanted, this found faults that had nothing to do with it: the first use of a negative constant of an enumeration was taken as positive, and a step never got anywhere in a program that gets a signal every 50 µs.

### WP-45 — Printing without stopping

**Read.** Doc 04 §2. gdb's manual on tracepoints.

**Do.** `ring.npk`, `trace.npk`: `dprintf` in the program, `trace`, `collect`, `tstart`, `tfind`, `tdump`, `tsave`.

**Done when** a million passes are written and read without a gap, and an overflow is told.

### WP-46 — Recording

**Read.** Doc 04 §3. The paper named in the plan's README. `man 2` of every call in the table.

**Do.** Settle doc 06 §7, points 3 and 4, with small programs, and write the answer into doc 04. Then `format.npk`, `recorder.npk`, `call_table.npk`, `inputs.npk`. `tests/tape.py`. Gate `tape`.

**Done when** the 60 programs of doc 05 §9 are recorded, or refused by name.

**So far.** Programs with one thread are recorded. What was learned: Where the processor can't trap `cpuid`, as on GitHub's machines, the program asks it itself. A tape is for one machine then, and plays only on the processor of it that it was made on, for that one's number is in the answers; `userfaultfd` isn't needed. The program's own `vdso` is changed so that the time comes by a system call. A signal's place is an address, its registers and some memory, so no counter of the processor is needed. What can't be recorded is refused when it's asked for, and the program never notices. Programs with several threads are what's missing.

### WP-47 — Playing

**Read.** Doc 04 §3.

**Do.** `player.npk` (`PORT-14`), `copies.npk` with thinning; `checkpoint`, `restart`; `record save`, `--tape`.

**Done when** each of the 60 is played five times with the same checksums.

**So far.** Each of the 65 programs is played five times. Copies are `fork`s, made by a call that's put into the program, and a player is a copy of one, so a tape in memory needs no image of the program. That a player goes another way is noticed at the next system call at the latest. `record save` writes such images into a file, and whoever opens it goes the same way through each of the programs.

### WP-48 — Going back

**Read.** Doc 04 §3. `reverse.talk`.

**Do.** `back.npk`: every `reverse-` command as forward play with a memory of the last hit; `exec-direction`; bookmarks.

**Done when** `reverse.talk` passes, and 200 random positions of each program go back and forth.

**So far.** Every command that goes back is there, for people and for editors. The trail of single instructions stays from one command to the next, which makes a step take milliseconds. To begin one far behind the last event, the program is stopped by its own alarm after shorter and shorter times. If that comes before it has done anything, the next one has to be longer, wherever the program stands: else `reverse-stepi` may wait for ever. gdb was asked at every turn where it stops: some eighty talks about lines with several statements, recursion, folded functions, libraries, signals, breakpoints on the way and changes by hand. Its rules are on top of `src/run/back.npk`. What comes back later are programs with threads.

### WP-49 — Questions to the tape

**Read.** Doc 04 §4.

**Do.** `questions.npk`: `when`, `goto`, `last-write`, `values`, `first`, `last`, `calls`. Each gets cases of its own with `differs: D`.

**Done when** `last-write` agrees with the programs' own logs.

**So far.** All seven are there, and doc 04 §4 says what they do. `tests/programs/logged.c` notes every change and every call itself, and `tests/logged.py` asks thousands of questions about it: of 60 programs the answers were the same as the notes. That found three faults that no case had: a question from the past began with a copy that had the program's own system call half done, changes by hand made the count of a place start anew, and a repeating instruction was named one too late.

### WP-50 — Explaining

**Read.** Doc 04 §5.

**Do.** First the 60 programs that fail, with the sentence that a good answer has. Then `fault.npk`, `words.npk`, `locks.npk`, `report.npk` with its schema. Gate `explain`.

**Done when** the cause is named in all 60, and in 20 more that somebody else wrote it's named or "not known", never wrong.

**As built.** An instruction's operand is followed backwards through the function, until each part of the address has a name in the source (`origin.npk`), and the pointer's number through the calls to where it came from (`before.npk`). What's worked out has to give the number that's there, else nothing is said of it. 112 programs of ours say so, with GCC and Clang, C and C++, from `-O0` to `-O2`, with AddressSanitizer, UndefinedBehaviorSanitizer, ThreadSanitizer, LeakSanitizer and MemorySanitizer, and each again from a core file. Somebody who had never seen `explain` wrote 24 more and noted what's wrong in each (`tests/explain/foreign.txt`): it names the line each time, the cause or what the source calls it in 20, and in the other four only what's certain. What the mistake was far earlier, such as a size that's too small by two bytes, it can't know, and doesn't say. With a recording, it says who wrote the wrong number.

### WP-51 — Wide watching

**Read.** Doc 04 §2.

**Do.** `wide_watch.npk`: pages without the right to write, the one instruction, system calls. `tests/cases/pending.txt` is empty then, and goes.

**Done when** an array of 1 MB is watched in a program with 8 threads, and every change is told once.

**Checkpoint CP-8.** Follow doc 06 §5.5.

---

## Stage 9 — Ready for others

### WP-52 — Speed

**Read.** Doc 05 §7.

**Do.** `tests/speed.py`, then find what's slow and make it quick. `docs/PERFORMANCE.md` with numbers, machine and date. Gate `speed`.

**Done when** all limits are kept.

### WP-53 — Real programs

**Read.** Doc 05 §3.

**Do.** `tests/real.py`: every program in `/usr/bin` is started, stopped and followed up its stack; every library with debug information is compared.

**Done when** nothing on this machine and on GitHub's makes it fail.

### WP-54 — The documents

**Read.** All documents, and what `help` says.

**Do.** The manual with a first session, the list of commands and settings made from the program, differences, codes, views, the architecture. `tests/check_docs.py` tries every example. Gate `docs`.

**Done when** somebody who knows gdb and somebody who doesn't both get through the manual's first session.

**Checkpoint CP-9.** Follow doc 06 §5.5.

---

## Stage 10 — The ladder

### WP-55 — Rungs 1 to 3

**Read.** Doc 05 §10. `../npkmake/tests/` for the pinned programs.

**Do.** `tools.py`, `pins.toml`, the three rungs, and their gates in CI.

**Done when** all three pass here and on GitHub.

### WP-56 — Rungs 4 to 6

**Read.** Doc 05 §10.

**Do.** The three rungs, and in docs/TESTING.md what they need.

**Done when** all three pass here.

### WP-57 — Version 0.1.0

**Read.** Doc 06 §5.5, §6.

**Do.** `CHANGELOG.md`; the version in the program; a release with the static file, its checksum and how to build the same one.

**Done when** the file from GitHub debugs a program on a machine that has none of our tools.

**Checkpoint CP-10.** Follow doc 06 §5.5.
