# 06 — `npkdebug` Work Plan (58 Work Packages, 10 Stages, 24 Gates, 11 Checkpoints)

> **Whoever builds starts here.** Find the first package in §3 whose state is `open` and whose *After* column is all `done`, read its card in [doc 07](./07-WORK-PACKAGE-CARDS.md), and follow §5. One package is one branch, one pull request and one merge. Two that need each other may share them.

## 1. Stages

- **Stage 0 (`WP-00`)**: the plan, the pinned tools, CI, the cases with gdb's answers, and a tracer in Nitpick that shows that it can be done. All of it is there before any debugger is.
- **Stage 1 (`WP-01`..`WP-05`)**: contracts, system calls, a live program, and **the thin path**: `src/npkdebug.npk` starts a program, stops at a function, shows the stack and registers, and goes on. Proofs and planted faults begin.
- **Stage 2 (`WP-06`..`WP-14`)**: the language of commands, and everything that's read from files: symbols, DWARF, the index, lines, types, where values are.
- **Stage 3 (`WP-15`..`WP-19`)**: values, expressions, memory, calls into the program.
- **Stage 4 (`WP-20`..`WP-23`)**: instructions and the stack.
- **Stage 5 (`WP-24`..`WP-31`)**: control: breakpoints, steps, watching, signals, libraries, threads, processes, core files. From here on `npkdebug` can stand in for gdb in daily work on C programs.
- **Stage 6 (`WP-32`..`WP-36`)**: C++, Rust, Nitpick, the suite, views.
- **Stage 7 (`WP-37`..`WP-42`)**: scripts, MI, DAP, the full screen, remote on both sides.
- **Stage 8 (`WP-43`..`WP-51`)**: what gdb can't do: made code, the tape, going back, questions, `explain`. All cases pass.
- **Stage 9 (`WP-52`..`WP-54`)**: speed, real programs, the user's documents.
- **Stage 10 (`WP-55`..`WP-57`)**: the ladder, and version 0.1.0.

## 2. Checkpoints

A checkpoint is where work can stop for any length of time: `main` has everything, CI is green on it, the documents describe what there is, and the next one to work needs nothing but this repository. §5.5 says what's done at each.

| | After | What there is then | State |
| :---: | :--- | :--- | :---: |
| **CP-0** | `WP-00` | the plan, CI, 403 cases that hold for gdb, a tracer in Nitpick | `done` |
| **CP-1** | `WP-05` | the thin path: break, run, backtrace, registers, continue | `done` |
| **CP-2** | `WP-14` | a program's names, lines and types are known, and `list`, `ptype` and `info` answer | `open` |
| **CP-3** | `WP-19` | `print` and `x` in full | `open` |
| **CP-4** | `WP-23` | instructions, and the stack through any code | `open` |
| **CP-5** | `WP-31` | `npkdebug` replaces gdb in daily work on C programs; tag `v0.0.5` | `open` |
| **CP-6** | `WP-36` | C++, Rust and Nitpick; tag `v0.0.6` | `open` |
| **CP-7** | `WP-42` | scripts, editors, remote; tag `v0.0.7` | `open` |
| **CP-8** | `WP-51` | made code, the tape and going back; every case passes; tag `v0.0.8` | `open` |
| **CP-9** | `WP-54` | measured, tried on real programs, and documented | `open` |
| **CP-10** | `WP-57` | the ladder; version 0.1.0 | `open` |

## 3. Work packages

Each file belongs to one package. Another package may change it as far as its own card needs, but not its port. State is `open` or `done`, and changes in the pull request of the package itself. *After* names the packages that have to be `done` before.

| WP | Stage | State | Owned Paths | Ports (`Consumed -> Provided`) | After | Gates |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `WP-00` | 0 | `done` | `scripts/pins.sh`, `scripts/toolchain.sh`, `scripts/build.sh`, `scripts/verify_all.sh`, `tests/tools.toml`, `tests/seed/`, `tests/at01_seed.sh`, `tests/at02_nikos.sh`, `tests/at05_tracer.sh`, `tests/cases/`, `tests/programs/`, `tests/check_plan.py`, `docs/TESTING.md`, `.github/` | `NONE -> NONE` | none | `AT-01`, `AT-02`, `AT-03`, `AT-04`, `AT-05` |
| `WP-01` | 1 | `done` | `src/contracts/handles.npk`, `src/contracts/x64_spec.npk`, `src/contracts/dwarf_spec.npk`, `src/contracts/elf_spec.npk`, `src/contracts/linux_spec.npk`, `src/contracts/rows.npk`, `src/contracts/diag_catalog.npk`, `src/contracts/session.npk`, `tests/contracts/` | `NONE -> PORT-01, PORT-02` | `WP-00` | `AT-01`, `AT-02`, `AT-06` |
| `WP-02` | 1 | `done` | `src/io/calls.npk`, `src/io/block.npk`, `src/io/errors.npk`, `src/io/region.npk`, `src/io/bytes.npk`, `src/io/names.npk`, `src/io/text.npk`, `src/io/paths.npk`, `tests/units/` | `PORT-01, PORT-02 -> PORT-03` | `WP-01` | `AT-07` |
| `WP-03` | 1 | `done` | `src/target/target.npk`, `src/live/start.npk`, `src/live/trace.npk`, `src/live/wait.npk`, `src/live/registers.npk`, `src/live/memory.npk`, `src/live/traps.npk`, `src/live/processor.npk` | `PORT-01, PORT-02, PORT-03 -> PORT-04` | `WP-02` | `AT-07` |
| `WP-04` | 1 | `done` | `src/npkdebug.npk`, `src/driver/cli.npk`, `tests/cases/pending.txt` | `PORT-02, PORT-04 -> NONE` | `WP-03` | `AT-08` |
| `WP-05` | 1 | `done` | `tests/proofs.py`, `tests/planted.py`, `scripts/z3.sh`, `docs/FINDINGS.md` | `PORT-01 -> NONE` | `WP-04` | `AT-09`, `AT-10` |
| `WP-06` | 2 | `done` | `src/cmd/table.npk`, `src/cmd/interp.npk`, `src/cmd/settings.npk`, `src/cmd/gdb_names.npk`, `src/cmd/help.npk`, `src/cmd/help_texts.npk`, `src/cmd/plain.npk`, `src/cmd/running.npk`, `src/cmd/input.npk`, `src/cmd/typed.npk`, `src/cmd/complete.npk`, `src/cmd/line_editor.npk`, `src/cmd/terminal.npk`, `scripts/gen_commands.py`, `tests/commands.py`, `tests/terminal.py`, `tests/views.py` | `PORT-02, PORT-03 -> PORT-13` | `WP-05` | `AT-04`, `AT-08` |
| `WP-07` | 2 | `done` | `src/image/image.npk`, `src/image/elf.npk`, `src/image/symbols.npk`, `src/image/jumps.npk`, `src/image/separate.npk`, `src/image/xz.npk`, `src/io/inflate.npk`, `src/io/zstd.npk`, `src/io/words.npk`, `src/cmd/files.npk`, `tests/symbols.py` | `PORT-03, PORT-13 -> PORT-05` | `WP-06` | `AT-07`, `AT-08` |
| `WP-08` | 2 | `done` | `src/dwarf/units.npk`, `src/dwarf/forms.npk`, `src/dwarf/entries.npk`, `src/dwarf/ranges.npk` | `PORT-01, PORT-05 -> NONE` | `WP-07` | `AT-07` |
| `WP-09` | 2 | `done` | `src/dwarf/index.npk`, `src/dwarf/index_threads.npk` | `PORT-05 -> PORT-06` | `WP-08` | `AT-07`, `AT-08` |
| `WP-10` | 2 | `done` | `src/dwarf/lines.npk`, `src/source/files.npk`, `src/source/spots.npk`, `src/source/list.npk`, `src/base/pattern.npk` | `PORT-06, PORT-13 -> NONE` | `WP-09` | `AT-08` |
| `WP-11` | 2 | `open` | `src/dwarf/types.npk`, `src/dwarf/type_store.npk`, `src/value/print_type.npk`, `src/value/layout.npk` | `PORT-06, PORT-13 -> NONE` | `WP-09` | `AT-08` |
| `WP-12` | 2 | `open` | `src/dwarf/scopes.npk`, `src/dwarf/places.npk`, `src/dwarf/placed.npk`, `src/dwarf/describe.npk`, `src/expr/scene.npk`, `src/cmd/names.npk` | `PORT-04, PORT-06 -> PORT-07` | `WP-10`, `WP-11` | `AT-07`, `AT-08` |
| `WP-13` | 2 | `open` | `src/dwarf/split.npk`, `scripts/packers.sh`, `src/dwarf/macros.npk`, `src/expr/macro_expand.npk`, `src/cmd/macro_commands.npk` | `PORT-06 -> NONE` | `WP-12` | `AT-08` |
| `WP-14` | 2 | `open` | `tests/dwarf.py`, `tests/type_maker.py`, `tests/malformed.py` | `PORT-06, PORT-07 -> NONE` | `WP-13` | `AT-11`, `AT-12` |
| `WP-15` | 3 | `open` | `src/value/value.npk`, `src/value/value_store.npk`, `src/value/print_value.npk`, `src/value/floats.npk`, `src/value/register_value.npk`, `src/cmd/values.npk`, `src/cmd/printing.npk`, `tests/talks.py` | `PORT-07, PORT-13 -> PORT-08` | `WP-14` | `AT-07`, `AT-08` |
| `WP-16` | 3 | `open` | `src/expr/tree.npk`, `src/expr/parser.npk` | `PORT-06 -> NONE` | `WP-14` | `AT-07` |
| `WP-17` | 3 | `open` | `src/expr/eval.npk`, `src/value/arith.npk`, `src/expr/helpers.npk` | `PORT-04, PORT-08 -> PORT-09` | `WP-15`, `WP-16` | `AT-08` |
| `WP-18` | 3 | `open` | `src/cmd/examine.npk`, `src/cmd/display.npk`, `src/cmd/find.npk`, `src/cmd/dump.npk`, `src/cmd/regions.npk` | `PORT-04, PORT-09 -> NONE` | `WP-17` | `AT-08` |
| `WP-19` | 3 | `open` | `src/expr/call.npk`, `src/value/abi.npk`, `tests/calls.py` | `PORT-04, PORT-09 -> NONE` | `WP-17` | `AT-08` |
| `WP-20` | 4 | `open` | `src/insn/decode.npk`, `src/insn/table.npk`, `src/cmd/registers.npk`, `scripts/gen_insns.py` | `PORT-01 -> PORT-10` | `WP-05` | `AT-07` |
| `WP-21` | 4 | `open` | `src/insn/insn_text.npk`, `src/cmd/disassemble.npk`, `tests/insns.py` | `PORT-10, PORT-13 -> NONE` | `WP-10`, `WP-20` | `AT-08`, `AT-13` |
| `WP-22` | 4 | `open` | `src/stack/rules.npk`, `src/stack/rules_store.npk`, `tests/unwind.py` | `PORT-04, PORT-05, PORT-10 -> NONE` | `WP-14`, `WP-20` | `AT-14` |
| `WP-23` | 4 | `open` | `src/stack/frames.npk`, `src/stack/frame_store.npk`, `src/cmd/framing.npk` | `PORT-07, PORT-08 -> PORT-11` | `WP-17`, `WP-22` | `AT-08` |
| `WP-24` | 5 | `open` | `src/run/stops.npk`, `src/run/prologue.npk`, `src/run/run_store.npk`, `src/run/going.npk`, `src/cmd/breaks.npk`, `src/cmd/going_commands.npk` | `PORT-04, PORT-06, PORT-09 -> PORT-12` | `WP-21`, `WP-23` | `AT-08` |
| `WP-25` | 5 | `open` | `src/run/steps.npk`, `src/run/skip.npk`, `src/cmd/stepping.npk` | `PORT-10, PORT-11, PORT-12 -> NONE` | `WP-19`, `WP-24` | `AT-08` |
| `WP-26` | 5 | `open` | `src/run/watched.npk`, `tests/questions/` | `PORT-09, PORT-12 -> NONE` | `WP-24` | `AT-08` |
| `WP-27` | 5 | `open` | `src/live/signals.npk`, `src/live/signal_names.npk`, `src/live/syscall_names.npk`, `src/value/signal_value.npk`, `scripts/gen_signals.py`, `scripts/gen_syscalls.py` | `PORT-12 -> NONE` | `WP-25`, `WP-26` | `AT-08` |
| `WP-28` | 5 | `open` | `src/live/libraries.npk`, `src/image/probes.npk`, `src/cmd/probing.npk` | `PORT-05, PORT-12 -> NONE` | `WP-25` | `AT-08` |
| `WP-29` | 5 | `open` | `src/live/thread_local.npk`, `src/cmd/threads.npk` | `PORT-11, PORT-12 -> NONE` | `WP-27`, `WP-28` | `AT-08` |
| `WP-30` | 5 | `open` | `src/run/spaces.npk`, `src/run/forks.npk`, `src/run/checkpoints.npk`, `src/live/attach.npk`, `src/cmd/inferiors.npk`, `src/cmd/proc.npk`, `tests/stress.py` | `PORT-12 -> NONE` | `WP-29` | `AT-08`, `AT-16` |
| `WP-31` | 5 | `open` | `src/target/core.npk`, `src/target/core_out.npk`, `src/cmd/cores.npk`, `src/value/printable.npk`, `scripts/gen_printable.py`, `tests/diff_gdb.py` | `PORT-04, PORT-11 -> NONE` | `WP-30` | `AT-08`, `AT-15` |
| `WP-32` | 6 | `open` | `src/lang/cpp.npk`, `src/lang/cpp_names.npk`, `src/lang/cpp_types.npk`, `src/lang/cpp_scope.npk`, `src/lang/cpp_casts.npk`, `src/lang/name_store.npk`, `src/lang/canonical.npk`, `src/lang/signatures.npk`, `src/lang/overloads.npk`, `src/lang/exceptions.npk`, `src/lang/language.npk`, `src/cmd/complete_names.npk`, `src/lang/demangle.npk`, `src/lang/mangled_name.npk`, `src/lang/rust_name.npk` | `PORT-08, PORT-09, PORT-12 -> NONE` | `WP-31` | `AT-08` |
| `WP-33` | 6 | `open` | `src/lang/rust.npk`, `src/lang/rust_expr.npk`, `src/lang/rust_work.npk`, `src/lang/rust_call.npk`, `scripts/rustc.sh` | `PORT-08, PORT-09 -> NONE` | `WP-32` | `AT-08` |
| `WP-34` | 6 | `open` | `src/lang/npk.npk`, `src/lang/npk_store.npk`, `src/lang/npk_errors.npk`, `scripts/gen_npk_errors.py` | `PORT-05, PORT-08, PORT-12 -> NONE` | `WP-31` | `AT-08` |
| `WP-35` | 6 | `open` | `tests/suite.py`, `scripts/suite.sh` | `PORT-06 -> NONE` | `WP-31` | `AT-15` |
| `WP-36` | 6 | `open` | `src/view/*`, `scripts/gen_views.py`, `scripts/clangxx.sh`, `src/cmd/viewing.npk`, `src/cmd/exploring.npk`, `src/lang/short_names.npk`, `docs/VIEWS.md` | `PORT-08, PORT-09 -> NONE` | `WP-33`, `WP-34` | `AT-08` |
| `WP-37` | 7 | `open` | `src/cmd/script.npk`, `src/cmd/logging.npk`, `src/cmd/beginning.npk`, `src/cmd/inside.npk`, `src/live/foreground.npk`, `src/live/interrupts.npk`, `src/cmd/prompts.npk`, `src/value/charset.npk`, `src/value/charset_tables.npk`, `scripts/gen_charsets.py`, `tests/scripts/` | `PORT-09, PORT-13 -> NONE` | `WP-31` | `AT-08` |
| `WP-38` | 7 | `open` | `src/front/mi.npk`, `src/front/mi_variables.npk`, `src/front/mi_breaks.npk`, `src/front/mi_stack.npk`, `src/front/mi_data.npk`, `src/front/mi_files.npk`, `src/front/mi_rows.npk`, `src/front/records.npk`, `src/front/events.npk`, `src/front/front_store.npk`, `tests/mi.py`, `tests/mi/` | `PORT-13 -> NONE` | `WP-37` | `AT-17` |
| `WP-39` | 7 | `open` | `src/front/json.npk`, `src/front/dap.npk`, `src/front/dap_breaks.npk`, `src/front/dap_data.npk`, `src/front/dap_events.npk`, `src/front/dap_values.npk`, `src/front/adapter_store.npk`, `tests/dap/` | `PORT-13 -> NONE` | `WP-37` | `AT-18` |
| `WP-40` | 7 | `open` | `src/front/screen.npk`, `src/front/windows.npk`, `src/front/colours.npk`, `src/front/highlight.npk` | `PORT-13 -> NONE` | `WP-37` | `AT-07` |
| `WP-41` | 7 | `open` | `src/target/remote.npk`, `src/target/packets.npk`, `src/target/remote_files.npk`, `tests/remote.py` | `PORT-04 -> NONE` | `WP-37` | `AT-19` |
| `WP-42` | 7 | `open` | `src/target/serve.npk` | `PORT-04, PORT-12 -> NONE` | `WP-41` | `AT-19` |
| `WP-43` | 8 | `open` | `src/made/made_store.npk`, `src/made/page.npk`, `src/made/bytes.npk`, `src/made/moved.npk`, `tests/made.py` | `PORT-04, PORT-10 -> NONE` | `WP-31` | `AT-09`, `AT-20` |
| `WP-44` | 8 | `open` | `src/made/gates.npk`, `src/made/condition.npk`, `src/made/places.npk` | `PORT-09, PORT-12 -> NONE` | `WP-43` | `AT-08`, `AT-20` |
| `WP-45` | 8 | `open` | `src/made/ring.npk`, `src/cmd/trace.npk` | `PORT-12, PORT-13 -> NONE` | `WP-44` | `AT-20` |
| `WP-46` | 8 | `open` | `src/tape/tape_store.npk`, `src/tape/recorder.npk`, `src/tape/call_table.npk`, `src/tape/inputs.npk`, `src/tape/handling.npk`, `src/tape/changes.npk`, `src/tape/task.npk`, `src/tape/held.npk`, `tests/tape.py` | `PORT-04, PORT-12 -> NONE` | `WP-43` | `AT-21` |
| `WP-47` | 8 | `open` | `src/tape/player.npk`, `src/tape/place.npk`, `src/tape/format.npk`, `src/tape/restored.npk`, `src/cmd/tape_commands.npk` | `PORT-04, PORT-12 -> PORT-14` | `WP-46` | `AT-21` |
| `WP-48` | 8 | `open` | `src/tape/trail.npk`, `src/run/back.npk` | `PORT-11, PORT-14 -> NONE` | `WP-47` | `AT-08`, `AT-21` |
| `WP-49` | 8 | `open` | `src/tape/questions.npk`, `tests/logged.py` | `PORT-09, PORT-14 -> NONE` | `WP-48` | `AT-21` |
| `WP-50` | 8 | `open` | `src/explain/origin.npk`, `src/explain/before.npk`, `src/explain/fault.npk`, `src/explain/reasons.npk`, `src/explain/stack_notes.npk`, `src/explain/sanitizers.npk`, `src/explain/written.npk`, `src/explain/locks.npk`, `src/explain/words.npk`, `src/explain/report.npk`, `docs/report.schema.json`, `tests/explain.py`, `tests/explain/`, `tests/schema.py` | `PORT-10, PORT-11, PORT-14 -> NONE` | `WP-34`, `WP-39`, `WP-49` | `AT-23` |
| `WP-51` | 8 | `open` | `src/live/wide_watch.npk` | `PORT-12 -> NONE` | `WP-36`, `WP-38`, `WP-40`, `WP-42`, `WP-45`, `WP-50` | `AT-08`, `AT-20` |
| `WP-52` | 9 | `open` | `tests/speed.py`, `docs/PERFORMANCE.md` | `PORT-06, PORT-14 -> NONE` | `WP-35`, `WP-51` | `AT-22` |
| `WP-53` | 9 | `open` | `tests/real.py` | `PORT-11 -> NONE` | `WP-52` | `AT-11`, `AT-14` |
| `WP-54` | 9 | `open` | `docs/MANUAL.md`, `docs/COMMANDS.md`, `docs/DIFFERENCES.md`, `docs/DIAGNOSTICS.md`, `docs/ARCHITECTURE.md`, `tests/check_docs.py` | `NONE -> NONE` | `WP-53` | `AT-04` |
| `WP-55` | 10 | `open` | `tests/trophies/tools.py`, `tests/trophies/pins.toml`, `tests/trophies/rung1_itself.py`, `tests/trophies/rung2_suite.py`, `tests/trophies/rung3_programs.py` | `NONE -> NONE` | `WP-54` | `AT-24` |
| `WP-56` | 10 | `open` | `tests/trophies/rung4_large.py`, `tests/trophies/rung5_kernel.py`, `tests/trophies/rung6_back.py` | `NONE -> NONE` | `WP-55` | `AT-24` |
| `WP-57` | 10 | `open` | `CHANGELOG.md` | `NONE -> NONE` | `WP-56` | all |

**What can go side by side.** After CP-1: `WP-20` beside all of Stage 2. After `WP-09`: `WP-10` and `WP-11`. After CP-2: `WP-15` and `WP-16`, and `WP-22` as soon as `WP-20` is there. After `WP-24`: `WP-25` and `WP-26`. After CP-5 three groups touch no common file: languages (`WP-32` to `WP-36`), interfaces (`WP-37` to `WP-42`), and made code with the tape (`WP-43` to `WP-49`). All else is a chain. Who works alone goes by the numbers.

## 4. Gates

*Name* is what `scripts/verify_all.sh` calls it. *From* is the package that adds it.

| Gate | Name | From | Passes when | Where the answer comes from |
| :--- | :--- | :---: | :--- | :--- |
| `AT-01` | `seed` | `WP-00` | the seed, built at `-O0` and `-O2` with the pinned tools, prints its line and exits 0 | the text in the fixture |
| `AT-02` | `nikos` | `WP-00` | NIKOS finds nothing in the arithmetic of the seed. Not in CI | its own reasoning |
| `AT-03` | `cases-gdb`, `cases-dirty`, `self-test` | `WP-00` | each case holds for gdb, but where it says otherwise, also with junk on the stack; the cases notice 15 faulty debuggers | gdb, thinking |
| `AT-04` | `plan` | `WP-00` | documents, ledger, cases and scripts agree. From `WP-54` also `docs`: commands, settings, codes, examples | each other, gdb |
| `AT-05` | `tracer` | `WP-00` | a small tracer in Nitpick counts how often a program comes by a place, and lets one go | by hand |
| `AT-06` | `contracts` | `WP-01` | the numbers of the contracts are those of the C headers, of gdb, of `llvm-dwarfdump`, `readelf` and `objdump`, and of the processor; the session begins empty | these |
| `AT-07` | `units` | `WP-02` | the parts of the program that can be called alone do what their tables say, at `-O0` and `-O2` | by hand |
| `AT-08` | `cases`, `cases-O0`, `commands`, `terminal`, `symbols` | `WP-04` | the cases hold for `npkdebug`, but those of `pending.txt`, which must fail. Commands, settings and errors have the same words, the same keys leave the same screen, and addresses in 23 programs have the same names | doc 05 §2, gdb |
| `AT-09` | `proofs` | `WP-05` | Z3 decides the contracts of doc 05 §8, and refuses each changed one | Z3 |
| `AT-10` | `planted` | `WP-05` | a gate finds each planted fault. In CI only some of them, one or two for each part | the list |
| `AT-11` | `dwarf` | `WP-14` | doc 05 §3 | `llvm-dwarfdump`, `readelf` |
| `AT-12` | `malformed` | `WP-14` | doc 05 §5 | the rules there |
| `AT-13` | `insns` | `WP-21` | doc 05 §3 | `llvm-objdump`, gdb |
| `AT-14` | `unwind` | `WP-22` | doc 05 §3 | a shadow stack |
| `AT-15` | `talks`, `suite` | `WP-31` | doc 05 §4. From `WP-35` also what npkcee, npkasm and npkld make | gdb |
| `AT-16` | `stress` | `WP-30` | doc 05 §6 | what the programs count themselves |
| `AT-17` | `mi` | `WP-38` | the talks over MI hold | gdb |
| `AT-18` | `dap` | `WP-39` | the talks over DAP hold, and every message fits the protocol's schema | gdb, the schema |
| `AT-19` | `remote` | `WP-41` | the same cases over `--serve`, from `npkdebug` and from gdb; a talk with QEMU | the cases |
| `AT-20` | `made` | `WP-43` | every form of instruction does the same after it was moved; conditions stop at the same passes as an ordinary trap | the processor, `npkdebug` without made code |
| `AT-21` | `tape`, `logged` | `WP-46` | doc 05 §9 | the program itself |
| `AT-22` | `speed` | `WP-52` | doc 05 §7. Alone, so that nothing disturbs the clock | gdb beside it |
| `AT-23` | `explain` | `WP-50` | 136 programs that fail in known ways: the cause is named, also from a core file. The report fits its schema | by hand |
| `AT-24` | `rung1` to `rung6` | `WP-55` | doc 05 §10. Rungs 1 to 3 in CI | gdb, the programs' own tests |

## 5. The routine

### 5.1 Begin

1. `git switch main && git pull`, then `scripts/verify_all.sh --quick`. It has to be green before anything is changed. If it isn't, that's the first thing to repair.
2. Pick the package (top of this page) and read its card, then all that the card says to read.
3. `git switch -c wp-NN-words`, with the number and two or three words.

### 5.2 Build

1. **Tests first.** Write or name the tests of the card, and see each fail for the reason that you expect. For cases: take them off `pending.txt`. A command that has no case yet gets one, recorded from gdb with `tests/cases/run.py --record` and read line by line.
2. Write the smallest thing that makes them pass, then the next. Commit when a step of the card works. The subject says what's different for a user or a reader, not which file.
3. Follow the rules of [AGENTS.md](../../AGENTS.md) for the language.
4. While working: the one gate, or `tests/cases/run.py WORD`. Before each push: `scripts/verify_all.sh --quick`.

### 5.3 Repair

A fault that turns up, wherever it comes from, gets a **case that fails** before it gets a repair. The case goes to `tests/cases` if a user could see it, else to the gate that should have found it. The message of the commit names the case. If the fault is in a package that's `done`, it gets a pull request of its own, before the package at hand goes on.

A fault of the compiler goes to `docs/FINDINGS.md` with the smallest program that shows it. Work around it, with a comment that names the entry.

### 5.4 End

A package is done when all of these hold. Copy the list into the pull request and tick it.

- [ ] Every *Done when* of the card holds.
- [ ] `scripts/verify_all.sh` is green here, with `nikos`; what was left out is named.
- [ ] A new gate is in `scripts/verify_all.sh`, in §4, in docs/TESTING.md, and in the workflow unless it can't run there. It has been red on GitHub for a planted fault, on a draft that's closed, and the pull request links that run.
- [ ] At least five planted faults for new code are in `tests/planted.py`, and each is found. (From `WP-05`.)
- [ ] The commands that the ledger gives to this package work, or their row says something else now.
- [ ] The documents say what is, not what was: the specification if something is other than planned, README.md, docs/.
- [ ] The state in §3 is `done`, and what the next one should know is on the card under *As built*.

Then: push, open the pull request, wait for CI. **Merge only when it's green**, with a merge commit, and delete the branch. After the merge, see CI green on `main` too.

### 5.5 At a checkpoint

In the pull request of its last package, or in one of its own right after it:

1. All of `scripts/verify_all.sh`, and `tests/planted.py` for all faults.
2. Read README.md, docs/ and this plan as somebody who has never seen the project, and repair what's wrong or old.
3. Set the state in §2 to `done`.
4. After the merge: set the description and topics of the repository to what's true then (§6), and set the tag if §2 names one.
5. Stop, and tell the owner what there is, what was left out and what comes next. Go on when they say so.

### 5.6 When to stop and ask

Ask the owner before you: add a difference to doc 02 §9 when it isn't clear that one of the letters A to E fits; change a port that's `done`; change the expected answer of a case other than to what gdb says; move a command in the ledger to `out`; change a pin; make a limit of doc 05 §7 softer; leave out a gate; or make anything public beyond this repository's branches, pull requests, tags, description and topics. **The other repositories are only read.** What they should change is written down in §8.

## 6. Description and topics on GitHub

They say what there is, not what's planned.

| From | Description | Topics |
| :---: | :--- | :--- |
| CP-0 | Debugger for Linux programs, in Nitpick, with the commands of gdb. In development: the plan, the tests and CI are there, the program isn't yet. | `debugger`, `gdb`, `dwarf`, `ptrace`, `nitpick`, `linux`, `x86-64`, `developer-tools` |
| CP-3 | Debugger for Linux programs, in Nitpick, with the commands of gdb. In development: reads debug information and shows values, controls little yet. | the same |
| CP-5 | Debugger in Nitpick for C programs on Linux: the commands and answers of gdb, in one static file. In development. | and `elf`, `toolchain` |
| CP-7 | Debugger in Nitpick for C, C++, Rust and Nitpick on Linux: the commands and answers of gdb, MI and DAP, in one static file. | and `dap` |
| CP-8 | Debugger in Nitpick for C, C++, Rust and Nitpick on Linux: knows gdb's commands, goes back in time, and explains crashes. | and `reverse-debugging`, `record-replay` |

```bash
gh repo edit shaglama/npkdebug --description "…" --add-topic elf,toolchain
```

## 7. Open points

What nobody has tried or decided yet. Whoever settles one moves it to the specification, with a case.

| | Question | Settled by | Until then |
| :---: | :--- | :---: | :--- |
| 1 | Programs of 32 bits (`i386`, `x32`): are they worth a second set of registers and rules? | the owner, after 0.1.0 | refused by name |
| 2 | Other processors, AArch64 above all. Nitpick itself makes x86-64 only | the owner, after 0.1.0 | refused by name |
| 3 | A signal that comes while a program computes without a system call is found again by its address and registers (doc 04 §3). Is a counted trap in made code quick and safe enough, for an address that's passed very often? | `WP-43` | it's found, and may take long |
| 5 | Should `sudo` and the like work below `npkdebug`? The runtime's `NO_NEW_PRIVS` rules it out | §8 | it doesn't, and the manual says so |

## 8. For the sisters

Nothing here is done from this repository. It's a list for their own plans.

- **`nitpick`** (the compiler), in the order of what it would bring:
  1. DWARF from `npkc`, lines first, then functions with their arguments, then types. LLVM does the rest. Until then no debugger can show a line of an optimized Nitpick program, or a single variable.
  2. The tables `npk.site.lines` and `npk.site.paths` kept through `-O2` (`llvm.compiler.used`).
  3. A way for a program to name a kernel's error, or to read its number. `ESRCH`, `EPERM`, `EIO` and `EBUSY` mean different things to a tracer.
  4. A word in the block of `clone_exec` that leaves `PDEATHSIG` and `NO_NEW_PRIVS` out. A debugger, a shell and a build tool start programs that aren't their servants.
  5. The module in the name of a generic type's instance: two structs of one name in two modules collide in `List<…>` ([FINDINGS](../../docs/FINDINGS.md), 9).
- **`npkide`** has `gdb --interpreter=dap` in its plan (`PORT-IDE-09`). From CP-7 on `npkdebug -i=dap` can take that place, and it knows Nitpick's traps.
- **`npkcee`** compares its debug information with Clang's through gdb (`../npkcee/tests/debug.py`). From CP-5 on it can ask both debuggers.
- **`npkmake`**: rung 6 of its plan builds the suite's tools; this is one more.
