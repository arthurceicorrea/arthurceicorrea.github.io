"""A site with forged content, for the rules that depend on how much content there is (ADR 16, ADR 18).

The real site has two articles, so a home page cut at two would pass every test of tests/test_static.py.
This file builds, with the real build (ci/build.py, without the CVs), a site with the forged content in
tests/forged/articles/ into a temporary folder: four articles and a research note. It checks: the home
page and the four portfolio pages show exactly the three newest, newest first, the newest featured and
the other two on a line each; the four lists show them all, newest first; and the feed has them all. The
dates, written here again, are chosen so that the order of the slugs is not the order of the dates.

The research note has the name a note has in the vault, its title, and a slug that differs from it
(ADR 17). It links an article by the name of the article's file, and the article links it back: each
link leads to the page of the other's slug, which exists. And the body of every forged page, and the
feed, keep the rules of the real site's (tests/helpers.py).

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
# The forged articles and the research note, newest first, written here and not read from their headers.
NEWEST_FIRST = ['bravo-is-the-newest', 'echo-is-a-research-note', 'delta-is-the-second-newest', 'alpha-is-the-second-oldest', 'charlie-is-the-oldest']
# The research note: its slug, the name of its file, and the article it links, which links it back.
NOTE, NOTE_FILE, LINKED = 'echo-is-a-research-note', 'Echo, a Research Note.md', 'delta-is-the-second-newest'
BASE = 'https://arthurceicorrea.dev/'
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


def page_of(site, slug):
    return read(site, os.path.join('en', 'articles', slug, 'index.html'))


def test_the_forged_articles_are_the_ones_listed_here():
    """Each article in a file named by its slug; the research note, in one named by its title."""
    assert sorted(os.listdir(FORGED)) == sorted([NOTE_FILE] + [slug + '.md' for slug in NEWEST_FIRST if slug != NOTE])


def test_the_forged_note_is_a_research_note_and_the_links_are_links_between_notes():
    """Read in the sources, since no page shows the kind yet and a link written by hand gives the same page."""
    with open(os.path.join(FORGED, NOTE_FILE), encoding='utf-8') as f:
        note = f.read()
    with open(os.path.join(FORGED, LINKED + '.md'), encoding='utf-8') as f:
        linked = f.read()
    assert '\nkind: research\n' in note and '[[%s|' % LINKED in note, 'the forged note should be a research note that links %s with [[ ]]' % LINKED
    assert '[[%s]]' % NOTE_FILE[:-3] in linked, '%s should link the note by the name of its file, with [[ ]]' % LINKED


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
def test_list_shows_them_all_newest_first(site, code):
    name = '%s/%sindex.html' % (code, ARTICLE_LISTS[code])
    main = read(site, name).split('<main', 1)[1].split('</main>', 1)[0]
    shown = list(dict.fromkeys(slugs(main)))
    assert shown == NEWEST_FIRST, '%s: the list shows %s; expected them all, newest first: %s' % (name, shown, NEWEST_FIRST)


def feed_entries(site):
    """The body of each article as the feed carries it, by slug."""
    atom = {'a': 'http://www.w3.org/2005/Atom'}
    entries = ET.fromstring(read(site, 'feed.xml')).findall('a:entry', atom)  # noqa: S314 -- the build's own output
    return {re.search(r'/en/articles/([^/]+)/', e.find('a:link', atom).get('href')).group(1): e.find('a:content', atom).text for e in entries}


def test_feed_has_them_all(site):
    shown = list(feed_entries(site))
    assert sorted(shown) == sorted(NEWEST_FIRST), 'feed.xml has %s; expected them all: %s' % (shown, NEWEST_FIRST)


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_each_forged_article_has_its_page(site, slug):
    assert os.path.isfile(os.path.join(site, 'en', 'articles', slug, 'index.html')), '/en/articles/%s/ was not built' % slug


def test_research_note_is_published_at_its_slug_not_at_the_name_of_its_file(site):
    built = sorted(os.listdir(os.path.join(site, 'en', 'articles')))
    assert built == sorted(NEWEST_FIRST + ['index.html']), '/en/articles/ has %s; expected the list and one folder for each slug' % built


@pytest.mark.parametrize('source, target, text', [(NOTE, LINKED, 'Delta, the second newest'), (LINKED, NOTE, 'Echo, a Research Note')])
def test_link_between_forged_notes_leads_to_a_page_that_exists(site, source, target, text):
    """[[note]] names the file of a note, and the link leads to the page of the note's slug (ADR 17)."""
    link = '<a href="%sen/articles/%s/">%s</a>' % (BASE, target, text)
    assert link in page_of(site, source), '/en/articles/%s/ should have the link %s' % (source, link)
    assert os.path.isfile(os.path.join(site, 'en', 'articles', target, 'index.html')), 'the link leads to /en/articles/%s/, which was not built' % target


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_body_of_each_forged_page_keeps_the_rules(site, slug):
    """The rules of the real site's body (tests/test_static.py), on a site whose notes link each other."""
    tags = helpers.body_tags(page_of(site, slug))
    problems = helpers.body_link_problems(tags) + helpers.body_resource_problems(tags, '/en/articles/%s/' % slug) + helpers.body_markup_problems(tags)
    assert tags and not problems, '/en/articles/%s/: the body:\n  %s' % (slug, '\n  '.join(problems) or 'not found')


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_feed_addresses_of_each_forged_entry_are_whole_and_exist(site, slug):
    body = feed_entries(site)[slug]
    ours = re.findall(r'(?:href|src)="%s([^"#]*)' % re.escape(BASE), body)
    missing = [path for path in ours if not os.path.isfile(os.path.join(site, path + ('index.html' if path.endswith('/') else '')))]
    problems = helpers.feed_body_problems(body, BASE, 'en/articles/%s/' % slug)
    assert not problems and not missing, 'feed.xml: the entry for %s: %s; addresses that do not exist: %s' % (slug, problems, missing)
    assert slug not in (NOTE, LINKED) or ours, 'feed.xml: the entry for %s should carry its link to the other note' % slug
