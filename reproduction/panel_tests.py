"""Prepare the three real figure IDs referenced by upstream tests in a temporary checkout."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

base = Path(__file__).resolve().parent
repo = base / "agents/NaturePanelForge"
revision = "41db30b58a56d5a24e3abf178e773b16233b0c80"
cache = base / ".runtime/SciPanelForge" / revision
manifest = Path("SciFigure2Code/benchmark_ready/clean_tiny100.json")
rows = sorted(json.loads((repo / manifest).read_text()), key=lambda r: r["panel_id"])
example = next(r for r in rows if r["panel_id"] == "10-1038-s41467-025-66220-x__fig05_b")
files = {"target_png": ("paper_png", "png"), "reference_png": ("refine_png", "png"),
         "reference_code": ("refine_code", "py")}

with tempfile.TemporaryDirectory() as tmp:
    dest = Path(tmp) / "NaturePanelForge"
    if "--fetch" not in sys.argv:
        shutil.copytree(repo, dest, ignore=shutil.ignore_patterns(".git", ".data", "__pycache__"))
    for row in rows[:2] + [example]:
        for key, (directory, ext) in files.items():
            if row != example and key != "target_png":
                continue
            source = f"{directory}/{row['panel_id']}.{ext}"
            path = cache / source
            if "--fetch" in sys.argv:
                if not path.exists():
                    print(source, flush=True)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with urlopen(f"https://huggingface.co/datasets/littlepeachs/SciPanelForge/resolve/{revision}/{source}", timeout=60) as response:
                        data = response.read()
                    if ext == "png":
                        assert data.startswith(b"\x89PNG")
                    path.write_bytes(data)
                continue
            # Keep the release manifest intact. Match the loader's local path mapping.
            target = dest / Path(row[key]).relative_to("/ssd2/liwentao/SciFigureHub")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    if "--fetch" not in sys.argv:
        subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests"],
                       cwd=dest, check=True)
