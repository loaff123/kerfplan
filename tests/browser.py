"""Optional browser check. Serve only the static allowlist under /kerfplan/."""
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import shutil
import tempfile
import threading
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FILES = ['.nojekyll', 'index.html', 'examples/frame.json', 'examples/frame2.json']
FILES += [f'{base}/{file}' for base in ('results/frame', 'evidence/frame2')
          for file in ('plan.json', 'best-fit.json', 'sheet.svg', 'pieces.csv')]


def stage(dest):
    dest.mkdir(parents=True)
    for name in FILES:
        path = dest / name
        path.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT/name, path)


@contextmanager
def local_site():
    with tempfile.TemporaryDirectory() as work:
        stage(Path(work)/'kerfplan')
        handler = partial(SimpleHTTPRequestHandler, directory=work)
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f'http://127.0.0.1:{server.server_port}/kerfplan/'
            finally:
                server.shutdown()
                thread.join()


def verify(browser, url, folder, width, height):
    page = browser.new_page(viewport=dict(width=width, height=height))
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type in ('error', 'warning') else None)
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.on('requestfailed', lambda r: errors.append(r.url))
    page.goto(url)
    page.reload()
    page.wait_for_selector('#chart .strip')
    assert page.locator('html').get_attribute('lang') == 'en'
    def values(count, cost, loss):
        assert page.locator('.strip').count() == count
        assert page.inner_text('#cost') == cost and page.inner_text('#lost') == loss
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    values(5, '72.80', '140.60')
    assert page.get_by_role('slider', name='Kerf per cut').count() == 1
    assert page.get_by_role('img', name='Piece lengths', exact=False).count() == 5
    page.focus('#width')
    for _ in range(97):
        page.keyboard.press('ArrowRight')
    assert page.locator('.changed').count() == 1 and '3' in page.inner_text('#hint')
    page.click('#reset')
    page.click('#greedy')
    values(6, '76.00', '654.60')
    page.focus('#double')
    page.keyboard.press('Enter')
    values(9, '134.50', '324.80')
    page.screenshot(path=folder/f'combined-{width}.png', full_page=True)
    page.click('#split')
    values(10, '145.60', '281.20')
    page.click('#greedy')
    values(12, '152.00', '1341.40')
    page.click('#opt')
    page.focus('#width')
    for _ in range(96):
        page.keyboard.press('ArrowRight')
    assert page.inner_text('#mm') == '4.16 mm' and not page.locator('.changed').count()
    page.keyboard.press('ArrowRight')
    assert page.locator('.changed').count() == 2 and '6, 7' in page.inner_text('#hint')
    page.click('#lang')
    assert page.locator('html').get_attribute('lang') == 'zh-CN'
    assert page.get_by_role('slider', name='每次切割的锯缝宽度').count() == 1
    assert '合并' in page.inner_text('#opt') and '6, 7' in page.inner_text('#hint')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=folder/f'stress-zh-{width}.png', full_page=True)
    page.click('#reset')
    values(9, '134.50', '324.80')
    for key in ('single', 'double'):
        page.click('#'+key)
        with page.expect_download() as dl:
            page.click('#download')
        base = 'evidence/frame2' if key == 'double' else 'results/frame'
        assert dl.value.path().read_bytes() == (ROOT/base/'pieces.csv').read_bytes()
    for name in FILES:
        if name == '.nojekyll':
            continue
        # Use the browser's connection and trust settings for same-origin assets.
        payload = page.evaluate('''async name => {
            const response = await fetch(name, {cache: "no-store"})
            if (!response.ok) throw Error(name + " HTTP " + response.status)
            return Array.from(new Uint8Array(await response.arrayBuffer()))
        }''', name)
        assert bytes(payload) == (ROOT/name).read_bytes(), name
    assert not errors, errors
    page.close()
    print('PASS', width, height, url, 'assets, keyboard, kerf, Chinese, downloads, console')


def run(url, output):
    output.mkdir(parents=True)
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=shutil.which('chromium')) as browser:
            print(browser.version)
            for viewport in [(1366, 900), (390, 844), (320, 720)]:
                verify(browser, url, output, *viewport)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--stage':
        stage(Path(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == '--live':
        run('https://loaff123.github.io/kerfplan/', Path(sys.argv[2]))
    else:
        with local_site() as site:
            run(site, Path(sys.argv[1]))
