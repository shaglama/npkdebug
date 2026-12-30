#!/bin/sh
# Gate AT-05 (plan doc 06 §4): tests/seed/tracer.npk, built at -O0 and at -O2, traces programs.
#
# It counts how often `again` in a program without the C library and `leaf` in one with it come by, by hand 3 and 6
# times, and says how they end. And a program that it lets go lives on when the tracer has ended.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh

work=$(mktemp -d "${TMPDIR:-/tmp}/npkdebug-at05-XXXXXX")
trap 'rm -rf "$work"' EXIT
gcc -g -nostdlib -static tests/programs/bare.S -o "$work/bare"
gcc -g -O0 -no-pie tests/programs/calls.c -o "$work/calls"
place() { printf '%d' "0x$(nm "$work/$1" | awk -v n="$2" '$3 == n { print $1 }')"; }

for level in -O0 -O2; do
    tracer=$work/tracer$level
    scripts/build.sh "$level" tests/seed/tracer.npk "$tracer" >/dev/null
    timeout 20 "$tracer" count "$work/bare" "$(place bare again)" >"$work/out"
    printf 'hello\nit came by 3 times, and ended with exit code 3\n' | cmp - "$work/out" || die "$level, bare: $(cat "$work/out")"
    timeout 20 "$tracer" count "$work/calls" "$(place calls leaf)" >"$work/out"
    printf 'sum 138, 6, 7, 2.5, no argument\nit came by 6 times, and ended with exit code 3\n' | cmp - "$work/out" || die "$level, calls: $(cat "$work/out")"
    timeout 20 "$tracer" leave "$work/calls" "$(place calls leaf)" >"$work/out"
    for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$work/out" ] && break; sleep 0.2; done
    [ "$(cat "$work/out")" = "sum 138, 6, 7, 2.5, no argument" ] || die "$level: the program that was let go didn't go on"
done
echo "AT-05: a program in Nitpick traces others, at -O0 and -O2"
