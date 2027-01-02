# npkdebug

[![CI](https://github.com/shaglama/npkdebug/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shaglama/npkdebug/actions/workflows/ci.yml)

A debugger for Linux programs on x86-64, written in [Nitpick](https://github.com/alternative-intelligence-cp/nitpick). It has the commands of gdb, and goes further.

> **It's under construction, and useful for C, C++, Rust and Nitpick by now.** npkdebug runs programs with threads, libraries and children, or attaches to one that runs already, and reads and writes core files. It stops programs at breakpoints with conditions, where a value changes, and at signals and system calls, goes on line by line, and shows the stack, variables, types and expressions as gdb does, also in fast code by GCC, Clang and rustc. It disassembles, in both ways of writing. It calls functions of the program, and it has gdb's settings, scripts with loops, hooks and commands of your own, and a line editor with completion. Of C++ it knows classes with all their bases, templates, overloaded functions and operators, exceptions and what an object really is, and of Rust enums with data, slices, traits, closures and its own expressions. Nitpick's compiler writes no debug information yet, but npkdebug finds lines for its programs all the same, stops at traps, names errors and shows the way that they came. A `std::map` or a `HashMap` is shown as what it holds, with the C++ libraries of GCC and LLVM and with Rust's, and a few lines of text do the same [for types of your own](docs/VIEWS.md). [An editor can drive it](docs/EDITORS.md) over the Debug Adapter Protocol or gdb's MI. It can record a program with one thread and go backwards through it, by lines, instructions and functions, to a breakpoint or to where a value was written. `explain` says why a program has crashed: which pointer led nowhere, and where it got its value. [The plan](roadmap/plan/06-MASTER-PARALLEL-EXECUTION-PLAN.md#2-checkpoints) says how far it is.

## What it's going to be

- **At once familiar**: the commands, short names, expressions and formats of gdb 17.1, with the same answers. 1,105 of gdb's 1,622 commands and settings [have their place in the plan](roadmap/plan/commands.tsv), and the others a reason why not.
- **Quick**: gdb needs 430 µs each time it finds that a breakpoint's condition is false. Here the program works most conditions out itself, and that takes 10 ns. `info conditions` says which ones, and why not the others.
- **Able to go back**: record a program once, then step backwards through it. Or ask: `last-write count` goes to the instruction that wrote a wrong value, `values count` lists all that it has had, `calls f` every call with what it gave back, and `first if count > 9` goes to where it went wrong. gdb's recorder stops at the first `printf` here. npkdebug records programs with one thread so far, and lets the processor run each instruction itself. A recording can be kept in a file, and opened where the program isn't.
- **Helpful after a crash**: `explain` says what happened and why, in a few sentences for people, or with `--report=json` for CI and agents. It follows a wrong pointer back to the line it's from, in a live program and in a core file, and knows what an address sanitizer has found. `info deadlocks` names the threads that wait for each other.
- **At home with Nitpick**: traps and errors by name, and the way that an error came. No debugger knows that today.
- **One static file** without any library, for C, C++, Rust, assembly and Nitpick, for the terminal, for editors (MI and DAP) and over the network. It's written from public descriptions and from what gdb does, without a look at its source.

It's one of a family: the C compiler [npkcee](https://github.com/shaglama/npkcee), the assembler [npkasm](https://github.com/shaglama/npkasm), the linker [npkld](https://github.com/shaglama/npkld), the archiver [npkar](https://github.com/shaglama/npkar) and the build tool [npkmake](https://github.com/shaglama/npkmake). Together they build C programs without any other tool, and they put the Nitpick compiler to the test.

## What's here now

| | |
| :--- | :--- |
| [The plan](roadmap/plan/README.md) | what npkdebug does, and 58 packages of work with 11 checkpoints |
| [The cases](docs/TESTING.md#the-cases) | 403 cases: small talks with a debugger, with every answer known and tried with gdb. 139 of them show where npkdebug does better, or will, [each with its reason](roadmap/plan/02-COMMANDS-AND-ANSWERS-SPEC.md#9-where-npkdebug-differs-from-gdb-171) |
| [The long talks](docs/TESTING.md#the-long-talks) | over 52,000 answers of gdb about 109 programs, compared word for word, in a script and again as somebody would type them on a screen of 80 columns, with the same colours |
| [The random talks](docs/TESTING.md#the-gates) | 10,000 talks about C programs that are made at random: breakpoints, steps, watched values and expressions in code of GCC and Clang from `-O0` to `-O2`, with the same answers from both debuggers |
| [The instructions](docs/TESTING.md#the-gates) | 13,764 forms of x86-64 instructions with gdb's text in both ways of writing, and all code of the C library read the same way as gdb does, in a third of its time |
| [Second opinions](docs/TESTING.md#the-gates) | addresses, names, types and values compared with what llvm-dwarfdump and the compilers say of them, and the caller of every function at each of 47,000 single instructions |
| [Damaged files](docs/TESTING.md#the-gates) | programs, debug information, core files, scripts and messages with bytes changed, missing and doubled: none of them makes npkdebug crash, hang or eat the memory |
| [A tracer](tests/seed/tracer.npk) | 178 lines of Nitpick that start a program, stop it at a place, and let it go: the smallest debugger, and the proof that it can be done |
| [Views](docs/VIEWS.md) | how values are shown, and how to say that for types of your own |
| [Editors](docs/EDITORS.md) | how an editor uses npkdebug, over the Debug Adapter Protocol or gdb's machine interface |
| [Findings](docs/FINDINGS.md) | what npkdebug learned about Nitpick |
| [Measurements](research/2026-12-30-gdb-and-the-machine.md) | how long gdb takes, and what Linux and Nitpick offer |
| [Testing](docs/TESTING.md) | how to run all of it, and how to write a case |
| [For agents](AGENTS.md) | the rules for whoever works on this, human or not |

## Try it

```bash
LLVM_BIN=/usr/lib/llvm-20/bin scripts/build.sh src/npkdebug.npk
build/npkdebug --args PROGRAM ARGUMENTS
```

Then `break main`, `run`, `next`, `step`, `print *list@3`, `ptype struct item`, `backtrace full`, `info locals`, `disassemble /s`, `finish`, `help`, or Tab.

## Try the tests

You need Linux on x86-64 with the tools of Ubuntu 26.04: LLVM 20.1.8, gdb 17.1, GCC 15.2 with C++, Python 3 and git.

```bash
scripts/verify_all.sh --skip nikos
```

The first run also builds the pinned Nitpick compiler, which takes two minutes. [What the tests need](docs/TESTING.md#what-the-tests-need) has the details.

## License

[Apache License 2.0](LICENSE)
