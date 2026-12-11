"""A site with forged content, for the rules that depend on how much content there is (ADR 16, ADR 18).

The real site has two articles, so a home page cut at two would pass every test of tests/test_static.py.
This file builds, with the real build (ci/build.py, without the CVs), a site with the four forged
articles in tests/forged/articles/ into a temporary folder, and checks: the home page and the four
portfolio pages show exactly the three newest, newest first, the newest featured and the other two on
a line each; the four lists show all four, newest first; and the feed has all four. The articles'
dates, written here again, are chosen so that the order of the file names is not the order of the dates.

It does not need the built site, nor Chrome.

Usage: python -m pytest tests/test_forged.py
"""
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

import helpers
from helpers import ARTICLE_LISTS, CODES

FORGED = os.path.join(helpers.REPO, 'tests', 'forged', 'articles')
# The forged articles, newest first, written here and not read from their headers.
NEWEST_FIRST = ['bravo-is-the-newest', 'delta-is-the-second-newest', 'alpha-is-the-second-oldest', 'charlie-is-the-oldest']
HOME = 3  # articles on the home page: the newest featured and two on a line each
SECTION = {'pt': 'artigos', 'en': 'articles', 'es': 'articulos', 'it': 'articoli'}  # the articles section's anchor
PORTFOLIO = {'index.html': 'en', **{'%s/index.html' % code: code for code in CODES}}


@pytest.fixture(scope='module')
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp('forged') / '_site'
    build = [sys.executable, os.path.join(helpers.REPO, 'ci', 'build.py'), '--articles', FORGED, '--out', str(out), '--no-cv']
    subprocess.run(build, cwd=helpers.REPO, check=True, capture_output=True, stdin=subprocess.DEVNULL)  # noqa: S603 -- the build, with fixed arguments
    return out


def read(site, name):
    with open(os.path.join(site, name), encoding='utf-8') as f:
        return f.read()


def slugs(text):
    return re.findall(r'<a href="/en/articles/([^/"]+)/"', text)


def articles_section(site, name, code):
    found = re.search(r'<section class="sec" id="%s">(.*?)</section>' % SECTION[code], read(site, name), flags=re.S)
    return found.group(1) if found else ''


def test_the_forged_articles_are_the_ones_listed_here():
    assert sorted(n[:-3] for n in os.listdir(FORGED)) == sorted(NEWEST_FIRST)


@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_home_shows_exactly_the_three_newest(site, name, code):
    shown = slugs(articles_section(site, name, code))
    assert shown == NEWEST_FIRST[:HOME], '%s: the articles section shows %s; expected the %d newest, newest first: %s' % (
        name, shown, HOME, NEWEST_FIRST[:HOME])


@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_home_features_the_newest_and_lists_two_more(site, name, code):
    section = articles_section(site, name, code)
    featured = re.findall(r'<article class="entry">(.*?)</article>', section, flags=re.S)
    earlier = re.findall(r'<li>(.*?)</li>', section, flags=re.S)
    assert [slugs(f) for f in featured] == [NEWEST_FIRST[:1]] and [slugs(line) for line in earlier] == [[s] for s in NEWEST_FIRST[1:HOME]], \
        '%s: featured %s, on a line each %s' % (name, [slugs(f) for f in featured], [slugs(line) for line in earlier])


@pytest.mark.parametrize('code', list(CODES))
def test_list_shows_all_four_newest_first(site, code):
    name = '%s/%sindex.html' % (code, ARTICLE_LISTS[code])
    main = read(site, name).split('<main', 1)[1].split('</main>', 1)[0]
    shown = list(dict.fromkeys(slugs(main)))
    assert shown == NEWEST_FIRST, '%s: the list shows %s; expected all four, newest first: %s' % (name, shown, NEWEST_FIRST)


def test_feed_has_all_four(site):
    atom = {'a': 'http://www.w3.org/2005/Atom'}
    entries = ET.fromstring(read(site, 'feed.xml')).findall('a:entry', atom)  # noqa: S314 -- the build's own output
    shown = [re.search(r'/en/articles/([^/]+)/', e.find('a:link', atom).get('href')).group(1) for e in entries]
    assert sorted(shown) == sorted(NEWEST_FIRST), 'feed.xml has %s; expected all four: %s' % (shown, NEWEST_FIRST)


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_each_forged_article_has_its_page(site, slug):
    assert os.path.isfile(os.path.join(site, 'en', 'articles', slug, 'index.html')), '/en/articles/%s/ was not built' % slug
