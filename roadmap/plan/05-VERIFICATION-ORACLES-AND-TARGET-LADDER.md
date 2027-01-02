# 05 — How `npkdebug` Is Checked, & the Target Ladder

[docs/TESTING.md](../../docs/TESTING.md) says how to run the tests and how to write one. This document says what they have to show. `AT-01` to `AT-24` are the gates of doc 06 §4.

## 1. Principles

- **The answer comes from somewhere else.** From gdb, from a second program that shares no code with `npkdebug`, or from thinking, written down before the program runs. What `npkdebug` said once is never an expected answer.
- **Tests come before code.** The cases were there first. A package begins by making its tests fail and ends when they pass.
- **Every fault that's found stays found.** A repair comes with a case that fails without it (doc 06 §5.3). Random tests are numbered, so a number that failed becomes a case.
- **Each test is tested.** A gate counts only after it has been red for a planted fault (§8).
- **Missing isn't passed.** Without its tool a gate fails; one that's left out is named in the last line.
- **Pinned.** `tests/tools.toml` names every tool with its version. Another version is refused, not tried.
- **Nothing stays behind.** After each test no process, no file and no shared memory of it is left. The harness puts each talk into a process group of its own, and looks.

## 2. The cases (`tests/cases`, `AT-03`, `AT-08`)

Small talks with a debugger, each for one question, with every answer known. They run with gdb, and with `npkdebug` built at `-O2` and at `-O0`. If gdb does something else, the case says so in `differs`, with a reason, and it **has to** fail there. So no case can expect what only `npkdebug` does without anybody noticing, and no reason stays when it has gone.

What differs from one machine to the next isn't in an answer: addresses, process numbers, the insides of the C library. `tests/cases/self_test.py` puts faulty debuggers in between, and the cases have to notice each.

While `npkdebug` grows, `tests/cases/pending.txt` lists the cases that it can't pass yet. A case on the list that passes is a failure too: take it off. The list is empty at checkpoint 8.

Talks over MI and DAP are cases of the same kind, with the answers of `gdb -i=mi` and `gdb -i=dap` (`AT-17`, `AT-18`). `WP-38` and `WP-39` begin by writing them.

## 3. Second opinions

| Gate | What | Against |
| :--- | :--- | :--- |
| `AT-11` `dwarf` | for each program of the tests, where functions begin, which line an address has, the size of each structure and the places of its members, and where variables are; for 200 files made by a generator of C types, by two compilers in DWARF 2 to 5, the same of each type, and how types and values look in every format | `llvm-dwarfdump`; for the types, what the compiler has put into the program, and gdb |
| `AT-13` `insns` | length and text in both ways of writing: each form of the table twice with random registers, addresses and numbers; 6 million answers about random bytes, of which at most one in a hundred may differ, for hardly any of that is code; and all code of the C library with a megabyte each of gdb and Clang. All of gdb and Clang before a checkpoint | gdb; for the lengths `llvm-objdump` too |
| `AT-14` `unwind` | a program is stepped through one instruction at a time, and at each the caller's address, `rsp` and kept registers are compared with what a shadow stack knows | the shadow stack, kept from calls and returns |

## 4. Random talks (`tests/diff_gdb.py`, `AT-15`)

A program made at random (functions, loops, structures, unions, arrays, pointers), compiled by GCC or Clang at one of four levels, and 5 to 40 commands made to fit it: breakpoints with conditions, steps, frames, expressions, changes of values, watchpoints. gdb and `npkdebug` have the same talk, and must say the same, but for what the harness of the cases leaves out. Talks that have found a fault once are had each time. In CI 1,000 talks run, in a full run 10,000.

## 5. Damaged input (`tests/malformed.py`, `AT-12`)

100,000 numbered inputs, 5,000 in CI: programs, core files, split and packed debug information, `.eh_frame`, scripts, views, tapes, and packets of a remote, damaged by changed, missing, doubled and swapped bytes, by fields at their limits, and by references in a circle.

| What `npkdebug` does | Verdict |
| :--- | :--- |
| exit 0 or 1, with warnings or errors | good |
| a script that has become a loop without an end | good, if Ctrl-C ends it |
| exit 3, a signal, more than 5 seconds or 512 MiB, a file outside the folder | failure |

A file that's cut short while it's mapped is one of them (doc 00 §5).

## 6. Many things at once (`tests/stress.py`, `AT-16`)

- 200 threads that come and go, with a breakpoint that each passes, with and without a condition: every pass is counted, none twice.
- Signals from outside, 1,000 a second, while the program is stepped.
- Forks and new programs in a loop, followed and let go. A child that was let go is never hit by a trap.
- `attach` and `detach` 500 times on a program that computes a checksum: it's right at the end, and `/proc/PID` shows no tracer, no changed page, no debug register.
- `npkdebug` is killed at a random moment: what it started ends, and what it attached to goes on, if it stood still. gdb leaves its stopped threads with a signal that the kernel then gives them, and the program ends.

## 7. Speed and memory (`tests/speed.py`, `AT-22`)

Both debuggers run in turn on the same machine, five times, and the best of each counts. So a busy machine disturbs both. The programs are made by a generator: 1,500 files with 90,000 functions, 41 MB.

| What | gdb 17.1 | Limit for `npkdebug` | Goal |
| :--- | ---: | :--- | :--- |
| start and end, without a program | 0.15 s | a tenth of gdb's time | 5 ms |
| break, run to `main`, backtrace in the large program | 0.58 s | half of gdb's | a quarter |
| `info functions` with a pattern, `ptype` there | 0.49 s, 0.39 s | half | a quarter |
| memory for these | 137 MB | gdb's | half |
| a false condition, inside the program | 430 µs | 1 µs | 50 ns |
| a false condition, where only a trap is possible | 430 µs | a fifth | 40 µs |
| a hardware watchpoint with a false condition | 590 µs | a fifth | 50 µs |
| `stepi` | 320 µs | a fifth | 30 µs |
| recording a program that computes (`xz`, SQLite's tests) | not possible | twice the time without | 1.2 times |
| recording one that makes many system calls | not possible | 20 times | 5 times |

If a limit can't be kept, `docs/PERFORMANCE.md` says by how much and why, and the owner decides. It isn't made softer on the way.

## 8. Proofs and planted faults

**Proofs.** `AT-02`: NIKOS finds nothing in the arithmetic of the contracts that could overflow, shift too far, divide by zero or reach outside an array. `AT-09`: Z3 decides the contracts there for every input: every register is one that there is, and its place is inside its area; a number of variable length never takes more bytes than there are; a line table's step stays in its range; a moved instruction's `rip` leads to the same address; a jump of 5 bytes reaches where it should or is refused. Each contract is then changed, one at a time, and the proof has to fail. What only moves bits is run over everything that it can be given (`AT-06`): a trap that's put in and taken out leaves the word as it was, and the bits for a watch are those of its place alone.

**Planted faults** (`tests/planted.py`, `AT-10`). A list of small changes to the source, each with the gate that finds it. Every package adds at least five for what it wrote. All are tried before a checkpoint, on one's own machine.

**In CI** each gate is red once when it's added: a branch with a planted fault for each, as a draft that's closed afterwards (doc 06 §5.4).

## 9. The tape (`tests/tape.py`, `AT-21`)

- 65 programs, 37 of the system's and 28 about one thing each that comes from outside, such as signals, pipes, `mmap`, `epoll`, timers, random numbers and the time. Each is recorded and played 5 times, with the same system calls and registers at each stop, and the same bytes in all memory at 20 places. What it writes, it writes once. Programs with threads come with the recorder for them.
- From stop to stop back to the beginning: the same registers, and the same memory at the 20 places.
- At 200 random positions of each: `reverse-stepi`, then `stepi`, gives the same registers. From 5 places, 90 single instructions forward and back again give the same registers at each.
- The questions of doc 04 §4 are compared with a log that the program keeps itself (`tests/logged.py`): every change of six variables and every call of a function, in programs that do something else for each of 30 numbers, with changes by hand, from the end, from the past and from a file.
- What can't be recorded is refused by name, and the program goes on without a tape and does what it does.
- Steps back by lines and functions stop where gdb's do (`tests/questions/back.txt`, `tape.txt`), but for the differences of doc 02 §9.

## 10. The ladder (`AT-24`)

| Rung | Target | Passes when |
| :---: | :--- | :--- |
| **1** | Itself | `npkdebug` debugs `npkdebug` debugging `calls`: breakpoints in Nitpick code by name, the stack, a trap that's planted, and the inner one says the same as without |
| **2** | The suite | the cases' programs compiled by npkcee, assembled by npkasm and linked by npkld: the same talks as with GCC's, but for what the compiler decides |
| **3** | Real C programs | zlib, Lua, SQLite, xxHash and LZ4, at the commits that `npkmake` pins, at `-O0` and `-O2`: 1,000 places each with backtrace, arguments and locals, the same as gdb's |
| **4** | Large ones | Python 3 and LLVM's `opt`, built with debug information: the same questions, and the limits of §7 |
| **5** | A kernel | Linux in QEMU over `target remote`: breakpoints from `start_kernel` on, the stack, `current`'s fields |
| **6** | Back in time | Lua's and SQLite's own tests recorded and played with the same result; a fault that was planted in SQLite is found from its crash with `explain` and `last-write` alone |
