"""The importer (ci/obsidian.py), on a forged vault, without the network (ADR 17).

The vault is tests/forged/vault/, copied to a folder with accents and spaces in its path: a private note outside the
publishing folder, Kilo; and, inside it, To Publish/, a good note with an image, Golf; a note without publish: true,
Hotel; and a note with a phone number, India, which the tests that need an import to pass leave out.

The two parts of the importer are tested apart. The files: what is read from the folder, what stays out, what stops
the import, and what is written in a src/articles/. The pull request: the whole command, on a clone of a local
repository made from the files of this one, which is its origin, so that the real build runs; gh is a stand-in, a
script that comes first on the PATH, keeps what it is told in a file and knows nothing of GitHub. Both have an identity
of git of their own, since the pipeline has none, and the configuration of whoever runs the tests is not read.

test_nothing_of_a_private_note_leaves_the_machine looks for the names and the texts of the notes that stay out, and
for the path of the folder, in everything the push takes to origin and in everything gh is told. It is, with
test_note_without_publish_true_stays_out, what the exit criterion of stage C asks for (docs/ROADMAP.md).

It does not need the built site, nor Chrome.

Usage: python -m pytest tests/test_obsidian.py
"""
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import types

import pytest

import helpers
import pictures

sys.path.insert(0, os.path.join(helpers.REPO, 'ci'))
import articles
import obsidian

VAULT = os.path.join(helpers.REPO, 'tests', 'forged', 'vault')
GOLF, HOTEL, INDIA, KILO = 'Golf, a Note With a Figure.md', 'Hotel, Not Yet.md', 'India, With a Number.md', 'Kilo, a Private Note.md'
FIGURE = 'one-part-in-four.png'
SLUG = 'golf-has-a-figure'
ARTICLE = 'from-purism-to-prudence'  # an article that is published, in src/articles/ under the name of its slug
BRANCH = 'refs/heads/obsidian-import'
AUTHOR = 'Forged Author <forged@users.noreply.github.com>'
PICTURE = pictures.png(40, 30)
HEADER = """---
title: A title
slug: a-slug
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


def written(slug='a-slug', body='Text.\n', **fields):
    """A good note, with another slug, another body or another value in a field of one line."""
    text = HEADER.replace('slug: a-slug', 'slug: ' + slug) + body
    for name, value in fields.items():
        text, count = re.subn(r'(?m)^%s:.*$' % name, lambda _, line='%s: %s' % (name, value): line, text)
        assert count == 1, name
    return text


def put(folder, name, content):
    path = os.path.join(folder, name)
    with open(path, 'wb') as f:
        f.write(content if isinstance(content, bytes) else content.encode('utf-8'))
    return path


def get(folder, name):
    with open(os.path.join(folder, name), 'rb') as f:
        return f.read()


@pytest.fixture
def folder(tmp_path):
    """The publishing folder of a copy of the forged vault, without the note with a phone number."""
    vault = tmp_path / 'O Cofre é Privado'
    shutil.copytree(VAULT, vault)
    os.remove(vault / 'To Publish' / INDIA)
    return str(vault / 'To Publish')


@pytest.fixture
def empty(tmp_path):
    (tmp_path / 'Notes').mkdir()
    return str(tmp_path / 'Notes')


def refusal(function, *given):
    with pytest.raises((obsidian.Refused, articles.ArticleError)) as error:
        function(*given)
    return str(error.value)


# ---------- the files: what is read ----------

def test_only_the_marked_notes_of_the_folder_and_their_images_are_read(folder):
    """Kilo, outside the folder, says publish: true, and a subfolder has a note that says it too: neither is read. A file
    that is neither a note nor an image that one shows is ignored."""
    os.mkdir(os.path.join(folder, 'Drafts'))
    put(os.path.join(folder, 'Drafts'), 'Deep.md', written('deep'))
    put(folder, 'desktop.ini', '[.ShellClassInfo]\n')
    put(folder, 'not-shown.png', PICTURE)
    found = obsidian.read_vault(folder)
    assert [one.name for one in found.notes] == [GOLF] and found.out == 1, found
    assert found.images == {FIGURE: get(folder, FIGURE)} and found.notes[0].data == get(folder, GOLF)
    assert (found.notes[0].slug, found.notes[0].shows) == (SLUG, {FIGURE})


STAYS_OUT = {
    'a box not ticked, as Obsidian writes it': written(publish=''),
    'false': written(publish='false'),
    'an empty text': written(publish='""'),
    'no such field': written().replace('publish: true\n', ''),
    'no header': 'publish: true\n\nText.\n',
    'a header after the text': 'Text.\n' + HEADER,
    'an empty file': '',
    'a header with nothing in it': '---\n---\nText.\n',
    'a line across the page, and not a header': '---\nThe text between two lines, publish and true in it.\n---\nText.\n',
    'the field inside another': written(publish='').replace('summary:\n', 'summary:\n  publish: true\n'),
    'what the build would refuse, in a note that is not for it': written(publish='', date='2026-02-30', title='The #1 mistake') + '==a highlight== %%a comment%% ![[a.png]]\n',
}


@pytest.mark.parametrize('case', list(STAYS_OUT))
def test_note_without_publish_true_stays_out(folder, case):
    """In the same folder as a note that is published. It stops nothing, whatever it has: it is only counted."""
    put(folder, 'Lima.md', STAYS_OUT[case])
    found = obsidian.read_vault(folder)
    assert [one.name for one in found.notes] == [GOLF] and found.out == 2, '%s: %s' % (case, [one.name for one in found.notes])


# a value that is neither true, false nor empty: what the build says of it
NOT_A_MARK = {
    '"true"': "publish should be true or false, and YAML read it as a text: 'true'; write true or false, without quotes",
    'ready': "publish should be true or false, and YAML read it as a text: 'ready'",
    '1': 'publish should be true or false, and YAML read it as a number: 1',
    '0': 'publish should be true or false, and YAML read it as a number: 0',
    '[true]': 'publish should be true or false, and YAML read it as a list: [True]',
}


@pytest.mark.parametrize('value', list(NOT_A_MARK))
def test_value_that_is_neither_true_nor_false_stops_the_import(folder, value):
    put(folder, 'Lima.md', written(publish=value))
    assert refusal(obsidian.read_vault, folder).startswith('Lima.md: ' + NOT_A_MARK[value])


UNREADABLE = {
    'YAML that is not valid': (written(kind='[article'), 'Lima.md: YAML cannot read its header (line 6 of the file): '),
    'a day that does not exist, as the mark': (written(publish='2026-02-30'), 'Lima.md: YAML cannot read its header: day 30 must be in range'),
    'a header never closed': (HEADER[:-4] + 'Text.\n', 'Lima.md: the --- line that closes the header is missing'),
    'an encoding that is not UTF-8': (written(title='Café').encode('cp1252'), 'Lima.md: the file is not in UTF-8, in which Obsidian writes a note (line 2 of the file, byte E9)'),
}


@pytest.mark.parametrize('case', list(UNREADABLE))
def test_note_that_nothing_tells_whether_to_publish_stops_the_import(folder, case):
    text, message = UNREADABLE[case]
    put(folder, 'Lima.md', text)
    assert refusal(obsidian.read_vault, folder).startswith(message)


def test_mark_that_some_editors_write_before_the_text_hides_no_note(empty):
    """U+FEFF before the --- line: the note is marked all the same, and goes to the build as it is, which refuses it."""
    put(empty, 'Lima.md', '\ufeff' + written())
    found = obsidian.read_vault(empty)
    assert [one.slug for one in found.notes] == ['a-slug'] and found.notes[0].data.startswith(b'\xef\xbb\xbf')


@pytest.mark.parametrize('made', ['a symbolic link', 'a junction', 'islink', 'isjunction'])
def test_link_in_the_folder_is_refused_and_not_followed(folder, monkeypatch, made):
    """Whatever it leads to. A symbolic link takes, on Windows, a privilege few accounts have, and a junction exists only
    there: each is skipped where it cannot be made. The other two, the answer that os.path.islink or os.path.isjunction would
    give, run everywhere."""
    elsewhere, linked = os.path.dirname(folder), os.path.join(folder, 'Lima.md')
    if made == 'a symbolic link':
        try:
            os.symlink(os.path.join(elsewhere, KILO), linked)
        except (OSError, NotImplementedError) as error:
            pytest.skip('this account may not make a symbolic link here (%s); the case runs in the pipeline' % error)
    elif made == 'a junction':
        winapi = pytest.importorskip('_winapi', reason='a junction exists only on Windows')
        winapi.CreateJunction(elsewhere, linked)
    else:
        put(folder, 'Lima.md', written())
        monkeypatch.setattr(os.path, made, lambda path: os.path.normpath(path) == linked)
    assert refusal(obsidian.read_vault, folder).startswith('Lima.md: a link in the publishing folder; it leads to a file or a folder kept elsewhere, and is not followed')


@pytest.mark.parametrize('attribute', [0x1000, 0x40000, 0x400000])
@pytest.mark.parametrize('name', [GOLF, HOTEL, FIGURE])
def test_file_that_is_still_in_the_cloud_is_refused(folder, monkeypatch, name, attribute):
    """Told by the attributes Windows keeps, before the file is opened, which would fetch it, or wait."""
    monkeypatch.setattr(obsidian, 'attributes', lambda path: 0x20 | (attribute if os.path.basename(path) == name else 0))
    assert refusal(obsidian.read_vault, folder).startswith('%s: the file is in the cloud and not on this computer' % name)


def test_file_that_another_program_holds_is_refused(folder, monkeypatch):
    def held(path, mode):
        raise PermissionError(13, 'Permission denied')
    monkeypatch.setattr(obsidian, 'open', held, raising=False)
    assert refusal(obsidian.read_vault, folder).startswith('%s: the file could not be read (Permission denied)' % GOLF)


CHANGES = {
    'a note arrives': lambda folder: put(folder, 'Lima.md', 'Text.\n'),
    'a note leaves': lambda folder: os.remove(os.path.join(folder, HOTEL)),
    'a note grows': lambda folder: put(folder, HOTEL, get(folder, HOTEL) + b'More.\n'),
    'a note that was not read yet leaves': lambda folder: os.remove(os.path.join(folder, GOLF)),
}


@pytest.mark.parametrize('case', list(CHANGES))
def test_folder_that_changes_while_it_is_read_is_refused(folder, monkeypatch, case):
    kept, changed = obsidian.read_file, []

    def read_and_change(where, name):
        if not changed:
            changed.append(CHANGES[case](folder))
        return kept(where, name)
    monkeypatch.setattr(obsidian, 'read_file', read_and_change)
    assert refusal(obsidian.read_vault, folder).startswith('the publishing folder changed while it was read: wait for the sync')


@pytest.mark.parametrize('case', ['elsewhere in the vault', 'in a subfolder', 'under a name with a capital', 'a folder with its name'])
def test_image_that_is_not_in_the_folder_is_refused(folder, case):
    """Obsidian finds an image anywhere in the vault; the importer reads only the publishing folder."""
    image = os.path.join(folder, FIGURE)
    if case == 'elsewhere in the vault':
        shutil.move(image, os.path.dirname(folder))
    elif case == 'in a subfolder':
        os.mkdir(os.path.join(folder, 'images'))
        shutil.move(image, os.path.join(folder, 'images'))
    elif case == 'under a name with a capital':
        os.rename(image, os.path.join(folder, FIGURE.replace('one', 'One')))
    else:
        os.remove(image)
        os.mkdir(image)
    assert refusal(obsidian.read_vault, folder).startswith(
        '%s: image %s: there is no file with that name in the publishing folder, the only one that is read; the rest of the vault is not searched' % (GOLF, FIGURE))


# ---------- the files: what is written ----------

@pytest.fixture
def shelf(tmp_path):
    """A src/articles/ with two articles, each with an image, and its list of published addresses."""
    place = tmp_path / 'articles'
    place.mkdir()
    put(place, 'first.md', written('first', '![One](one.png)\n'))
    put(place, 'Second Note.md', written('second', '![Two](two.png)\n'))
    put(place, 'one.png', PICTURE)
    put(place, 'two.png', PICTURE)
    put(tmp_path, 'published.txt', '# A comment.\n/en/articles/first/\n/en/articles/second/\n')
    return str(place)


def write(shelf, vault):
    """Writes what a vault has into the shelf. Returns the names there after it, and the list of addresses."""
    published = os.path.join(os.path.dirname(shelf), 'published.txt')
    obsidian.write(obsidian.read_vault(vault), shelf, published)
    return sorted(os.listdir(shelf)), get(os.path.dirname(shelf), 'published.txt').decode().splitlines()


BEFORE = ['Second Note.md', 'first.md', 'one.png', 'two.png']
PUBLISHED = ['# A comment.', '/en/articles/first/', '/en/articles/second/']


def test_new_note_is_written_as_it_is_with_its_image_and_its_address(shelf, folder):
    put(folder, GOLF, get(folder, GOLF).replace(b'\n', b'\r\n'))  # with the line breaks of Windows: git changes them, and not the importer
    names, published = write(shelf, folder)
    assert names == sorted([*BEFORE, GOLF, FIGURE]) and published == [*PUBLISHED, '/en/articles/%s/' % SLUG]
    assert get(shelf, GOLF) == get(folder, GOLF) and b'\r\n' in get(shelf, GOLF) and get(shelf, FIGURE) == get(folder, FIGURE)


def test_article_that_is_not_in_the_vault_stays_as_it_is(shelf, empty):
    """The importer never removes an article, also when the note lost its publish: true."""
    put(empty, 'first.md', written('first', publish='false'))
    before = {name: get(shelf, name) for name in BEFORE}
    assert write(shelf, empty) == (BEFORE, PUBLISHED) and {name: get(shelf, name) for name in BEFORE} == before


@pytest.mark.parametrize('name', ['The First, Renamed.md', 'First.md'])
def test_renamed_note_takes_the_place_of_the_file_with_its_slug(shelf, empty, name):
    """Also if only its capitals changed, which Windows takes for the same name."""
    put(empty, name, written('first', '![One](one.png) and more\n'))
    put(empty, 'one.png', PICTURE)
    assert write(shelf, empty) == (sorted([name, 'Second Note.md', 'one.png', 'two.png']), PUBLISHED)


def test_two_notes_that_trade_their_names_keep_their_slugs(shelf, empty):
    put(empty, 'first.md', written('second'))
    put(empty, 'Second Note.md', written('first'))
    assert write(shelf, empty) == (['Second Note.md', 'first.md'], PUBLISHED)
    assert {one.name: one.slug for one in obsidian.articles_in(shelf)} == {'first.md': 'second', 'Second Note.md': 'first'}


def test_image_that_no_article_shows_any_more_is_removed(shelf, empty):
    """The build would refuse it. The image of an article that the import does not bring stays."""
    put(empty, 'first.md', written('first', 'Without its image.\n'))
    assert write(shelf, empty) == (['Second Note.md', 'first.md', 'two.png'], PUBLISHED)


def test_image_that_another_article_shows_is_not_replaced(shelf, empty):
    put(empty, 'Third.md', written('third', '![Two](two.png)\n'))
    put(empty, 'two.png', PICTURE)
    assert write(shelf, empty)[0] == sorted([*BEFORE, 'Third.md'])  # the same image, shown by both
    put(empty, 'two.png', pictures.png(50, 30))
    assert refusal(write, shelf, empty).startswith('two.png: another image with this name is already published, in the article second, and would be replaced there')


def test_published_address_does_not_disappear(shelf, empty):
    """A note whose slug changed, in the file of the article: the old address would lead nowhere."""
    put(empty, 'first.md', written('another-slug'))
    assert refusal(write, shelf, empty).startswith('first.md: its slug is another-slug, and the file with this name in the repository is the article first, '
                                                   'whose published address would disappear: write slug: first again')
    assert sorted(os.listdir(shelf)) == BEFORE


def test_two_notes_with_one_slug_both_reach_the_build(shelf, empty):
    """A conflict copy, as a sync makes one: the importer chooses neither, and the build refuses them."""
    put(empty, 'first.md', written('first'))
    put(empty, 'first (1).md', written('first', 'An older text.\n'))
    write(shelf, empty)
    message = refusal(articles.load, shelf, datetime.date(2026, 12, 1), {'devops'}, 'https://arthurceicorrea.dev/', '{n}')
    assert message.startswith('src/articles/first.md: slug: first is already the slug of src/articles/first (1).md'), message


@pytest.mark.parametrize('name, text, where', [
    ('Call 91234-5678.md', 'Text.\n', 'the name of the file: '),
    ('Lima.md', 'One.\n\nCall 11 91234-5678.\n', 'Lima.md (line 16 of the file): '),
    ('Lima.md', 'Call +55 11 **91234** 5678.\n', 'the page /en/index.html: '),  # whole only in the page, without its tags
])
def test_phone_number_is_found_in_the_name_the_note_and_the_page(empty, tmp_path, name, text, where):
    put(empty, name, written(body=text))
    (tmp_path / 'site' / 'en').mkdir(parents=True)
    put(tmp_path / 'site' / 'en', 'index.html', '<p>Call +55 11 <strong>91234</strong> 5678.</p>' if 'page' in where else '<p>Text.</p>')
    message = refusal(obsidian.refuse_phones, obsidian.read_vault(empty), str(tmp_path / 'site'))
    assert message.startswith(where + 'there seems to be a phone number: ') and message.endswith('take it out'), message


# ---------- what only the repository has ----------

def history(*made):
    """Versions of an article, newest first, each written as (the subject of its commit, its text)."""
    return [types.SimpleNamespace(commit='%07d' % i, subject=subject, text=text) for i, (subject, text) in enumerate(made)]


FIXED, IMPORTED = ('Fix a typo', 'One two three four five six.'), ('Import from Obsidian: a-slug', 'One two thre four five six.')
UNDONE = {
    'the note has the fix': ('One two three four five six.', [FIXED, IMPORTED], []),
    'the note has the fix and more': ('One two three four five six, and seven.', [FIXED, IMPORTED], []),
    'the note lacks the fix': ('One two thre four five six.', [FIXED, IMPORTED], ['Fix a typo']),
    'the note lacks the fix and was revised': ('One two thre four five six, and seven, and eight, and nine.', [FIXED, IMPORTED], ['Fix a typo']),
    'the note lacks the fix, and an import came after it': ('One two thre four five six.', [('Import from Obsidian', 'One two three four five six seven.'), FIXED, IMPORTED], ['Fix a typo']),
    'the note goes back to what an import changed': ('One two thre four five six.', [('Import from Obsidian: a-slug, another', 'One two three four five six.'), IMPORTED], []),
    'the fix was taken back in the repository': ('One two thre four five six.', [('Revert it', IMPORTED[1]), FIXED, IMPORTED], []),
    'only spaces tell two versions apart': ('One two three', [('Join the lines', 'One two  three'), ('Write it', 'One\ntwo three')], []),
    'a commit that only sounds like an import': ('One two thre four five six.', [('Import from Obsidian the fix', FIXED[1]), IMPORTED], ['Import from Obsidian the fix']),
    'one version only': ('Another text.', [FIXED], []),
    'a new article': ('One two three.', [], []),
}


@pytest.mark.parametrize('case', list(UNDONE))
def test_change_that_only_the_repository_has_is_found(case):
    text, made, lost = UNDONE[case]
    assert [new.subject for new, _ in obsidian.undone(text, history(*made))] == lost


# ---------- the pull request: the stand-ins ----------

# What gh does in these tests: it answers from a file, where it also keeps what it was told.
GH = '''import json, os, sys
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'state.json')
with open(path, encoding='utf-8') as f:
    state = json.load(f)
given = sys.argv[1:]
told = sys.stdin.buffer.read().decode('utf-8') if '--body-file' in given else ''
state['calls'].append([*given, told])
code = 0
if given[:2] == ['auth', 'status']:
    code = 0 if state['signed'] else 1
elif given[:2] == ['pr', 'list']:
    print(json.dumps(state['pulls']))
elif given[:2] == ['pr', 'create'] and state['fails']:
    sys.stderr.write('HTTP 502')
    code = 1
elif given[:2] == ['pr', 'create']:
    state['pulls'].append({'url': 'https://github.com/forged/site/pull/7', 'isCrossRepository': False})
    print(state['pulls'][-1]['url'])
else:
    code = 2
with open(path, 'w', encoding='utf-8') as f:
    json.dump(state, f)
sys.exit(code)
'''


def git(folder, *args, data=None):
    done = subprocess.run(['git', *args], cwd=folder, input=data, stdin=subprocess.DEVNULL if data is None else None,  # noqa: S603, S607 -- git, with the tests' own arguments
                          capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, 'git %s: %s' % (args, done.stderr)
    return done.stdout.strip()


@pytest.fixture(scope='session')
def made_origin(tmp_path_factory):
    """A repository with what the build needs of this one, as its files are now, committed or not."""
    place = tmp_path_factory.mktemp('origin')
    work = place / 'work'
    for name in ('src', 'static'):
        shutil.copytree(os.path.join(helpers.REPO, name), work / name)
    shutil.copytree(os.path.join(helpers.REPO, 'ci'), work / 'ci', ignore=lambda folder, names: [n for n in names if not n.endswith('.py')])
    (work / 'tests').mkdir()
    for name in ('tests/published.txt', '.gitattributes', '.gitignore'):
        shutil.copyfile(os.path.join(helpers.REPO, name), work / name)
    name, email = re.fullmatch(r'(.*) <(.*)>', AUTHOR).groups()
    git(work, 'init', '--quiet', '--initial-branch=main')
    git(work, 'add', '--all')
    git(work, '-c', 'user.name=' + name, '-c', 'user.email=' + email, 'commit', '--quiet', '--message', 'The site as it is')
    git(place, 'clone', '--quiet', '--bare', str(work), 'origin.git')
    return place / 'origin.git'


class Forged:
    """A machine with the importer: the clone it runs in (root), the repository it pushes to (origin), the publishing
    folder of the vault, and gh."""

    def __init__(self, place, folder):
        self.root, self.origin, self.folder, self.gh = str(place / 'clone'), str(place / 'origin.git'), folder, str(place / 'gh')

    def state(self, **changed):
        """What gh keeps; and, given a name and a value, changes it."""
        state = json.loads(get(self.gh, 'state.json'))
        if changed:
            put(self.gh, 'state.json', json.dumps({**state, **changed}))
        return {**state, **changed}

    def told(self, *command):
        """What gh was told with a command: the arguments, and at the end what came in by the keyboard's way."""
        return [call for call in self.state()['calls'] if tuple(call[:len(command)]) == command]

    def branch(self):
        """The commit the branch of the imports is at, on origin, or None."""
        return git(self.origin, 'for-each-ref', '--format=%(objectname)', BRANCH) or None

    def files(self, commit):
        return set(git(self.origin, '-c', 'core.quotepath=false', 'ls-tree', '-r', '--name-only', commit).splitlines())

    def commit(self, message, files, parent='main', branch='main'):
        """A commit made on origin by hand, as on GitHub's page: files, by name, with a text, or None to remove one."""
        work = self.root + '-by-hand'
        git(self.origin, 'worktree', 'add', '--quiet', '--detach', work, parent)
        for name, content in files.items():
            if content is None:
                os.remove(os.path.join(work, name))
            else:
                put(work, name, content)
        git(work, 'add', '--all')
        git(work, 'commit', '--quiet', '--message', message)
        made = git(work, 'rev-parse', 'HEAD')
        git(self.origin, 'worktree', 'remove', '--force', work)
        git(self.origin, 'update-ref', 'refs/heads/' + branch, made)
        return made

    def merge(self):
        """What GitHub does when the pull request is merged: a merge commit on main, and the branch deleted."""
        tree = git(self.origin, 'merge-tree', '--write-tree', 'main', BRANCH)
        made = git(self.origin, 'commit-tree', tree, '-p', 'main', '-p', BRANCH, '-m', 'Merge pull request #7 from forged/obsidian-import')
        git(self.origin, 'update-ref', 'refs/heads/main', made)
        git(self.origin, 'update-ref', '-d', BRANCH)
        self.state(pulls=[])


@pytest.fixture
def forged(tmp_path, folder, made_origin, monkeypatch):
    place = tmp_path / 'machine'
    place.mkdir()
    name, email = re.fullmatch(r'(.*) <(.*)>', AUTHOR).groups()
    put(place, 'gitconfig', '[user]\n\tname = %s\n\temail = %s\n' % (name, email))
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(place / 'gitconfig'))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    for variable in ('GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_COMMITTER_NAME', 'GIT_COMMITTER_EMAIL', 'GITHUB_SHA'):
        monkeypatch.delenv(variable, raising=False)
    shutil.copytree(made_origin, place / 'origin.git')
    # without its files: the importer is to read nothing of the working folder
    git(place, 'clone', '--quiet', '--no-checkout', str(place / 'origin.git'), 'clone')
    git(place / 'clone', 'config', 'obsidian.folder', folder)
    (place / 'gh').mkdir()
    put(place / 'gh', 'gh.py', GH)
    put(place / 'gh', 'state.json', json.dumps({'signed': True, 'fails': False, 'pulls': [], 'calls': []}))
    put(place / 'gh', 'gh.cmd', '@"%s" "%%~dp0gh.py" %%*\r\n' % sys.executable)
    os.chmod(put(place / 'gh', 'gh', '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, place / 'gh' / 'gh.py')), 0o755)  # noqa: S103 -- a script the test runs
    monkeypatch.setenv('PATH', str(place / 'gh') + os.pathsep + os.environ['PATH'])
    return Forged(place, folder)


class Keyboard(io.StringIO):
    def isatty(self):
        return True


@pytest.fixture
def importer(forged, monkeypatch, capsys):
    """Runs the whole command, with an answer typed at the keyboard. Returns what it says, the reason it stopped included."""
    def run(answer='yes'):
        monkeypatch.setattr(sys, 'stdin', Keyboard(answer + '\n'))
        stopped = ''
        try:
            obsidian.main(forged.root)
        except SystemExit as error:
            stopped = str(error)
        left = git(forged.root, 'worktree', 'list', '--porcelain').count('worktree ')
        assert left == 1, 'the importer left a worktree behind'
        return capsys.readouterr().out + stopped
    return run


@pytest.fixture
def built(monkeypatch):
    """For the tests of what comes before the build and after it: main's build is taken to accept the notes, without running it."""
    monkeypatch.setattr(obsidian, 'build', lambda folder: None)


# ---------- the pull request ----------

def test_import_opens_a_draft_with_main_and_the_notes(forged, importer):
    said = importer()
    commit = forged.branch()
    files = {'src/articles/' + GOLF, 'src/articles/' + FIGURE}
    assert commit and forged.files(commit) == forged.files('main') | files
    assert git(forged.origin, 'diff', '--name-only', 'main', commit, '--', 'tests/published.txt') == 'tests/published.txt'
    assert git(forged.origin, 'show', commit + ':tests/published.txt').splitlines()[-1] == '/en/articles/%s/' % SLUG
    assert git(forged.origin, 'log', '-1', '--format=%P|%an <%ae>|%cn <%ce>|%s', commit) == '|'.join([git(forged.origin, 'rev-parse', 'main'), AUTHOR, AUTHOR, 'Import from Obsidian: ' + SLUG])
    assert '- added: src/articles/%s' % GOLF in git(forged.origin, 'log', '-1', '--format=%b', commit)
    [created] = forged.told('pr', 'create')
    assert '--draft' in created and created[created.index('--head') + 1] == 'obsidian-import' and created[created.index('--base') + 1] == 'main'
    assert 'To be published: 1. Without publish: true, and left out: 1.' in said and 'https://github.com/forged/site/pull/7' in said


def test_everything_is_shown_before_the_answer(forged, importer, monkeypatch):
    """The list of the files and the whole difference come before the question, and at that moment nothing was sent."""
    def asked(prompt):
        assert forged.branch() is None and not forged.told('pr', 'create'), 'something was sent before the answer'
        print(prompt)
        return 'yes'
    monkeypatch.setattr('builtins.input', asked)
    before = importer().split('Type yes: ')[0]
    with open(os.path.join(forged.folder, GOLF), encoding='utf-8') as f:
        lines = f.read().splitlines()
    missing = [line for line in lines if '+' + line not in before.splitlines()]
    assert not missing, 'lines of the note that were not shown: %s' % missing
    assert all('  added    src/articles/%s\n' % name in before for name in (GOLF, FIGURE)) and '  changed  tests/published.txt\n' in before, before


def test_nothing_of_a_private_note_leaves_the_machine(forged, importer):
    """Neither the name nor the text of a note that stays out, nor the path of the folder, is in anything that the push takes
    to origin (every object of it, the messages included) or that gh is told. Nor are they in the terminal, where only
    their number is."""
    said = importer()
    objects = git(forged.origin, 'rev-list', '--objects', BRANCH, '^main').splitlines()
    sent = '\n'.join([subprocess.run(['git', 'cat-file', '-p', line.split()[0]], cwd=forged.origin, stdin=subprocess.DEVNULL, capture_output=True).stdout.decode('utf-8', 'replace') for line in objects]  # noqa: S603, S607 -- git, with the objects it listed
                     + objects + git(forged.origin, '-c', 'core.quotepath=false', 'ls-tree', '-r', BRANCH).splitlines() + [json.dumps(forged.state()['calls'], ensure_ascii=False)])
    assert len(objects) >= 4 and GOLF in sent and 'What is left behind is counted' in sent, 'what was sent could not be read: %s' % objects
    private = ['quartz-', 'Hotel', 'hotel-is-not-ready', 'a-sketch', 'Kilo', 'private comment', 'To Publish', 'Cofre', forged.folder, forged.folder.replace('\\', '/'), '.obsidian']
    assert not [mark for mark in private if mark in sent], 'sent to GitHub: %s' % [mark for mark in private if mark in sent]
    assert not [mark for mark in private if mark in said], 'in the terminal: %s' % [mark for mark in private if mark in said]


def test_no_is_an_answer(forged, importer, built):
    said = importer('no')
    assert said.endswith('Nothing was sent: no commit, no push and no pull request.\n') and 'What is left behind is counted' in said
    assert forged.branch() is None and not forged.told('pr', 'create')


@pytest.mark.parametrize('typed, answer', [('yes', True), (' yes ', True), ('no', False), ('', False), ('y', False), ('YES', False), ('yes please', False)])
def test_only_yes_is_a_yes(monkeypatch, typed, answer):
    monkeypatch.setattr(sys, 'stdin', Keyboard(typed + '\n'))
    assert obsidian.agreed() is answer


@pytest.mark.parametrize('stdin', [None, io.StringIO('yes\n'), Keyboard('')], ids=['no input at all', 'a yes that nobody typed', 'a keyboard that says nothing'])
def test_without_a_keyboard_the_answer_is_no(monkeypatch, stdin):
    monkeypatch.setattr(sys, 'stdin', stdin)
    assert obsidian.agreed() is False


def test_command_runs_on_its_own_with_its_output_in_a_file(forged):
    """As make import runs it, from another folder, with accents and spaces in the names and with the output in a file, whose
    encoding, on Windows, is the system's: it lacks characters a note may have. A yes sent to it, which nobody typed, is a no."""
    name = 'O Código é Aberto ⸺ Não é?.md'.replace('?', '')
    put(forged.folder, name, written('o-codigo', 'A dash that few encodings have: ⸺.\n'))
    for script in ('ci', 'src'):
        git(forged.root, 'checkout', 'HEAD', '--', script)
    done = subprocess.run([sys.executable, os.path.join(forged.root, 'ci', 'obsidian.py')], cwd=forged.folder, input=b'yes\n', capture_output=True,  # noqa: S603 -- the importer
                          env={**os.environ, 'PYTHONUTF8': '0', 'PYTHONIOENCODING': 'cp1252'})
    said = done.stdout.decode('utf-8')
    assert done.returncode == 0, done.stderr.decode('utf-8', 'replace')
    assert '  added    src/articles/%s' % name in said and '+A dash that few encodings have: ⸺.' in said and 'the answer is no' in said
    assert forged.branch() is None


def test_phone_number_stops_the_import(forged, importer):
    shutil.copy(os.path.join(VAULT, 'To Publish', INDIA), forged.folder)
    said = importer()
    assert 'The import stopped: %s (line 15 of the file): there seems to be a phone number: +1 415 555 0100; one is never published' % INDIA in said
    assert forged.branch() is None


@pytest.mark.parametrize('name, text, message', [
    ('Lima.md', written('lima', 'One.\n\n==A highlight==.\n'), 'Article with a problem: src/articles/Lima.md: a highlight: ==A highlight== (line 16 of the file)'),
    ('Golf (1).md', written(SLUG), 'slug: %s is already the slug of src/articles/Golf (1).md' % SLUG),  # a conflict copy
    ('Lima.MD', written('lima'), 'src/articles/Lima.MD: src/articles/ holds only the articles'),
])
def test_what_the_build_refuses_stops_the_import(forged, importer, name, text, message):
    """One note of several: nothing is imported. The message is the build's, and its line is the line of the note."""
    put(forged.folder, name, text)
    said = importer()
    assert 'The import stopped: the build refuses it. ' in said and message in said, said
    assert forged.branch() is None


def test_build_that_runs_is_mains(forged, importer):
    """Not the one of the working folder: a rule that is on main and not here yet holds."""
    with open(os.path.join(helpers.REPO, 'ci', 'build.py'), encoding='utf-8') as f:
        forged.commit('Refuse everything', {'ci/build.py': f.read().replace("if __name__ == '__main__':\n", "if __name__ == '__main__':\n    sys.exit('a rule of main')\n")})
    assert 'The import stopped: the build refuses it. a rule of main' in importer()


def test_gh_is_checked_before_anything_is_read(forged, importer, monkeypatch):
    message = 'The import stopped: gh, which opens the pull request, is not installed or not signed in'
    monkeypatch.setattr(obsidian, 'read_vault', lambda folder: pytest.fail('the folder was read'))
    forged.state(signed=False)
    assert message in importer()
    forged.state(signed=True)
    monkeypatch.setattr(shutil, 'which', lambda name: None)
    assert message in importer()


@pytest.mark.parametrize('variable', ['GIT_AUTHOR_EMAIL', 'GIT_COMMITTER_EMAIL'])
def test_commit_with_an_address_of_its_own_is_refused(forged, importer, monkeypatch, variable):
    monkeypatch.setenv(variable, 'someone@example.org')
    assert 'The import stopped: the commit would publish the address someone@example.org: set the one GitHub gives for this' in importer()
    assert forged.branch() is None


@pytest.mark.parametrize('case', ['not set', 'not there', 'the vault itself'])
def test_folder_that_is_not_the_publishing_folder_is_refused(forged, importer, case):
    if case == 'not set':
        git(forged.root, 'config', '--unset', 'obsidian.folder')
        assert 'the publishing folder is not set. Say where it is, once, with: git config obsidian.folder "' in importer()
    elif case == 'not there':
        shutil.rmtree(forged.folder)
        assert 'the publishing folder is not there: %s; if it moved' % forged.folder in importer()
    else:
        git(forged.root, 'config', 'obsidian.folder', os.path.dirname(forged.folder))
        assert '%s is the vault itself, since it has .obsidian in it' % os.path.dirname(forged.folder) in importer()
    assert forged.branch() is None


def test_another_import_is_one_more_commit_and_a_note_taken_back_leaves(forged, importer, built):
    """Never forced: the commit before it is still under it. The pull request is the same. With nothing new, nothing is sent; and
    with every note taken back, the branch is as main is."""
    put(forged.folder, 'Lima.md', written('lima'))
    importer()
    first = forged.branch()
    assert 'Nothing has changed: the notes are as they are on https://github.com/forged/site/pull/7.' in importer() and forged.branch() == first
    put(forged.folder, 'Lima.md', written('lima', publish='false'))
    put(forged.folder, GOLF, get(forged.folder, GOLF) + b'\nOne more paragraph.\n')
    said = importer()
    second = forged.branch()
    assert git(forged.origin, 'log', '-1', '--format=%P|%s', second) == '%s|Import from Obsidian: %s' % (first, SLUG)
    assert 'src/articles/Lima.md' in forged.files(first) and 'src/articles/Lima.md' not in forged.files(second)
    assert '/en/articles/lima/' not in git(forged.origin, 'show', second + ':tests/published.txt')
    assert '  removed  src/articles/Lima.md' in said and 'One more commit in the pull request: ' in said and len(forged.told('pr', 'create')) == 1
    put(forged.folder, GOLF, written(SLUG, publish='false'))
    assert 'Every note was taken back, and the pull request has nothing left in it: close it.' in importer()
    assert forged.files(forged.branch()) == forged.files('main') and not git(forged.origin, 'diff', 'main', BRANCH)


def test_import_after_main_moved_on_brings_main_with_it(forged, importer, built):
    """Both are parents of the commit, so the pull request shows only what the vault has."""
    importer()
    first, moved = forged.branch(), forged.commit('Say something new', {'src/new.txt': 'New.\n'})
    assert 'Nothing has changed' in importer() and forged.branch() == first  # main alone is no reason for a commit
    put(forged.folder, GOLF, get(forged.folder, GOLF) + b'\nOne more paragraph.\n')
    importer()
    assert git(forged.origin, 'log', '-1', '--format=%P', BRANCH) == '%s %s' % (first, moved)
    assert forged.files(BRANCH) == forged.files('main') | {'src/articles/' + GOLF, 'src/articles/' + FIGURE}


def test_import_after_the_merge_starts_from_main(forged, importer, built):
    """GitHub deleted the branch, and the clone still remembers it. The notes as they are on main are nothing to import."""
    importer()
    forged.merge()
    assert 'Nothing has changed: the notes are as they are on main.' in importer() and forged.branch() is None
    put(forged.folder, GOLF, get(forged.folder, GOLF) + b'\nOne more paragraph.\n')
    importer()
    assert git(forged.origin, 'log', '-1', '--format=%P', BRANCH) == git(forged.origin, 'rev-parse', 'main') and len(forged.told('pr', 'create')) == 2


def test_import_that_stopped_before_the_pull_request_is_finished_by_the_next(forged, importer, built):
    """A pull request from a fork, whose branch may have the same name, is not the one of the import."""
    forged.state(fails=True)
    said = importer()
    pushed = forged.branch()
    assert 'The import stopped: the branch obsidian-import was pushed, and gh could not open its pull request: HTTP 502; run the command again' in said and pushed
    forged.state(fails=False, pulls=[{'url': 'https://github.com/someone/site/pull/8', 'isCrossRepository': True}])
    said = importer('no')  # the text is already there, with a yes: nothing more is asked
    assert 'which is on GitHub without its pull request. Opened: https://github.com/forged/site/pull/7' in said and forged.branch() == pushed


def test_commit_that_the_importer_did_not_make_stops_the_next_import(forged, importer, built):
    importer()
    made = forged.commit('Fix a typo', {'src/articles/' + GOLF: 'Another text.\n'}, parent=BRANCH, branch='obsidian-import')
    assert 'The import stopped: the branch obsidian-import has a commit that the importer did not make: %s Fix a typo' % made[:7] in importer()
    assert forged.branch() == made


def test_fix_that_only_the_repository_has_stops_the_import_until_it_is_in_the_note(forged, importer, built):
    """With the file of the note renamed in the repository too: the article is followed by its slug."""
    importer()
    forged.merge()
    note = get(forged.folder, GOLF).decode()
    fixed = note.replace('what an importer must leave behind', 'what an importer should leave behind')
    made = forged.commit('Say it better', {'src/articles/' + GOLF: None, 'src/articles/golf.md': fixed})
    put(forged.folder, GOLF, note + '\nOne more paragraph.\n')
    said = importer()
    assert 'The import stopped: %s: the article %s was changed in the repository, and the note does not have the change' % (GOLF, SLUG) in said
    assert '%s Say it better\n' % made[:7] in said and 'what an importer [-must-]{+should+} leave behind' in said and forged.branch() is None
    put(forged.folder, GOLF, fixed + '\nOne more paragraph.\n')
    assert 'The pull request, a draft: ' in importer()
    assert 'src/articles/golf.md' not in forged.files(BRANCH) and 'src/articles/' + GOLF in forged.files(BRANCH)


def test_published_article_renamed_only_in_its_capitals_is_renamed_in_git(forged, importer, built):
    """Where the system ignores case in names, as Windows does, git would keep the old name, and say nothing."""
    name = ARTICLE.capitalize() + '.md'
    put(forged.folder, name, git(forged.origin, 'show', 'main:src/articles/%s.md' % ARTICLE) + '\n')
    said = importer()
    assert '  renamed  src/articles/%s.md -> src/articles/%s' % (ARTICLE, name) in said, said
    articles_there = {file for file in forged.files(BRANCH) if ARTICLE in file.lower()}
    assert articles_there == {'src/articles/' + name}
    assert git(forged.origin, 'log', '-1', '--format=%s', BRANCH) == 'Import from Obsidian: %s, %s' % (ARTICLE, SLUG)
