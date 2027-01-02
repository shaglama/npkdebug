# 04 — What gdb Can't Do, or Not Well

## 1. What's here and why

| | gdb 17.1 | `npkdebug` |
| :--- | :--- | :--- |
| a condition that's false | 430 µs each time | about 10 ns, where the place allows it (§2) |
| going back | records each instruction, thousands of times slower, and stops at a `printf` | records what comes from outside, and lets the processor work (§3) |
| "who wrote this value?" | go back, with a watchpoint, step by step | one command (§4) |
| "why did it crash?" | a person looks at it | `explain`, for people and for programs (§5) |
| Nitpick | names only, and garbled | names, traps, errors and their ways, `failsafe` (§6) |
| how a type is shown | Python | a few lines of text (§7) |
| many or large watched things | a step for each instruction | pages that can't be written to (§2) |

All of it can be turned off, and none of it changes an answer that gdb gives too.

## 2. Made code

`npkdebug` can put a page of its own into the program: `mmap`, called by the stopped program itself, within 2 GiB of the code. What's in it was made by `npkdebug`, is never run by `npkdebug`, and is taken out before the program is let go.

**A condition in the program.** At a breakpoint with a condition, a jump of 5 bytes leads to code that keeps the flags and the registers it uses, works the condition out, and runs `int3` if it's true. Then it runs the instructions that the jump covers, and jumps back. The place, the jump and the code together are a *gate*. There is one if all of these hold, and an ordinary trap otherwise:

- The condition has only whole numbers, comparisons, arithmetic, fields, pointers and registers, and places that are known without a call.
- The covered instructions can be moved: places behind `rip` and short jumps are rewritten, and calls push the address they'd have pushed. What tells where it stands, repeats itself or isn't an instruction can't be.
- If the jump covers several instructions, nothing leads to one behind the first: no jump in the function, no table of a `switch`, no place where an exception is caught. So the whole function is read. If it has a jump to where nobody can tell, only an instruction of 5 bytes or more by itself will do.
- No thread stands in the 5 bytes when they're written.

`info conditions` says for each breakpoint who works its condition out, and if it isn't the program, why not. With `set breakpoint condition-evaluation auto`, the default, there's a gate as soon as a condition was false 3 times, `target` makes it at once, and `host` never. How often a place was passed is counted there too, for `ignore` and `info breakpoints`, and a breakpoint for one thread lets the others through.

**Nobody notices.** Who reads the program's code finds what was there, and a child that isn't followed is let go without gates. The made code is never more than 2 GiB away, in a mapping of its own; it goes when the program is let go, and when a recording begins. A call for it is done by a thread that has nothing else to do, and only if it isn't amid a system call. A thread that stops in made code for another reason is led out of it before anybody looks: to the breakpoint if it hasn't worked the condition out, else through the rest. Signals wait for that, but for those that the instruction brings about itself.

**Faults.** A fault while the condition is worked out, for instance through a null pointer, counts as the trap. Then `npkdebug` works the condition out once more, and says what's wrong with it, as without a gate. If one of the covered instructions faults, the signal has the program's own address in it. From then on an ordinary trap stands there, for a handler may go back into the middle.

**Printing without stopping.** `dprintf` and `trace` with `collect` write what they see to a ring in shared memory, with a number that grows. `npkdebug` reads the ring while the program runs, or when it stops. If it's full, the oldest is lost and counted, and the answer says so.

**Wide watching.** Watched memory that doesn't fit into four debug registers is made read-only, page by page, by a system call that the program makes. An instruction that writes there faults, is run once with the page open while the other threads stand, and the value is compared. System calls that write there fail with `EFAULT`: such a call is seen at its start, the page is opened for it, and closed at its end.

## 3. The tape

`record` makes a tape from here on. The commands are gdb's, also `record goto`, `bookmark` and `set exec-direction`; the settings of `set record full` are taken and do nothing, for nothing is thrown away. `record save FILE` keeps the tape, and `npkdebug --tape FILE` opens it later.

**What's on it.** A program with the same memory, the same registers and the same input does the same. So the tape has the start and everything that comes from outside. The program runs at its own speed in between:

| Source | How it's caught |
| :--- | :--- |
| system calls | it stops at each one. The tape has what the call returned and the memory that it wrote. Which memory that is comes from a table with a row for each call |
| signals | which one, the registers where it came, and some memory there |
| `rdtsc`, `cpuid` | trapped by the kernel (research, "Recording"), and their answers are on the tape. `cpuid` only where the processor can trap it |
| `rdrand`, `rdseed` | `cpuid` says that they aren't there. A program that uses them all the same gets other numbers when it's played, and npkdebug says where that showed (`case:what_was_never_recorded_is_named`) |
| time without a system call (`vdso`) | its functions make system calls for as long as there's a tape |
| which processor it's on | the program and all its copies stay on one, also those from a file: where `cpuid` isn't trapped, its answers have the processor's number in them |
| files that are mapped | the copies have them too |
| memory that a copy wouldn't have (`MAP_DROPPABLE`, `MADV_DONTFORK`, `MADV_WIPEONFORK`) | the call is done in a way that leaves the memory to the copies |
| `io_uring` | it's said that there's no such call, and programs do without |
| several threads, memory shared with others | not yet: refused by name (`NPKDEBUG-TAPE-002`), and the program goes on without a tape |

**Copies.** When the recording begins, the program makes a copy of itself (`fork`, by a call that's put in), which stands still. The call goes in with a `nop` behind it: the kernel looks at the next instruction before each step, and takes the trap flag for the program's own if that looks like a `popf` (`case:a_recording_leaves_no_trap_flag`). So the tape in memory needs no image of the program. Copies share memory with each other.

**Playing** is letting a copy of such a copy run. Its system calls aren't made (`PTRACE_SYSEMU`): their results are put in. Only those that change what memory there is are made, at the places that the tape knows. After every 0.3 seconds of playing another copy is kept. There are at most 48, dense near the end.

**A place** is the number of the event that comes next, and a process that stands there. gdb counts instructions, rr counts branches with the processor's counter. That counter isn't there in most virtual machines, this one and GitHub's among them. So a place is known by its registers: where the player comes by the same address with the same registers and the same memory in the places that count, there it is. A signal's place is known in the same way. At a system call the registers are enough, for no program comes by the same one twice without an event in between; and what lies below the stack (more than 128 bytes, which a function may use without asking) counts nowhere (`case:the_end_is_known_by_its_system_call`, `case:what_the_stack_had_once_says_nothing`).

Some processors leave other bits each time where a program saves its wide registers, as the dynamic linker does at the first call of a function: a part that nobody has used is there once with zeros, and once it isn't, with what was there before. Below the stack that says nothing, but it may also lie on another stack, such as that of a handler, or where a function has room now that it hasn't filled. So if the registers are the same and all that's different looks like that, a copy goes on up to the next event, for a quarter of a second at most. If it comes by once more with less that's different, the place is still to come. So it is if one of the words that are different changes each time that the copy comes by, for then it's no leftover but a counter or the like (`case:signals_of_one_number_keep_their_order`). Else it's here (`case:a_place_is_found_where_the_processor_leaves_other_bits`, `case:a_signal_is_found_where_the_processor_leaves_other_bits`). Anything else that came out otherwise is named (`case:what_came_out_otherwise_in_memory_is_named`).

Programs that come by an address very often in between, without any system call, take long that way; a counted trap in made code (§1) is to make that quick.

**Going back** is going forward from an earlier copy. `reverse-continue` plays from the copy before with all breakpoints and watchpoints, notes each hit without telling, and at the present place knows the last one. Then it plays to that one. If there was none, it does so from the copy before that. `reverse-step`, `-next`, `-finish` and `-stepi` need the instructions on the way: the last thousand or so are done one by one, and their addresses are the *trail* that leads to the present place. To get near it, the player's own alarm stops it after shorter and shorter times, and a copy is kept each time. The trail and the copies near it stay for the next command, which then takes a few milliseconds (`case:back_by_lines_and_functions`, `case:back_to_where_a_value_was_written`). At the end `continue` goes on with the live program, which is still there (`case:the_beginning_and_the_end`). Every step back, a single instruction too, ends at a breakpoint or a watched change, and counts it. `until` comes out of a loop backwards as well (`case:until_goes_back_out_of_a_loop`).

**Signals** are on the tape where they reached the program, also those without a handler if somebody was told of them. Whatever leads back past one that `handle` has `stop` for ends there (`case:each_signal_stops_the_way_back_too`). Without `stop`, steps go over its handler in both directions (`case:a_signal_comes_amid_a_line`). If there's a breakpoint where the signal came, that's told first, and going back it's all that's told there (`case:a_breakpoint_comes_before_the_signal_that_found_it_there`). So while there's a tape, a signal that overtakes a breakpoint has to wait behind it, and so has each one that comes meanwhile (`case:a_breakpoint_comes_before_all_the_signals_that_found_it_there`). The kernel puts a signal that's sent once more behind the others of its number, so the order of those that wait is npkdebug's to keep (`case:signals_of_one_number_keep_their_order`). If the tape ends meanwhile, they come all the same (`case:without_a_recording_signals_still_have_what_they_came_with`). One that comes where the program has just stood comes at once.

**Changing the program.** What's changed by hand, a variable or a register, or done by a function that was called, doesn't come from the program itself. So that part of the tape ends there and another one begins, and going back takes the change back too (`case:a_change_is_undone_too`). A change is a step of its own: a breakpoint there stops in front of it and behind it. A change in the past makes another past: what came behind it is given up, and the program itself goes on from there (`case:another_past`).

**If playing goes another way**, a system call comes that isn't the next one on the tape. That's `NPKDEBUG-TAPE-003`, with both, and it's a fault of `npkdebug`.

**In a file.** `record save FILE` writes the tape down, and `record full restore FILE` or `--tape FILE` opens it, also without the program and on another machine (`case:a_recording_is_kept_in_a_file`, `case:a_recording_opens_without_its_program`). Here an image of the memory is needed after all: one for the beginning and one for the end of each part, each with only what differs from the one before. Most files have a few megabytes. Whoever opens one gets a process with exactly that memory and these registers, and plays as before. The program itself isn't there. So nothing is done for real, and nothing can be changed (`case:a_recording_from_a_file_does_nothing_for_real`). If the processor lacks something that the other one had, that's said. A damaged file is refused (gate `malformed`).

**Copies without a tape**: `checkpoint` and `restart`, as in gdb, use the same `fork`, and don't touch the positions in files.

## 4. Questions to the tape

| Command | Answer |
| :--- | :--- |
| `when` | where the program stands, as `EVENT.COUNT` |
| `goto EVENT.COUNT` | goes there. With another word it's short for `goto-bookmark`, as in gdb |
| `last-write EXPR` | goes in front of the instruction that gave the value, and says what it was before |
| `values EXPR` | every value that it has had, each with its place and the line that gave it |
| `first PLACE [if CONDITION]`, `last …` | goes to the first or last time that the program comes there. Places and conditions are those of `break` |
| `first if CONDITION`, `last if CONDITION` | goes to where the condition begins to hold for the first time, or to the last instruction in front of which it holds |
| `calls PLACE [if CONDITION]` | every call of a function with its arguments, what it gave back and who called |

They work on any tape, also with `-batch` and with one from a file. Whoever asks doesn't lose anything: breakpoints count no hits, and `values`, `calls` and `when` leave the program where it stands. Ctrl-C ends a question that takes too long.

**How.** Each question plays the tape with a breakpoint or a watchpoint of its own, while those of the user rest. So its cost is that of playing, not of stepping. What's looked for from behind (`last-write`, `last`) is looked for between the last copy and here first, then in front of that, and so on, as when going back (§3).

**Places.** The event is the last one in front of the place: a system call, or a signal (`case:a_place_in_a_recording_has_a_name`). 0 as the count means right behind it. Every other place gets the next number when it's named for the first time, whichever question does that. So it's short, but it says nothing about how far away something is, and it holds until the recording ends. A file with a recording doesn't have them.

**What's asked for.** Something with an address is the memory there, now: `values *p` is about what `p` points to where the program stands. Where that can't be read, and for anything without an address, such as `*p + 0`, the expression is worked out anew each time (`case:all_values_of_something_are_listed`).

**Variables of a function** belong to one call of it, that of the chosen frame. So the questions about them begin with that call and end where the program stands (`case:a_variable_of_a_function_counts_for_its_call`). Conditions of `first if` and `last if` count from where `break` would stop in the function, for before that its parameters aren't in their places yet (`case:what_the_stack_had_before_a_call_doesnt_count`).

**By hand.** A value that the debugger has changed is found like any other, and it's said that nobody else did it (`case:a_change_by_hand_is_found_too`). If the kernel did, as `read` does, the place is the system call (`case:whoever_wrote_a_value_last_is_found`). In a library without its source, the line of the program that led there is named too.

**Calls.** A call is over when the program comes back to where it was called from, with the same stack. `longjmp` and exceptions lead past that, which is said (`case:all_calls_of_a_function_are_listed`). A function that's folded in has no such place, so what it gave isn't known (`case:a_function_that_is_folded_in_has_calls_too`).

**Conditions** that can't be worked out somewhere, for they divide by zero or follow a null pointer, count as false there, and that's told once. gdb would stop at a breakpoint then, but nobody wants to stop at each of a thousand calls that weren't asked for (`case:a_condition_that_cant_be_worked_out_counts_as_false`).

## 5. Explaining a fault

`explain` says in a few sentences why the program stands where it does:

```
(npkdebug) explain
SIGSEGV: length (passed_on.c:5) reads 4 bytes at address 0x0.
  It's `list[n]`, and `list` is a null pointer.
  `list` got `given` from twice (passed_on.c:11).
  `given` got 0 from main (passed_on.c:15).
```

**What was reached for.** The instruction says how its address came about, from registers and memory. npkdebug reads the instructions in front of it backwards, as far as it takes, and looks for what the source calls each part: a variable, a member, an element, something behind a pointer. So an address becomes `list[n]`, also in code from `-O2`. The instruction has to lead to exactly the address that the kernel named. If it doesn't, nothing is said about the source.

**Where the wrong value came from.** It looks for the last place in the function that wrote the variable: a call, another variable, a number, or nobody at all. An argument leads to the caller, and so on outwards. If several places may have been the last one, none is named.

With a recording it also asks who wrote the value, as `last-write` does (§4), if the code doesn't say. That's for memory that many may write: a member that a long name ran over, for one. The program stands where it stood afterwards.

```
SIGSEGV: main (name_runs_over.c:12) reads 4 bytes at address 0x724f20666f20617e.
  It's `first.next->age`, and `first.next` is 0x724f20666f20616e.
  No memory has such an address. The bytes of `first.next` are the text "na of Or".
  The recording says that `first.next` got that in strcpy, called by call_it (name_runs_over.c:5).
```

**What it knows**: null pointers and members behind them; addresses that no memory can have, and the text that they really are; memory that isn't mapped, is read-only or was given back, and what's nearest; an index behind the end of an array; the end of the stack, and who called whom until it was full; jumps and returns to where no code is; division by zero; instructions that aren't any, and the checks of `-fsanitize-trap`; `abort`, with the message of `assert`, of `malloc`, of the stack protector or of `_FORTIFY_SOURCE`; an exception that nobody caught, with what it says; a system call that a filter forbids; who sent a signal; and every trap of Nitpick. If it doesn't know, it says what it sees, and doesn't guess.

**Sanitizers** find more than the processor does, and end the program in a function of their own. `explain` goes on from there: the function that the program called says what was found, and its first argument where. AddressSanitizer keeps one byte for each eight of the program's, which say why nobody may use them, and notes the variables of each function on the stack. So it's said that an index runs over an array or a piece from `malloc`, by how much, that memory was given back, or whose variable it was. Of UndefinedBehaviorSanitizer's checks the two numbers and their type are told. ThreadSanitizer and MemorySanitizer are known by name. `report` stops at what they find, also where they'd only write about it.

A core file gives the same answers. What isn't in one, such as the name of a deleted file or AddressSanitizer's bytes, is left out.

**Threads.** `info deadlocks` shows which threads wait for others: for a mutex or a lock for readers and a writer, and who has it, or for the end of a thread. A circle is named. Without a signal, or when somebody pressed Ctrl-C, `explain` names it too. The owner of a mutex is in the C library's own data, so that's for glibc.

**For programs.** `npkdebug --report=json PROGRAM ARGS…` runs a program, and writes one JSON object: how it ended, the explanation, the threads with their frames, arguments and locals, the source lines around, and the libraries. With `--core FILE PROGRAM` or `--pid PID` it's about a core file, or about a process that runs already and goes on afterwards. It's for CI and for agents. [docs/report.schema.json](../../docs/report.schema.json) describes it.

- Standard output is the report's alone. What the program writes goes to standard error.
- A signal that the program handles or ignores doesn't end it. Faults that it had a handler for are counted.
- SIGINT or SIGTERM to npkdebug stops the program, and the report says where it stands. So `timeout 60 npkdebug --report=json …` shows why a test hangs.
- The exit code is 0 if there is a report about the program, and 1 if it couldn't be started. With `--return-child-result` it's the program's own.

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
