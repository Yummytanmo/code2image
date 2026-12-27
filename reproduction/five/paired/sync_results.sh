#!/usr/bin/env bash
# Transfer only this pilot's artifacts via the active SSH master session.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
sock="${PAIR_SOCKET:-$PWD/.runtime/five/paired/control2}"
remote="${PAIR_REMOTE_ROOT:-/data/$USER/code2image-five-1227}/five/paired"
transport="ssh -o BatchMode=yes -o ConnectTimeout=12 -S $sock"
cd five/paired
mkdir -p results/cap
for id in "$@"; do
    if [[ ! "$id" =~ ^[cs]0[1-4]$ ]]; then exit 1; fi
    rsync --timeout=160 -a --no-owner --no-group --no-perms -e "$transport" "a800-8:$remote/results/cap/$id/" "results/cap/$id/"
    test -s "results/cap/$id/metrics.json" && test -s "results/cap/$id/final.png" || exit 2
    echo "Fetched $id"
done
