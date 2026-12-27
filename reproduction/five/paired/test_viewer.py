"""Local-only UI checks for the generated report. No model or internet required."""
from pathlib import Path
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parent
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1380,'height':980})
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('https://**/*',lambda r: r.abort())
    page.goto((here/'compare.html').as_uri())
    page.set_default_timeout(3500)
    assert page.locator('#arms button').count()==6 and page.locator('#strip button').count()==8
    for arm in range(6):
        page.locator('#arms button').nth(arm).click()
        for case in range(8):
            page.locator('#strip button').nth(case).click()
            page.wait_for_function('document.images.length===3 && Array.from(document.images).every(im=>im.complete && im.naturalWidth>0)')
            assert page.locator('#stats article').count()==5
            for link in page.eval_on_selector_all('a', '(els)=>els.map(e=>e.getAttribute("href"))'):
                assert (here/link).exists(),link
    for width in [1366,390]:
        page.set_viewport_size(dict(width=width,height=860))
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    print('OK: 48 views, inputs and links, desktop and mobile widths')
    browser.close()
