#!/usr/bin/env bash
# From npkar, commit f6a4779, with the tools that are needed here.
#
# Gets what scripts/verify_all.sh needs onto a GitHub-hosted Ubuntu 26.04 runner.
#
#   .github/ci/setup-tools.sh
#
# LLVM and a few other packages come from Ubuntu's archive. The Nitpick compiler is built from source in
# .nitpick/ unless the cache had it. Packages, programs, the compiler's code and the compiler itself have to
# have the checksums of pins.env and tests/tools.toml, wherever they came from. gdb and GCC are the
# newest of Ubuntu's archive and the runner image, so they're held to their versions only.
#
# With NPKDEBUG_CI_SKIP_APT=1 the packages are fetched and checked but not installed, for a trial without root.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/pins.sh # pin, die, sha256_of
. .github/ci/pins.env

export LLVM_BIN=/usr/lib/llvm-20/bin

# 1. The packages
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
names=() files=()
while IFS=: read -r name want; do
    file=$folder/${name}_${LLVM_PACKAGE_VERSION}_amd64.deb
    for from in $UBUNTU_MIRRORS; do
        if curl -fsSL --retry 3 --connect-timeout 15 -o "$file" "$from/$LLVM_FOLDER/${file##*/}"; then break; fi
    done
    [ -f "$file" ] || die "no mirror has ${file##*/}"
    got=$(sha256_of "$file")
    [ "$got" = "$want" ] || die "${file##*/} has digest $got, and $want is pinned"
    names+=("$name=1:$LLVM_PACKAGE_VERSION")
    files+=("$file")
done <<<"$LLVM_PACKAGES"
echo "${#files[@]} packages fetched, and they're the pinned ones"
if [ "${NPKDEBUG_CI_SKIP_APT:-0}" != 1 ]; then
    sudo apt-get update -qq
    # shellcheck disable=SC2086 # a list of words
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends --allow-downgrades \
        "${names[@]}" $OTHER_PACKAGES >/dev/null
    # What these depend on is there now. The files themselves replace what the runner prefers.
    sudo dpkg --install "${files[@]}" >/dev/null
fi

# 2. The programs
for name in llc opt ld.lld llvm-as clang llvm-dwarfdump llvm-objdump; do
    want=$(pin llvm "$(tr .- __ <<<"$name")_sha256")
    got=$(sha256_of "$LLVM_BIN/$name")
    [ -n "$want" ] && [ "$got" = "$want" ] || die "$LLVM_BIN/$name has digest $got, and $want is pinned"
done
echo "LLVM $(pin llvm version) is as pinned"
is_version() { # is_version SECTION COMMAND...
    local want got
    want=$(pin "$1" version)
    got=$("${@:2}" 2>/dev/null | sed -n 1p) || true
    case " $got " in *[\ -]"$want"[\ .-]*) echo "$got" ;; *) die "$2 says \"$got\", and $want is pinned" ;; esac
}
is_version gdb gdb --version
is_version gcc gcc --version
is_version gcc g++ --version
[ "$(sha256_of "$(command -v gdb)")" = "$(pin gdb gdb_sha256)" ] ||
    echo "gdb is of the pinned version, but another build than the one in tests/tools.toml"
# What a program leaves in memory and how it's traced depends on both
echo "the processor is $(sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | sed -n 1p), the kernel $(uname -r)"
echo "a process may trace its children: ptrace_scope is $(cat /proc/sys/kernel/yama/ptrace_scope 2>/dev/null || echo 0)"

# 3. The Nitpick compiler
commit=$(pin nitpick commit)
if [ ! -d .nitpick/.git ]; then
    git init -q .nitpick
    git -C .nitpick fetch -q --depth 1 "$(pin nitpick repo)" "$commit"
    git -C .nitpick checkout -q --detach FETCH_HEAD
fi
scripts/toolchain.sh # which checks the commit, the compiler's code and the runtime
got=$(sha256_of .nitpick/build/npkc)
[ "$got" = "$NPKC_SHA256" ] || die ".nitpick/build/npkc has digest $got, and $NPKC_SHA256 is pinned"
echo "the compiler is as pinned"

# 4. Z3, which the script fetches and checks unless the cache had it
scripts/z3.sh

# 5. The Rust compiler for a program that the cases debug, the same way
scripts/rustc.sh --version

# 6. What splits, packs and shares debug information for some of the programs
scripts/packers.sh dwz --version

# 7. The suite's own C compiler, assembler and linker, for the gate `suite`. Its script takes them from their pinned commits
scripts/suite.sh
