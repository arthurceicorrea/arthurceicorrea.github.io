"""The forged site: the real build (ci/build.py, without the CVs) with the forged articles of tests/forged/articles/
and the forged projects of tests/projects.py, in a folder of its own. It never goes in _site/.

tests/conftest.py builds it for the tests (the forged_site fixture), and the W3C validator reads it too: make test,
make.ps1 test and the workflow build it into _forged/ first, since _site/ has no figure, footnote or block of code
and, with three pins or fewer, no control of the projects (roadmap, stage D, item 7). One recipe for both.

Usage: python tests/forged_site.py FOLDER
"""
import os
import pathlib
import subprocess
import sys
import tempfile

import helpers
import projects

FORGED = os.path.join(helpers.REPO, 'tests', 'forged', 'articles')
# The forged list of the pins: not in the order of the language files, and without the project "six".
PINNED = ('four', 'one', 'five', 'three', 'two')


def build_site(articles, out, *options):
    """Builds a site with the real build and the articles of another folder, without the CVs; options, more of the build's."""
    command = [sys.executable, os.path.join(helpers.REPO, 'ci', 'build.py'), '--articles', str(articles), '--out', str(out), '--no-cv', *options]
    built = subprocess.run(command, cwd=helpers.REPO, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)  # noqa: S603 -- the build, with fixed arguments
    assert built.returncode == 0, 'the build of %s stopped: %s' % (articles, built.stderr.strip())
    return out


def build(out, pinned=PINNED, work=None):
    """Builds the forged site in out, with these pins, in this order. The language files and the list of the pins are
    written in work, or in a temporary folder that is removed afterwards."""
    with tempfile.TemporaryDirectory() as temporary:
        folder = pathlib.Path(work or temporary)
        return build_site(FORGED, out, '--content', str(projects.content_folder(folder / 'content')),
                          '--pins', str(projects.pins_file(folder / 'pins.toml', pinned)))


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    out = os.path.abspath(argv[0])
    site = os.path.join(helpers.REPO, '_site')
    if os.path.commonpath([out, site]) == site:
        sys.exit('The forged site never goes in _site/, which is published: choose another folder.')
    build(out)
    print('Forged site built in %s.' % out)


if __name__ == '__main__':
    main(sys.argv[1:])
