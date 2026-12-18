"""Complete texts in every language (src/content/<language>.toml), and what the build refuses.

Every key in pt.toml must exist in the other three files, with a value of the same kind, also inside
the items of lists, and the lists must have the same length; no text may be empty. It is the same
check that stops ci/build.py (ci/content.py), here with one test per language: deleting a text from
it.toml fails test_texts_are_complete[it] and says which key is missing. The check itself is tested
with a table of defects it must report (an item that disappears, an empty text, a wrong kind), so a
check that reports nothing fails here (ADR 16). So are the refusals of two pages at one address and
two sections with one anchor, of a category that is not in all four languages, and of a kind without its
label in one of them; and of the projects (ADR 19): the texts, each in a table named by its repository's address, the
same in all four languages, and the list of those that show, src/pins.toml, each with its texts (PROJECTS_REFUSED,
PINS_REFUSED). It does not need the built site.

It also checks the articles (src/articles/), reading the YAML header here again, and not through
the build: the header has title, date and the four summaries, none empty; the slug follows its
rule, the kind is one of the two, the category is one of those written here, and publish is true;
the date is not in the future. And it checks that the build (ci/articles.py, with ci/header.py,
ci/parser.py, ci/body.py, ci/images.py and ci/obsidian_syntax.py) refuses, with a message that names the file and
the field, or the line of the file, each problem it must refuse: what YAML reads differently from
what was meant (an unquoted no, a day in quotes, a tag, a table), a day that does not exist, a field written twice, a comment
that shares its line, where YAML cuts a text at a space and a #, a line that starts with a # where a text may
go on, which YAML drops (and the comments on a line of their own that must pass, COMMENTS), a control character, or half of a
character, written as an escape, a line break for YAML that is none in the file, two articles with one
slug (ADR 17), more than two articles marked for the CV, a symbolic link among the articles, and a file
name with an accent as a character of its own; in the body, a
footnote that would be dropped or changed, a block of code in a language Pygments does not know, an
image without alternative text, or that is not a file beside the note, or whose file is damaged, is
not what its name says, is animated, is stored turned or carries more than the image, its metadata
among it (FILES_REFUSED), a text that opens with what cannot be a
drop cap, a link to a note that is not published, and the rest of Obsidian's syntax (REFUSED,
IMAGES_REFUSED), with a table of texts that look like that syntax and must pass (TEXT_NOT_SYNTAX), and
one of the characters after which a # is no tag for Obsidian, each tried both ways: the # after it
published as written, and a tag on the same line still refused (NO_TAG_AFTER). What the build writes for each of those: the
footnotes, numbered and linked both ways, with whole addresses in the feed; code highlighted with
classes and no style, its text unchanged; an image at the article's own address, with the width and
the height of its file, in a <figure> when it is alone in its paragraph; a link between
notes that leads to the slug of the note whose file it names. That the address
comes from the slug field, whatever the file's name, and that the page of an article
also published on LinkedIn carries the line "Originally published on LinkedIn". Finally, that a
quotation opening the text becomes the epigraph, with its source, and that the reading time is the
number of words divided by 230, rounded up. And that each planted defect of ci/defects.py can still be planted:
its texts occur exactly once in their files, and the tests that must catch it exist. And that each font
file has its row, with its SHA-256, in the recipe of the fonts (ci/fonts.py). And that no page of PAGES, in tests/helpers.py,
is missing from the addresses that Lighthouse (ci/lighthouserc.json), the monitoring (ci/monitor.py) and axe (tests/test_a11y.py) open.

Usage: python -m pytest tests/test_content.py
"""
import ast
import copy
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

import pytest
import yaml

import forged_site
import helpers
import pictures
import projects
import test_a11y
from conftest import FORGED

sys.path.insert(0, os.path.join(helpers.REPO, 'ci'))
import articles
import build
import content as texts
import fonts
import header as reader
import parser
import pins

CONTENT = os.path.join(helpers.REPO, 'src', 'content')
# The site's address and the name of a footnote's way back, which the build hands to the articles: written here
# again, and not read from ci/build.py or from the language files.
SITE = 'https://arthurceicorrea.dev/'
BACK = 'Back to reference {n}'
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
    'repositories': {'https://github.com/owner/name': {'role': 'Role'}},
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
    'a table named by an address': ((('repositories', 'https://github.com/owner/name'), None), 'repositories."https://github.com/owner/name"'),
    'a key inside a table named by an address': ((('repositories', 'https://github.com/owner/name', 'role'), None),
                                                 'repositories."https://github.com/owner/name".role'),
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
    return build.page_table(content, articles.load(ARTICLES, datetime.date.today(), CATEGORIES, SITE, BACK))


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


# ---------- the categories (ADR 17): the keys of [categories] in the language files ----------

# The categories an article may have, written here again, and not read from the language files.
CATEGORIES = ['devops', 'philosophy-of-technology']


def test_build_accepts_the_categories():
    assert texts.categories(build.load_content()) == CATEGORIES


@pytest.mark.parametrize('code', list(helpers.CODES))
def test_every_category_has_a_label_in_the_language(code):
    labels = load(code)['categories']
    assert sorted(labels) == sorted(CATEGORIES) and all(isinstance(label, str) and label.strip() for label in labels.values()), \
        'src/content/%s.toml: [categories] should give a label to each of %s: %s' % (code, CATEGORIES, labels)


# (the change, what the message must name)
CATEGORIES_REFUSED = {
    'a category in one language only': (lambda c: c['en']['categories'].update(security='Security'), '[categories] security is not in pt.toml'),
    'a category missing from one language': (lambda c: c['it']['categories'].pop('devops'), '[categories] devops is not in it.toml'),
    'a label that is not a text': (lambda c: c['es']['categories'].update(devops=['DevOps']), 'es.toml: [categories] devops should be a text'),
    'no table of categories': (lambda c: c['pt'].pop('categories'), 'pt.toml: the table [categories] is missing'),
}


@pytest.mark.parametrize('case', list(CATEGORIES_REFUSED))
def test_build_refuses_bad_categories(case):
    change, where = CATEGORIES_REFUSED[case]
    content = copy.deepcopy(build.load_content())
    change(content)
    with pytest.raises(texts.ContentError) as error:
        texts.categories(content)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


# ---------- the kinds (ADR 17): the keys of [kinds] in the language files ----------

@pytest.mark.parametrize('code', list(helpers.CODES))
def test_every_kind_has_its_label_in_the_language(code):
    expected = {kind: label[code] for kind, label in helpers.KIND_LABELS.items()}
    assert load(code)['kinds'] == expected, 'src/content/%s.toml: [kinds] should be %s: %s' % (code, expected, load(code)['kinds'])


@pytest.mark.parametrize('kind', ['article', 'research'])
@pytest.mark.parametrize('code', list(helpers.CODES))
def test_build_refuses_a_kind_without_its_label(code, kind):
    """In pt.toml, a refusal of its own; in the other three, the parity check, which compares them with it."""
    content = copy.deepcopy(build.load_content())
    del content[code]['kinds'][kind]
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    where = 'src/content/%s.toml: %s' % (code, '[kinds] has no label for ' + kind if code == 'pt' else 'missing kinds.' + kind)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


# the change, in all four languages alike, which the parity check does not report
KINDS_REFUSED = {
    'no table of kinds': (lambda c: c.pop('kinds'), '[kinds] has no label for article and research'),
    'a label that is not a text': (lambda c: c['kinds'].update(research=['Research']), '[kinds] has no label for research'),
}


@pytest.mark.parametrize('case', list(KINDS_REFUSED))
def test_build_refuses_bad_kinds(case):
    change, where = KINDS_REFUSED[case]
    content = copy.deepcopy(build.load_content())
    for code in helpers.CODES:
        change(content[code])
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    assert 'src/content/pt.toml: ' + where in str(error.value), 'message without %r: %s' % (where, error.value)


# ---------- the projects (ADR 19): their texts, in the language files, and the list of those that show ----------

ONE, SIX = projects.address('one'), projects.address('six')


def forged_content(tmp_path):
    return texts.load(projects.content_folder(tmp_path / 'content'))


def in_every_language(change):
    def changed(content):
        for code in helpers.CODES:
            change(content[code]['projects'])
    return changed


# (the change, what the message must name), on the forged projects
PROJECTS_REFUSED = {
    'the projects as a list, as they were before': (lambda c: [c[code].update(projects=list(c[code]['projects'].values())) for code in helpers.CODES],
                                                    'pt.toml: projects should be tables named by the address'),
    'no projects at all': (lambda c: [c[code].pop('projects') for code in helpers.CODES], 'pt.toml: projects should be tables'),
    'a text outside the tables of the projects': (in_every_language(lambda p: p.update(title='Title')), 'pt.toml: projects should be tables'),
    'a project in one language only': (lambda c: [c[code]['projects'].pop(SIX) for code in ('pt', 'es', 'it')], 'pt.toml has no texts for ' + SIX),
    'an address with a slash at the end': (in_every_language(lambda p: p.update({SIX + '/': p.pop(SIX)})), 'pt.toml: [projects."%s/"]' % SIX),
    'the address git clones from': (in_every_language(lambda p: p.update({SIX + '.git': p.pop(SIX)})), 'pt.toml: [projects."%s.git"]' % SIX),
    'the name without the address': (in_every_language(lambda p: p.update({'project-six': p.pop(SIX)})), 'pt.toml: [projects."project-six"]'),
    'a repository twice, in other capitals': (in_every_language(lambda p: p.update({SIX.replace('project', 'Project'): p[SIX]})),
                                              'pt.toml: %s and %s are one repository' % (SIX, SIX.replace('project', 'Project'))),
}


@pytest.mark.parametrize('case', list(PROJECTS_REFUSED))
def test_build_refuses_bad_projects(tmp_path, case):
    change, where = PROJECTS_REFUSED[case]
    content = forged_content(tmp_path)
    change(content)
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    assert 'src/content/' + where in str(error.value), 'message without %r: %s' % (where, error.value)


@pytest.mark.parametrize('code', list(helpers.CODES))
def test_build_refuses_a_project_that_is_not_in_one_language(tmp_path, code):
    """Whether it shows or not. In pt.toml, a refusal of its own; in the other three, the parity check, which compares them with it."""
    content = forged_content(tmp_path)
    del content[code]['projects'][SIX]
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    where = 'src/content/%s.toml%s' % (code, ' has no texts for ' + SIX if code == 'pt' else ': missing projects."%s"' % SIX)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


@pytest.mark.parametrize('code', list(helpers.CODES))
def test_build_refuses_an_empty_text_of_a_project(tmp_path, code):
    """Whether it shows or not: the texts are checked without the list."""
    content = forged_content(tmp_path)
    content[code]['projects'][SIX]['role'] = ' '
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    where = 'src/content/%s.toml: projects."%s".role is empty' % (code, SIX)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


def test_build_refuses_a_repository_twice_in_a_language_file(tmp_path):
    """Written alike, TOML itself refuses it."""
    folder = projects.content_folder(tmp_path / 'content', lambda code: projects.table('six', code) * 2)
    with pytest.raises(texts.ContentError) as error:
        texts.load(folder)
    assert 'src/content/pt.toml' in str(error.value) and SIX in str(error.value), 'message without the file or the repository: %s' % error.value


# ---------- the skills: a group used in a project links to its repository (roadmap, stage D, item 6) ----------

def forged_group(content, code, name):
    """The forged group of that name in a language, and its number among the groups, as the messages count them."""
    groups = content[code]['skills']['groups']
    i = next(i for i, g in enumerate(groups) if g['name'] == projects.group_name(name, code))
    return i + 1, groups[i]


def links_of(name, links, codes=helpers.CODES):
    """A change: the forged group of that name links to these projects (None: to none) in these languages."""
    def change(content):
        for code in codes:
            _, group = forged_group(content, code, name)
            group.pop('projects', None)
            if links is not None:
                group['projects'] = links(code) if callable(links) else links
    return change


TWO = projects.address('two')
# (the change, the group the message must name, and what it must say of it), on the forged groups; the language is pt
# where all four change alike
SKILLS_REFUSED = {
    'a link to a repository without texts': (links_of('one', [projects.address('seven')]), 'one', 'pt',
                                             '%s has no texts in the language files' % projects.address('seven')),
    'an address with a slash at the end': (links_of('one', [ONE + '/']), 'one', 'pt', "'%s/' should be the address of a repository" % ONE),
    'the address git clones from': (links_of('one', [ONE + '.git']), 'one', 'pt', "'%s.git' should be the address of a repository" % ONE),
    'the name without the address': (links_of('one', ['project-one']), 'one', 'pt', "'project-one' should be the address of a repository"),
    'a repository twice': (links_of('several', [TWO, SIX, TWO]), 'several', 'pt', '%s and %s are one repository, twice in the group' % (TWO, TWO)),
    'a repository twice, in other capitals': (links_of('several', [TWO, TWO.replace('project', 'Project')]), 'several', 'pt',
                                              '%s and %s are one repository' % (TWO, TWO.replace('project', 'Project'))),
    'an empty list': (links_of('one', []), 'one', 'pt', 'projects should be a list of addresses, with at least one'),
    'one address, not in a list': (links_of('one', ONE), 'one', 'pt', 'projects should be a list of addresses'),
    'a list with a number': (links_of('one', [1]), 'one', 'pt', 'projects should be a list of addresses'),
}
# a group whose links differ in one language: (the change, the group, the language, what the message must say)
SKILLS_DIFFERENT = {
    'a link in one language only': (links_of('none', [ONE], codes=['es']), 'none', 'es', "links to ['%s'], and pt.toml to None" % ONE),
    'the links in another order in one language': (links_of('several', lambda code: [SIX, TWO] if code == 'en' else [TWO, SIX]), 'several', 'en',
                                                   "links to ['%s', '%s'], and pt.toml to ['%s', '%s']" % (SIX, TWO, TWO, SIX)),
    'another project in one language': (links_of('one', lambda code: [TWO] if code == 'it' else [ONE]), 'one', 'it',
                                        "links to ['%s'], and pt.toml to ['%s']" % (TWO, ONE)),
}


@pytest.mark.parametrize('case', list(SKILLS_REFUSED))
def test_build_refuses_bad_links_of_the_skills(tmp_path, case):
    """Each message names the file, the group, by its number and its name, and the address."""
    change, name, code, said = SKILLS_REFUSED[case]
    content = forged_content(tmp_path)
    change(content)
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    i, _ = forged_group(content, code, name)
    where = 'src/content/%s.toml: skills.groups[%d] (%s): %s' % (code, i, projects.group_name(name, code), said)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


@pytest.mark.parametrize('case', list(SKILLS_DIFFERENT))
def test_build_refuses_links_of_the_skills_that_differ_between_the_languages(tmp_path, case):
    """The parity check lets a language have a key that pt.toml lacks, and compares the kind of a value, not the value."""
    change, name, code, said = SKILLS_DIFFERENT[case]
    content = forged_content(tmp_path)
    change(content)
    with pytest.raises(texts.ContentError) as error:
        texts.check(content)
    i, _ = forged_group(content, code, name)
    where = 'src/content/%s.toml: skills.groups[%d] %s' % (code, i, said)
    assert where in str(error.value), 'message without %r: %s' % (where, error.value)


def test_build_accepts_a_link_to_a_project_that_is_not_pinned(tmp_path):
    """The forged group "several" links to "six", which the forged list of the pins leaves out: the link goes to GitHub."""
    content = forged_content(tmp_path)
    assert SIX in forged_group(content, 'pt', 'several')[1]['projects'] and SIX not in [projects.address(n) for n in forged_site.PINNED]
    linked = texts.linked(content)
    for code in helpers.CODES:
        _, group = forged_group(linked, code, 'several')
        assert group['links'] == [{'repo': projects.address(n), 'title': projects.text(n, 'title', code)} for n in projects.GROUPS['several']]


def test_build_accepts_the_list_of_the_pins():
    """The real list, with the real texts. Which projects it has is not written here: the weekly workflow changes it."""
    listed = pins.load(os.path.join(helpers.REPO, 'src', 'pins.toml'))
    arranged = pins.arrange(build.load_content(), listed)
    for code in helpers.CODES:
        assert [p['repo'] for p in arranged[code]['projects']] == [pin['repository'] for pin in listed]


def pin(repository=ONE, number='1', more=''):
    return '[[pins]]\nrepository = "%s"\nnumber = %s\n%s' % (repository, number, more)


GOOD = pin(SIX, '6')
# (the list, what the message must name)
PINS_REFUSED = {
    'an empty file': ('', 'has no project'),
    'an empty list': ('pins = []\n', 'has no project'),
    'a text where the list was': ('pins = "%s"\n' % ONE, 'has no project'),
    'invalid TOML': (GOOD + '[[pins]\n', 'is not valid TOML'),
    'a file that is not in UTF-8': (b'# \xe9\n' + GOOD.encode(), 'is not valid TOML'),
    'a text beside the number': (GOOD + pin(more='title = "One"\n'), 'pins[2] should have repository and number, and nothing else'),
    'a pin without its number': (GOOD + '[[pins]]\nrepository = "%s"\n' % ONE, 'pins[2] should have repository and number'),
    'a pin without its address': (GOOD + '[[pins]]\nnumber = 1\n', 'pins[2] should have repository and number'),
    'an address where a pin was': ('pins = ["%s"]\n' % ONE, 'pins[1] should have repository and number'),
    'a key outside the pins': ('title = "One"\n' + GOOD, 'title is not expected there'),
    'a number in quotes': (GOOD + pin(number='"1"'), "pins[2]: number = '1' should be a whole number"),
    'a number that is not whole': (GOOD + pin(number='1.0'), 'pins[2]: number = 1.0 should be a whole number'),
    'true in the place of the number': (GOOD + pin(number='true'), 'pins[2]: number = True should be a whole number'),
    'zero': (GOOD + pin(number='0'), 'pins[2]: number = 0 should be a whole number above zero'),
    'a number below zero': (GOOD + pin(number='-1'), 'pins[2]: number = -1 should be a whole number above zero'),
    'a repository twice': (GOOD + pin() + pin(number='2'), 'pins[3] (%s) has the repository of pins[2]' % ONE),
    'a repository twice, in other capitals': (GOOD + pin() + pin(ONE.replace('forged', 'Forged'), '2'), 'has the repository of pins[2]'),
    'a number twice': (GOOD + pin() + pin(projects.address('two'), '1'), 'pins[3] (%s) has the number of pins[2]' % projects.address('two')),
    'a number where the address was': (GOOD + '[[pins]]\nrepository = 1\nnumber = 1\n', 'pins[2]: repository = 1 should be the address'),
    **{'the address %r' % address: (GOOD + pin(address), 'pins[2]: repository = %r should be the address of a repository' % address) for address in (
        ONE + '/', ONE + '.git', ONE + '?tab=readme', ONE + '#readme', ONE + '/tree/main', ONE + ' ', ONE.replace('https', 'http'),
        ONE.replace('github', 'www.github'), ONE.replace('github.com', 'gitlab.com'), ONE.replace('github.com', 'github.com.example.org'),
        ONE.replace('https://', ''), 'https://github.com/forged-owner', 'https://github.com/forged-owner/..', 'https://github.com/-owner/name',
        'https://github.com/forged_owner/name', 'https://github.com/forged-owner/náme', '')},
}


@pytest.mark.parametrize('case', list(PINS_REFUSED))
def test_build_refuses_a_bad_list_of_the_pins(tmp_path, case):
    written, where = PINS_REFUSED[case]
    (tmp_path / 'pins.toml').write_bytes(written if isinstance(written, bytes) else written.encode())
    with pytest.raises(texts.ContentError) as error:
        pins.load(tmp_path / 'pins.toml')
    assert 'src/pins.toml' in str(error.value) and where in str(error.value), 'message without %r: %s' % (where, error.value)


def test_build_stops_without_the_list_of_the_pins(tmp_path):
    """Through the build itself: it says so, and publishes nothing."""
    with pytest.raises(SystemExit) as stopped:
        build.main(['--no-cv', '--pins', str(tmp_path / 'pins.toml'), '--out', str(tmp_path / 'site')])
    assert 'src/pins.toml does not exist' in str(stopped.value.code) and not (tmp_path / 'site').exists()


@pytest.mark.parametrize('address', ['https://github.com/a/b', 'https://github.com/Owner-1/Name.of_the-repository', 'https://github.com/a/a.github.io',
                                     'https://github.com/a/.github'])
def test_build_accepts_an_address_as_github_writes_it(tmp_path, address):
    (tmp_path / 'pins.toml').write_text(pin(address), encoding='utf-8')
    assert pins.load(tmp_path / 'pins.toml') == [{'repository': address, 'number': 1}]


@pytest.mark.parametrize('lost', ['every text', *projects.FIELDS])
def test_build_refuses_a_pin_without_its_texts(tmp_path, lost):
    """Lost in the four languages alike, which no comparison between them sees: each file is named, with the repository."""
    folder = projects.content_folder(tmp_path / 'content', lambda code: projects.table('one', code) + (
        '' if lost == 'every text' else projects.table('six', code, leave_out=lost)))
    with pytest.raises(texts.ContentError) as error:
        pins.arrange(texts.load(folder), pins.load(projects.pins_file(tmp_path / 'pins.toml', ['one', 'six'])))
    for code in helpers.CODES:
        where = 'src/content/%s.toml%s' % (code, ' has no texts for ' + SIX if lost == 'every text' else ': the texts of %s have no %s' % (SIX, lost))
        assert where in str(error.value) and ONE not in str(error.value), 'message without %r: %s' % (where, error.value)


@pytest.mark.parametrize('code', list(helpers.CODES))
def test_build_stops_at_a_pin_without_its_texts_in_one_language(tmp_path, code):
    """Through the build itself: whichever check finds it, the message names the repository and the language file, and no other file."""
    folder = projects.content_folder(tmp_path / 'content', lambda other: '' if other == code else projects.table('six', other))
    with pytest.raises(SystemExit) as stopped:
        build.main(['--no-cv', '--content', str(folder), '--pins', str(projects.pins_file(tmp_path / 'pins.toml', ['six'])), '--out', str(tmp_path / 'site')])
    said = str(stopped.value.code)
    named = [other for other in helpers.CODES if re.search(r'src/content/%s\.toml[^\n]*%s' % (other, re.escape(SIX)), said)]
    assert named == [code] and not (tmp_path / 'site').exists(), 'the message should name %s.toml and %s: %s' % (code, SIX, said)


# ---------- the external addresses the interface may cite (tests/helpers.py) ----------

@pytest.mark.parametrize('url, expected', [
    ('https://github.com/arthurceicorrea', True),
    ('https://github.com/arthurceicorrea/a-repository', True),
    ('https://github.com/CodeSquad-FIAP/a-repository', True),
    ('https://github.com/arthurceicorrea-and-more', False),
    ('https://github.com/arthurceicorrea-and-more/a-repository', False),
    ('https://github.com/CodeSquad-FIAP-and-more/a-repository', False),
    (ONE, False),
])
def test_repository_is_allowed_by_its_owner(url, expected):
    assert helpers.allowed(url) is expected


# ---------- articles: each file's header ----------

ARTICLES = os.path.join(helpers.REPO, 'src', 'articles')
# the slug rule, written here again: lowercase letters without accents and digits, a hyphen between the words
SLUG = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
KINDS = ('article', 'research')
# What was decided for the two articles published before the fields existed (ADR 17).
DECIDED = {
    'built-like-a-production-system': ('article', 'devops'),
    'from-purism-to-prudence': ('article', 'philosophy-of-technology'),
}


@pytest.mark.parametrize('folder', [ARTICLES, FORGED], ids=['src/articles', 'tests/forged/articles'])
def test_every_article_file_has_a_header_with_its_slug(folder):
    """helpers.article_headers() names an article by its slug; a file it could not read comes under the file's name. An image
    beside the articles is none: the forged ones have some, whatever src/articles/ has today."""
    names = sorted(name for name in os.listdir(folder) if name.endswith('.md'))
    headers = helpers.article_headers(folder)
    assert len(headers) == len(names) and not set(headers) & set(names), \
        '%s: %d articles and the headers %s; each needs a YAML header with a slug of its own' % (folder, len(names), sorted(headers))


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_article_header_has_title_date_and_four_summaries(slug):
    header = helpers.article_headers()[slug]
    summary = header.get('summary') or {}
    problems = ([] if isinstance(header.get('title'), str) and header['title'].strip() else ['title'])
    problems += [] if type(header.get('date')) is datetime.date else ['date']
    problems += ['summary.%s' % code for code in helpers.CODES if not str(summary.get(code) or '').strip()]
    assert not problems, 'the article %s, in src/articles/: missing, empty or invalid in the header: %s' % (slug, ', '.join(problems))


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_article_header_has_slug_kind_category_and_publish(slug):
    header = helpers.article_headers()[slug]
    problems = [] if isinstance(header.get('slug'), str) and SLUG.fullmatch(header['slug']) else ['slug']
    problems += [] if header.get('kind') in KINDS else ['kind']
    problems += [] if header.get('category') in CATEGORIES else ['category']
    problems += [] if header.get('publish') is True else ['publish']
    problems += [] if all(isinstance(tag, str) and tag.strip() for tag in header.get('tags', [])) else ['tags']
    assert not problems, 'the article %s, in src/articles/: missing or invalid in the header: %s' % (slug, ', '.join(problems))


@pytest.mark.parametrize('slug', list(DECIDED))
def test_first_two_articles_have_the_kind_and_category_decided(slug):
    header = helpers.article_headers()[slug]
    assert (header.get('kind'), header.get('category')) == DECIDED[slug], \
        'the article %s: kind %r and category %r; decided: %s' % (slug, header.get('kind'), header.get('category'), DECIDED[slug])


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_article_date_is_not_in_the_future(slug):
    header = helpers.article_headers()[slug]
    tomorrow = datetime.date.today() + datetime.timedelta(days=1)  # one day of slack: the time zone of whoever runs it
    days = [header[k] for k in ('date', 'updated') if type(header.get(k)) is datetime.date]
    assert all(day <= tomorrow for day in days), 'the article %s, in src/articles/: date in the future: %s' % (slug, days)


# ---------- articles: what the build refuses ----------

TODAY = datetime.date(2026, 11, 27)
GOOD_HEADER = """---
title: A title
slug: an-article
date: 2026-08-24
kind: article
category: devops
summary:
  en: Summary.
  pt: Resumo.
  es: Resumen.
  it: Riassunto.
publish: true
---
"""


def header(old=None, new=None, slug=None):
    """GOOD_HEADER with old, which must be in it once, replaced by new; and with another slug."""
    text = GOOD_HEADER
    for a, b in ((old, new), ('slug: an-article', slug and 'slug: ' + slug)):
        if b is not None:
            assert text.count(a) == 1, '%r should occur once in GOOD_HEADER' % a
            text = text.replace(a, b)
    return text


def also(line):
    """GOOD_HEADER with one more line, after the date."""
    return header('date: 2026-08-24\n', 'date: 2026-08-24\n%s\n' % line)


def load_one(tmp_path, text, name='an-article.md'):
    (tmp_path / name).write_text(text, encoding='utf-8')
    return articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK)


def test_build_accepts_the_articles():
    found = {a.slug: (a.kind, a.category) for a in articles.load(ARTICLES, datetime.date.today(), CATEGORIES, SITE, BACK)}
    assert sorted(found) == sorted(helpers.article_headers()) and DECIDED.items() <= found.items(), \
        'the build read the articles %s; expected those in src/articles/, with what was decided: %s' % (found, DECIDED)


def test_build_accepts_a_good_article(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + '\nSome *text* with [a link](https://example.org/) and [Deo gratias]{lang=la}.\n')
    html = str(found[0].html)
    assert '<span lang="la">Deo gratias</span>' in html and '<a href="https://example.org/">' in html
    assert (found[0].title, found[0].kind, found[0].category, found[0].tags, found[0].cv) == ('A title', 'article', 'devops', [], False)


def test_build_accepts_every_field_as_obsidian_writes_it(tmp_path):
    """Quoted and unquoted texts, tags as a list in either style, the optional fields, and research."""
    text = header('kind: article', 'kind: research').replace('title: A title', 'title: "A title: with a colon"')
    text = text.replace('publish: true\n', 'publish: true\ncv: true\nupdated: 2026-09-01\ntags:\n  - pipeline\n  - "2026"\n')
    found = load_one(tmp_path, text + 'Text.\n')[0]
    assert (found.title, found.kind, found.tags, found.cv, found.updated) == \
        ('A title: with a colon', 'research', ['pipeline', '2026'], True, datetime.date(2026, 9, 1))
    assert load_one(tmp_path, also('tags: [one, two]') + 'Text.\n')[0].tags == ['one', 'two']


@pytest.mark.parametrize('written, title', [
    ('title: C# and me', 'C# and me'), ('title: The mistake#1', 'The mistake#1'),  # no space before it: YAML starts no comment
    ('title: "The #1 mistake"', 'The #1 mistake'), ("title: 'The #1 mistake'", 'The #1 mistake'),  # in quotes
    ('title: |-\n  The #1 mistake', 'The #1 mistake'), ('title: >-\n  The #1\n  mistake', 'The #1 mistake'),  # a text over lines
    ('title: "The\n  #1 mistake"', 'The #1 mistake'),  # in quotes, a line that starts with a # is text
])
def test_build_reads_a_hash_in_the_header_where_yaml_reads_one(tmp_path, written, title):
    """A # is refused only where YAML starts a comment and drops what follows: after a space, outside quotes."""
    assert load_one(tmp_path, header('title: A title', written) + 'Text.\n')[0].title == title, written


@pytest.mark.parametrize('written, title', [
    ('title: "caf\\xe9 \\x41"', 'caf\xe9 A'), ('title: "a \\"b\\" c"', 'a "b" c'),  # an escape for a letter, and for the quotes
    ('title: "a\\tb"', 'a\tb'), ('title: "a\\_b"', 'a\xa0b'),  # for a tab, which the body may have, and for a no-break space
    ('title: "\\U0001f600"', '\U0001f600'),  # for an emoji, whole
    ("title: 'a\\x1bb'", 'a\\x1bb'), ('title: a\\x1bb', 'a\\x1bb'),  # outside double quotes YAML reads no escape: the characters as written
])
def test_build_reads_an_escape_that_is_no_control_character(tmp_path, written, title):
    """Only a control character is refused: the other escapes are read, and a backslash outside double quotes is a backslash."""
    assert load_one(tmp_path, header('title: A title', written) + 'Text.\n')[0].title == title, written


def test_build_accepts_a_comment_on_a_line_of_its_own_and_an_address_with_a_hash(tmp_path):
    """At the top, between two fields, in a table, under the last field. Where it is refused, since a text may go on there, is in REFUSED."""
    text = also('# updated: 2026-09-01\nlinkedin: https://www.linkedin.com/pulse/a-text#part').replace('---\ntitle', '---\n# at the top\ntitle')
    text = text.replace('summary:\n', 'summary:\n  # in the four languages\n').replace('publish: true\n', 'publish: true\n  # cv: true\n# the end\n')
    assert text.count('\n#') == 3 and text.count('\n  #') == 2, 'the header should have five comments: %s' % text
    found = load_one(tmp_path, text + 'Text.\n')[0]
    assert (found.title, found.summary, found.updated, found.cv, found.linkedin) == \
        ('A title', {'en': 'Summary.', 'pt': 'Resumo.', 'es': 'Resumen.', 'it': 'Riassunto.'}, None, False, 'https://www.linkedin.com/pulse/a-text#part')


# A comment on a line of its own, which cuts no text: what is replaced in the header, and the same with the comment.
COMMENTS = {
    'between two fields': ('title: A title', 'title: A title\n# a comment'),
    'between two languages of the summary': ('  pt: Resumo.', '  # in Portuguese\n  pt: Resumo.\n  # in Spanish'),
    'between two languages of the summary, at the start of the line': ('  pt: Resumo.', '  pt: Resumo.\n# in Spanish'),
    'above the first language of the summary': ('summary:', 'summary:\n    # in the four languages'),
    'under the last language of the summary': ('  it: Riassunto.', '  it: Riassunto.\n  # fr: none'),
    'before each item of a list': ('tags: [one, two]', 'tags:\n  # the first\n  - one\n  # the second\n  - two'),
    'before an item of a list that is not indented': ('tags: [one, two]', 'tags:\n- one\n# the second\n- two'),
    'before an item between brackets': ('tags: [one, two]', 'tags: [\n  # the first\n  one,\n  # the second\n  two]'),
    'indented under a text in quotes': ('title: A title', 'title: "A title"\n  # a comment'),
    'between a field and a text in quotes': ('title: A title', "title:\n  # a comment\n  'A title'"),
    'indented under a day': ('date: 2026-08-24', 'date: 2026-08-24\n  # the day'),
    'between a field and a day': ('date: 2026-08-24', 'date:\n  # the day\n  2026-08-24'),
    'indented under true': ('publish: true', 'publish: true\n  # cv: true'),
    'with a second # in it': ('title: A title', '# see #62, and # 63\ntitle: A title'),
    'with a second # in it, above an item of a list': ('tags: [one, two]', 'tags:\n  # the #1\n  - one\n  - two'),
}


@pytest.mark.parametrize('where', list(COMMENTS))
def test_build_accepts_a_comment_on_a_line_of_its_own_where_no_text_goes_on(tmp_path, where):
    """The header is read as it is without the comment."""
    old, new = COMMENTS[where]
    text = also('tags: [one, two]')
    assert text.count(old) == 1 and '#' in new, where
    found = load_one(tmp_path, text.replace(old, new) + 'Text.\n')[0]
    assert (found.title, found.date, found.tags, found.summary, found.cv) == \
        ('A title', datetime.date(2026, 8, 24), ['one', 'two'], {'en': 'Summary.', 'pt': 'Resumo.', 'es': 'Resumen.', 'it': 'Riassunto.'}, False)


def test_build_accepts_the_example_header(tmp_path):
    """The one at the top of ci/header.py, with its comments, one of which has a second # in it."""
    example = re.search(r'^ {4}---\n.*?^ {4}---\n', reader.__doc__, re.M | re.S).group(0)
    text = re.sub(r'^ {4}', '', example, flags=re.M)
    assert re.search(r'^#.*#', text, re.M), 'no comment of the example has a second #: %s' % text
    found = load_one(tmp_path, text + 'Text.\n')[0]
    assert (found.title, found.slug, found.updated, found.tags, found.cv, found.linkedin) == \
        ('Title, in English', 'from-purism-to-prudence', None, [], False, None)


def test_message_about_a_line_that_yaml_drops_says_what_to_write(tmp_path):
    """The text in quotes, over the same lines, is read whole; and the comment above its field, or its item, level with it, is accepted."""
    assert refusal(tmp_path, header('title: A title', 'title: The\n  #1 mistake') + 'Text.\n').endswith(
        'put the text in quotes, as in title: "The #1 mistake"; or, if it is a comment, write it above the field or the item, level with its name or its -')
    assert load_one(tmp_path, header('title: A title', 'title: "The\n  #1 mistake"') + 'Text.\n')[0].title == 'The #1 mistake'
    assert load_one(tmp_path, header('title: A title', '# a comment\ntitle: A title') + 'Text.\n')[0].title == 'A title'
    assert load_one(tmp_path, header('pt: Resumo.', 'pt: "Resumo\n    #2."') + 'Text.\n')[0].summary['pt'] == 'Resumo #2.'
    assert load_one(tmp_path, also('tags:\n  # the first\n  - "one\n    #two"\n  - three') + 'Text.\n')[0].tags == ['one #two', 'three']


def test_address_comes_from_the_slug_field_not_the_file_name(tmp_path):
    """The file keeps the name it has in the vault, the note's title (ADR 17)."""
    found = load_one(tmp_path, GOOD_HEADER + 'Text.\n', 'A Note, With Its Title.md')
    assert [(a.slug, a.path) for a in found] == [('an-article', 'en/articles/an-article/')]


def test_build_refuses_a_file_name_with_an_accent_as_a_character_of_its_own(tmp_path):
    """As some systems write one: it looks the same, and a link that names the note, typed with é, would not find the file."""
    composed, apart = 'Caf\u00e9.md', 'Cafe\u0301.md'
    assert load_one(tmp_path, GOOD_HEADER + 'See [[Caf\u00e9]].\n', composed)
    (tmp_path / composed).unlink()
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, GOOD_HEADER + 'Text.\n', apart)
    assert str(error.value).startswith('src/articles/%s: the name of the file has characters that look like one and are not '
                                       '(U+0065 U+0301, where U+00E9 is expected)' % apart), error.value


@pytest.mark.parametrize('data, message', [
    (GOOD_HEADER.replace('A title', 'Caf\xe9').encode('cp1252') + b'Text.\n', '(line 2 of the file, byte E9)'),
    (GOOD_HEADER.encode() + 'One.\n\nCaf\xe9.\n'.encode('cp1252'), '(line 16 of the file, byte E9)'),
    ((GOOD_HEADER + 'Text.\n').encode('utf-16'), '(line 1 of the file, byte FF)'),
], ids=['the title in the encoding of Windows', 'the body in it', 'UTF-16'])
def test_build_refuses_an_article_that_is_not_in_utf_8(tmp_path, data, message):
    """With the file and the line, and not with a traceback. The importer reads the notes through the same function."""
    (tmp_path / 'an-article.md').write_bytes(data)
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK)
    assert str(error.value).startswith('src/articles/an-article.md: the file is not in UTF-8, in which Obsidian writes a note ' + message), error.value


def test_build_reads_the_line_breaks_of_windows_as_any_other(tmp_path):
    """The importer writes a note as it is, and git changes its line breaks only in the commit."""
    text = GOOD_HEADER + 'One.\n\n```\na\nb\n```\n'
    pages = []
    for data in (text.encode(), text.replace('\n', '\r\n').encode(), text.replace('\n', '\r').encode()):
        (tmp_path / 'an-article.md').write_bytes(data)
        pages.append(str(articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK)[0].html))
    assert pages[0] == pages[1] == pages[2] and '\r' not in pages[0], pages


def test_build_refuses_two_articles_with_one_slug(tmp_path):
    (tmp_path / 'first.md').write_text(GOOD_HEADER + 'Text.\n', encoding='utf-8')
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, GOOD_HEADER.replace('A title', 'Another title') + 'Text.\n', 'second.md')
    assert all(piece in str(error.value) for piece in ('second.md', 'first.md', 'slug: an-article')), \
        'message without the two files or the slug: %s' % error.value


# (file name, text, what the message must name besides the file)
REFUSED = {
    # the file and the header as a whole
    'not a markdown file': ('notes.txt', GOOD_HEADER + 'Text.\n', '.md'),
    'no header': ('an-article.md', 'Text.\n', 'the file must start with the header'),
    'the TOML header of before ADR 17': ('an-article.md', '+++\ntitle = "A title"\ndate = 2026-08-24\n+++\nText.\n', 'between two --- lines'),
    'header never closed': ('an-article.md', GOOD_HEADER[:-4] + 'Text.\n', 'closes the header'),
    'invalid YAML': ('an-article.md', header('kind: article', 'kind: [article') + 'Text.\n', 'not valid YAML'),
    'a title with a colon, without quotes': ('an-article.md', header('title: A title', 'title: A title: with a colon') + 'Text.\n',
                                             'not valid YAML (line 2 of the file)'),
    'a header that is a list': ('an-article.md', '---\n- title\n- slug\n---\nText.\n', 'table of fields'),
    'an empty header': ('an-article.md', '---\n---\nText.\n', 'table of fields'),
    'unknown field': ('an-article.md', also('author: Someone') + 'Text.\n', 'unknown field in the header: author'),
    'a field name YAML reads as true': ('an-article.md', also('yes: 1') + 'Text.\n', 'unknown field in the header: True'),
    'a field written twice': ('an-article.md', also('slug: another') + 'Text.\n', 'slug is written twice in the header (line 5 of the file)'),
    'a summary written twice': ('an-article.md', header('  it: Riassunto.', '  it: Riassunto.\n  en: Other.') + 'Text.\n', 'en is written twice'),
    'a YAML tag': ('an-article.md', header('title: A title', 'title: !!str A title') + 'Text.\n', 'YAML tag'),
    'a YAML tag that names an object': ('an-article.md', header('title: A title', 'title: !!python/object/apply:os.getcwd []') + 'Text.\n',
                                        'YAML tag'),
    # a comment that shares its line: YAML drops it, and a text with a space and a # in it is cut there
    'a title cut at a space and a #': ('an-article.md', header('title: A title', 'title: The #1 mistake') + 'Text.\n',
                                       'a comment on the same line as something else, in the header (line 2 of the file): #1 mistake; YAML drops it'),
    'a comment after a title in quotes': ('an-article.md', header('title: A title', 'title: "A title" # a note') + 'Text.\n',
                                          'in the header (line 2 of the file): # a note; YAML drops it'),
    'a comment right after the quote that closes a title': ('an-article.md', header('title: A title', 'title: "A title"#note') + 'Text.\n',
                                                            'in the header (line 2 of the file): #note; YAML drops it'),
    'a title that starts with a #': ('an-article.md', header('title: A title', 'title: #1 mistake') + 'Text.\n',
                                     'in the header (line 2 of the file): #1 mistake; YAML drops it'),
    'a summary cut at a space and a #': ('an-article.md', header('pt: Resumo.', 'pt: Resumo #2.') + 'Text.\n', 'in the header (line 9 of the file): #2.; YAML drops it'),
    'a comment after a day': ('an-article.md', header('date: 2026-08-24', 'date: 2026-08-24 # the day') + 'Text.\n',
                              'in the header (line 4 of the file): # the day; YAML drops it'),
    'a comment after a list': ('an-article.md', also('tags: [one, two] # both') + 'Text.\n', 'in the header (line 5 of the file): # both; YAML drops it'),
    'a comment inside a list over two lines': ('an-article.md', also('tags: [one, # the first\n  two]') + 'Text.\n',
                                               'in the header (line 5 of the file): # the first; YAML drops it'),
    'a comment after an item of a list': ('an-article.md', also('tags:\n  - one # the first') + 'Text.\n', 'in the header (line 6 of the file): # the first; YAML drops it'),
    'a comment after the name of a table': ('an-article.md', header('summary:\n', 'summary: # in four languages\n') + 'Text.\n',
                                            'in the header (line 7 of the file): # in four languages; YAML drops it'),
    'a comment after the | of a text over lines': ('an-article.md', header('title: A title', 'title: | # over lines\n  A title') + 'Text.\n',
                                                   'in the header (line 2 of the file): # over lines; YAML drops it'),
    'the second line of a text cut at a space and a #': ('an-article.md', header('title: A title', 'title: The\n  first #1 mistake') + 'Text.\n',
                                                         'in the header (line 3 of the file): #1 mistake; YAML drops it'),
    'a comment after a title in quotes whose last line starts with a #': (
        'an-article.md', header('title: A title', 'title: "The\n  #1 mistake" # a note') + 'Text.\n', 'in the header (line 3 of the file): # a note; YAML drops it'),
    # a line that starts with a #, where a text without quotes may go on: YAML drops it, and nothing tells it from a comment indented as much
    'a title whose second line starts with a #': (
        'an-article.md', header('title: A title', 'title: The\n  #1 mistake') + 'Text.\n',
        'where a text without quotes may go on, in the header (line 3 of the file): #1 mistake; YAML drops it'),
    'a title whose second line, indented by one space, starts with a #': (
        'an-article.md', header('title: A title', 'title: The\n #1 mistake') + 'Text.\n', 'may go on, in the header (line 3 of the file): #1 mistake; YAML drops it'),
    'a title whose third line starts with a #': (
        'an-article.md', header('title: A title', 'title: The\n  first\n  #1 mistake') + 'Text.\n', 'may go on, in the header (line 4 of the file): #1 mistake; YAML drops it'),
    'a title with a # after a blank line': (
        'an-article.md', header('title: A title', 'title: The\n\n  #1 mistake') + 'Text.\n', 'may go on, in the header (line 4 of the file): #1 mistake; YAML drops it'),
    'a title that goes on after the line that starts with a #': (
        'an-article.md', header('title: A title', 'title: The\n  #1 mistake\n  of mine') + 'Text.\n', 'may go on, in the header (line 3 of the file): #1 mistake; YAML drops it'),
    'a comment indented under a title, which looks the same': (
        'an-article.md', header('title: A title', 'title: A title\n  # a comment') + 'Text.\n', 'may go on, in the header (line 3 of the file): # a comment; YAML drops it'),
    'a title after a >, and a # indented less than its text': (
        'an-article.md', header('title: A title', 'title: >-\n    The\n  #1 mistake') + 'Text.\n', 'may go on, in the header (line 4 of the file): #1 mistake; YAML drops it'),
    'a title under its field whose first line starts with a #': (
        'an-article.md', header('title: A title', 'title:\n  #1 mistake\n  of mine') + 'Text.\n', 'may go on, in the header (line 3 of the file): #1 mistake; YAML drops it'),
    'a summary whose second line starts with a #': (
        'an-article.md', header('pt: Resumo.', 'pt: Resumo\n    #2.') + 'Text.\n', 'may go on, in the header (line 10 of the file): #2.; YAML drops it'),
    'the last summary, whose second line starts with a #': (
        'an-article.md', header('it: Riassunto.', 'it: Riassunto\n    #2.') + 'Text.\n', 'may go on, in the header (line 12 of the file): #2.; YAML drops it'),
    'a summary under its language whose first line starts with a #': (
        'an-article.md', header('pt: Resumo.', 'pt:\n    #2 resumo\n    do texto') + 'Text.\n', 'may go on, in the header (line 10 of the file): #2 resumo; YAML drops it'),
    'a tag whose second line starts with a #': (
        'an-article.md', also('tags:\n  - one\n    #two\n  - three') + 'Text.\n', 'may go on, in the header (line 7 of the file): #two; YAML drops it'),
    'a tag whose second line starts with a #, in a list that is not indented': (
        'an-article.md', also('tags:\n- one\n  #two\n- three') + 'Text.\n', 'may go on, in the header (line 7 of the file): #two; YAML drops it'),
    'a tag under its - whose first line starts with a #': (
        'an-article.md', also('tags:\n  -\n    #one\n    two') + 'Text.\n', 'may go on, in the header (line 7 of the file): #one; YAML drops it'),
    'a tag between brackets whose second line starts with a #': (
        'an-article.md', also('tags: [one\n#two\n  , three]') + 'Text.\n', 'may go on, in the header (line 6 of the file): #two; YAML drops it'),
    'a comment after the last tag between brackets, which looks the same': (
        'an-article.md', also('tags: [one, two\n  # the last\n  ]') + 'Text.\n', 'may go on, in the header (line 6 of the file): # the last; YAML drops it'),
    # a control character written as an escape, which YAML reads between double quotes: the body may not have one either
    'a control character written as an escape in the title': ('an-article.md', header('title: A title', 'title: "a\\x1bb"') + 'Text.\n',
                                                              'title has a control character, U+001B, written as an escape'),
    'an escape that ends the title, which would be trimmed without a word': ('an-article.md', header('title: A title', 'title: "A title\\N"') + 'Text.\n',
                                                                             'title has a control character, U+0085, written as an escape'),
    'an escape that is the whole title, which would be taken for an empty one': ('an-article.md', header('title: A title', 'title: "\\x1f"') + 'Text.\n',
                                                                                 'title has a control character, U+001F, written as an escape'),
    'the escape for the character U+0000 in a summary': ('an-article.md', header('pt: Resumo.', 'pt: "Re\\0sumo."') + 'Text.\n',
                                                         'summary.pt has a control character, U+0000, written as an escape'),
    'an escape in a tag': ('an-article.md', also('tags: [pipeline, "a\\x7fb"]') + 'Text.\n', 'tags[2] has a control character, U+007F, written as an escape'),
    'an escape in the linkedin address': ('an-article.md', also('linkedin: "https://www.linkedin.com/pulse/a-text\\x9f"') + 'Text.\n',
                                          'linkedin has a control character, U+009F, written as an escape'),
    # half of a character, which the page could not be written with
    'an escape for half of a character in the title': ('an-article.md', header('title: A title', 'title: "a\\ud800b"') + 'Text.\n',
                                                       'title has half of a character, U+D800, written as an escape'),
    'an emoji written as two halves in a summary': ('an-article.md', header('pt: Resumo.', 'pt: "\\ud83d\\ude00"') + 'Text.\n',
                                                    'summary.pt has half of a character, U+D83D, written as an escape'),
    'an escape for half of a character in a tag': ('an-article.md', also('tags: ["a\\udfff"]') + 'Text.\n', 'tags[1] has half of a character, U+DFFF, written as an escape'),
    # a line break for YAML that is none in the file, typed as it is: a text would be changed, or two fields made of one line
    'the next line character in a title in quotes': ('an-article.md', header('title: A title', 'title: "A\x85title"') + 'Text.\n',
                                                     'a character that is not shown, U+0085, in the header (line 2 of the file)'),
    'a line separator that makes two fields of one line': (
        'an-article.md', header('title: A title\n', 'title: A title\u2028') + 'Text.\n', 'a character that is not shown, U+2028, in the header (line 2 of the file)'),
    'a paragraph separator in a summary': ('an-article.md', header('it: Riassunto.', 'it: Rias\u2029sunto.') + 'Text.\n',
                                           'a character that is not shown, U+2029, in the header (line 11 of the file)'),
    'an escape in the slug': ('an-article.md', header(slug='"an\\x08article"') + 'Text.\n', 'slug has a control character, U+0008, written as an escape'),
    'the escape \\e in the kind': ('an-article.md', header('kind: article', 'kind: "article\\e"') + 'Text.\n', 'kind has a control character, U+001B, written as an escape'),
    # what YAML reads differently from what was meant
    'a title read as false': ('an-article.md', header('title: A title', 'title: no') + 'Text.\n',
                              'title should be a text, and YAML read it as true or false: false'),
    'a title read as a list': ('an-article.md', header('title: A title', 'title: [Sapientis est ordinare]') + 'Text.\n',
                               'title should be a text, and YAML read it as a list'),
    'a title read as a table': ('an-article.md', header('title: A title', 'title: {en: A title}') + 'Text.\n', 'title should be a text, and YAML read it as a table'),
    'a slug read as a number': ('an-article.md', header(slug='2026') + 'Text.\n', 'slug should be a text, and YAML read it as a number: 2026'),
    'date as text': ('an-article.md', header('date: 2026-08-24', 'date: "2026-08-24"'), 'date should be a day, and YAML read it as a text'),
    'a date with a time': ('an-article.md', header('date: 2026-08-24', 'date: 2026-08-24 10:00:00') + 'Text.\n', 'date should be a day, and YAML read it as a date with a time: 2026-08-24 10:00:00'),
    'a day that does not exist': ('an-article.md', header('date: 2026-08-24', 'date: 2026-02-30') + 'Text.\n', 'date has a value that does not exist (line 4 of the file): '),
    'a day of revision that does not exist': ('an-article.md', also('updated: 2026-09-31') + 'Text.\n', 'updated has a value that does not exist (line 5 of the file): '),
    'a day that does not exist, where a text goes': (
        'an-article.md', header('pt: Resumo.', 'pt: 2026-02-30') + 'Text.\n', 'summary has a value that does not exist (line 7 of the file): '),
    'a summary read as false': ('an-article.md', header('pt: Resumo.', 'pt: off') + 'Text.\n', 'summary.pt should be a text'),
    'summary not a table': ('an-article.md', GOOD_HEADER.split('summary:')[0] + 'summary: Summary.\npublish: true\n---\nText.\n',
                            'summary should be a table'),
    'a category read as true': ('an-article.md', header('category: devops', 'category: yes') + 'Text.\n', 'category should be a text'),
    'cv as text': ('an-article.md', also('cv: "yes"') + 'Text.\n', 'cv should be true or false'),
    'publish as text': ('an-article.md', header('publish: true', 'publish: "true"') + 'Text.\n', 'publish should be true or false'),
    'tags not a list': ('an-article.md', also('tags: pipeline') + 'Text.\n', 'tags should be a list'),
    'a tag read as a number': ('an-article.md', also('tags: [pipeline, 2026]') + 'Text.\n', 'tags[2] should be a text, and YAML read it as a number: 2026'),
    'a tag read as false': ('an-article.md', also('tags:\n  - no') + 'Text.\n', 'tags[1] should be a text'),
    # a field missing or empty
    'no title': ('an-article.md', header('title: A title\n', ''), 'the field title is missing'),
    'empty title': ('an-article.md', header('title: A title', 'title: "  "') + 'Text.\n', 'title is empty'),
    'no slug': ('an-article.md', header('slug: an-article\n', '') + 'Text.\n', 'the field slug is missing'),
    'no date': ('an-article.md', header('date: 2026-08-24\n', ''), 'the field date is missing'),
    'no kind': ('an-article.md', header('kind: article\n', '') + 'Text.\n', 'the field kind is missing'),
    'no category': ('an-article.md', header('category: devops\n', '') + 'Text.\n', 'the field category is missing'),
    'no publish': ('an-article.md', header('publish: true\n', '') + 'Text.\n', 'the field publish is missing'),
    'missing summary': ('an-article.md', header('  it: Riassunto.\n', ''), 'the field summary.it is missing'),
    'empty summary': ('an-article.md', header('pt: Resumo.', 'pt: " "'), 'summary.pt is empty'),
    'a field left empty': ('an-article.md', also('updated:') + 'Text.\n', 'updated is empty'),
    'tags left empty': ('an-article.md', also('tags:') + 'Text.\n', 'tags is empty'),
    'an empty tag': ('an-article.md', also('tags: [pipeline, ""]') + 'Text.\n', 'tags[2] is empty'),
    # a value the field may not have
    'bad slug': ('an-article.md', header(slug='An_Article') + 'Text.\n', 'slug: An_Article'),
    'a slug with a space': ('an-article.md', header(slug='an article') + 'Text.\n', 'slug: an article'),
    'unknown kind': ('an-article.md', header('kind: article', 'kind: essay') + 'Text.\n', 'kind: essay'),
    'kind with a capital': ('an-article.md', header('kind: article', 'kind: Article') + 'Text.\n', 'kind: Article'),
    'unknown category': ('an-article.md', header('category: devops', 'category: theology') + 'Text.\n', 'category: theology'),
    'the label of a category, not its key': ('an-article.md', header('category: devops', 'category: DevOps') + 'Text.\n', 'category: DevOps'),
    'publish false': ('an-article.md', header('publish: true', 'publish: false') + 'Text.\n', 'publish: false'),
    'future date': ('an-article.md', header('date: 2026-08-24', 'date: 2026-11-28'), 'future'),
    'updated before date': ('an-article.md', also('updated: 2026-08-23') + 'Text.\n', 'updated'),
    'updated in the future': ('an-article.md', also('updated: 2026-11-28') + 'Text.\n', 'future'),
    'linkedin not an article': ('an-article.md', also('linkedin: https://example.org/') + 'Text.\n', 'linkedin'),
    'summary in another language': ('an-article.md', header('  it: Riassunto.', '  it: Riassunto.\n  fr: Résumé.') + 'Text.\n', 'summary.fr'),
    'markup in title': ('an-article.md', header('title: A title', 'title: "A [title](https://example.org/)"') + 'Text.\n', 'title'),
    'a class in the title': ('an-article.md', header('title: A title', 'title: "A [title]{.big}"') + 'Text.\n', 'title: passage marked with'),
    # the body: the header takes the file's first 13 lines, so the body starts on line 14, and the message counts from the top of the file
    'empty body': ('an-article.md', GOOD_HEADER, 'empty'),
    'level-1 heading': ('an-article.md', GOOD_HEADER + 'Text.\n\n# Title again\n', 'level-1 heading in the body (line 16 of the file)'),
    'level-1 heading, underlined': ('an-article.md', GOOD_HEADER + 'Title again\n===\n', 'level-1 heading in the body (line 14 of the file)'),
    'a text that opens with a footnote': ('an-article.md', GOOD_HEADER + '## Two\n\n[^1] Text.\n\n[^1]: The note.\n',
                                          'the text opens with the number of a footnote (line 16 of the file); its first letter is set as a large initial'),
    'a text that opens with code': ('an-article.md', GOOD_HEADER + '`git rebase` rewrites history.\n', 'the text opens with code (line 14 of the file)'),
    'a text that opens with code in bold': ('an-article.md', GOOD_HEADER + '> Quoted.\n\n- one\n\n**`git rebase`** rewrites history.\n',
                                            'the text opens with code (line 18 of the file)'),
    'an image from another site': ('an-article.md', GOOD_HEADER + 'Text.\n![x](https://example.org/x.png)\n',
                                   'image https://example.org/x.png (line 15 of the file): the address of an image is the name of a file beside the note'),
    'http link': ('an-article.md', GOOD_HEADER + 'One line.\nA [link](http://example.org/) on the second.\n',
                  "link 'http://example.org/' in the body (line 15 of the file); article links are https"),
    'relative link': ('an-article.md', GOOD_HEADER + '[x](/en/)\n', "link '/en/' in the body (line 14 of the file); article links are https"),
    'a link to a place in the page': ('an-article.md', GOOD_HEADER + '[x](#top)\n', "link '#top' in the body (line 14 of the file)"),
    'a link in a list inside a quotation': ('an-article.md', GOOD_HEADER + '> Quoted.\n>\n> - one\n> - two [x](http://example.org/)\n',
                                            '(line 17 of the file); article links are https'),
    'a link after a code span broken over two lines': ('an-article.md', GOOD_HEADER + 'Text.\n\nA `code\nspan` and\n[x](http://example.org/)\n',
                                                       '(lines 16 to 18 of the file); article links are https'),
    'style attribute': ('an-article.md', GOOD_HEADER + '[x]{style="color:red"}\n', '(line 14 of the file); in the articles, only the language'),
    'class': ('an-article.md', GOOD_HEADER + 'One.\n\nTwo, [x]{.highlight}\n', '(line 16 of the file); in the articles, only the language'),
    'attribute besides lang': ('an-article.md', GOOD_HEADER + '[x]{lang=la title="t"}\n', '(line 14 of the file); in the articles, only the language'),
    'not a language tag': ('an-article.md', GOOD_HEADER + '[x]{lang=Latin}\n', '(line 14 of the file); in the articles, only the language'),
    # what the attrs plugin reads and drops without a word: the braces are compared as they are written
    'a handler, which the plugin drops': ('an-article.md', GOOD_HEADER + '[x]{lang=la onclick="go()"}\n',
                                          'passage marked with {lang=la onclick="go()"} (line 14 of the file)'),
    'an address that runs a script, which the plugin drops': ('an-article.md', GOOD_HEADER + '[x]{lang=la href="javascript:alert(1)"}\n',
                                                              'passage marked with {lang=la href="javascript:alert(1)"} (line 14 of the file)'),
    'a comment of the plugin, which is not published': ('an-article.md', GOOD_HEADER + 'One.\n[x]{lang=la %a private note%}\n',
                                                        'passage marked with {lang=la %a private note%} (line 15 of the file)'),
    'a language written twice, of which the plugin keeps the last': ('an-article.md', GOOD_HEADER + '[x]{lang=la lang=grc}\n',
                                                                     'passage marked with {lang=la lang=grc} (line 14 of the file)'),
    'two pairs of braces': ('an-article.md', GOOD_HEADER + '[x]{lang=la}{lang=grc}\n', 'passage marked with {lang=la}{lang=grc} (line 14 of the file)'),
    'an empty id': ('an-article.md', GOOD_HEADER + '[x]{lang=la #}\n', 'passage marked with {lang=la #} (line 14 of the file)'),
    'empty braces': ('an-article.md', GOOD_HEADER + '[x]{}\n', 'passage marked with {} (line 14 of the file)'),
    'a language in quotes': ('an-article.md', GOOD_HEADER + '[x]{lang="la"}\n', 'passage marked with {lang="la"} (line 14 of the file); in the articles'),
    'a language with spaces around it': ('an-article.md', GOOD_HEADER + '[x]{ lang=la }\n', 'passage marked with { lang=la } (line 14 of the file); in the articles, only the language of a passage is marked, written as in [Sapientis est ordinare]{lang=la}'),
    'a handler on a passage of the title': ('an-article.md', header('title: A title', 'title: "[x]{lang=la onclick=x} and more"') + 'Text.\n',
                                            'title: passage marked with {lang=la onclick=x}'),
    # code
    'a code block in an unknown language': ('an-article.md', GOOD_HEADER + 'Text.\n\n```dataview\nLIST\n```\n',
                                            'a block of code in a language Pygments does not know: dataview (line 16 of the file)'),
    'a code block with a language in braces': ('an-article.md', GOOD_HEADER + '~~~{python}\nx = 1\n~~~\n', 'does not know: {python} (line 14 of the file)'),
    'a block of code that highlighting would change': ('an-article.md', GOOD_HEADER + 'Text.\n\n```robotframework\n*** Test Cases ***\nA\tB\n```\n',
                                                       'the block of code in robotframework (line 16 of the file) cannot be highlighted without changing it'),
    'a block of code that starts with a byte order mark': ('an-article.md', GOOD_HEADER + '```python\n\ufeffx = 1\n```\n',
                                                           'the block of code in python (line 14 of the file) cannot be highlighted without changing it'),
    'a code block with more than its language': ('an-article.md', GOOD_HEADER + '> Quoted.\n>\n> ```python title="x.py"\n> x = 1\n> ```\n',
                                                 'a block of code with more than its language after the ``` (python title="x.py", line 16 of the file)'),
    # control characters: not shown, and the feed is not XML with them
    'a control character': ('an-article.md', GOOD_HEADER + 'One.\n\nText \x0b end.\n', 'a control character, U+000B, in the body (line 16 of the file)'),
    'an escape pasted from a terminal, in code': ('an-article.md', GOOD_HEADER + 'Run `\x1b[0m` now.\n', 'a control character, U+001B, in the body (line 14 of the file)'),
    'a page break in a block of code': ('an-article.md', GOOD_HEADER + '```\na\x0cb\n```\n', 'a control character, U+000C, in the body (line 15 of the file)'),
    'the character the parser would replace': ('an-article.md', GOOD_HEADER + 'Text \x00 end.\n', 'a control character, U+0000, in the body (line 14 of the file)'),
    'a quotation mark read in the wrong encoding': ('an-article.md', GOOD_HEADER + 'A \x93quoted\x94 word.\n', 'a control character, U+0093, in the body (line 14 of the file)'),
    'a control character after the language of a block of code': ('an-article.md', GOOD_HEADER + '```python\x85\nx = 1\n```\n',
                                                                  'a control character, U+0085, in the body (line 14 of the file)'),
    'the first control character after U+0000': ('an-article.md', GOOD_HEADER + 'Text \x01 end.\n', 'a control character, U+0001, in the body (line 14 of the file)'),
    'the last control character before the space': ('an-article.md', GOOD_HEADER + 'Text \x1f end.\n', 'a control character, U+001F, in the body (line 14 of the file)'),
    'the delete character': ('an-article.md', GOOD_HEADER + 'Text \x7f end.\n', 'a control character, U+007F, in the body (line 14 of the file)'),
    'the first control character after U+007F': ('an-article.md', GOOD_HEADER + 'Text \x80 end.\n', 'a control character, U+0080, in the body (line 14 of the file)'),
    'the last control character before the no-break space': ('an-article.md', GOOD_HEADER + 'Text \x9f end.\n', 'a control character, U+009F, in the body (line 14 of the file)'),
    'the last character that is no character': ('an-article.md', GOOD_HEADER + 'Text \uffff end.\n', 'a control character, U+FFFF, in the body (line 14 of the file)'),
    'a character that is no character': ('an-article.md', GOOD_HEADER + 'Text \ufffe end.\n', 'a control character, U+FFFE, in the body (line 14 of the file)'),
    # footnotes: what the plugin would leave out, or publish as it is written, without a word
    'a footnote cited and not defined': ('an-article.md', GOOD_HEADER + 'Text.[^missing] More.\n', 'a footnote that is cited and not defined: [^missing] (line 14 of the file)'),
    'a footnote never cited': ('an-article.md', GOOD_HEADER + 'Text.\n\n[^orphan]: Never cited.\n', 'the footnote [^orphan] is defined and never cited (line 16 of the file)'),
    'a footnote defined twice': ('an-article.md', GOOD_HEADER + 'T.[^a]\n\n[^a]: One.\n\n[^a]: Two.\n', 'the footnote [^a] is defined twice (lines 16 and 18 of the file)'),
    'a footnote defined inside a quotation': ('an-article.md', GOOD_HEADER + 'T.[^a]\n\n> [^a]: In a quotation.\n',
                                              'the footnote [^a] is defined inside a quotation, a list or another footnote (line 16 of the file)'),
    'a footnote defined inside a list': ('an-article.md', GOOD_HEADER + '- T.[^a]\n\n  [^a]: In a list.\n',
                                         'the footnote [^a] is defined inside a quotation, a list or another footnote (line 16 of the file)'),
    'a marked passage inside a link': ('an-article.md', GOOD_HEADER + 'The [end, or [telos]{lang=grc-Latn}, of it](https://example.org/).\n',
                                       'a link or an image that could not be read: ]( (line 14 of the file)'),
    'a footnote with no text': ('an-article.md', GOOD_HEADER + 'T.[^a]\n\n[^a]:\n', 'a footnote with no text (line 16 of the file)'),
    'an inline footnote with no text': ('an-article.md', GOOD_HEADER + 'One.\nTwo ^[] three.\n', 'a footnote with no text (line 15 of the file)'),
    'an inline footnote left open': ('an-article.md', GOOD_HEADER + 'An open ^[note here.\n', 'an inline footnote that is not closed: ^[ (line 14 of the file)'),
    'an inline footnote inside a link': ('an-article.md', GOOD_HEADER + 'See [the text^[note]](https://example.org/).\n',
                                         'a footnote inside the text of a link (line 14 of the file)'),
    'a footnote inside a link': ('an-article.md', GOOD_HEADER + 'See [the text[^1]](https://example.org/) here.\n\n[^1]: The note.\n',
                                 'a link or an image that could not be read: ]( (line 14 of the file)'),
    'a link with a space in its address': ('an-article.md', GOOD_HEADER + 'One.\n\n[text](https://example.org/a b)\n',
                                           'a link or an image that could not be read: ]( (line 16 of the file)'),
    'a bad link inside a footnote': ('an-article.md', GOOD_HEADER + 'T.[^a]\n\n[^a]: See [x](http://example.org/).\n',
                                     "link 'http://example.org/' in the body (line 16 of the file)"),
    'a bad link inside an inline footnote': ('an-article.md', GOOD_HEADER + 'One.\nTwo.^[See [x](http://example.org/).]\n',
                                             '(line 15 of the file); article links are https'),
    'a bad link inside a footnote inside a footnote': ('an-article.md', GOOD_HEADER + 'One.\n\nTwo.\nThree.^[See ^[the [x](http://example.org/)] there.]\n',
                                                       '(line 17 of the file); article links are https'),
    # an inline footnote has no line of its own: it is counted in the source, where a line break may have no token (ci/parser.py, keep_lines)
    'a tag in an inline footnote after a code span broken over lines': ('an-article.md', GOOD_HEADER + 'A `code\nspan` and ^[a note with a #tag]\n',
                                                                        'a tag: #tag (line 15 of the file)'),
    'a tag in an inline footnote after another over two lines': ('an-article.md', GOOD_HEADER + 'A ^[one\ntwo] and ^[a #tag in the second]\n',
                                                                 'a tag: #tag (line 15 of the file)'),
    'a bad link in an inline footnote after a code span broken over lines': (
        'an-article.md', GOOD_HEADER + 'One.\nTwo `a\nb` three.\nFour ^[with an [x](http://example.org/) link]\n', '(line 17 of the file); article links are https'),
    'an inline footnote with no text after a code span broken over lines': ('an-article.md', GOOD_HEADER + 'A `code\nspan` and ^[] empty\n',
                                                                            'a footnote with no text (line 15 of the file)'),
    'an inline footnote of spaces': ('an-article.md', GOOD_HEADER + 'One.\nTwo ^[ ] three.\n', 'a footnote with no text (line 15 of the file)'),
    'a citation with no label': ('an-article.md', GOOD_HEADER + 'An empty one [^] here.\n', 'a footnote that is cited and not defined: [^] (line 14 of the file)'),
    'a citation with a space in its label': ('an-article.md', GOOD_HEADER + 'See [^not a note] here.\n', 'a footnote that is cited and not defined: [^not a note] (line 14 of the file)'),
    'an inline footnote inside a link on the second line': ('an-article.md', GOOD_HEADER + 'One.\nSee [the text^[note]](https://example.org/).\n', 'a footnote inside the text of a link (line 15 of the file)'),
    'a link that is https without the slashes': ('an-article.md', GOOD_HEADER + 'A [link](https:example.org) here.\n', "link 'https:example.org' in the body (line 14 of the file); article links are https"),
    'a link that is https with no host': ('an-article.md', GOOD_HEADER + 'A [link](https://) here.\n', "link 'https://' in the body (line 14 of the file); article links are https"),
    'an http address between < >': ('an-article.md', GOOD_HEADER + 'See <http://example.org/> here.\n', "link 'http://example.org/' in the body (line 14 of the file); article links are https"),
    'an e-mail address between < >': ('an-article.md', GOOD_HEADER + 'Write to <mailto:someone@example.org>.\n', "link 'mailto:someone@example.org' in the body (line 14 of the file); article links are https"),
    'a language that is a word': ('an-article.md', GOOD_HEADER + '[x]{lang=latin}\n', 'passage marked with {lang=latin} (line 14 of the file)'),
    'a language in capitals': ('an-article.md', GOOD_HEADER + '[x]{lang=LA}\n', 'passage marked with {lang=LA} (line 14 of the file)'),
    'a language with a part that is too long': ('an-article.md', GOOD_HEADER + '[x]{lang=grc-Latnabcdefgh}\n', 'passage marked with {lang=grc-Latnabcdefgh} (line 14 of the file)'),
    'a footnote in the title': ('an-article.md', header('title: A title', 'title: "A title[^1]"') + 'Text.\n', 'title: A title[^1]: a footnote that is cited and not defined'),
    # Obsidian's own syntax (ci/obsidian_syntax.py): refused where Obsidian reads it, or might
    'a highlight': ('an-article.md', GOOD_HEADER + 'Some ==highlight== here.\n', 'a highlight: ==highlight== (line 14 of the file)'),
    'a highlight split by markup': ('an-article.md', GOOD_HEADER + '==*split by markup*==\n', 'a highlight: ==…split by markup…== (line 14 of the file)'),
    'a highlight inside bold': ('an-article.md', GOOD_HEADER + '**==bold highlight==**\n', 'a highlight: ==bold highlight== (line 14 of the file)'),
    'a highlight beside code': ('an-article.md', GOOD_HEADER + 'One.\n\nA word ==a== and `==code==`.\n', 'a highlight: ==a== (line 16 of the file)'),
    'a highlight over two lines': ('an-article.md', GOOD_HEADER + 'One ==starts\nand ends== here.\n', 'a highlight: ==starts and ends== (line 14 of the file)'),
    'a highlight with a comparison inside': ('an-article.md', GOOD_HEADER + 'Is ==a == b== right?\n', 'a highlight: ==a == b== (line 14 of the file)'),
    'a highlight between three signs': ('an-article.md', GOOD_HEADER + 'A ===word=== here.\n', 'a highlight: ===word=== (line 14 of the file)'),
    'the first of two marks, by where it is and not by the order of the list': (
        'an-article.md', GOOD_HEADER + 'Line one has a #tag.\nLine two has a %%comment%%.\n', 'a tag: #tag (line 14 of the file)'),
    'a comment': ('an-article.md', GOOD_HEADER + 'A %%comment%% here.\n', 'a comment: %% (line 14 of the file)'),
    'a comment over lines': ('an-article.md', GOOD_HEADER + 'Text.\n\n%%\nblock comment\n%%\n', 'a comment: %% (line 16 of the file)'),
    'a comment around a block of code': ('an-article.md', GOOD_HEADER + 'Text.\n\n```\ncode\n```\n\n%%\n', 'a comment: %% (line 20 of the file)'),
    'a comment that closes on a later line': ('an-article.md', GOOD_HEADER + 'One.\nTwo.\nThree %%\n', 'a comment: %% (line 16 of the file)'),
    'two percent signs in prose': ('an-article.md', GOOD_HEADER + 'I am 100%% sure.\n', 'a comment: %% (line 14 of the file)'),
    'an HTML comment': ('an-article.md', GOOD_HEADER + 'Hidden <!-- private --> remark.\n', 'an HTML comment: <!-- (line 14 of the file)'),
    'an HTML comment on its own lines': ('an-article.md', GOOD_HEADER + 'Text.\n\n<!--\nprivate\n-->\n', 'an HTML comment: <!-- (line 16 of the file)'),
    'a tag': ('an-article.md', GOOD_HEADER + 'Text with #tag here.\n', 'a tag: #tag (line 14 of the file)'),
    'a tag at the start': ('an-article.md', GOOD_HEADER + '#tag at the start\n', 'a tag: #tag (line 14 of the file)'),
    # [#tag] is a tag for Obsidian, checked there: the bracket is not the parenthesis
    'a tag in brackets': ('an-article.md', GOOD_HEADER + 'A [#tag] in brackets\n', 'a tag: #tag (line 14 of the file)'),
    'a nested tag': ('an-article.md', GOOD_HEADER + 'Nested #a/b_c-d tag\n', 'a tag: #a/b_c-d (line 14 of the file)'),
    'a tag in emphasis': ('an-article.md', GOOD_HEADER + '*#tag*\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after emphasis': ('an-article.md', GOOD_HEADER + '*a*#b\n', 'a tag: #b (line 14 of the file)'),
    'a tag that starts with a digit': ('an-article.md', GOOD_HEADER + 'The #1-priority\n', 'a tag: #1-priority (line 14 of the file)'),
    'a tag with an accent': ('an-article.md', GOOD_HEADER + 'A #édition here\n', 'a tag: #édition (line 14 of the file)'),
    'a tag on the second line': ('an-article.md', GOOD_HEADER + 'line one\nline two #tag\nline three\n', 'a tag: #tag (line 15 of the file)'),
    'a tag in a heading': ('an-article.md', GOOD_HEADER + 'Text.\n\n## About #devops\n', 'a tag: #devops (line 16 of the file)'),
    'a tag in a footnote': ('an-article.md', GOOD_HEADER + 'T.[^1]\n\n[^1]: A #tag.\n', 'a tag: #tag (line 16 of the file)'),
    'a tag in the text of a link': ('an-article.md', GOOD_HEADER + '[the #tag](https://example.org/)\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after a code span broken over lines': ('an-article.md', GOOD_HEADER + 'A `code\nspan` and\na #tag\n', 'a tag: #tag (lines 14 to 16 of the file)'),
    'a tag written with underscores, which the parser reads as emphasis': ('an-article.md', GOOD_HEADER + 'A #_tag_ here.\n', 'a tag: #_tag (line 14 of the file)'),
    'a tag between double underscores': ('an-article.md', GOOD_HEADER + 'The #__init__ method.\n', 'a tag: #__init (line 14 of the file)'),
    'a tag before emphasis written with underscores': ('an-article.md', GOOD_HEADER + 'About #_private and snake_case_ here.\n',
                                                       'a tag: #_private (line 14 of the file)'),
    'a tag after emphasis written with underscores': ('an-article.md', GOOD_HEADER + '_a_#b\n', 'a tag: #b (line 14 of the file)'),
    'a tag in emphasis written with underscores': ('an-article.md', GOOD_HEADER + '_#tag_\n', 'a tag: #tag (line 14 of the file)'),
    # an address written as text ends at a quotation mark: what follows it is prose again
    'a tag after an address in quotation marks and a parenthesis': ('an-article.md', GOOD_HEADER + 'See ("https://example.org/")#tag here.\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after an address written as text': ('an-article.md', GOOD_HEADER + 'See https://example.org/page_(one)#part and a #tag here.\n',
                                               'a tag: #tag (line 14 of the file)'),
    # after a character that looks like one of NO_TAG_AFTER (ci/obsidian_syntax.py) and was not checked in Obsidian, a tag as before
    'a tag after a caret': ('an-article.md', GOOD_HEADER + 'a ^#tag\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after a brace': ('an-article.md', GOOD_HEADER + 'a {#tag}\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after a backtick that opens no code': ('an-article.md', GOOD_HEADER + 'a `#tag\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after a curly quotation mark that closes': ('an-article.md', GOOD_HEADER + 'A ”#tag” here.\n', 'a tag: #tag (line 14 of the file)'),
    'a tag in single curly quotation marks': ('an-article.md', GOOD_HEADER + 'A ‘#tag’ here.\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after an en dash': ('an-article.md', GOOD_HEADER + 'One–#tag\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after a mark of the supplemental punctuation': ('an-article.md', GOOD_HEADER + 'One⸺#tag\n', 'a tag: #tag (line 14 of the file)'),
    'a tag after an address between < >': ('an-article.md', GOOD_HEADER + 'See <https://example.org/> and a #tag here.\n', 'a tag: #tag (line 14 of the file)'),
    'a comment after an address between < >': ('an-article.md', GOOD_HEADER + 'See <https://example.org/> and %%a private comment%% here.\n', 'a comment: %% (line 14 of the file)'),
    'a tag after a hard break written with two spaces': ('an-article.md', GOOD_HEADER + 'One.  \nTwo #tag\n', 'a tag: #tag (line 15 of the file)'),
    'a tag after a hard break written with a backslash': ('an-article.md', GOOD_HEADER + 'One.\\\nTwo #tag\n', 'a tag: #tag (line 15 of the file)'),
    'a tag under a header with one more line': ('an-article.md', also('updated: 2026-08-25') + 'One.\nText with #tag here.\n', 'a tag: #tag (line 16 of the file)'),
    'a colour written in prose': ('an-article.md', GOOD_HEADER + 'The gold is #c9a227.\n', 'a tag: #c9a227 (line 14 of the file)'),
    'a block reference': ('an-article.md', GOOD_HEADER + 'A paragraph. ^abc123\n', 'a block reference: ^abc123 (line 14 of the file)'),
    'a block reference in a list': ('an-article.md', GOOD_HEADER + '- one\n- item ^id-1\n', 'a block reference: ^id-1 (line 15 of the file)'),
    'a block reference on its own line': ('an-article.md', GOOD_HEADER + '> quote\n\n^quote-id\n', 'a block reference: ^quote-id (line 16 of the file)'),
    'a block reference in the middle of a paragraph': ('an-article.md', GOOD_HEADER + 'One line ^abc\nand another.\n', 'a block reference: ^abc (line 14 of the file)'),
    'a block reference that is a control key': ('an-article.md', GOOD_HEADER + 'To stop it, press ^C\n', 'a block reference: ^C (line 14 of the file)'),
    'a block reference in capitals': ('an-article.md', GOOD_HEADER + 'A paragraph. ^ABC\n', 'a block reference: ^ABC (line 14 of the file)'),
    'a block reference of one character': ('an-article.md', GOOD_HEADER + 'A paragraph. ^a\n', 'a block reference: ^a (line 14 of the file)'),
    'a block reference after a tab': ('an-article.md', GOOD_HEADER + 'A paragraph.\t^abc123\n', 'a block reference: ^abc123 (line 14 of the file)'),
    'a block reference before a tab that ends the line': ('an-article.md', GOOD_HEADER + 'A paragraph. ^abc123\t\nmore text\n', 'a block reference: ^abc123 (line 14 of the file)'),
    'a block reference before a hard break': ('an-article.md', GOOD_HEADER + 'A paragraph. ^abc123  \nmore text\n', 'a block reference: ^abc123 (line 14 of the file)'),
    'a block reference after a no-break space': ('an-article.md', GOOD_HEADER + 'A paragraph.\u00a0^abc123\n', 'a block reference: ^abc123 (line 14 of the file)'),
    'a callout': ('an-article.md', GOOD_HEADER + '> [!note]\n> text\n', 'a callout: [!note] (line 14 of the file)'),
    'a callout with no type': ('an-article.md', GOOD_HEADER + '> [!]\n> text\n', 'a callout: [!] (line 14 of the file)'),
    'a callout with a hyphen in its type': ('an-article.md', GOOD_HEADER + '> [!my-callout]\n> text\n', 'a callout: [!my-callout] (line 14 of the file)'),
    'a callout with a space in its type': ('an-article.md', GOOD_HEADER + '> [!note title]\n> text\n', 'a callout: [!note title] (line 14 of the file)'),
    # a line of - under the title makes it a heading for the parser, and for Obsidian it is still a callout
    'a callout with a line under its title': ('an-article.md', GOOD_HEADER + '> [!note] Title\n> ---\n> Content\n', 'a callout: [!note] (line 14 of the file)'),
    'a folded callout with a line under its title': ('an-article.md', GOOD_HEADER + 'Text.\n\n> [!tip]- Folded\n> ---\n> Content.\n',
                                                     'a callout: [!tip] (line 16 of the file)'),
    'a folded callout with a title': ('an-article.md', GOOD_HEADER + 'Text.\n\n> [!TIP]- Title\n> text\n', 'a callout: [!TIP] (line 16 of the file)'),
    'a callout inside a quotation': ('an-article.md', GOOD_HEADER + '> Quoted.\n>\n> > [!warning] Careful\n', 'a callout: [!warning] (line 16 of the file)'),
    'an embed of a file': ('an-article.md', GOOD_HEADER + '![[file.png]]\n', '![[file.png]] (line 14 of the file): an embed'),
    'an embed of a published note': ('an-article.md', GOOD_HEADER + 'Text.\n![[an-article]]\n', '![[an-article]] (line 15 of the file): an embed'),
    'an embed with a size': ('an-article.md', GOOD_HEADER + 'See ![[file.png|300]] here\n', '![[file.png|300]] (line 14 of the file): an embed'),
    'a link to a note that is not published': ('an-article.md', GOOD_HEADER + 'One.\nSee [[A Draft]].\n',
                                               '[[A Draft]] (line 15 of the file): there is no published note named A Draft in src/articles/'),
    'a link to a note in other capitals': ('an-article.md', GOOD_HEADER + '[[An-Article]]\n', '[[An-Article]] (line 14 of the file): there is no published note named An-Article'),
    'a link to a note with its folder': ('an-article.md', GOOD_HEADER + '[[articles/an-article]]\n', '[[articles/an-article]] (line 14 of the file): there is no published note named articles/an-article'),
    'a link to a note with .md': ('an-article.md', GOOD_HEADER + '[[an-article.md]]\n',
                                  '[[an-article.md]] (line 14 of the file): a link between notes names the file of a note without its .md: write [[an-article]]'),
    'a link to a note with spaces around its name': ('an-article.md', GOOD_HEADER + '[[ an-article ]]\n', '[[ an-article ]] (line 14 of the file): there is no published note named  an-article '),
    'a link to a heading': ('an-article.md', GOOD_HEADER + '[[an-article#A heading]]\n', '[[an-article#A heading]] (line 14 of the file): a link to a heading or to a block'),
    'a link to a heading with text': ('an-article.md', GOOD_HEADER + '[[an-article#A heading|text]]\n', '(line 14 of the file): a link to a heading or to a block'),
    'a link to a heading of the same note': ('an-article.md', GOOD_HEADER + '[[#A heading]]\n', '(line 14 of the file): a link to a heading or to a block'),
    'a link to a block': ('an-article.md', GOOD_HEADER + '[[an-article#^abc123]]\n', '(line 14 of the file): a link to a heading or to a block'),
    'a link between notes with nothing in it': ('an-article.md', GOOD_HEADER + '[[]]\n', '[[]] (line 14 of the file): a link between notes without the name of a note'),
    'a link between notes with no note': ('an-article.md', GOOD_HEADER + '[[|text]]\n', '(line 14 of the file): a link between notes without the name of a note'),
    'a link between notes with no text after the bar': ('an-article.md', GOOD_HEADER + '[[an-article|]]\n', '[[an-article|]] (line 14 of the file): a link between notes without the name of a note, or with nothing after the |'),
    'a link between notes with a bracket that opens in its text': ('an-article.md', GOOD_HEADER + 'See [[an-article|a [b c]] here.\n', 'a link between notes that could not be read: [[ (line 14 of the file)'),
    'a link between notes with a space after the bar': ('an-article.md', GOOD_HEADER + 'See [[an-article| ]] here.\n', '[[an-article| ]] (line 14 of the file): a link between notes without the name of a note, or with nothing after the |'),
    'a link between notes left open': ('an-article.md', GOOD_HEADER + 'See [[an-article here.\n', 'a link between notes that could not be read: [[ (line 14 of the file)'),
    'a link between notes over two lines': ('an-article.md', GOOD_HEADER + 'See [[an-article|two\nlines]] here.\n',
                                            'a link between notes that could not be read: [[ (line 14 of the file)'),
    'a link between notes with a bracket inside': ('an-article.md', GOOD_HEADER + '[[an-article|a [b] c]]\n', 'a link between notes that could not be read: [[ (line 14 of the file)'),
    'a class on a link between notes': ('an-article.md', GOOD_HEADER + '[[an-article]]{.big}\n', '(line 14 of the file): a link between notes marked with {.big}'),
    'a handler on a link between notes, which the plugin drops': ('an-article.md', GOOD_HEADER + '[[an-article]]{onclick=x}\n',
                                                                  '[[an-article]] (line 14 of the file): a link between notes marked with {onclick=x}'),
    'a comment of the plugin on a link between notes': ('an-article.md', GOOD_HEADER + '[[an-article]]{%private%}\n', '[[an-article]] (line 14 of the file): a link between notes marked with {%private%}'),
    'empty braces on a link between notes': ('an-article.md', GOOD_HEADER + '[[an-article]]{}\n', '[[an-article]] (line 14 of the file): a link between notes marked with {}'),
    'two pairs of braces on a link between notes': ('an-article.md', GOOD_HEADER + '[[an-article|x]]{lang=la}{lang=grc}\n',
                                                    '[[an-article|x]] (line 14 of the file): a link between notes marked with {lang=la}{lang=grc}'),
    'a link between notes marked with more than its language': ('an-article.md', GOOD_HEADER + '[[an-article]]{lang=la title=x}\n', '[[an-article]] (line 14 of the file): a link between notes marked with'),
    'a link between notes with a language that is not a tag': ('an-article.md', GOOD_HEADER + '[[an-article]]{lang=Latin}\n', '[[an-article]] (line 14 of the file): a link between notes marked with'),
    'a link between notes inside a link': ('an-article.md', GOOD_HEADER + '[see [[an-article]] here](https://example.org/)\n',
                                           'a link or an image that could not be read: ]( (line 14 of the file)'),
    'a tag in the title': ('an-article.md', header('title: A title', 'title: "A #tag title"') + 'Text.\n', 'title: A #tag title: a tag: #tag'),
    'a highlight in the title': ('an-article.md', header('title: A title', 'title: "A ==big== title"') + 'Text.\n', 'title: A ==big== title: a highlight: ==big=='),
    'a link between notes in the title': ('an-article.md', header('title: A title', 'title: "A [[an-article]] title"') + 'Text.\n', 'title: A [[an-article]] title'),
    # what Obsidian renders and the site does not (ADR 17, revised on 2026-12-15)
    'a strikethrough': (
        'an-article.md', GOOD_HEADER + 'One.\nA ~~strike~~ here.\n', 'a strikethrough: ~~ (line 15 of the file); the site has no strikethrough'),
    'a strikethrough over two lines': ('an-article.md', GOOD_HEADER + 'One.\nA ~~strike\nhere~~.\n', 'a strikethrough: ~~ (line 15 of the file)'),
    'a strikethrough around code': ('an-article.md', GOOD_HEADER + '~~`code`~~\n', 'a strikethrough: ~~ (line 14 of the file)'),
    'two tildes with no pair': ('an-article.md', GOOD_HEADER + 'One ~~ two\n', 'a strikethrough: ~~ (line 14 of the file)'),
    'a formula': ('an-article.md', GOOD_HEADER + 'One.\nAn $x^2$ formula.\n', 'a formula: $x^2$ (line 15 of the file); the site has no formulas'),
    'a formula on lines of its own': ('an-article.md', GOOD_HEADER + 'Text.\n\n$$\nx\n$$\n', 'a formula: $$ (line 16 of the file)'),
    'a formula with emphasis in it': ('an-article.md', GOOD_HEADER + 'The $a *b* c$ here.\n', 'a formula: $a …b… c$ (line 14 of the file)'),
    'a formula in a footnote': ('an-article.md', GOOD_HEADER + 'T.[^1]\n\n[^1]: The $x$.\n', 'a formula: $x$ (line 16 of the file)'),
    'a formula over two lines': ('an-article.md', GOOD_HEADER + 'One.\nThe $x\ny$ here.\n', 'a formula: $x y$ (line 15 of the file)'),
    'two names after a $, with no space before the second': ('an-article.md', GOOD_HEADER + 'In $HOME/$USER here.\n', 'a formula: $HOME/$ (line 14 of the file)'),
    'a price in dollars and one in reais, which are a formula for Obsidian': (
        'an-article.md', GOOD_HEADER + 'It cost $5 (about R$ 27).\n', 'a formula: $5 (about R$ (line 14 of the file)'),
    'a formula that goes over a $ that cannot close it': (
        'an-article.md', GOOD_HEADER + 'From $5 and $6, then R$ 7.\n', 'a formula: $5 and $6, then R$ (line 14 of the file)'),
    'two prices with a no-break space, which are a formula for Obsidian': (
        'an-article.md', GOOD_HEADER + 'From R$\u00a050 to R$\u00a060.\n', 'a formula: $\u00a050 to R$ (line 14 of the file)'),
    'two prices with a narrow no-break space, which are a formula for Obsidian': (
        'an-article.md', GOOD_HEADER + 'From R$\u202f50 to R$\u202f60.\n', 'a formula: $\u202f50 to R$ (line 14 of the file)'),
    'a formula closed after a no-break space': ('an-article.md', GOOD_HEADER + 'The $5 and x\u00a0$ y.\n', 'a formula: $5 and x\u00a0$ (line 14 of the file)'),
    'a formula closed inside an address': (
        'an-article.md', GOOD_HEADER + 'It cost $5 at https://example.org/a$ here.\n', 'a formula: $5 at https://example.org/a$ (line 14 of the file)'),
    'two $ with nothing between them': ('an-article.md', GOOD_HEADER + 'One $$ alone.\n', 'a formula: $$ (line 14 of the file)'),
    'an HTML tag': ('an-article.md', GOOD_HEADER + 'One.\nSome <b>bold</b>.\n', 'an HTML tag: <b> (line 15 of the file); the site publishes no HTML'),
    'an HTML tag that runs a script': ('an-article.md', GOOD_HEADER + 'A <script>alert(1)</script> here.\n', 'an HTML tag: <script> (line 14 of the file)'),
    'an HTML tag with a style and a handler': (
        'an-article.md', GOOD_HEADER + 'Text.\n\nA <b style="x" onclick="y">bold</b>.\n', 'an HTML tag: <b style="x" onclick="y"> (line 16 of the file)'),
    'an HTML tag on a line of its own': ('an-article.md', GOOD_HEADER + 'Text.\n\n<div>block</div>\n', 'an HTML tag: <div> (line 16 of the file)'),
    'an HTML tag in the middle of a word': ('an-article.md', GOOD_HEADER + 'a<br>b\n', 'an HTML tag: <br> (line 14 of the file)'),
    'an HTML tag that closes itself': ('an-article.md', GOOD_HEADER + 'a <br/> b\n', 'an HTML tag: <br/> (line 14 of the file)'),
    'an HTML tag that only closes': ('an-article.md', GOOD_HEADER + '> Quoted.\n>\n> </b> alone\n', 'an HTML tag: </b> (line 16 of the file)'),
    'an HTML tag with markup in its attribute': (
        'an-article.md', GOOD_HEADER + '<a href="https://example.org/*a*">x</a>\n', 'an HTML tag: <a href="https://example.org/…a…"> (line 14 of the file)'),
    'an HTML tag with a < in its attribute': ('an-article.md', GOOD_HEADER + 'See <a title="<">x here.\n', 'an HTML tag: <a title=" (line 14 of the file)'),
    'an HTML tag never closed, at the start of a line': ('an-article.md', GOOD_HEADER + 'Text.\n<div\nmore.\n', 'an HTML tag: <div (line 15 of the file)'),
    'a key written with an HTML tag': ('an-article.md', GOOD_HEADER + '- one\n- press <kbd>Ctrl</kbd>\n', 'an HTML tag: <kbd> (line 15 of the file)'),
    'an instruction of another language': ('an-article.md', GOOD_HEADER + '<?php x ?>\n', 'an HTML tag: <? (line 14 of the file)'),
    'a declaration of HTML': ('an-article.md', GOOD_HEADER + '<!DOCTYPE html>\n', 'an HTML tag: <!D (line 14 of the file)'),
    'a section of XML': ('an-article.md', GOOD_HEADER + '<![CDATA[x]]>\n', 'an HTML tag: <![ (line 14 of the file)'),
    'a comparison that is a tag for CommonMark': ('an-article.md', GOOD_HEADER + 'if a<b and b>c\n', 'an HTML tag: <b and b> (line 14 of the file)'),
    'a type that is a tag for CommonMark': ('an-article.md', GOOD_HEADER + 'A List<String> here.\n', 'an HTML tag: <String> (line 14 of the file)'),
    'a name with a value, which is a tag for CommonMark and for Obsidian': (
        'an-article.md', GOOD_HEADER + 'A <j k=l, m> here.\n', 'an HTML tag: <j k=l, m> (line 14 of the file)'),
    'a table': (
        'an-article.md', GOOD_HEADER + 'Text.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n', 'a table: | a | b | |---|---| (line 16 of the file); the site has no tables'),
    'a table without the outer bars': ('an-article.md', GOOD_HEADER + 'a | b\n--- | ---\n1 | 2\n', 'a table: a | b --- | --- (line 14 of the file)'),
    'a table right under a line of text': ('an-article.md', GOOD_HEADER + 'One.\nTwo.\na | b\n:-- | --:\n', 'a table: a | b :-- | --: (line 16 of the file)'),
    'a table in a quotation': ('an-article.md', GOOD_HEADER + '> Quoted.\n>\n> | a | b |\n> |---|---|\n', 'a table: | a | b | |---|---| (line 16 of the file)'),
    'a table in a list': ('an-article.md', GOOD_HEADER + '- one\n- | a | b |\n  |---|---|\n', 'a table: | a | b | |---|---| (line 15 of the file)'),
    'a table with a cell too many in its first line': (
        'an-article.md', GOOD_HEADER + 'a | b | c\n---|---\n', 'a table: a | b | c ---|--- (line 14 of the file)'),
    'a table of one column': ('an-article.md', GOOD_HEADER + '| a |\n|-|\n', 'a table: | a | |-| (line 14 of the file)'),
    'a table of one column with a colon and no bar under it': ('an-article.md', GOOD_HEADER + 'a |\n:---\n', 'a table: a | :--- (line 14 of the file)'),
    'a table with one dash for each column': ('an-article.md', GOOD_HEADER + 'a | b\n- | -\n1 | 2\n', 'a table: | - (line 15 of the file)'),
    'a task to do': ('an-article.md', GOOD_HEADER + 'One.\n\n- [ ] to do\n', 'a task: [ ] (line 16 of the file); the site has no task lists'),
    'a task that is done': ('an-article.md', GOOD_HEADER + '- one\n- [x] done\n', 'a task: [x] (line 15 of the file)'),
    'a task in a numbered list': ('an-article.md', GOOD_HEADER + '1. [ ] to do\n', 'a task: [ ] (line 14 of the file)'),
    'a task in a quotation': ('an-article.md', GOOD_HEADER + '> - [X] done\n', 'a task: [X] (line 14 of the file)'),
    'a task with no text': ('an-article.md', GOOD_HEADER + '- [ ]\n', 'a task: [ ] (line 14 of the file)'),
    'a task with a line under its text': ('an-article.md', GOOD_HEADER + '- [ ] to do\n  ---\n', 'a task: [ ] (line 14 of the file)'),
    'a task with another mark': ('an-article.md', GOOD_HEADER + '- [-] other\n', 'a task: [-] (line 14 of the file)'),
    'a task with a digit for its mark': ('an-article.md', GOOD_HEADER + '- [1] Smith, 2020\n', 'a task: [1] (line 14 of the file)'),
    'a task with a tab after its mark': ('an-article.md', GOOD_HEADER + '- [x]\tdone\n', 'a task: [x] (line 14 of the file)'),
    'a task with nothing but a space after its mark': ('an-article.md', GOOD_HEADER + '- [ ] \n- two\n', 'a task: [ ] (line 14 of the file)'),
    'the definition of a link that nothing uses': (
        'an-article.md', GOOD_HEADER + 'Text.\n\n[a]: https://example.org/\n', 'the definition of a reference link: [a]: (line 16 of the file); the site has no reference links'),
    'a private comment written as a definition': (
        'an-article.md', GOOD_HEADER + 'Text.\n\n[//]: # (a private comment)\n', 'the definition of a reference link: [//]: (line 16 of the file)'),
    'a private comment written as a definition right under a line of text': (
        'an-article.md', GOOD_HEADER + 'Text.\n[//]: # (a private comment)\n', 'the definition of a reference link: [//]: # (a private comment) (line 15 of the file)'),
    'a definition that a link uses': (
        'an-article.md', GOOD_HEADER + 'See [x][a].\n\n[a]: https://example.org/ "A title"\n', 'the definition of a reference link: [a]: (line 16 of the file)'),
    'a definition in a quotation': (
        'an-article.md', GOOD_HEADER + '> One.\n>\n> [a]: https://example.org/\n', 'the definition of a reference link: [a]: (line 16 of the file)'),
    'a definition in a list': (
        'an-article.md', GOOD_HEADER + '- One.\n\n  [a]: https://example.org/\n', 'the definition of a reference link: [a]: (line 16 of the file)'),
    'a definition in a footnote': (
        'an-article.md', GOOD_HEADER + 'T.[^1]\n\n[^1]: Note.\n\n    [a]: https://example.org/\n', 'the definition of a reference link: [a]: (line 18 of the file)'),
    'a definition that is the whole body': (
        'an-article.md', GOOD_HEADER + '[a]: https://example.org/\n', 'the definition of a reference link: [a]: (line 14 of the file)'),
    'a definition over lines': (
        'an-article.md', GOOD_HEADER + '[a\nb]:\nhttps://example.org/\n\nText.\n', 'the definition of a reference link: [a b]: (line 14 of the file)'),
    'a name and one word, which is a definition': (
        'an-article.md', GOOD_HEADER + '[Interviewer]: Why?\n\nText.\n', 'the definition of a reference link: [Interviewer]: (line 14 of the file)'),
    'a definition that looks like a footnote': (
        'an-article.md', GOOD_HEADER + 'T.[^not a note]\n\n[^not a note]: https://example.org/\n', 'the definition of a reference link: [^not a note]: (line 16 of the file)'),
    'a link by its label, with no definition': (
        'an-article.md', GOOD_HEADER + 'One.\nSee [text][label].\n', 'a reference link: [text][label] (line 15 of the file); the site has no reference links'),
    'a link by its text, with no definition': ('an-article.md', GOOD_HEADER + 'See [text][] here.\n', 'a reference link: [text][] (line 14 of the file)'),
    'an image by its label, with no definition': ('an-article.md', GOOD_HEADER + '![alt][img]\n', 'a reference link: ![alt][img] (line 14 of the file)'),
    'a link by its label, with markup and brackets in its text': (
        'an-article.md', GOOD_HEADER + '[see *this* [one]][label]\n', 'a reference link: [see …this… [one]][label] (line 14 of the file)'),
    'two numbers in brackets, side by side': ('an-article.md', GOOD_HEADER + 'See [1][2].\n', 'a reference link: [1][2] (line 14 of the file)'),
    'a strikethrough in the title': ('an-article.md', header('title: A title', 'title: "A ~~b~~ title"') + 'Text.\n', 'title: A ~~b~~ title: a strikethrough: ~~'),
    'a formula in the title': ('an-article.md', header('title: A title', 'title: "A $x$ title"') + 'Text.\n', 'title: A $x$ title: a formula: $x$'),
    'an HTML tag in the title': ('an-article.md', header('title: A title', 'title: "A <b>big</b> title"') + 'Text.\n', 'title: A <b>big</b> title: an HTML tag: <b>'),
    'a reference link in the title': ('an-article.md', header('title: A title', 'title: "A [text][label] title"') + 'Text.\n', 'title: A [text][label] title: a reference link: [text][label]'),
}


@pytest.mark.parametrize('case', list(REFUSED))
def test_build_refuses_a_bad_article(tmp_path, case):
    name, text, field = REFUSED[case]
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, text, name)
    assert name in str(error.value) and field in str(error.value), 'message without the file or %r: %s' % (field, error.value)


def test_build_refuses_a_folder_without_articles(tmp_path):
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK)
    assert 'no article' in str(error.value)


def test_build_refuses_more_than_two_articles_in_the_cv(tmp_path):
    def marked(slug):
        (tmp_path / (slug + '.md')).write_text(also('cv: true').replace('slug: an-article', 'slug: ' + slug) + 'Text.\n', encoding='utf-8')
    marked('one')
    marked('two')
    assert [a.slug for a in articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK) if a.cv] == ['two', 'one']
    marked('three')
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, BACK)
    assert 'cv: true' in str(error.value) and 'three' in str(error.value), 'message without the field or the articles: %s' % error.value


def test_build_escapes_html_written_in_an_article(tmp_path):
    """The build refuses an HTML tag (REFUSED), and behind that refusal the parser still escapes it ('html': False): the same
    text, given to the parser alone, has no tag in it. What the build accepts with a < in it comes out escaped too."""
    html = parser.markdown(BACK).render('A <script>alert(1)</script> and <b style="x" onclick="y">bold</b>.\n\n<div>block</div>\n')
    assert '<script' not in html and '<b ' not in html and '<div' not in html and '&lt;script&gt;' in html and '&lt;div&gt;' in html, html
    assert 'onclick=' not in html.replace('onclick=&quot;', ''), 'an on…= attribute got into the HTML: %s' % html
    found = load_one(tmp_path, header('title: A title', "title: 'A \\<b> title'") + 'A \\<b>bold\\</b>, &lt;i&gt; and a < b.\n')[0]
    assert str(found.text) == '<p>A &lt;b&gt;bold&lt;/b&gt;, &lt;i&gt; and a &lt; b.</p>\n', found.text
    assert str(found.title_html) == 'A &lt;b&gt; title' and found.title == 'A <b> title', found.title_html


def test_braces_mark_only_a_passage_in_brackets_and_a_link_between_notes(tmp_path):
    """After a link, an image, code or emphasis, braces are text, published as they are written: nothing but the language of
    a passage in brackets, or of the text of a link between notes, becomes an attribute."""
    found = with_image(tmp_path, 'A [link](https://example.org/){.vh lang=la}, `code`{.t}, *emphasis*{lang=la}, ![A figure](figure-one.png){.x} '
                       'and <https://example.org/>{target=_blank}.\n')[0]
    assert str(found.text) == ('<p>A <a href="https://example.org/">link</a>{.vh lang=la}, <code>code</code>{.t}, <em>emphasis</em>{lang=la}, '
                               '<img src="/en/articles/an-article/figure-one.png" alt="A figure" width="40" height="30">{.x} '
                               'and <a href="https://example.org/">https://example.org/</a>{target=_blank}.</p>\n'), found.text


# ---------- articles: Obsidian's own syntax (ci/obsidian_syntax.py) ----------

# What looks like Obsidian's syntax and is text: in code, after a backslash, in an address, or simply not it.
TEXT_NOT_SYNTAX = [
    'A `==code==` span, `%%x%%`, `#tag`, `^id`, `[[x]]`, `![[y]]`, `<!-- z -->` and `> [!note]`.',
    '```\n==x== %%y%% #tag ^id [[x]] ![[y]] <!-- z -->\n> [!note]\n```',
    'Text.\n\n    ==x== %%y%% #tag ^id [[x]] <!-- z -->',
    'C# and F# are languages.', 'issue #62 and #1 and #2026', 'x^2 and 2^10 and a^b', 'if a == b and c == d then', 'a == b', 'a === b', '1 == 1', '= =', 'x ==', '== y',
    '[link](https://example.org/page#section)', '<https://example.org/#part>', '<https://en.wikipedia.org/wiki/Foo_(bar)#Section>',
    'https://example.org/page#frag as text', '## C# in 2026', '## Heading #5', 'a#b', 'the #', 'a # b', '&#35;tag', '[text #5](https://example.org/)',
    '100% sure, 50%', 'e-mail a@b', 'CVE-2025-30066 and SHA-256', 'The ^ character alone', 'e = mc^2.', 'press ^C to stop',
    '\\#tag escaped', 'a \\=\\=b\\=\\= c', '\\%\\% and \\%%', 'at the end \\^id', '\\[\\[not a link]]', '!\\[\\[not an embed]]', 'A \\<!-- as text',
    '> [He] said so!', '> \\[!note] as text', '> A quote.\n>\n> — Someone', 'Text.\n\n- [!note] in a list is not a callout', '[x]{lang=la}',
    'Use === instead of ==.', 'if (a === b && c === d)', 'a ==b and c == d', 'A #*word* with asterisks, which are no character of a tag',
    'Fixed in issue #62.', '(see #62) and #63, #64!', 'a ==== b', 'See [[an-article|issue #62]] here.', 'Version #1.2 of it',
    'See https://en.wikipedia.org/wiki/Prudence_(virtue)#History for more.', 'An address with a query: https://example.org/a?b=#part there.',
    # the build takes the character before each of these # for one of a word, and Obsidian reads no tag: checked there
    '-#tag', '_#tag', '/#tag', 'é#tag', '»#tag', '¡#tag', '«#tag»', '¿#tag?',
]


@pytest.mark.parametrize('text', TEXT_NOT_SYNTAX)
def test_build_accepts_text_that_only_looks_like_obsidian_syntax(tmp_path, text):
    found = load_one(tmp_path, GOOD_HEADER + text + '\n')
    assert len(found) == 1 and str(found[0].html), text


def test_a_mark_written_with_a_backslash_is_published_as_the_mark(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + 'A \\#tag, \\%\\%, \\=\\=x\\=\\=, \\[\\[note]] and C#.\n')[0]
    assert str(found.text) == '<p>A #tag, %%, ==x==, [[note]] and C#.</p>\n', found.text


def refusal(tmp_path, text, *files):
    """The message with which the build refuses an article with this text, beside these images."""
    with pytest.raises(articles.ArticleError) as error:
        with_image(tmp_path, text, *files) if files else load_one(tmp_path, text)
    return str(error.value)


def test_message_about_a_mark_says_how_to_write_it_as_text_where_it_is(tmp_path):
    """In the body, a mark that is the text takes a backslash or goes in code. The title and an alternative text have no
    code, and in a title between double quotes YAML keeps a backslash for itself: each message says what works there. The
    line is the mark's, in the file: the body starts on line 14."""
    assert refusal(tmp_path, GOOD_HEADER + 'A #tag here.\n').endswith(
        'a tag goes in the header, under tags; or, if the characters are the text, write \\# or put them in code')
    in_title = refusal(tmp_path, header('title: A title', 'title: "A #tag title"') + 'Text.\n')
    assert in_title.endswith('if the characters are the text, write \\#, or \\\\# in a title between double quotes') and 'in code' not in in_title, in_title
    for written in ('title: "A \\\\#tag title"', "title: 'A \\#tag title'", 'title: A \\#tag title'):  # what the message says to write is accepted
        assert load_one(tmp_path, header('title: A title', written) + 'Text.\n')[0].title == 'A #tag title', written
    in_alt = refusal(tmp_path, '![A ==big== chart](figure-one.png)\n', 'figure-one.png')  # with files, refusal() writes the header
    assert 'image figure-one.png (line 14 of the file): in its alternative text, a highlight: ==big==;' in in_alt, in_alt
    assert in_alt.endswith('if the characters are the text, write \\=\\=') and 'in code' not in in_alt and 'emphasis' not in in_alt, in_alt


# What looks like a mark that Obsidian renders and the site does not, and is text: how the build publishes it. What Obsidian
# might have read as a mark was checked there on 2026-12-15 (ADR 17, "What was checked in Obsidian"), and it reads text.
PUBLISHED_AS_WRITTEN = {
    # the mark itself, not quite
    'about ~5 and ~6': '<p>about ~5 and ~6</p>', 'cd ~/a and ~/b': '<p>cd ~/a and ~/b</p>', '~~~\na\n~~~': '<pre tabindex="0"><code>a\n</code></pre>',
    'A ~single~ word, ~two words~ and a~b~c': '<p>A ~single~ word, ~two words~ and a~b~c</p>',
    'It cost US$ 5.': '<p>It cost US$ 5.</p>', '$HOME': '<p>$HOME</p>', 'One $.\n\nAnother $.': '<p>One $.</p>\n<p>Another $.</p>',
    'It cost $5 and then $10.': '<p>It cost $5 and then $10.</p>', 'From $5 to $10, about US$3': '<p>From $5 to $10, about US$3</p>',
    'It cost $5-$10.': '<p>It cost $5-$10.</p>', 'It cost $5 and\n$10.': '<p>It cost $5 and\n$10.</p>',
    'From R$ 50 to R$ 60.': '<p>From R$ 50 to R$ 60.</p>', '$HOME and $USER': '<p>$HOME and $USER</p>',
    'a < b and c > d': '<p>a &lt; b and c &gt; d</p>', 'x <3 y and 2 > 1': '<p>x &lt;3 y and 2 &gt; 1</p>', 'if a<b then': '<p>if a&lt;b then</p>',
    'A Map<String, Integer> here.': '<p>A Map&lt;String, Integer&gt; here.</p>', '<String, Integer> first': '<p>&lt;String, Integer&gt; first</p>',
    'a <foo_bar> and a <g.h>': '<p>a &lt;foo_bar&gt; and a &lt;g.h&gt;</p>',
    'a <- b -> c': '<p>a &lt;- b -&gt; c</p>', 'if a<b and c == "d"': '<p>if a&lt;b and c == &quot;d&quot;</p>',
    'a | b, a bar in a sentence': '<p>a | b, a bar in a sentence</p>', 'a | b\nc | d': '<p>a | b\nc | d</p>', '+---+---+': '<p>+---+---+</p>',
    'a -- b | c': '<p>a -- b | c</p>', 'A | B\n---': '<h2>A | B</h2>', '| a\n---': '<h2>| a</h2>', 'a |\n---': '<h2>a |</h2>', '| a |\n---': '<h2>| a |</h2>', '## | a': '<h2>| a</h2>', '| one |\n\n---': '<p>| one |</p>\n<hr>',
    '- [x](https://example.org/) a link': '<ul>\n<li><a href="https://example.org/">x</a> a link</li>\n</ul>',
    '- [x]{lang=la} a passage': '<ul>\n<li><span lang="la">x</span> a passage</li>\n</ul>', '- [two] letters': '<ul>\n<li>[two] letters</li>\n</ul>',
    '- [T]he author': '<ul>\n<li>[T]he author</li>\n</ul>', '- [x]no space': '<ul>\n<li>[x]no space</li>\n</ul>',
    '- [`x`] in code': '<ul>\n<li>[<code>x</code>] in code</li>\n</ul>', '[ ] in no list': '<p>[ ] in no list</p>',
    '- one\n\n  [ ] its second paragraph': '<ul>\n<li>\n<p>one</p>\n<p>[ ] its second paragraph</p>\n</li>\n</ul>',
    '[Interviewer]: Why do you ask?': '<p>[Interviewer]: Why do you ask?</p>', 'One.\n[Interviewer]: Why do you ask?': '<p>One.\n[Interviewer]: Why do you ask?</p>',
    'x[0][1] and f(x)[0][1]': '<p>x[0][1] and f(x)[0][1]</p>', 'x[0][1][2]': '<p>x[0][1][2]</p>', 'A [text] here.': '<p>A [text] here.</p>',
    # in code
    'In code, `~~a~~`, `$x$`, `<b>`, `|-|-|`, `[a][b]` and `[a]: b`':
        '<p>In code, <code>~~a~~</code>, <code>$x$</code>, <code>&lt;b&gt;</code>, <code>|-|-|</code>, <code>[a][b]</code> and <code>[a]: b</code></p>',
    '```\n~~a~~ $x$ <b>\n| a |\n|---|\n- [ ] [a][b]\n[a]: b\n```':
        '<pre tabindex="0"><code>~~a~~ $x$ &lt;b&gt;\n| a |\n|---|\n- [ ] [a][b]\n[a]: b\n</code></pre>',
    'One.\n\n    [a]: https://example.org/': '<p>One.</p>\n<pre tabindex="0"><code>[a]: https://example.org/\n</code></pre>',
    # in an address
    '<https://example.org/~~a~~/$x$>': '<p><a href="https://example.org/~~a~~/$x$">https://example.org/~~a~~/$x$</a></p>',
    '[x](https://example.org/~~a~~/$x$?a|b)': '<p><a href="https://example.org/~~a~~/$x$?a%7Cb">x</a></p>',
    'See https://example.org/~one/two as text.': '<p>See https://example.org/~one/two as text.</p>',
    'See https://example.org/a$b$c as text.': '<p>See https://example.org/a$b$c as text.</p>',
    'See https://example.org/a$b and c$ here.': '<p>See https://example.org/a$b and c$ here.</p>',
    # with a backslash
    '\\~\\~a\\~\\~ and \\~b\\~': '<p>~~a~~ and ~b~</p>', '\\$x\\$': '<p>$x$</p>', '\\<b>bold\\</b>': '<p>&lt;b&gt;bold&lt;/b&gt;</p>',
    'a \\| b\n---\\|---': '<p>a | b\n---|---</p>', 'a \\|\n:---': '<p>a |\n:---</p>', '\\| a\n---': '<h2>| a</h2>',
    '- \\[ ] to do': '<ul>\n<li>[ ] to do</li>\n</ul>', '\\[a\\]\\[b\\] and \\[a][b]': '<p>[a][b] and [a][b]</p>',
    '\\[a\\]: https://example.org/': '<p>[a]: https://example.org/</p>',
    # as an entity
    '&#126;&#126;a&#126;&#126;': '<p>~~a~~</p>', '&#36;x&#36;': '<p>$x$</p>', '&lt;b&gt;': '<p>&lt;b&gt;</p>',
    'a &#124; b\n---&#124;---': '<p>a | b\n---|---</p>', '- &#91; ] to do': '<ul>\n<li>[ ] to do</li>\n</ul>',
    '&#91;a][b]': '<p>[a][b]</p>', '&#91;a]: https://example.org/': '<p>[a]: https://example.org/</p>',
}


@pytest.mark.parametrize('text', list(PUBLISHED_AS_WRITTEN))
def test_text_that_only_looks_like_what_obsidian_renders_is_published_as_written(tmp_path, text):
    found = load_one(tmp_path, GOOD_HEADER + text + '\n')[0]
    assert str(found.text) == PUBLISHED_AS_WRITTEN[text] + '\n', found.text


def test_passage_in_brackets_before_a_footnote_is_no_reference_link(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + 'He wrote [sic][^1].\n\n[^1]: The note.\n')[0]
    assert str(found.text).startswith('<p>He wrote [sic]<sup class="footnote-ref">'), found.text


# Each mark of those, and the two others that have brackets, where it is refused; how its message says to write it; and the text written so,
# which publishes the mark. In an alternative text, a ] without a backslash would close the text.
WRITTEN_AS_TEXT = {
    'two tildes': ('~~a~~', '\\~\\~', '\\~\\~a\\~\\~'),
    'a formula': ('$a$', '\\$', '\\$a\\$'),
    'an HTML tag': ('<b>a</b>', '\\<', '\\<b>a\\</b>'),
    'a table': ('|-|-|', '\\| for each bar', '\\|-\\|-\\|'),
    'a reference link': ('[a][b]', '\\[ and \\]', '\\[a\\]\\[b\\]'),
    'a definition': ('[a]: b', '\\[ and \\]', '\\[a\\]: b'),
    'a footnote cited and not defined': ('A chart[^1]', '\\[^1\\]', 'A chart\\[^1\\]'),
    'a link between notes that could not be read': ('[[a [b] c]]', '\\[ and \\]', '\\[\\[a \\[b\\] c\\]\\]'),
    'a link between notes with one bracket too few': ('[[a] b]', '\\[ and \\]', '\\[\\[a\\] b\\]'),
}


@pytest.mark.parametrize('mark', list(WRITTEN_AS_TEXT))
def test_what_a_message_says_to_write_is_published_where_it_is_said(tmp_path, mark):
    """In the body, in a title (without quotes, in single and in double quotes, where YAML takes a backslash for its own)
    and in an alternative text: the mark is refused, the message says how to write its characters, and, written so, they are
    published as the mark."""
    text, says, written = WRITTEN_AS_TEXT[mark]
    doubled = says.replace('\\', '\\\\')
    in_body = refusal(tmp_path, GOOD_HEADER + 'One.\n\n%s\n' % text)
    assert '(line 16 of the file); ' in in_body and in_body.endswith('; or, if the characters are the text, write %s or put them in code' % says), in_body
    assert html_text(str(load_one(tmp_path, GOOD_HEADER + 'One.\n\n%s\n' % written)[0].text)) == '<p>One.</p>\n<p>%s</p>\n' % text
    in_title = refusal(tmp_path, header('title: A title', "title: '%s'" % text) + 'Text.\n')
    assert in_title.endswith('if the characters are the text, write %s, or %s in a title between double quotes' % (says, doubled)), in_title
    for title in ('title: %s' % written, "title: '%s'" % written, 'title: "%s"' % written.replace('\\', '\\\\')):
        if title == 'title: ' + written and ': ' in written:
            continue  # YAML takes a title with a colon only in quotes
        assert load_one(tmp_path, header('title: A title', title) + 'Text.\n')[0].title == text, title
    in_alt = refusal(tmp_path, '![%s](figure-one.png)\n' % text, 'figure-one.png')
    assert 'in its alternative text, ' in in_alt and in_alt.endswith('if the characters are the text, write %s' % says), in_alt
    assert 'alt="%s"' % text in html_text(str(with_image(tmp_path, '![%s](figure-one.png)\n' % written)[0].text))


def test_message_about_a_task_says_how_to_write_it_as_text(tmp_path):
    said = refusal(tmp_path, GOOD_HEADER + '- [ ] to do\n')
    assert said.endswith('the site has no task lists: write a plain list; or, if the characters are the text, write \\[ or put them in code'), said


# The characters right after which a # starts no tag for Obsidian, each checked there on 2026-12-14 (ADR 17, "What was checked in Obsidian"),
# written here again, and not read from ci/obsidian_syntax.py (NO_TAG_AFTER): a passage with a # after the character, and
# how the build publishes it.
NO_TAG_AFTER = {
    'a parenthesis': ('A (#one) in parentheses', 'A (#one) in parentheses'),
    'a quotation mark': ('A "#one" in quotation marks', 'A &quot;#one&quot; in quotation marks'),
    'a curly quotation mark': ('A “#one” in curly ones', 'A “#one” in curly ones'),
    'a dash': ('One—#one', 'One—#one'),
    'a colon': ('key:#one', 'key:#one'),
    'an equals sign': ('x=#one', 'x=#one'),
    'a bar': ('a|#one', 'a|#one'),
}
# Where a tag is still one, on a line that has such a passage: the line, with {} for the passage.
STILL_A_TAG = {'after white space': '{} and a #tag', 'at the start of the line': '#tag and {}', 'after a bracket': '{} and a [#tag]'}


@pytest.mark.parametrize('character', list(NO_TAG_AFTER))
def test_hash_after_a_character_obsidian_reads_no_tag_after_is_published_as_written(tmp_path, character):
    passage, published = NO_TAG_AFTER[character]
    found = load_one(tmp_path, GOOD_HEADER + passage + '\n')[0]
    assert str(found.text) == '<p>%s</p>\n' % published, found.text


@pytest.mark.parametrize('where', list(STILL_A_TAG))
@pytest.mark.parametrize('character', list(NO_TAG_AFTER))
def test_tag_is_still_refused_on_a_line_with_a_character_that_starts_none(tmp_path, character, where):
    """The message names #tag: the #one right after the character was passed over, and the tag on the same line found."""
    line = STILL_A_TAG[where].format(NO_TAG_AFTER[character][0])
    assert 'src/articles/an-article.md: a tag: #tag (line 14 of the file)' in refusal(tmp_path, GOOD_HEADER + line + '\n'), line


@pytest.mark.parametrize('character', list(NO_TAG_AFTER))
def test_title_and_alternative_text_take_a_hash_as_the_body_does(tmp_path, character):
    """The title and an alternative text are checked with the same list: the # after the character is the text there
    too, and a tag after white space, on the same line, is refused as before."""
    passage, published = NO_TAG_AFTER[character]
    assert load_one(tmp_path, header('title: A title', "title: '%s'" % passage) + 'Text.\n')[0].title == passage
    in_title = refusal(tmp_path, header('title: A title', "title: '%s and a #tag'" % passage) + 'Text.\n')
    assert 'title: %s and a #tag: a tag: #tag;' % passage in in_title, in_title
    shown = with_image(tmp_path, '![%s](figure-one.png)\n' % passage)[0]
    assert str(shown.text) == '<figure><img src="/en/articles/an-article/figure-one.png" alt="%s" width="40" height="30"></figure>\n' % published, shown.text
    in_alt = refusal(tmp_path, '![%s and a #tag](figure-one.png)\n' % passage, 'figure-one.png')  # with files, refusal() writes the header
    assert '(line 14 of the file): in its alternative text, a tag: #tag;' in in_alt, in_alt


def test_title_of_a_link_and_text_of_a_link_between_notes_are_published_as_written(tmp_path):
    """Nothing is looked for in the title of a link, which is an attribute, or in the text after the | of a link between
    notes, which Obsidian shows as it is written and where a backslash is a backslash: the page says what the note says."""
    found = linked(tmp_path, '[text](https://example.org/ "a #tag and %%more%%") and [[Zulu, the Last One|  a #tag, ==b==, \\# and %%c%%  ]].\n')
    assert str(found['an-article'].text) == (
        '<p><a href="https://example.org/" title="a #tag and %%more%%">text</a> and '
        '<a href="https://arthurceicorrea.dev/en/articles/zulu-note/">  a #tag, ==b==, \\# and %%c%%  </a>.</p>\n'), found['an-article'].text


def test_link_between_notes_is_converted_inside_a_footnote(tmp_path):
    found = linked(tmp_path, 'One.^[See [[Zulu, the Last One]].] Two.[^a]\n\n[^a]: And [[Zulu, the Last One|the other]].\n')
    there = '<a href="https://arthurceicorrea.dev/en/articles/zulu-note/">'
    text = str(found['an-article'].text)
    assert '<p>See %sZulu, the Last One</a>. <a href="#fnref1"' % there in text and '<p>And %sthe other</a>. <a href="#fnref2"' % there in text, text


def test_link_between_notes_written_with_md_never_finds_another_file(tmp_path):
    """For Obsidian, [[note.md]] is the file note.md. Here a name is the file's without .md, so it could only be a file named
    note.md.md, another note: the link is refused before any note is looked for."""
    (tmp_path / 'an-article.md.md').write_text(header(slug='other') + 'Text.\n', encoding='utf-8')
    assert ('src/articles/an-article.md: [[an-article.md|the note]] (line 14 of the file): a link between notes names the file of a note without '
            'its .md: write [[an-article|the note]]') in refusal(tmp_path, GOOD_HEADER + 'See [[an-article.md|the note]].\n')


def linked(tmp_path, body, back='Back to [[A Note, With Its Title|the first]].'):
    """Two notes, each named in the vault by its title and published at its slug; the first has this body."""
    (tmp_path / 'Zulu, the Last One.md').write_text(header(slug='zulu-note') + back + '\n', encoding='utf-8')
    found = load_one(tmp_path, GOOD_HEADER + body, 'A Note, With Its Title.md')
    return {a.slug: a for a in found}


def test_link_between_notes_names_the_file_and_leads_to_the_slug(tmp_path):
    """[[note]] names a note by its file, as Obsidian does, and the link leads to the address of its slug field; the note
    it names is read after the one that names it."""
    found = linked(tmp_path, 'See [[Zulu, the Last One]] and [[Zulu, the Last One|the *other* <note> & "more"]].\n')
    there = '<a href="https://arthurceicorrea.dev/en/articles/zulu-note/">'
    assert str(found['an-article'].text) == ('<p>See %sZulu, the Last One</a> and %sthe *other* &lt;note&gt; &amp; &quot;more&quot;</a>.</p>\n' % (there, there)), \
        found['an-article'].text
    assert str(found['an-article'].html) == str(found['an-article'].text), 'the feed carries the same links, already whole'
    assert str(found['zulu-note'].text) == '<p>Back to <a href="https://arthurceicorrea.dev/en/articles/an-article/">the first</a>.</p>\n', found['zulu-note'].text


def test_link_between_notes_may_mark_the_language_of_its_text_and_name_its_own_note(tmp_path):
    found = linked(tmp_path, '## On [[Zulu, the Last One|telos]]{lang=grc-Latn}\n\n[[A Note, With Its Title]] and `[[Zulu, the Last One]]` and \\[\\[Zulu]].\n')
    assert str(found['an-article'].text) == (
        '<h2>On <a href="https://arthurceicorrea.dev/en/articles/zulu-note/" lang="grc-Latn">telos</a></h2>\n'
        '<p><a href="https://arthurceicorrea.dev/en/articles/an-article/">A Note, With Its Title</a> and <code>[[Zulu, the Last One]]</code> '
        'and [[Zulu]].</p>\n'), found['an-article'].text


def test_link_between_notes_does_not_find_a_note_by_its_slug(tmp_path):
    """The name is the file's, not the slug: [[zulu-note]] is a note Obsidian does not have."""
    with pytest.raises(articles.ArticleError) as error:
        linked(tmp_path, 'See [[zulu-note]].\n')
    assert 'src/articles/A Note, With Its Title.md: [[zulu-note]] (line 14 of the file): there is no published note named zulu-note' in str(error.value), error.value


# ---------- articles: images ----------

PNG = pictures.png(40, 30)  # every image the tests write is 40 by 30, unless one says otherwise (tests/pictures.py)


def with_image(tmp_path, body, *names):
    """The articles read from a folder with one article, with this body, and these files beside it."""
    for name in names or ['figure-one.png']:
        (tmp_path / name).write_bytes(PNG if name.endswith('.svg') else pictures.picture(name))
    return load_one(tmp_path, GOOD_HEADER + body)


def test_image_is_served_from_the_article_address_with_its_alternative_text(tmp_path):
    found = with_image(tmp_path, 'Text.\n\n![A chart: 2 < 3 & "more"\nthan \\*before\\*](figure-one.png)\n')[0]
    alt = 'alt="A chart: 2 &lt; 3 &amp; &quot;more&quot;\nthan *before*"'
    assert '<figure><img src="/en/articles/an-article/figure-one.png" %s width="40" height="30"></figure>' % alt in str(found.text), 'on the page: %s' % found.text
    assert '<figure><img src="https://arthurceicorrea.dev/en/articles/an-article/figure-one.png" %s width="40" height="30"></figure>' % alt in str(found.html), 'in the feed: %s' % found.html
    assert found.images == ['figure-one.png'] and found.words == 1, 'the images of the article, and its words: %s, %d' % (found.images, found.words)


def test_image_may_be_a_jpg_a_jpeg_or_a_webp(tmp_path):
    found = with_image(tmp_path, '![One](figure-one.jpg) ![Two](figure-two.jpeg) ![Three](figure-3.webp) ![Four](figure-four.png)\n',
                       'figure-one.jpg', 'figure-two.jpeg', 'figure-3.webp', 'figure-four.png')[0]
    assert found.images == ['figure-3.webp', 'figure-four.png', 'figure-one.jpg', 'figure-two.jpeg'], found.images


def test_image_alternative_text_may_have_a_bar_that_is_no_size(tmp_path):
    found = with_image(tmp_path, '![A or B | C](figure-one.png) and ![Load at 300\\|300](figure-one.png) and ![Ratio 3|2 of the sides](figure-one.png)\n')[0]
    assert [alt for alt in re.findall(r'alt="([^"]*)"', str(found.text))] == ['A or B | C', 'Load at 300|300', 'Ratio 3|2 of the sides'], found.text


def test_image_may_be_shown_twice_inside_a_link_and_by_two_articles(tmp_path):
    (tmp_path / 'other.md').write_text(header(slug='other') + '![The same figure](figure-one.png)\n', encoding='utf-8')
    found = with_image(tmp_path, '[![A figure](figure-one.png)](https://example.org/) and ![again](figure-one.png) ![two](figure-2.webp)\n',
                       'figure-one.png', 'figure-2.webp')
    assert {a.slug: a.images for a in found} == {'an-article': ['figure-2.webp', 'figure-one.png'], 'other': ['figure-one.png']}
    text = str([a for a in found if a.slug == 'an-article'][0].text)
    assert '<a href="https://example.org/"><img src="/en/articles/an-article/figure-one.png" alt="A figure" width="40" height="30"></a>' in text, text


def test_paragraph_of_images_alone_is_a_figure(tmp_path):
    """A paragraph with nothing but images, each in a link or not, is a <figure>, and the first <p> is then the first text,
    whose first letter is the drop cap. An image among words stays in its paragraph, and one in a list, in its item."""
    image = '<img src="/en/articles/an-article/figure-one.png" alt="A" width="40" height="30">'
    written = {'![A](figure-one.png)': '<figure>%s</figure>' % image, '![A](figure-one.png)\n![A](figure-one.png)': '<figure>%s\n%s</figure>' % (image, image),
               '[![A](figure-one.png)](https://example.org/)': '<figure><a href="https://example.org/">%s</a></figure>' % image,
               'See ![A](figure-one.png)': '<p>See %s</p>' % image, '![A](figure-one.png) here': '<p>%s here</p>' % image,
               '[![A](figure-one.png) here](https://example.org/)': '<p><a href="https://example.org/">%s here</a></p>' % image,
               '- ![A](figure-one.png)': '<ul>\n<li>%s</li>\n</ul>' % image, 'Text.': '<p>Text.</p>'}
    for text, html in written.items():
        (tmp_path / 'an-article.md').unlink(missing_ok=True)
        found = with_image(tmp_path, text + '\n\nThe text, with the ![A](figure-one.png) there too.\n')[0]
        assert str(found.text).startswith(html + '\n<p>The text, '), '%r: %s' % (text, found.text)


def test_text_may_have_a_footnote_and_code_anywhere_but_at_its_opening(tmp_path):
    for text in ('A word, `code` and a note.[^1]', '![A](figure-one.png)\n\nA word.[^1]', '- `code`\n\nA word.[^1]\n\n`code` in the second paragraph.',
                 '```\ncode\n```\n\nA word.[^1]', '## `code`\n\nA word.[^1]', '![A](figure-one.png) `code` after an image.[^1]', '- only a list[^1]'):
        assert with_image(tmp_path, text + '\n\n![A](figure-one.png)\n\n[^1]: `code` in a note.\n')


ADOBE = b'Adobe\0d\0\0\0\0\x01'  # the block that says how a JPEG's colours are written
NEXT_PART = pictures.jpeg_block(0xC4, b'\x11\xff\xd9\x22') + pictures.jpeg_block(0xDA, b'\x01\x01\0\0\x3f\0') + b'\x12\xff\xd0\x34'
SIZES = {
    'a PNG': ('figure.png', pictures.png(300, 200)),
    'a PNG with its density, its colours and a colour profile': ('figure.png', pictures.png(300, 200, blocks=b''.join(
        pictures.png_block(name, bytes(9)) for name in (b'gAMA', b'cHRM', b'iCCP', b'cICP', b'sBIT', b'pHYs', b'bKGD', b'tRNS')))),
    'a JPEG': ('figure.jpg', pictures.jpeg(300, 200)), 'a JPEG named .jpeg': ('figure.jpeg', pictures.jpeg(300, 200)),
    # in parts, with tables between them, where the bytes FF D9 are a table's and do not end the image
    'a progressive JPEG': ('figure.jpg', pictures.jpeg(300, 200, marker=0xC2)[:-2] + NEXT_PART + b'\xff\xd9'),
    'a JPEG with a colour profile': ('figure.jpg', pictures.jpeg(300, 200, blocks=pictures.jpeg_block(0xE2, b'ICC_PROFILE\0\x01\x01' + bytes(128)))),
    'a JPEG with the colours of Adobe': ('figure.jpg', pictures.jpeg(300, 200, blocks=pictures.jpeg_block(0xEE, ADOBE))),
    'a JPEG with the colours of Adobe, as Photoshop writes them': ('figure.jpg', pictures.jpeg(300, 200, blocks=pictures.jpeg_block(0xEE, ADOBE + bytes(20)))),
    'a JPEG with filling between its blocks': ('figure.jpg', pictures.jpeg(300, 200).replace(b'\xff\xc0', b'\xff\xff\xff\xc0', 1)),
    'a lossy WebP': ('figure.webp', pictures.webp(300, 200)), 'a lossless WebP': ('figure.webp', pictures.webp(300, 200, 'VP8L')),
    'a WebP with transparency and a colour profile': ('figure.webp', pictures.webp(
        300, 200, 'VP8X', blocks=pictures.webp_block(b'ICCP', bytes(128)) + pictures.webp_block(b'ALPH', bytes(9)))),
}


@pytest.mark.parametrize('case', list(SIZES))
def test_image_carries_the_width_and_the_height_of_its_file(tmp_path, case):
    """On the page and in the feed, so that the text does not move while the image loads."""
    name, content = SIZES[case]
    (tmp_path / name).write_bytes(content)
    found = load_one(tmp_path, GOOD_HEADER + 'Text.\n\n![A](%s)\n' % name)[0]
    for where, html in (('page', found.text), ('feed', found.html)):
        assert '%s" alt="A" width="300" height="200">' % name in str(html), 'on the %s: %s' % (where, html)


DAMAGED, TURNED = 'the file is damaged', 'it is stored turned, with an orientation in its metadata (EXIF %d)'
ANIMATED, CARRIES = 'it is animated, and would play on its own, with no way to stop it', 'it carries more than the image: %s; nobody sees it on the page'
# The file, and what the message must say of it. Every text has the image on line 15 of the file.
FILES_REFUSED = {
    'a JPEG named as a PNG': ('figure.png', pictures.jpeg(40, 30), 'its name says it is a PNG, and its content is a JPEG'),
    'a PNG named as a JPEG': ('figure.jpg', pictures.png(40, 30), 'its name says it is a JPEG, and its content is a PNG'),
    'a WebP named as a JPEG': ('figure.jpeg', pictures.webp(40, 30), 'its name says it is a JPEG, and its content is a WebP'),
    'a PNG named as a WebP': ('figure.webp', pictures.png(40, 30), 'its name says it is a WebP, and its content is a PNG'),
    'a text named as a PNG': ('figure.png', b'<svg onload="alert(1)">', 'its content is none of PNG, JPEG and WebP'),
    'a sound in the same container as a WebP': ('figure.webp', b'RIFF\x04\0\0\0WAVE', 'its content is none of PNG, JPEG and WebP'),
    'an empty file': ('figure.png', b'', 'its content is none of PNG, JPEG and WebP'),
    'a PNG cut short': ('figure.png', pictures.png(40, 30)[:-20], DAMAGED),
    'a PNG without its end': ('figure.png', pictures.png(40, 30)[:-12], DAMAGED),
    'a PNG with a byte changed in its image': ('figure.png', pictures.png(40, 30)[:45] + b'\x55' + pictures.png(40, 30)[46:], 'does not match its checksum'),
    'a PNG that does not start with its size': (
        'figure.png', pictures.png(40, 30)[:8] + pictures.png_block(b'tEXt', b'a') + pictures.png(40, 30)[8:], 'does not start with its size'),
    'a PNG with no image': ('figure.png', pictures.png(40, 30)[:33] + pictures.png_block(b'IEND', b''), 'the PNG has no image in it'),
    'a PNG with no width': ('figure.png', pictures.png(0, 30), 'it says its size is 0 by 30'),
    'a JPEG cut short': ('figure.jpg', pictures.jpeg(40, 30)[:-2], 'the JPEG has no end'),
    'a JPEG cut short, with a thumbnail that is whole': ('figure.jpg', pictures.jpeg(40, 30, pictures.exif(1) + pictures.jpeg(16, 12))[:-2], 'the JPEG has no end'),
    'a JPEG cut in its first blocks': ('figure.jpg', pictures.jpeg(40, 30)[:30], DAMAGED),
    'a JPEG that says no size': ('figure.jpg', pictures.jpeg(40, 30, marker=0xC8), 'the JPEG does not say its size'),
    'a JPEG with no image': ('figure.jpg', b'\xff\xd8\xff\xd9', 'the JPEG has no image in it'),
    'a JPEG with a block out of place': ('figure.jpg', pictures.jpeg(40, 30).replace(b'\xff\xc4', b'\x00\xc4', 1), 'does not start where the one before it ends'),
    'a JPEG with no height': ('figure.jpg', pictures.jpeg(40, 0), 'it says its size is 40 by 0'),
    'a WebP cut short': ('figure.webp', pictures.webp(40, 30)[:-4], 'the WebP is shorter than it says'),
    'a WebP with a block that goes past its end': (
        'figure.webp', pictures.webp(40, 30)[:16] + b'\x7f\0\0\0' + pictures.webp(40, 30)[20:], 'a block of the WebP goes past its end'),
    'a WebP with metadata and no image': (
        'figure.webp', b'RIFF\x1c\0\0\0WEBP' + pictures.webp_block(b'EXIF', pictures.exif(1)[:8] + bytes(8)), 'the WebP has no image in it'),
    'a lossy WebP whose image is not one': ('figure.webp', pictures.webp(40, 30).replace(b'\x9d\x01\x2a', b'\0\0\0'), 'does not start as one'),
    'a lossless WebP whose image is not one': ('figure.webp', pictures.webp(40, 30, 'VP8L').replace(b'\x2f', b'\x2e'), 'does not start as one'),
    'a PNG stored turned': ('figure.png', pictures.png(40, 30, pictures.exif(6)), TURNED % 6),
    'a JPEG stored turned': ('figure.jpg', pictures.jpeg(40, 30, pictures.exif(8)), TURNED % 8),
    'a JPEG stored mirrored, with the other order of bytes': ('figure.jpg', pictures.jpeg(40, 30, pictures.exif(2, '>')), TURNED % 2),
    'a WebP stored turned': ('figure.webp', pictures.webp(40, 30, 'VP8X', pictures.exif(3)), TURNED % 3),
    'a JPEG with metadata that cannot be read': ('figure.jpg', pictures.jpeg(40, 30, b'XX' + bytes(12)), 'its EXIF metadata cannot be read'),
    'a progressive JPEG cut short in its second part': ('figure.jpg', pictures.jpeg(40, 30, marker=0xC2)[:-2] + NEXT_PART, 'the JPEG has no end'),
    # an image that plays on its own (WCAG 2.2.2)
    'an animated PNG': ('figure.png', pictures.png(40, 30, blocks=pictures.png_block(b'acTL', bytes(8)) + pictures.png_block(b'fcTL', bytes(26))), ANIMATED),
    'an animated WebP': ('figure.webp', pictures.webp(40, 30, 'VP8X', blocks=pictures.webp_block(b'ANIM', bytes(6)) + pictures.webp_block(b'ANMF', bytes(24))), ANIMATED),
    # what would be published with the file, unseen: it may say where, when and with what the image was made
    'a PNG with EXIF': ('figure.png', pictures.png(40, 30, pictures.exif(1)), CARRIES % 'EXIF'),
    'a PNG with texts and a date': ('figure.png', pictures.png(40, 30, blocks=pictures.png_block(b'tEXt', b'Author\0Someone') + pictures.png_block(
        b'iTXt', b'XML:com.adobe.xmp\0\0\0\0\0<x/>') + pictures.png_block(b'zTXt', b'Comment\0\0x') + pictures.png_block(b'tIME', bytes(7))), CARRIES % 'a text, a date'),
    'a PNG with a block nobody knows': ('figure.png', pictures.png(40, 30, blocks=pictures.png_block(b'caBX', b'jumb')), CARRIES % 'the block caBX'),
    'a JPEG with EXIF': ('figure.jpg', pictures.jpeg(40, 30, pictures.exif(1)), CARRIES % 'EXIF'),
    'a JPEG with an orientation that means nothing': ('figure.jpg', pictures.jpeg(40, 30, pictures.exif(0)), CARRIES % 'EXIF'),
    'a JPEG with XMP, IPTC and a comment': ('figure.jpg', pictures.jpeg(40, 30, blocks=pictures.jpeg_block(0xE1, b'http://ns.adobe.com/xap/1.0/\0<x/>') + pictures.jpeg_block(
        0xED, b'Photoshop 3.0\0') + pictures.jpeg_block(0xFE, b'made by someone')), CARRIES % 'XMP, IPTC, a comment'),
    'a JPEG with a thumbnail outside its EXIF': (
        'figure.jpg', pictures.jpeg(40, 30).replace(b'\x01\0\x01\0\0\xff', b'\x01\0\x01\x01\x01\xff', 1), CARRIES % 'a thumbnail'),
    'a JPEG with a block nobody knows': ('figure.jpg', pictures.jpeg(40, 30, blocks=pictures.jpeg_block(0xE2, b'MPF\0' + bytes(8))), CARRIES % 'the block FF E2'),
    'a JPEG with a comment after the first part of the image': (
        'figure.jpg', pictures.jpeg(40, 30, marker=0xC2)[:-2] + pictures.jpeg_block(0xFE, b'made by someone') + NEXT_PART + b'\xff\xd9', CARRIES % 'a comment'),
    'a WebP with EXIF': ('figure.webp', pictures.webp(40, 30, 'VP8X', pictures.exif(1)), CARRIES % 'EXIF'),
    'a WebP with XMP': ('figure.webp', pictures.webp(40, 30, 'VP8X', blocks=pictures.webp_block(b'XMP ', b'<x/>')), CARRIES % 'XMP'),
    'a WebP with a block nobody knows': ('figure.webp', pictures.webp(40, 30, 'VP8X', blocks=pictures.webp_block(b'C2PA', b'jumb')), CARRIES % 'the block C2PA'),
    # after its end, where a phone keeps a video and a program may have left what was cropped
    'a PNG with another image after its end': ('figure.png', pictures.png(40, 30) + bytes(70), CARRIES % '70 bytes after the end of the image'),
    'a JPEG with a video after its end': ('figure.jpg', pictures.jpeg(40, 30) + b'\0\0\0\x18ftypmp42', CARRIES % '12 bytes after the end of the image'),
    'a WebP with something after its end': ('figure.webp', pictures.webp(40, 30) + b'x', CARRIES % '1 bytes after the end of the image'),
}


@pytest.mark.parametrize('case', list(FILES_REFUSED))
def test_build_refuses_an_image_whose_file_cannot_be_published(tmp_path, case):
    """The message names the article's file, the image, the line and what is wrong with the image's file (ci/images.py)."""
    name, content, message = FILES_REFUSED[case]
    (tmp_path / name).write_bytes(content)
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, GOOD_HEADER + 'Text.\n![A](%s)\n' % name)
    assert str(error.value).startswith('src/articles/an-article.md: image %s (line 15 of the file): ' % name) and message in str(error.value), error.value


def test_build_copies_each_image_to_the_address_of_its_article(tmp_path):
    source, out = tmp_path / 'articles', tmp_path / 'site'
    source.mkdir()
    (source / 'other.md').write_text(header(slug='other') + '![The same figure](figure-one.png)\n', encoding='utf-8')
    found = with_image(source, '![A figure](figure-one.png)\n')
    articles.copy_images(found, str(source), str(out))
    copied = sorted(str(p.relative_to(out)).replace(os.sep, '/') for p in out.rglob('*') if p.is_file())
    assert copied == ['en/articles/an-article/figure-one.png', 'en/articles/other/figure-one.png'], 'the files copied: %s' % copied
    assert all((out / name).read_bytes() == PNG for name in copied), 'an image is copied byte for byte'
    with pytest.raises(articles.ArticleError) as error:
        articles.copy_images(found, str(source), str(out))
    assert 'src/articles/figure-one.png: the site already has a file at /en/articles/' in str(error.value), error.value


# (the body, the files beside the note, what the message must say besides the article's file)
IMAGES_REFUSED = {
    'no alternative text': ('Text.\n\n![](figure-one.png)\n', [], 'image figure-one.png (line 16 of the file): an image without alternative text'),
    'alternative text of spaces': ('![ ](figure-one.png)\n', [], '(line 14 of the file): an image without alternative text'),
    'a file that is not there': ('One.\nTwo ![x](figure-two.png)\n', [], 'image figure-two.png (line 15 of the file): there is no file with that name'),
    # Windows finds figure-one.png under this name, and the pipeline's Linux does not: the name is compared as text
    'a name with capitals': ('![x](Figure-One.png)\n', [], 'image Figure-One.png (line 14 of the file): the address of an image is the name'),
    'a name in a folder': ('![x](img/figure-one.png)\n', [], 'image img/figure-one.png (line 14 of the file): the address of an image is the name'),
    'a name that climbs out of the folder': ('![x](../figure-one.png)\n', [], 'image ../figure-one.png (line 14 of the file): the address of an image'),
    'an address of the site': ('![x](/en/articles/an-article/figure-one.png)\n', [], '(line 14 of the file): the address of an image is the name'),
    'an image written in the address': ('![x](data:image/png;base64,iVBORw0KGgo=)\n', [], '(line 14 of the file): the address of an image is the name'),
    'an svg': ('![x](figure.svg)\n', [], 'image figure.svg (line 14 of the file): the address of an image is the name'),
    'a gif': ('![x](figure.gif)\n', [], 'image figure.gif (line 14 of the file): the address of an image is the name'),
    'a name with a space': ('![x](<figure one.png>)\n', [], '(line 14 of the file): the address of an image is the name'),
    'a name that goes on after its ending': ('![x](figure-one.png.svg)\n', [], 'image figure-one.png.svg (line 14 of the file): the address of an image is the name'),
    'a name with an underscore': ('![x](figure_one.png)\n', [], 'image figure_one.png (line 14 of the file): the address of an image is the name'),
    'a name that starts with a hyphen': ('![x](-figure.png)\n', [], 'image -figure.png (line 14 of the file): the address of an image is the name'),
    'a name with two endings': ('![x](figure.svg.png)\n', [], 'image figure.svg.png (line 14 of the file): the address of an image is the name'),
    'a file in the folder whose name goes on after its ending': ('Text.\n', ['figure-one.png.svg'], 'src/articles/figure-one.png.svg: src/articles/ holds only the articles'),
    'a file in the folder with an underscore in its name': ('Text.\n', ['figure_one.png'], 'src/articles/figure_one.png: src/articles/ holds only the articles'),
    'a link in the alternative text': ('![a [chart](https://example.org/) here](figure-one.png)\n', [], '(line 14 of the file): its alternative text'),
    'bold in the alternative text': ('![a **chart** here](figure-one.png)\n', [], '(line 14 of the file): its alternative text (a **chart** here) has markup'),
    'a hard break in the alternative text': ('![a chart\\\nhere](figure-one.png)\n', [], '(lines 14 to 15 of the file): its alternative text'),
    'an image in the alternative text': ('![a ![chart](figure-one.png) here](figure-one.png)\n', [], '(line 14 of the file): its alternative text'),
    'a title': ('![x](figure-one.png "A title")\n', [], 'image figure-one.png (line 14 of the file): an image with a title, the text in quotes after its address (A title)'),
    'emphasis in the alternative text': ('![a *chart*](figure-one.png)\n', [], 'image figure-one.png (line 14 of the file): its alternative text (a *chart*) has markup'),
    'code in the alternative text': ('![a `chart`](figure-one.png)\n', [], '(line 14 of the file): its alternative text (a `chart`) has markup'),
    'a footnote in the alternative text': ('![a chart^[note]](figure-one.png)\n', [], '(line 14 of the file): its alternative text'),
    'a marked passage in the alternative text': ('![a [telos]{lang=grc-Latn}](figure-one.png)\n', [], '(line 14 of the file): its alternative text'),
    'an undefined footnote in the alternative text': ('![a chart[^1]](figure-one.png)\n', [], 'in its alternative text, a footnote that is cited and not defined'),
    'a tag in the alternative text': ('![a chart of #devops](figure-one.png)\n', [], '(line 14 of the file): in its alternative text, a tag: #devops'),
    'a highlight in the alternative text': ('![a ==big== chart](figure-one.png)\n', [], 'in its alternative text, a highlight: ==big=='),
    'a strikethrough in the alternative text': ('![a ~~big~~ chart](figure-one.png)\n', [], '(line 14 of the file): in its alternative text, a strikethrough: ~~'),
    'a formula in the alternative text': ('![a $x$ chart](figure-one.png)\n', [], '(line 14 of the file): in its alternative text, a formula: $x$'),
    'an HTML tag in the alternative text': ('![a <b>big</b> chart](figure-one.png)\n', [], '(line 14 of the file): in its alternative text, an HTML tag: <b>'),
    'a reference link in the alternative text': ('![a [big][b] chart](figure-one.png)\n', [], '(line 14 of the file): in its alternative text, a reference link: [big][b]'),
    'a table in the alternative text': ('![a | b\n---|---](figure-one.png)\n', [], 'in its alternative text, a table: a | b ---|---'),
    'a definition in the alternative text': ('![a\n[b]: c\nd](figure-one.png)\n', [], 'in its alternative text, the definition of a reference link: [b]: c'),
    'a size as Obsidian writes it': ('![A figure|300](figure-one.png)\n', [],
                                     'image figure-one.png (line 14 of the file): its alternative text ends with a size, as Obsidian writes one (|300)'),
    'a width and a height as Obsidian writes them': ('![A figure|100x145](figure-one.png)\n', [], 'its alternative text ends with a size, as Obsidian writes one (|100x145)'),
    'a size after a space': ('One.\n![A figure | 300](figure-one.png)\n', [], '(line 15 of the file): its alternative text ends with a size, as Obsidian writes one (| 300)'),
    'a link between notes in the alternative text': ('![see [[an-article]]](figure-one.png)\n', [], '(line 14 of the file): its alternative text'),
    'an image in a footnote that is not there': ('Text.[^1]\n\n[^1]: See ![x](figure-two.png).\n', [], 'image figure-two.png (line 16 of the file): there is no file'),
    'an image that no article shows': ('![x](figure-one.png)\n', ['figure-one.png', 'figure-two.png'], 'src/articles/figure-two.png: an image that no article shows'),
    'an image shown only inside code': ('In code, `![x](figure-one.png)`\n', [], 'src/articles/figure-one.png: an image that no article shows'),
    'an svg in the folder': ('Text.\n', ['figure.svg'], 'src/articles/figure.svg: src/articles/ holds only the articles'),
    'an image with capitals in the folder': ('Text.\n', ['Figure.png'], 'src/articles/Figure.png: src/articles/ holds only the articles'),
    'an image with a capital extension in the folder': ('Text.\n', ['figure.PNG'], 'src/articles/figure.PNG: src/articles/ holds only the articles'),
}


@pytest.mark.parametrize('case', list(IMAGES_REFUSED))
def test_build_refuses_a_bad_image(tmp_path, case):
    body, names, message = IMAGES_REFUSED[case]
    with pytest.raises(articles.ArticleError) as error:
        with_image(tmp_path, body, *names)
    assert message in str(error.value) and (message.startswith('src/articles/') or 'src/articles/an-article.md: ' in str(error.value)), \
        'message without the file or %r: %s' % (message, error.value)


@pytest.mark.parametrize('name, body', [('drafts.md', 'Text.\n'), ('figure-one.png', '![A figure](figure-one.png)\n'), ('figure-one.png', 'Text.\n')])
def test_build_refuses_a_folder_among_the_articles(tmp_path, name, body):
    """A folder is neither a note nor an image, whatever its name: one named as an image is, and shown by the article, would
    pass every check of the image and stop the build only when it came to be copied, with the site half written."""
    (tmp_path / name).mkdir()
    with pytest.raises(articles.ArticleError) as error:
        load_one(tmp_path, GOOD_HEADER + body)
    assert 'src/articles/%s: src/articles/ holds only the articles' % name in str(error.value) and 'no folder' in str(error.value), error.value


@pytest.mark.parametrize('real', [True, False], ids=['made by the system', 'as the build is told'])
@pytest.mark.parametrize('name, body', [('a-private-note.md', 'Text.\n'), ('figure-one.png', '![A figure](figure-one.png)\n')], ids=['a note', 'an image'])
def test_build_refuses_a_symbolic_link_among_the_articles(tmp_path, monkeypatch, real, name, body):
    """The build would follow a link and publish the file it points to, which is not in the folder: a note kept elsewhere,
    with a good header, or an image. The same file, itself in the folder, is accepted. The link is made by the system, which
    on Windows takes a privilege few accounts have (the case is skipped without it, and runs in the pipeline); or the file
    stays where it is and the build is told it is a link, with the answer os.path.islink would give, which runs everywhere."""
    folder, elsewhere = tmp_path / 'articles', tmp_path / 'elsewhere'
    folder.mkdir()
    elsewhere.mkdir()
    target, linked = elsewhere / name, folder / name
    target.write_bytes(PNG if name.endswith('.png') else (header(slug='a-private-note') + 'Private.\n').encode())
    (folder / 'an-article.md').write_text(GOOD_HEADER + body, encoding='utf-8')
    shutil.copyfile(target, linked)
    found = articles.load(str(folder), TODAY, CATEGORIES, SITE, BACK)
    assert {a.slug for a in found} | set(found[0].images) == {'an-article', name.replace('.md', '')}, 'the file itself, in the folder, is accepted'
    if real:
        linked.unlink()
        try:
            os.symlink(target, linked)
        except (OSError, NotImplementedError) as error:
            pytest.skip('this account may not make a symbolic link here (%s); the case runs in the pipeline' % (getattr(error, 'strerror', None) or error))
    else:
        asked = os.path.islink
        monkeypatch.setattr(os.path, 'islink', lambda path: os.path.normpath(path) == str(linked) or asked(path))
    with pytest.raises(articles.ArticleError) as error:
        articles.load(str(folder), TODAY, CATEGORIES, SITE, BACK)
    assert str(error.value).startswith('src/articles/%s: a symbolic link; the build would follow it' % name), error.value


def test_build_reports_an_image_it_cannot_copy_as_a_problem_of_the_article(tmp_path, monkeypatch):
    """The images are copied after the pages are written. If the site already has a file at the address of one (a file of
    static/), the build stops with its message, as for every other problem of an article, and not with a traceback."""
    source = tmp_path / 'articles'
    source.mkdir()
    with_image(source, '![A figure](figure-one.png)\n')
    kept = articles.copy_images

    def copy_onto_a_file_of_the_site(found, folder, out):
        with open(os.path.join(out, 'en', 'articles', 'an-article', 'figure-one.png'), 'wb') as f:  # beside the page, already written
            f.write(PNG)
        kept(found, folder, out)
    monkeypatch.setattr(build, 'OUT', build.OUT)  # main() sets it: as it was, after the test
    monkeypatch.setattr(articles, 'copy_images', copy_onto_a_file_of_the_site)
    with pytest.raises(SystemExit) as stopped:
        build.main(['--no-cv', '--articles', str(source), '--out', str(tmp_path / 'site')])
    assert str(stopped.value) == ('Article with a problem: src/articles/figure-one.png: the site already has a file at '
                                  '/en/articles/an-article/figure-one.png'), stopped.value


def test_build_writes_each_form_of_the_body_where_it_belongs(tmp_path, monkeypatch):
    """Through the whole build, with an article that has an epigraph, a footnote and an image: the page has the epigraph
    once, set apart, the links of the page, the image copied to the article's address, and the way back named by the
    English text of the site; the feed has the quotation first, as a quotation, and whole addresses."""
    source, site = tmp_path / 'articles', tmp_path / 'site'
    source.mkdir()
    with_image(source, '> A quotation that opens.\n>\n> \u2014 Its author\n\nThe text.[^1]\n\n![A figure](figure-one.png)\n\n[^1]: The note.\n')
    monkeypatch.setattr(build, 'OUT', build.OUT)  # main() sets it: as it was, after the test
    build.main(['--no-cv', '--articles', str(source), '--out', str(site)])
    page = (site / 'en' / 'articles' / 'an-article' / 'index.html').read_text(encoding='utf-8')
    assert page.count('A quotation that opens.') == 1 and page.count('<figure class="epigraph">') == 1, 'the page shows the epigraph once, set apart'
    assert '<a href="#fn1" id="fnref1">[1]</a>' in page and '<img src="/en/articles/an-article/figure-one.png" alt="A figure" width="40" height="30">' in page, page
    assert '<a href="#fnref1" class="footnote-backref" aria-label="Back to reference 1">' in page, 'the way back is named by articles.note_back, in English'
    assert (site / 'en' / 'articles' / 'an-article' / 'figure-one.png').read_bytes() == PNG, 'the image is copied to the address the page gives it'
    entry = html_text((site / 'feed.xml').read_text(encoding='utf-8'))
    assert '<blockquote>\n<p>A quotation that opens.</p>\n<p>\u2014 Its author</p>\n</blockquote>\n<p>The text.' in entry and 'epigraph' not in entry, entry
    there = 'https://arthurceicorrea.dev/en/articles/an-article/'
    assert '<a href="%s#fn1" id="fnref1">' % there in entry and '<img src="%sfigure-one.png" alt="A figure" width="40" height="30">' % there in entry, entry


WRITTEN = 'Fish & chips: a < b, and a "quoted" word'  # the characters XML keeps for itself


def test_feed_carries_a_title_and_a_summary_with_markup_characters_as_written(tmp_path):
    """A title, a summary and a licence with &, < and a quotation mark: the feed is still XML, and whoever reads it gets
    them as they were written, in the entry and in the feed's own title."""
    text = header('title: A title', "title: '%s'" % WRITTEN).replace('en: Summary.', "en: 'Summary: %s'" % WRITTEN)
    found = load_one(tmp_path, text + 'Text.\n')
    assert (found[0].title, found[0].summary['en']) == (WRITTEN, 'Summary: ' + WRITTEN), 'the header was not read as written'
    xml = articles.feed(found, SITE, 'Feed: ' + WRITTEN, WRITTEN + ' ({licence})')
    try:
        root = ET.fromstring(xml)  # noqa: S314 -- the build's own output
    except ET.ParseError as error:
        pytest.fail('the feed is not well-formed XML: %s\n%s' % (error, xml))
    atom = {'a': 'http://www.w3.org/2005/Atom'}
    got = (root.find('a:title', atom).text, root.find('a:entry/a:title', atom).text, root.find('a:entry/a:summary', atom).text,
           root.find('a:entry/a:rights', atom).text)
    assert got == ('Feed: ' + WRITTEN, WRITTEN, 'Summary: ' + WRITTEN, '%s (CC BY 4.0, %s)' % (WRITTEN, helpers.LICENCE_URL)), 'the feed does not carry the texts as written: %s' % (got,)


# ---------- articles: code ----------

CODE = '\n\ndef f(x):\n    \'\'\'A <b> & "c".\'\'\'\n\treturn x < 1 and x > 0  # 100%\n\n'


def painted(html):
    """The text and the tags of the first block of code in a piece of HTML."""
    inside = re.search(r'<pre tabindex="0"><code[^>]*>(.*?)</code></pre>', str(html), flags=re.S).group(1)
    return html_text(re.sub(r'<[^>]+>', '', inside)), sorted(set(re.findall(r'<[^>]+>', inside)))


def html_text(text):
    import html
    return html.unescape(text)


def test_code_is_highlighted_with_classes_and_nothing_else(tmp_path):
    """The security policy forbids style= (ADR 2): Pygments writes classes, and the stylesheet colours them."""
    found = load_one(tmp_path, GOOD_HEADER + 'Text.\n\n```python\n' + CODE + '```\n')[0]
    text, tags = painted(found.text)
    assert '<pre tabindex="0"><code class="language-python">' in str(found.text) and text == CODE, 'the code changed: %r; written: %r' % (text, CODE)
    assert '</span>' in tags and len(tags) > 3 and all(re.fullmatch(r'<span class="[A-Za-z0-9 -]+">|</span>', tag) for tag in tags), \
        'the code should be in <span class="..."> and nothing else: %s' % tags
    assert 'style=' not in str(found.html) and str(found.html) == str(found.text), 'the feed carries the same code, with no style='


def test_stylesheet_colours_the_classes_pygments_writes():
    """A class the stylesheet names and Pygments does not write would colour nothing; and a comment, a keyword or a
    string of a kind the stylesheet forgot would look like the text around it."""
    from pygments.token import STANDARD_TYPES, Comment, Keyword, String
    with open(os.path.join(helpers.REPO, 'src', 'css', 'components.css'), encoding='utf-8') as f:
        rules = re.findall(r'\.post\s+\.prose\s+pre\s+((?::is\(|\.)[^{]*)\{', f.read())
    coloured = set(re.findall(r'\.(\w+)', ' '.join(rules)))
    unknown = coloured - set(STANDARD_TYPES.values())
    families = {name for token, name in STANDARD_TYPES.items() if token in Comment or token in Keyword or token in String}
    assert coloured and not unknown and not families - coloured, \
        'src/css/components.css: classes Pygments does not have: %s; classes of a comment, a keyword or a string without a rule: %s' % (
            sorted(unknown), sorted(families - coloured))


@pytest.mark.parametrize('language', ['python', 'js', 'html', 'css', 'bash', 'powershell', 'yaml', 'toml', 'json', 'c++', 'text', 'console', 'diff', 'Python'])
def test_highlighted_code_is_the_code_as_written(tmp_path, language):
    code = '\n<a href="x">&amp; %% == ^id #tag [[note]]</a>\n  two  spaces, a tab\tand \'quotes\' "double"\n\n'
    text, tags = painted(load_one(tmp_path, GOOD_HEADER + '```' + language + '\n' + code + '```\n')[0].text)
    assert text == code, '%s: the code changed: %r; written: %r' % (language, text, code)
    assert ('</span>' in tags) == (language != 'text'), '%s: only plain text comes out without a span: %s' % (language, tags)


def test_code_may_be_empty_and_name_its_language_with_a_backslash(tmp_path):
    """An empty block stays empty (Pygments would add a line break to it), and the language is read as the parser reads
    it when it writes the block: c\\+\\+ is c++."""
    found = load_one(tmp_path, GOOD_HEADER + '```python\n```\n\n```c\\+\\+\nint x;\n```\n')[0]
    assert str(found.text).startswith('<pre tabindex="0"><code class="language-python"></code></pre>\n<pre tabindex="0"><code class="language-c++"><span'), found.text


def test_addresses_the_build_writes_are_escaped(tmp_path):
    """The site's address is the build's own, and has nothing to escape; if it had, each address written from it would
    still be an attribute and no more."""
    (tmp_path / 'figure-one.png').write_bytes(PNG)
    (tmp_path / 'an-article.md').write_text(GOOD_HEADER + 'A note.[^1] ![A figure](figure-one.png) [[an-article|here]]{lang=la}\n\n[^1]: The note.\n', encoding='utf-8')
    found = articles.load(str(tmp_path), TODAY, CATEGORIES, 'https://example.org/?a=1&b="2"/', BACK)[0]
    there = 'https://example.org/?a=1&amp;b=&quot;2&quot;/en/articles/an-article/'
    for written in ('<a href="%s#fn1" id="fnref1">' % there, '<img src="%sfigure-one.png" alt="A figure" width="40" height="30">' % there, '<a href="%s" lang="la">here</a>' % there,
                    '<a href="%s#fnref1" class="footnote-backref"' % there):
        assert written in str(found.html), 'the feed form should have %s: %s' % (written, found.html)


def test_code_without_a_language_is_written_as_before(tmp_path):
    """A block with no language, an indented one and code inside a sentence: no span, as before highlighting."""
    found = load_one(tmp_path, GOOD_HEADER + 'A `<b> & x` here.\n\n```\nif a < b:\n```\n\n    indented & kept\n')[0]
    assert str(found.text) == ('<p>A <code>&lt;b&gt; &amp; x</code> here.</p>\n<pre tabindex="0"><code>if a &lt; b:\n</code></pre>\n'
                               '<pre tabindex="0"><code>indented &amp; kept\n</code></pre>\n'), found.text


# ---------- articles: footnotes ----------

NOTES = 'One.[^b] Two.^[An inline one.] Three.[^b]\n\n[^b]: The *note*.\n\n    Its second paragraph.\n'


def test_footnotes_are_numbered_and_linked_both_ways(tmp_path):
    """On the page: each reference leads to its note, and each note back to every place that cites it, by name."""
    page = str(load_one(tmp_path, GOOD_HEADER + NOTES)[0].text)
    assert ('<p>One.<sup class="footnote-ref"><a href="#fn1" id="fnref1">[1]</a></sup> Two.<sup class="footnote-ref"><a href="#fn2" id="fnref2">[2]</a></sup>'
            ' Three.<sup class="footnote-ref"><a href="#fn1" id="fnref1:1">[1:1]</a></sup></p>\n') in page, 'the references: %s' % page
    assert ('<li id="fn1" class="footnote-item"><p>The <em>note</em>.</p>\n<p>Its second paragraph. '
            '<a href="#fnref1" class="footnote-backref" aria-label="Back to reference 1">\u2191</a> '
            '<a href="#fnref1:1" class="footnote-backref" aria-label="Back to reference 1:1">\u2191</a></p>\n</li>\n'
            '<li id="fn2" class="footnote-item"><p>An inline one. <a href="#fnref2" class="footnote-backref" aria-label="Back to reference 2">\u2191</a></p>\n</li>\n') in page, \
        'the notes: %s' % page


def test_footnote_way_back_has_its_name_escaped(tmp_path):
    """The name comes from the language files: whatever characters it has, it stays inside its attribute."""
    (tmp_path / 'an-article.md').write_text(GOOD_HEADER + 'One.[^1]\n\n[^1]: The note.\n', encoding='utf-8')
    found = articles.load(str(tmp_path), TODAY, CATEGORIES, SITE, 'Back "to" <the> reference & {n}')[0]
    assert ' aria-label="Back &quot;to&quot; &lt;the&gt; reference &amp; 1">' in str(found.text), found.text


def addresses(html):
    """Every href and src of a piece of HTML, read with the HTML parser: code that shows an attribute is text, not one."""
    parser = helpers.Parser()
    parser.feed(str(html))
    return [url for tag, attrs, line in parser.tags for key, url in attrs.items() if key in ('href', 'src')]


def test_footnote_links_carry_the_article_address_in_the_feed(tmp_path):
    """In the feed, #fn1 alone leads to the feed's own address, or nowhere: the article's address goes in front."""
    found = load_one(tmp_path, GOOD_HEADER + NOTES)[0]
    there = 'https://arthurceicorrea.dev/en/articles/an-article/#'
    assert addresses(found.html) == [there + 'fn1', there + 'fn2', there + 'fn1', there + 'fnref1', there + 'fnref1:1', there + 'fnref2'], \
        'the addresses of the body in the feed: %s' % addresses(found.html)
    assert addresses(found.text) == ['#fn1', '#fn2', '#fn1', '#fnref1', '#fnref1:1', '#fnref2'], 'the addresses of the body on the page: %s' % addresses(found.text)


def test_footnote_cited_in_the_epigraph_has_its_note_after_the_text(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + '> A quotation.[^1]\n\nText.\n\n[^1]: Its source.\n')[0]
    assert 'href="#fn1"' in str(found.epigraph) and '<li id="fn1"' in str(found.text) and str(found.text).startswith('<p>Text.</p>\n<hr class="footnotes-sep">'), \
        'the epigraph: %s; the rest: %s' % (found.epigraph, found.text)


def test_footnote_cited_in_the_source_of_the_epigraph_is_numbered_like_the_others(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + '> A quotation.\n>\n> \u2014 Its author[^1]\n\nText.\n\n[^1]: The edition.\n')[0]
    assert '<figcaption>\u2014 Its author<sup class="footnote-ref"><a href="#fn1" id="fnref1">[1]</a></sup></figcaption>' in str(found.epigraph), found.epigraph
    assert '<blockquote>\n<p>A quotation.</p>\n<p>\u2014 Its author<sup class="footnote-ref"><a href="https://arthurceicorrea.dev/en/articles/an-article/#fn1"' \
        in str(found.html), found.html


def test_footnote_may_open_with_a_list(tmp_path):
    """A note whose text is not a paragraph has text all the same: it is not the note with no text that the build refuses."""
    found = load_one(tmp_path, GOOD_HEADER + 'T.[^a]\n\n[^a]:\n    - one\n    - two\n')[0]
    assert '<li id="fn1" class="footnote-item"><ul>\n<li>one</li>\n<li>two</li>\n</ul>' in str(found.text), found.text


def test_footnotes_of_one_article_are_not_those_of_another(tmp_path):
    """The parser records the footnotes of the body it reads: each article is read with a record of its own, so each
    numbers its notes from 1 and publishes only its own."""
    (tmp_path / 'other.md').write_text(header(slug='other') + 'Two.[^1] And.^[The inline note of the second.]\n\n[^1]: The note of the second.\n', encoding='utf-8')
    found = {a.slug: str(a.text) for a in load_one(tmp_path, GOOD_HEADER + 'One.[^1] And.^[The inline note of the first.]\n\n[^1]: The note of the first.\n')}
    for slug, which in (('an-article', 'first'), ('other', 'second')):
        assert '<li id="fn1" class="footnote-item"><p>The note of the %s. ' % which in found[slug], found[slug]
        assert '<li id="fn2" class="footnote-item"><p>The inline note of the %s. ' % which in found[slug], found[slug]
        assert found[slug].count('<li id=') == 2 and ('first' if which == 'second' else 'second') not in found[slug], found[slug]


def test_footnote_marks_in_code_or_after_a_backslash_are_text(tmp_path):
    found = load_one(tmp_path, GOOD_HEADER + 'Write `[^1]` and `^[x]`, or \\[^1], \\^[x] and ]\\(, as text; 2^[10] is one.\n\n    [^1]: in a code block\n')[0]
    assert '<code>[^1]</code> and <code>^[x]</code>, or [^1], ^[x] and ](, as text' in str(found.text) and '<hr' in str(found.text), found.text


# ---------- articles: what the build writes keeps the rules the tests apply to a built page ----------

def test_page_rules_accept_a_body_with_every_component(tmp_path):
    """tests/test_static.py and tests/test_forged.py check the body of a built page with the rules in tests/helpers.py,
    and no real article has a footnote, code or an image yet. Here those rules read what the build writes for each of
    them: they accept the page's form, and the feed's rule accepts the feed's form and refuses the page's."""
    (tmp_path / 'figure-one.png').write_bytes(PNG)
    (tmp_path / 'Other.md').write_text(header(slug='other') + 'Text.\n', encoding='utf-8')
    body = ('> A quotation.[^1]\n>\n> — Its source\n\nA [link](https://example.org/), [Deo gratias]{lang=la}, [[Other|telos]]{lang=grc-Latn}, '
            'a note[^1] and another.^[Written where it is cited.]\n\n![A figure](figure-one.png)\n\n```python\ndef f():\n    return "x"\n```\n\n'
            '```yaml\nkey: value\n```\n\n    plain\n\n## Two\n\n### Three\n\n#### Four\n\n##### Five\n\n###### Six\n\n'
            'A line\\\nand another, with [a link that has a title](https://example.org/ "A title").\n\n3. Three\n4. Four\n\n'
            '[^1]: The note, with `code` and [[Other]].\n')
    found = {a.slug: a for a in load_one(tmp_path, GOOD_HEADER + body)}['an-article']
    tags = helpers.body_tags('<div class="body prose">%s%s</div>' % (found.epigraph, found.text))
    problems = helpers.body_link_problems(tags) + helpers.body_resource_problems(tags, '/en/articles/an-article/') + helpers.body_markup_problems(tags)
    assert not problems, 'the page rules refuse what the build writes:\n  %s' % '\n  '.join(problems)
    assert {'img', 'sup', 'li', 'span', 'pre', 'figure', 'h2', 'h3', 'h4', 'h5', 'h6', 'br', 'ol'} <= {tag for tag, a, line, inside in tags} \
        and any('title' in a for tag, a, line, inside in tags) and any('start' in a for tag, a, line, inside in tags), 'the body should have every component'
    in_the_feed = helpers.feed_body_problems(str(found.html), SITE, 'en/articles/an-article/')
    assert in_the_feed == [], 'the feed rule refuses the feed form: %s' % in_the_feed
    on_the_page = helpers.feed_body_problems(str(found.epigraph) + str(found.text), SITE, 'en/articles/an-article/')
    assert len(on_the_page) == 7, 'the feed rule should refuse the page form, for the image and the six links of the footnotes: %s' % on_the_page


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
    later = load_one(tmp_path, header(slug='later') + 'Text.\n\n> A quotation.\n', 'later.md')
    later = [a for a in later if a.slug == 'later'][0]
    assert '<figcaption>' not in str(lone.epigraph) and '<p>Only a quotation.</p>' in str(lone.epigraph)
    assert later.epigraph is None and '<blockquote>' in str(later.text), 'only the quotation that opens the text is an epigraph'


# words per minute, written here again, and not read from ci/body.py
WORDS_PER_MINUTE = 230


@pytest.mark.parametrize('count, minutes', [(1, 1), (230, 1), (231, 2), (460, 2), (461, 3), (1766, 8)])
def test_reading_time_is_words_divided_by_230_rounded_up(tmp_path, count, minutes):
    found = load_one(tmp_path, GOOD_HEADER + ' '.join(['word'] * count) + '\n')[0]
    assert (found.words, found.minutes) == (count, minutes), '%d words: %s min; expected %d' % (count, found.minutes, minutes)


def test_reading_time_counts_words_not_markup(tmp_path):
    """Hyphens and apostrophes stay inside the word; dashes, addresses and markup do not count."""
    found = load_one(tmp_path, GOOD_HEADER + "It’s an [Aristotelian-Thomistic](https://example.org/a-b-c/) view — **really**.\n")[0]
    assert found.words == 5, 'expected 5 words (It’s, an, Aristotelian-Thomistic, view, really): %d' % found.words


def test_reading_time_counts_a_block_of_code_the_same_with_a_language_and_without(tmp_path):
    """Highlighting puts tags inside words (a-b, don't): in a block of code they are taken out, not counted as spaces."""
    code = "a-b don't x.y\n"
    counts = [load_one(tmp_path, GOOD_HEADER + 'Two words.\n\n```%s\n%s```\n' % (language, code))[0].words for language in ('', 'python', 'text')]
    assert counts == [6, 6, 6], 'expected 6 words (Two, words, a-b, don\'t, x, y) in each: %s' % counts


def test_reading_time_counts_a_footnote_and_the_number_that_cites_it(tmp_path):
    """The text of a note is read, and so is the number in the text; the arrow back and its name are not."""
    found = load_one(tmp_path, GOOD_HEADER + 'One.[^1]\n\n[^1]: Two words.\n')[0]
    assert found.words == 4, 'expected 4 words (One, 1, Two, words): %d' % found.words


# ---------- articles: the LinkedIn line ----------

def test_article_published_on_linkedin_says_so(tmp_path):
    """No article today has the linkedin field; the page of one that has it says where and when it came out."""
    url = 'https://www.linkedin.com/pulse/an-article/'
    posts = load_one(tmp_path, also('linkedin: %s' % url) + 'Text.\n')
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
    # several separators in a row: a landline for the area code, since a mobile is also found without it
    '(11) 3123 - 4567', '(11) - 3123  4567', '11 91234 - 5678', '11 3123 - 4567', '11 - 3123-4567', '11  3123  4567', '11. 3123. 4567',
    '91234 - 5678', '9 - 1234-5678', '9  1234  5678',
    '11\n3123-4567', '11 3123\n4567', '91234\n5678',  # a line break by itself
    # halves that read as years: with one separator each, with only one of them a year, or with a 9 or the country before them
    '11 2023-2027', '(11) 2023-2027', '9 2023-2027', '11 2023 - 4567', '11 3123 - 2027', '92023 - 2027', '+55 11 2023 - 2027',
    # the area code with its zero, in parentheses or not
    '(011) 3123-4567', '(011) 91234-5678', '(011)3123-4567', '011 3123-4567', '011 91234-5678', '+55 (011) 3123-4567',
    # an en dash or a non-breaking hyphen between the halves, or between the area code and the number
    '(11) 3123\u20134567', '11 3123\u20134567', '91234\u20135678', '11 3123 \u2013 4567', '(011) 3123\u20134567', '+55 11 91234\u20135678',
    '(11) 3123\u20114567', '11 91234\u20115678', '91234\u20115678', '11\u20133123\u20134567',
    # an en dash with only one half a year or a 9 glued to the first, or a non-breaking hyphen between two years
    '11 2023\u20134567', '11 3123\u20132027', '92019\u20132023', '11 92019\u20132023', '11 2023\u20112027',
]
# What the site does write and the detector must leave alone: dates, times, versions, references, commits.
NOT_PHONES = [
    '2026-08-24', '2026-11-25T00:00:00-03:00', '<time datetime="2026-08-24">24 agosto 2026</time>', 'February 2023 to December 2027',
    '2023-2027', 'UTC−3', 'Page 1 of 2', 'Jas 1:17', 'Prov 19:14', 'SCG III, 123', 'markdown-it-py 4.3.0', '1766 words, 8 min read',
    '38894b2', 'b871fe8a5d9c0e1f2a3b4c5d6e7f8091a2b3c4d5', 'tag:arthurceicorrea.dev,2026-11-25:articles', '2nd place, 2025', 'C++ and C#',
    # dates and ranges of years, with several separators in a row
    '2026-08-24 - 2027-12-31', '24.08.2026 - 2027', '09.2023 - 2027', '9.2023 - 2027', '2019 - 2023 - 2027', '2023 - 2027',
    '12. 2023 - 2024', '12. 2023-2024', '9. 2023 - 2024', '(12) 2023 - 2024', '12 - 1999 - 2001',
    'Python 3.12 - 3.14.7', '10.0.22631.4460', '143.0.7499.40 - 143.0.7499.41',  # versions
    '10  2023  2024', '10  150  2000', '1500  2000  2500',  # side by side in a list
    '10\n\n1500\n\n2000', '10 \n   1500 \n   2000', '10\n- 1500\n- 2000', '98765\n\n4321', '9\n  1234\n  5678',  # on lines of their own
    # ranges written with an en dash: of pages, and of years, even after a number that could be an area code
    'pp. 1234\u20135678', 'pp. 123\u20134567', 'qq. 13\u201314', '2019\u20132023', '2019 \u2013 2023', '1999\u20132001', '2019\u20132023\u20132027',
    '12 2019\u20132023', '(12) 2019\u20132023', '(011) 2019\u20132023', '011 2019 \u2013 2023', '9 2019\u20132023',
    '09.2023\u20132027', '24.08.2026 \u2013 2027', '12. 2023 \u2013 2024', '2026-08-24 \u2013 2027-12-31',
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
    try:
        on_main = subprocess.run(['git', 'show', 'origin/main:tests/published.txt'], cwd=helpers.REPO,  # noqa: S607 -- git, with fixed arguments
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        pytest.fail('could not read tests/published.txt on origin/main (run git fetch origin main): %s' % getattr(error, 'stderr', error))
    before = [line.strip() for line in on_main.splitlines() if line.strip() and not line.startswith('#')]
    gone = [address for address in before if address not in helpers.published()]
    assert not gone, 'tests/published.txt lost addresses that are published on main: %s; a published address never disappears' % gone


# ---------- every test file runs ----------

@pytest.mark.parametrize('name', ['Makefile', 'make.ps1', '.github/workflows/site.yml'])
def test_every_test_file_is_in_the_test_command(name):
    """A test file that no command names is never run, and says nothing: the test command of the Makefile, of make.ps1
    and of the workflow each name every tests/test_*.py, and only files that exist."""
    files = sorted('tests/' + f for f in os.listdir(os.path.join(helpers.REPO, 'tests')) if re.fullmatch(r'test_\w+\.py', f))
    with open(os.path.join(helpers.REPO, name), encoding='utf-8') as f:
        commands = [line for line in f if '-m pytest' in line]
    named = sorted(test for line in commands for test in re.findall(r'tests/test_\w+\.py', line))
    assert named == files, '%s: its test command runs %s; the test files in tests/ are %s' % (name, named, files)


@pytest.mark.parametrize('name', ['Makefile', 'make.ps1', '.github/workflows/site.yml'])
def test_w3c_validator_also_reads_the_forged_site(name):
    """_site/ has no figure, footnote or block of code, nor, with three pins or fewer, the control of the projects
    (roadmap, stage D, item 7): the Makefile, make.ps1 and the workflow each build the forged site into _forged/, with
    tests/forged_site.py, and every run of the validator, after it, reads that folder too."""
    with open(os.path.join(helpers.REPO, name), encoding='utf-8') as f:
        lines = f.read().splitlines()
    built = [i for i, line in enumerate(lines) if re.search(r'\btests/forged_site\.py _forged\s*$', line)]
    validated = [i for i, line in enumerate(lines) if re.search(r'-jar .*vnu', line, flags=re.I)]
    without = [lines[i].strip() for i in validated if not re.search(r'\s_forged\s*$', lines[i])]
    assert built and validated and not without and min(built) < min(validated), \
        '%s: the forged site built into _forged at lines %s, the W3C validator run at lines %s, and without _forged: %s' % (
            name, [i + 1 for i in built], [i + 1 for i in validated], without)


# ---------- the contexts each workflow uses where GitHub reads it before a job starts ----------

# Where a workflow may use which context, as GitHub's documentation lists it ("Contexts", context availability). GitHub
# reads these places before any job starts and refuses the whole file for one context it does not allow there, as it did
# with runner.temp in the env of the weekly run's job (#92): no job runs, and Validate, which never runs the workflows it
# checks, does not see it. The steps, where every context is allowed but a few, are left out.
CONTEXTS = {
    'env': {'github', 'secrets', 'inputs', 'vars'},
    'concurrency': {'github', 'inputs', 'vars'},
    'jobs.<job>.if': {'github', 'needs', 'vars', 'inputs'},
    'jobs.<job>.env': {'github', 'needs', 'strategy', 'matrix', 'vars', 'secrets', 'inputs'},
    'jobs.<job>.concurrency': {'github', 'needs', 'strategy', 'matrix', 'inputs', 'vars'},
    'jobs.<job>.environment': {'github', 'needs', 'strategy', 'matrix', 'vars', 'inputs'},  # its name
    'jobs.<job>.environment.url': {'github', 'needs', 'strategy', 'matrix', 'job', 'runner', 'env', 'vars', 'steps', 'inputs'},
}
WORKFLOWS = sorted(name for name in os.listdir(os.path.join(helpers.REPO, '.github', 'workflows')) if name.endswith('.yml'))


def contexts_used(value):
    """The contexts the expressions of a value use: the names that start a property, such as github in
    github.ref, outside the texts in quotes and the calls of functions."""
    found = set()
    for expression in re.findall(r'\$\{\{(.*?)\}\}', json.dumps(value)):
        bare = re.sub(r"'(?:[^']|'')*'", "''", expression)
        found |= set(re.findall(r'(?<![\w.\'-])([A-Za-z_][\w-]*)\s*(?=[.\[])', bare))
    return found


@pytest.mark.parametrize('name', WORKFLOWS)
def test_workflow_uses_only_the_contexts_github_allows_where_it_reads_them_first(name):
    with open(os.path.join(helpers.REPO, '.github', 'workflows', name), encoding='utf-8') as f:
        workflow = yaml.safe_load(f)
    places = [('env', '', workflow.get('env')), ('concurrency', '', workflow.get('concurrency'))]
    for job, spec in workflow['jobs'].items():
        places += [('jobs.<job>.' + key, job, spec.get(key)) for key in ('if', 'env', 'concurrency')]
        environment = spec.get('environment')
        if isinstance(environment, dict):
            places += [('jobs.<job>.environment', job, environment.get('name')), ('jobs.<job>.environment.url', job, environment.get('url'))]
        else:
            places.append(('jobs.<job>.environment', job, environment))
    wrong = []
    for place, job, value in places:
        beyond = contexts_used(value) - CONTEXTS[place] if value is not None else set()
        if beyond:
            wrong.append('%s uses %s' % (place.replace('<job>', job), ', '.join(sorted(beyond))))
    assert not wrong, '%s: GitHub refuses the whole file, before any job starts: %s' % (name, '; '.join(wrong))


def test_contexts_are_found_in_the_expressions():
    """What the test above reads of an expression: the contexts, and not the texts in quotes or the functions."""
    assert contexts_used({'A': '${{ runner.temp }}/pins', 'B': "${{ format('x.{0}', github.ref) }}", 'C': 'runner.temp',
                          'D': "${{ github.event_name == 'pull_request' && needs.build.outputs.x }}", 'E': "${{ matrix['os'] }}"}) == \
        {'runner', 'github', 'needs', 'matrix'}


# ---------- every page is in the lists of addresses written by hand ----------

def opened_by_lighthouse():
    with open(os.path.join(helpers.REPO, 'ci', 'lighthouserc.json'), encoding='utf-8') as f:
        return {urlsplit(url).path.lstrip('/') for url in json.load(f)['ci']['collect']['url']}


def opened_by_the_monitoring():
    """The addresses in PAGES, in ci/monitor.py. The script checks the live site as soon as it is imported, so it is not: of its
    statements, only those that make the list are run, the dictionary and the with that adds tests/published.txt to it."""
    name = os.path.join(helpers.REPO, 'ci', 'monitor.py')
    with open(name, encoding='utf-8') as f:
        statements = ast.parse(f.read()).body
    making = [s for s in statements if isinstance(s, (ast.Assign, ast.With)) and any(isinstance(n, ast.Name) and n.id == 'PAGES' for n in ast.walk(s))]
    found = {'os': os, '__file__': name}  # nothing else: a statement that opened an address would have nothing to open it with
    exec(compile(ast.Module(making, type_ignores=[]), name, 'exec'), found)  # noqa: S102 -- two statements of the repository's own script
    return set(found['PAGES'])


def opened_by_axe():
    """The addresses in PAGES, in tests/test_a11y.py. The home page is there as ?lang=en: with another language, in ?lang= or in
    the visitor's browser, it leads away to that language's page."""
    return {'' if address == '?lang=en' else address for address in test_a11y.PAGES}


# Each list written by hand, and the pages it may leave out, with the reason. A new page goes in the lists, or here.
LISTS = {
    'ci/lighthouserc.json': (opened_by_lighthouse, {
        '404.html': 'it asks not to be indexed, which lowers its SEO score; tests/test_a11y.py opens it with axe',
    }),
    'ci/monitor.py': (opened_by_the_monitoring, {
        '404.html': 'it is checked in the answer to an address that does not exist, and not at its own',
    }),
    'tests/test_a11y.py': (opened_by_axe, dict.fromkeys(
        ['en/articles/index.html', 'es/articulos/index.html', 'it/articoli/index.html'],
        'the four lists of the articles have one template, and pt/artigos/ stands for them',
    )),
}


@pytest.mark.parametrize('name', list(LISTS))
def test_no_page_is_missing_from_a_list_of_addresses(name):
    """The lists are compared with PAGES, in tests/helpers.py. One article is enough for Lighthouse, since every article has the
    same template: a new one, which the importer adds to tests/published.txt and to no list, does not fail here."""
    opened, left_out = LISTS[name]
    listed = opened()
    expected = {page.removesuffix('index.html') for page in helpers.PAGES if page not in left_out}
    articles_expected = {page.removesuffix('index.html') for page in helpers.ARTICLE_PAGES}
    if name == 'ci/lighthouserc.json':
        assert listed & articles_expected, '%s: it opens no article; one of %s is enough' % (name, sorted(articles_expected))
        expected -= articles_expected
    missing = sorted('/' + address for address in expected - listed)
    assert not missing, '%s: pages of PAGES, in tests/helpers.py, that it does not open: %s; add them there, or to LISTS with the reason' % (name, missing)


# ---------- the monitoring of the repositories the skills link to (roadmap, stage D, item 6) ----------

MONITOR = os.path.join(helpers.REPO, 'ci', 'monitor.py')


def monitor_statements():
    with open(MONITOR, encoding='utf-8') as f:
        return ast.parse(f.read()).body


def monitor_functions(*names):
    """Functions of ci/monitor.py, which checks the live site as soon as it is imported: only their definitions are run."""
    defined = [s for s in monitor_statements() if isinstance(s, ast.FunctionDef) and s.name in names]
    found = {'os': os, 'tomllib': tomllib}
    exec(compile(ast.Module(defined, type_ignores=[]), MONITOR, 'exec'), found)  # noqa: S102 -- functions of the repository's own script
    return [found[name] for name in names]


def test_monitoring_checks_every_repository_the_skills_link_to(tmp_path):
    """Read from the forged language files, which link a project that is not pinned: each repository once, in the order of the page."""
    projects.content_folder(tmp_path / 'src' / 'content')
    (linked_repositories,) = monitor_functions('linked_repositories')
    groups = texts.load(str(tmp_path / 'src' / 'content'))['pt']['skills']['groups']
    expected = list(dict.fromkeys(address for g in groups for address in g.get('projects', [])))
    found = linked_repositories(str(tmp_path))
    assert SIX in expected and found == expected, 'ci/monitor.py checks %s; the skills link to %s' % (found, expected)


# what GitHub answers for a repository, and whether the monitoring passes it
ANSWERS = {
    'the page of the repository': ((200, ''), True),
    'a repository renamed or transferred': ((301, 'https://github.com/forged-owner/project-renamed'), False),
    'a redirect of another kind': ((302, 'https://github.com/login'), False),
    'a repository deleted or made private': ((404, ''), False),
    'GitHub busy, after the tries': ((429, ''), False),
    'GitHub failing': ((503, ''), False),
    'no answer at all': ((0, 'timed out'), False),
}


@pytest.mark.parametrize('case', list(ANSWERS))
def test_monitoring_passes_a_repository_only_when_github_shows_its_page(case):
    (status, location), passes = ANSWERS[case]
    (judged,) = monitor_functions('judged')
    problem = judged(status, location)
    assert (problem == '') == passes, '%s (%d): %s' % (case, status, 'passes' if not problem else 'fails with %r' % problem)
    assert passes or location in problem, '%s: the notice should say %r, and says %r' % (case, location, problem)


def test_only_the_weekly_monitoring_asks_github_for_the_repositories():
    """Not the check after a deploy, which another repository does not concern; and GitHub's answers are kept out of the check of the
    cookies, which is about the site: github.com sets them."""
    def runs(workflow):
        with open(os.path.join(helpers.REPO, '.github', 'workflows', workflow), encoding='utf-8') as f:
            return [line.split('run:', 1)[1].strip() for line in f if 'ci/monitor.py' in line and 'run:' in line]
    assert runs('monitor.yml') == ['python ci/monitor.py https://arthurceicorrea.dev/ --repositories'], 'monitor.yml runs %s' % runs('monitor.yml')
    assert runs('site.yml') and not any('--repositories' in run for run in runs('site.yml')), 'site.yml runs %s' % runs('site.yml')
    statements = monitor_statements()
    flag = [s for s in statements if isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'REPOSITORIES' for t in s.targets)]
    assert len(flag) == 1 and ast.unparse(flag[0].value) == "'--repositories' in sys.argv", 'REPOSITORIES = %s' % [ast.unparse(s.value) for s in flag]
    outside = [s.lineno for s in statements if not (isinstance(s, ast.If) and ast.unparse(s.test) == 'REPOSITORIES') and not isinstance(s, ast.FunctionDef)
               for n in ast.walk(s) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'answer']
    assert not outside, 'ci/monitor.py asks GitHub for a repository outside "if REPOSITORIES:", on the lines %s' % outside
    answer = next(s for s in statements if isinstance(s, ast.FunctionDef) and s.name == 'answer')
    assert not [n for n in ast.walk(answer) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'note'], \
        'ci/monitor.py: answer() records what GitHub sends with note(), whose cookies the check of the site would count'


# ---------- the recipe of the fonts (ci/fonts.py) ----------

def test_every_font_file_has_its_row_in_the_recipe():
    """A font replaced, or added, without saying where it comes from fails here. Making the fonts again needs the network
    and fontTools, so it is done by hand (ci/fonts.py)."""
    rows = {row.file: row.sha256 for row in fonts.FONTS}
    files = {}
    for folder in ('static/fonts', 'src/fonts'):
        for name in os.listdir(os.path.join(helpers.REPO, folder)):
            if not name.startswith('OFL-'):
                with open(os.path.join(helpers.REPO, folder, name), 'rb') as f:
                    files['%s/%s' % (folder, name)] = hashlib.sha256(f.read()).hexdigest()
    assert len(rows) == len(fonts.FONTS) and rows == files, 'ci/fonts.py: without a row, or with the SHA-256 of another file: %s; rows without a file: %s' % (
        sorted(name for name in files if rows.get(name) != files[name]), sorted(set(rows) - set(files)))


def test_every_original_of_the_fonts_is_pinned():
    """By the commit in its address and by the SHA-256 of the file; and every one is used by a row."""
    loose = [name for name, (url, sha256) in fonts.SOURCES.items()
             if not re.match(r'https://raw\.githubusercontent\.com/[\w-]+/[\w-]+/[0-9a-f]{40}/', url) or not re.fullmatch(r'[0-9a-f]{64}', sha256)]
    assert not loose and {row.source for row in fonts.FONTS} == set(fonts.SOURCES), 'ci/fonts.py: originals without a commit or a SHA-256: %s' % loose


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


def test_planted_defects_are_reported_with_their_output_in_a_file(tmp_path):
    """On Windows, a file takes the system's encoding, which lacks characters that a row's title has: here it is given one that
    lacks them on every system. Every row is reported, with nothing planted and no test run: those are replaced."""
    script = ('import sys; sys.path.insert(0, %r); import defects\n'
              'defects.worktree, defects.remove, defects.plant = (lambda: "x"), (lambda folder: None), (lambda row, folder: None)\n'
              'defects.check = lambda row, *given: ("failed", "a test") if row else ("passed", "all")\n'
              'sys.exit(defects.main([]))' % os.path.join(helpers.REPO, 'ci'))
    with open(tmp_path / 'output.txt', 'wb') as f:
        done = subprocess.run([sys.executable, '-c', script], stdout=f, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, cwd=helpers.REPO,  # noqa: S603 -- the script above
                              env={**os.environ, 'PYTHONUTF8': '0', 'PYTHONIOENCODING': 'cp1252'})
    said = (tmp_path / 'output.txt').read_text(encoding='utf-8')
    assert done.returncode == 0 and '%d of %d defects caught.' % ((len(defects.DEFECTS),) * 2) in said, done.stderr.decode('utf-8', 'replace')
    assert all(row.title in said for row in defects.DEFECTS)
