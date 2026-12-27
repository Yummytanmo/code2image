#!/usr/bin/env bash
# Standalone fourth stage. Run only in a CUDA environment with local model weights.
set -euo pipefail
cd "$(dirname "$0")"
case "$#" in
  1) ;;
  *) echo 'Usage: bash stage4.sh /absolute/path/to/model' >&2; exit 2 ;;
esac
weights="$(cd "$1" && pwd)"
missing=0
for f in SD3-Base/{model_index.json,scheduler/scheduler_config.json,transformer/config.json,vae/config.json,text_encoder/config.json,text_encoder_2/config.json,text_encoder_3/config.json,tokenizer,tokenizer_2,tokenizer_3} SD3-ControlNet-Canny/config.json; do
  if [[ ! -e "$weights/$f" ]]; then echo "Missing $f" >&2; missing=1; fi
done
for d in SD3-Base/{transformer,vae,text_encoder,text_encoder_2,text_encoder_3} SD3-ControlNet-Canny; do
  if ! compgen -G "$weights/$d/*.safetensors" >/dev/null; then echo "Missing $d/*.safetensors" >&2; missing=1; fi
done
(( missing == 0 )) || exit 3
for f in frame000.png entity_info.json default_orientation_info.json; do
  [[ -s results/$f ]] || { echo "Missing results/$f. First run bash run.sh" >&2; exit 4; }
done
here="$PWD"
script="$(cd ../../hybrid/MUSES/inference_code && pwd)/sd3_controlnet.py"
run="$(mktemp -d "$PWD/stage4.XXXXXXXX")"
ln -s "$weights" "$run/model"
mkdir "$run/inference_code"
prompt="$(cat prompt.txt)"
echo "$prompt" > "$run/prompts.txt"
case_dir="$run/output/cpu/1_$prompt"
mkdir -p "$case_dir/rendering"
cp "$here"/results/{entity_info.json,default_orientation_info.json} "$case_dir/"
cp "$here/results/frame000.png" "$case_dir/rendering/"
echo "Staged output in $run"
cd "$run/inference_code"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
python -u "$script" "$run/prompts.txt" cpu 2>&1 | tee "$run/sampler.log"
err="$run/output/error_line_cpu.txt"
if [[ -s "$err" ]]; then cat "$err" >&2; exit 5; fi
for scale in 0.5 0.6 0.7 0.8 0.9; do
  [[ -s "$case_dir/scale_$scale.png" ]] || { echo "Missing scale_$scale.png" >&2; exit 6; }
done
echo "All five files present in $case_dir"
