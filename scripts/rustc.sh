#!/bin/sh
# Runs the pinned Rust compiler with the words that it's given. The first time its packages are fetched from Ubuntu's archive,
# checked, and unpacked into .tools/. Nothing gets installed, and it needs no rights that others don't have.
#
#   scripts/rustc.sh [WORD...]
#
# It may be called from anywhere, and works in the folder where it's called.
set -eu
from=$PWD
cd "$(dirname "$0")/.."
. scripts/pins.sh

version=$(pin rust version)
ubuntu_packages rust rustc library library_dev llvm
home=$root/usr/lib/rust-${version%.*}
LD_LIBRARY_PATH=$root/usr/lib/x86_64-linux-gnu:$home/lib
export LD_LIBRARY_PATH
case $("$home/bin/rustc" --version) in "rustc $version "*) ;; *) die "$home/bin/rustc says '$("$home/bin/rustc" --version)', and $version is pinned" ;; esac
cd "$from"
exec "$home/bin/rustc" "$@"
