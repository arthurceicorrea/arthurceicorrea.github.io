"""The importer: brings the notes marked to be published from Obsidian, and opens the pull request (ADR 17).

Run on the owner's machine, with make import or .\\make.ps1 import. It reads one folder of the vault, the
publishing folder, whose path is in git's local configuration, never in a file of the repository:

    git config obsidian.folder "<the path of the folder>"

It has two parts, tested apart (tests/test_obsidian.py).

The files. read_vault() lists the folder once, without its subfolders, and reads each note once; the ones
with publish: true, and the images they show, are what is imported. write() puts them, as they are, in
a src/articles/: a note takes the place of the file with its slug, whatever that file's name was; an image
that no article shows any more is removed; and the address of a new article goes in tests/published.txt.
An article is never removed. A note without publish: true stops nothing, and is only counted: the
terminal names a file only if it is marked, if nothing tells whether it is, or if it is a link.

The pull request. run() does, in order: checks that gh is signed in and that the commits carry GitHub's
noreply address; fetches main and the branch of the imports, BRANCH; reads the folder; looks for a change
that only the repository has (undone); writes the files in a temporary git worktree of main, and runs that
worktree's own build there; looks for phone numbers; shows the files and the whole difference; and waits for
the answer yes, typed at the keyboard. Only then it commits, pushes and opens the pull request, as a draft.
The working folder is neither read nor changed, and the worktree is always removed.

While the pull request is open, another import is one more commit on its branch, never forced: the files of
that commit are main's and the vault's, so a note taken back leaves the pull request too. If main moved on
and the branch does not have it, the commit is a merge of both.

It refuses and never repairs (ADR 16), and one refusal stops the whole import. What a note may have is
decided by the build alone. What is refused here is what the build cannot see:

- the folder: not configured, not there, or the vault itself, which has .obsidian in it;
- a file in it: a link; one that the sync has not downloaded; a note that nothing tells whether is to be
  published, since its header cannot be read; or a folder that changes while it is read;
- an image that is not in the folder: the rest of the vault is private, and is not searched;
- what would undo what is published: a note whose file, in the repository, is another article; an image that
  would replace the one another article shows; and a change to the article that only the repository has;
- a phone number in a name, in a note or in a page built from them (ci/personal_data.py);
- a commit, in the branch of the imports, that the importer did not make.

What it does not see: a fix made in the repository and copied only in part into the note, or one that changes
nothing but spaces; a change made in the repository to an image; and a note that the sync cut in half. The
difference, shown before the yes, has all of them.

Usage: python ci/obsidian.py   (from any folder; it has no options)
"""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from html import unescape

import yaml

from articles import FOLDER
from body import IMAGE
from header import FENCE, SLUG, ArticleError, checked, split, text_of
from parser import markdown
from personal_data import phones

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = 'refs/remotes/origin/main'
BRANCH = 'obsidian-import'
TIP = 'refs/remotes/origin/' + BRANCH
ARTICLES = 'src/articles'
PUBLISHED = 'tests/published.txt'
NOREPLY = '@users.noreply.github.com>'
# How the subject of an import's commit starts: the only mark that tells it from a change made in the repository.
SUBJECT = 'Import from Obsidian'
# The file attributes by which Windows says that a file is in the cloud and not on the disk: offline, and the
# two that fetch it when it is opened or read.
NOT_HERE = 0x1000 | 0x40000 | 0x400000
WORDS = {'A': 'added', 'M': 'changed', 'D': 'removed', 'R': 'renamed', 'T': 'changed'}
# The pull request names no note: it stays true when a later import takes one back.
BODY = """Notes marked `publish: true`, brought from Obsidian by `ci/obsidian.py` (ADR 17). Each commit names the files it changed.

The build of `main` accepts them, and the detector found no phone number. What no check can say is whether a text is true, and fair to the people it names: that is for the reading of this pull request (ADR 16).

To change a text, change the note in Obsidian and run the command again: it adds a commit here. The importer does not go on over a commit made by hand on this branch.
"""


class Refused(Exception):
    """A reason to stop the import. Nothing was sent, unless the message says so."""


# ---------- the files ----------

def is_link(path):
    """A symbolic link or, on Windows, a junction."""
    return os.path.islink(path) or os.path.isjunction(path)


def attributes(path):
    """The attributes Windows keeps of a file, read without opening it; 0 on other systems."""
    return getattr(os.lstat(path), 'st_file_attributes', 0)


def listing(folder):
    """The names in a folder, each with its size and the time of its last change; a subfolder, with neither."""
    found = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        stat = os.lstat(path)
        found[name] = None if os.path.isdir(path) else (stat.st_size, stat.st_mtime_ns)
    return found


def read_file(folder, name):
    path = os.path.join(folder, name)
    if attributes(path) & NOT_HERE:
        raise Refused('%s: the file is in the cloud and not on this computer: make the folder available offline, wait for the sync and run '
                      'the command again' % name)
    try:
        with open(path, 'rb') as f:
            return f.read()
    except PermissionError as error:
        raise Refused('%s: the file could not be read (%s): another program may have it open; close it, or wait for the sync, and run the command again'
                      % (name, error.strerror)) from None


def values(text, field, where):
    """What YAML reads as the value of a field of the header, each time it is written. The other fields are not
    read, since what they have is for the build to judge, and only in a note that is to be published."""
    try:
        loader = yaml.SafeLoader(split(text, where)[0])
        table = loader.get_single_node()
        pairs = table.value if isinstance(table, yaml.MappingNode) else []
        return [loader.construct_object(value, deep=True) for key, value in pairs if isinstance(key, yaml.ScalarNode) and key.value == field]
    except (yaml.YAMLError, ValueError) as error:  # ValueError: a day that does not exist
        mark = getattr(error, 'problem_mark', None)
        raise Refused('%s: YAML cannot read its header%s: %s; nothing tells whether the note is to be published, so nothing is imported: correct it'
                      % (where, ' (line %d of the file)' % (mark.line + 2) if mark else '', getattr(error, 'problem', None) or error)) from None


def marked(text, where):
    """Whether a note has publish: true. Without a header, without the field, or with it false or empty, as Obsidian
    writes a box that is not ticked, it stays out. Any other value stops the import, with the build's message."""
    if text.split('\n', 1)[0].strip() != FENCE:
        return False
    return any([checked(value, 'publish', where, 'true or false') for value in values(text, 'publish', where) if value not in (None, '')])


def note(name, data, where=None):
    """A note, or an article of the repository: the name and the bytes of its file, its text, its slug (None if the
    header has no text there, which the build refuses) and the names of the images it shows."""
    where = where or name
    text = text_of(data, where).lstrip('\ufeff')  # a mark some editors write before the text: the build refuses it, in data
    slugs = [value for value in values(text, 'slug', where) if isinstance(value, str)]
    sources = [child.attrGet('src') for token in markdown('').parse(split(text, where)[1], {}) for child in token.children or [] if child.type == 'image']
    return types.SimpleNamespace(name=name, data=data, text=text, slug=slugs[-1] if slugs else None, shows={src for src in sources if IMAGE.fullmatch(src)})


def read_vault(folder):
    """What the publishing folder has to import: notes, the ones with publish: true; images, the bytes of each image
    they show, by its name; and out, how many notes stay out."""
    found = types.SimpleNamespace(notes=[], images={}, out=0)
    try:
        before = listing(folder)
        for name in before:
            if is_link(os.path.join(folder, name)):
                raise Refused('%s: a link in the publishing folder; it leads to a file or a folder kept elsewhere, and is not followed: put the '
                              'file itself there, or take the link out' % name)
        for name in before:
            if before[name] and name.lower().endswith('.md'):  # .MD too: the build says what is wrong with the name
                data = read_file(folder, name)
                if marked(text_of(data, name).lstrip('\ufeff'), name):
                    found.notes.append(note(name, data))
                else:
                    found.out += 1
        for one in found.notes:
            for name in sorted(one.shows - set(found.images)):
                if not before.get(name):  # compared as text: Windows would find it under another capital
                    raise Refused('%s: image %s: there is no file with that name in the publishing folder, the only one that is read; the rest of '
                                  'the vault is not searched: put the image beside the note' % (one.name, name))
                found.images[name] = read_file(folder, name)
        after = listing(folder)
    except FileNotFoundError:
        after = before = None
    if before is None or after != before:
        raise Refused('the publishing folder changed while it was read: wait for the sync to finish and run the command again')
    return found


def articles_in(folder):
    """The articles in a src/articles/, as note() reads them."""
    found = []
    for name in sorted(os.listdir(folder)):
        if name.endswith('.md'):
            with open(os.path.join(folder, name), 'rb') as f:
                found.append(note(name, f.read(), '%s/%s' % (ARTICLES, name)))
    return found


def write(vault, folder, published):
    """Writes the notes and their images into folder, a src/articles/, and the addresses of the new articles at
    the end of the file published."""
    slugs = {one.slug for one in vault.notes}
    others = []  # the articles that this import does not bring
    for old in articles_in(folder):
        if old.slug in slugs:
            os.remove(os.path.join(folder, old.name))  # the note may have another name now, if only in its capitals
        else:
            others.append(old)
    for name, data in vault.images.items():
        path = os.path.join(folder, name)
        shown = [old.slug for old in others if name in old.shows]
        if shown and os.path.isfile(path) and read_file(folder, name) != data:
            raise Refused('%s: another image with this name is already published, in the article %s, and would be replaced there: rename the one '
                          'in the vault' % (name, shown[0]))
        with open(path, 'wb') as f:
            f.write(data)
    for one in vault.notes:
        path = os.path.join(folder, one.name)
        taken = [old.slug for old in others if os.path.isfile(path) and os.path.samefile(path, os.path.join(folder, old.name))]
        if taken and one.slug:
            raise Refused('%s: its slug is %s, and the file with this name in the repository is the article %s, whose published address would '
                          'disappear: write slug: %s again; or, if this is another article, rename the note' % (one.name, one.slug, taken[0], taken[0]))
        with open(path, 'wb') as f:
            f.write(one.data)
    shown = set().union(*(one.shows for one in others + vault.notes))
    for name in os.listdir(folder):
        if IMAGE.fullmatch(name) and name not in shown:
            os.remove(os.path.join(folder, name))
    with open(published, encoding='utf-8') as f:
        lines = f.read().splitlines()
    addresses = ['/%s%s/' % (FOLDER, one.slug) for one in vault.notes if SLUG.fullmatch(one.slug or '')]
    new = [address for address in dict.fromkeys(addresses) if address not in lines]
    if new:
        with open(published, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines + new) + '\n')


def refuse_phones(vault, site):
    """Looks for a phone number in the names of the files, in the notes as they are written, where there may be more
    than the page shows, and in the pages built from them, with the tags and without."""
    texts = [('the name of the file', name) for name in [one.name for one in vault.notes] + list(vault.images)]
    texts += [(one.name, one.text) for one in vault.notes]
    for folder, _, names in os.walk(site):
        for name in sorted(names):
            if name.endswith(('.html', '.xml')):
                path = os.path.join(folder, name)
                with open(path, encoding='utf-8') as f:
                    page = f.read()
                texts.append(('the page /' + os.path.relpath(path, site).replace(os.sep, '/'), page + '\n' + re.sub(r'<[^>]+>', ' ', unescape(page))))
    for where, text in texts:
        found = phones(text)
        if found:
            line = ' (line %d of the file)' % (text.count('\n', 0, text.index(found[0])) + 1) if where.endswith('.md') else ''
            raise Refused('%s%s: there seems to be a phone number: %s; one is never published: take it out' % (where, line, found[0]))


# ---------- what only the repository has ----------

def is_import(subject):
    return subject == SUBJECT or subject.startswith(SUBJECT + ': ')


def versions(root, base, slugs):
    """Each version of these articles in the history of main, by slug, newest first: the commit that made it, that
    commit's subject, the name git gives to the content (blob) and the text. An article is followed by
    its slug, whatever its file was called. Of a merge, only what it has and neither side had counts (-c)."""
    made, commit, subject = [], None, None
    log = git(root, 'log', '--topo-order', '-c', '--raw', '--no-renames', '--no-abbrev', '--format=%x01%H%x09%s', base, '--', ARTICLES)
    for line in log.splitlines():
        if line.startswith('\x01'):
            commit, subject = line[1:].split('\t', 1)
        elif line.startswith(':'):
            meta, name = line.split('\t', 1)
            parents = len(meta) - len(meta.lstrip(':'))
            blob = meta.split()[2 * parents + 1]  # after the modes, one more than the parents, and the blob of each parent
            if name.strip('"').endswith('.md') and blob.strip('0'):
                made.append((commit, subject, blob))
    blobs = sorted({blob for _, _, blob in made})
    read, texts = git(root, 'cat-file', '--batch', data='\n'.join(blobs).encode(), raw=True), {}
    for blob in blobs:  # for each: its name, the word blob and its size, on a line; the content; a line break
        head, _, read = read.partition(b'\n')
        size = int(head.split()[2])
        texts[blob], read = read_version(read[:size]), read[size + 1:]
    found = {slug: [] for slug in slugs}
    for commit, subject, blob in made:
        slug, text = texts[blob]
        if slug in found:
            found[slug].append(types.SimpleNamespace(commit=commit, subject=subject, blob=blob, text=text))
    return found


def read_version(data):
    """The slug and the text of an article as it was; the slug is None in one from before the header was YAML."""
    try:
        old = note('an old version', data)
        return old.slug, old.text
    except (Refused, ArticleError):
        return None, ''


def distance(a, b):
    """How many words would have to be taken out or put in to turn one list of words into the other."""
    same = difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
    return len(a) + len(b) - 2 * sum(block.size for block in same)


def undone(text, history):
    """The changes that importing this text would undo without a word, each as the version it made and the one
    before it. The text was written from the version it is closest to, word by word; what came after that one, and
    not from an import, is not in the note."""
    far = [distance(text.split(), version.text.split()) for version in history]
    closest = far.index(min(far)) if far else 0  # of two as close, the newest
    return [(history[i], history[i + 1]) for i in range(closest) if not is_import(history[i].subject)]


def refuse_undone(root, base, notes):
    history = versions(root, base, {one.slug for one in notes})
    for one in notes:
        lost = undone(one.text, history[one.slug])
        if lost:
            shown = ''
            for new, old in lost:
                change = git(root, 'diff', '--word-diff=plain', '-U0', old.blob, new.blob)
                shown += '\n%s %s\n%s' % (new.commit[:7], new.subject, '\n'.join(line for line in change.splitlines()[4:] if not line.startswith('@@')))
            raise Refused('%s: the article %s was changed in the repository, and the note does not have the change: the import would undo it. Copy it '
                          'into the note, and run the command again; [-…-] is what was taken out, and {+…+} what was put in:\n%s' % (one.name, one.slug, shown))


# ---------- the pull request ----------

def call(command, folder, data=b'', env=None):
    """Runs a command without a keyboard. Bytes in and out: as text, Windows would change the line breaks."""
    return subprocess.run(command, cwd=folder, input=data, capture_output=True, env=env)  # noqa: S603 -- git, gh and the build, with the importer's own arguments


def said(done):
    return done.stderr.decode('utf-8', 'replace').strip()


def git(root, *args, data=b'', raw=False):
    done = call(['git', '-c', 'core.quotepath=false', '-c', 'color.ui=never', *args], root, data)
    if done.returncode:
        raise Refused('git %s stopped: %s' % (args[0], said(done)))
    return done.stdout if raw else done.stdout.decode('utf-8', 'replace')


def gh(root, *args, data=b''):
    return call([shutil.which('gh') or 'gh', *args], root, data)


def check_tools(root):
    """Before anything else: an import that could not be finished is not started."""
    if not shutil.which('gh') or gh(root, 'auth', 'status').returncode:
        raise Refused('gh, which opens the pull request, is not installed or not signed in: install it from https://cli.github.com/ and run gh auth login')
    for who in ('GIT_AUTHOR_IDENT', 'GIT_COMMITTER_IDENT'):
        identity = git(root, 'var', who)
        if NOREPLY not in identity:
            raise Refused('the commit would publish the address %s: set the one GitHub gives for this, git config user.email "…%s"'
                          % (re.search(r'<(.*)>', identity).group(1), NOREPLY[:-1]))


def publishing_folder(root):
    done = call(['git', 'config', '--local', '--path', '--get', 'obsidian.folder'], root)
    folder = done.stdout.decode('utf-8', 'replace').rstrip('\r\n')
    if done.returncode or not folder:
        raise Refused('the publishing folder is not set. Say where it is, once, with: git config obsidian.folder "<the path of the folder>"; it stays '
                      'in the configuration of git on this computer, which is never published')
    if not os.path.isdir(folder):
        raise Refused('the publishing folder is not there: %s; if it moved, say where it is: git config obsidian.folder "<the path of the folder>"' % folder)
    if os.path.lexists(os.path.join(folder, '.obsidian')):
        raise Refused('%s is the vault itself, since it has .obsidian in it, and the rest of the vault is private: set obsidian.folder to the '
                      'publishing folder, inside it' % folder)
    return folder


def fetch(root):
    """Brings main and the branch of the imports. Returns the commit main is at and the one the branch is at, or None
    if it has nothing that main does not: commits, since another fetch may move the names while this import runs. The * lets the branch not exist, and --prune then forgets it: GitHub deletes it when its pull request is merged."""
    git(root, 'fetch', '--quiet', '--no-tags', '--prune', 'origin', '+refs/heads/main:' + MAIN, '+refs/heads/%s*:%s*' % (BRANCH, TIP))
    base = git(root, 'rev-parse', MAIN).strip()
    if call(['git', 'rev-parse', '--verify', '--quiet', TIP], root).returncode:
        return base, None
    tip = git(root, 'rev-parse', TIP).strip()
    commits = [line.split('\t', 1) for line in git(root, 'log', '--format=%h%x09%s', '%s..%s' % (base, tip)).splitlines()]
    for commit, subject in commits:
        if not is_import(subject):
            raise Refused('the branch %s has a commit that the importer did not make: %s %s; what it changed is not in the vault, and the import would '
                          'undo it: copy the change into the note, merge the pull request, and run the command again' % (BRANCH, commit, subject))
    return base, tip if commits else None


def build(folder):
    """The build of main, on main with the notes in it: the rules of what may be published are all there."""
    done = call([sys.executable, os.path.join('ci', 'build.py'), '--no-cv'], folder, env={**os.environ, 'PYTHONUTF8': '1'})
    if done.returncode:
        message = said(done)
        raise Refused('the build refuses it. %s' % (message.splitlines()[-1] if 'Traceback' in message else message))


def tree_with(root, base, vault):
    """What main would be with the import in it, as git's tree: made, built and checked in a worktree of its own,
    which is always removed."""
    folder = os.path.join(tempfile.mkdtemp(prefix='import-'), 'main')
    try:
        git(root, 'worktree', 'add', '--detach', '--quiet', folder, base)
        write(vault, os.path.join(folder, ARTICLES), os.path.join(folder, PUBLISHED))
        build(folder)
        refuse_phones(vault, os.path.join(folder, '_site'))
        # The folder is taken out of git's index and read again: where the system ignores case in names, git would
        # keep the old name of a note renamed only in its capitals. --force: an ignored name is no reason to leave a note out.
        git(folder, 'rm', '-r', '--cached', '--quiet', ARTICLES)
        git(folder, '-c', 'core.safecrlf=false', 'add', '--force', ARTICLES, PUBLISHED)
        return git(folder, 'write-tree').strip()
    finally:
        call(['git', 'worktree', 'remove', '--force', folder], root)
        shutil.rmtree(os.path.dirname(folder), ignore_errors=True)


def changes(root, old, new):
    """The files an import may change that are different in two trees: (what happened to it, its name)."""
    parts = git(root, 'diff', '--name-status', '-z', '-M', old, new, '--', ARTICLES, PUBLISHED).split('\0')[:-1]
    found = []
    while parts:
        status = parts.pop(0)[0]
        name = parts.pop(0)
        found.append((WORDS[status], '%s -> %s' % (name, parts.pop(0)) if status == 'R' else name))
    return found


def listed(files):
    return '\n'.join('  %-8s %s' % pair for pair in files)


def agreed():
    """Whether yes was typed at the keyboard. Anything else is a no, and so is a run without one."""
    if not sys.stdin or not sys.stdin.isatty():
        print('There is no keyboard to answer at, so the answer is no.')
        return False
    try:
        return input('Publish this to GitHub, where anyone can read it, and open the pull request? Type yes: ').strip() == 'yes'
    except (EOFError, KeyboardInterrupt):
        return False


def open_pull(root):
    """The address of the open pull request of the branch, or None. One from a fork, which may have a branch with the same
    name, is not it."""
    done = gh(root, 'pr', 'list', '--head', BRANCH, '--base', 'main', '--state', 'open', '--json', 'url,isCrossRepository')
    if done.returncode:
        raise Refused('gh could not say whether the pull request is open: %s' % said(done))
    return next((pull['url'] for pull in json.loads(done.stdout) if not pull['isCrossRepository']), None)


def create_pull(root):
    done = gh(root, 'pr', 'create', '--draft', '--base', 'main', '--head', BRANCH, '--title', SUBJECT, '--body-file', '-', data=BODY.encode())
    if done.returncode:
        raise Refused('the branch %s was pushed, and gh could not open its pull request: %s; run the command again, and it will only open it'
                      % (BRANCH, said(done)))
    return done.stdout.decode('utf-8', 'replace').strip()


def propose(root, base, tip, tree, notes):
    """Shows what the import changes, asks, and sends it. base and tip: as in fetch; tree: as in tree_with."""
    whole, now, pull = changes(root, base, tree), changes(root, tip or base, tree), open_pull(root)
    if not now:
        if tip and whole and not pull:  # an import that pushed, with a yes, and stopped before the pull request
            print('Nothing has changed since the last import, which is on GitHub without its pull request. Opened: %s' % create_pull(root))
        else:
            print('Nothing has changed: the notes are as they are on %s.' % (pull or 'main'))
        return
    print('\nThe difference from main:\n\n%s' % git(root, 'diff', '-M', base, tree))
    print('The files, compared with main:\n%s' % (listed(whole) or '  none'))
    if tip:
        print('What this import changes in the branch that is already on GitHub:\n%s' % listed(now))
    print()
    if not agreed():
        print('Nothing was sent: no commit, no push and no pull request.')
        return
    files = {name.split(' -> ')[-1] for _, name in now}
    slugs = [one.slug for one in notes if '%s/%s' % (ARTICLES, one.name) in files]
    message = '%s%s\n\n%s\n' % (SUBJECT, ': ' + ', '.join(slugs) if slugs else '', '\n'.join('- %s: %s' % pair for pair in now))
    parents = [tip or base]
    if tip and call(['git', 'merge-base', '--is-ancestor', base, tip], root).returncode:
        parents.append(base)
    commit = git(root, 'commit-tree', tree, *(part for parent in parents for part in ('-p', parent)), data=message.encode()).strip()
    git(root, 'push', '--quiet', 'origin', '%s:refs/heads/%s' % (commit, BRANCH))
    if not whole:
        print('Every note was taken back, and the pull request has nothing left in it: close it. What was pushed before stays in its history.')
    elif pull:
        print('One more commit in the pull request: %s' % pull)
    else:
        print('The pull request, a draft: %s' % create_pull(root))


def run(root):
    check_tools(root)
    folder = publishing_folder(root)
    base, tip = fetch(root)
    vault = read_vault(folder)
    print('To be published: %d. Without publish: true, and left out: %d.' % (len(vault.notes), vault.out))
    refuse_undone(root, base, vault.notes)
    propose(root, base, tip, tree_with(root, base, vault), vault.notes)


def main(root=ROOT):
    for stream in (sys.stdout, sys.stderr):  # on Windows, a file takes the system's encoding, which lacks characters a note may have
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    try:
        run(root)
    except (Refused, ArticleError) as error:
        sys.exit('The import stopped: %s' % error)


if __name__ == '__main__':
    main()
