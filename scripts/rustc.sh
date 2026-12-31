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
root=$PWD/.tools/rust-$version
if [ ! -d "$root" ]; then
    mkdir -p .tools
    # Several gates may want it at once
    exec 9>.tools/rust.lock
    flock 9
    if [ ! -d "$root" ]; then
        new=$(mktemp -d .tools/new-XXXXXX)
        trap 'rm -rf "$new"' EXIT
        for part in rustc library library_dev llvm; do
            path=$(pin rust "$part") want=$(pin rust "${part}_sha256") got=
            for mirror in $(pin rust mirrors | tr , ' '); do
                curl -fsSL --retry 3 --connect-timeout 15 -o "$new/$part.deb" "$mirror/$(printf %s "$path" | sed 's/+/%2b/g')" && got=$(sha256_of "$new/$part.deb") && break
            done
            [ "$got" = "$want" ] || die "${path##*/} has digest ${got:-of nothing}, and $want is pinned"
            dpkg-deb -x "$new/$part.deb" "$new/root"
        done
        mv "$new/root" "$root"
        rm -rf "$new"
        trap - EXIT
    fi
    exec 9>&-
fi
home=$root/usr/lib/rust-${version%.*}
LD_LIBRARY_PATH=$root/usr/lib/x86_64-linux-gnu:$home/lib
export LD_LIBRARY_PATH
case $("$home/bin/rustc" --version) in "rustc $version "*) ;; *) die "$home/bin/rustc says '$("$home/bin/rustc" --version)', and $version is pinned" ;; esac
cd "$from"
exec "$home/bin/rustc" "$@"
