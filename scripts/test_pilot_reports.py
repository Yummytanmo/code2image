"""Run after the Pages build, against a file:// copy of the two experiment sites."""
import csv
import sys
from pathlib import Path
from zipfile import ZipFile
from playwright.sync_api import sync_playwright


def check_pairs(page, scene, seed, arms=None):
    assert page.locator('#modes [data-k="both"][aria-pressed="true"]').count() == 1
    trials = page.evaluate('''([scene, seed]) => round3.trials.filter(
        r => r.scene === scene && r.seed === seed)''', [scene, seed])
    expected = {r['arm']: r for r in trials}
    cards = page.locator('#gallery .card').evaluate_all('''cards => cards.map(card => [
        card.querySelector('.tag').textContent,
        Array.from(card.querySelectorAll('img'), i => i.getAttribute('src'))
    ])''')
    shown = [arm for arm, _ in cards]
    if arms is None:
        assert len(shown) == 8 and set(shown) == set(expected), shown
    else:
        assert shown == arms, shown
    for arm, sources in cards:
        trial = expected[arm]
        if trial['aux']:
            assert trial['aux'] in sources, (scene, seed, arm, sources)
            sources.remove(trial['aux'])
        assert sources == [trial['guide'], trial['image']], (scene, seed, arm, sources)


def check_pair_layout(page):
    width = page.viewport_size['width']
    cards = page.locator('#gallery .card').all()
    assert len(cards) == 3
    for card in cards:
        images = card.locator('img').all()
        assert len(images) == 2 and all(img.is_visible() for img in images), width
        a, b = [img.bounding_box() for img in images]
        for box in (a, b):
            assert 0 <= box['x'] and box['x'] + box['width'] <= width, (width, box)
        assert (a['x'] + a['width'] <= b['x'] or b['x'] + b['width'] <= a['x'] or
                a['y'] + a['height'] <= b['y'] or b['y'] + b['height'] <= a['y']), (width, a, b)


def check_comparison(page):
    def zoom_sources():
        return page.locator('#large img').evaluate_all("imgs=>imgs.map(i=>i.getAttribute('src'))")

    page.click('#card-2 .media[data-kind="image"]')
    assert zoom_sources() == ['guides/V03-FULL.png', 'images/V03-137-EDIT.png']
    page.click('#zoomModes button[data-k="compare"]')
    assert zoom_sources() == ['images/V03-137-FULL.png', 'images/V03-137-EDIT.png']
    page.keyboard.press('ArrowLeft')
    assert zoom_sources() == ['images/V03-137-FULL.png', 'images/V03-137-ROI.png']
    page.keyboard.press('Escape')
    page.click('#shortcuts [data-k="6"]')
    page.select_option('#baseline', 'EDIT')
    page.select_option('#alternative', 'REF')
    check_pairs(page, 'V03', 137, ['EDIT', 'REF'])
    page.click('#card-1 .media[data-kind="aux"]')
    assert zoom_sources() == ['guides/V03-137-TXT.png', 'images/V03-137-REF.png']
    page.keyboard.press('Escape')
    page.select_option('#alternative', 'EDIT')
    check_pairs(page, 'V03', 137, ['REF', 'EDIT'])


base = Path(sys.argv[1] if len(sys.argv)>1 else '_site/visual-pilot').resolve()
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--no-sandbox','--disable-gpu'])
    page = browser.new_page(viewport={'width':1420,'height':950})
    page.set_default_timeout(15000)
    errors=[]
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('requestfailed',lambda r: errors.append(r.url) if r.failure!='net::ERR_ABORTED' else None)
    for n in [2,3]:
        folder=base/f'round{n}'
        packaged={str(f.relative_to(folder)) for f in folder.rglob('*') if f.is_file() and f.name!='download.zip' and f.suffix!='.webp'}
        with ZipFile(folder/'download.zip') as z:
            assert set(z.namelist())==packaged
            assert z.testzip() is None
        page.goto((folder/'index.html').as_uri())
        assert page.locator('#gallery img').count()>=2,errors
        if n == 3:
            check_pairs(page, 'V03', 137, ['FULL', 'ROI', 'EDIT'])
            check_pair_layout(page)
            check_comparison(page)
        for url in page.locator('a[href]').evaluate_all('as=>as.map(a=>a.getAttribute("href"))'):
            if url.startswith('#'):
                assert page.locator(url).count()==1,url
            elif not url.startswith("?"):
                assert (folder/url.split('#')[0]).is_file(),url
        seen=set()
        for scene in ('V01','V02','V03','V04'):
            page.click(f'#scenes button[data-k="{scene}"]')
            for seed in [42,137]:
                page.click(f'#seeds button[data-k="{seed}"]')
                for option in (['3','4','6'] if n==2 else ['5']):
                    page.select_option('#conditions',option)
                    for mode in ['image','guide','both']:
                        page.click(f'#modes button[data-k="{mode}"]')
                        page.wait_for_function("Array.from(document.querySelectorAll('#gallery img')).every(i=>i.complete&&i.naturalWidth===1024)")
                        if n == 3 and mode == 'both':
                            check_pairs(page, scene, seed)
                        seen.update(page.locator('#gallery img').evaluate_all("a=>a.map(i=>i.getAttribute('src'))"))
        assert seen=={f for f in packaged if f.endswith('.png')},len(seen)
        previews = {str(f.relative_to(folder/'preview').with_suffix('.png')) for f in (folder/'preview').rglob('*.webp')}
        assert previews==seen, 'A preview is missing'
        page.locator('.media').first.click()
        title=page.inner_text('#current')
        page.keyboard.press('ArrowRight')
        assert page.inner_text('#current')!=title
        page.keyboard.press('Escape')
        assert not page.locator('dialog').is_visible()
        if n==3:
            with (folder/'summary.csv').open(encoding='utf-8-sig') as f:
                table=list(csv.DictReader(f))
            for index in range(-1,3):
                page.click(f'#raters button[data-k="{index}"]')
                lines=page.locator('#summary tr').evaluate_all('rows=>rows.map(row=>Array.from(row.querySelectorAll("td")).map(td=>td.innerText))')
                for row,cells in zip(table,lines,strict=True):
                    for k,txt in zip(['L','S','M','D','R','P','LSM','LSMDR','ALL'],cells[:-1],strict=True):
                        assert txt==row[k+('' if index==-1 else '_'+'ABC'[index])]+' / 8'
            assert page.locator('#matrix td button').count()==64
            page.click('#modes button[data-k="image"]')
            page.click('#matrix button[data-arm="REF"][data-seed="42"][data-scene="V01"]')
            assert page.locator('#gallery img').count()==5
            check_pairs(page, 'V01', 42, ['FULL', 'REF'])
            page.click('#modes button[data-k="blind"]')
            assert not page.locator('#gallery .tag,#gallery details,#gallery .scores').count()
            page.goto((folder/'index.html').as_uri()+'?scene=V03&arm=EDIT&seed=137')
            check_pairs(page, 'V03', 137, ['FULL', 'EDIT'])
            assert page.locator('#gallery img').last.get_attribute('src')=='images/V03-137-EDIT.png'
        page.goto((folder/'index.html').as_uri())
        page.screenshot(path=str(base.parent.parent/f'round{n}-desktop.png'))
        for width in (390,320):
            page.set_viewport_size(dict(width=width,height=876))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,n)
            if n == 3:
                check_pair_layout(page)
            if width==390:page.screenshot(path=str(base.parent.parent/f'round{n}-mobile.png'))
        page.set_viewport_size(dict(width=1420,height=950))
        assert not errors,errors
        print(f'Round {n} passed: {len(seen)} images, links, archive, interactions, desktop and mobile.')
    from functools import partial
    from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
    from threading import Thread
    with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler, directory=base)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            for n in [2,3]:
                page.goto(f'http://127.0.0.1:{server.server_port}/round{n}/')
                assert page.evaluate('''Array.from(document.querySelectorAll('#gallery img')).every(
                   im=>im.naturalWidth===640 && im.src.endsWith('.webp'))''')
                page.locator('.media').first.click()
                page.wait_for_function("document.querySelector('dialog img').naturalWidth===1024")
                assert page.locator('dialog img').first.get_attribute('src').endswith('.png')
                page.keyboard.press('Escape')
        finally:
            server.shutdown()
    assert not errors,errors
    print("Verified lightweight web cards and unmodified full-size zoom images in both studies.")
    browser.close()
