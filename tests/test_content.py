"""Complete texts in every language (src/content/<language>.toml), and what the build refuses.

Every key in pt.toml must exist in the other three files, with a value of the same kind, also inside
the items of lists, and the lists must have the same length; no text may be empty. It is the same
check that stops ci/build.py (ci/content.py), here with one test per language: deleting a text from
it.toml fails test_texts_are_complete[it] and says which key is missing. The check itself is tested
with a table of defects it must report (an item that disappears, an empty text, a wrong kind), so a
check that reports nothing fails here (ADR 16). So are the refusals of two pages at one address and
two sections with one anchor. It does not need the built site.

It also checks the articles (src/articles/<slug>.md), reading the header here again, and not
through the build: the file name follows the slug rule; the header has title, date and the four
summaries, none empty; the date is not in the future. And it checks that the build (ci/articles.py)
refuses, with a message that names the file and the field, each problem it must refuse (also more
than two articles marked for the CV), and that the page of an article
also published on LinkedIn carries the line "Originally published on LinkedIn". Finally, that a
quotation opening the text becomes the epigraph, with its source, and that the reading time is the
number of words divided by 230, rounded up. And that each planted defect of ci/defects.py can still be planted:
its texts occur exactly once in their files, and the tests that must catch it exist.

Usage: python -m pytest tests/test_content.py
"""
import copy
import datetime
import os
import re
import shutil
import sys
import tomllib

import pytest

import helpers

sys.path.insert(0, os.path.join(helpers.REPO, 'ci'))
import articles
import build
import content as texts

CONTENT = os.path.join(helpers.REPO, 'src', 'content')
# Texts empty on purpose, written here again, and not read from ci/content.py.
EMPTY_ON_PURPOSE = {('en', 'articles.written_in')}


def load(code):
    with open(os.path.join(CONTENT, code + '.toml'), 'rb') as f:
        return tomllib.load(f)


@pytest.mark.parametrize('code', [c for c in helpers.CODES if c != 'pt'])
def test_texts_are_complete(code):
    problems = texts.missing(load('pt'), load(code))
    assert not problems, 'src/content/%s.toml: texts from pt.toml are missing or of another kind:\n  %s' % (code, '\n  '.join(problems))


@pytest.mark.parametrize('code', list(helpers.CODES))
def test_no_text_is_empty(code):
    found = [key for key in texts.empty(load(code)) if (code, key) not in EMPTY_ON_PURPOSE]
    assert not found, 'src/content/%s.toml: empty texts: %s' % (code, found)


# ---------- the parity check: what it must report ----------

REFERENCE = {
    'title': 'Title',
    'section': {'heading': 'Heading', 'text': 'Text'},
    'craft': ['One', 'Two'],
    'projects': [{'title': 'A', 'summary': 'About A'}, {'title': 'B', 'summary': 'About B'}],
    'months': 12,
}


def without(path):
    """REFERENCE with one change, written as (where, value); value None deletes the key."""
    def change(data):
        *parents, last = path[0]
        for key in parents:
            data = data[key]
        if path[1] is None:
            del data[last]
        else:
            data[last] = path[1]
    other = copy.deepcopy(REFERENCE)
    change(other)
    return other


# (the change, a piece of the path the report must name)
PARITY_DEFECTS = {
    'a key that disappears': ((('title',), None), 'title'),
    'a key inside a table': ((('section', 'text'), None), 'section.text'),
    'an item that disappears from a list': ((('projects',), [{'title': 'A', 'summary': 'About A'}]), 'projects'),
    'a key inside a list item': ((('projects', 1, 'summary'), None), 'projects[2].summary'),
    'a text where a list was': ((('craft',), 'One, Two'), 'craft'),
    'a list where a text was': ((('title',), ['Title']), 'title'),
    'a text where a table was': ((('section',), 'Heading'), 'section'),
    'a text where a number was': ((('months',), '12'), 'months'),
}


def test_parity_check_accepts_the_same_texts_and_extra_keys():
    other = copy.deepcopy(REFERENCE)
    other['note'] = 'Only in this language.'
    assert texts.missing(REFERENCE, other) == []


@pytest.mark.parametrize('case', list(PARITY_DEFECTS))
def test_parity_check_reports(case):
    change, where = PARITY_DEFECTS[case]
    problems = texts.missing(REFERENCE, without(change))
    assert any(where in problem for problem in problems), '%s: the parity check reported %s; expected a problem in %s' % (case, problems, where)


@pytest.mark.parametrize('value', ['', '   ', '\n'])
def test_empty_text_is_reported_also_inside_lists(value):
    other = copy.deepcopy(REFERENCE)
    other['projects'][1]['summary'] = value
    assert texts.empty(other) == ['projects[2].summary']


# ---------- what the build refuses in the texts ----------

def content_folder(tmp_path, code=None, old=None, new=None):
    """A copy of src/content/, with old replaced by new in <code>.toml."""
    folder = tmp_path / 'content'
    shutil.copytree(CONTENT, folder)
    if code:
        name = folder / (code + '.toml')
        text = name.read_text(encoding='utf-8')
        assert text.count(old) == 1, '%r should occur once in %s.toml' % (old, code)
        name.write_text(text.replace(old, new), encoding='utf-8')
    return str(folder)


# (language file, text to replace, replacement, what the message must name)
TEXTS_REFUSED = {
    'a missing key': ('it', 'cv_button = ', 'cv_button_x = ', 'intro.cv_button'),
    'an empty text': ('it', 'reply = "', 'reply = "" #', 'contact.reply'),
    'an empty text in pt.toml': ('pt', 'reply = "', 'reply = " " #', 'contact.reply'),
    'a text where a list was': ('it', 'craft = [', 'craft = "DevOps" # [', 'intro.craft'),
    'a list item that disappears': ('it', '[[languages.items]]\nname = "Latino"\nlevel = "base"\n', '', 'languages.items'),
    'invalid TOML': ('es', '[meta]', '[meta', 'es.toml'),
}


def test_build_accepts_the_texts():
    assert set(texts.load(CONTENT)) == set(helpers.CODES)


@pytest.mark.parametrize('case', list(TEXTS_REFUSED))
def test_build_refuses_bad_texts(tmp_path, case):
    code, old, new, where = TEXTS_REFUSED[case]
    with pytest.raises(texts.ContentError) as error:
        texts.load(content_folder(tmp_path, code, old, new))
    assert where in str(error.value) and '%s.toml' % code in str(error.value), 'message without the file or the key: %s' % error.value


def table_with(change):
    """build.page_table on the real texts and articles, with change(content) applied first."""
    content = copy.deepcopy(build.load_content())
    change(content)
    return build.page_table(content, articles.load(ARTICLES, datetime.date.today()))


def test_build_accepts_the_page_table():
    addresses = [path for entry in table_with(lambda c: None).values() for path in entry.paths.values()]
    assert 'it/privacy/' in addresses and 'en/privacy/' in addresses


# (the change, what the message must name)
ADDRESSES_REFUSED = {
    'two pages at one address': (lambda c: c['it']['privacy'].update(path='articoli'), '/it/articoli/'),
    'an address with capitals': (lambda c: c['pt']['privacy'].update(path='Privacidade'), 'pt.toml'),
    'an address with an accent': (lambda c: c['es']['articles'].update(path='artículos'), 'es.toml'),
    'the English list elsewhere': (lambda c: c['en']['articles'].update(path='posts'), 'en.toml'),
}


@pytest.mark.parametrize('case', list(ADDRESSES_REFUSED))
def test_build_refuses_bad_addresses(case):
    change, where = ADDRESSES_REFUSED[case]
    with pytest.raises(texts.ContentError) as error:
        table_with(change)
    assert where in str(error.value), 'message without %s: %s' % (where, error.value)


def test_build_refuses_two_pages_at_one_address_of_any_kind():
    with pytest.raises(texts.ContentError) as error:
        texts.unique_addresses({'one': ['pt/a/', 'en/a/'], 'two': ['en/b/'], 'three': ['en/a/']})
    assert '/en/a/: one, three' in str(error.value) and 'pt/a' not in str(error.value)


ANCHORS_REFUSED = {
    'two sections with one anchor': (('skills', 'progetti'), 'sections.skills'),
    'the anchor of the skip link': (('contact', 'content'), 'the templates'),
    'the anchor of the top': (('education', 'top'), 'the templates'),
}


@pytest.mark.parametrize('case', list(ANCHORS_REFUSED))
def test_build_refuses_repeated_anchors(case):
    (section, anchor), where = ANCHORS_REFUSED[case]
    content = copy.deepcopy(build.load_content())
    content['it']['sections'][section]['id'] = anchor
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    assert where in str(error.value) and 'it.toml' in str(error.value), 'message without the file or the section: %s' % error.value


# ---------- articles: each file's header ----------

ARTICLES = os.path.join(helpers.REPO, 'src', 'articles')
NAMES = sorted(os.listdir(ARTICLES))
# the slug rule, written here again: lowercase letters without accents and digits, a hyphen between the words
SLUG = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*\.md')


@pytest.mark.parametrize('name', NAMES)
def test_article_file_name_is_a_slug(name):
    assert SLUG.fullmatch(name), 'src/articles/%s: the name is the article\'s address; use lowercase letters without accents, digits and hyphens' % name


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_article_header_has_title_date_and_four_summaries(slug):
    header = helpers.article_headers()[slug]
    summary = header.get('summary') or {}
    problems = ([] if isinstance(header.get('title'), str) and header['title'].strip() else ['title'])
    problems += [] if type(header.get('date')) is datetime.date else ['date']
    problems += ['summary.%s' % code for code in helpers.CODES if not str(summary.get(code) or '').strip()]
    assert not problems, 'src/articles/%s.md: missing, empty or invalid in the header: %s' % (slug, ', '.join(problems))


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_article_date_is_not_in_the_future(slug):
    header = helpers.article_headers()[slug]
    tomorrow = datetime.date.today() + datetime.timedelta(days=1)  # one day of slack: the time zone of whoever runs it
    days = [header[k] for k in ('date', 'updated') if type(header.get(k)) is datetime.date]
    assert all(day <= tomorrow for day in days), 'src/articles/%s.md: date in the future: %s' % (slug, days)


# ---------- articles: what the build refuses ----------

TODAY = datetime.date(2026, 11, 27)
GOOD_HEADER = """+++
title = "A title"
date = 2026-08-24

[summary]
en = "Summary."
pt = "Resumo."
es = "Resumen."
it = "Riassunto."
+++
"""


def load_one(tmp_path, text, name='an-article.md'):
    (tmp_path / name).write_text(text, encoding='utf-8')
    return articles.load(str(tmp_path), TODAY)


def test_build_accepts_a_good_article(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + '\nSome *text* with [a link](https://example.org/) and [Deo gratias]{lang=la}.\n')
    html = str(found[0].html)
    assert '<span lang="la">Deo gratias</span>' in html and '<a href="https://example.org/">' in html


REFUSED = {
    'bad slug': ('An_Article.md', GOOD_HEADER + 'Text.\n', 'file name'),
    'no header': ('an-article.md', 'Text.\n', 'header'),
    'no title': ('an-article.md', GOOD_HEADER.replace('title = "A title"\n', ''), 'title'),
    'no date': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24\n', ''), 'date'),
    'date as text': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = "2026-08-24"'), 'date'),
    'future date': ('an-article.md', GOOD_HEADER.replace('2026-08-24', '2026-11-28'), 'future'),
    'missing summary': ('an-article.md', GOOD_HEADER.replace('it = "Riassunto."\n', ''), 'summary.it'),
    'empty summary': ('an-article.md', GOOD_HEADER.replace('"Resumo."', '" "'), 'summary.pt'),
    'unknown field': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\ntags = []'), 'tags'),
    'level-1 heading': ('an-article.md', GOOD_HEADER + '# Title again\n', 'level-1'),
    'image': ('an-article.md', GOOD_HEADER + '![x](https://example.org/x.png)\n', 'image'),
    'http link': ('an-article.md', GOOD_HEADER + '[x](http://example.org/)\n', 'https'),
    'relative link': ('an-article.md', GOOD_HEADER + '[x](/en/)\n', 'https'),
    'style attribute': ('an-article.md', GOOD_HEADER + '[x]{style="color:red"}\n', 'lang'),
    'class': ('an-article.md', GOOD_HEADER + '[x]{.highlight}\n', 'lang'),
    'attribute besides lang': ('an-article.md', GOOD_HEADER + '[x]{lang=la title="t"}\n', 'lang'),
    'markup in title': ('an-article.md', GOOD_HEADER.replace('"A title"', '"A [title](https://example.org/)"') + 'Text.\n', 'title'),
    'empty body': ('an-article.md', GOOD_HEADER, 'empty'),
    'cv as text': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\ncv = "yes"') + 'Text.\n', 'cv'),
    # the refusals that had no test before ADR 16
    'not a markdown file': ('notes.txt', GOOD_HEADER + 'Text.\n', '.md'),
    'header never closed': ('an-article.md', GOOD_HEADER[:-4] + 'Text.\n', 'closes the header'),
    'invalid TOML': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24 x') + 'Text.\n', 'TOML'),
    'empty title': ('an-article.md', GOOD_HEADER.replace('"A title"', '"  "') + 'Text.\n', 'title'),
    'updated before date': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\nupdated = 2026-08-23') + 'Text.\n',
                            'updated'),
    'updated in the future': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\nupdated = 2026-11-28') + 'Text.\n',
                              'future'),
    'linkedin not an article': ('an-article.md', GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\nlinkedin = "https://example.org/"')
                                + 'Text.\n', 'linkedin'),
    'summary not a table': ('an-article.md', GOOD_HEADER.split('[summary]')[0] + 'summary = "Summary."\n+++\nText.\n', 'summary'),
    'summary in another language': ('an-article.md', GOOD_HEADER.replace('it = "Riassunto."', 'it = "Riassunto."\nfr = "Résumé."') + 'Text.\n',
                                    'summary.fr'),
    'not a language tag': ('an-article.md', GOOD_HEADER + '[x]{lang=Latin}\n', 'lang'),
}


@pytest.mark.parametrize('case', list(REFUSED))
def test_build_refuses_a_bad_article(tmp_path, case):
    name, text, field = REFUSED[case]
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, text, name)
    assert name in str(error.value) and field in str(error.value), 'message without the file or the field: %s' % error.value


def test_build_refuses_a_folder_without_articles(tmp_path):
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(tmp_path), TODAY)
    assert 'no article' in str(error.value)


def test_build_refuses_more_than_two_articles_in_the_cv(tmp_path):
    marked = GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\ncv = true') + 'Text.\n'
    for name in ('one.md', 'two.md'):
        (tmp_path / name).write_text(marked, encoding='utf-8')
    assert [a.slug for a in articles.load(str(tmp_path), TODAY) if a.cv] == ['two', 'one']
    (tmp_path / 'three.md').write_text(marked, encoding='utf-8')
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(tmp_path), TODAY)
    assert 'cv = true' in str(error.value) and 'three' in str(error.value), 'message without the field or the articles: %s' % error.value


def test_build_escapes_html_written_in_an_article(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + 'A <script>alert(1)</script> and <b style="x" onclick="y">bold</b>.\n\n<div>block</div>\n\n'
                     '[x]{lang=la onclick="go()"}\n')
    html = str(found[0].html)
    assert '<script' not in html and '<b ' not in html and '<div' not in html and '&lt;script&gt;' in html
    assert 'onclick=' not in html.replace('onclick=&quot;', ''), 'an on…= attribute got into the HTML: %s' % html


# ---------- articles: epigraph and reading time ----------

def test_quotation_that_opens_the_text_is_the_epigraph(tmp_path):
    """A quotation that opens the body becomes the epigraph; the last paragraph, if it starts with a dash, is the source."""
    found = load_one(tmp_path, GOOD_HEADER + '> *[Sapientis est ordinare.]{lang=la}*\n>\n> — Saint Thomas Aquinas, *SCG* I, 1\n\nText.\n')[0]
    assert str(found.epigraph) == ('<figure class="epigraph">\n<blockquote>\n<p><em><span lang="la">Sapientis est ordinare.</span></em></p>\n'
                                   '</blockquote>\n<figcaption>— Saint Thomas Aquinas, <em>SCG</em> I, 1</figcaption>\n</figure>\n')
    assert str(found.text) == '<p>Text.</p>\n' and '<blockquote>' in str(found.html), \
        'the rest of the body should come without the epigraph, and the feed\'s body with it: %s' % found.text


def test_quotation_without_source_and_quotation_later_are_not_split(tmp_path):
    lone = load_one(tmp_path, GOOD_HEADER + '> Only a quotation.\n\nText.\n')[0]
    later = load_one(tmp_path, GOOD_HEADER + 'Text.\n\n> A quotation.\n', 'later.md')
    later = [a for a in later if a.slug == 'later'][0]
    assert '<figcaption>' not in str(lone.epigraph) and '<p>Only a quotation.</p>' in str(lone.epigraph)
    assert later.epigraph is None and '<blockquote>' in str(later.text), 'only the quotation that opens the text is an epigraph'


# words per minute, written here again, and not read from ci/articles.py
WORDS_PER_MINUTE = 230


@pytest.mark.parametrize('count, minutes', [(1, 1), (230, 1), (231, 2), (460, 2), (461, 3), (1766, 8)])
def test_reading_time_is_words_divided_by_230_rounded_up(tmp_path, count, minutes):
    found = load_one(tmp_path, GOOD_HEADER + ' '.join(['word'] * count) + '\n')[0]
    assert (found.words, found.minutes) == (count, minutes), '%d words: %s min; expected %d' % (count, found.minutes, minutes)


def test_reading_time_counts_words_not_markup(tmp_path):
    """Hyphens and apostrophes stay inside the word; dashes, addresses and markup do not count."""
    found = load_one(tmp_path, GOOD_HEADER + "It’s an [Aristotelian-Thomistic](https://example.org/a-b-c/) view — **really**.\n")[0]
    assert found.words == 5, 'expected 5 words (It’s, an, Aristotelian-Thomistic, view, really): %d' % found.words


# ---------- articles: the LinkedIn line ----------

def test_article_published_on_linkedin_says_so(tmp_path):
    """No article today has the linkedin field; the page of one that has it says where and when it came out."""
    url = 'https://www.linkedin.com/pulse/an-article/'
    posts = load_one(tmp_path, GOOD_HEADER.replace('date = 2026-08-24', 'date = 2026-08-24\nlinkedin = "%s"' % url) + 'Text.\n')
    content = build.load_content()
    table = build.page_table(content, posts)
    entry = table['article:an-article']
    html = build.environment().get_template('article.html').render(
        page=build.head(entry, 'en', content), editions=[build.edition('en', content)], current_page='article:an-article',
        post=entry.post, **build.shared_context(content, TODAY, table, posts))
    line = 'Originally published on <a href="%s" target="_blank" rel="noopener noreferrer">LinkedIn' % url
    assert line in html and '"sameAs": "%s"' % url in html and 'on <time datetime="2026-08-24">August 24, 2026</time>.' in html


# ---------- the personal-data detector (ADR 16) ----------

# Phone numbers the detector must catch, in the formats in use in Brazil and in the international format.
PHONES = [
    '+55 11 91234-5678', '+55 (11) 91234-5678', '+5511912345678', '+55 11 3123 4567', '+1 415 555 0100', '+1 (415) 555-0100',
    '+39 06 1234 5678', '(11) 91234-5678', '(11)91234-5678', '(11) 3123-4567', '11 91234-5678', '11 3123 4567', '11.91234.5678',
    '91234-5678', '9 1234-5678', '912345678', '<a href="tel:+5511912345678">call</a>', 'TEL:+55',
]
# What the site does write and the detector must leave alone: dates, times, versions, references, commits.
NOT_PHONES = [
    '2026-08-24', '2026-11-25T00:00:00-03:00', '<time datetime="2026-08-24">24 agosto 2026</time>', 'February 2023 to December 2027',
    '2023-2027', 'UTC−3', 'Page 1 of 2', 'Jas 1:17', 'Prov 19:14', 'SCG III, 123', 'markdown-it-py 4.3.0', '1766 words, 8 min read',
    '38894b2', 'b871fe8a5d9c0e1f2a3b4c5d6e7f8091a2b3c4d5', 'tag:arthurceicorrea.dev,2026-11-25:articles', '2nd place, 2025', 'C++ and C#',
]


@pytest.mark.parametrize('text', PHONES)
def test_detector_finds_the_phone_number(text):
    assert helpers.phones(text), 'the detector missed a phone number: %r' % text


@pytest.mark.parametrize('text', NOT_PHONES)
def test_detector_leaves_other_numbers_alone(text):
    assert not helpers.phones(text), 'the detector took %r for a phone number' % helpers.phones(text)


# ---------- published addresses only grow (ADR 16) ----------

def test_published_list_only_grows():
    """Every address in tests/published.txt on main is still in it: a published article is never removed, even with
    its line. The pipeline fetches main for this; on a machine, git fetch origin main brings it up to date."""
    import subprocess
    try:
        on_main = subprocess.run(['git', 'show', 'origin/main:tests/published.txt'], cwd=helpers.REPO,  # noqa: S607 -- git, with fixed arguments
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        pytest.fail('could not read tests/published.txt on origin/main (run git fetch origin main): %s' % getattr(error, 'stderr', error))
    before = [line.strip() for line in on_main.splitlines() if line.strip() and not line.startswith('#')]
    gone = [address for address in before if address not in helpers.published()]
    assert not gone, 'tests/published.txt lost addresses that are published on main: %s; a published address never disappears' % gone


# ---------- the planted defects can still be planted (ci/defects.py) ----------

import defects  # noqa: E402 -- ci/ is on the path above


@pytest.mark.parametrize('row', defects.DEFECTS, ids=lambda row: row.number)
def test_planted_defect_can_still_be_planted(row):
    """Each row of ci/defects.py: every edit's text occurs exactly once in its file, so a change that would make
    the defect silently inapplicable fails here, in the pull request that made it; and its tests exist."""
    problems = defects.plant_problems(row, helpers.REPO)
    for test in row.tests:
        name, _, function = test.partition('::')
        if not os.path.isfile(os.path.join(helpers.REPO, name)):
            problems.append('%s does not exist' % name)
        elif function and not re.search(r'^def %s\(' % re.escape(function), open(os.path.join(helpers.REPO, name), encoding='utf-8').read(), flags=re.M):
            problems.append('%s has no test %s' % (name, function))
    assert not problems, 'ci/defects.py, defect %s (%s): %s' % (row.number, row.title, '; '.join(problems))
