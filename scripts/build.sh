#!/bin/sh
# From npkar, commit f6a4779.
#
# Compiles one program.
#
#   LLVM_BIN=/usr/lib/llvm-20/bin scripts/build.sh [-O0|-O2] SOURCE.npk [PROGRAM]
#
# Without PROGRAM it's build/NAME, or build/NAME.O0 with -O0. LINKER can name another linker than
# ld.lld. The compiler is built first if it isn't there yet.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh
want_llvm

opt=-O2
case "${1:-}" in -O0|-O2) opt=$1; shift ;; esac
[ $# -ge 1 ] && [ $# -le 2 ] || die "usage: scripts/build.sh [-O0|-O2] SOURCE.npk [PROGRAM]"
src=$1
out=build/$(basename "$src" .npk)
[ "$opt" = -O2 ] || out=$out.O0
out=${2:-$out}

[ -x .nitpick/build/npkc ] && [ -f .nitpick/build/npkrt.o ] || scripts/toolchain.sh
runtime=$PWD/.nitpick/build/npkrt.o
linker=${LINKER:-$LLD}

mkdir -p "$(dirname "$out")"
.nitpick/build/npkc "$src" -o "$out.ll" --extra-picky=no-wildx

# LLVM writes the name of the file that it reads into what it makes. So it runs beside it, and the
# same source gives the same program from any directory.
cd "$(dirname "$out")"
name=$(basename "$out")
ir=$name.ll
if [ "$opt" = -O2 ]; then
    "$OPT" -O2 -S "$name.ll" -o "$name.opt.ll"
    ir=$name.opt.ll
fi
"$LLC" "$opt" -filetype=obj -relocation-model=static "$ir" -o "$name.o"
"$linker" -static -o "$name" "$name.o" "$runtime"
echo "built $out"
