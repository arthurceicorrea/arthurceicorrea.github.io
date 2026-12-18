"""A site with forged content, for the rules that depend on how much content there is (ADR 16, ADR 18).

The real site has two articles, so a home page cut at two would pass every test of tests/test_static.py.
This file builds, with the real build (ci/build.py, without the CVs), a site with the forged content in
tests/forged/articles/ into a temporary folder (forged_site, in tests/conftest.py): five articles and a
research note. It checks: the home page and the four portfolio pages show exactly the three newest,
newest first, the newest featured and the other two on a line each; the four lists show them all, newest
first, each with its kind, its category and its summary in the language of the list; and the feed has them all. The dates, written here again, are chosen so that the order of the
slugs is not the order of the dates.

The published texts are all of the kind "article", so here is where a research note is seen under its own name:
"Research" above its title, and its label on each list.

The published summaries have none of the characters that HTML keeps for itself, so the oldest article's have them here, a
straight apostrophe in "dell'importatore" among them: the lists escape each one.

The research note has the name a note has in the vault, its title, and a slug that differs from it
(ADR 17). It links an article by the name of the article's file, and the article links it back: each
link leads to the page of the other's slug, which exists. And the body of every forged page, and the
feed, keep the rules of the real site's (tests/helpers.py).

One article, Foxtrot, has every component the body of an article may have, which the published ones do
not: figures in the three formats, footnotes, highlighted code. Here, that it has them all, that each
image is copied as it is and carries the size written below; tests/test_browser.py and
tests/test_a11y.py open its page in Chrome.

The projects are forged too (tests/projects.py, ADR 19): six, in the language files after the real ones, and
a list of the pins with five of them, in another order. The home page and the four portfolio pages show the five
in the order of the list, each with all its texts in the page's language; the sixth, in the files and not in the
list, is nowhere in the site; and the CV, whose HTML is written here without printing it, has the first four. Four
more sites, with one, three, four and six pins, show the home page: the first three projects, and the others under one
control whose summary says how many, in the page's language, with the singular for one; no control with three or
fewer; and the link to the GitHub profile below the projects, outside the control.

The forged groups of skills (tests/projects.py) say where each was used: the label and a link to each project's repository on
GitHub, with its title in the page's language and in the group's order, the project that is not pinned included; the group
used in no project shows no label and no link.

It does not need the built site, nor Chrome.

Usage: python -m pytest tests/test_forged.py
"""
import os
import re
import sys
import tomllib
import xml.etree.ElementTree as ET

import pytest

import forged_site
import helpers
import projects
from conftest import FORGED, PINNED
from helpers import ARTICLE_LISTS, CODES

sys.path.insert(0, os.path.join(helpers.REPO, 'ci'))
import build
import pins

# The forged articles and the research note, newest first, written here and not read from their headers.
NEWEST_FIRST = ['bravo-is-the-newest', 'echo-is-a-research-note', 'delta-is-the-second-newest', 'alpha-is-the-second-oldest',
                'foxtrot-has-every-component', 'charlie-is-the-oldest']
# The article with every component, and its images, with the width and the height each was drawn with.
COMPLETE = 'foxtrot-has-every-component'
IMAGES = {'the-path-of-a-note.png': (1200, 420), 'check-mark.png': (28, 28), 'a-tower-of-blocks.jpg': (900, 1200), 'four-bars.webp': (320, 200)}
# The research note: its slug, the name of its file, and the article it links, which links it back.
NOTE, NOTE_FILE, LINKED = 'echo-is-a-research-note', 'Echo, a Research Note.md', 'delta-is-the-second-newest'
BASE = 'https://arthurceicorrea.dev/'
# The kind and the category of each, written here as well.
KIND_AND_CATEGORY = {
    'bravo-is-the-newest': ('article', 'philosophy-of-technology'), 'echo-is-a-research-note': ('research', 'devops'),
    'delta-is-the-second-newest': ('article', 'philosophy-of-technology'), 'alpha-is-the-second-oldest': ('article', 'devops'),
    'foxtrot-has-every-component': ('article', 'devops'), 'charlie-is-the-oldest': ('article', 'devops'),
}
# The summary of the oldest, in Italian, as its list has it: the file has dell'importatore, "riassunto", & and <.
OLDEST_SUMMARY = ('Un articolo falso, solo per i test dell&#39;importatore: non viene mai pubblicato, '
                  'e il suo &#34;riassunto&#34; ha un &amp; e un &lt;.')
HOME = 3  # articles on the home page: the newest featured and two on a line each
SECTION = {'pt': 'artigos', 'en': 'articles', 'es': 'articulos', 'it': 'articoli'}  # the articles section's anchor
PORTFOLIO = {'index.html': 'en', **{'%s/index.html' % code: code for code in CODES}}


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
    """Each article in a file named by its slug; the research note, in one named by its title; and the images of one article."""
    assert sorted(os.listdir(FORGED)) == sorted([NOTE_FILE, *IMAGES] + [slug + '.md' for slug in NEWEST_FIRST if slug != NOTE])


def test_the_forged_note_is_a_research_note_and_the_links_are_links_between_notes():
    """Read in the sources, since a link written by hand gives the same page."""
    with open(os.path.join(FORGED, NOTE_FILE), encoding='utf-8') as f:
        note = f.read()
    with open(os.path.join(FORGED, LINKED + '.md'), encoding='utf-8') as f:
        linked = f.read()
    assert '\nkind: research\n' in note and '[[%s|' % LINKED in note, 'the forged note should be a research note that links %s with [[ ]]' % LINKED
    assert '[[%s]]' % NOTE_FILE[:-3] in linked, '%s should link the note by the name of its file, with [[ ]]' % LINKED


@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_home_shows_exactly_the_three_newest(forged_site, name, code):
    shown = slugs(articles_section(forged_site, name, code))
    assert shown == NEWEST_FIRST[:HOME], '%s: the articles section shows %s; expected the %d newest, newest first: %s' % (
        name, shown, HOME, NEWEST_FIRST[:HOME])


@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_home_features_the_newest_and_lists_two_more(forged_site, name, code):
    section = articles_section(forged_site, name, code)
    featured = re.findall(r'<article class="entry">(.*?)</article>', section, flags=re.S)
    earlier = re.findall(r'<li>(.*?)</li>', section, flags=re.S)
    assert [slugs(f) for f in featured] == [NEWEST_FIRST[:1]] and [slugs(line) for line in earlier] == [[s] for s in NEWEST_FIRST[1:HOME]], \
        '%s: featured %s, on a line each %s' % (name, [slugs(f) for f in featured], [slugs(line) for line in earlier])


@pytest.mark.parametrize('code', list(CODES))
def test_list_shows_them_all_newest_first(forged_site, code):
    name = '%s/%sindex.html' % (code, ARTICLE_LISTS[code])
    main = read(forged_site, name).split('<main', 1)[1].split('</main>', 1)[0]
    shown = list(dict.fromkeys(slugs(main)))
    assert shown == NEWEST_FIRST, '%s: the list shows %s; expected them all, newest first: %s' % (name, shown, NEWEST_FIRST)


@pytest.mark.parametrize('code', list(CODES))
def test_list_shows_the_kind_and_the_category_of_each_in_its_language(forged_site, code):
    name = '%s/%sindex.html' % (code, ARTICLE_LISTS[code])
    shown = helpers.list_labels(read(forged_site, name))
    expected = {slug: helpers.labels(*both, code) for slug, both in KIND_AND_CATEGORY.items()}
    assert shown == expected, '%s: before each date, the labels %s; expected %s' % (name, shown, expected)


@pytest.mark.parametrize('code', list(CODES))
@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_list_shows_the_summary_of_each_in_its_language(forged_site, slug, code):
    """The check of the real site's lists (tests/test_static.py), on summaries that have what a page escapes."""
    name = '%s/%sindex.html' % (code, ARTICLE_LISTS[code])
    summary = helpers.article_headers(FORGED)[slug]['summary'][code]
    assert helpers.list_shows(read(forged_site, name), slug, summary), '%s: the article %s should be there with the summary %s' % (name, slug, helpers.escaped(summary))


def test_list_escapes_the_apostrophe_and_the_quotation_mark_of_a_summary(forged_site):
    name = 'it/%sindex.html' % ARTICLE_LISTS['it']
    assert '<p>%s</p>' % OLDEST_SUMMARY in read(forged_site, name), '%s: the summary of %s should be written as %s' % (name, NEWEST_FIRST[-1], OLDEST_SUMMARY)


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_page_shows_the_kind_above_the_title_and_the_category_under_it(forged_site, slug):
    kind, category = KIND_AND_CATEGORY[slug]
    expected = (helpers.KIND_LABELS[kind]['en'], helpers.CATEGORY_LABELS[category]['en'] + '; ')
    shown = helpers.frontispiece(page_of(forged_site, slug))
    assert shown == expected, '/en/articles/%s/: above the title and before the date, %s; expected %s' % (slug, shown, expected)


def feed_entries(site):
    """The body of each article as the feed carries it, by slug."""
    atom = {'a': 'http://www.w3.org/2005/Atom'}
    entries = ET.fromstring(read(site, 'feed.xml')).findall('a:entry', atom)  # noqa: S314 -- the build's own output
    return {re.search(r'/en/articles/([^/]+)/', e.find('a:link', atom).get('href')).group(1): e.find('a:content', atom).text for e in entries}


def test_feed_has_them_all(forged_site):
    shown = list(feed_entries(forged_site))
    assert sorted(shown) == sorted(NEWEST_FIRST), 'feed.xml has %s; expected them all: %s' % (shown, NEWEST_FIRST)


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_each_forged_article_has_its_page(forged_site, slug):
    assert os.path.isfile(os.path.join(forged_site, 'en', 'articles', slug, 'index.html')), '/en/articles/%s/ was not built' % slug


def test_research_note_is_published_at_its_slug_not_at_the_name_of_its_file(forged_site):
    built = sorted(os.listdir(os.path.join(forged_site, 'en', 'articles')))
    assert built == sorted(NEWEST_FIRST + ['index.html']), '/en/articles/ has %s; expected the list and one folder for each slug' % built


@pytest.mark.parametrize('source, target, text', [(NOTE, LINKED, 'Delta, the second newest'), (LINKED, NOTE, 'Echo, a Research Note')])
def test_link_between_forged_notes_leads_to_a_page_that_exists(forged_site, source, target, text):
    """[[note]] names the file of a note, and the link leads to the page of the note's slug (ADR 17)."""
    link = '<a href="%sen/articles/%s/">%s</a>' % (BASE, target, text)
    assert link in page_of(forged_site, source), '/en/articles/%s/ should have the link %s' % (source, link)
    assert os.path.isfile(os.path.join(forged_site, 'en', 'articles', target, 'index.html')), 'the link leads to /en/articles/%s/, which was not built' % target


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_body_of_each_forged_page_keeps_the_rules(forged_site, slug):
    """The rules of the real site's body (tests/test_static.py), on a site whose notes link each other."""
    tags = helpers.body_tags(page_of(forged_site, slug))
    problems = helpers.body_link_problems(tags) + helpers.body_resource_problems(tags, '/en/articles/%s/' % slug) + helpers.body_markup_problems(tags)
    assert tags and not problems, '/en/articles/%s/: the body:\n  %s' % (slug, '\n  '.join(problems) or 'not found')


@pytest.mark.parametrize('slug', NEWEST_FIRST)
def test_feed_addresses_of_each_forged_entry_are_whole_and_exist(forged_site, slug):
    body = feed_entries(forged_site)[slug]
    ours = re.findall(r'(?:href|src)="%s([^"#]*)' % re.escape(BASE), body)
    missing = [path for path in ours if not os.path.isfile(os.path.join(forged_site, path + ('index.html' if path.endswith('/') else '')))]
    problems = helpers.feed_body_problems(body, BASE, 'en/articles/%s/' % slug)
    assert not problems and not missing, 'feed.xml: the entry for %s: %s; addresses that do not exist: %s' % (slug, problems, missing)
    assert slug not in (NOTE, LINKED) or ours, 'feed.xml: the entry for %s should carry its link to the other note' % slug


# One mark of each component, as the build writes it: without one of them, the tests in Chrome would pass over it. That
# a line of code is longer than the screen is measured there.
COMPONENTS = {
    'an image as the first thing in the text': r'^<figure><img ',
    'an image in each format': r'(?s)(?=.*\.png")(?=.*\.jpg")(?=.*\.webp")',
    'an image among words': r'<p>[^<]+(?:<[^>]+>[^<]*)*? <img [^>]+> \w',
    'an image after a heading': r'</h2>\s*<figure>',
    'an image inside an item': r'<li>(?:(?!</li>).)*<figure>',
    'code after a heading': r'</h2>\s*<pre',
    'code inside a quotation': r'<blockquote>(?:(?!</blockquote>).)*<pre',
    'code that names no language': r'<pre tabindex="0"><code>',
    'a footnote cited twice': r'\[1:1\]',
    'a footnote cited inside a quotation': r'<blockquote>(?:(?!</blockquote>).)*class="footnote-ref"',
    'a footnote of two paragraphs, with code and an image': r'<li id="fn2"(?:(?!</li>).)*</p>\s*<p>(?:(?!</li>).)*<pre(?:(?!</li>).)*<figure>',
    'a passage in another language': r'lang="la"',
    'a smaller heading': r'<h3',
}


@pytest.mark.parametrize('component', list(COMPONENTS))
def test_the_complete_article_has_every_component(forged_site, component):
    body = page_of(forged_site, COMPLETE).split('<div class="body prose">', 1)[1].split('<nav class="others"', 1)[0].strip()
    assert re.search(COMPONENTS[component], body, flags=re.S), '/en/articles/%s/ should have %s' % (COMPLETE, component)


@pytest.mark.parametrize('name', list(IMAGES))
def test_each_forged_image_is_copied_as_it_is_and_carries_its_size(forged_site, name):
    """The sizes are written here, as the images were drawn, and not read by the code under test."""
    with open(os.path.join(FORGED, name), 'rb') as f, open(os.path.join(forged_site, 'en', 'articles', COMPLETE, name), 'rb') as g:
        assert f.read() == g.read(), '%s: the file in the site is not the one beside the note' % name
    written = re.findall(r'<img src="[^"]*%s" alt="[^"]+" width="(\d+)" height="(\d+)">' % re.escape(name), page_of(forged_site, COMPLETE))
    expected = tuple(str(n) for n in IMAGES[name])
    assert written and set(written) == {expected}, '%s: width and height %s; the image was drawn with %s' % (name, written, expected)


# ---------- the projects (ADR 19) ----------

PROJECTS = {'pt': 'projetos', 'en': 'projects', 'es': 'proyectos', 'it': 'progetti'}  # the projects section's anchor
CV_PROJECTS = 4  # the CV carries the first four of the list


def shown_projects(section, attributes=''):
    """Each entry of a section: (the project whose title it has, its HTML)."""
    found = re.findall(r'<article%s>(.*?)</article>' % attributes, section, flags=re.S)
    return [(next((n for n in projects.NAMES if '<h3>Forged project %s,' % n in article), '?'), article) for article in found]


def project_problems(shown, code, fields):
    """What each project should have and does not: its texts in the language and its repository's address."""
    return ['%s: %s' % (name, piece) for name, article in shown
            for piece in [projects.text(name, field, code) for field in fields] + ['href="%s"' % projects.address(name)] if piece not in article]


@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_page_shows_the_projects_of_the_list_in_its_order(forged_site, name, code):
    """Those of the list and no others: the language files have more, in another order."""
    section = re.search(r'<section class="sec" id="%s">(.*?)</section>' % PROJECTS[code], read(forged_site, name), flags=re.S).group(1)
    shown = shown_projects(section, ' class="entry"')
    assert [project for project, _ in shown] == list(PINNED), '%s: the projects shown are %s; expected those of the list, in its order: %s' % (
        name, [project for project, _ in shown], list(PINNED))
    problems = project_problems(shown, code, projects.FIELDS)
    assert not problems, '%s: missing from the projects: %s' % (name, problems)


def test_project_outside_the_list_is_nowhere_in_the_site(forged_site):
    """Nowhere but in the links of the skills, which go to its repository on GitHub (the tests below)."""
    outside = [name for name in projects.NAMES if name not in PINNED]
    files = [os.path.join(folder, name) for folder, _, names in os.walk(forged_site) for name in names if name.endswith(('.html', '.xml', '.txt'))]
    found = [name for name in files for project in outside
             if projects.address(project) in without_skill_links(read('', name)) or 'Forged project %s,' % project in without_skill_links(read('', name))]
    assert outside and files and not found, 'the projects %s, which are not in the list, are in %s' % (outside, found)


# ---------- the skills: a group used in a project links to its repository on GitHub (roadmap, stage D, item 6) ----------

SKILLS = {'pt': 'competencias', 'en': 'skills', 'es': 'habilidades', 'it': 'competenze'}  # the skills section's anchor


def without_skill_links(page):
    return re.sub(r'<span class="used">.*?</dd>', '</dd>', page, flags=re.S)


def skill_link(name, code):
    """The link to a project, as a group used in it shows it: to its repository, with its title in the language."""
    return '<a href="%s" target="_blank" rel="noopener noreferrer">%s<span class="vh"> (%s)</span></a>' % (
        projects.address(name), projects.text(name, 'title', code), ui(code)['new_tab'])


@pytest.mark.parametrize('group', list(projects.GROUPS))
@pytest.mark.parametrize('name, code', list(PORTFOLIO.items()))
def test_group_of_skills_says_where_it_was_used(forged_site, name, code, group):
    """Its items, then the label and the link to each project, in the order of the group, separated by semicolons; "several" links to
    "six", which is not pinned; "none", to nothing, and has no label. The items are those of the group, written here again."""
    section = re.search(r'<section class="sec" id="%s">(.*?)</section>' % SKILLS[code], read(forged_site, name), flags=re.S).group(1)
    found = re.search(r'<dt>%s</dt>\s*<dd>(.*?)</dd>' % re.escape(projects.group_name(group, code)), section, flags=re.S)
    items = 'Forged skills of group %s in %s.' % (group, code)
    links = projects.GROUPS[group]
    expected = items + (' <span class="used">%s %s.</span>' % (ui(code)['used_in'], '; '.join(skill_link(n, code) for n in links)) if links else '')
    assert found and found.group(1) == expected, '%s: the group %s shows %r; expected %r' % (
        name, group, found.group(1) if found else 'nothing', expected)


@pytest.mark.parametrize('code', list(CODES))
def test_cv_carries_the_first_four_projects_of_the_list(tmp_path, code):
    content = build.load_content(projects.content_folder(tmp_path / 'content'))
    content = pins.arrange(content, pins.load(projects.pins_file(tmp_path / 'pins.toml', PINNED)))
    build.cv_pages(str(tmp_path), content, [], build.page_table(content, []))
    section = read(tmp_path, 'cv-%s.html' % code).split('<h2>%s</h2>' % content[code]['sections']['projects']['title'], 1)[1].split('</section>', 1)[0]
    shown = shown_projects(section)
    assert [project for project, _ in shown] == list(PINNED[:CV_PROJECTS]), 'the CV in %s has the projects %s; expected the first four of %s' % (
        code, [project for project, _ in shown], list(PINNED))
    problems = project_problems(shown, code, ('title', 'meta', 'summary', 'stack', 'role'))
    assert not problems, 'the CV in %s: missing from the projects: %s' % (code, problems)


# ---------- the home page: the first three projects, the others under a control, and the GitHub profile (ADR 19) ----------

HOME_PROJECTS = 3  # projects visible on the home page; the others open in place, under the control
# The pins of the sites below: the first n, not in the order of the language files. A profile has six pins at most.
ORDER = ('six', 'four', 'one', 'five', 'three', 'two')
COUNTS = (1, 3, 4, 6)


def each_count(counts):
    return pytest.mark.parametrize('count, name, code', [pytest.param(n, name, code, id='%d-pins-%s' % (n, name))
                                                         for n in counts for name, code in PORTFOLIO.items()])


on_each_count = each_count(COUNTS)


@pytest.fixture(scope='module')
def sites(tmp_path_factory):
    """A forged site for each number of pins, each built once, the first time a test asks for it."""
    built = {}

    def site(count):
        if count not in built:
            folder = tmp_path_factory.mktemp('pins-%d' % count)
            built[count] = forged_site.build(folder / '_site', ORDER[:count], work=folder)
        return built[count]
    return site


def ui(code):
    with open(os.path.join(helpers.REPO, 'src', 'content', code + '.toml'), 'rb') as f:
        return tomllib.load(f)['ui']


def home_parts(site, name, code):
    """The projects section in three parts: what comes before the control, the control ('' when there is none), and what
    comes after it. The control's own </details> is the last one: the details of its projects close before it."""
    section = re.search(r'<section class="sec" id="%s">(.*?)</section>' % PROJECTS[code], read(site, name), flags=re.S).group(1)
    before, opened, rest = section.partition('<details class="more">')
    control, _, after = rest.rpartition('</details>') if opened else ('', '', '')
    return before, control, after


@on_each_count
def test_home_shows_the_first_three_projects_and_the_others_under_one_control(sites, count, name, code):
    before, control, after = home_parts(sites(count), name, code)
    shown = [project for project, _ in shown_projects(before, ' class="entry"')]
    hidden = [project for project, _ in shown_projects(control, ' class="entry"')]
    pinned = list(ORDER[:count])
    assert shown == pinned[:HOME_PROJECTS] and hidden == pinned[HOME_PROJECTS:], \
        '%s with %d pins: visible %s and under the control %s; expected %s and %s' % (
            name, count, shown, hidden, pinned[:HOME_PROJECTS], pinned[HOME_PROJECTS:])
    assert (control != '') == (count > HOME_PROJECTS), '%s with %d pins: %s' % (
        name, count, 'a control, with nothing to hide' if control else 'no control, with projects to hide')
    assert '<details class="more">' not in after and not shown_projects(after), '%s with %d pins: a second control, or a project after it' % (name, count)


@each_count([n for n in COUNTS if n > HOME_PROJECTS])
def test_control_says_how_many_projects_it_hides_in_the_page_language(sites, count, name, code):
    """One project hidden, with four pins, and three, with six: the singular and the plural, with its number."""
    texts = ui(code)
    assert '{count}' in texts['more_projects'] and not re.search(r'\{count\}|\d', texts['one_more_project']), \
        '%s.toml: more_projects should say {count}, and one_more_project no number: %r, %r' % (code, texts['more_projects'], texts['one_more_project'])
    hidden = count - HOME_PROJECTS
    closed = texts['one_more_project'] if hidden == 1 else texts['more_projects'].replace('{count}', str(hidden))
    expected = '<summary><span class="when-closed">%s</span><span class="when-open">%s</span></summary>' % (closed, texts['fewer_projects'])
    _, control, _ = home_parts(sites(count), name, code)
    found = re.match(r'\s*(<summary>.*?</summary>)', control, flags=re.S)
    assert found and found.group(1) == expected, '%s with %d pins: the control says %s; expected %s' % (
        name, count, found.group(1) if found else 'nothing', expected)


@on_each_count
def test_github_profile_link_is_below_the_projects_outside_the_control(sites, count, name, code):
    texts = ui(code)
    link = ('<p class="profile"><a href="%s" target="_blank" rel="noopener noreferrer">%s<span class="vh"> (%s)</span></a></p>'
            % (helpers.GITHUB_PROFILE, texts['github_profile'], texts['new_tab']))
    before, control, after = home_parts(sites(count), name, code)
    where = after if control else before
    assert where.count(link) == 1 and link not in control and not shown_projects(where.split(link, 1)[1] if link in where else ''), \
        '%s with %d pins: the profile link, %s, should be once, after the last project and outside the control' % (name, count, link)
