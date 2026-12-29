"""Playwright smoke test for a built visual-pilot directory, also via file://."""
import argparse
import itertools
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import sync_playwright


DEFAULT = Path(__file__).resolve().parents[1] / "_site" / "visual-pilot"


def check(site):
    records = json.loads((site / "data/records.json").read_text(encoding="utf-8"))
    trials = {f"{r['scene']}-{r['seed']}-{r['arm']}": r for r in records}
    assets = {r[k] for r in records for k in ("image", "guide")}
    files = {"data/records.csv", "data/summary.csv", "data/records.json", "data/timing.json"}
    with ZipFile(site / "download.zip") as package:
        expected = assets | files | {"index.html", "app.js", "data.js", "style.css", "mark.svg"}
        assert set(package.namelist()) == expected and package.testzip() is None

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        p = browser.new_page(viewport={"width": 1440, "height": 950}, reduced_motion="reduce")
        p.set_default_timeout(7000)
        errors = []
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.on("requestfailed", lambda req: errors.append(req.url) if req.failure != "net::ERR_ABORTED" else None)
        p.goto((site / "index.html").resolve().as_uri())
        assert p.locator("#hypotheses article").count() == p.locator("#rows tr").count() == 6
        assert p.locator("#matrix button").count() == 48
        assert "4 张整图通过" in p.inner_text("#score-note")

        def choose(group, key):
            p.click(f"#{group} [data-key='{key}']")

        def loaded(selector):
            p.wait_for_function("""s => [...document.querySelectorAll(s)].every(
                i=>i.complete && i.naturalWidth===1024 && i.naturalHeight===1024)""", arg=selector)
            return p.locator(selector).evaluate_all("els=>els.map(i=>i.getAttribute('src'))")

        p.select_option("#combination", "all")
        seen = set()
        for scene, seed in itertools.product(("V01", "V02", "V03", "V04"), (42, 137)):
            choose("scenes", scene)
            choose("seeds", seed)
            for mode, field in (("photo", "image"), ("guide", "guide")):
                choose("modes", mode)
                paths = loaded("#gallery img")
                assert len(paths) == 6 and set(paths) == {
                    r[field] for r in records if r["scene"] == scene and r["seed"] == seed}
                seen.update(paths)
        assert seen == assets and len(assets) == 72
        p.click("#promptBtn")
        assert p.inner_text("#promptDialog p") == trials["V04-137-B"]["prompt"]
        p.keyboard.press("Escape")
        p.select_option("#combination", "factor")
        choose("modes", "split")
        assert len(loaded("#gallery img")) == 8
        slider = p.locator("#gallery .drag").first
        slider.press("ArrowRight")
        assert slider.evaluate("e=>e.parentNode.style.getPropertyValue('--pos')") == "51%"
        p.click("#blind")
        assert not p.locator("#gallery .metrics,#gallery .arm").count()
        p.locator("#gallery .capname").first.click()
        assert p.locator("#modal").is_visible() and not p.locator("#modal .detail,#flip").count()
        p.keyboard.press("Escape")
        p.click("#blind")
        assert p.locator("#gallery .metric").count() == 16

        for vote, passed in (("0", 6), ("1", 4), ("2", 3), ("vote", 4)):
            choose("raters", vote)
            assert f"{passed} 张整图通过" in p.inner_text("#score-note")
            values = p.locator("#matrix button").evaluate_all(
                "els=>Object.fromEntries(els.map(b=>[b.dataset.id,b.textContent]))")
            for key, r in trials.items():
                src = r if vote == "vote" else r["judges"][int(vote)]
                assert values[key] == f"{25 * sum(src['scores'])}%"
        p.click('#matrix [data-id="V01-137-GS"]')
        item = trials["V01-137-GS"]
        assert loaded("#modal img") == [item["image"]]
        assert p.locator("#modal .judge p").all_text_contents() == [j["note"] for j in item["judges"]]
        assert p.locator("#modal .detail > .metrics .disputed").count() == 1
        p.keyboard.press("g")
        assert loaded("#modal img") == [item["guide"]]
        p.keyboard.press("ArrowRight")
        assert loaded("#modal img") == [trials["V01-137-B"]["guide"]]
        p.keyboard.press("Escape")
        assert not p.locator("#modal").is_visible()
        for s, seed, group in (("V02", 42, "precision"), ("V01", 137, "outline")):
            p.click(f'[data-example="{s},{seed},{group}"]')
            assert p.input_value("#combination") == group
            last = "GS" if group == "outline" else "SM"
            assert loaded("#gallery img")[-1] == trials[f"{s}-{seed}-{last}"]["image"]

        for width in (390, 320):
            p.set_viewport_size({"width": width, "height": 820})
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            p.locator("#gallery .capname").first.click()
            assert p.locator("#modal").evaluate("d=>d.scrollWidth<=d.clientWidth"), width
            p.click("#modal [data-close]")
        # Chromium ignores the download attribute for some file: links. Test
        # the actual Pages download behavior over an isolated loopback server.
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=site)) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                p.goto(f"http://127.0.0.1:{server.server_port}/?scene=V01&seed=137&group=outline")
                assert loaded("#gallery img")[-1] == item["image"]
                links = p.locator("a[download]").evaluate_all("a=>a.map(i=>i.getAttribute('href'))")
                assert set(links) == files | {"download.zip"}
                for name in sorted(set(links)):
                    with p.expect_download(timeout=15000) as download:
                        p.locator(f'a[href="{name}"]').first.click()
                    assert download.value.path().read_bytes() == (site / name).read_bytes()
            finally:
                server.shutdown()
        assert not errors, errors
        browser.close()
        print("Passed 48 photos, 24 guides, all ratings, modal, slider, blind view, examples and mobile widths")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", nargs="?", type=Path, default=DEFAULT)
    check(parser.parse_args().site)
