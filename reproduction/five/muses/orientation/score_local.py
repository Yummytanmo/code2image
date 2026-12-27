"""Score twelve local renders with a previously authorized, local MUSES checkpoint."""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["HF_HUB_OFFLINE"] = "1"
HERE = Path(__file__).resolve().parent
meta = json.loads((HERE / "author-model.json").read_text())
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("weights", type=Path, help="Local finetuned_clip_epoch_20.pth from the pinned author revision")
args = parser.parse_args()
if not args.weights.is_file():
    parser.error("Missing local weights. This script does not download models.")
expected = meta["file"]["lfs"]
if args.weights.stat().st_size != expected["size"]:
    parser.error("Unexpected checkpoint size")
with args.weights.open("rb") as f:
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
    if h.hexdigest() != expected["sha256"]:
        parser.error("Unexpected checkpoint SHA-256")
    import torch
    from packaging.version import Version
    if Version(torch.__version__) < Version("2.6.0"):
        parser.error("Use a recent, patched PyTorch, at least 2.6")
    f.seek(0)
    state = torch.load(f, map_location="cpu", weights_only=True)
if not isinstance(state,dict) or not all(isinstance(v,torch.Tensor) for v in state.values()):
    raise TypeError("Expected a tensor-only CLIP state_dict")
from clip import tokenize
from clip.clip import _transform
from clip.model import CLIP
from PIL import Image

# OpenAI ViT-B/32 architecture. Do not call clip.load(), which can download weights.
model = CLIP(embed_dim=512, image_resolution=224, vision_layers=12,
             vision_width=768, vision_patch_size=32, context_length=77,
             vocab_size=49408, transformer_width=512, transformer_heads=8,
             transformer_layers=12)
model.load_state_dict(state, strict=True)
del state
model.float().eval()
preprocess = _transform(224)
torch.set_num_threads(4)
prompt = "a cat faces camera"
views = json.loads((HERE/"views/manifest.json").read_text())["views"]
with torch.inference_mode():
    text = model.encode_text(tokenize([prompt]))
    text /= text.norm(dim=-1, keepdim=True)
    for info in views:
        with Image.open(HERE / "views" / f'cat_{info["view"]}.png') as im:
            image = model.encode_image(preprocess(im).unsqueeze(0))
        image /= image.norm(dim=-1, keepdim=True)
        info["score"] = float((100.0 * image @ text.T).item())
best = max(views, key=lambda r: r["score"])
report = dict(prompt=prompt, checkpoint_sha256=h.hexdigest(), device="cpu",
              scores=views, chosen=best)
(HERE / "clip-result.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(best))
