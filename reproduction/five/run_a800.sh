#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
source five/a800_env.sh
case "${1:-}" in 5|7) export CUDA_VISIBLE_DEVICES=$1; shift ;; *) exit 2 ;; esac
exec 9>.runtime/five/run.lock
flock -n 9 || exit 3
for i in 1 2 3; do
    line=$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-gpu=memory.free,utilization.gpu --format=csv,noheader,nounits)
    echo "Before run (physical device $CUDA_VISIBLE_DEVICES, free MiB, use %) $line"
    if (( ${line%,*} < 49000 || ${line#*,} > 10 )); then echo "Shared GPU busy";exit 4; fi
    sleep 1
done
timeout 1200s nice -n 8 "$python_bin" -u five/a800_pilot.py "$@"
