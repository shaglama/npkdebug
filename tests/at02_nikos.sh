#!/bin/sh
# Gate AT-02 (plan doc 06 §4): NIKOS looks at the seed's checks and finds neither an error nor
# anything it isn't sure of. If NIKOS isn't there, the gate fails: not run is not passed.
# Its report is build/nikos-report.txt.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh
want_llvm
want_nikos

work=$(mktemp -d "${TMPDIR:-/tmp}/npkdebug-at02-XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p build

scripts/build.sh -O0 tests/seed/seed.npk "$work/seed" >/dev/null
"$LLVM_AS" "$work/seed.ll" -o "$work/seed.bc"
"$NIKOS_PP" "$work/seed.bc" -o "$work/seed.pp.bc"
"$NIKOS_ANALYZER" -allow-dbg-mismatch -a=boa -a=dbz -a=nullity -a=sio -a=shc \
    --entry-points=npk.seed.seed_checks_hold -o "$work/seed.db" "$work/seed.pp.bc"
"$NIKOS_REPORT" -s full "$work/seed.db" >build/nikos-report.txt

for line in "Total number of definite unsafe checks: 0" "Total number of warnings              : 0" "The program is SAFE"; do
    grep -qF "$line" build/nikos-report.txt || die "NIKOS doesn't say \"$line\"; see build/nikos-report.txt"
done
echo "AT-02: NIKOS finds nothing wrong in $(sed -n 's/^Total number of checks *: *//p' build/nikos-report.txt) checks of the seed"
