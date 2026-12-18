"""Shared test configuration (pytest), read before any test.

Command-line options:
  --site FOLDER  the site built by ci/build.py (default: _site)
  --axe FILE     axe.min.js from the axe-core npm package (default: ci/node_modules/axe-core/axe.min.js)
Optional variable CHROME_PATH: the path of an installed Chrome; without it, the system's Chrome is used.

Fixtures (values the tests receive by parameter name):
  site_url     the address of a local server serving the built site; one per run
  forged_site  the folder of a site built with the forged articles (tests/forged/articles/) and the forged
               projects (tests/projects.py), by tests/forged_site.py, in a temporary folder: it never goes in
               _site/; one per run
  forged_url   the address of a local server serving it; one per run
  browser      a headless Chrome (Playwright); one per run
  axe          the text of axe.min.js
"""
import contextlib
import functools
import http.server
import os
import threading

import pytest

import helpers
from forged_site import FORGED, PINNED, build, build_site  # noqa: F401 -- the tests import FORGED, PINNED and build_site from here
AXE_ADVICE = pytest.StashKey[set]()


def pytest_addoption(parser):
    parser.addoption('--site', default=os.path.join(helpers.REPO, '_site'), help='folder of the built site (default: _site)')
    parser.addoption('--axe', default=os.path.join(helpers.REPO, 'ci', 'node_modules', 'axe-core', 'axe.min.js'),
                     help='path of axe.min.js (default: ci/node_modules/axe-core/axe.min.js)')


def pytest_configure(config):
    helpers.ROOT = os.path.abspath(config.getoption('--site'))
    config.stash[AXE_ADVICE] = set()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextlib.contextmanager
def serving(folder, handler=Quiet):
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(handler, directory=folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield 'http://127.0.0.1:%d/' % server.server_address[1]
    server.shutdown()


@pytest.fixture(scope='session')
def site_url():
    helpers.require_site()
    with serving(helpers.ROOT) as address:
        yield address


@pytest.fixture(scope='session')
def forged_site(tmp_path_factory):
    folder = tmp_path_factory.mktemp('forged')
    return build(folder / '_site', work=folder)


@pytest.fixture(scope='session')
def forged_url(forged_site):
    with serving(str(forged_site)) as address:
        yield address


@pytest.fixture(scope='session')
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        chrome = os.environ.get('CHROME_PATH')
        instance = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch(channel='chrome')
        yield instance
        instance.close()


@pytest.fixture(scope='session')
def axe(pytestconfig):
    name = pytestconfig.getoption('--axe')
    if not os.path.isfile(name):
        pytest.exit('axe.min.js not found at %s. Run first: make setup' % name, returncode=2)
    with open(name, encoding='utf-8') as f:
        return f.read()


@pytest.fixture(scope='session')
def axe_advice(pytestconfig):
    """axe's best-practice recommendations: only reported at the end; they do not fail."""
    return pytestconfig.stash[AXE_ADVICE]


def pytest_terminal_summary(terminalreporter, config):
    advice = config.stash.get(AXE_ADVICE, set())
    if advice:
        terminalreporter.section('axe: best practices (they do not fail)')
        for line in sorted(advice):
            terminalreporter.write_line(line)
