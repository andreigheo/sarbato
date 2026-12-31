#!/bin/bash
# Comparație numerică 1:1. 0 identic, 1 diferențe, 2 eroare.
set -euo pipefail

fail() {
    printf '%s\n' "$1" >&2
    exit 2
}

(( $# >= 3 && $# % 2 == 1 )) || fail "Utilizare — $0 director Mxxx fișier.png [Mxxx fișier.png ...]"
out=$1
shift
qa=$(cd -- "$(dirname -- "$0")" && pwd)
declare -a frames=()
declare -A captures=() references=()

check_png() {
    local signature
    [[ $1 == *.png && -f $1 && -r $1 ]] || fail "PNG absent sau inaccesibil — $1"
    signature=$(od -An -tx1 -N8 -- "$1") || fail "Citire eșuată — $1"
    [[ ${signature//[[:space:]]/} == 89504e470d0a1a0a ]] || fail "Semnătură PNG invalidă — $1"
}

while (( $# )); do
    frame=$1
    [[ $frame =~ ^M[0-9]{3}$ ]] || fail "Cadru invalid — $frame"
    [[ ! -v captures[$frame] ]] || fail "Cadru duplicat — $frame"
    # M003/android.png este istoric. Reperul validat este formularul gol din retest.
    references[$frame]="$qa/$frame/android.png"
    if [[ $frame == M003 ]]; then references[$frame]="$qa/M003/retest/guard/empty.png"; fi
    check_png "${references[$frame]}"
    check_png "$2"
    frames+=("$frame")
    captures[$frame]=$2
    shift 2
done

mkdir -p -- "$out" || fail "Director indisponibil — $out"
tmp=
trap 'if [[ -n $tmp ]]; then rm -f -- "$tmp"; fi' EXIT
status=0
for frame in "${frames[@]}"; do
    report="$out/$frame.json"
    [[ ! -L $report && ( ! -e $report || -f $report ) ]] || fail "Destinație nesigură — $report"
    # Înlocuim numai fișierul JSON prin redenumire, fără a deschide destinația pentru scriere.
    tmp=$(mktemp -- "$out/.$frame.XXXXXXXX") || fail "Nu pot crea raportul pentru $frame."
    rc=0
    node "$qa/check-retest.cjs" "${references[$frame]}" "${captures[$frame]}" > "$tmp" || rc=$?
    if (( rc > 1 )); then
        fail "$frame — comparație imposibilă."
    fi
    node -e '
        const { changed, max, bounds } = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
        console.log(process.argv[1], "changed=" + changed, "max=" + max, "bounds=" + JSON.stringify(bounds));
    ' "$frame" < "$tmp" || fail "$frame — raport invalid."
    mv -fT -- "$tmp" "$report" || fail "Nu pot salva $report."
    tmp=
    if (( rc == 1 )); then status=1; fi
done
exit "$status"
