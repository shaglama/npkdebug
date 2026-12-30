#!/bin/sh
# Gate AT-01 (plan doc 06 §4): the seed, built at -O0 and at -O2 with the pinned tools, prints
# exactly tests/seed/expected.txt and exits 0. Both are built in a directory that's made for it.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh

work=$(mktemp -d "${TMPDIR:-/tmp}/npkdebug-at01-XXXXXX")
trap 'rm -rf "$work"' EXIT

for level in -O0 -O2; do
    scripts/build.sh "$level" tests/seed/seed.npk "$work/seed$level" >/dev/null
    code=0
    "$work/seed$level" >"$work/out" 2>&1 || code=$?
    [ "$code" = 0 ] || die "the seed built at $level exits $code: $(cat "$work/out")"
    cmp "$work/out" tests/seed/expected.txt || die "the seed built at $level prints: $(cat "$work/out")"
done
echo "AT-01: the seed works at -O0 and -O2"
