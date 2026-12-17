"""The projects the site shows (ADR 19): reads the list of the pins, src/pins.toml, and puts the texts
of its projects in its order.

Used by ci/build.py. The list says which projects show and in what order, and nothing else; the texts
are in src/content/<language>.toml, each project under its repository's address, where ci/content.py
checks them, the projects that are not in the list included. It is read like any other file, without
network and without a token. Every problem raises ContentError, with a message that names the file and
the pin, or the repository; the build stops with it and publishes nothing. Nothing is repaired.

- The list (load): it exists, is valid TOML and is not empty. Each pin has the repository's address
  (REPOSITORY, in ci/content.py) and the number GitHub gives it, and nothing else is in the file: that
  it has no text is what lets a change of it reach the site without being read. No repository is there
  twice, by its address, in which GitHub ignores the capitals, or by its number.
- The texts (arrange): each pin has its texts, all of them (FIELDS), in the four languages.

The number is not used by the build: the workflow that writes the list recognises a renamed
repository by it.
"""
import tomllib

from content import CODES, FORM, REPOSITORY, ContentError

FILE = 'src/pins.toml'
KEYS = {'repository', 'number'}
# The texts of a project that the templates show (src/page.html, src/cv.html).
FIELDS = ('title', 'meta', 'summary', 'stack', 'problem', 'role')


def load(path):
    """The pins, in order, already checked: [{'repository': address, 'number': number}, ...]."""
    try:
        with open(path, 'rb') as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        raise ContentError('%s does not exist: it is the list of the projects the site shows' % FILE) from None
    except ValueError as error:  # not TOML, or not UTF-8
        raise ContentError('%s is not valid TOML: %s' % (FILE, error)) from None
    pins = data.get('pins')
    if not isinstance(pins, list) or not pins:
        raise ContentError('%s has no project: each one is a [[pins]] block, and the list is never empty' % FILE)
    problems = ['%s is not expected there' % key for key in data if key != 'pins']
    for i, pin in enumerate(pins, 1):
        if not isinstance(pin, dict) or set(pin) != KEYS:
            problems.append('pins[%d] should have repository and number, and nothing else, and is %r' % (i, pin))
            continue
        if not isinstance(pin['repository'], str) or not REPOSITORY.fullmatch(pin['repository']):
            problems.append('pins[%d]: repository = %r should be %s' % (i, pin['repository'], FORM))
        if type(pin['number']) is not int or pin['number'] < 1:  # type(): in Python, true is also an int
            problems.append('pins[%d]: number = %r should be a whole number above zero' % (i, pin['number']))
    if problems:
        raise ContentError('%s with a problem:\n  %s' % (FILE, '\n  '.join(problems)))
    for key, name in (('repository', str.casefold), ('number', int)):
        seen = {}
        for i, pin in enumerate(pins, 1):
            first = seen.setdefault(name(pin[key]), i)
            if first != i:
                problems.append('pins[%d] (%s) has the %s of pins[%d]' % (i, pin['repository'], key, first))
    if problems:
        raise ContentError('%s has a repository twice:\n  %s' % (FILE, '\n  '.join(problems)))
    return pins


def arrange(content, pins):
    """The texts of the four languages with projects as the list the templates show: the texts of each
    pin, in the order of the pins, with the repository's address in repo. Refuses a pin without its texts."""
    problems = []
    for address in (pin['repository'] for pin in pins):
        for code in CODES:
            found = content[code]['projects'].get(address)
            if found is None:
                problems.append('src/content/%s.toml has no texts for %s' % (code, address))
                continue
            absent = [field for field in FIELDS if not isinstance(found.get(field), str)]
            if absent:
                problems.append('src/content/%s.toml: the texts of %s have no %s' % (code, address, ', '.join(absent)))
    if problems:
        raise ContentError('A project in %s without its texts (each one has a table [projects."<address>"], with %s, in all four '
                           'languages):\n  %s' % (FILE, ', '.join(FIELDS), '\n  '.join(problems)))
    return {code: dict(content[code], projects=[dict(content[code]['projects'][pin['repository']], repo=pin['repository']) for pin in pins])
            for code in CODES}
