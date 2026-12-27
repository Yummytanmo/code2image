#!/usr/bin/env bash
# Restore the pinned checkouts on a fresh machine. Never reset an existing checkout.
set -euo pipefail
cd "$(dirname "$0")"
while IFS=$'\t' read -r dir url rev sparse; do
    if [[ ! -e "$dir" ]]; then
        git init -q "$dir"
        git -C "$dir" remote add origin "$url"
    fi
    [[ -d "$dir/.git" && $(git -C "$dir" remote get-url origin) == "$url" ]] ||
        { echo "Unexpected checkout: $dir" >&2; exit 1; }
    if ! git -C "$dir" rev-parse --verify HEAD >/dev/null 2>&1; then
        options=()
        if [[ -n "$sparse" ]]; then
            git -C "$dir" config remote.origin.promisor true
            git -C "$dir" config remote.origin.partialclonefilter blob:none
            git -C "$dir" sparse-checkout init --cone
            git -C "$dir" sparse-checkout set "$sparse"
            options+=(--filter=blob:none)
        fi
        git -C "$dir" fetch --depth 1 --no-tags "${options[@]}" origin "$rev"
        git -C "$dir" switch --detach "$rev"
    fi
    [[ $(git -C "$dir" rev-parse HEAD) == "$rev" ]] ||
        { echo "Different revision in $dir. Left unchanged." >&2; exit 1; }
    echo "$dir $rev"
done < sources.tsv
if git -C repos/VIGA submodule status --recursive | grep -E '^[+U]'; then
    echo "VIGA submodule revision has changed. Left unchanged." >&2
    exit 1
fi
git -C repos/VIGA submodule update --init --recursive --depth 1 --jobs 4
NO_WEIGHTS=1 bash repos/codeimagegen/bench/fetch.sh geneval2
