"""Projects made by the tests (ADR 19): their texts, in the four languages, and lists of the pins; and groups of
skills that link to them, or not.

Each text says which project, field and language it is, so a page that shows another one, or the same in
another language, is seen at once. They are added to a copy of the real language files, whose own projects
stay there: with a forged list, those are texts outside the list. So are the forged groups, after the real ones:
one used in one project, one in several, among them "six", which tests/forged_site.py does not pin, and one in none.
"""
import os
import shutil

import helpers

CONTENT = os.path.join(helpers.REPO, 'src', 'content')
# In the order of the language files.
NAMES = ('one', 'two', 'three', 'four', 'five', 'six')
FIELDS = ('title', 'meta', 'summary', 'stack', 'problem', 'role')
# The forged groups of skills, and the projects each was used in, in the order of its links: not that of the files.
GROUPS = {'one': ('one',), 'several': ('two', 'six', 'four'), 'none': ()}


def address(name):
    return 'https://github.com/forged-owner/project-%s' % name


def text(name, field, code):
    return 'Forged project %s, %s in %s.' % (name, field, code)


def table(name, code, leave_out=None):
    """The texts of a project, as a language file has them; leave_out, a field it does not have."""
    return '\n[projects."%s"]\n' % address(name) + ''.join(
        '%s = "%s"\n' % (field, text(name, field, code)) for field in FIELDS if field != leave_out)


def group_name(group, code):
    return 'Forged group %s in %s' % (group, code)


def group(name, code):
    """A forged group of skills, as a language file has it, after the real ones."""
    links = GROUPS[name]
    return '\n[[skills.groups]]\nname = "%s"\nitems = "Forged skills of group %s in %s."\n' % (group_name(name, code), name, code) + (
        'projects = [%s]\n' % ', '.join('"%s"' % address(project) for project in links) if links else '')


def content_folder(folder, added=None):
    """A copy of src/content/ in folder, with the forged projects and groups, or with what added(code) returns, at the end of each file."""
    shutil.copytree(CONTENT, folder)
    for code in helpers.CODES:
        with open(os.path.join(folder, code + '.toml'), 'a', encoding='utf-8', newline='\n') as f:
            f.write(added(code) if added else ''.join(table(name, code) for name in NAMES) + ''.join(group(name, code) for name in GROUPS))
    return folder


def pins_file(path, names):
    """A list of the pins with these projects, in this order."""
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join('[[pins]]\nrepository = "%s"\nnumber = %d\n' % (address(name), 1 + NAMES.index(name)) for name in names))
    return path
