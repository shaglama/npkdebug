# Working on npkdebug

A debugger in Nitpick, with the commands and answers of gdb. The plan is the source of truth: **[roadmap/plan/06](roadmap/plan/06-MASTER-PARALLEL-EXECUTION-PLAN.md) says what comes next and how a package is begun, built, ended and merged.** Start there, whatever you're about to do.

| When you | read |
| :--- | :--- |
| begin or end a package, or repair a fault | doc 06 §5, and the package's card in [doc 07](roadmap/plan/07-WORK-PACKAGE-CARDS.md) |
| wonder what npkdebug should say in some case | [doc 00 §2](roadmap/plan/00-ARCHITECTURE-AND-NITPICK-STRESS-MATRIX.md), then ask gdb: `gdb -q -nx -batch -ex …` |
| wonder whether a command of gdb belongs here | [`commands.tsv`](roadmap/plan/commands.tsv) |
| write or change a test | [docs/TESTING.md](docs/TESTING.md) |
| want to change a port, a pin, a limit, a difference, or anything outside this repository | doc 06 §5.6: ask first |

```bash
export LLVM_BIN=/usr/lib/llvm-20/bin NIKOS_BIN=~/.local/nikos/bin
scripts/verify_all.sh --quick              # before each push
tests/cases/run.py --tool gdb WORD         # what gdb says
```

## Clean room

Run gdb as often as you like, and read its manual; leave the source of gdb, binutils, LLDB, rr and other debuggers closed. If you have read it, say so and let somebody else write that part. Texts of gdb's manual and help aren't copied. The sister repositories `../npkcee`, `../npkasm`, `../npkld`, `../npkmake` and `../npkar` are read, copied from with the commit named, and never written to.

## Nitpick

The language: `.nitpick/meta/specs/`, and the [guides](https://github.com/alternative-intelligence-cp/nitpick-docs), above all the cheat sheet. The code of `../npkld/src` shows the style. What's known to cost time:

- `"…\n"` is a newline. In a template, `` `…\n` ``, it's a backslash and an n: write `` `…` + "\n" ``.
- A call of a function that `never fails` has `raw`, `drop` or `discard` in front.
- `is (c) : a : b` needs brackets after an operator and in the range of a `for`.
- Every `while` has `decreases` or `unbounded`; with the latter, a comment says why it ends.
- Numbers trap when they overflow. Check a length from a file against what's left (`len > end - at`) before you add to it.
- `failsafe` names every error that can reach it. The compiler lists what's missing, and `(*)` doesn't count.
- A literal is at most 2⁶³-1, also for `uint64`. Many plain words are keywords: `any`, `end`, `enum`, `error`, `fail`, `fall`, `give`, `impl`, `joins`, `limit`, `old`, `on`, `pick`, `pid`, `prove`, `range`, `raw`, `result`, `stack`, `thread`, `tid`, `till`, `unit`, `use`, `where`, `with`.
- A system call goes through `src/io/calls.npk`, which gives the error's number, negative. What the kernel reads or writes lies in a block (`src/io/block.npk`).
- NIKOS follows a `for` that isn't left early, with nothing added to its counter.
- `scripts/build.sh` is the only build; `npkg` can't build a project outside Nitpick's own tree.

## Tracing

- Only the thread that began to trace may call `ptrace`.
- Any call for a thread may answer `ESRCH`: it was killed a moment ago, and its end is still to be waited for. That's never a failure.
- What was started is killed at the end, what was attached to is let go, and nothing of ours stays in it. Tests look for what's left behind.

## Code and text

- A file begins with what it's for and which document describes it (`plan doc 03 §3, WP-03`).
- Comments say why, or what a reader can't see. Names are words.
- A function that can go wrong says so in its result, and its caller deals with it.
- Text for people is plain and short, and says what is. A document changes in the same commit as what it describes.
- Commit subjects say what's different now: "Show a folded function as a frame", not "update frames.npk".
