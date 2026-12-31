# Views

A view says how values of a type are shown. npkdebug has views for the types of C++'s and Rust's libraries, so a `std::map` is a list of keys and values and not the tree that it's made of:

```
(npkdebug) print ages
$1 = std::map with 3 elements = {[1] = "one", [2] = "two", [3] = "three"}
```

Where gdb needs a program in Python for that, npkdebug reads a small text. You can write your own for the types of your program.

## Using them

| Command | |
| :--- | :--- |
| `source FILE.view` | reads the views of a file. In `~/.config/npkdebug/init`, or in the `.npkdebuginit` of a folder that's [safe](../roadmap/plan/02-COMMANDS-AND-ANSWERS-SPEC.md#1-the-command-line), it does so each time |
| `info pretty-printer` | which views there are |
| `disable pretty-printer NAME`, `enable pretty-printer NAME` | switches one off and on again, or all without a name |
| `print -raw-values -- X`, `print/r X` | the value as it's made, this time only |

The settings of `print` count for views too: `set print elements`, `set print pretty`, `set print max-depth` and the others.

If two views fit a type, the first one in a file counts, and one from a file that was read later goes before all others. The built-in views come last, so yours may replace them. A file with a mistake is refused as a whole, and npkdebug says in which line it is.

## A first view

Say your program has a stack of its own:

```c
struct stack { int *items; int used, room; const char *name; };
```

This is a view for it, in a file `mine.view`:

```
view stack
  label "stack of {used} {used~item~items}"
  array used: items[i]
```

With `source mine.view`, `print s` says:

```
$1 = stack of 3 items = {4, 5, 6}
```

And if you'd like to see more of it:

```
view stack
  label "stack with {used} of {room} places taken"
  child "name" = name
  child "items" = *items@used
```

```
$1 = stack with 3 of 8 places taken = {name = 0x402004 "numbers", items = {4, 5, 6}}
```

[`containers.view`](../tests/programs/containers.view) has some more, for the types of [`containers.cc`](../tests/programs/containers.cc), and [`built_in.view`](../src/view/built_in.view) and [`libcxx.view`](../src/view/libcxx.view) are those that npkdebug has by itself.

## The language

A file has one statement in each line. Empty lines and lines that begin with `#` don't count, and neither do blanks at the beginning of a line. A view begins with `view PATTERN` and goes up to the next one.

### Patterns

| Pattern | fits |
| :--- | :--- |
| `Point`, `shop::Order` | this type |
| `Matrix<T, N>` | each `Matrix` with two arguments. In the view, `T` and `N` are what stands there, a type or a number. Names of one's own have to be capital letters |
| `std::map<K, V, *>` | the same, and `*` is any number of further arguments |
| `Matrix<float, 4>` | only this one |
| `Tree<std::pair<K, V>>` | a pattern inside of a pattern |

Namespaces that a library uses for its versions, such as `std::__cxx11`, needn't be said. If one is said, as in `std::__1::vector<T, *>`, only that version fits. `const` doesn't count.

### What's shown

| Statement | |
| :--- | :--- |
| `label "TEXT"` | says something in front. Several labels stand one behind the other |
| `value E` | shows another value instead of this one |
| `text P` or `text P, LENGTH` | shows what's at the address `P` as text, up to its end or as long as said |
| `child "NAME" = E` | one part with a name |
| `array N: E` | `N` parts without names. In `E`, `i` is the number of the part, from 0 |
| `list N: E` | the same, and each part has its number: `[0] = …` |
| `map N: K, V` | parts with a key and a value: `[K] = V` |
| `array from A next B until C: E` | parts that hang on each other. `p` is where it stands: first `A`, then each time `B`, until `C` is so |
| `… count N` | there are `N` parts, and it ends there. This, `until` or both have to be said |
| `… only C` | leaves out the parts for which `C` isn't so |
| `list … named W: E` | what stands in the brackets instead of the number |
| `method NAME = E` | what `x.NAME()` gives in an expression, without a call into the program. With one parameter, `a` is what's given. `[]`, `*` and `->` are operators |

`from`, `next`, `until`, `count` and `only` work for `array`, `list` and `map` alike. A chain that comes back to one of its parts ends there, and says so.

### Names

| Statement | |
| :--- | :--- |
| `let NAME = E` | gives a value a name for the lines below |
| `type NAME = T` | the same for a type. `T` may also be a name that the class has for a type, `NAME of E` for one that the class of another value has, `argument N` for an argument of its template, `argument N of E` for that of another value, `decltype(E)`, or `symbol E between A and B` for what stands in the name of a function |

### Conditions

`if CONDITION:` may stand in front of each statement. A condition is an expression, or one of these:

| Condition | |
| :--- | :--- |
| `has NAME` | the type has such a member |
| `bound NAME` | `let` or `type` has given this name |
| `labelled NAME` | the value has a view that says something in front |
| `symbol E has WORD` | the name of the function at the address `E` has this word in it |
| `not …`, `… && …` | the other way round, and both of them |

### Expressions

They're those of `print`, in the language of the program, but nothing is called and nothing is changed. The members of the value have their plain names, and `self` is the value itself. There are a few more:

| | |
| :--- | :--- |
| `A or B` | `B`, if `A` can't be worked out. That's for libraries that have changed a name |
| `elements`, `element(E, N)` | how many parts a `std::tuple` has, and one of them |
| `arguments` | how many arguments the template has |
| `successor(P)` | the next node of a red-black tree of libstdc++ or libc++ |
| `btree_key(ROOT, N)`, `btree_value(ROOT, N)` | the address of a key or a value in a `BTreeMap` of Rust |

### In a label

| | |
| :--- | :--- |
| `{E}` | a number, always as a plain one, or the name of a constant |
| `{E!}` | a value as `print` shows it, with its format |
| `{E!number}` | the same, but a floating-point number never in another format |
| `{E!04}` | a number with four digits at least |
| `{E!type}` | the name of the value's type |
| `{E!time}`, `{E!month}`, `{E!weekday}` | seconds since 1970 as date and time, and the names for a number |
| `{E~one~several}` | the first word if it's 1, or else the second |
| `{T}`, `{T!short}` | the name of a type |
| `{template}` | the name of the value's template without its arguments |
| `{{`, `}}` | one of these brackets |

## When something is wrong

An error in an expression is shown in the place of the value, as `<error: Cannot access memory at address 0x0>`, and the rest goes on. A length that's larger than all memory is an error too. So a value that isn't ready yet, or that has been overwritten, can't stop npkdebug.
