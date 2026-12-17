"""Functions the tests use to read the site built by ci/build.py.

ROOT is the site's folder; tests/conftest.py sets it from the --site option (default: _site).
The pages are read and parsed only once and kept (lru_cache).
"""
import functools
import json
import os
import re
import sys
from html.parser import HTMLParser

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(REPO, 'ci'))
# the personal-data detector (ADR 16), one for the tests and the importer; its samples are in tests/test_content.py
from personal_data import phones  # noqa: E402, F401 -- ci/ is on the path above; the tests call helpers.phones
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
# tests/test_static.py checks that every page in sitemap.xml is here: a new page without tests fails. And
# tests/test_content.py, that every page here is in the lists of Lighthouse, of the monitoring and of axe.
PAGES = {'index.html': 'en', **{name: tag for name, (code, tag) in LANGUAGE_PAGES.items()},
         **{name: tag for name, (code, tag) in GRATIARUM_PAGES.items()},
         **{name: tag for name, (code, tag) in PRIVACY_PAGES.items()},
         **{name: tag for name, (code, tag) in LIST_PAGES.items()}, **ARTICLE_PAGES, '404.html': None}
# External addresses the interface and the templates may cite: what each may start with. It does not apply to
# links in the body of articles, which may lead to any https address (tests/test_static.py, body links).
ALLOWED_EXTERNAL = (
    'https://arthurceicorrea.dev/',
    'https://www.linkedin.com/in/arthurceicorrea/',
    # the owners a project may have (ADR 19), written here and not read from src/pins.toml: the repository of
    # anyone else fails until its owner is added. Each ends in a slash, or another owner's name could start with it
    'https://github.com/arthurceicorrea/',
    'https://github.com/CodeSquad-FIAP/',
    # articles that also came out on LinkedIn (the linkedin field in an article's header)
    'https://www.linkedin.com/pulse/',
    # the two policies cited on the privacy page
    'https://www.cloudflare.com/privacypolicy/',
    'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement',
    # the licence of the articles, at the end of each one's page: that address, and not the whole site
    'https://creativecommons.org/licenses/by/4.0/',
)
# The GitHub profile, which has no slash at the end: this address, and not what starts with it.
GITHUB_PROFILE = 'https://github.com/arthurceicorrea'


def allowed(url):
    """Whether the interface and the templates may cite an external address."""
    return url == GITHUB_PROFILE or url.startswith(ALLOWED_EXTERNAL)


# The labels of the kinds and of the categories, by language, and the sentence of the licence, written here again,
# and not read from the language files, so the tests do not agree with the build by construction.
KIND_LABELS = {
    'article': {'pt': 'Artigo', 'en': 'Article', 'es': 'Artículo', 'it': 'Articolo'},
    'research': {'pt': 'Pesquisa', 'en': 'Research', 'es': 'Investigación', 'it': 'Ricerca'},
}
CATEGORY_LABELS = {
    'devops': {'pt': 'DevOps', 'en': 'DevOps', 'es': 'DevOps', 'it': 'DevOps'},
    'philosophy-of-technology': {'pt': 'Filosofia da tecnologia', 'en': 'Philosophy of technology',
                                 'es': 'Filosofía de la tecnología', 'it': 'Filosofia della tecnologia'},
}
LICENCE_URL = 'https://creativecommons.org/licenses/by/4.0/'
LICENCE = ('This text, by Arthur Cei Corrêa, is licensed under Creative Commons Attribution 4.0 International (%s). '
           'Passages quoted from others keep their own terms, and any images are all rights reserved.')
# on the page, a link to the licence; in the feed, plain text with its address
LICENCE_ON_THE_PAGE = LICENCE % ('<a href="%s" target="_blank" rel="noopener noreferrer">CC BY 4.0<span class="vh"> (opens in a new tab)</span></a>' % LICENCE_URL)
LICENCE_IN_THE_FEED = LICENCE % ('CC BY 4.0, ' + LICENCE_URL)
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
        # the body of an article (class="... prose"): the tags inside it, for the body's tests, and, for
        # each, the tags it is inside of, from the body inwards: ((tag, id), ...)
        self.prose_depth, self.prose, self.prose_inside = None, [], []

    def handle_starttag(self, tag, attrs):
        a = {}
        for key, value in attrs:
            a.setdefault(key, value)  # of an attribute written twice, the first counts, as it does in a browser
        line = self.getpos()[0]
        self.tags.append((tag, a, line))
        if self.prose_depth is not None:
            self.prose.append(self.tags[-1])
            self.prose_inside.append(tuple((t, i) for t, _, i in self.stack[self.prose_depth + 1:]))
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
            self.stack.append((tag, line, a.get('id')))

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

    def body_tags(self):
        """The tags in the body of an article, each with the tags it is inside of, as body_tags() gives them."""
        return [t + (inside,) for t, inside in zip(self.parsed.prose, self.parsed.prose_inside, strict=True)]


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


def escaped(text):
    """A text as a page has it: the five characters that HTML keeps for itself, as Jinja writes them. Written here again, and
    not taken from Jinja, so the tests do not agree with the build by construction."""
    for character, written in (('&', '&amp;'), ('<', '&lt;'), ('>', '&gt;'), ("'", '&#39;'), ('"', '&#34;')):
        text = text.replace(character, written)
    return text


def list_shows(text, slug, summary):
    """Whether a page's text has, in its <main>, an article as a list shows it: its title, in English, and this summary."""
    main = text.split('<main', 1)[1]
    return '<h2 lang="en"><a href="/en/articles/%s/" hreflang="en">' % slug in main and '<p>%s</p>' % escaped(summary) in main


def list_labels(text):
    """What an article list shows of each article between its title and its date, by slug: 'Article; DevOps; '."""
    return dict(re.findall(r'<h2 lang="en"><a href="/en/articles/([^/"]+)/"[^>]*>(?:(?!</h2>).)*</h2>\s*<p class="meta">([^<]*)<time ', text, flags=re.S))


def labels(kind, category, code):
    """The same, as it should be: the kind and the category in the language of the list."""
    return '%s; %s; ' % (KIND_LABELS[kind][code], CATEGORY_LABELS[category][code])


def frontispiece(text):
    """What an article's page shows above its title, and between the title and the date: ('Article', 'DevOps; ')."""
    found = re.search(r'<p class="kicker">([^<]*)</p>\s*<h1>(?:(?!</h1>).)*</h1>\s*<p class="meta">([^<]*)<time ', text, flags=re.S)
    return found.groups() if found else None


# ---------- the body of an article: what the page may have (tests/test_static.py, tests/test_forged.py) ----------
#
# The rules are functions of the tags, so that the same ones run on the real site, on the site with
# forged content and on fragments written to break each rule: the two real articles use neither a
# footnote, nor code, nor an image, and a rule that nothing can break proves nothing (ADR 16).

# The name of an image and the language tag of a passage, written here again, and not read from the build.
IMAGE_NAME = r'[a-z0-9]+(-[a-z0-9]+)*\.(png|jpg|jpeg|webp)'
LANGUAGE = r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*'
# What the body of an article is made of, besides its links, its images and its <span>s, which have
# rules of their own below: every other tag the build writes there, with the attributes it may carry
# and what the value of each looks like. A list of what there is, and not of what is forbidden: a
# tag or an attribute that is not here is reported, whatever it is. What REQUIRED_MARKUP lists may not
# be missing either: a block of code scrolls, and the keyboard reaches it in every browser only if it
# can be focused.
REQUIRED_MARKUP = {'pre': {'tabindex'}}
BODY_MARKUP = {
    'p': {}, 'h2': {}, 'h3': {}, 'h4': {}, 'h5': {}, 'h6': {}, 'blockquote': {}, 'ul': {}, 'em': {}, 'strong': {}, 'br': {},
    'pre': {'tabindex': '0'},
    'figcaption': {}, 'figure': {'class': 'epigraph'}, 'code': {'class': r'language-\S+'},
    # a list that starts at another number; and the footnotes, as the plugin writes them
    'ol': {'start': r'\d+', 'class': 'footnotes-list'}, 'li': {'id': r'fn\d+', 'class': 'footnote-item'}, 'hr': {'class': 'footnotes-sep'},
    'sup': {'class': 'footnote-ref'}, 'section': {'class': 'footnotes'},
}


def body_tags(text):
    """The tags in the body of an article (class="body prose") in the HTML of a page, each with the
    tags it is inside of, from the body inwards: (tag, attributes, line, ((tag, id), ...))."""
    parser = Parser()
    parser.feed(text)
    return [t + (inside,) for t, inside in zip(parser.prose, parser.prose_inside, strict=True)]


def body_link_problems(tags):
    """What is wrong with the links of an article's body. A link is https and opens in the same tab:
    it has its address and, at most, a title and the language of its text. The one exception is the
    pair of links of a footnote, which the build writes and the author does not: the number in the
    text, <a href="#fn1" id="fnref1"> inside <sup>, which leads to <li id="fn1">; and the arrow back,
    <a href="#fnref1" class="footnote-backref" aria-label="..."> inside that <li>, which leads to
    the number. Nothing else in the body has an id, and no id is there twice."""
    problems = []
    ids = {a['id']: (tag, a) for tag, a, line, inside in tags if a.get('id')}
    written = [a['id'] for tag, a, line, inside in tags if a.get('id')]
    problems += ['the id %s is on %d tags of the body; an id is on one' % (i, written.count(i)) for i in sorted(set(written)) if written.count(i) > 1]
    for tag, a, line, inside in tags:
        what = 'line %d: <%s%s>' % (line, tag, ''.join(' %s="%s"' % (k, a[k]) for k in ('href', 'id', 'target') if k in a))
        named = 'id' in a and not re.fullmatch(r'fn\d+' if tag == 'li' else r'fnref\d+(:\d+)?' if tag == 'a' else r'(?!)', a['id'] or '')
        if named:
            problems.append('%s: in the body, only a footnote (<li id="fn1">) and the number that cites it (<a id="fnref1">) have an id' % what)
        if tag != 'a':
            if 'href' in a:
                problems.append('%s: only <a> has an address' % what)
            continue
        url = a.get('href') or ''
        note, back = re.fullmatch(r'#fn(\d+)', url), re.fullmatch(r'#fnref(\d+)(:\d+)?', url)
        if re.match(r'https://[^\s/]', url):
            if 'target' in a:
                problems.append('%s: a link in the body opens in the same tab' % what)
            elif set(a) - {'href', 'title', 'lang'} - ({'id'} if named else set()) or ('lang' in a and not re.fullmatch(LANGUAGE, a['lang'] or '')):
                problems.append('%s: an https link in the body has its address and, at most, a title and the language of its text, a '
                                'language tag; this one has %s' % (what, ', '.join('%s="%s"' % (k, a[k]) for k in sorted(set(a) - {'href', 'title'}))))
        elif note:
            number = note.group(1)
            cites = re.fullmatch(r'fnref%s(:\d+)?' % number, a.get('id') or '') and inside and inside[-1][0] == 'sup' and sorted(a) == ['href', 'id']
            if not cites or ids.get('fn' + number, ('',))[0] != 'li':
                problems.append('%s: not the number of a footnote, which is <a href="#fn1" id="fnref1"> and nothing else, inside <sup>, '
                                'and leads to <li id="fn1">' % what)
        elif back:
            number, target = back.group(1), ids.get(url[1:])
            if (('li', 'fn' + number) not in inside or not target or target[0] != 'a' or target[1].get('href') != '#fn' + number
                    or sorted(a) != ['aria-label', 'class', 'href'] or a['class'] != 'footnote-backref' or not (a['aria-label'] or '').strip()):
                problems.append('%s: not the way back from a footnote, which is <a href="#fnref1" class="footnote-backref" aria-label="..."> '
                                'inside <li id="fn1"> and leads to the <a id="fnref1"> that cites it' % what)
        else:
            problems.append('%s: a link in the body is https' % what)
    return problems


def body_resource_problems(tags, address):
    """What an article's body loads, or carries, that it may not. It loads nothing but its own images:
    <img> with src, alt, width and height and nothing else, the src at the article's own address
    (address: /en/articles/<slug>/) with a name as the build accepts them, the alt not empty, the
    width and the height whole numbers of pixels, so that the text does not move while it loads. No other tag that
    loads something, no <link>, <style> or <form>, and no style= or on...= attribute."""
    problems = []
    for tag, a, line, _inside in tags:
        forbidden = sorted(k for k in a if k == 'style' or k.startswith('on'))
        if forbidden:
            problems.append('line %d: <%s> with %s' % (line, tag, ', '.join(forbidden)))
        if tag == 'img':
            src = a.get('src') or ''
            if sorted(a) != ['alt', 'height', 'src', 'width']:
                problems.append('line %d: <img> with %s; an image has src, alt, width and height, and nothing else' % (line, ', '.join(sorted(a))))
            elif not src.startswith(address) or not re.fullmatch(IMAGE_NAME, src[len(address):]):
                problems.append('line %d: <img src="%s">: an image comes from the article\'s own address, %s, with a name in lowercase '
                                'letters, digits and hyphens that ends in .png, .jpg, .jpeg or .webp' % (line, src, address))
            elif not (a['alt'] or '').strip():
                problems.append('line %d: <img src="%s"> without alternative text' % (line, src))
            elif not all(re.fullmatch(r'[1-9]\d*', a[k] or '') for k in ('width', 'height')):
                problems.append('line %d: <img src="%s" width="%s" height="%s">: the width and the height are whole numbers of pixels, from 1 up'
                                % (line, src, a['width'], a['height']))
        elif tag in RESOURCE_TAGS + ('link', 'style', 'form'):
            problems.append('line %d: <%s>: the body loads nothing but its own images' % (line, tag))
    return problems


def body_markup_problems(tags):
    """What is wrong with the markup of an article's body. It has only the tags the build writes
    there, each with only the attributes the build gives it (BODY_MARKUP): nothing that a list of
    forbidden things would have to foresee. What a link and an image may have is in the two rules
    above. And a <span> is the language of a passage, with lang and nothing else; or, right inside a
    block of code (<pre><code>), a piece of highlighted code, with class and nothing else: never
    style=, which the security policy forbids."""
    problems = []
    for tag, a, line, inside in tags:
        if tag in ('a', 'img'):
            continue
        if tag != 'span':
            known = BODY_MARKUP.get(tag)
            wrong = sorted(k for k in a if k not in known or not re.fullmatch(known[k], a[k] or '', flags=re.S)) if known is not None else []
            if known is None:
                problems.append('line %d: <%s>: not a tag the build writes in the body of an article' % (line, tag))
            elif REQUIRED_MARKUP.get(tag, set()) - set(a):
                problems.append('line %d: <%s> without %s' % (line, tag, ', '.join(sorted(REQUIRED_MARKUP[tag] - set(a)))))
            elif wrong:
                problems.append('line %d: <%s> with %s; in the body of an article, <%s> has %s' % (
                    line, tag, ', '.join('%s="%s"' % (k, a[k]) for k in wrong), tag, ', '.join(sorted(known)) or 'no attribute'))
        elif [t for t, _ in inside][-2:] == ['pre', 'code']:
            if sorted(a) != ['class'] or not re.fullmatch(r'[A-Za-z0-9 -]+', a['class'] or ''):
                problems.append('line %d: <span> in a block of code with %s; highlighted code has a class, and nothing else' % (line, a))
        elif sorted(a) != ['lang'] or not re.fullmatch(LANGUAGE, a['lang'] or ''):
            problems.append('line %d: <span> with %s; outside a block of code, a span is the language of a passage, lang and nothing else' % (line, a))
    return problems


def feed_body_problems(text, site, path):
    """What is wrong with an article's body as the feed carries it (site: the site's address, with
    its final slash; path: the article's, en/articles/<slug>/). Whoever reads a feed is not on the
    article's page, where /en/... and #fn1 lead somewhere: every address is whole, with https. And
    the body is the page's, with the article's address before #fn1 and the site's before an image:
    with those taken away again, it keeps the three rules above. So a footnote's link that leads to
    another site, or an image from one, is reported here too."""
    tags = body_tags('<div class="body prose">%s</div>' % text)
    partial = ['<%s %s="%s">: not a whole https address' % (tag, key, a[key]) for tag, a, line, inside in tags for key in ('href', 'src')
               if key in a and not (a[key] or '').startswith('https://')]
    if partial:
        return partial

    def on_the_page(tag, a):
        a = dict(a)
        # a link of a footnote, which the build writes with an id or a class; a link the author writes has neither
        if tag == 'a' and ('id' in a or 'class' in a) and (a.get('href') or '').startswith(site + path + '#'):
            a['href'] = a['href'][len(site + path):]
        if tag == 'img' and (a.get('src') or '').startswith(site):
            a['src'] = a['src'][len(site) - 1:]
        return a
    tags = [(tag, on_the_page(tag, a), line, inside) for tag, a, line, inside in tags]
    return body_link_problems(tags) + body_resource_problems(tags, '/' + path) + body_markup_problems(tags)


ARTICLES = os.path.join(REPO, 'src', 'articles')


def article_headers(folder=ARTICLES):
    """The header of each article in src/articles/, or in another folder like it, by slug (the slug field, not the file's name), read
    here again, and not by the build: the YAML between the first two --- lines. A file whose header
    cannot be read, or has no slug, comes under the file's name, with what was read. The folder also
    holds the articles' images: only the .md files are read."""
    import yaml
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
