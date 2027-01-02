#!/usr/bin/env bash
# From npkar, commit f6a4779, with gates of our own.
#
# Runs the gates of the plan (doc 06 §4), several at a time.
#
#   scripts/verify_all.sh [--quick] [--skip GATE]... [GATE...]
#
#   --quick      leave out what takes long, and have only 300 random talks and 700 damaged files;
#                before a push this is enough
#   --skip GATE  leave this one out
#   --list       name the gates
#   GATE...      run only these
#
# What a gate prints goes to build/verify/GATE.log. JOBS says how many run at a time, by default one for
# each processor. LLVM_BIN and NIKOS_BIN say where these tools are (docs/TESTING.md). A gate that isn't
# run hasn't passed: the last line names it.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

export LLVM_BIN=${LLVM_BIN:-/usr/lib/llvm-20/bin}
export NIKOS_BIN=${NIKOS_BIN:-$HOME/.local/nikos/bin}
JOBS=${JOBS:-$(nproc)}
export RANDOM_TALKS=${RANDOM_TALKS:-10000}
LOGS=build/verify

# Name, command, and what it stands for. The slowest come first, so that none is waited for at the end.
gates=(
    "cases-gdb|tests/cases/run.py --tool gdb|AT-03: what the cases say of gdb is so"
    "cases-dirty|tests/cases/run.py --tool gdb --dirty|AT-03: no case shows a variable without a value"
    "self-test|tests/cases/self_test.py|AT-03: the cases notice a faulty debugger"
    "planted|tests/planted.py --few|AT-10: a gate finds each of a few planted faults; tests/planted.py tries all"
    "proofs|tests/proofs.py|AT-09: Z3 decides the contracts, and refuses each changed one"
    "cases|tests/cases/run.py --pending tests/cases/pending.txt|AT-08: npkdebug passes the cases that it has to by now"
    "cases-O0|tests/cases/run.py --tool build/npkdebug-O0 --pending tests/cases/pending.txt|AT-08: and so it does when it is built at -O0"
    "terminal|tests/terminal.py|AT-08: the same keys leave the same screen as in gdb"
    "insns|tests/insns.py|AT-13: instructions have gdb's text and length, and llvm-objdump finds the same"
    "commands|tests/commands.py|AT-08: commands, settings and errors have gdb's words"
    "mi|tests/mi.py|AT-17: an editor gets the same records as from gdb"
    "dap|tests/dap.py|AT-18: an editor that speaks DAP gets gdb's answers, in messages that fit the protocol"
    "malformed|tests/malformed.py|AT-12: damaged files end with an answer or an error"
    "dwarf|tests/dwarf.py|AT-11: functions, lines, types and places are those that llvm-dwarfdump and the compiler know"
    "unwind|tests/unwind.py|AT-14: who called a function is known at every single instruction"
    "talks|tests/diff_gdb.py|AT-15: random commands to random programs have gdb's answers"
    "suite|tests/suite.py|AT-15: programs of npkcee, npkasm and npkld can be debugged as well as GCC's"
    "stress|tests/stress.py|AT-16: threads, signals, processes, coming and going, all at once"
    "tape|tests/tape.py|AT-21: a recording plays as it was made, forwards and backwards"
    "logged|tests/logged.py|AT-21: questions to a recording have the answers that the program has noted itself"
    "explain|tests/explain.py|AT-23: the cause is named for programs that fail in known ways, and reports fit their schema"
    "made|tests/made.py|AT-20: what the program runs for npkdebug does what it would have done without"
    "symbols|tests/symbols.py|AT-08: addresses in many programs have the names that gdb gives them"
    "plan|python3 tests/check_plan.py --self-test|AT-04: plan, ledger, cases, scripts and documents agree"
    "tracer|tests/at05_tracer.sh|AT-05: a program in Nitpick traces others"
    "units|tests/units/run.py|AT-07: the parts of the program do what their tables say"
    "contracts|tests/contracts/check_headers.py|AT-06: the numbers of the contracts are those of the world"
    "seed|tests/at01_seed.sh|AT-01: the compiler makes a program that works"
    "nikos|tests/at02_nikos.sh|AT-02: no overflow in the arithmetic of a debugger"
)
long=(self-test planted)

list=0 only=() skip=()
while [ $# -gt 0 ]; do
    case $1 in
        --quick) skip+=("${long[@]}"); RANDOM_TALKS=300; export MALFORMED_COUNT=700 ;;
        --list) list=1 ;;
        --skip) [ $# -gt 1 ] || { echo "--skip needs the name of a gate" >&2; exit 2; }; shift; skip+=("$1") ;;
        -h|--help) sed -n '2,/^[^#]/s/^# \{0,1\}//p' "$0"; exit 0 ;;
        -*) echo "$0: unknown option $1" >&2; exit 2 ;;
        *) only+=("$1") ;;
    esac
    shift
done

has() { # has WORD LIST...
    local word=$1 other
    shift
    for other in "$@"; do [ "$word" = "$other" ] && return 0; done
    return 1
}

names=()
for gate in "${gates[@]}"; do names+=("${gate%%|*}"); done
if [ "$list" = 1 ]; then
    for gate in "${gates[@]}"; do printf '%-14s %s\n' "${gate%%|*}" "${gate##*|}"; done
    exit 0
fi
for name in ${only[@]+"${only[@]}"} ${skip[@]+"${skip[@]}"}; do
    has "$name" "${names[@]}" || { echo "$0: there's no gate $name; --list names them" >&2; exit 2; }
done

rm -rf "$LOGS"
mkdir -p "$LOGS"
# The gates' small jobs take turns with each other (tests/turns.py).
export TURNS=$PWD/build/turns
# The compiler first, once: several gates want it, and they'd all build it.
scripts/toolchain.sh >"$LOGS/toolchain.log" 2>&1 || { tail -n 5 "$LOGS/toolchain.log"; echo "there's no compiler" >&2; exit 1; }

# npkdebug itself, at both levels side by side. The compiler's part is the same for both
scripts/build.sh --ir src/npkdebug.npk build/both.ll >"$LOGS/build.log" 2>&1 || { tail -n 20 "$LOGS/build.log"; echo "npkdebug can't be compiled" >&2; exit 1; }
scripts/build.sh -O0 build/both.ll build/npkdebug-O0 >"$LOGS/build-O0.log" 2>&1 &
scripts/build.sh -O2 build/both.ll build/npkdebug >"$LOGS/build.log" 2>&1 || { tail -n 20 "$LOGS/build.log"; echo "npkdebug can't be built" >&2; exit 1; }
wait $! || { tail -n 20 "$LOGS/build-O0.log"; echo "npkdebug can't be built at -O0" >&2; exit 1; }

run_gate() { # run_gate NAME COMMAND...
    local name=$1 began=$EPOCHREALTIME status
    shift
    "$@" >"$LOGS/$name.log" 2>&1
    status=$?
    awk -v s="$status" -v a="$began" -v b="$EPOCHREALTIME" 'BEGIN { printf "%d %.1f\n", s, b - a }' >"$LOGS/$name.rc"
}

running=0 left_out=()
for gate in "${gates[@]}"; do
    IFS='|' read -r name command about <<<"$gate"
    if has "$name" ${skip[@]+"${skip[@]}"} || { [ ${#only[@]} -gt 0 ] && ! has "$name" "${only[@]}"; }; then
        left_out+=("$name")
        continue
    fi
    if [ "$running" -ge "$JOBS" ]; then
        wait -n
        running=$((running - 1))
    fi
    # shellcheck disable=SC2086 # the command is a list of words
    run_gate "$name" $command &
    running=$((running + 1))
done
wait

passed=0 failed=()
for gate in "${gates[@]}"; do
    IFS='|' read -r name command about <<<"$gate"
    [ -f "$LOGS/$name.rc" ] || continue
    read -r status seconds <"$LOGS/$name.rc"
    if [ "$status" = 0 ]; then
        passed=$((passed + 1))
        verdict=PASS
    else
        failed+=("$name")
        verdict=FAIL
    fi
    printf '[%s] %-14s %6ss  %s\n' "$verdict" "$name" "$seconds" "$about"
done
for name in ${failed[@]+"${failed[@]}"}; do
    printf '\n=== the end of %s ===\n' "$LOGS/$name.log"
    tail -n 40 "$LOGS/$name.log" | cut -c1-600
done

echo
echo "$passed passed, ${#failed[@]} failed, ${#left_out[@]} not run${left_out[*]:+ (${left_out[*]})}"
[ ${#failed[@]} -eq 0 ] && [ "$passed" -gt 0 ]
