"""Functions the tests use to read the site built by ci/build.py.

ROOT is the site's folder; tests/conftest.py sets it from the --site option (default: _site).
The pages are read and parsed only once and kept (lru_cache).
"""
import functools
import json
import os
import re
from html.parser import HTMLParser

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(REPO, '_site')  # replaced by tests/conftest.py according to --site

CODES = {'pt': 'pt-BR', 'en': 'en', 'es': 'es', 'it': 'it'}
LANGS = tuple(CODES.values())
LOCALES = {'pt': 'pt_BR', 'en': 'en_US', 'es': 'es_ES', 'it': 'it_IT'}
# Gratiarum actio page: the same address in all four languages (/pt/gratiarum-actio/...).
GRATIARUM = 'gratiarum-actio/'
LANGUAGE_PAGES = {'%s/index.html' % code: (code, tag) for code, tag in CODES.items()}
GRATIARUM_PAGES = {'%s/%sindex.html' % (code, GRATIARUM): (code, tag) for code, tag in CODES.items()}
# Privacy page: the address is translated. Written here again, and not read from the language
# files, so the tests do not agree with the build by construction.
PRIVACY = {'pt': 'privacidade/', 'en': 'privacy/', 'es': 'privacidad/', 'it': 'privacy/'}
PRIVACY_PAGES = {'%s/%sindex.html' % (code, PRIVACY[code]): (code, tag) for code, tag in CODES.items()}
# Article lists: the address is translated; written here again, like the privacy page's.
ARTICLE_LISTS = {'pt': 'artigos/', 'en': 'articles/', 'es': 'articulos/', 'it': 'articoli/'}
LIST_PAGES = {'%s/%sindex.html' % (code, ARTICLE_LISTS[code]): (code, tag) for code, tag in CODES.items()}
# Addresses of the published articles (tests/published.txt), which never disappear. Each article is a
# page in English only.
PUBLISHED_FILE = os.path.join(REPO, 'tests', 'published.txt')


def published():
    with open(PUBLISHED_FILE, encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip() and not line.startswith('#')]


ARTICLE_PAGES = {address.lstrip('/') + 'index.html': 'en' for address in published()}
# The site's pages and the edition each one must have: the 404 page holds all four (None).
# tests/test_static.py checks that every page in sitemap.xml is here: a new page without tests fails.
PAGES = {'index.html': 'en', **{name: tag for name, (code, tag) in LANGUAGE_PAGES.items()},
         **{name: tag for name, (code, tag) in GRATIARUM_PAGES.items()},
         **{name: tag for name, (code, tag) in PRIVACY_PAGES.items()},
         **{name: tag for name, (code, tag) in LIST_PAGES.items()}, **ARTICLE_PAGES, '404.html': None}
# External addresses the interface and the templates may cite. It does not apply to links in the body
# of articles, which may lead to any https address (tests/test_static.py, body links).
ALLOWED_EXTERNAL = (
    'https://arthurceicorrea.dev/',
    'https://github.com/arthurceicorrea',
    'https://www.linkedin.com/in/arthurceicorrea/',
    'https://github.com/CodeSquad-FIAP/Frio-Solidario-Global-Solution',
    'https://github.com/CodeSquad-FIAP/VinheriaAgnello',
    # articles that also came out on LinkedIn (the linkedin field in an article's header)
    'https://www.linkedin.com/pulse/',
    # the two policies cited on the privacy page
    'https://www.cloudflare.com/privacypolicy/',
    'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement',
)
# Phone numbers (ADR 16): the shapes a number takes, each a candidate; phones() keeps those with as many
# digits as a phone number has. Separators are spaces, dots or hyphens, also several in a row.
SEP = r'[\s.\-]'
PHONE = re.compile('|'.join([
    r'(?i)\btel:',                                                        # a tel: link, whatever follows
    r'\+\s?\d[\d\s().\-]{6,}\d',                                          # international: +55 11 91234 5678, +1 (415) 555-0100
    r'\(\d{2}\)%s*\d{4,5}%s?\d{4}\b' % (SEP, SEP),                         # Brazil, area code in parentheses: (11) 3123-4567
    r'\b\d{2}%s\d{4,5}%s\d{4}\b' % (SEP, SEP),                              # Brazil, area code without them: 11 91234-5678
    r'\b9%s?\d{4}%s?\d{4}\b' % (SEP, SEP),                                   # Brazil, a mobile without the area code: 91234-5678
]))


def phones(text):
    """The phone numbers in a text: each shape PHONE knows, with 8 to 15 digits (a tel: link always counts)."""
    found = []
    for match in PHONE.finditer(text):
        digits = len(re.sub(r'\D', '', match.group(0)))
        if match.group(0).lower().startswith('tel:') or 8 <= digits <= 15:
            found.append(match.group(0))
    return found


# Security policy of every page: styles and scripts only from the site's own files.
# Written here again, and not imported from the build, so the test does not agree with the build by construction.
POLICY = ("default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' data:; "
          "connect-src 'self'; base-uri 'none'; form-action 'none'")
VOID = {'meta', 'link', 'br', 'wbr', 'img', 'input', 'hr', 'source', 'area', 'base', 'col', 'embed', 'track', 'param'}
RESOURCE_TAGS = ('script', 'img', 'iframe', 'source', 'video', 'audio', 'embed', 'object')


def require_site():
    """Ends the run with a clear message if the site has not been built yet."""
    if not os.path.isfile(os.path.join(ROOT, 'index.html')):
        pytest.exit('Built site not found at %s. Run first: make build (or python ci/build.py)' % ROOT, returncode=2)


def path(*parts):
    return os.path.join(ROOT, *parts)


def read(*parts):
    with open(path(*parts), encoding='utf-8') as f:
        return f.read()


def local_file(url):
    """The path in the site of a local address, relative or absolute ("/" is index.html)."""
    name = url.split('?')[0].split('#')[0].lstrip('/')
    if name == '' or name.endswith('/'):
        name += 'index.html'
    return path(name)


class Parser(HTMLParser):
    """Records the tags (with attributes and line), the ids, the nesting errors and, for each
    language edition, how many tags of each kind it has (to compare the editions)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.ids, self.tags = [], [], [], []
        self.edition = None  # language of the edition we are in
        self.counts = {lang: {} for lang in LANGS}
        # the body of an article (class="... prose"): the tags inside it, for the link tests
        self.prose_depth, self.prose = None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        self.tags.append((tag, a, line))
        if self.prose_depth is not None:
            self.prose.append(self.tags[-1])
        elif 'prose' in a.get('class', '').split() and tag not in VOID:
            self.prose_depth = len(self.stack)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'div' and a.get('class') == 't' and a.get('lang') in LANGS and self.stack and self.stack[-1][0] == 'main':
            self.edition = (a['lang'], len(self.stack))
        # the note on the level of Italian exists only in the Italian edition, on purpose
        if self.edition and a.get('class') != 'note':
            c = self.counts[self.edition[0]]
            key = tag + ('.' + a['class'] if 'class' in a else '')
            c[key] = c.get(key, 0) + 1
        if tag not in VOID:
            self.stack.append((tag, line))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1][0] != tag:
            self.errors.append('unexpected </%s> on line %d' % (tag, self.getpos()[0]))
            return
        self.stack.pop()
        if self.edition and len(self.stack) == self.edition[1]:
            self.edition = None
        if self.prose_depth is not None and len(self.stack) == self.prose_depth:
            self.prose_depth = None


class Page:
    """A page of the site: raw text, code without comments, body, tags and stylesheets."""

    def __init__(self, name):
        self.name = name
        self.raw = read(name)
        self.code = re.sub(r'<!--.*?-->', '', self.raw, flags=re.S)
        self.body = self.code.split('<body>', 1)[1] if '<body>' in self.code else ''
        self.parsed = Parser()
        self.parsed.feed(self.raw)
        self.tags = self.parsed.tags
        self.stylesheets = [a.get('href') for tag, a, line in self.tags if tag == 'link' and a.get('rel') == 'stylesheet']
        self.styles = ''.join(open(local_file(h), encoding='utf-8').read() for h in self.stylesheets if os.path.isfile(local_file(h)))

    def meta(self, prop):
        found = re.search(r'<meta (?:property|name)="%s" content="([^"]*)">' % re.escape(prop), self.raw)
        return found.group(1) if found else None

    @property
    def csp(self):
        found = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', self.raw)
        return found.group(1) if found else None

    @property
    def canonical(self):
        found = re.search(r'<link rel="canonical" href="([^"]+)">', self.raw)
        return found.group(1) if found else None

    @property
    def alternates(self):
        return dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', self.raw))

    def json_ld_blocks(self):
        return re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.raw, flags=re.S)

    def structured_data(self):
        """The nodes of the structured data block (JSON-LD); None if there is no valid block."""
        blocks = self.json_ld_blocks()
        if len(blocks) != 1:
            return None
        try:
            data = json.loads(blocks[0])
        except ValueError:
            return None
        return data.get('@graph', [data])

    def person(self):
        nodes = self.structured_data() or []
        people = [n for n in nodes if n.get('@type') == 'Person']
        return people[0] if people else {}

    def links(self, prose=False):
        """Each address cited in href or src: (tag, attributes, line, address). prose=False:
        the page's, outside the body of an article; prose=True: only those in the body of an article."""
        inside = {id(t) for t in self.parsed.prose}
        return [(tag, a, line, a.get(attr)) for t in self.tags for tag, a, line in [t]
                if (id(t) in inside) == prose for attr in ('href', 'src') if a.get(attr)]

    def prose_tags(self):
        """The tags in the body of an article."""
        return self.parsed.prose


@functools.lru_cache(maxsize=None)
def page(name):
    return Page(name)


def base():
    """The site's canonical address, declared on the home page."""
    return page('index.html').canonical or ''


def expected_alternates(path=''):
    """The language versions each page and the sitemap must declare. An empty path: the portfolio,
    whose default version (x-default) is the home page; GRATIARUM: the Gratiarum actio page, whose
    default is the English edition; a dictionary per language, like PRIVACY: a page with a translated
    address, whose default is also the English edition."""
    paths = path if isinstance(path, dict) else {code: path for code in CODES}
    found = {tag: base() + code + '/' + paths[code] for code, tag in CODES.items()}
    found['x-default'] = base() + ('en/' + paths['en'] if paths['en'] else '')
    return found


def article_headers():
    """The header of each article in src/articles/, by slug (the slug field, not the file's name), read
    here again, and not by the build: the YAML between the first two --- lines. A file whose header
    cannot be read, or has no slug, comes under the file's name, with what was read. The folder also
    holds the articles' images: only the .md files are read."""
    import yaml
    folder = os.path.join(REPO, 'src', 'articles')
    found = {}
    for name in sorted(n for n in os.listdir(folder) if n.endswith('.md')):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            lines = f.read().split('\n')
        end = lines.index('---', 1) if lines and lines[0] == '---' and '---' in lines[1:] else 0
        try:
            header = yaml.safe_load('\n'.join(lines[1:end])) if end else {}
        except yaml.YAMLError:
            header = {}
        header = header if isinstance(header, dict) else {}
        slug = header.get('slug')
        found[slug if isinstance(slug, str) and slug not in found else name] = header
    return found


def plain_title(title):
    """The title without the markup for the language of passages: [Sapientis est ordinare]{lang=la} becomes the text."""
    return re.sub(r'\[([^\]]*)\]\{lang=[^}]*\}', r'\1', title)


def cv_files():
    folder = path('cv')
    return sorted(n for n in os.listdir(folder) if n.endswith('.pdf')) if os.path.isdir(folder) else []
