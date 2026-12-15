"""The recipe of the fonts in static/fonts/ and src/fonts/: where each one comes from, and how to make it again.

FONTS has one row for each font file in the repository, with its original, what is done to it and the
SHA-256 of the file. Two are copies of the original; the other five are cut from a variable font: one
weight, the characters in CHARACTERS that the original has, and all its OpenType features. This script
downloads the originals (SOURCES, each pinned by its commit and its SHA-256), makes every file again in
memory, and compares it with the one in the repository, byte for byte. It never writes in
the repository: to replace a font, change its row, keep what it makes with --keep, and copy the file.

It runs by hand, not in the pipeline, since it needs the network and a library the site does not use.
tests/test_content.py checks on every pull request that each font file has its row and its SHA-256.

What is known, and what is not. The steps below give today's files byte for byte (checked on
2026-12-15, with the versions in the usage), and the commits that added the semibold and the CV's
typeface say where they came from (1323523 and d2dfbb4). Not recorded, so unknown: the commands and
the version of fontTools that made the five files; the commits their originals were downloaded from
(the ones in SOURCES have the same files); and why these characters, and not others, were chosen.

All the fonts are under the SIL Open Font License 1.1, whose text is beside them (OFL-*.txt).

Usage, from the repository root, with fontTools in an environment of its own, outside the repository:
  python -m venv FOLDER
  FOLDER/bin/python -m pip install fonttools==4.69.1 brotli==1.2.1      (on Windows, FOLDER\\Scripts\\python)
  FOLDER/bin/python ci/fonts.py [--keep ANOTHER_FOLDER]
(exits with an error if a file cannot be made again exactly as it is)
"""
import argparse
import datetime
import hashlib
import io
import os
import sys
import types
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOGLE = 'https://raw.githubusercontent.com/google/fonts/'
ATKINSON = 'https://raw.githubusercontent.com/googlefonts/atkinson-hyperlegible-next/7925f50f649b3813257faf2f4c0b381011f434f1/fonts/webfonts/'

# The originals: the address, with the commit, and the SHA-256 of the file.
SOURCES = {
    'Cinzel 2.000, variable': (
        GOOGLE + '45071f07c63e863a539442ef3562b71ab1f147a6/ofl/cinzel/Cinzel%5Bwght%5D.ttf',
        'f4d83d34d1f6c741193e4acf4b3dff9531e5a67b6aa65228d00a7db72a4e0f34'),
    'EB Garamond 1.003, variable': (
        GOOGLE + 'f8c1d3d6cc75e30d77130bdcbfbff27e3b6233fe/ofl/ebgaramond/EBGaramond%5Bwght%5D.ttf',
        'ef9512f92f6d579e5dc75af59a5a4b1b8b47d2eda89e00b954d44520e5369027'),
    'EB Garamond Italic 1.003, variable': (
        GOOGLE + 'f8c1d3d6cc75e30d77130bdcbfbff27e3b6233fe/ofl/ebgaramond/EBGaramond-Italic%5Bwght%5D.ttf',
        'bba2c4499c93c9612b90b9825d32b07da52fce2fe57562a1eb6b833553f93c4e'),
    'Atkinson Hyperlegible Next Regular': (
        ATKINSON + 'AtkinsonHyperlegibleNext-Regular.woff2',
        '378aea0f5c1d179f4e0b5382c06bfc87571b98cfcc4fd1352bc979e2e2259c54'),
    'Atkinson Hyperlegible Next SemiBold': (
        ATKINSON + 'AtkinsonHyperlegibleNext-SemiBold.woff2',
        '4ab00275cc496a478fce7baafe89ed44af875acf57655dfd1183ff22bd23829a'),
}

# The characters of the five cut fonts, of which each one has those its original has (in hexadecimal).
CHARACTERS = '0-17F 2BB-2BC 2C6 2DA 2DC 300-301 303 308 2000-206F 20AC 2122 2191 2193 2212 2215 FEFF FFFD'


def copy(file, source, sha256):
    return types.SimpleNamespace(file=file, source=source, sha256=sha256, weight=None)


def cut(file, source, weight, saved, sha256, renamed=False):
    """One weight of a variable font. renamed: the names inside the font, and the table that describes its family
    (STAT), say the weight, and the hinting is left out; without it, the names stay the original's, the table is
    left out and the hinting stays. saved: the second the file was saved, which is written inside it."""
    return types.SimpleNamespace(file=file, source=source, sha256=sha256, weight=weight, saved=saved, renamed=renamed)


FONTS = [
    cut('static/fonts/cinzel-400.woff2', 'Cinzel 2.000, variable', 400, '2026-11-16T06:12:22Z',
        '268d1f7a7aff5b6e28be381d774262c74bacb143ee075676695cc87267487d68'),
    cut('static/fonts/cinzel-500.woff2', 'Cinzel 2.000, variable', 500, '2026-11-16T06:12:23Z',
        'fda5923d6049c020ade32c5583e4f96199b98e21852889d3540c2be616e47302'),
    cut('static/fonts/eb-garamond-400.woff2', 'EB Garamond 1.003, variable', 400, '2026-11-16T06:12:25Z',
        '1d3d70a46e374292689dca4b75bd9eb806b34de160fd4976c323edd9a648270f'),
    cut('static/fonts/eb-garamond-400-italic.woff2', 'EB Garamond Italic 1.003, variable', 400, '2026-11-16T06:12:26Z',
        '961106701063db889139bab90c1cc70530e6cfe4a53d0ff506f58a1666205407'),
    cut('static/fonts/eb-garamond-600.woff2', 'EB Garamond 1.003, variable', 600, '2026-11-28T00:01:38Z',
        'd5cc89398859d4454c24559138c3034669fd7c924788da711fac63189e11a04f', renamed=True),
    copy('src/fonts/atkinson-hyperlegible-next-400.woff2', 'Atkinson Hyperlegible Next Regular',
         '378aea0f5c1d179f4e0b5382c06bfc87571b98cfcc4fd1352bc979e2e2259c54'),
    copy('src/fonts/atkinson-hyperlegible-next-600.woff2', 'Atkinson Hyperlegible Next SemiBold',
         '4ab00275cc496a478fce7baafe89ed44af875acf57655dfd1183ff22bd23829a'),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def code_points():
    points = set()
    for part in CHARACTERS.split():
        first, _, last = part.partition('-')
        points |= set(range(int(first, 16), int(last or first, 16) + 1))
    return points


def download(name):
    url, sha256 = SOURCES[name]
    with urllib.request.urlopen(url, timeout=60) as answer:  # noqa: S310 -- an https address, written above
        data = answer.read()
    if digest(data) != sha256:
        sys.exit('%s: the file at %s is not the one this recipe was written for (SHA-256 %s)' % (name, url, digest(data)))
    return data


def make(row, original):
    """The bytes of the font that row describes, made from its original."""
    if row.weight is None:
        return original
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    font = instantiateVariableFont(TTFont(io.BytesIO(original)), {'wght': row.weight}, updateFontNames=row.renamed)
    if not row.renamed:
        del font['STAT']
    subsetter = Subsetter(Options(layout_features=['*'], name_IDs=['*'], notdef_outline=True, hinting=not row.renamed))
    subsetter.populate(unicodes=code_points())
    subsetter.subset(font)
    saved = datetime.datetime.fromisoformat(row.saved)
    os.environ['SOURCE_DATE_EPOCH'] = str(int(saved.timestamp()))  # fontTools writes this time in the file, and not today's
    font.flavor = 'woff2'
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def differences(ours, made):
    """The parts of the font (its tables) that are not the same in the two files."""
    from fontTools.ttLib import TTFont
    a, b = (TTFont(io.BytesIO(data)).reader for data in (ours, made))
    return [tag for tag in sorted(set(a.keys()) | set(b.keys())) if tag not in a or tag not in b or a[tag] != b[tag]]


def main():
    parser = argparse.ArgumentParser(description='Makes the fonts of the site again, and compares them with the ones in the repository.')
    parser.add_argument('--keep', metavar='FOLDER', help='a folder, outside the repository, where the fonts made are kept')
    keep = parser.parse_args().keep
    if keep and (os.path.normcase(os.path.realpath(keep)) + os.sep).startswith(os.path.normcase(os.path.realpath(ROOT)) + os.sep):
        sys.exit('--keep: this script does not write in the repository; choose a folder outside it')
    try:
        import brotli  # noqa: F401 -- fontTools needs it to write WOFF2
        import fontTools
    except ImportError as missing:
        sys.exit('%s: see the usage at the top of ci/fonts.py' % missing)
    print('fontTools %s\n' % fontTools.version)
    originals = {name: download(name) for name in dict.fromkeys(row.source for row in FONTS)}
    different = 0
    for row in FONTS:
        made = make(row, originals[row.source])
        if keep:
            os.makedirs(keep, exist_ok=True)
            with open(os.path.join(keep, os.path.basename(row.file)), 'wb') as f:
                f.write(made)
        with open(os.path.join(ROOT, row.file), 'rb') as f:
            ours = f.read()
        same = made == ours
        different += not same
        what = 'a copy' if row.weight is None else 'weight %d' % row.weight
        print('%s %s: %s of %s' % ('identical' if same else 'DIFFERENT', row.file, what, row.source))
        if not same:
            print('          what differs: %s' % (', '.join(differences(ours, made)) or 'only how the file is compressed'))
    print('\n%d of %d fonts made again byte for byte.' % (len(FONTS) - different, len(FONTS)))
    return 1 if different else 0


if __name__ == '__main__':
    sys.exit(main())
