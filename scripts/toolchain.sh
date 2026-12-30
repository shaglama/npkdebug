#!/bin/sh
# From npkar, commit f6a4779.
#
# Gets the pinned Nitpick compiler into .nitpick/ and builds it there: about a minute, once.
#
#   LLVM_BIN=/usr/lib/llvm-20/bin scripts/toolchain.sh
#
# It comes from the repository that tests/tools.toml names. NITPICK_REPO can name another, such as a
# clone on this machine, which is only read. Nothing outside .nitpick/ is written.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh
want_llvm

commit=$(pin nitpick commit)
repo=${NITPICK_REPO:-$(pin nitpick repo)}
want_ll=$(pin nitpick npkc_ll_sha256)
want_rt=$(pin nitpick npkrt_o_sha256)
[ -n "$commit" ] && [ -n "$want_ll" ] && [ -n "$want_rt" ] || die "tests/tools.toml doesn't pin the compiler"

if [ ! -d .nitpick/.git ]; then
    rm -rf .nitpick
    git clone --quiet --no-checkout "$repo" .nitpick
    git -C .nitpick checkout --quiet --detach "$commit"
fi
head=$(git -C .nitpick rev-parse HEAD)
[ "$head" = "$commit" ] || die ".nitpick is at $head, and $commit is pinned"
[ -z "$(git -C .nitpick status --porcelain --untracked-files=no)" ] ||
    die ".nitpick has changes in it; it's a pinned copy, not a workspace"

cd .nitpick
mkdir -p build
if [ ! -x build/npkc ] || [ ! -f build/npkrt.o ] || [ ! -f build/npkc.ll ] ||
   [ "$(sha256_of build/npkc.ll)" != "$want_ll" ] || [ "$(sha256_of build/npkrt.o)" != "$want_rt" ]; then
    echo "building the Nitpick compiler at $commit"
    object="$LLC -O0 -filetype=obj -relocation-model=static"
    $object runtime/npkrt.ll -o build/npkrt.o
    got=$(sha256_of build/npkrt.o)
    [ "$got" = "$want_rt" ] || die "npkrt.o has digest $got, and $want_rt is pinned"
    $object bootstrap/seed/stage1.ll -o build/builder.o
    "$LLD" -static -o build/builder build/builder.o build/npkrt.o
    ./build/builder src/npkc.npk -o build/npkc.ll
    got=$(sha256_of build/npkc.ll)
    [ "$got" = "$want_ll" ] || die "npkc.ll has digest $got, and $want_ll is pinned"
    $object build/npkc.ll -o build/npkc.o
    "$LLD" -static -o build/npkc build/npkc.o build/npkrt.o
fi
echo "Nitpick $commit is ready, npkc.ll $want_ll, npkrt.o $want_rt"
