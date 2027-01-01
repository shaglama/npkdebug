#!/bin/sh
# Runs `dwz` or `dwp` with the words behind that. The first time Ubuntu's packages are fetched, checked, and unpacked into .tools/, as for
# scripts/rustc.sh.
#
#   scripts/packers.sh dwz|dwp [WORD...]
#
# It may be called from anywhere, and works in the folder where it's called.
set -eu
from=$PWD
cd "$(dirname "$0")/.."
. scripts/pins.sh

ubuntu_packages packers dwz gold
case ${1:-} in
dwz) tool=$root/usr/bin/dwz ;;
dwp) tool=$root/usr/bin/x86_64-linux-gnu-dwp ;;
*) die "say dwz or dwp" ;;
esac
shift
cd "$from"
exec "$tool" "$@"
