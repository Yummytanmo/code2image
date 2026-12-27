"""Check exported Code as Pixels demos in an offline browser."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

folder = Path(__file__).resolve().parent / "results/agents/code-as-pixels"
verified = {}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for kind in ("t2i", "ti2i"):
        page = browser.new_page(offline=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((folder / f"{kind}.html").as_uri())
        page.wait_for_function('document.querySelectorAll("#treeThumbs > *").length >= 4', timeout=10000)
        branches = page.evaluate('Object.keys(window.__CAP_STATIC_TREE__.branches)')
        count = page.locator('#treeThumbs > *').count()
        assert len(branches) == 4 and not errors, (branches, errors)
        verified[kind] = {"branches": branches, "rendered_thumbnails": count, "errors": errors}
        page.close()
    browser.close()
(folder / "browser.json").write_text(json.dumps(verified, indent=2) + "\n")
print(verified)
