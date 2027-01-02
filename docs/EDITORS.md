# npkdebug in an editor

npkdebug speaks the two languages that editors have for debuggers.

| | |
| :--- | :--- |
| `npkdebug -i=dap` | the [Debug Adapter Protocol](https://microsoft.github.io/debug-adapter-protocol/), for Neovim, Helix, Zed, Emacs and others |
| `npkdebug -i=mi` | gdb's machine interface, versions 2 to 4, for tools that start `gdb` themselves |

An editor that can be told which debugger to start gets `npkdebug` in place of `gdb`, with the same arguments. In Neovim with nvim-dap, for example:

```lua
local dap = require("dap")
dap.adapters.npkdebug = { type = "executable", command = "npkdebug", args = { "-i=dap" } }
dap.configurations.c = {
  { name = "Debug", type = "npkdebug", request = "launch", program = "${workspaceFolder}/a.out", args = {}, cwd = "${workspaceFolder}" },
}
```

The tests speak both languages as an editor does, and compare the answers with gdb's: [`tests/dap.py` and `tests/mi.py`](TESTING.md#the-gates). No editor was tried yet.

## What `launch` and `attach` take

They're the names that gdb has.

| For `launch` | |
| :--- | :--- |
| `program` | the program |
| `args` | its arguments, as a list. Each one arrives as it's written here |
| `cwd` | the folder that it begins in |
| `env` | all of its environment: `{"PATH": "/usr/bin"}` |
| `stopAtBeginningOfMainSubprogram` | `true` stops in `main` |
| `stopOnEntry` | `true` stops at the first instruction |
| `record` | `true` records from the first instruction, so that the program can go back: [below](#back) |

| For `attach` | |
| :--- | :--- |
| `pid` | a process that runs already |
| `coreFile` | or what one has left behind, with its `program` |

What the program writes is shown at once, line by line. It reads nothing: its input is empty.

## Back

A program that's recorded can also go backwards: `stepBack` and `reverseContinue`, which editors show as two more buttons. With `"record": true` in `launch` it's recorded from its first instruction; the command `record` in the console begins at any other place, and `record stop` ends it. The adapter tells each change in an event `capabilities`, with `supportsStepBack`. In gdb's own adapter there's no way back.

## What gdb doesn't do there

- Breakpoints are checked before the program begins, so the editor shows where they are.
- Memory and variables can be read while the program runs, and the commands of a person too.
- A breakpoint on data: on a variable, or on a part of one.
- A stop for a signal, an exception of C++ or a trap of Nitpick says which one it is (`exceptionInfo`). For a signal and a trap it also says what `explain` does: which pointer led nowhere, and where it got its value.
- `goto`, and `restart` with the same breakpoints.
- In a list of variables each has its value, or says what's wrong with it. In gdb one that can't be read hides all others.
- A `std::map` shows its keys and values, and a union without a name its members.
- `pause` also works when the program holds back `SIGINT`.
- A log point ends its line.
