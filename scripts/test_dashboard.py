"""Offline smoke test for a Pages project site. Requires Playwright with Chromium."""

import argparse
from contextlib import suppress
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright


PAIRS = ("AD", "EF", "AB", "CD", "AC", "BD")
METRICS = ("count", "position", "joint", "photo", "strict")


def check_images(page, selector, expected):
    images = page.locator(selector)
    assert images.evaluate_all("els => els.map(im => im.getAttribute('src'))") == expected, expected
    page.wait_for_function(
        """s => [...document.querySelectorAll(s)].every(
            im => im.complete && im.naturalWidth && im.getBoundingClientRect().width)""",
        arg=selector,
    )


def check_download(page, anchor, site):
    href = anchor.get_attribute("href")
    with page.expect_download() as info:
        anchor.click()
    assert info.value.path().read_bytes() == (site / href).read_bytes(), href


def check_pairs(page, data):
    assert len(data["cases"]) == page.locator("#cases button").count() == 8
    for pair in PAIRS:
        page.click("#morePairs")
        page.click(f'#modal [data-pair="{pair}"]')
        assert page.locator("#summary .highlighted small").all_text_contents() == list(pair)
        for i, metric in enumerate(METRICS[:4]):
            group = "spatial_count_attr" if metric == "position" else "all"
            r = next(r for r in data["comparisons"] if (r["pair"], r["metric"], r["group"]) == (pair, metric, group))
            assert f'{r["base"]} / {r["n"]} → {r["test"]} / {r["n"]}' in page.locator(".statmeta").nth(i).text_content()
        for c in data["cases"]:
            cid = c["id"]
            page.click(f'[data-case="{cid}"]')
            params = parse_qs(urlsplit(page.url).query)
            assert params["pair"] == [pair] and params["case"] == [cid]
            assert page.text_content("#prompt") == c["prompt"]
            before, after = [c["scores"][key] for key in pair]
            middle = c["intermediate" if pair == "EF" else "draft"]
            frames = [before, middle, after]
            check_images(page, "#pictures img", [f["src"] for f in frames])
            buttons = page.locator("#pictures [data-full]")
            assert buttons.evaluate_all("els => els.map(b => b.dataset.full)") == [f["full"] for f in frames]
            for index, score in [(0, before), (2, after)]:
                counts = " + ".join(map(str, score["counts"]))
                assert counts in page.locator("#pictures figcaption").nth(index).text_content()
            if pair in ("AD", "EF"):
                page.click("#details")
                assert c["prompt"] in page.text_content("#body")
                if pair == "AD":
                    assert c["colorPrompt"] in page.text_content("#body")
                links = page.locator("#body a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
                assert links == ([middle["code"]] if "code" in middle else [])
                page.keyboard.press("Escape")


def check_interactions(page, site):
    page.click('#models [data-pair="EF"]')
    page.click('[data-case="s04"]')
    page.click("#next")
    assert page.locator('[data-case="c01"]').get_attribute("aria-pressed") == "true"
    page.click("#previous")
    assert page.locator('[data-case="s04"]').get_attribute("aria-pressed") == "true"
    for metric in METRICS:
        page.click(f'[data-metric="{metric}"]')
        assert page.locator("#samples tbody tr").count() == 8
        assert parse_qs(urlsplit(page.url).query)["metric"] == [metric]
    page.click('[data-focus="c03"]')
    page.click('[data-view="slide"]')
    page.reload()
    case = page.evaluate("EXPERIMENT.cases.find(c => c.id === 'c03')")
    scores = case["scores"]
    check_images(page, ".slider img", [scores["F"]["src"], scores["E"]["src"]])
    control = page.locator(".slider input")
    for key, value in (("Home", "0"), ("End", "100"), ("ArrowLeft", "99")):
        control.press(key)
        assert control.input_value() == value
        assert page.locator(".slider").evaluate("s => s.style.getPropertyValue('--x')") == value + "%"
    assert parse_qs(urlsplit(page.url).query)["case"] == ["c03"]
    page.locator("#pictures [data-full]").last.click()
    check_images(page, "#modal img", [scores["F"]["full"]])
    check_download(page, page.locator("#modal [download]"), site)
    page.click("#close")
    page.click('[data-view="trio"]')
    page.locator("#pictures .picture").nth(1).click()
    check_images(page, "#modal img", [case["intermediate"]["full"]])
    page.keyboard.press("Escape")
    page.click("#download")
    links = page.locator("#modal [download]")
    assert links.count() == 5
    for i in range(links.count()):
        check_download(page, links.nth(i), site)
    page.click("#close")


def check_trace(page, site, base, cases):
    page.goto(base + "?pair=AD")
    assert page.locator("#process").is_hidden()
    page.click('nav a[href="#process"]')
    assert page.locator("#process").is_visible()
    assert parse_qs(urlsplit(page.url).query)["pair"] == ["EF"]
    assert urlsplit(page.url).fragment == "process"
    page.goto(base + "?pair=EF&case=s01#process")
    assert page.input_value("#traceCase") == "s01"

    frame_count = edited = 0
    for case in cases:
        cid, history = case["id"], case["cap"]["history"]
        page.select_option("#traceCase", cid)
        assert page.locator('#cases [aria-pressed="true"]').get_attribute("data-case") == cid
        assert parse_qs(urlsplit(page.url).query)["case"] == [cid]
        assert page.locator("#process [data-round]").count() == len(history)
        for record in history:
            section = f'#process [data-round="{record["round"]}"]'
            frames = record["frames"]
            frame_count += len(frames)
            assert record["diagnosis"] in page.text_content(section + " .diagnosis")
            if record["code_plan"]:
                assert record["code_plan"] in page.text_content(section + " .diagnosis")
            buttons = page.locator(section + " button[data-step]")
            assert buttons.evaluate_all("els => els.map(b => +b.dataset.step)") == [f["step"] for f in frames]
            check_images(page, section + " button[data-step] img", [f["src"] for f in frames])
            assert all((site / f["full"]).is_file() for f in frames)
            if cid == "s01":
                buttons.first.click()
                check_images(page, "#modal img", [frames[0]["full"]])
                for direction, index in (("next", 1), ("prev", 0)):
                    page.click(f"#modal [data-frame-{direction}]")
                    check_images(page, "#modal img", [frames[index]["full"]])
                page.keyboard.press("Escape")

        first = history[0]
        media = page.locator("#process .edit-media button[data-full]")
        if not case["cap"]["edits"]:
            assert first["action"] == "ACCEPT_AND_FINISH" and len(history) == 1
            assert not media.count() and not page.locator("#process pre code, #openPython").count()
            assert any(note in page.inner_text("#process") for note in ("未编辑", "直接接受"))
            continue
        edited += 1
        original = next(f for f in first["frames"] if f["step"] == first["applied_edit_step"])
        images = [original, first["draft"], first["mask"]]
        assert media.evaluate_all("els => els.map(b => b.dataset.full)") == [f["full"] for f in images]
        check_images(page, "#process .edit-media button[data-full] img", [f["src"] for f in images])
        assert all((site / f["full"]).is_file() for f in images)
        assert page.locator(".repair-note").count() == int(first["code_repaired"]) == int(cid == "c03")
        media.last.click()
        check_images(page, "#modal img", [first["mask"]["full"]])
        page.keyboard.press("Escape")
        page.click("#compareFrames")
        resumed = history[1]["frames"]
        for f in resumed:
            page.click(f'#modal [data-goto="{f["step"]}"]')
            prior = next(p for p in first["frames"] if p["step"] == f["step"])
            check_images(page, "#modal .slider img", [f["full"], prior["full"]])
        control = page.locator("#modal .slider input")
        control.press("End")
        control.press("ArrowLeft")
        assert control.input_value() == "99"
        assert page.locator("#modal .slider").evaluate("s => s.style.getPropertyValue('--x')") == "99%"
        page.keyboard.press("Escape")
        python = (site / first["draft"]["code"]).read_text(encoding="utf-8").strip()
        assert python == first["python"].strip() == page.text_content("#process pre code").strip()
        page.click("#openPython")
        assert page.text_content("#modal pre code").strip() == python
        check_download(page, page.locator("#modal [download]"), site)
        page.keyboard.press("Escape")
    assert (frame_count, edited) == (55, 4)


def check_mobile(page):
    for width in (768, 390, 360, 320):
        page.set_viewport_size({"width": width, "height": 850})
        for pair, cid in (("EF", "s03"), ("AD", "s04")):
            page.click(f'#models [data-pair="{pair}"]')
            page.click(f'[data-case="{cid}"]')
            if pair == "EF":
                assert page.input_value("#traceCase") == cid
                page.select_option("#traceCase", "s01")
                assert page.locator('#cases [data-case="s01"]').get_attribute("aria-pressed") == "true"
            else:
                assert page.locator("#process").is_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, pair)
            outside = page.locator("#cases button, .picture, #stats article, #models button").evaluate_all(
                """els => els.filter(el => {
                    const r = el.getBoundingClientRect();
                    return !r.width || r.left < -1 || r.right > innerWidth + 1;
                }).map(el => el.textContent)"""
            )
            assert not outside, (width, outside)
        page.click('[data-view="slide"]')
        page.locator(".slider input").press("Home")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        page.click('[data-view="trio"]')


def smoke(site):
    """Use a loopback project subdirectory to exercise relative URLs and real downloads."""
    errors = []

    class Files(SimpleHTTPRequestHandler):
        def translate_path(self, path):
            url = urlsplit(path).path
            target = site / url.removeprefix("/code2image/")
            if not url.startswith("/code2image/") or not target.resolve().is_relative_to(site):
                return str(site / "not-found")
            return str(target)

        def log_message(self, *args):
            pass

        def handle(self):
            # Switching a case can cancel in-flight thumbnail requests.
            with suppress(BrokenPipeError, ConnectionResetError):
                super().handle()

    with ThreadingHTTPServer(("127.0.0.1", 0), Files) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/code2image/"
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 960}, reduced_motion="reduce")
        page.set_default_timeout(6000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
        page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
        page.goto(base)
        data = page.evaluate("window.EXPERIMENT")
        for c in data["cases"]:
            for frame in [*c["scores"].values(), c["draft"], *c["cap"]["intermediates"]]:
                for attr in ("src", "full", "code"):
                    if attr in frame:
                        assert (site / frame[attr]).is_file(), frame[attr]
        check_pairs(page, data)
        check_interactions(page, site)
        check_trace(page, site, base, data["cases"])
        check_mobile(page)
        assert not errors, errors
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1] / "_site")
    smoke(parser.parse_args().site.resolve())
    print("Passed 48 comparisons, 55 sampling frames, 4 edits, slider, downloads, metric tables and mobile layout.")
