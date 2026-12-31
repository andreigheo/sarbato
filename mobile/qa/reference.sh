#!/bin/bash
# Import just the active frame. Never rasterise the compressed PDF or replace an existing target.
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $# == 1 && $1 =~ ^M[0-9]{3}$ ]] || { echo "Utilizare — $0 M003" >&2; exit 2; }
id=${1#M}
(( 10#$id >= 1 && 10#$id <= 288 )) || exit 2
folder=docs/mobile/referinte
target="$folder/$1.png"
shopt -s nullglob
if [[ -n ${SARBATO_ALBUM:-} ]]; then
    albums=("$SARBATO_ALBUM")
else
    albums=("$HOME"/.codex/visualizations/*/*/*/*/Sarbato-detalii)
fi
for album in "${albums[@]}"; do
    source_png="$album/Ecrane/Sarbato-$id.png"
    [[ -s $source_png ]] || continue
    cmp -s "$album/Telefon-index.pdf" "$folder/Ecrane.pdf" || continue
    if [[ -e $target || -L $target ]]; then
        cmp "$source_png" "$target" || { echo "Conflict de referință — $target" >&2; exit 1; }
    else
        cp -n "$source_png" "$target"
        cmp "$source_png" "$target"
    fi
    sha256sum "$target"
    exit 0
done
echo "Lipsește albumul original corespunzător. SARBATO_ALBUM indică directorul cu Telefon-index.pdf și Ecrane/." >&2
exit 1
