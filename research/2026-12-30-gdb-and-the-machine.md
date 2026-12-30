# What was tried with gdb 17.1, Linux and Nitpick before the plan was written

2026-12-30, on Linux Mint 27 (Ubuntu 26.04's packages, kernel 7.0) in a virtual machine with 16 processors of a Xeon Gold 6146. gdb was run, and nobody looked at its source. What a small talk can show is a case in `tests/cases`; this page has the rest.

Other work kept the machine busy (a load of 60 to 75), so these are sizes and not benchmarks. `tests/speed.py` (WP-52) will measure both debuggers side by side in the same minute.

## How long gdb takes

| What | gdb 17.1 |
| :--- | ---: |
| start and end, without a program | 0.15 s, 38 MB |
| break on `main` in LLVM's `clang` (no debug information) | 0.17 s |
| a program of 41 MB with 1,500 files and 90,000 functions: break in one, run to `main`, backtrace | 0.58 s, 137 MB |
| `info functions` with a pattern in it | 0.49 s |
| `ptype` of one of its types | 0.39 s |
| a breakpoint whose condition is false, each time the program comes by | 430 µs |
| a hardware watchpoint whose condition is false, each change | 590 µs |
| a software watchpoint, 50 turns of a short loop | 1.0 s |
| `stepi` | 320 µs |
| `record full`, 500 turns of a loop of 10 instructions, and back | 2.5 s |

The condition was `i == 19999` on a function that's called 20,000 times: 8.6 s.

## A condition inside the program

A tracer of 40 lines put a page of machine code near the function, moved the instruction that a jump of 5 bytes covers, and let the jump lead to `cmp rdi, N; jne; int3`. For 200,000 calls the program took 6 ms, stopped once, at the right call, and took as long as without all that. That's about **20 ns** for each call, where gdb needs 430 µs.

The first try jumped onto the function's first byte. That's an `endbr64` of 4 bytes, so 5 bytes reach into the instruction behind it. Both have to be moved then (doc 04 §2).

## A tracer in Nitpick

`tests/seed/tracer.npk` counts 200,000 hits of a breakpoint in 9.0 s, 45 µs for each. That's ten system calls and two stops, without any attempt to be quick, on the busy machine.

What was learned from it:

- **`clone_exec` is the runtime's only way to start a child**, and the child has to become a program at once. So the child is the debugger itself, which prepares things and becomes the program (doc 03 §2).
- **It sets `PDEATHSIG` to `SIGKILL`**, which stays over `execve`. A program that's let go would die with the debugger. The child takes it back with `prctl(PR_SET_PDEATHSIG, 0)`.
- **It sets `NO_NEW_PRIVS`**, and nothing can take that back. `sudo` doesn't work below a program that npkdebug started.
- **A kernel's error has no name in our code.** Only the prelude may give an error a number, and it names five of them (`NITPICK-RESOLVE-010`). `ESRCH` and `EPERM` aren't among them, and a debugger has to know them apart. The number can be read through a `wild` pointer to a copy of the `Error`: it's negative, -3 for `ESRCH`.
- **`failsafe` has to name every error** that can reach it. `(*)` counts for nothing there.
- **`old` is a keyword**, and a literal above 2⁶³-1 is refused, also for `uint64`.
- **NIKOS follows a loop that isn't left early**, and in which nothing is added to the counter. With a `break`, it lost the bounds of an index that the compiler had checked.

## What a Nitpick program tells a debugger

`npkc` writes no DWARF: no lines, no variables, no types. There is:

- `.eh_frame`, so that a backtrace works, and all functions by name, as `npk.MODULE.FUNCTION`. gdb 17.1 shows `npk.traps.third` as `npk.traps[third]`.
- `npk_trap`, where every trap goes, with the error's number in `edi` (-4099 for `OutOfBounds`), and `npk_failsafe`.
- The chain of places that an error came through, in the thread's block, as numbers (`npk_chain_site`).
- Tables with file and line for these numbers, `npk.site.lines` and `npk.site.paths`. They're there in programs built with `-O0`. With `-O2` LLVM drops them, unless the program itself asks for a line.

## Recording

`record full` of gdb 17.1 stops at an instruction that it doesn't know. AES (`aesenc`), SHA, `pclmulqdq`, `vpminub`, `bzhi`, `shlx` and everything with an EVEX prefix are among these. glibc's `strchrnul` is made of such instructions on this processor, so **gdb can't record a `printf` here**. It does know `vpxor`, `vmovdqu`, `vpcmpeqb`, `vpmovmskb` and `vzeroupper`.

What a recorder that runs the program on the processor needs:

| | here |
| :--- | :--- |
| `cpuid` can be trapped (`arch_prctl(ARCH_SET_CPUID)`) | yes |
| `rdtsc` can be trapped (`prctl(PR_SET_TSC)`) | yes |
| a counter of branches (`perf_event_open`) | no: `perf_event_paranoid` is 4. A virtual machine often has none at all |
| `userfaultfd` | yes |

So the plan can't rest on a counter in the processor (doc 04 §3).

## Other things that gdb does

- **A change that a system call makes goes unnoticed** by a hardware watchpoint: `read` into a watched buffer.
- **`checkpoint` sets back the positions in files** that the program has open. Where the output goes to a file that gdb shares with the program, gdb's own answers overwrite each other.
- **Without a program gdb takes the machine for a 32-bit one**: `whatis 1 + 1l` says `int`.
- **`print/a main`** writes `$10 = `, and then that it can't.

## Not tried

- Any version but 17.1, and lldb.
- Processors of AMD, and `cpuid` and debug registers on GitHub's machines.
- What a jump into made code costs a program with many threads.
