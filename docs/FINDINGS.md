# What npkdebug learned about Nitpick

Each point has a small program that shows it, the way around it, and where that way is taken. The compiler is the one that's pinned in [`tests/tools.toml`](../tests/tools.toml), commit 2ab8d2c4. What would help is on the list for the compiler in [doc 06 §8](../roadmap/plan/06-MASTER-PARALLEL-EXECUTION-PLAN.md#8-for-the-sisters).

## 1. A kernel's error has no number

Only the prelude may give an error a number, and it names five of the kernel's: `ENOENT`, `EINTR`, `EAGAIN`, `EEXIST` and `EXDEV`.

```
error:NoSuchProcess = 3i32;       // NITPICK-RESOLVE-010
```

A tracer has to tell `ESRCH` (the thread was killed just now) from `EPERM` (we may not trace it). The number is in the memory of the `Error`, negative, and can be read through a `wild` pointer to a copy. That's done in one place, [`src/io/errors.npk`](../src/io/errors.npk), and all system calls answer with it ([`src/io/calls.npk`](../src/io/calls.npk)).

## 2. A child is a servant

`clone_exec` is the only way to start a child. It has the child killed when its parent ends (`PDEATHSIG`), lets it have no new rights (`NO_NEW_PRIVS`), and gives it no moment of its own before it becomes a program. A debugger starts programs that may outlive it. So the child is npkdebug itself, which takes the first back and gets ready ([`src/live/start.npk`](../src/live/start.npk)). The second can't be taken back: `sudo` doesn't work below npkdebug.

## 3. Memory has no address

The kernel wants addresses as numbers, in registers and inside structures. A pointer becomes one only as an argument of `sys`. So what the kernel reads or writes lies in pages that `mmap` gave, whose address is a number to begin with ([`src/io/block.npk`](../src/io/block.npk)).

## 4. No debug information

`npkc` writes no DWARF. A debugger sees the names of functions and can walk the stack, and that's all: no line, no variable, no type. With `-O0` a program has tables with the lines of its errors (`npk.site.lines`), and with `-O2` LLVM drops them.

## 5. Bits among numbers can't be proved

```
pub func:trap_in = uint64(uint64:word, uint64:at) pure never fails requires at < 8u64
    ensures ((result >> (at * 8u64)) & 255u64) == 204u64 { ... };
```

The compiler writes whole numbers for Z3 and crosses over to bits where it has to. Z3 answers `unknown`, also if each of the eight places is written out by itself. Contracts of this kind are run over everything that they can be given.

## 6. A cast hides its value from the proof

After `int64:i = n =>! int64;` nothing is known of `i`, even if `n < 16u64` is. A check of `i` that never fails gives the bounds back, as in `reg_from_insn` of [`src/contracts/x64_spec.npk`](../src/contracts/x64_spec.npk).

## 7. An array literal can't be gone over

```
func:main = int32(cstring[]:argv) {
    int64:sum = 0i64;
    for (int64:n in [1i64, 2i64]) { sum = sum + n; }
    exit (sum =>! int32);
};
```

The checks accept this, and then the emitter stops with `NITPICK-EMIT-002`, "a defect in the compiler". An array with a name works. Seen with the pinned compiler.

## 8. A loop waits for each of its threads

A task ends where the block does that it was begun in, and the body of a loop is such a block. So `for (…) { drop work(i); }` runs one thread after the other, without a word about it. To have them side by side, each is begun by a function that then calls itself for the next one ([`src/dwarf/index_threads.npk`](../src/dwarf/index_threads.npk)).

## 9. Two structs with one name

Two modules may each have a `struct:Slot` of their own that nobody else sees. If both have a `List<Slot>`, the compiler names both lists `npk.prelude.List<Slot>`, and `llc` refuses the program with "redefinition of type". One of them got another name ([`src/run/run_store.npk`](../src/run/run_store.npk)). Seen with the pinned compiler.

## 10. What costs time

- Words that are keywords: `end`, `error`, `limit`, `old`, `pid`, `result`, `stack`, `thread`, `tid`, `unit`, `where` and [others](../AGENTS.md#nitpick). `result` in an expression is reported as "expected an expression".
- `Reader`, `Writer`, `Path` and `write_file` belong to the prelude and the builtins.
- Writing down what has to be proved takes the compiler more than four seconds, however small the program is.
- A list of structs that have a text and a `Block` (a struct with an address) was put into one of the stores, and nothing used it yet. From then on the borrow checker refused every line of `main` with `NITPICK-BORROW-015`. With the number of a row in another list in place of the `Block`, it was content ([`src/view/view_store.npk`](../src/view/view_store.npk)).
- A text or a list in an arm of `is (c) : a : b` is an owner that would be copied, and is refused; `if` does it.
