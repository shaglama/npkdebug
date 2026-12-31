#!/bin/sh
# Runs Clang's C++ compiler of LLVM_BIN with the pinned libc++ instead of the system's library. The first time the library's packages
# are fetched from Ubuntu's archive, checked, and unpacked into .tools/.
#
#   scripts/clangxx.sh [WORD...]
#
# It may be called from anywhere, and works in the folder where it's called.
set -eu
from=$PWD
cd "$(dirname "$0")/.."
. scripts/pins.sh

ubuntu_packages libcxx headers abi
home=$root/usr/lib/llvm-20
[ -n "${LLVM_BIN:-}" ] || die "set LLVM_BIN to the directory with clang++"
cd "$from"
exec "$LLVM_BIN/clang++" -nostdinc++ -isystem "$home/include/c++/v1" -nostdlib++ "$@" "$home/lib/libc++.a" "$home/lib/libc++abi.a" -lpthread
