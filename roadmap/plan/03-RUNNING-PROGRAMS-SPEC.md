# 03 — What's Done to a Program

## 1. The target

Five kinds answer the same questions (`PORT-04`): a **live** program, a **core** file, a **tape** (doc 04 §3), a **remote** one, and a **still** file that doesn't run. What a kind can't do is an error by name, such as writing to a core file (`case:a_core_file_is_a_program_that_stands_still`).

## 2. How a program begins

The runtime can only start a child that becomes a program at once (research, "A tracer in Nitpick"). So the child is `npkdebug` itself, started as `npkdebug --npkdebug-become …`, which

1. takes back `PDEATHSIG`, so that the program may live on without us;
2. puts all signals back to their defaults, and unblocks them;
3. leads a process group of its own, and gets the terminal if there is one;
4. changes to `set cwd`, and turns off the random places of memory (`set disable-randomization`);
5. says over a socket that it's ready, waits until it's being traced (`PTRACE_SEIZE`), and becomes `$SHELL -c "exec PROGRAM ARGS"`, so that the shell reads the arguments with their `>`, `*` and `$` (`case:the_shell_reads_the_arguments`), or the program itself with `set startup-with-shell off`.

The tracer goes on until the last `execve` that belongs to the start, the shell's. If one of these steps fails, the child says over the socket which one and why. The socket closes by itself at the first `execve`. `set exec-wrapper` puts one more program in between.

`run` stops at the first breakpoint, `start` at `main`, `starti` at the first instruction. The options are `EXITKILL`, `TRACEFORK`, `TRACEVFORK`, `TRACEVFORKDONE`, `TRACECLONE`, `TRACEEXEC` and `TRACESYSGOOD`. `EXITKILL` is taken off before anything is let go. What was let go stays our child as long as we're there, so its end is told to us, and nobody has to know of it.

**The terminal** is the program's while it runs and ours while it stands. Ctrl-C goes to the program's group and stops it as `SIGINT`; a program that blocks `SIGINT` goes on, as under gdb. How the terminal is set goes along with it: a program that has switched the echo off finds it off when it goes on (`live/foreground.npk`). Where npkdebug itself gets Ctrl-C, for the program has a terminal of its own, it passes it on (`live/interrupts.npk`). While a command works, Ctrl-C ends that command and all that would have come behind it. `SIGTERM` and `SIGHUP` end npkdebug as `quit` does, so that a process it's attached to goes on without a trace.

## 3. Stops

While the program runs, npkdebug waits with `waitpid(-1, __WALL)` and nothing else, for that takes one system call. Where something else counts too, a front end or a remote, it waits with `poll` for `SIGCHLD` (through `signalfd`) and for that, and then asks with `WNOHANG` until nothing's left.

- A stop is one of: a trap of ours, a step, a watch, a signal, the start or end of a system call, a new thread, a fork, a new program, an end. It's told apart by the status, the event number, `si_code` and `dr6`, in this order.
- **All stop**: when one thread stops, the others are stopped with `PTRACE_INTERRUPT` (they were taken with `PTRACE_SEIZE`), and everything that arrives in between is kept, not lost.
- Of several stops at once one is reported, and the others wait for the next `continue`. A breakpoint that was taken out meanwhile isn't reported any more.
- **Registers** are read by `PTRACE_GETREGSET`: the general ones, and the area of XSAVE with the wide ones. Where in it `k`, `zmm` and `pkru` are, only the processor says, and Intel's and AMD's differ. Nitpick can't run `cpuid`. So at the first need `npkdebug` starts a child of its own, puts a `cpuid` into it, and lets it run that one instruction. A core file has the layout in `NT_X86_XSAVE_LAYOUT`. The shadow stack's pointer is in a set of its own (`NT_X86_SHSTK`), and asking for it fails where there's none.
- A thread that's killed at any moment gives `ESRCH`. That's an end that's still to come, never a failure.

## 4. Traps

A breakpoint is `int3` in the program's memory, written through `/proc/PID/mem`, which also writes to pages that are read-only. Traps are put in when the program goes on, and taken out when it stops for the user, so that nobody sees them (`case:an_instruction_is_never_shown_with_its_trap`).

**Going on from a trap.** One thread: the byte is put back, the instruction is stepped over, the trap comes back. Several: the instruction runs from a copy in a page that `npkdebug` put into the program (doc 04 §2), so that nobody runs past the open place. If an instruction can't be copied, the other threads wait for the step.

`hbreak` uses one of the processor's four debug registers. They're the only way in memory that nobody can write to, and in a remote's ROM.

## 5. Steps

| Command | Goes on until |
| :--- | :--- |
| `stepi`, `nexti` | one instruction is done; `nexti` runs a called function to its end |
| `step` | another line begins, or a function with lines is entered, behind its prologue (`case:step_goes_in_and_next_goes_over`) |
| `next` | another line of this frame, or of its caller, begins (`case:next_goes_over_a_recursion`) |
| `finish` | the frame returns; its value is shown and gets a number (`case:finish_shows_what_a_function_returns`) |
| `until`, `advance` | a line further down, or a place, or the frame returns (`case:until_does_not_go_back_in_a_loop`) |
| `return` | at once: the frame is taken off (`case:return_leaves_a_function_early`) |
| `jump` | goes on somewhere else (`case:jump_goes_on_somewhere_else`) |

- `step` and `next` set a trap at each way out of the line, found by the decoder, and let the program run between them. They step single instructions only where a jump's goal isn't known before. So `next` over a line with a loop costs as many stops as the line has ways out, and not one for each instruction.
- A call to a function without lines is run to its end (`case:step_does_not_go_where_there_are_no_lines`). Stubs of the dynamic linker, and the linker itself, are run through to the real function (`case:step_goes_into_a_library`).
- `finish` shows structures by the ABI's classes: in registers, or in memory whose address is in `rax` (`case:finish_of_a_large_structure`).
- `return` takes the return address off the shadow stack too, if the program has one.
- `skip` names functions and files that `step` doesn't enter (`case:skip_goes_over_functions`).
- **A step out of the middle of a system call**, as after `execve` or `fork`, ends when the call does, before any instruction ran. The kernel says `TRAP_BRKPT` then and not `TRAP_TRACE`, and one more step is due.
- A signal that arrives during a step runs its handler to the end, unless a breakpoint is in it.
- **The trap flag** with which the processor steps is the program's as well. If the program pushes its flags at such a step, ours isn't among them (`case:steps_leave_no_trap_flag_in_what_the_program_has_pushed`), nor is it in the frame of a handler, whose end would bring it back. And if the program sets it itself, each trap is a signal for its own handler (`case:a_program_sets_its_trap_flag_itself`), as an `int3` in its code is (`case:a_trap_in_the_code_is_a_signal_for_the_program`). The kernel takes the handler away from a program in which a trap comes while `SIGTRAP` is blocked, so it's let through while `handle` says that the program is to have it.

## 6. Watching

A watched expression is taken apart into the places that its value depends on. As long as they fit into the four debug registers (each 1, 2, 4 or 8 bytes at a multiple of its length), the processor watches (`case:an_expression_of_several_places`). When one changes, the expression is worked out again. The stop is reported only if the value is another one (`case:the_same_value_again_is_no_change`), with the old and the new one, behind the instruction that wrote.

- **Locals** end with their frame: a trap at the return address takes the watchpoint away, with a message (`case:a_watched_local_ends_with_its_function`).
- **System calls that write** into watched memory are noticed at their end (§7), also if another process writes through shared memory, then at the next stop.
- **All threads** have the same debug registers, also new ones.
- `rwatch` and `awatch` need the processor (`case:reads_and_all_accesses`). x86-64 can't watch reads alone, so `rwatch` watches both and keeps quiet when the value has changed.
- **Too much for four registers**: the pages with these places are made read-only in the program, and only an instruction that writes there costs anything (doc 04 §2). `set can-use-hw-watchpoints 0` steps, as in gdb (`case:a_software_watchpoint_finds_the_same`).

## 7. Signals and system calls

`handle` says for each signal whether it stops the program, is printed, and reaches the program (`case:handle_says_what_becomes_of_a_signal`). The defaults are gdb's (`case:signals_have_a_table`). A signal is shown before the program gets it, `signal` and `queue-signal` give another one or none (`case:a_signal_can_be_given`), and `$_siginfo` has the kernel's structure (`case:a_fault_says_where`).

`catch syscall` stops at the start and at the end of a call, by name, number or group (`case:catch_a_system_call`). The names are in `src/live/syscall_names.npk`, made from the kernel's header.

## 8. Threads and processes

- **Threads** come through `TRACECLONE`. Their numbers count from 1 and aren't used again. `info threads`, `thread`, `thread apply`, `thread name`, `thread find`, breakpoints for one thread, `scheduler-locking` (`case:threads_are_listed_and_chosen`, `case:one_thread_goes_and_the_others_stay`). The number that `Thread 0x7f…` shows is `fs_base`.
- **In the background** (`continue &`): the loop that waits for the program waits for the user too. A command that only looks is done while the program goes on: memory is read from `/proc/PID/mem`, and traps are covered by what was there. For any other, all threads are stopped and the traps taken out, and right behind it everything goes on, with places looked up anew and debug registers shared anew. Nobody is told of that. If another program is chosen meanwhile, this one goes on.
- **`non-stop`**: only the thread that has reason to stops, and the others go on.
- **Thread-local variables**: the program's own lie right below `fs_base`, and those of a library that came with the program at a fixed distance from it (`case:every_thread_has_its_own_variables`). Any other library has a block for each thread, made when the thread first uses it. The thread's table of these blocks (`dtv`) and the library's number in it are found with the distances that glibc keeps for debuggers, under names with `_thread_db_`, so no version of it has to be known (`case:a_library_has_variables_for_each_thread`).
- **Fork**: one side is followed and the other let go, without traps in it, or both are kept (`case:the_child_goes_its_own_way`, `case:follow_the_child`, `case:keep_both`). With `vfork` the memory is shared until the child ends or becomes a program, so traps stay out as long.
- **`execve`**: the names of the new program take the place of the old ones, breakpoints are looked up again, and all threads but one are gone (`case:exec_becomes_another_program`).
- **Several programs** at a time are *inferiors* with a number each, as in gdb (`case:more_than_one_program`).

## 9. Shared libraries

The linker's list of libraries is found through `DT_DEBUG` (`r_debug`, version 2 with its namespaces too). A trap at the linker's probes, or at `r_brk` if it has none, says when the list changes. Then names of new libraries are loaded, and waiting breakpoints are looked up (`case:a_breakpoint_waits_for_its_library`, `case:catch_a_library`). The kernel's own library (`vdso`) is read from memory.

Programs with `musl`, which has no probes, and static ones, which have no list, work without further ado.

## 10. Programs that run already, and core files

**`attach`** takes every thread in `/proc/PID/task` with `PTRACE_SEIZE`, again and again until no new one is there. If the kernel says no, the message says why: another user, already traced, or `ptrace_scope`, and what to do. `detach` leaves everything as it was: no trap, no debug register, no page of ours, no pending stop.

**A core file** has registers in `NT_PRSTATUS`, `NT_FPREGSET` and `NT_X86_XSTATE`, `NT_SIGINFO`, `NT_AUXV`, and the files that were mapped in `NT_FILE`. What a core leaves out because it's in a file is read from that file, if its build ID fits.

**`generate-core-file`** writes what the kernel would (`coredump_filter`, `MADV_DONTDUMP`), so that gdb can read it as well.

## 11. Remote

**As a client** (`target remote`, `extended-remote`): gdb's serial protocol over TCP, a local socket, or the pipes of a command (`| COMMAND`). QEMU, gdbserver and Valgrind speak it. Used are `qSupported`, `QStartNoAckMode`, `vCont` with ranges, `X` and binary memory, `Z0` to `Z4`, `qXfer` for features, libraries, `auxv`, memory maps and siginfo, `vFile`, `qRcmd`, and `bs` and `bc` to go back. A processor in another mode than 64 bits is refused by name (doc 06 §7).

**As a server** (`npkdebug --serve HOST:PORT PROGRAM`): the same protocol from the other side, so that gdb, an editor or another `npkdebug` can debug a program on this machine. It only listens on this machine's own addresses unless a host is named.

What comes over the line is input like a file: lengths are checked, a packet has at most 1 MiB, and an answer that doesn't fit ends the connection with `NPKDEBUG-LINK-001`.

## 12. Calls into the program

`print f(1)` and `call`: the registers are kept, the stack goes below the red zone to a multiple of 16, arguments are placed by the ABI's classes (`../npkcee/src/abi/sysv.npk` has them), and the return address leads to a trap. At its end the value is fetched as for `finish`, and the registers come back (`case:functions_that_return_structures_and_floats`). An object that a C++ function gives stays on the stack below the red zone until the whole expression is worked out, so it can be handed on by its place: `print twice(made())` with a reference, `print &made()`, `x/2x &made()`. The next call goes below it. In other languages it's a value, and nobody has an address of it. If the program has a shadow stack, the return address goes there as well.

**Amid a system call** (`catch syscall`, `catch fork`) the kernel has still to come back from it, and writes its result into `rax` then: over what we've put there, or we put the old one back over the result. So the system call is done with first (`src/run/amid.npk`, `case:a_function_called_at_a_system_call`). One that's about to begin is taken back: its number becomes -1, the thread goes to its end, and stands in front of the instruction. When all is over and the registers are back, it goes to the beginning of the call once more, and nobody notices. After `fork` and `clone` the thread only comes back (`case:a_function_called_at_a_fork`). After `vfork` it can't, for its child comes first and uses the same stack, so there's an error (`case:a_function_called_at_a_vfork`). A program with a seccomp filter is left alone at the beginning of a call, because the filter would see the -1 (`case:a_program_that_may_do_nothing_else`). System calls of ours, as for `checkpoint`, go the same way (`case:a_checkpoint_at_a_system_call`).

**Functions of Rust** have no such rules on paper. What the compiler does was found by trying (`src/lang/rust_call.npk`): whatever structures are around it, one number goes into one register and two into two; other things of up to 8 bytes go as a number, larger ones by their address, and what has no size not at all. Results come back the same way. A call is turned into one of C that puts the same into the same registers. A function whose symbol isn't one of Rust's goes by the rules of C (`case:functions_of_rust_give_back_two_numbers`).

If it stops on the way, its frame stays, with `<function called from gdb>` below it (`case:a_call_that_stops_keeps_a_frame_of_its_own`), or it's taken off with `set unwind-on-signal`. Other threads run during a call unless `scheduler-locking` says otherwise.
