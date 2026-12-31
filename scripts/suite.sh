#!/bin/sh
# Builds the C compiler, the assembler and the linker of the suite, npkcee, npkasm and npkld, at the commits of
# tests/tools.toml, with our own pinned Nitpick compiler. The first time that takes about a minute.
#
#   LLVM_BIN=/usr/lib/llvm-20/bin scripts/suite.sh
#
# They end up in .tools/suite/NAME/build/NAME. SUITE_REPOS can name a folder with clones of them, which are only read.
set -eu
cd "$(dirname "$0")/.."
. scripts/pins.sh
want_llvm
[ -x .nitpick/build/npkc.fast ] || scripts/toolchain.sh >/dev/null

mkdir -p .tools/suite
# Several gates may want them at once
exec 9>.tools/suite/lock
flock 9
running=
for name in npkcee npkasm npkld; do
    commit=$(pin $name commit)
    folder=.tools/suite/$name
    made="$commit by $(pin nitpick commit)"
    [ "$(cat $folder/made 2>/dev/null)" != "$made" ] || continue
    repo=$(pin $name repo)
    [ -z "${SUITE_REPOS:-}" ] || repo=$SUITE_REPOS/$name
    echo "building $name at $commit"
    rm -rf "$folder"
    git init -q "$folder"
    git -C "$folder" fetch -q --depth 1 "$repo" "$commit"
    git -C "$folder" checkout -q --detach FETCH_HEAD
    [ "$(git -C "$folder" rev-parse HEAD)" = "$commit" ] || die "$repo has something else than $commit"
    ln -s "$(cd .nitpick && pwd -P)" "$folder/.nitpick"
    (
        # npkcee is two programs: the command, and the compiler that it runs
        for program in "$name" $([ $name != npkcee ] || echo npkcee_core); do
            scripts/build.sh -O0 "$folder/src/$program.npk" "$folder/build/$program" >"$folder/$program.log" 2>&1 || { tail -n 5 "$folder/$program.log"; exit 1; }
            rm -f "$folder/build/$program.ll" "$folder/build/$program.o"
        done
        echo "$made" >"$folder/made"
    ) &
    running="$running $!"
done
for one in $running; do wait "$one" || die "the suite can't be built"; done
