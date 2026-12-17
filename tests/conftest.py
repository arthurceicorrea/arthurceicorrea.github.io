"""Shared test configuration (pytest), read before any test.

Command-line options:
  --site FOLDER  the site built by ci/build.py (default: _site)
  --axe FILE     axe.min.js from the axe-core npm package (default: ci/node_modules/axe-core/axe.min.js)
Optional variable CHROME_PATH: the path of an installed Chrome; without it, the system's Chrome is used.

Fixtures (values the tests receive by parameter name):
  site_url     the address of a local server serving the built site; one per run
  forged_site  the folder of a site built with the forged articles (tests/forged/articles/) and the forged
               projects (tests/projects.py), in a temporary folder: it never goes in _site/; one per run
  forged_url   the address of a local server serving it; one per run
  browser      a headless Chrome (Playwright); one per run
  axe          the text of axe.min.js
"""
import contextlib
import functools
import http.server
import os
import subprocess
import sys
import threading

import pytest

import helpers
import projects

FORGED = os.path.join(helpers.REPO, 'tests', 'forged', 'articles')
# The forged list of the pins: not in the order of the language files, and without the project "six".
PINNED = ('four', 'one', 'five', 'three', 'two')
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


def build_site(articles, out, *options):
    """Builds a site with the real build and the articles of another folder, without the CVs; options, more of the build's."""
    command = [sys.executable, os.path.join(helpers.REPO, 'ci', 'build.py'), '--articles', str(articles), '--out', str(out), '--no-cv', *options]
    built = subprocess.run(command, cwd=helpers.REPO, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)  # noqa: S603 -- the build, with fixed arguments
    assert built.returncode == 0, 'the build of %s stopped: %s' % (articles, built.stderr.strip())
    return out


@pytest.fixture(scope='session')
def site_url():
    helpers.require_site()
    with serving(helpers.ROOT) as address:
        yield address


@pytest.fixture(scope='session')
def forged_site(tmp_path_factory):
    folder = tmp_path_factory.mktemp('forged')
    return build_site(FORGED, folder / '_site', '--content', str(projects.content_folder(folder / 'content')),
                      '--pins', str(projects.pins_file(folder / 'pins.toml', PINNED)))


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
