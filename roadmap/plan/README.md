# `npkdebug` — Clean-Room Debugger Written in Nitpick (`Master Blueprint`)

**`npkdebug`** runs a program under control: it stops where it's told, shows what's there in the terms of the source, changes it, and goes on, or back. It's one static program without libc, written **100% in `--extra-picky=no-wildx` Nitpick (`.npk`)**, for programs on Linux and x86-64. It's the sixth tool of the C suite beside [npkcee](https://github.com/shaglama/npkcee), [npkasm](https://github.com/shaglama/npkasm), [npkld](https://github.com/shaglama/npkld), [npkmake](https://github.com/shaglama/npkmake) and [npkar](https://github.com/shaglama/npkar).

1. **Who knows gdb knows npkdebug**: the same commands, short names, expressions and formats, and the same answers, letter for letter. So scripts, editors and habits go on working. A difference stays only for one of the reasons in doc 00 §2, and each has a case that shows it.
2. **As complete as it makes sense**: of the 1,622 commands and settings of gdb 17.1, 1,096 have a package that brings them. The others are named with the reason (doc 02 §11).
3. **Quicker where it hurts.** A breakpoint with a condition that's false costs gdb 430 µs each time. Tried inside the program, it's 20 ns.
4. **It goes where gdb doesn't**: back in time through any program, to the place that wrote a wrong value; from a crash to its cause; into Nitpick programs, with their traps and errors by name.

## 1. Blueprint Manifest & Reading Order

| File | Scope & Engineering Purpose |
| :--- | :--- |
| [`00-ARCHITECTURE-AND-NITPICK-STRESS-MATRIX.md`](./00-ARCHITECTURE-AND-NITPICK-STRESS-MATRIX.md) | What the program is for, the rule for differences, its parts, the **14 ports**, memory and threads, exit codes, what this asks of Nitpick, known traps. |
| [`01-PROGRAMS-AND-DEBUG-INFORMATION-SPEC.md`](./01-PROGRAMS-AND-DEBUG-INFORMATION-SPEC.md) | What's read from files: ELF, DWARF, the index, names, types, where values are, macros, instructions, unwinding. |
| [`02-COMMANDS-AND-ANSWERS-SPEC.md`](./02-COMMANDS-AND-ANSWERS-SPEC.md) | What's said: command line, commands and scripts, expressions, how values look, stack, breakpoints, messages, **the list of differences**, the ledger. |
| [`03-RUNNING-PROGRAMS-SPEC.md`](./03-RUNNING-PROGRAMS-SPEC.md) | What's done to a program: start, stops, traps, steps, watching, signals, threads, processes, libraries, core files, remote. |
| [`04-BEYOND-GDB-SPEC.md`](./04-BEYOND-GDB-SPEC.md) | Made code, the tape and going back, questions to the tape, explaining a fault, Nitpick, views, the interfaces for programs. |
| [`05-VERIFICATION-ORACLES-AND-TARGET-LADDER.md`](./05-VERIFICATION-ORACLES-AND-TARGET-LADDER.md) | The cases, random talks, damaged input, second opinions, proofs, planted faults, speed, and the **6-rung ladder**. |
| [`06-MASTER-PARALLEL-EXECUTION-PLAN.md`](./06-MASTER-PARALLEL-EXECUTION-PLAN.md) | Stages, **58 work packages**, 24 gates, **11 checkpoints** to merge at, and the routine for each package. **Whoever builds starts here.** |
| [`07-WORK-PACKAGE-CARDS.md`](./07-WORK-PACKAGE-CARDS.md) | One card for each package: what to read, the steps, and when it's done. |
| [`commands.tsv`](./commands.tsv) | The ledger: every command and setting of gdb, and the package that brings it or the reason why it's left out. |

## 2. Status

**The plan is ready, and the program has begun with its contracts.** Nothing can be debugged yet. Doc 06 §2 has the state of each checkpoint.

What these documents say of gdb was tried, not remembered. `tests/cases` has it as 193 small talks, and CI has them with gdb on every change. A text such as `case:finish_shows_what_a_function_returns` names the talk that shows what's said there. What no small talk can show, such as times, is in [research/](../../research/2026-12-30-gdb-and-the-machine.md). What nobody has tried yet is listed in doc 06 §7.

## 3. Clean room

`npkdebug` is written from public descriptions, and from what gdb does when it's run. Nobody who works on it reads the source of gdb, binutils, LLDB, rr or another debugger, and no agent that does so may write for it. Texts of gdb's manual and of its `help` aren't copied: `help` has words of its own. Code of the sister projects may be taken: they have the same author and licence. A file that comes from one says from which commit.

The descriptions: the DWARF standards 2 to 5, the System V ABI for x86-64 and the gABI, Intel's and AMD's manuals, the Linux manual pages (`ptrace(2)`, `proc(5)`, `signal(7)`, `core(5)`, `vdso(7)`, `rtld-audit(7)`), glibc's `<link.h>`, gdb's manual for the commands, for its machine interface and for its remote protocol, the Debug Adapter Protocol, the Itanium C++ ABI, and for the tape the paper *Engineering Record and Replay for Deployability* (USENIX ATC 2017).
