# Testing npkdebug

The tests are ahead of npkdebug. They say what it has to do, and there's proof that they're right about gdb, the debugger that it's measured by. What they'll grow into is in [doc 05 of the plan](../roadmap/plan/05-VERIFICATION-ORACLES-AND-TARGET-LADDER.md).

- [Running the tests](#running-the-tests)
- [What the tests need](#what-the-tests-need)
- [The gates](#the-gates)
- [The cases](#the-cases)
- [Writing a case](#writing-a-case)
- [The long talks](#the-long-talks)
- [On GitHub](#on-github)
- [When something fails](#when-something-fails)

## Running the tests

```bash
scripts/verify_all.sh --quick     # before each push
scripts/verify_all.sh             # everything
```

The first run gets the Nitpick compiler into `.nitpick/` and builds it, which takes two minutes. Then the *gates* run side by side, and a table says which of them passed. What a gate printed is in `build/verify/GATE.log`.

| Command | What it does |
| :--- | :--- |
| `scripts/verify_all.sh plan seed` | runs only these gates |
| `scripts/verify_all.sh --skip nikos` | runs all others |
| `scripts/verify_all.sh --list` | names the gates |
| `tests/cases/run.py --tool gdb watch` | has the talks with "watch" in their name or file, with gdb |
| `tests/cases/run.py watch` | the same with npkdebug, `build/npkdebug` |
| `tests/cases/run.py --list` | names all cases, where they stand, and where gdb differs |

## What the tests need

Linux on x86-64 with the tools of [`tests/tools.toml`](../tests/tools.toml). Ubuntu 26.04 and what's built on it have all but NIKOS in these versions; others won't do, because the answers are those of these versions.

| What | Needed for | Where it's looked for |
| :--- | :--- | :--- |
| LLVM 20.1.8: `llc`, `opt`, `ld.lld`, `llvm-as`, `clang`, `llvm-dwarfdump`, `llvm-objdump` | the compiler, some of the programs, `contracts`, `insns` | `LLVM_BIN`, else `/usr/lib/llvm-20/bin` |
| gdb 17.1 | `cases-gdb`, `cases-dirty`, `self-test`, `plan`, `contracts`, `commands`, `terminal`, `symbols`, `insns` | `PATH` |
| GCC 15.2 with C++ (`g++`), binutils and `xz` | the programs that are debugged | `PATH` |
| Rust 1.93.1 | the programs in Rust that are debugged | `.tools/`, where `scripts/rustc.sh` puts Ubuntu's packages the first time |
| libc++ 20.1.8 | the same containers with the C++ library of LLVM | `.tools/`, where `scripts/clangxx.sh` puts them |
| `dwz` 0.16 and the `dwp` of binutils 2.44 | programs whose debug information is shared or packed | `.tools/`, where `scripts/packers.sh` puts Ubuntu's packages the first time |
| [npkcee](https://github.com/shaglama/npkcee), [npkasm](https://github.com/shaglama/npkasm), [npkld](https://github.com/shaglama/npkld) | the gate `suite` | `.tools/suite/`, where `scripts/suite.sh` builds them the first time |
| Python 3.12 or later | all | `PATH` |
| Z3 4.16.0 | `proofs` | `Z3_BIN`, else `.tools/`, where `scripts/z3.sh` puts it the first time |
| NIKOS 2.5.2 | `nikos` | `NIKOS_BIN`, else `~/.local/nikos/bin` |

A process has to be allowed to trace its own children. That's so everywhere but in some containers, which need `--cap-add=SYS_PTRACE`.

`NITPICK_REPO=../nitpick` takes the compiler from a clone beside this repository instead of the net.

## The gates

The numbers are those of [the plan](../roadmap/plan/06-MASTER-PARALLEL-EXECUTION-PLAN.md#4-gates).

| Gate | | What it checks |
| :--- | :--- | :--- |
| `seed` | AT-01 | The pinned compiler, LLVM and runtime make a program that works, at `-O0` and at `-O2`. |
| `nikos` | AT-02 | The arithmetic of a debugger can't overflow, divide by zero, shift too far or reach outside an array. |
| `cases-gdb` | AT-03 | Each case holds for gdb, or says why it doesn't, and then it mustn't. |
| `cases-dirty` | AT-03 | The same with junk on the stack: no answer shows a variable that has no value yet. |
| `self-test` | AT-03 | The cases notice 15 debuggers that do something wrong. |
| `cases`, `cases-O0` | AT-08 | npkdebug, built at `-O2` and at `-O0`, passes the cases that it has to by now, and fails those of `tests/cases/pending.txt`. |
| `commands` | AT-08 | npkdebug answers in gdb's words, errors too, over 150,000 times: to each beginning of a command's name, to each setting with each of its values, and in [long talks](#the-long-talks) about values, types, the stack, breakpoints and steps. 151 questions are asked while a program goes on in the background, and expressions with 50,000 parts are worked out. The talks are had twice, in a batch and typed on a screen of 80 columns, where more is said, long lines break and each part has its colour. Headers of the system are shown in colours, and 13 kinds of terminal are asked for colours that they may not have. It starts both with 52 combinations of options, and compares what they say and the number that they end with. It answers each question with no. It also calls 540 functions with random parameters, and runs a program with threads 80 times. What it shows of containers has to be the same with the C++ library of LLVM as with GCC's. Talks that go back in time are had again with the recording from a file. |
| `terminal` | AT-08 | Whoever types the same keys to npkdebug and to gdb, sees the same screen: editing, old lines, search, completion, long lines, the size of the screen, and with a program that reads from the same terminal, changes how it's set, or is stopped with Ctrl-C. |
| `mi` | AT-17 | An editor that speaks MI gets the records that gdb would give it: 21 talks in `tests/mi/` ask for breakpoints, steps, the way back, threads, what goes on in the background, the stack, variables, memory, instructions, symbols and files. `tests/mi.py --show NAME` has gdb's side of one. |
| `dap` | AT-18 | An editor that speaks the Debug Adapter Protocol gets the answers and events that gdb would give it, in 40 talks (`tests/dap/`). What gdb can't do, or does wrong, has its answer in `tests/dap/answers.txt`. Each message fits the protocol's own schema, and after 50 messages that no editor should send npkdebug still answers. |
| `dwarf` | AT-11 | What npkdebug knows of a program is what others read in it. For each program of the tests, `llvm-dwarfdump` says where functions begin, which line an address has, and where members and variables are. For 200 files with types made at random, by GCC and Clang in DWARF 2 to 5, sizes and places are those that the compiler has put into the program itself, and types and values look as in gdb in every format. 300,000 numbers with random bits are printed as the C library does it. |
| `malformed` | AT-12 | 5,000 damaged files, or 700 with `--quick`: programs, split and shared debug information, rules for the stack, core files, recordings, scripts, views, expressions without sense, and what an editor says. Each ends with an answer or an error within 5 seconds and 512 MiB, and nothing is left behind. `tests/malformed.py --keep N` writes down number N. |
| `unwind` | AT-14 | 27 programs are stepped through instruction by instruction, in C, C++, Rust and assembly and into the C library, up to 3,000 steps each. At each one npkdebug has to know where the caller goes on, with which stack pointer, and what it kept in rbx, rbp and r12 to r15. A shadow stack, kept from calls and returns, knows that too. Four of the programs say nothing of their stack. |
| `insns` | AT-13 | Each instruction has the length and the text that gdb gives it, in both ways of writing: over 13,000 forms, random bytes, and the code of the C library, gdb and Clang, where `llvm-objdump` finds the same ones. |
| `talks` | AT-15 | A program made at random, and up to 40 commands made to fit it, get the same answers from both debuggers: 10,000 such talks, 1,000 on GitHub, or 300 with `--quick`. `tests/diff_gdb.py --show N` has talk `N`, and shows the shortest part of it that differs. |
| `suite` | AT-15 | The C programs of the tests, compiled by npkcee and linked by npkld, and one that npkasm assembled, are debugged as well as GCC's: the same long talks have gdb's answers. |
| `stress` | AT-16 | Many things at once: 200 threads pass a breakpoint, a thousand signals a second come while the program is stepped, then so many that there's always one waiting, a hundred children come and go, npkdebug attaches 500 times to a program that adds up, and is killed or asked to end at random moments. The programs count themselves whether all went right. |
| `tape` | AT-21 | A recording plays as it was made. 65 programs: 37 of the system, and 28 about one thing each that comes from outside: the time, chance, signals, timers, sockets, children, memory. Each is recorded to its end, played five times and gone through backwards from stop to stop, with the same registers everywhere and the same memory at 20 stops. Single instructions are gone back and forth at random places, and many times in a row where npkdebug and the program have one processor between them. Then the recording goes into a file, and another npkdebug, with no program, comes by the same places in both directions. What can't be recorded is named, and the program goes on. |
| `logged` | AT-21 | What npkdebug answers about a recording is so. A program changes its variables in all sorts of ways and notes each change and each call itself: the line, and the value before and after. It's recorded, sometimes with values changed by hand in between, and then asked `values`, `last-write`, `first`, `last`, `calls`, `when` and `goto`, from the end, from the past and from a file: thousands of questions, each answer held against the notes. |
| `explain` | AT-23 | `explain` names the cause for 136 programs that fail in known ways (`tests/explain/`): while they stand there, from a core file, and in a report. Some are recorded first, and some have a sanitizer in them. 24 were written by somebody who had never seen `explain`, and who said what is wrong in each. Each report fits [its schema](report.schema.json). |
| `made` | AT-20 | What the program runs for npkdebug does what it would have done without. 12,700 forms of instructions do the same in made code as in place, for 100 random states of the registers and the memory each, signals and their addresses included. 5,000 random conditions in code of GCC and Clang stop at the same passes, with the same errors, whether the program works them out or npkdebug does, and gdb says the same of every tenth program. No pass is lost or counted twice with 16 threads, signals all the time and children, a program that was let go has nothing of ours left in it, and a condition that's false takes less than a microsecond. |
| `symbols` | AT-08 | npkdebug names 10,000 addresses in 23 programs as gdb does, also where the names are in another file or packed. |
| `plan` | AT-04 | The plan, the list of commands, the cases, the scripts and all documents agree with each other. |
| `tracer` | AT-05 | A small program in Nitpick traces others, and lets one go that lives on. |
| `contracts` | AT-06 | The numbers of registers, DWARF, ELF and Linux are those of gdb, LLVM, binutils, the C headers and the processor. |
| `proofs` | AT-09 | Z3 finds no numbers for which a contract doesn't hold, and finds some for each contract that's changed. |
| `planted` | AT-10 | Small faults that are put into the source are found by the gates that are named for them. Here a few of them; `tests/planted.py` tries all, and `plan` looks whether each still fits the source. |
| `units` | AT-07 | The parts of the program that can be called alone give the answers that are known, at `-O0` and at `-O2`. |

## The cases

A case is a small talk with a debugger, with every answer known: 398 cases in `tests/cases/*.talk`, about the programs in `tests/programs`. They're the first thing that npkdebug will have to pass, and the record of what gdb says. The plan says `case:finish_shows_what_a_function_returns` where it relies on one.

Where gdb does something else than the case says, the case has a line `differs`, with a letter and a reason. It then **has to** fail with gdb, unless the reason begins with `at times:`, for what gdb gets wrong by chance only. So a reason can't stay when it no longer holds, and npkdebug can't be given an expectation that nobody else shares without a word about it.

While npkdebug grows, `tests/cases/pending.txt` lists the cases that it can't pass yet. They **have to** fail: one that passes comes off the list. An answer such as "npkdebug doesn't have 'x' yet" is never the error that a case asks for.

## Writing a case

```
== a_condition_on_a_watchpoint
program: watched
>> break local
>> run
> watch kept if kept > 4
Hardware watchpoint 2: kept
> continue
Hardware watchpoint 2: kept

Old value = 4
New value = 6
local (n=3) at watched.c:11
11	    return kept;
```

A case asks one question; its name says what's right.

| Line | Meaning |
| :--- | :--- |
| `== name` | a case begins |
| `program: calls one two` | the program and its arguments. The names are in `PROGRAMS` in [`harness.py`](../tests/cases/harness.py) |
| `beside: stays` | a program that runs already. `{pid}` in a command is its number. It has to go on afterwards with no trace of a debugger, unless `ends` stands behind its name |
| `differs: C why` | gdb does otherwise, for one of the reasons in [doc 00 §2](../roadmap/plan/00-ARCHITECTURE-AND-NITPICK-STRESS-MATRIX.md#2-the-rule-for-differences) |
| `>> command` | a command whose answer doesn't matter |
| `> command` | a command, and below it all that it has to say on standard output |
| `! words` | it has to report an error here. The words are gdb's, and only explain. In a case with `differs` they're npkdebug's own, and have to be right |
| `> source {script}`, then lines with <code>&#124;</code> in front | a file with these commands |

In an answer, `{addr}` is an address, `{far}` a whole one in a library or on the stack, `{n}` a number, `{*}` anything up to the next word or the end of the line, `{dir}` the folder of the sources, `{built}` the folder of the programs, and a line `{...}` any number of lines. Empty lines around an answer don't count. In a line with a process's number several blanks are as good as any other number of them, for the number decides how wide a column is.

**The easy way**: write only the commands, let gdb fill in the answers, and **read each one** before it goes in:

```bash
tests/cases/run.py --record new.talk > tests/cases/words.talk
```

What has to be out of an answer: numbers of processes, addresses, which of two threads comes first, a variable that the program hasn't given a value yet (`tests/cases/run.py --tool gdb --dirty` finds those), and everything from the insides of the C library, for that's another one on another machine. A difference from gdb also needs a row in doc 02 §9, and the gate `plan` asks for it.

**Every repair comes with a case that fails without it.** That's how npkdebug's regression tests grow.

## The long talks

[`tests/talks.py`](../tests/talks.py) has talks for a machine to read: each goes through a program line by line or instruction by instruction and asks everything after each step. gdb and npkdebug hear the same, and each word is compared. So nothing has to be written down, and whoever adds a program to `TALKS` tests all of it at once, compiled by GCC and Clang, slow and fast.

```bash
tests/commands.py talks                    # all of them, the first twelve differences
tests/commands.py --all talks calls        # these two parts, with every difference
```

A talk that needs no loop is a file in [`tests/questions`](../tests/questions): a command on each line, and a line of dashes where the next part begins without breakpoints and without a program. What stands behind `<<<` are the answers to what the command asks, with a `|` between them: `explore pair <<< 0||`.

Scripts are tested with files: [`tests/scripts`](../tests/scripts) has one for each part of the language, in pieces with a line of dashes between them. Both debuggers read piece after piece in one run, so an error ends only the piece that it's in.

`ALLOWED` lists the few answers that differ on purpose, each with its reason, `ALLOWED_IN` those of one talk only, and `even()` takes gdb's own mistakes out. What a new talk finds is repaired, or gets a reason there.

## On GitHub

Every pull request goes through the gates on one of GitHub's machines, and so does what gets into `main`. [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs `scripts/verify_all.sh` as you do here, on Ubuntu 26.04. [`setup-tools.sh`](../.github/ci/setup-tools.sh) gets the tools, and stops if one doesn't have the version or the checksum that's in `tests/tools.toml` or [`pins.env`](../.github/ci/pins.env).

Several machines work side by side: one compares the long talks with gdb and has programs work out conditions, one asks others about debug information and damaged files, one goes through all other gates, and four share the faults of `planted`, each of which needs a build of its own. `PLANTED_PART=2/4 scripts/verify_all.sh planted` tries the share of the second one.

`nikos` is left out there, because GitHub's machines don't have NIKOS. Run it here before you merge a change to the arithmetic, and at every checkpoint.

## When something fails

- The table names the gate, and the end of what it printed stands below. A case shows what it should say and what it says.
- `tests/cases/run.py --tool PROGRAM` tries any other debugger that takes gdb's options.
- `JOBS=4 tests/cases/run.py …` has fewer talks at a time, if a machine is short of memory.
- If a case fails with gdb on another machine only, look at the versions of gdb and GCC first, then for something in the answer that the machine decides. The same version of GCC can be built for another processor and make other code, so the commands in `PROGRAMS` say `-march=x86-64`.
- GitHub's machines have a C library and a dynamic linker for newer processors, and gdb can't record some of their instructions. The talks about recordings have all functions bound at the start (`LD_BIND_NOW`). If gdb still gives up in one, the rest of that talk doesn't count, and `commands` and `suite` name it.
