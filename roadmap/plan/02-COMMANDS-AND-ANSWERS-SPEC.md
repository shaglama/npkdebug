# 02 — What's Said: Commands, Expressions, Answers

The rule is doc 00 §2: as gdb 17.1, or a row in §9.

## 1. The command line

```
npkdebug [OPTION]... [PROGRAM [CORE | PID]]
npkdebug [OPTION]... --args PROGRAM [ARGUMENT]...
```

Options have one dash or two, and a value behind `=` or as the next word.

| Option | Meaning |
| :--- | :--- |
| `--args` | what follows are the program and its arguments |
| `-batch`, `-batch-silent` | end after the commands of `-ex` and `-x`; no questions, no pages |
| `-ex CMD`, `-x FILE`, `-iex CMD`, `-ix FILE` | commands, before or (`i`) before the program is loaded; in the order given |
| `-p PID`, `-c FILE`, `-e FILE`, `-s FILE`, `-se FILE` | a process, a core file, the program, its symbols, both. A number behind the program is a process, or else the name of a core file |
| `-i=mi`, `-i=mi2` to `mi4`, `-i=dap` | the interface (doc 04 §8) |
| `-q`, `-nx`, `-nh` | no greeting; no files with settings |
| `-cd DIR`, `-d DIR` | the folder to begin in; one more to look for source in |
| `-tty NAME` | the terminal of the program that's debugged |
| `-readnow`, `-readnever` | read everything at once; or only the linker's names |
| `-w` | `set write on` |
| `-tui`, `-l N` | as in gdb |
| `--return-child-result` | the exit code is the program's |
| `--tape FILE` | open a recording (doc 04 §3) |
| `--serve PLACE` | be the other side of `target remote` (doc 03 §11) |
| `--report=json` | run the program, and write how it ended and why (doc 04 §5) |
| `--version`, `--help`, `--configuration` | say so, and end |

With `-batch`, the exit code is 1 if the last command failed, or the start if no command follows. `-statistics`, `-data-directory` and the like, which are about gdb's insides, are taken and do nothing. `-P` and other options for Python are refused.

**Files with settings**: `$XDG_CONFIG_HOME/npkdebug/init`, or `~/.npkdebuginit` if that isn't there, before the program is loaded; then `.npkdebuginit` in the current folder, if `set auto-load safe-path` has it. The second may come from somebody else, so npkdebug says how to allow it and reads it only then. gdb's own files aren't read: they often have Python in them.

## 2. The language of commands

- **Names can be shortened** as long as it's clear what's meant, and some short names are fixed: `b`, `c`, `n`, `s`, `p`, `i`, `l`, `u`, `r`, `k`, `d`, `f`, `h`, `x`, `bt`. What isn't clear is an error that lists the choices (`case:short_names_that_are_not_clear`).
- **An empty line** at a terminal repeats the last command; `x` and `list` go on where they ended (`case:x_goes_on_where_it_ended`).
- **Settings** are read with `show` and set with `set`: `on` and `off`, numbers, `unlimited`, one word of several, text. `show` answers in a sentence (`case:settings_are_shown_in_a_sentence`). `with SETTING -- COMMAND` sets one for one command. A number may be an expression, and texts such as `prompt` have the escapes of C. A setting that's taken is also obeyed: what npkdebug can't do is refused. So `set architecture` takes only x86-64, and `set target-charset` UTF-8 and the 229 sets with one byte for each character.
- **The prompt** can have the frame, the thread, a setting, the folder and colours in it: `set extended-prompt \f:\f{level} \w> ` (`help set extended-prompt`).
- **Scripts**: `define` with `$arg0` and `$argc`, `document`, hooks, `if`, `while`, `loop_break`, `loop_continue`, `source`, `printf`, `echo`, `eval`, `output`, `alias`, `pipe`, `shell`, `set logging` (`case:functions_loops_and_decisions`, `case:words_are_put_together`). An error ends the script (`case:an_error_ends_a_script`).
- **Commands of a breakpoint** run when it stops the program, and `silent` keeps the stop quiet (`case:commands_run_at_a_breakpoint`).
- **Going on in the background**: `&` behind `run`, `continue`, `attach`, a step or another command that lets the program go, and the next command can be given at once. Meanwhile memory, variables, types, source, breakpoints, `info`, `detach` and `kill` work as ever. What needs a stack or registers says that the thread is running. `interrupt` stops the program, and Ctrl-C at the prompt leaves it alone. The commands behind `-ex` and those of a script don't wait for it either.
- **The line editor** has Emacs' keys and vi's, history in a file, search with Ctrl-R, and completion of commands, settings, names, files and members (`case:completion_lists_what_fits`).
- **Pages**: long output stops at each screenful at a terminal only.
- **Typed or not.** Whoever types a command, or gives it with `-ex`, is told what it did (`Continuing.`, `Note: breakpoint 1 also set at pc …`), and asked before something is lost. In a script, in a command of the user's own and in a batch, it's just done. `with`, `eval`, `pipe`, `thread apply` and the like hand on which of the two it is.
- **Long lines** break between arguments, fields, elements and parameters, and go on further in. `width` and `height` are those of the terminal, also after its size has changed; without a terminal, pages have no end. A batch breaks no lines.
- **Colours**, at a terminal only: addresses, names of files, functions and variables, numbers of lines, titles, what's an instruction, a register or a number, and the words of a source line. `set style …` changes each of them. A colour that the terminal doesn't have becomes the nearest that it has, as its description in terminfo and `COLORTERM` say. `NO_COLOR` and `TERM=dumb` turn them all off, and a log or a pipe gets none. Source in C and C++ looks as in gdb, letter for letter. Assembly, Rust and Nitpick have rules of npkdebug's own.
- **Who says no** to a question is told what comes of it, or nothing, as with gdb. `set interactive-mode` says whether somebody is there to be asked.
- **Names of files** can stand in quotes, have a backslash in front of a blank, and begin with `~/`.

**There's no Python.** An interpreter would need a C library in a program that has none. What people use it for has another way here: how a type is shown is a *view* (doc 04 §7), editors and larger tools use MI or DAP, and an agent uses `--report`. `python` says so, and names these.

## 3. Expressions

The language is that of the frame: C, C++, Rust, assembly (as C) or Nitpick; `set language` chooses. For C and C++ it's the language's expressions with these on top:

| | |
| :--- | :--- |
| `$name`, `$1`, `$`, `$$`, `$$n` | convenience variables, which keep any value, and the history |
| `$rip`, `$eax`, `$xmm0.v4_float` | registers, whole or in parts (`case:registers_are_values`, `case:vector_registers_have_many_faces`) |
| `a@n` | `n` things in a row, beginning with `a` |
| `{type} address` | what's there, taken as this type |
| `file::name`, `function::name` | a name from there |
| `$_siginfo`, `$_exitcode`, `$_thread`, `$_`, `$__`, `$bpnum`, … | what the debugger knows |
| `$_strlen(s)`, `$_streq(a, b)`, `$_regex(s, r)`, … | functions of the debugger |

- **Types of numbers** and conversions are C's, with gdb's own ways: a comparison is an `int` (`case:constants_have_types`), arithmetic wraps, and dividing by zero is an error (`case:constants_and_operators_of_c`).
- **Rust** has expressions of its own (`case:expressions_of_rust`): `rr.x` through any number of references, `tuple.0`, `&list[1..]`, `n as u8`, `Point {x: 1, ..p}`, `largest::<u8>`, `b"ab"`, `&&` and `||` without numbers. An assignment gives `()` (`case:values_of_rust_change`). Paths begin where the program stands, at `self::`, `super::` or `crate::`. Methods are found by the object, also those of a trait, and a closure can be called (`case:methods_and_closures_of_rust_are_called`).
- **Assignments** change the program's memory or registers. Only what has a place can be assigned to.
- **Calls** run in the program (doc 03 §12). A function without debug information needs a cast that says what it returns (`case:a_function_without_debug_information`).
- **Without a program** the language is C for x86-64 (§9, letter E).

The parser is written for this. It isn't npkcee's: expressions here have parts that C hasn't, and names that are looked up in a running program.

## 4. How values look

`print [OPTION]... [--] [/FORMAT] EXPR` answers `$N = VALUE`. The number is used up only by a value.

| Kind | Text | Case |
| :--- | :--- | :--- |
| numbers | decimal by their type | `case:numbers_are_printed_by_their_type` |
| characters | number, then the character: `65 'A'`, `-5 '\373'` | `case:characters_have_their_number_and_their_sign` |
| floating point | `%g` with as many digits as tell the value from its neighbours at 9, 17, 21 or 36 digits; `inf`, `-nan(0x8000000000000)` | `case:floating_point_has_as_many_digits_as_it_needs` |
| enums | the name, `(A \| B)` for flags, the number if there's none | `case:enums_are_names_or_flags_or_numbers` |
| pointers | `(TYPE) 0x…`, with `<symbol+n>` where one is there; to `char` with the text and without the type | `case:pointers_say_what_they_point_to` |
| arrays | `{1, 2, 3}`; equal neighbours from 10 on as `<repeats N times>`; at most 200 elements, then `...` | `case:arrays_repeat_and_stop` |
| arrays of `char` | text; the zeros at its end are left out from a full run on, and shown otherwise | `case:arrays_of_characters_are_strings` |
| structures | `{a = 1, b = {…}}`, or in lines with `set print pretty` | `case:structures_show_their_fields`, `case:structures_can_be_laid_out_in_lines` |
| functions | `{int (int, int)} 0x… <add>` | `case:pointers_say_what_they_point_to` |

**Formats**: `x d u o t z a c f s i r`. They act on the bits of a value, and go into arrays and structures (`case:a_letter_chooses_the_format_of_integers`, `case:a_format_goes_into_arrays_and_structures`, `case:a_format_of_floating_point`).

**Settings** (`set print …`) and options of `print` with the same names: `address`, `array`, `array-indexes`, `characters`, `elements`, `max-depth`, `nibbles`, `null-stop`, `object`, `pretty`, `repeats`, `static-members`, `symbol`, `union`, `vtbl` (`case:raw_and_plain_options_of_print`).

**Text** is read in the program's character set and written in the terminal's (UTF-8). What isn't a character is written as `\` and three octal digits.

## 5. Memory

`x/NFU ADDRESS` (`case:x_takes_count_format_and_size`), `find` (`case:find_searches_memory`), `dump`, `append` and `restore` as raw bytes, Intel hex, S-records, Tektronix hex and Verilog (`case:memory_goes_to_files_and_back`), `compare-sections`, `display` (`case:an_instruction_is_shown_at_each_stop`), `mem`. What can't be read is an error that names the address (`case:memory_that_is_not_there`).

## 6. The stack

```
#1  0x00000000004011c2 in down (depth=0, why=0x402010 "because") at calls.c:16
```

The number, the address unless the frame is at the start of a line, the function, its arguments, the place. `bt` takes `N`, `-N`, `full`, and options (`case:a_backtrace_names_functions_arguments_and_lines`). A frame is chosen by `frame`, `up`, `down` (`case:frames_are_chosen_by_number_and_function`), and `frame apply` does a command in each (`case:frame_apply_does_the_same_in_each`). `info frame` says where it is and what it saved.

## 7. Places to stop

**A place** is one of: nothing (here), `LINE`, `+N`, `-N`, `FILE:LINE`, `FUNCTION`, `FILE:FUNCTION`, `FUNCTION:LABEL`, `*ADDRESS`, `-probe NAME`, or options (`-source`, `-function`, `-line`, `-label`, `-qualified`). One place can be several addresses: a function folded into others, a template, two files of the same name. They're one breakpoint with the locations `1.1`, `1.2` (`case:names_of_cpp`).

`break`, `tbreak`, `hbreak`, `thbreak`, `rbreak`, `dprintf`, with `if CONDITION`, `thread N`, `-force-condition`. `condition`, `ignore`, `commands`, `enable once|delete|count`, `disable`, `delete`, `clear`, `save breakpoints` (`case:break_on_a_function_and_on_lines`, `case:a_condition_decides`, `case:ignore_counts_down`, `case:breakpoints_can_be_saved`).

**A place that isn't there** can wait for a library that has it (`case:a_breakpoint_waits_for_its_library`). At a terminal it's asked for; with `-batch` the answer is no.

**A condition that can't be worked out** stops the program and says why (`case:a_condition_that_fails_stops`).

## 8. Source

`list` in all its forms (`case:list_shows_ten_lines_at_a_time`), `info line`, `info source`, `info scope`, `search`, `reverse-search`, `directory`, `set substitute-path`, `edit`. A file is looked for under its name in the compiler's folder, then along `directory`. If it's newer than the program, a warning says so. Source is coloured at a terminal only, for C, C++, assembly, Rust and Nitpick.

## 9. Where `npkdebug` differs from gdb 17.1

| Case | | What gdb does, and what `npkdebug` does |
| :--- | :---: | :--- |
| `case:an_answer_is_whole_or_an_error` | C | gdb writes `$1 = ` and then finds that it can't go on, and the number is used up. `npkdebug` shows `print/a main` as an address, and refuses an unknown format before it answers. |
| `case:the_kernel_writes_into_watched_memory` | C | gdb doesn't notice that `read` changed a watched buffer. `npkdebug` compares at the end of the system call. |
| `case:recording_knows_every_instruction` | D | gdb's recorder stops at AES, SHA and many vector instructions. `npkdebug` lets the processor run them. |
| `case:what_was_never_recorded_is_named` | D | `rdrand` gives another number whenever it runs. gdb keeps what each instruction wrote, this one's too. `npkdebug` lets the instruction run again, and says at the end what came out otherwise. |
| `case:what_came_out_otherwise_in_memory_is_named` | D | The same, where the number lies in a variable that nobody reads: what `print` would show of it isn't what it was. |
| `case:chance_is_the_same_again` | D | Whether gdb can record a program that uses the C library depends on the processor, because the library takes the newest instructions that there are. |
| `case:back_through_a_signal` | D | The same. |
| `case:back_from_a_crash` | D | The same. |
| `case:back_from_the_end` | D | The same. |
| `case:a_change_is_undone_too` | A | Back over `set $rax = 5`, gdb leaves the register as it is, though it takes back what was changed in memory. In `npkdebug` every change is a step of its own, and in front of it everything is as it was. |
| `case:a_number_of_steps_ends_with_the_recording` | A | `reverse-stepi 9`, and only three instructions are recorded: gdb says six more times that this is the end. Forwards it goes on into what wasn't recorded, and sometimes never comes back. |
| `case:the_first_and_the_last_place` | A | gdb takes the `start`, `begin` and `end` of `goto-bookmark` for variables of the program. |
| `case:a_line_back_over_a_handler` | C | A signal came in a function without lines. Back over it by lines, gdb stops behind the system call in there. `npkdebug` goes back over handler and function. |
| `case:a_signal_waits_while_somebody_looks_back` | C | The program has stopped at a signal, and somebody looks at the recording before it goes on. gdb forgets the signal then, and the program never gets it. `npkdebug` gives it. |
| `case:each_signal_stops_the_way_back_too` | A | Both tell of a signal once more where it came. From there gdb's `reverse-stepi` leads to the same instruction again, as if the program had been there twice. |
| `case:a_signal_comes_amid_a_line` | C | A signal without `stop` came in a line of the program itself. Back over that line, gdb stops in the handler, though forwards it goes over it; and `next` over it in the recording never ends. `npkdebug` goes over the handler both ways. |
| `case:until_goes_back_out_of_a_loop` | A | `until` forwards runs a loop to its end. Backwards, gdb still looks for a line behind this one, and comes to the beginning of the recording. `npkdebug` looks for a line in front of this one, and comes out of the loop. |
| `case:a_line_back_into_a_folded_function` | A | gdb stops at the last instruction of a folded function, amid its line, and the next step leads past everything in front of it. `npkdebug` stops at the beginning of each line, as in other functions. |
| `case:a_called_function_is_no_part_of_the_recording` | A | After `print leaf(3)`, gdb goes back into a function that the program itself has never called. |
| `case:a_recording_has_no_limit` | D | gdb throws away all but the last 200,000 instructions, or as many as it's told to keep. `npkdebug` keeps the setting, and everything. |
| `case:a_core_file_has_no_room` | A | The disk is full while a core file is written: gdb warns, and then says `Saved corefile`. Half a core file answers wrongly later on, so for `npkdebug` it's an error. |
| `case:a_condition_in_the_program` | D | A condition that's false costs gdb two stops each time. `npkdebug` has the program work it out itself, where it can (doc 04 §2), and says so behind the condition. |
| `case:who_works_a_condition_out` | D | `info conditions`: who works each condition out, and if it isn't the program, why not. |
| `case:the_breakpoint_that_was_hit` | A | `$_hit_bpnum` is the number of a breakpoint at the same place whose condition was false, if that one comes first. |
| `case:what_does_not_count_is_not_asked` | A | `0 && w == 1` is an error if `w` was optimized out, though C doesn't look at the right side then. A breakpoint with such a condition stops each time. `sizeof` of a member fails in the same way. |
| `case:a_function_called_at_a_fork` | C | After `catch fork`, gdb calls the function while the program is still on its way back from `fork`. The number of the child gets lost, and the program takes -38 for it. `npkdebug` has the program come back first. |
| `case:a_function_called_at_a_vfork` | C | The child of `vfork` runs on the same stack, and its parent waits. gdb puts the function there all the same, and the program crashes. `npkdebug` says that it has to wait. |
| `case:a_function_called_at_a_system_call` | C | After `catch syscall`, the program is about to do a system call. gdb calls the function, and that system call is never done. `npkdebug` has it begin once more afterwards. |
| `case:a_checkpoint_at_a_system_call` | C | The same with `checkpoint`. |
| `case:a_program_that_may_do_nothing_else` | C | The program has given up system calls (seccomp), and one of ours would be its end. `npkdebug` refuses. |
| `case:a_recording_is_kept_in_a_file` | C | `continue` and steps at the end of a recording that comes from a file: gdb ends with a fault of its own (17.1). `npkdebug` says that this is the end. |
| `case:a_recording_from_a_file_does_nothing_for_real` | D | In both, a recording from a file can only be looked at. `npkdebug` says so when somebody changes a variable or calls a function. |
| `case:a_recording_opens_without_its_program` | D | The file is npkdebug's own. It has the program's name and its memory, libraries included, so nothing else has to be given. gdb needs the program, and keeps a core file with what each instruction changed. |
| `case:guarded_pages_are_kept_in_a_file_too` | D | Pages that nobody may touch (`MADV_GUARD_INSTALL`) are so in the file as well. |
| `case:a_place_in_a_recording_has_a_name` | D | gdb says how many instructions a recording has, and which one is here. `npkdebug` doesn't count them, and gives each place that somebody asks about a name that `goto` takes (doc 04 §4). |
| `case:a_bookmark_is_a_place_too` | D | In gdb `goto` is only short for `goto-bookmark`. It is here too, but for words like `4.2`. |
| `case:whoever_wrote_a_value_last_is_found` | D | `last-write` is a command of `npkdebug`'s own. In gdb it takes a watchpoint and `reverse-continue`, which says neither that it was the kernel nor that nobody has changed it. |
| `case:a_change_by_hand_is_found_too` | D | The same. |
| `case:all_values_of_something_are_listed` | D | `values` is a command of `npkdebug`'s own. |
| `case:a_variable_of_a_function_counts_for_its_call` | D | The same commands, about a local variable. |
| `case:what_the_stack_had_before_a_call_doesnt_count` | D | `first if` about a parameter whose place on the stack had such a value before the call. |
| `case:the_first_and_the_last_time_at_a_place` | D | `first` and `last` are commands of `npkdebug`'s own. |
| `case:where_something_held` | D | The same. |
| `case:all_calls_of_a_function_are_listed` | D | `calls` is a command of `npkdebug`'s own. |
| `case:passes_are_counted_anew_behind_a_change_by_hand` | D | `calls` is a command of `npkdebug`'s own. |
| `case:where_the_recording_begins_a_place_is_passed_once` | D | `calls` is a command of `npkdebug`'s own. |
| `case:a_function_that_is_folded_in_has_calls_too` | D | The same. |
| `case:a_condition_that_cant_be_worked_out_counts_as_false` | D | The same. At a breakpoint both stop there. |
| `case:questions_need_a_recording` | D | All of these commands, without a recording. |
| `case:the_reason_of_a_signal_is_told` | D | `explain` is a command of `npkdebug`'s own. gdb tells of the signal and the line. |
| `case:where_nothing_is_wrong_nothing_is_said_to_be` | D | The same, where no signal came. |
| `case:threads_that_wait_for_each_other_are_named` | D | `info deadlocks` is a command of `npkdebug`'s own. In gdb it takes a look at each thread, and into the C library's data. |
| `case:a_page_that_was_opened_is_empty_in_a_file` | D | If the program opens such a page again (`MADV_GUARD_REMOVE`), it's empty in the file too, until something is written there. |
| `case:a_breakpoint_at_a_chosen_function` | C | A function such as `strlen` is chosen by a resolver. In a program that binds all its names at the start, the resolver has done that before gdb looks, so gdb waits for it in vain. `npkdebug` reads what was chosen from the program's own table. |
| `case:a_frame_that_goes_ends_frame_apply` | B | gdb goes on with another frame when the command let one go, and with `-c` it never ends. `npkdebug` ends there. |
| `case:a_breakpoint_at_a_register_stays` | A | gdb works out `break *$pc` anew whenever the program starts, and the breakpoint moves to wherever the register points then, into the dynamic linker. `npkdebug` keeps the address. Only one that's given by the names of functions moves along with these. |
| `case:a_breakpoint_by_a_name_waits_for_its_library` | C | At a new start gdb doesn't find the `puts` of `break *puts`, says so three times and switches the breakpoint off, though the library comes a moment later. `npkdebug` waits for it, as for `break puts`. |
| `case:a_step_goes_on_where_a_handler_says` | A | A step that meets a signal waits until the handler comes back to the same place. If the handler goes on elsewhere, as one for `SIGILL` does, gdb loses the step and the program runs to its end. `npkdebug` waits until the handler is done, wherever it goes on. |
| `case:a_value_at_the_entry_is_kept_in_front_of_a_jump` | C | If a function ends with a jump into a library, gdb gives up on the values that its parameters had at the entry. `npkdebug` has them from the caller. |
| `case:nitpick_names_are_whole` | C | gdb shows `npk.traps.third` as `npk.traps[third]`. It takes the names of all symbols for Ada's, so `main.cold` is `main[cold]` and `foo__bar` is `foo.bar` in C too. `npkdebug` shows each name as it's in the file. |
| `case:a_trap_of_nitpick_is_named_where_it_failed` | C | A program in Nitpick traps: gdb knows a function called `npk_trap`, and a number. With `catch trap`, `npkdebug` stops where it failed, names the error and shows the line (doc 04 §6). |
| `case:only_the_traps_that_somebody_asks_for_are_caught` | C | `catch trap OutOfBounds` lets others pass. |
| `case:nitpick_errors_have_names` | C | A program's own errors have names too, from its source, and `catch failsafe` stops where it begins to deal with one. |
| `case:lines_of_nitpick_are_known_near_places_that_can_fail` | C | Nitpick's compiler writes no debug information, so gdb sees no lines. `npkdebug` knows them near places that can fail, says `near`, and `break errors.npk:12` works. |
| `case:nitpick_steps_by_lines` | C | So do `step`, `next`, `finish` and `list`. |
| `case:a_function_of_nitpick_says_which_error_it_hands_on` | C | After `finish`, a function that failed says with which error, and `info error-chain` shows the places that it came through. |
| `case:names_of_nitpick_have_points` | C | For gdb `errors.middle` is a member of `errors`. |
| `case:a_line_may_fail_in_several_ways` | C | A division and a product in one line: only at the trap itself is it certain which of them failed. Later `info error-chain` leaves the name out. |
| `case:without_tables_nitpick_has_names_only` | C | Built with `-O2` a program has no lines, but its traps have names and `info error-chain` names the functions. |
| `case:a_goal_is_reached_in_the_child` | A | `advance` or `until`, and the program forks on the way: with `follow-fork-mode child`, gdb forgets where it was to stop, and the child runs on. `npkdebug` stops there. |
| `case:a_file_of_symbols_goes_by_its_short_name_too` | A | `remove-symbol-file` finds a file only by its name with all folders, though `add-symbol-file` was given a shorter one. |
| `case:nobody_can_go_on_after_vfork` | A | gdb's advice names `set set detach-on-fork`, which isn't a command. |
| `case:a_copy_is_nobodys_child` | A | gdb's checkpoint is a child of the program. So a program that waits for its children waits for ever, or gets a number that it never saw. `npkdebug`'s is a child of whoever started the program. |
| `case:a_copy_has_its_own_watched_values` | A | After `restart`, gdb compares a watched value with the one that the other copy had last. |
| `case:a_copy_is_named_by_its_number` | A | `restart x` takes gdb to checkpoint 0, whatever `x` is. |
| `case:copies_can_be_left_and_made_again` | B | `detach` with checkpoints, and then the program ends: gdb stops with an internal error. |
| `case:numbers_of_a_process_by_their_names` | A | `info proc stat` calls the priority "jiffies remaining in current time slice" and the number of threads "jiffies until next timeout", as Linux did long ago. Without a terminal, its group is shown as 18446744073709551615 instead of -1. |
| `case:a_place_that_was_switched_off_stays_off` | A | Of a breakpoint in two programs, one place is switched off. When the second program starts, gdb has it on again. |
| `case:all_programs_at_once` | A | With `schedule-multiple`, one program ends while another stops: about once in twelve times gdb says that it can't take its breakpoints out any more, and that nothing can go on. |
| `case:info_program_has_the_whole_address` | A | `info program` leaves out the upper half of the address when gdb was attached to the process. |
| `case:attach_says_why_it_was_refused` | A | gdb says "Inappropriate ioctl for device" instead of "Operation not permitted". |
| `case:a_function_that_jumped_on_still_goes_back` | A | `finish` in a function that was reached by a jump out of another one: gdb says that it goes back to where that other function's caller goes back to, and leaves out what it returned. `npkdebug` stops at the caller and shows the value. |
| `case:a_cast_of_an_array_keeps_what_is_in_it` | A | For gdb `(int [2])arr` is the bytes of the array's address, and `arr = arr` writes them into the program. `npkdebug` leaves the array what it is. |
| `case:a_cast_to_its_own_type_leaves_a_value_where_it_is` | A | `(int)here.x` and `(int)*&i` are places for gdb, if they're of this type already: they have an address, and something can be assigned to them. With `(int)i` it refuses both, and watches it one instruction at a time. `npkdebug` takes all of them for places. |
| `case:a_list_is_as_long_as_its_type_leaves_open` | C | gdb can't count the parts of `(int []){1, 2, 3}`, and takes `(int){5}` for an address. `npkdebug` does with both what C does. |
| `case:a_watched_variable_may_get_its_value_later` | A | gdb takes a watchpoint on a variable that has no value yet, and deletes it when the variable gets one. `npkdebug` waits for the value, and shows it. |
| `case:what_a_function_got_that_is_also_folded_in` | C | `n@entry` in a function that's called here and folded into its caller elsewhere: the call names a description of the function that has no address, so gdb says that no target is specified. `npkdebug` finds the function, and has the value that was given to it. |
| `case:each_file_may_have_a_function_of_its_own` | A | A program and its library both have a hidden function `own`. For `n@entry` in the library's, gdb takes the call for one of the program's, and refuses. The C library and the dynamic linker have many such pairs. |
| `case:a_condition_has_the_variables_of_its_breakpoint` | C | `break outer if n > 5`, and the compiler has folded `inner` in right where `outer` begins: gdb looks for the `n` of `inner`, finds no frame for it and stops each time, and it doesn't know `outer`'s own variables. `npkdebug` takes those of the function that the breakpoint is of. |
| `case:a_base_class_answers_for_itself` | A | `print gift.shop::Item::cost(2)` asks the base class. gdb calls the function of the derived one all the same, and leaves the object with the base's table: the program goes on with an object that has changed its class. `npkdebug` calls the one that was named, and changes nothing. |
| `case:an_object_is_called_like_a_function` | B | A lambda is an object that can be called. gdb can't call one, and `print lambda(3)` ends it with a segmentation fault. |
| `case:a_function_is_found_by_what_it_is_given` | C | gdb doesn't find a member template without its argument, `clerk.twice(4)`. For it `add(int, int)` is the last function called `add`, whatever it takes, and names of an `inline` namespace need that in front of them. |
| `case:a_class_goes_by_its_last_name_in_an_object` | D | `gift.Item::id_`, as the program itself may write it, is a syntax error for gdb unless all scopes are there. |
| `case:a_dynamic_cast_finds_the_whole_object` | A | gdb takes the address of the table for `dynamic_cast<void *>`, calls a virtual base ambiguous though there's only one, misses the way up over a base that isn't public, and refuses a reference. `npkdebug` finds what the program finds. |
| `case:a_virtual_base_is_where_the_table_says` | A | gdb looks for the virtual base of a reference in the bytes that it has, and shows an error. A pointer to such a base that's cast to the derived class stays where it was, instead of moving to where that begins. |
| `case:one_of_several_bases` | A | `deep.Virt::o`, and `o` belongs to a base of `Virt`: gdb shows what lies at that distance from the beginning of `Virt`, another member. |
| `case:an_object_becomes_a_number_as_its_class_says` | A | With an `operator long`, gdb still takes the first bytes of the object. |
| `case:a_number_stands_in_front_of_an_object` | D | `3 < with`, and there's an operator for it: gdb only looks at the left side. |
| `case:an_argument_of_a_template_goes_by_another_name` | C | gdb knows `Cache<std::string, Point>` in `break`, but not in an expression. |
| `case:a_step_ends_where_the_exception_is_caught` | A | `next` over a call that throws, and the exception is caught right here: gdb waits for the function to come back, and stops at another call of it, or never. `npkdebug` stops at the handler. |
| `case:a_function_may_be_left_by_an_exception` | A | The same with `finish`, `until` and `advance`: the function is left all the same, and that's where they end. |
| `case:functions_of_rust_give_back_two_numbers` | A | A small structure comes back in two registers, one for each number. gdb reads only the first, so `Point::new(5, 6)` is `{x: 5, y: 0}`, also after `finish`. |
| `case:arguments_of_rust_in_all_shapes` | A | gdb passes the arguments of a function in Rust by the rules of C. Two numbers in a structure get one register there and two here, and an array of 12 bytes goes by its address, so some functions compute with junk, and one crashes. |
| `case:elements_of_rust_lie_where_they_are` | A | `&shapes[1..3]` takes each second element from the wrong place, for gdb counts by the size of a variant. It also shows what stands behind an array for `numbers[3]`, and all of the array for `bytes[0]` if `bytes` is a reference to one. |
| `case:numbers_of_rust_stay_what_they_are` | A | `300.0 as u8` is 255 in Rust and 44 in gdb, and `-128i8` is 128 there. What gdb adds up has a type of C: `whatis byte + 100` is `int`. |
| `case:a_type_goes_by_the_variant_that_is_there` | A | `whatis shapes[1].0` gives the type of another variant's field. An enum that's assigned to keeps the number of the variant that it had, and so its new content isn't seen. |
| `case:names_of_rust_without_their_modules` | C | gdb wants whole paths, also for `break`, and doesn't know `crate::`. Its `break main` stops in front of the program's own `main`, where nothing is known of it. `npkdebug` finds what's there once, and prefers what belongs to the program over its libraries. |
| `case:methods_and_closures_of_rust_are_called` | D | gdb calls only functions that a type has by itself. |
| `case:rust_is_worked_out_without_a_program` | D | gdb needs a program that runs for `"abc"` or `Point {x: 1, y: 2}`, and knows neither tuples nor unions in expressions. |
| `case:texts_of_rust_can_be_compared` | D | `break … if name == "main"`: gdb can't compare texts of Rust. |
| `case:bytes_of_rust_with_numbers_in_them` | B | `b"\x00"` leads gdb to an internal error. |
| `case:rust_as_c_writes_it` | B | After `set language c`, gdb shows a `char` of Rust as four characters, reads on behind texts, and crashes over some. |
| `case:variables_of_rust_have_names` | C | `info variables` says `static u32;` and leaves out which one it is. |
| `case:a_view_of_ones_own` | D | A few lines of text say how a type is shown, and what its methods give without a call ([VIEWS.md](../../docs/VIEWS.md)). gdb needs a program in Python. |
| `case:containers_of_rust` | C | Without the scripts that come with Rust's compiler, gdb shows `Vec`, `String` and `HashMap` as they're made. |
| `case:containers_of_llvms_library` | C | The same with libc++, for which gdb has no printers. |
| `case:a_damaged_container_ends` | C | A list that comes back to itself fills 200 places in gdb, and of a length that can't be right it takes the lower half. `npkdebug` says what's wrong. |
| `case:what_an_any_holds` | B | gdb's printer for `std::any` fails if there's a pair in it. |
| `case:a_pair_in_an_optional` | A | `std::optional containing None`, says gdb of an `optional` with a pair. |
| `case:a_class_of_the_library_is_opened` | C | `ptype` shows only the name of a `std::vector<int>`, as `whatis` does, and nothing of what's in it. |
| `case:types_of_the_library_may_be_named_as_they_are_shown` | C | gdb says `std::vector<int>`, but knows it only as `std::vector<int, std::allocator<int> >`. |
| `case:a_span_has_methods` | D | `window.size()` and `window[1]` of a `std::span` can't be called when the compiler has folded them in. |
| `case:the_method_for_what_is_not_constant` | A | Of two methods `get()`, gdb takes the one for constant objects also where the object isn't. |
| `case:a_base_for_numbers_is_shown_wherever_it_is_asked_for` | A | In a script, `show radix` says nothing. |
| `case:a_letter_in_the_program_s_character_set` | C | With `set target-charset ISO-8859-1`, gdb knows `"é"` but not `'é'`, for it looks at how many bytes were typed. |
| `case:a_condition_may_call_the_function_that_it_stands_at` | B | `break leaf if leaf(n) == 4`: the call comes by the breakpoint, whose condition calls the function again, and so on. The same with `set dprintf-style call` in the function that prints. `npkdebug` lets such a call pass. |
| `case:members_without_a_name_are_explored` | B | `explore` fails at a member that has no name, and takes the rest of what a pipe holds for itself. |
| `case:variables_of_a_program_that_clang_has_split` | A | Clang says where an optimized variable is by addresses that count from a base. In a split unit gdb forgets to add it, so every such variable is `<optimized out>`. `npkdebug` shows them. |
| `case:lines_are_known_without_the_split_files` | A | If its `.dwo` files are missing, gdb knows no function and no line of a program in DWARF 5, and complains at each question. `npkdebug` warns once. The program itself still has its lines and its symbols, so breakpoints, steps and the stack work. |
| `case:macros_count_from_the_line_that_is_listed` | C | Without a program that runs, gdb's `print` takes the macros that count at the first line of the file that has code, and `info macro` and `macro expand` those at the line that `list` shows. In `npkdebug` all take the line that's listed. |
| `case:a_macro_may_name_another_one` | A | `#define SAME TWICE`: of `SAME(4)` gdb only makes `TWICE(4)`, and it doesn't join with `##` in a macro without parameters. `npkdebug` expands as C does. |
| `case:what_macro_define_made_is_known` | A | `info macro` doesn't find what `macro define` has made while the program stands where others are known, and tells of the program's macro of that name though the other one counts. |
| `case:a_complex_number_by_another_name` | B | `print (Wave)0`, where `Wave` is another name for `_Complex double`: gdb crashes. |
| `case:text_in_front_of_a_broken_character_is_whole` | A | `"abcd \305"` ends with half a character. gdb shows `"abcd", <incomplete sequence \305>` and loses the blank in front of it. |
| `case:a_bit_field_in_nine_bytes` | D | In a packed structure a field of 62 bits may lie in nine bytes, and gdb reads eight at most. |
| `case:a_structure_with_an_open_end_has_a_layout` | D | `ptype/o` of a structure that ends with `char text[]`: gdb says that it doesn't work with dynamic types. |
| `case:places_in_an_array_of_structures_count_from_its_element` | A | `ptype/o` shows the members of a structure in an array with places that count from its element. If another structure stands in front of it, gdb goes on with the last place there. |
| `case:a_function_without_rules_has_a_caller_at_its_end` | A | A function in assembly says nothing of its stack. gdb goes by its first instructions, and near its end, where it has given the room back, `bt` shows junk and `finish` fails. `npkdebug` looks ahead to the `ret`. |
| `case:the_end_of_a_function_that_has_aligned_its_stack` | A | A function that gives its stack another alignment ends with `leave; lea -8(%r10),%rsp; ret`. GCC's rules say that the caller's registers are kept at `%rbp` minus something, also behind the `leave`, where `%rbp` is the caller's own again. gdb believes them and reads the caller's registers out of the caller's frame. `npkdebug` sees that the place is outside of the function's frame, so the register has got its value back. |
| `case:steps_leave_no_trap_flag_in_what_the_program_has_pushed` | A | A debugger steps with the processor's trap flag. When the program pushes its flags at such a step, `pushf`, gdb leaves that one among them, and the program stops for it as soon as it takes them back. `npkdebug` takes it out again. |
| `case:a_program_sets_its_trap_flag_itself` | A | If a program traps itself, for its own handler, gdb takes that for its own step or ends the program with it, for a trap of gdb's in that handler has cost it the handler. |
| `case:a_trap_in_the_code_is_a_signal_for_the_program` | A | The same with an `int3` in the program: with `handle SIGTRAP nostop pass` its handler gets it. |
| `case:a_breakpoint_lies_on_a_trap_of_the_program` | A | The same where a breakpoint lies on that `int3`. Who steps over two of them in gdb gets to see an internal error. |
| `case:the_programs_own_traps_come_again` | A | The same in a recording. |
| `case:a_step_over_the_programs_own_trap_is_recorded` | A | The same, if it's recorded while it's stepped. |

**Small ones** that no case asks for are named in `ALLOWED` of `tests/talks.py`, each with its reason: gdb loses the sign of a `_Float16`, or a character in front of an incomplete one; it takes the bits around a bit field for its own when that's cast to a structure; it doesn't add up two `_Bool`. `print/a main` has the address of `main`, and gdb says that it can't be converted. A name that a variable of C and a class of C++ share means the class as soon as gdb has read the file with the class, and before that whichever comes first in the program; for npkdebug it's the class from the beginning. In a core file it finds the wide registers only if their area has a size that it knows: on processors with AMX, and on some of AMD's, it leaves them out or has no values, while `npkdebug` reads and writes where each part lies. Of `rwatch` for more than the processor can look after, npkdebug says so at once, and gdb when the program starts, which then can't go on. Of several functions with one name, gdb goes over them in the order of its own memory, and `npkdebug` by their addresses. `print x@entry` of a reference is what it led to when the function was called. A step into `memcpy`, with the C library's debug information at hand: gdb waits at the code that once chose the function, and the program runs to its end; `npkdebug` goes into the chosen one. gdb damages its own memory over some arrays larger than `max-value-size`. It takes a parameter of a folded function for unknown if a variable of the same name is, and `npkdebug` shows whichever is known. A field of a text or a slice of Rust can be asked for by its name. `remove-symbol-file` finds a file by the name that it was given. A breakpoint in a file that `add-symbol-file` brought waits for the memory there; gdb lists it as `<PENDING>`. A wrong number in the list of `multiple-symbols ask` is named as it was typed, and gdb takes two away from it. With `verbose on`, `npkdebug` names a file when it reads it, and gdb again when it only looks at it again. `source x.py` says that there's no Python. A function that's called stops at a breakpoint whose condition calls another one, and that takes too long: sometimes gdb ends there with an internal error. A number too large for a process is cut to 32 bits by `attach`, so 4294967297 is process 1; for `npkdebug` it's none. `\p`, `\f` and `\t` in an extended prompt know what a command shows too, and not the other attributes of gdb's objects in Python. Behind `struct` Tab offers only structures and behind a `$` only variables and registers, where gdb lists the linker's names as well. Of an object whose table has no symbol, gdb says so with a warning each time that it looks, and then shows it; `npkdebug` shows it. In C++, `1 && made().depth` is an error for gdb if `depth` is in a virtual base, and `npkdebug` works it out. With `whatis ((int (*)(int))0)(1)` gdb doesn't see a function.

**Over MI** (`DIFFERS` in `tests/mi.py`): `-interpreter-exec mi2` ends gdb itself, if it was begun with `-i=mi` (B). `-stack-select-frame 9` makes up a frame at address 9, and `-list-thread-groups i1 i2` finds neither (A). A structure in a container has no value, where npkdebug says `{...}` as anywhere else (A). Python's part of MI isn't there (`-var-set-visualizer`, `-enable-frame-filters` does nothing). On a processor with a shadow stack gdb has the register `pl3_ssp`, and npkdebug doesn't yet.

**Over DAP** (the lines with `!` in `tests/dap/*.talk`, and `WORDS` in `tests/dap.py`), where gdb:

- gives no list of variables at all if one of them can't be read, and none of a `std::map` or `std::set`. Of a `std::unordered_map` it shows the first key only. A union without a name is left out (A, C);
- calls every breakpoint pending up to the start, and begins a program that isn't there without a word (A, C);
- can't do `exceptionInfo`, `goto`, `restart`, data breakpoints and core files. A stop for a signal is called `signal` there, where the protocol has the word `exception` (C);
- refuses `evaluate`, `modules` and `variables` while the program goes on (C);
- leaves the folder out of a file's path in `disassemble`, gives fewer instructions than were asked for, and begins in the middle of one if `instructionOffset` is below 0 (A);
- puts the length of the whole word into `completions`, so the editor replaces too much. It wants 0 as the exit code of a program that was killed, and sends `process` with a word that the protocol doesn't have (A).

**At a terminal**, where a case can't go: gdb takes a comment behind `#` in assembly for instructions, and finds no numbers with their type in Rust, no comments inside of others, and hardly anything in Nitpick. There, source text has colours of its own (`tests/questions/own-colours.txt`, C and D). In `tests/terminal.py`: Ctrl-C that stops the program also ends a loop that would let it go on at once (D). gdb goes on in the loop, and there's no way out of it. When a program in the background stops while somebody types, the half typed line comes again below what's said, and gdb leaves the prompt empty until the next key (C).

**While a program goes on** (`tests/commands.py background`): if the debugger writes into a variable that it watches, gdb forgets what was there, and says `Old value = <unreadable>` at the next change (A).

**Letter E, without a case**, for the harness leaves these lines out or no case asks:

- `[Thread debugging using libthread_db enabled]` and the line behind it. There's no `libthread_db` here.
- `help`, `show version`, `show copying`, `show warranty`, `info record`, `maintenance`: words and numbers of our own.
- Without a program, gdb takes the machine for one of 32 bits. Here a `long` has 64.
- A comment behind blanks in `-ex '  # x'` is a comment; for gdb it's an empty command. Ctrl-C at the prompt begins a new line.
- `show python` and what else is `out` in the ledger.
- `demangle` leaves out the numbers that tell two crates of Rust with one name apart, and doesn't know the names of D.
- A type that `std::type_identity_t` hides goes by its own name in `ptype`, and namespaces that are only another name aren't listed by `info types`.

## 10. Messages

An error is one line on standard error, in plain words, with the name or address it's about. It has a code, which `--report` gives with it.

| Code | Severity | Meaning |
| :--- | :--- | :--- |
| `NPKDEBUG-CLI-001` | Error | unknown option, or one without its value |
| `NPKDEBUG-CLI-002` | Error | unknown command or setting, or a short name that isn't clear |
| `NPKDEBUG-CLI-003` | Error | a command of gdb that `npkdebug` leaves out, with what to do instead |
| `NPKDEBUG-CLI-004` | Error | wrong words behind a command |
| `NPKDEBUG-CLI-005` | Error | a command that isn't built yet, with its package |
| `NPKDEBUG-FILE-001` | Error | a file can't be read or written |
| `NPKDEBUG-FILE-002` | Error | it's no program, no core file, or not for this processor |
| `NPKDEBUG-FILE-003` | Warning | debug information in another file isn't there, or doesn't fit |
| `NPKDEBUG-FILE-004` | Warning | the source is newer than the program |
| `NPKDEBUG-DWARF-001` | Warning | a unit is damaged from a certain place on |
| `NPKDEBUG-DWARF-002` | Warning | an unknown form or version |
| `NPKDEBUG-DWARF-003` | Error | the description of a value's place is wrong, or needs what isn't there |
| `NPKDEBUG-NAME-001` | Error | no such name here |
| `NPKDEBUG-NAME-002` | Error | no such line, file, function or type |
| `NPKDEBUG-EXPR-001` | Error | the text isn't an expression |
| `NPKDEBUG-EXPR-002` | Error | the types don't go together |
| `NPKDEBUG-EXPR-003` | Error | nothing to assign to, or no address to take |
| `NPKDEBUG-EXPR-004` | Error | division by zero |
| `NPKDEBUG-RUN-001` | Error | there's no program, or it isn't running |
| `NPKDEBUG-RUN-002` | Error | it can't be started, with the kernel's reason |
| `NPKDEBUG-RUN-003` | Error | it can't be attached to, with what to do about `ptrace_scope` |
| `NPKDEBUG-RUN-004` | Error | memory can't be read or written |
| `NPKDEBUG-RUN-005` | Error | no register for that, or it can't be set |
| `NPKDEBUG-RUN-006` | Error | a function called in the program stopped or died |
| `NPKDEBUG-STOP-001` | Error | no such breakpoint, or none at this place |
| `NPKDEBUG-STOP-002` | Error | a condition can't be worked out |
| `NPKDEBUG-STOP-003` | Error | the processor can't watch that, or not so much |
| `NPKDEBUG-LINK-001` | Error | the remote doesn't answer, or not as the protocol says |
| `NPKDEBUG-TAPE-001` | Error | nothing is recorded |
| `NPKDEBUG-TAPE-002` | Error | the program does something that can't be recorded, by name |
| `NPKDEBUG-TAPE-003` | Fatal | playing went another way than the recording |

## 11. The ledger

[`commands.tsv`](./commands.tsv) has every command and setting that `help all` of gdb 17.1 lists, 1,622 of them, with the package that brings it or the reason why it's left out. 1,105 are brought and 517 are left out: 359 about gdb's insides, 91 for other processors and languages, 51 for Python or Guile, and 16 old ones.

`tests/check_plan.py` compares it with gdb. A command that's `out` answers with `NPKDEBUG-CLI-003`, and one whose package isn't done with `NPKDEBUG-CLI-005`. So nobody wonders whether a word was misspelt.
