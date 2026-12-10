"""Compares, pixel by pixel, two builds of the site (for example, main's and a branch's).

Serves each folder on a local server, opens the same pages in a headless Chrome,
on a phone (390 px) and on a wide screen (1440 px), and takes a full-page screenshot.
The two screenshots of each page must be identical byte for byte: the same Chrome,
with the same pixels, produces the same PNG.

So that the comparison depends neither on the moment of the build nor on the clock:
- the footer's date and year (which come from the last commit) are replaced by a fixed text;
- the browser's time zone and language are fixed (UTC, English), and the home page
  always shows in English;
- animations and transitions are taken to their end before the screenshot.

Usage: python ci/compare_screens.py BEFORE_FOLDER AFTER_FOLDER SCREENSHOTS_FOLDER
       (exits with an error if any screenshot differs; the screenshots go in SCREENSHOTS_FOLDER/before and /after)
Optional variable CHROME_PATH: the path of an installed Chrome.
"""
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

PAGES = {'home': '', 'pt': 'pt/', 'en': 'en/', 'es': 'es/', 'it': 'it/', '404': '404.html'}
WIDTHS = (390, 1440)
FIXED_DATE = """() => {
  document.querySelectorAll('footer time').forEach(t => { t.textContent = 'DATE'; });
  document.querySelectorAll('.year').forEach(y => { y.textContent = '0000'; });
}"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    handler = functools.partial(QuietHandler, directory=folder)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, 'http://127.0.0.1:%d/' % server.server_address[1]


def capture(browser, base, path, width, out):
    ctx = browser.new_context(viewport={'width': width, 'height': 900}, timezone_id='UTC', locale='en-US')
    page = ctx.new_page()
    page.goto(base + path, wait_until='load')
    page.evaluate('document.fonts.ready.then(() => true)')
    page.evaluate(FIXED_DATE)
    page.screenshot(path=out, full_page=True, animations='disabled', caret='hide')
    ctx.close()


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    before, after, out = (os.path.abspath(a) for a in sys.argv[1:])
    for label in ('before', 'after'):
        os.makedirs(os.path.join(out, label), exist_ok=True)
    servers = {label: serve(folder) for label, folder in (('before', before), ('after', after))}
    differ = []
    with sync_playwright() as pw:
        chrome = os.environ.get('CHROME_PATH')
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch(channel='chrome')
        for name, path in PAGES.items():
            for width in WIDTHS:
                files = {}
                for label, (_, base) in servers.items():
                    files[label] = os.path.join(out, label, '%s-%d.png' % (name, width))
                    capture(browser, base, path, width, files[label])
                same = open(files['before'], 'rb').read() == open(files['after'], 'rb').read()
                print(('same      ' if same else 'DIFFERENT ') + '/%s (%d px)' % (path, width))
                if not same:
                    differ.append('/%s (%d px)' % (path, width))
        browser.close()
    for server, _ in servers.values():
        server.shutdown()
    print('\n%s' % ('Screenshots: all identical.' if not differ else 'Screenshots: %d different.' % len(differ)))
    sys.exit(1 if differ else 0)


if __name__ == '__main__':
    main()
