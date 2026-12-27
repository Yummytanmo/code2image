#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
source five/a800_env.sh
unset REVERIX_API_KEY
case "$1" in
   cap) export CUDA_VISIBLE_DEVICES=7 PAIR_PORT=28977 VLM_PORT=28976 ;;
   flux) export CUDA_VISIBLE_DEVICES=5 PAIR_PORT=28975 ;;
   *) exit 2;;
esac
exec 9>".runtime/five/paired/$1.lock"
flock -n 9 || exit 3
for t in 1 2 3; do
    s=$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-gpu=memory.free,utilization.gpu --format=csv,noheader,nounits)
    echo "GPU $CUDA_VISIBLE_DEVICES free MiB, utilization $s"
    if (( ${s%,*} < 49000 || ${s#*,} > 10 )); then exit 4; fi
    sleep 1
done
export PAIR_TOKEN="$(cat .runtime/five/paired/token)"
exec timeout --kill-after=30s 75m nice -n 8 "$python_bin" -u "five/paired/${1}_server.py"
