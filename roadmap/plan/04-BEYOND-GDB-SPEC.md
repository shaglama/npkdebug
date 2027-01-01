# 04 — What gdb Can't Do, or Not Well

## 1. What's here and why

| | gdb 17.1 | `npkdebug` |
| :--- | :--- | :--- |
| a condition that's false | 430 µs each time | about 20 ns, where the place allows it (§2) |
| going back | records each instruction, thousands of times slower, and stops at a `printf` | records what comes from outside, and lets the processor work (§3) |
| "who wrote this value?" | go back, with a watchpoint, step by step | one command (§4) |
| "why did it crash?" | a person looks at it | `explain`, for people and for programs (§5) |
| Nitpick | names only, and garbled | names, traps, errors and their ways, `failsafe` (§6) |
| how a type is shown | Python | a few lines of text (§7) |
| many or large watched things | a step for each instruction | pages that can't be written to (§2) |

All of it can be turned off, and none of it changes an answer that gdb gives too.

## 2. Made code

`npkdebug` can put a page of its own into the program: `mmap`, called by the stopped program itself, within 2 GiB of the code. What's in it was made by `npkdebug`, is never run by `npkdebug`, and is taken out before the program is let go.

**A condition in the program.** At a breakpoint with a condition, a jump of 5 bytes leads to code that keeps the flags and the registers it uses, works the condition out, and runs `int3` if it's true. Then it runs the instructions that the jump covers, and jumps back. This is used if all of these hold, and an ordinary trap otherwise:

- The condition has only numbers, comparisons, arithmetic, fields, pointers and registers, and places that are known without a call.
- The covered instructions can be moved: places behind `rip` and short jumps are rewritten, and calls push the address they'd have pushed.
- No jump leads into the middle of the 5 bytes. The decoder looks at the whole function, and a function with a jump through a table counts only if one instruction has 5 bytes or more by itself.
- No thread stands in the 5 bytes when they're written.

A fault inside made code, for instance through a null pointer in the condition, arrives as a signal at an address of ours. It's reported as a condition that can't be worked out, as without made code. How often a place was passed is counted there too, for `ignore` and `info breakpoints`. `set breakpoint condition-evaluation host` turns it off, `target` insists, `auto` is the default.

**Printing without stopping.** `dprintf` and `trace` with `collect` write what they see to a ring in shared memory, with a number that grows. `npkdebug` reads the ring while the program runs, or when it stops. If it's full, the oldest is lost and counted, and the answer says so.

**Wide watching.** Watched memory that doesn't fit into four debug registers is made read-only, page by page, by a system call that the program makes. An instruction that writes there faults, is run once with the page open while the other threads stand, and the value is compared. System calls that write there fail with `EFAULT`: such a call is seen at its start, the page is opened for it, and closed at its end.

## 3. The tape

`record` makes a tape from here on: `set record full` and its settings are taken and do nothing, for the commands are the same as gdb's. `record save FILE` keeps it, and `npkdebug --tape FILE` opens it later, or on another machine with a processor that has the same instructions.

**What's on it.** A program with the same memory, the same registers and the same input does the same. So the tape has the start and everything that comes from outside:

| Source | How it's caught |
| :--- | :--- |
| system calls | what they return, and the memory that they wrote. Which memory that is comes from a table with a row for each call |
| signals | which, and where exactly (below) |
| `rdtsc`, `cpuid` | trapped by the kernel (research, "Recording"), their answers recorded |
| `rdrand`, `rdseed` | `cpuid` says that they aren't there |
| time without a system call (`vdso`) | the program isn't told of the `vdso`, so its C library makes system calls |
| other threads | only one runs at a time, and the tape says when another one's turn comes |
| files that are mapped | a copy, once for each content |
| memory shared with other processes, `io_uring` | refused by name (`NPKDEBUG-TAPE-002`); `io_uring_setup` answers that there's no such call, and programs do without |

**A position** is a pair: the number of the last event, and what has run since then. gdb counts instructions, rr counts branches with the processor's counter. That counter isn't there in most virtual machines, this one and GitHub's among them. So `npkdebug` keeps to positions that need none: a thread's turn ends, and a signal reaches it, **only at an event**, or at a trap that made code counts. If a program computes for long without any system call and a signal waits, a trap is set at a backward jump of the loop it's in, and the count of passes is written down. Where the counter is there, it may make this quicker, never different.

**Playing.** The program starts again from the first memory. System calls aren't made: their results are put in. Every half second of playing time the program makes a copy of itself (`fork`, by a call that's put in), stopped at once. Copies share memory, and old ones are thinned out so that there are at most 32, dense near the end.

**Going back** is going forward from an earlier copy. `reverse-continue` plays from the copy before with all breakpoints and watchpoints, notes each hit without telling, and at the present position knows the last one. Then it plays to that one. If there was none, it does so from the copy before that. `reverse-step`, `-next`, `-finish` and `-stepi` do the same with other stops (`case:back_by_lines_and_functions`, `case:back_to_where_a_value_was_written`). At the end `continue` goes on with the live program, which is still there (`case:the_beginning_and_the_end`).

**Changing the past.** A program that's played can be changed or made to call a function in a copy of it, which is thrown away. What comes after isn't true any more, and the answer says so.

**If playing goes another way**, a system call comes that isn't the next one on the tape. That's `NPKDEBUG-TAPE-003`, with both, and it's a fault of `npkdebug`.

**Copies without a tape**: `checkpoint` and `restart`, as in gdb, use the same `fork`, and don't touch the positions in files.

## 4. Questions to the tape

| Command | Answer |
| :--- | :--- |
| `when` | the present position, as `EVENT.COUNT`, which `goto` takes |
| `last-write EXPR` | goes to the instruction that wrote this value last |
| `values EXPR` | every value it has had, each with its position and line |
| `first COND`, `last COND` | goes to the first or last breakpoint hit or line where this holds |
| `calls FUNCTION` | every call with its arguments and what it returned |

They work on any tape, also with `-batch`. Memory is looked for by playing with a watchpoint. Its cost is that of playing, not of stepping.

## 5. Explaining a fault

`explain` says in a few sentences why the program stands where it does, from the instruction, the values that made its address, and the source:

```
(npkdebug) explain
SIGSEGV: follow (signals.c:8) reads 4 bytes at address 0x0.
  The address is i->next, which is a null pointer; `size` is at offset 0 of struct item.
  i is 0x7fffffffe2a0, an argument from main (signals.c:20).
```

What it knows: null pointers and members behind them, addresses that no memory can have, memory that isn't mapped or is read-only and what's nearest, the end of the stack and the recursion that got there, jumps to where no code is, division by zero, `abort` with the message of `assert`, `malloc` or the stack protector, `_FORTIFY_SOURCE`, an uncaught exception with its `what()`, sanitizers, and every trap of Nitpick. With a tape it adds where the wrong value was written. If it doesn't know, it says what it sees, and doesn't guess.

`info deadlocks` shows threads that wait for each other: for each that stands in `futex` below `pthread_mutex_lock`, the mutex and its owner, and a circle if there is one.

`npkdebug --report=json PROGRAM ARGS…` runs a program or opens a core file, and writes one JSON object: how it ended, the signal, the explanation, the threads with frames, arguments and locals, the source lines around, and the libraries. It's for CI and for agents. The schema comes with it (`docs/report.schema.json`).

## 6. Nitpick

`npkc` writes no debug information yet (research, "What a Nitpick program tells a debugger"). A program is known as Nitpick's by its symbol `npk_trap`. Then:

- **Names** are shown whole and taken whole or shorter: `npk.traps.third`, `traps.third` or `third` (`case:nitpick_names_are_whole`, `case:names_of_nitpick_have_points`).
- **`catch trap [ERROR]`** stops before `failsafe` runs, and chooses the frame where it failed: `Catchpoint 1 (trap OutOfBounds), … in npk.traps.third () near traps.npk:4` (`case:a_trap_of_nitpick_is_named_where_it_failed`). `catch failsafe [ERROR]` stops where that begins. The names of the prelude's and the library's errors are in `src/lang/npk_errors.npk`, made from the pinned compiler. A program's own errors have a number that the compiler works out from `module.NAME`, so their names are found in the source files.
- **`info error-chain`** reads the thread's block and lists the places that the last error came through, up to eight and how many more there were, with file and line if the program has the tables. After `finish`, a function that has handed on an error says which one.
- **Lines**: built with `-O0`, a program has a number for each place where an error may begin or come through, with a table of their files and lines. Each `npk_chain_push(N)` and `npk_chain_reset(N)` in the code is such a place. From these `npk.npk` makes rows like those of a line table: the code between two places gets the line of the one at its end, and a function that can't fail gets the line of its declaration. All commands that go by lines work with them, `break FILE:LINE`, `next`, `list` and `bt` among them, and wherever such a line is shown it says `near`, never as if it were certain. The names of the files count from the folder of the program's source, which is looked for from the program upwards, and `directory` names others.
- **When the compiler writes DWARF**, all of doc 01 and 02 works for it, with Nitpick's own way of writing values and types, and its expressions. The parser and printer for that wait until it does: how it will describe a `Result` or a `List` nobody knows yet, and what can't be tried isn't built.

The rest of the suite's programs, npkcee's and npkasm's, have DWARF, and `WP-35` holds `npkdebug` to them.

## 7. Views

How a type is shown can be said in a file, without a program (`case:a_view_of_ones_own`):

```
view std::vector<T, *>
  let n = _M_impl._M_finish - _M_impl._M_start
  label "std::vector of length {n}, capacity {_M_impl._M_end_of_storage - _M_impl._M_start}"
  array n: _M_impl._M_start[i]
  method size = (size_t) n
```

[docs/VIEWS.md](../../docs/VIEWS.md) describes the language. A view has a pattern for the type's name, whose big letters stand for the template's arguments, and statements: `let` and `type` for names, `label` for what stands in front, `value` for another value in its place, `text` for a string, `child`, `array`, `list` and `map` for parts, also for those that hang on each other, `method` for what a function of the class would give, and `if` in front of each. Expressions are those of doc 02 §3, without assignments and calls. A chain that comes back to itself ends there, and a length that can't be right is said to be so (`case:a_damaged_container_ends`).

Built in are views for the C++ libraries of GCC and LLVM (`case:containers_are_shown_by_what_they_hold`, `case:containers_of_llvms_library`): strings, containers and their iterators, smart pointers, `optional`, `variant`, `any`, `tuple`, times, paths, errors and orders. They say what gdb says with the Python of GCC's library, word for word. Those for Rust (`case:containers_of_rust`) say what Rust's scripts for gdb say, and have some types more, such as locks and what they hold.

As long as the view of `std::string` is on, names of types are shortened as gdb does, `std::vector<int>`, and types are found by these short names too (`case:types_of_the_library_may_be_named_as_they_are_shown`). `print/r` and `print -raw-values` show the bare structure, `info pretty-printer` lists the views, `disable pretty-printer` switches them off, and `source FILE.view` adds more. The settings of `print` count for them as in gdb.

Nitpick's `List` and `string` wait for the compiler's debug information (§6).

`explore` asks gdb's questions and goes into a value or a type by its parts (`case:a_value_is_explored`).

## 8. Interfaces for programs

- **MI** (`-i=mi`, versions 2 to 4): all commands of gdb's manual but those for Python, tracepoints on remotes, and Ada, with the same result records and the same asynchronous ones.
- **DAP** (`-i=dap`): what gdb 17.1 offers, and besides `dataBreakpoints`, `restart`, `gotoTargets` and `exceptionInfo`. `stepBack` and `reverseContinue` come with the tape, and `exceptionInfo` gets its details from `explain`. [docs/EDITORS.md](../../docs/EDITORS.md) says how an editor begins it.
- **Full screen** (`-tui`, Ctrl-X A): windows for source, instructions, registers and commands, with gdb's layouts and keys, and one for the stack and one for threads.

Rows and events come from `PORT-13` for all of them. So an answer in one is the same in the others.
