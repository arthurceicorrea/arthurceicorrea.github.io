"""The site's texts: reads src/content/<language>.toml and checks them, and checks the addresses and
the anchors of the pages built from them (ADR 16, ADR 18).

Used by ci/build.py. Every problem raises ContentError, with a message that names the file and the
key, or the address; the build stops with it and publishes nothing. Nothing is repaired.

- Parity between the languages (missing): every key in pt.toml exists in the other three, with a
  value of the same type, also inside the items of lists, and the lists have the same length.
  Extra keys in another language are allowed (for example, a note that only one language has).
- No empty text (empty): a text made only of spaces is refused in every language, pt.toml
  included, except those in EMPTY_ALLOWED, which are empty on purpose.
- The projects (projects, ADR 19): each has its texts in a table named by its repository's address, the
  same projects in all four languages, whether they show or not: that is in src/pins.toml (ci/pins.py).
- The skills (skills, linked): a group used in a project links to the project's repository on GitHub, by
  its address in the group's projects; each one has its texts, and the links are the same in all four
  languages. Linked or not, a project shows on the home page only if it is in src/pins.toml.
- The translated addresses ([<table>] path) are lowercase letters without accents, digits and hyphens.
- One page per address (unique_addresses), and one section per anchor in each language
  (unique_anchors), the anchors the templates write themselves included.
- The categories of the articles (categories, ADR 17): the keys of [categories], each with its label
  in the language; the same categories in all four languages.
- The kinds of the articles (kinds, ADR 17): each of the two has its label in [kinds].
"""
import os
import re
import tomllib

from header import KINDS

# The languages, pt.toml first: it is the reference of the parity check.
CODES = ('pt', 'en', 'es', 'it')
REFERENCE = 'pt'
# Texts that are empty on purpose: (language, key). On the English list and home page, the sentence
# saying the articles are written in English does not show.
EMPTY_ALLOWED = {('en', 'articles.written_in')}
# Anchors the templates write themselves, outside the [sections] tables: the "Skip to content"
# link's target and the top of the page.
FIXED_ANCHORS = {'content', 'top'}
ADDRESS = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
# The address of a repository, as GitHub writes it, and how the messages say it: no slash, .git or anything
# else after the name, which would be another text for the same repository.
REPOSITORY = re.compile(r'https://github\.com/[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}/(?!\.{1,2}\Z)[A-Za-z0-9._-]{1,100}(?<!\.git)')
FORM = 'the address of a repository as GitHub writes it, https://github.com/<owner>/<name>'
BARE_KEY = re.compile(r'[A-Za-z0-9_-]+')  # a key that TOML takes without quotes


class ContentError(Exception):
    """A problem in the texts or in the addresses; the message names the file and the key."""


def kind(value):
    """The kind of a TOML value, as the messages name it."""
    if isinstance(value, dict):
        return 'a table'
    if isinstance(value, list):
        return 'a list'
    if isinstance(value, str):
        return 'a text'
    if isinstance(value, bool):  # before int: in Python, a bool is also an int
        return 'true or false'
    if isinstance(value, (int, float)):
        return 'a number'
    return 'a date'


def inside(path, key):
    """The path of a key inside another, as the file writes it: an address used as a key goes in quotes."""
    name = key if BARE_KEY.fullmatch(key) else '"%s"' % key
    return path + '.' + name if path else name


def missing(reference, other, path=''):
    """What is missing from other, compared with reference (pt.toml): keys, list items, and values of
    another kind (a text where pt.toml has a list, for example). Extra keys in other are allowed."""
    if kind(reference) != kind(other):
        return ['%s should be %s, as in pt.toml, and is %s' % (path, kind(reference), kind(other))]
    if isinstance(reference, dict):
        found = []
        for key, value in reference.items():
            where = inside(path, key)
            found += missing(value, other[key], where) if key in other else ['missing %s' % where]
        return found
    if isinstance(reference, list):
        if len(other) != len(reference):
            return ['%s has %d items in pt.toml and %d here' % (path, len(reference), len(other))]
        return [problem for i, (a, b) in enumerate(zip(reference, other, strict=True)) for problem in missing(a, b, '%s[%d]' % (path, i + 1))]
    return []


def empty(value, path=''):
    """The keys whose text is empty or only spaces, also inside tables and lists."""
    if isinstance(value, dict):
        return [found for key, v in value.items() for found in empty(v, inside(path, key))]
    if isinstance(value, list):
        return [found for i, v in enumerate(value) for found in empty(v, '%s[%d]' % (path, i + 1))]
    return [path] if isinstance(value, str) and not value.strip() else []


def check(content):
    """Refuses texts missing in a language, of another kind, or empty, and repeated anchors."""
    problems = ['src/content/%s.toml: %s' % (code, problem)
                for code in CODES if code != REFERENCE for problem in missing(content[REFERENCE], content[code])]
    problems += ['src/content/%s.toml: %s is empty' % (code, key)
                 for code in CODES for key in empty(content[code]) if (code, key) not in EMPTY_ALLOWED]
    if problems:
        raise ContentError('Texts with a problem (every key in pt.toml must exist in the other languages, '
                           'with a value of the same kind, and no text may be empty):\n  ' + '\n  '.join(problems))
    projects(content)
    skills(content)
    unique_anchors(content)
    categories(content)
    kinds(content)


def load(folder):
    """The texts of the four languages, by code, already checked."""
    content = {}
    for code in CODES:
        with open(os.path.join(folder, code + '.toml'), 'rb') as f:
            try:
                content[code] = tomllib.load(f)
            except tomllib.TOMLDecodeError as error:
                raise ContentError('src/content/%s.toml is not valid TOML: %s' % (code, error)) from None
    check(content)
    return content


def translated_address(content, table):
    """A translated address: each language defines it in [<table>] path, for example /pt/privacidade/."""
    paths = {}
    for code in CODES:
        name = content[code][table]['path']
        if not ADDRESS.fullmatch(name):
            raise ContentError('src/content/%s.toml: [%s] path = %r: use only lowercase letters without accents, digits and hyphens'
                               % (code, table, name))
        paths[code] = '%s/%s/' % (code, name)
    return paths


def unique_addresses(pages):
    """Refuses two pages at one address. pages: {page name: [address, ...]}, the addresses after the domain."""
    owners = {}
    for name, addresses in pages.items():
        for address in addresses:
            owners.setdefault(address, []).append(name)
    repeated = ['/%s: %s' % (address, ', '.join(names)) for address, names in owners.items() if len(names) > 1]
    if repeated:
        raise ContentError('Two pages at one address (check the [<table>] path keys in src/content/ and the '
                           'articles\' slugs):\n  ' + '\n  '.join(repeated))


def unique_anchors(content):
    """Refuses two sections with one anchor ([sections.<name>] id) in a language, or a section with
    an anchor the templates already use."""
    problems = []
    for code in CODES:
        seen = {anchor: 'the templates' for anchor in FIXED_ANCHORS}
        for name, section in content[code]['sections'].items():
            anchor = section.get('id')
            if anchor is None:
                continue
            if anchor in seen:
                problems.append('src/content/%s.toml: [sections.%s] id = %r, already the anchor of %s'
                                % (code, name, anchor, seen[anchor]))
            seen.setdefault(anchor, '[sections.%s]' % name)
    if problems:
        raise ContentError('Two sections with one anchor:\n  ' + '\n  '.join(problems))


def kinds(content):
    """Refuses a kind an article may have (KINDS, in ci/header.py) without its label in pt.toml's [kinds].
    In the other three languages, the parity check has already refused it: it compares them with pt.toml,
    so only what pt.toml itself lacks would pass."""
    table = content[REFERENCE].get('kinds')
    absent = [name for name in KINDS if not isinstance(table, dict) or not isinstance(table.get(name), str)]
    if absent:
        raise ContentError('src/content/%s.toml: [kinds] has no label for %s; each kind an article may have (%s) has its label, '
                           'a text, in all four languages' % (REFERENCE, ' and '.join(absent), ', '.join(KINDS)))


def projects(content):
    """Refuses projects that are not tables named by an address (ADR 19), an address that is not in the
    form GitHub writes, with which no project of src/pins.toml would find its texts, a repository twice
    in a file, its address differing only in the capitals, which GitHub ignores (TOML itself refuses one
    written alike), and a project that is not in all four languages: the parity check lets a language
    have more than pt.toml."""
    tables = {code: content[code].get('projects') for code in CODES}
    problems = ['src/content/%s.toml: projects should be tables named by the address of each repository, [projects."https://github.com/<owner>/<name>"]' % code
                for code, table in tables.items() if not isinstance(table, dict) or not all(isinstance(v, dict) for v in table.values())]
    if not problems:
        for code, table in tables.items():
            seen = {}
            for address in table:
                if not REPOSITORY.fullmatch(address):
                    problems.append('src/content/%s.toml: [projects."%s"] should be named by %s' % (code, address, FORM))
                first = seen.setdefault(address.casefold(), address)
                if first != address:
                    problems.append('src/content/%s.toml: %s and %s are one repository' % (code, first, address))
            problems += ['src/content/%s.toml has no texts for %s, which %s.toml has' % (other, address, code)
                         for other in CODES for address in table if address not in tables[other]]
    if problems:
        raise ContentError('Projects with a problem (each has its texts in a table named by its repository\'s address, in all four languages):\n  '
                           + '\n  '.join(problems))


def skills(content):
    """Refuses the links of a group of skills to the projects where it was used (projects, in [[skills.groups]]) when
    they are not a list of addresses, with at least one; an address that is not in the form GitHub writes, or whose
    project has no texts in the language files, since the link's text is its title; a repository twice in a group,
    its address differing only in the capitals, which GitHub ignores; and a group whose links are not the same, in the
    same order, in all four languages: the parity check lets a language have a key that pt.toml lacks, and compares
    the kind of a value, not the value. A project that is not in src/pins.toml may be linked: the link goes to GitHub."""
    problems = []
    found = {}
    for code in CODES:
        for i, group in enumerate(content[code]['skills']['groups'], 1):
            where = 'src/content/%s.toml: skills.groups[%d] (%s)' % (code, i, group.get('name'))
            links = group.get('projects')
            found[code, i] = links
            if links is None:
                continue
            if not isinstance(links, list) or not links or not all(isinstance(a, str) for a in links):
                problems.append('%s: projects should be a list of addresses, with at least one, and is %r; a group used in no project '
                                'has no projects' % (where, links))
                continue
            seen = {}
            for link in links:
                if not REPOSITORY.fullmatch(link):
                    problems.append('%s: %r should be %s' % (where, link, FORM))
                elif link not in content[code]['projects']:
                    problems.append('%s: %s has no texts in the language files, [projects."%s"]' % (where, link, link))
                if link.casefold() in seen:
                    problems.append('%s: %s and %s are one repository, twice in the group' % (where, seen[link.casefold()], link))
                seen.setdefault(link.casefold(), link)
    for (code, i), links in found.items():
        if code != REFERENCE and links != found[REFERENCE, i]:
            problems.append('src/content/%s.toml: skills.groups[%d] links to %s, and pt.toml to %s' % (code, i, links, found[REFERENCE, i]))
    if problems:
        raise ContentError('Skills with a problem (a group used in a project links to it in projects, a list of the addresses of the '
                           'projects, each with its texts, the same in all four languages):\n  ' + '\n  '.join(problems))


def linked(content):
    """The texts with the links of each group of skills (links), already checked by skills(): the address and the
    title, in the language, of each project where the group was used, pinned or not."""
    return {code: dict(texts, skills=dict(texts['skills'], groups=[
        dict(group, links=[{'repo': address, 'title': texts['projects'][address]['title']} for address in group.get('projects', [])])
        for group in texts['skills']['groups']])) for code, texts in content.items()}


def categories(content):
    """The categories an article may have (ADR 17): the keys of [categories], which an article writes in
    its category field; the value is the category's label in the language. Refuses a category that is
    not in all four languages, or whose label is not a text."""
    problems = []
    reference = content[REFERENCE].get('categories')
    for code in CODES:
        table = content[code].get('categories')
        if not isinstance(table, dict) or not isinstance(reference, dict):
            problems.append('src/content/%s.toml: the table [categories] is missing' % code)
            continue
        problems += ['src/content/%s.toml: [categories] %s should be a text, the category\'s label, and is %s' % (code, key, kind(label))
                     for key, label in table.items() if not isinstance(label, str)]
        problems += ['src/content/%s.toml: [categories] %s is not in %s.toml' % (code, key, other)
                     for other in CODES for key in table if key not in (content[other].get('categories') or {})]
    if problems:
        raise ContentError('Categories with a problem (each is a key of [categories] in all four languages, with its label):\n  '
                           + '\n  '.join(problems))
    return list(reference)
