#!/bin/sh
# Prints where the pinned Z3 is. The first time it's fetched into .tools/ and checked.
#
#   scripts/z3.sh
#
# Z3_BIN can name another one, of the same version.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh

version=$(pin z3 version)
want=$(pin z3 sha256)
z3=${Z3_BIN:-$PWD/.tools/z3-$version/bin/z3}
if [ ! -x "$z3" ]; then
    [ -z "${Z3_BIN:-}" ] || die "there's no $Z3_BIN"
    mkdir -p .tools
    # Several gates may want it at once
    exec 9>.tools/lock
    flock 9
    if [ ! -x "$z3" ]; then
        new=$(mktemp -d .tools/new-XXXXXX)
        trap 'rm -rf "$new"' EXIT
        curl -fsSL --retry 3 --connect-timeout 15 -o "$new/z3.zip" "$(pin z3 url)"
        got=$(sha256_of "$new/z3.zip")
        [ "$got" = "$want" ] || die "what $(pin z3 url) gives has digest $got, and $want is pinned"
        python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$new/z3.zip" "$new"
        mkdir -p ".tools/z3-$version/bin"
        cp "$new"/z3-*/bin/z3 ".tools/z3-$version/bin/z3.new"
        chmod +x ".tools/z3-$version/bin/z3.new"
        mv ".tools/z3-$version/bin/z3.new" "$z3"
    fi
fi
case $("$z3" --version) in "Z3 version $version "*) ;; *) die "$z3 says '$("$z3" --version)', and $version is pinned" ;; esac
echo "$z3"
