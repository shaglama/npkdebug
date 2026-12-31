# shellcheck shell=sh disable=SC2034
# From npkar, commit f6a4779.
# Sourced by the other scripts, from the repository's root. Reads tests/tools.toml, and finds LLVM
# where LLVM_BIN says and NIKOS where NIKOS_BIN says. No other place is searched.

pin() { # pin SECTION KEY
    awk -v s="[$1]" -v k="$2" '
        $0 == s { on = 1; next }
        /^\[/   { on = 0 }
        on && $1 == k { gsub(/"/, "", $3); print $3; exit }' tests/tools.toml
}

die() { echo "$0: $*" >&2; exit 1; }

sha256_of() { sha256sum "$1" | cut -d ' ' -f 1; }

# ubuntu_packages SECTION PART…: the folder .tools/SECTION-VERSION with what these packages of Ubuntu have in them. The first time they're
# fetched, checked, and unpacked there. Nothing gets installed, and it needs no rights that others don't have.
ubuntu_packages() {
    section=$1 && shift
    root=$PWD/.tools/$section-$(pin "$section" version)
    [ -d "$root" ] && return
    mkdir -p .tools
    # Several gates may want it at once
    exec 9>".tools/$section.lock"
    flock 9
    if [ ! -d "$root" ]; then
        new=$(mktemp -d .tools/new-XXXXXX)
        trap 'rm -rf "$new"' EXIT
        for part in "$@"; do
            path=$(pin "$section" "$part") want=$(pin "$section" "${part}_sha256") got=
            for mirror in $(pin "$section" mirrors | tr , ' '); do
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
}

# in_parts IR OUT LEVEL: OUT.part0.o to OUT.part7.o are what llc makes of eight parts of a program, side by
# side. There are eight on every machine, so that the same program comes out.
in_parts() {
    rm -f "$2".part*
    "$LLVM_BIN/llvm-split" -j 8 "$1" -o "$2.part"
    running=
    for i in 0 1 2 3 4 5 6 7; do
        "$LLC" "$3" -filetype=obj -relocation-model=static "$2.part$i" -o "$2.part$i.o" &
        running="$running $!"
    done
    for one in $running; do wait "$one" || die "llc can't translate a part of $1"; done
}

# Sets LLC, OPT, LLD and LLVM_AS to the programs in LLVM_BIN, each of the pinned version.
want_llvm() {
    want=$(pin llvm version)
    [ -n "${LLVM_BIN:-}" ] || die "set LLVM_BIN to the directory with llc, opt, ld.lld and llvm-as of LLVM $want"
    for t in llc opt ld.lld llvm-as; do
        [ -x "$LLVM_BIN/$t" ] || die "there's no $LLVM_BIN/$t"
        case $t in ld.lld) mark="LLD " ;; *) mark="LLVM version " ;; esac
        v=$("$LLVM_BIN/$t" --version 2>/dev/null | sed -n "s/.*$mark\\([0-9.]*\\).*/\\1/p" | head -n 1)
        [ "$v" = "$want" ] || die "$LLVM_BIN/$t is version '$v', and $want is pinned"
    done
    LLC=$LLVM_BIN/llc OPT=$LLVM_BIN/opt LLD=$LLVM_BIN/ld.lld LLVM_AS=$LLVM_BIN/llvm-as
}

# Sets NIKOS_PP, NIKOS_ANALYZER and NIKOS_REPORT to the programs in NIKOS_BIN.
want_nikos() {
    want=$(pin nikos version)
    [ -n "${NIKOS_BIN:-}" ] || die "set NIKOS_BIN to the directory with NIKOS $want"
    for t in ikos ikos-pp ikos-analyzer ikos-report; do
        [ -x "$NIKOS_BIN/$t" ] || die "there's no $NIKOS_BIN/$t"
    done
    v=$("$NIKOS_BIN/ikos" --version 2>/dev/null | sed -n 's/^ikos \([0-9.]*\).*/\1/p' | head -n 1)
    [ "$v" = "$want" ] || die "$NIKOS_BIN/ikos is version '$v', and $want is pinned"
    NIKOS_PP=$NIKOS_BIN/ikos-pp NIKOS_ANALYZER=$NIKOS_BIN/ikos-analyzer NIKOS_REPORT=$NIKOS_BIN/ikos-report
}
