#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for id in c01 c02 c03 c04 s01 s02 s03 s04; do
    for i in {1..140}; do
        if grep -q "^OK $id " five/paired/cap_local.log; then break; fi
        if grep -q '^failed ' five/paired/cap_local.log; then exit 2; fi
        sleep 4
    done
    bash five/paired/sync_results.sh "$id"
    if test -s "five/paired/results/genclaw/$id/final.png"; then
        .runtime/agents/bin/python five/paired/eval_pairs.py blind --full --ids "$id"
    fi
done
