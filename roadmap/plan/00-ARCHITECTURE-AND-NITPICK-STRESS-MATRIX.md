# 00 — `npkdebug` Architecture, What It Asks of Nitpick, & Known Traps

## 1. Who calls a debugger

- **People at a terminal**, who type `b main`, `r`, `n`, `p x`, `bt`. Their fingers know gdb.
- **Editors and other programs**: over gdb's machine interface (MI) or over the Debug Adapter Protocol (DAP).
- **Scripts and CI**: `gdb -batch -ex run -ex bt --args …` after a crash, core files, tests of compilers such as `../npkcee/tests/debug.py`.
- **Agents**, who need the cause of a crash in one answer that a program can read.
- **The suite itself**: npkcee's and npkasm's debug information, npkld's programs, and everything written in Nitpick, which no debugger knows today.

All but the last expect what gdb does. That decides what has to be the same: the commands, and the text of the answers.

## 2. The rule for differences

**`npkdebug` answers what gdb 17.1 answers**: the same text on standard output, an error where there is one, and the same effect on the program. That holds for odd behaviour too: `print/x 3.0` shows the bits of a `double` (`case:a_format_of_floating_point`), and `whatis sizeof(int)` is what gdb says it is. `npkdebug` differs only for one of these reasons:

| Letter | Reason |
| :---: | :--- |
| **A** | gdb's answer is wrong, or it damages the program that it debugs. |
| **B** | It doesn't end, crashes, or leaves processes behind. |
| **C** | It misses or garbles something that it could have known. |
| **D** | It can't do something at all, and `npkdebug` doing it changes nothing that gdb accepts. |
| **E** | The text is about gdb itself: its version, its licence, its Python, its settings of its own insides. |

**The words of an error are `npkdebug`'s own**, on standard error. A case says where an error has to be, and shows gdb's words only to explain.

Every difference of the letters A to D has a case whose `differs` names it, and a row in doc 02 §9. `tests/check_plan.py` compares the two, and `cases-gdb` fails when gdb doesn't differ there any more. So the list can't go stale. **To add a difference, state its letter; without one, do as gdb does.**

## 3. The parts

```
 terminal      script      editor (MI, DAP)      full screen
     ╲            │             │                  ╱            front/, cmd/
      one table of commands, one stream of events
                  │
   expressions ── values ── types                               expr/, value/
        │            │         │
   stops and steps ──┼── frames of the stack                    stops/, stack/
        │            │         │
        │      the target      what the files say               target/   image/, dwarf/, insn/, lang/
        │       ╱  │  ╲ ╲
      live   core  tape  remote                                 live/, tape/
        │                 
   made code in the program                                     made/
```

Three rules shape everything:

- **One target, five kinds.** A live program, a core file, a tape, a remote one and a file that doesn't run all answer the same questions: read memory and registers, and where they can: write, go on, stop. Nothing above asks which one it is.
- **Files are read when they're needed.** At the start, only what an index needs is read. A function's variables are read when somebody looks into it.
- **What's said goes through one door.** A command makes rows (a frame, a value, a stop), and a front end writes them: as text, as MI, as DAP. No command writes text by itself. So the three can't disagree.

The state is one `Session` of flat tables, whose rows refer to each other by typed numbers (`ImageId`, `UnitId`, `DieRef`, `TypeId`, `ValueId`, `FrameId`, `ThreadId`, `ProcId`, `StopId`). 0 stands for none.

### Exit codes

| Code | Meaning |
| :---: | :--- |
| 0 | Done. With `--return-child-result`, the program's own exit code takes the place of all these. |
| 1 | With `-batch`: the last command failed. |
| 2 | Something is wrong with the command line. |
| 3 | An invariant of `npkdebug` doesn't hold, or memory is used up (`failsafe`). The program that was debugged is let go first if it was attached to, and killed if it was started. |

## 4. Catalog of the 14 ports (`PORT-01`..`PORT-14`)

A port is what one part of the program offers to the others. It's frozen when its package is merged: changing it later takes a package that changes everything that uses it.

| Port ID | Contract Module / Interface | Owner WP | Primary Path |
| :--- | :--- | :--- | :--- |
| `PORT-01` | `SpecsV1`: handles, the registers and their numbers in every counting, constants of DWARF and ELF, arithmetic of traps, watches and numbers of variable length | `WP-01` | `src/contracts/x64_spec.npk` |
| `PORT-02` | `SessionV1`: options, the single `Session`, the catalog of `NPKDEBUG-*` codes | `WP-01` | `src/contracts/session.npk` |
| `PORT-03` | `CallsV1`: system calls with the kernel's error as a number, files as ranges of bytes, text that's written in large pieces | `WP-02` | `src/io/calls.npk` |
| `PORT-04` | `TargetV1`: read and write memory and registers, go on, wait, over all five kinds | `WP-03` | `src/target/target.npk` |
| `PORT-05` | `ImageV1`: from a file to its sections and symbols, from an address to a name and back | `WP-07` | `src/image/image.npk` |
| `PORT-06` | `DebugInfoV1`: units and entries, and the index from a name or an address to them | `WP-09` | `src/dwarf/index.npk` |
| `PORT-07` | `TypesV1` and `PlacesV1`: from an entry to a type, and from a variable, an address and a frame to where it is | `WP-12` | `src/dwarf/places.npk` |
| `PORT-08` | `ValuesV1`: a type with bytes or a place, its parts, and its text in each format | `WP-15` | `src/value/value.npk` |
| `PORT-09` | `ExpressionsV1`: from text to a tree, and from a tree and a frame to a value | `WP-17` | `src/expr/eval.npk` |
| `PORT-10` | `InstructionsV1`: from bytes to one instruction: its length, what it reads, writes and jumps to, and its text | `WP-20` | `src/insn/decode.npk` |
| `PORT-11` | `FramesV1`: the stack as a list of frames, with folded functions and handlers of signals | `WP-23` | `src/stack/frames.npk` |
| `PORT-12` | `StopsV1`: what stops the program, and what's decided when it does | `WP-24` | `src/stops/stops.npk` |
| `PORT-13` | `CommandsV1`: the table of commands and settings, and the rows and events that a front end writes | `WP-06` | `src/cmd/table.npk` |
| `PORT-14` | `TapeV1`: the events of a recording, positions in it, and going to one | `WP-47` | `src/tape/player.npk` |

## 5. Processes, threads and memory

- **Only the thread that began to trace may trace.** The kernel ties `ptrace` to it. So all of it happens on the first thread, in one loop that waits with `poll` for the terminal, for signals (`signalfd` with `SIGCHLD`), for the program's terminal and for a remote.
- **Other threads only read files.** The index is made by as many threads as `hardware_concurrency()` says, each with units of its own and an arena of its own, and joined before anything is answered (doc 01 §3). No other part has threads.
- **Memory of the program** is read with `process_vm_readv` in one call for many ranges, and with `/proc/PID/mem` where that's refused. Pages that were read stay until the program goes on.
- **Files are mapped read-only.** A mapped file that somebody cuts short kills the reader with a signal, and `failsafe` can't go on from there. So a program's file is mapped only if it's a regular one, its size is checked before each unit, and doc 05 §5 has a case that cuts it short: `npkdebug` ends then with a message and code 3, and lets the program go.
- **Nothing of the size of the debug information is kept.** An index row has 24 bytes. The target is less memory than gdb needs (doc 05 §7).

## 6. What this asks of Nitpick

`npkdebug` is a test bed for the compiler, as its sisters are. This is what it uses that they use little or not at all:

| Subject | Where | What it shows |
| :--- | :--- | :--- |
| `thread func`, with arenas that belong to one thread | `dwarf/index_threads` | the suite's first program with threads: joins, leases, what may cross a spawn |
| `ptrace`, `waitpid`, `signalfd`, `process_vm_readv` | `live/*` | `sys` with structures of the kernel, and errors that need their numbers |
| Signals and a loop of events over many sources | `live/wait`, `front/*` | nothing is lost when a stop and a key arrive together |
| Machine code that's made as bytes, and never run by us | `made/*` | exact widths, casts that cut, contracts on ranges |
| Numbers of 8 to 512 bits, `float`, `double`, 80 and 128 bits | `value/floats` | wide integers, and text of floating point that's right to the last digit |
| A machine with a stack, for DWARF's expressions | `dwarf/places` | a loop over input that nobody trusts, which has to end |
| Values that come from outside and are used as places and lengths | every reader | bounds and overflow, checked when it matters |
| Tables with thousands of rows, inverted | `insn/table` | `comptime`, or a start that's quick all the same |
| A program that debugs itself | rung 1 | names, stack and traps of Nitpick's own output |

What's learned about the compiler goes to `docs/FINDINGS.md`, as in [npkcee's](https://github.com/shaglama/npkcee/blob/main/FINDINGS.md): with a small program that shows it, and the way around it.

## 7. Known traps

| What goes wrong | How it shows in a naive debugger | What `npkdebug` does |
| :--- | :--- | :--- |
| **The child dies with its tracer** | `detach`, then `quit`, kills the program | The child takes `PDEATHSIG` back before it becomes the program (`AT-05`). |
| **`ESRCH` isn't an error like others** | A thread that's killed between two calls ends the debugger | Every `ptrace` call may find nobody there. That's a stop still to come, not a failure. |
| **After a trap the program stands one byte too far** | The next instruction begins in the middle of one | `rip` goes back by one when a trap of ours was hit, and only then: a program may have an `int3` of its own. |
| **A trap is taken out to step over it** | Another thread runs past it in this moment | The other threads wait, or the instruction is run from a copy elsewhere (doc 03 §4). |
| **Traps are visible in memory** | `x/i` shows `int3` | Memory is shown as it would be without us (`case:an_instruction_is_never_shown_with_its_trap`). |
| **A fork copies the traps** | The child dies of `SIGTRAP` | They're taken out of the child before it's let go (`case:the_child_goes_its_own_way`). |
| **A step of the processor stops in a handler** | `next` ends in a signal handler | It goes on until the handler returns (`case:step_goes_over_a_handler`). |
| **`finish` in a recursion** | It stops in a deeper call that comes by the same address | A frame is known by its stack address and not only by its code (`case:next_goes_over_a_recursion`). |
| **A function begins before its arguments are there** | `break f` shows garbage | The stop is behind the prologue: at the second line entry of the function (doc 01 §3). |
| **A folded function has no call** | `step` skips it, `finish` leaves too much | Frames of folded functions are frames (`case:step_follows_a_folded_function`). |
| **Debug registers know nothing of the kernel** | `read` changes a watched buffer, and nobody notices | Watched values are compared at the end of each system call that can write (`case:the_kernel_writes_into_watched_memory`). |
| **The shadow stack** | Newer processors keep a second copy of return addresses. After `return`, or a call into the program, the next `ret` faults | Where a program has one (`pl3_ssp`), it's changed together with the stack (doc 03 §5, §12). |
| **The red zone** | A call into the program damages 128 bytes below `rsp` | The stack for a call begins below them (doc 03 §12). |
| **An `Error` has no number** | `EPERM` and `ESRCH` look the same | `src/io/errors.npk` reads it, in this one place (research, "A tracer in Nitpick"). |
| **`\n` in a template string** stays two characters in Nitpick | Lines run together | Constants in `"…"`; the thin path compares text from the first day (`AT-08`). |
