"""The body of an article or research note: checked, and transformed from Markdown into HTML.

Used by ci/articles.py. The body is what follows the header (ci/header.py), in Markdown
(CommonMark), written as prose, with typographic quotes and dashes written directly. HTML written
in the text comes out escaped: no article brings in <script>, style= or on…=, and the security
policy holds with no exception.

The only markup beyond CommonMark is the language of a passage that is not in English, required
by WCAG (3.1.2, language of parts): [Sapientis est ordinare]{lang=la} becomes
<span lang="la">Sapientis est ordinare</span>, and *[telos]{lang=grc-Latn}*, the same in italics.
It comes from the attrs plugin of mdit-py-plugins, which would accept any attribute; here only
lang is accepted. The title accepts only that markup: title: "[Sapientis est ordinare]{lang=la}: A Personal…".
Where the title goes as text (<title>, preview, structured data, feed), the markup is removed.

A quotation (>) that opens the body is the article's epigraph: the page sets it apart, like the
one on the Gratiarum actio page, to the right and in italics. If the quotation's last paragraph
starts with a dash (— Saint Thomas Aquinas, …), it is the source, and goes under the quotation
(figcaption). In the feed, the quotation is still the first thing in the text.

The reading time, which the page shows under the date, comes from the number of words in the
already transformed body (the title is left out), at WORDS_PER_MINUTE words per minute, rounded
up, at least 1 minute.

A block of code that names its language (```python) is highlighted when the site is built, by
Pygments: each piece of the code goes inside <span class="k">, with a class and nothing else, since
the security policy forbids style= (ADR 2); the colours of those classes are the stylesheet's. A
block that names no language, an indented one and code inside a sentence come out as they always
did. The build checks every highlighted block: without its tags, it must be the code as written.

An image is a file beside the note, written by its name: ![what it shows](figure-name.png). The
site serves it at the article's own address, /en/articles/<slug>/figure-name.png, so nothing comes
from elsewhere; its name is lowercase letters, digits and hyphens, since it ends an address, and
ends in .png, .jpg, .jpeg or .webp (not .svg, which can carry a script that the security policy,
a tag of the page, does not reach when the file is opened at its own address). Alternative text is
required, and is plain text.

A footnote is written as in Obsidian: [^1] in the text and, on a line of its own, [^1]: the note;
or ^[the note] where it is cited. The footnote plugin of mdit-py-plugins numbers them and puts them
at the end of the body, each with a link back to every place that cites it. The page writes those
links as #fn1 and #fnref1; in the feed, whose reader is not on the article's page, they carry the
article's address in front, and so does an image. So the body is read once and written twice
(ADR 17), each time with the addresses that addresses() gives.

The build stops, with a message that names the file and the line of the file, if the body has a
level-1 heading (the title comes from the header), a link that is not https, an image that is not
a file beside the note, or without alternative text, or with a title or with markup in that text,
a passage marked with any attribute besides lang, or a block of code in a language Pygments
does not know, or with more than the language after its ```. And if it has what would be published
differently from what was written, or not at all (ADR 16): a footnote that nothing cites, one
defined twice, one with no text, one defined inside a quotation or a list, one inside the text of
a link; and markup left as text because the parser could not read it (LEFT).
"""
import functools
import math
import re
from html import unescape

import pygments
from markdown_it import MarkdownIt
from markdown_it.common.utils import escapeHtml, unescapeAll
from markupsafe import Markup
from mdit_py_plugins.attrs import attrs_plugin
from mdit_py_plugins.footnote import footnote_plugin
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from header import ArticleError

# language tag (BCP 47) of a passage: la, grc-Latn, pt-BR...
LANG = re.compile(r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*')
# Reading: words per minute, for each article's reading time. A word is letters or digits, with
# apostrophes and hyphens inside it (it’s, Aristotelian-Thomistic: one word each).
WORDS_PER_MINUTE = 230
WORD = re.compile(r"\w+(?:[’'-]\w+)*")
# The name of an image, which ends its address: written as a slug is, and of a kind every browser
# shows. Also what ci/articles.py takes for an image among the files of the folder.
IMAGE = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*\.(png|jpg|jpeg|webp)')
# The dash that opens an epigraph's source.
DASH = '—'
# A line break inside a block of text, as the parser keeps it.
BREAKS = ('softbreak', 'hardbreak')
# What stands, in a block's plain text, for everything in it that is not text: code, the marks of
# emphasis, a link, a character written with a backslash. It cannot be in a note: markdown-it
# replaces this character when it reads the source.
HOLE = '\x00'
# The only tags Pygments may write around the pieces of a block of code: a span with its classes
# (k, c1, and names such as "l l-Scalar" in some languages), and its end.
PAINT = re.compile(r'<span class="[A-Za-z0-9 -]+">|</span>')
# Markup the parser did not read, which would be published as it is written: what it is, its
# pattern in a block's plain text, and what to do about it.
LEFT = (
    ('a footnote that is cited and not defined', re.compile(r'\[\^[^\]\n]*\]'),
     'define it on a line of its own, as [^1]: the note, with a label without spaces; or write \\[^1] if the characters are the text'),
    ('an inline footnote that is not closed', re.compile(r'\^\['), 'close it, as in ^[the note]; or write \\^[ if the characters are the text'),
    ('a link or an image that could not be read', re.compile(r'\]\('),
     'look at its address (a space in it?) and at its text (a footnote, a marked passage or another link inside it?); '
     'or write ]\\( if the characters are the text'),
)


def markdown(back):
    """CommonMark, with the text's HTML escaped and no automatic typographic conversion. Attributes
    in braces only after a passage in brackets ([...]{lang=la}); after links, images and code, they
    stay as text. Code that names its language, highlighted. Footnotes, from the footnote plugin. back: the name of the link that leads from a
    note back to the text, with {n} for the note's number."""
    md = MarkdownIt('commonmark', {'html': False, 'xhtmlOut': False, 'typographer': False, 'highlight': highlight})
    md.use(attrs_plugin, after=('span_close',), spans=True).use(footnote_plugin)
    md.core.ruler.before('footnote_tail', 'record_notes', record_notes)
    md.core.ruler.before('text_join', 'keep_plain', keep_plain)
    md.add_render_rule('image', picture)
    md.add_render_rule('footnote_ref', note_reference)
    md.add_render_rule('footnote_anchor', note_way_back(back))
    return md


def addresses(path, base=''):
    """What a render puts in front of the body's own addresses, for the article at path
    (en/articles/<slug>/): before the #fn1 of a footnote ('page') and before the name of an image
    ('files'). On the article's page, nothing and /en/articles/<slug>/; in the feed, when base, the
    site's address, is given, the article's whole address for both."""
    return {'page': base + path, 'files': base + path} if base else {'page': '', 'files': '/' + path}


def lexer_of(name):
    """The Pygments lexer for a language as a block of code names it, or None if there is none. It
    is told to leave the code as it is: by default it would drop the blank lines that open or close
    it, and add a line break at its end."""
    try:
        return get_lexer_by_name(name, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return None


@functools.lru_cache(maxsize=None)
def paint(code, name):
    """A block of code highlighted by Pygments, in HTML: its pieces inside <span class="...">, with
    the code's own <, > and & escaped."""
    return pygments.highlight(code, lexer_of(name), HtmlFormatter(nowrap=True))


def highlight(code, name, _attrs):
    """What markdown-it calls for each block of code between ``` lines: the code highlighted, or
    nothing, and it then writes the code as it is, when the block names no language."""
    return paint(code, name) if name and lexer_of(name) else ''


def plain_text(tokens):
    """The text of a block as its author wrote it: the text tokens as they are, a line break for each
    one the parser kept, and HOLE for everything else."""
    return ''.join(token.content if token.type == 'text' else '\n' if token.type in BREAKS else HOLE for token in tokens or [])


def keep_plain(state):
    """Parser rule that only records: each block's plain text, in meta['plain'], and that of each
    image's alternative text. It runs before the
    rule that merges the characters written with a backslash into the text (text_join): after it,
    \\[^1], which is text, could not be told from [^1], which is a footnote left undefined."""
    for token in state.tokens:
        if token.type == 'inline':
            token.meta = {**token.meta, 'plain': plain_text(token.children)}
            for child in token.children:
                if child.type == 'image':  # its alternative text is a block of text of its own
                    child.meta = {**child.meta, 'plain': plain_text(child.children)}


def record_notes(state):
    """Parser rule that only records, for check_notes: where each footnote is defined, in
    env['defined'] (label, line, inside a quotation or a list), and where each inline one is written,
    in env['written'] (by its number), since its text has no line of its own. Lines count from the
    body's first, which is 0. It runs before the plugin moves the notes to the end of the body
    (footnote_tail), which is also where it drops, without a word, a note that nothing cites."""
    defined, written = state.env.setdefault('defined', []), state.env.setdefault('written', {})
    notes = state.env.get('footnotes', {}).get('list', {})

    def inline_notes(tokens, line):
        for token in tokens or []:
            if token.type in BREAKS:
                line += 1
            if token.type == 'footnote_ref' and 'label' not in token.meta:
                written[token.meta['id']] = line
                inline_notes(notes[token.meta['id']]['tokens'], line)

    for token in state.tokens:
        if token.type == 'footnote_reference_open':
            defined.append((token.meta['label'], token.map[0], token.level > 0))
        if token.type == 'inline':
            inline_notes(token.children, token.map[0])


def alt_text(image):
    """The alternative text of an image: the text between its brackets, a line break included."""
    return ''.join('\n' if token.type == 'softbreak' else token.content for token in image.children or [])


def picture(self, tokens, idx, options, env):
    """Render rule: an image, at the article's own address, with its alternative text."""
    return '<img src="%s" alt="%s">' % (escapeHtml(env['files'] + tokens[idx].attrGet('src')), escapeHtml(alt_text(tokens[idx])))


def note_number(token):
    """A footnote's number as its reference shows it: 1, and 1:1 where the note is cited a second time."""
    again = token.meta.get('subId', 0)
    return '%d:%d' % (token.meta['id'] + 1, again) if again > 0 else str(token.meta['id'] + 1)


def note_reference(self, tokens, idx, options, env):
    """Render rule: the number that cites a footnote, as the plugin writes it, with the article's
    address before the # when the body goes into the feed (addresses): there, #fn1 alone would
    lead to the feed's own address, or nowhere."""
    return '<sup class="footnote-ref"><a href="%s#fn%s" id="fnref%s">%s</a></sup>' % (
        escapeHtml(env['page']), self.rules['footnote_anchor_name'](tokens, idx, options, env), note_number(tokens[idx]),
        self.rules['footnote_caption'](tokens, idx, options, env))


def note_way_back(back):
    """The render rule for the link from a footnote back to where it is cited, as the plugin writes
    it, with a name: the arrow alone says nothing to whoever does not see the page."""
    def rule(self, tokens, idx, options, env):
        number = note_number(tokens[idx])
        return ' <a href="%s#fnref%s" class="footnote-backref" aria-label="%s">\u21a9\ufe0e</a>' % (
            escapeHtml(env['page']), number, escapeHtml(back.replace('{n}', number)))
    return rule


def left_as_text(plain):
    """The first passage of a block's plain text that is markup nobody read: (where it starts, what
    it is, what to do), or None."""
    found = [(match.start(), what, how) for what, pattern, how in LEFT for match in [pattern.search(plain)] if match]
    return min(found) if found else None


def spot(start, block, breaks):
    """Where in the file a passage of a block of text is, for the messages: 'line 21 of the file'.
    start: the line of the file on which the block starts; block: its inline token; breaks: the
    line breaks of the block before the passage, as the parser kept them. The parser keeps no line
    break that falls inside a code span or inside a link's address: in a block that has one, the
    line cannot be told, and the message names the block's lines."""
    written = block.content.count('\n')
    if written == sum(1 for child in block.children if child.type in BREAKS):
        return 'line %d of the file' % (start + breaks)
    return 'lines %d to %d of the file' % (start, start + written)


def marked_wrongly(token):
    """A passage in brackets marked with anything besides its language, or with a language that is not a tag."""
    return bool(set(token.attrs) - {'lang'}) or not LANG.fullmatch(str(token.attrGet('lang') or ''))


def check_body(tokens, env, where, first, images):
    """Refuses what the body may not have, with the file and the line, and returns the names of the
    images it shows. env: what the parser recorded while it read the body; first: the line of the
    file on which the body starts (split, in ci/header.py); images: the names of the images in the
    articles' folder."""
    lines = check_notes(env, where, first)
    shown = set()
    note = None  # the number of the footnote whose text is being read, once the body's own text is over
    for i, token in enumerate(tokens):
        if token.type == 'heading_open' and token.tag == 'h1':
            raise ArticleError('%s: level-1 heading in the body (line %d of the file): a line that starts with a single #, or a line of = under the text; '
                               'the article\'s title comes from the header, and the subheadings start at ##' % (where, first + token.map[0]))
        if token.type == 'fence':
            check_code(token, where, first + token.map[0])
        if token.type == 'footnote_open':
            note = token.meta['id']
            empty = tokens[i + 1].type == 'footnote_anchor' or (tokens[i + 1].type == 'paragraph_open' and not tokens[i + 2].content.strip())
            if empty:
                raise ArticleError('%s: a footnote with no text (line %d of the file); write the note, or delete it and what cites it'
                                   % (where, lines.get(token.meta.get('label'), first + env['written'].get(note, 0))))
        if token.type == 'inline':  # the text of an inline footnote has no line of its own: it counts from where the note is written
            shown.update(check_text(token, where, first + (token.map[0] if token.map else env['written'][note]), images))
    return sorted(shown)


def check_code(block, where, line):
    """A block of code between ``` lines: after them, a language Pygments knows, or nothing; and,
    highlighted, it is still the code as written, in spans with a class and nothing else."""
    named = unescapeAll(block.info).split()
    if not named:
        return
    if len(named) > 1:
        raise ArticleError('%s: a block of code with more than its language after the ``` (%s, line %d of the file); only the language goes '
                           'there, as in ```python' % (where, block.info.strip(), line))
    if lexer_of(named[0]) is None:
        raise ArticleError('%s: a block of code in a language Pygments does not know: %s (line %d of the file); name one it knows, as in '
                           '```python (python -m pygments -L lexers lists them), or leave the block without a language'
                           % (where, named[0], line))
    html = paint(block.content, named[0])
    if unescape(PAINT.sub('', html)) != block.content or '<' in PAINT.sub('', html):
        raise ArticleError('%s: the block of code in %s (line %d of the file) cannot be highlighted without changing it; leave the block '
                           'without a language' % (where, named[0], line))


def check_notes(env, where, first):
    """What the footnote plugin would leave out or change without a word (ADR 16): a note that
    nothing cites, which it drops with everything in it; a label defined twice, of which it keeps the
    last; and a note defined inside a quotation, a list or another note, which it takes out of there.
    Returns the line of the file on which each label is defined."""
    cited = env.get('footnotes', {}).get('refs', {})
    lines = {}
    for label, line, nested in env.get('defined', []):
        if label in lines:
            raise ArticleError('%s: the footnote [^%s] is defined twice (lines %d and %d of the file); only the last would be published'
                               % (where, label, lines[label], first + line))
        lines[label] = first + line
        if nested:
            raise ArticleError('%s: the footnote [^%s] is defined inside a quotation, a list or another footnote (line %d of the file); '
                               'define it on a line of its own, outside them' % (where, label, first + line))
        if cited[':' + label] < 0:
            raise ArticleError('%s: the footnote [^%s] is defined and never cited (line %d of the file); it would be left out, with everything '
                               'in it: cite it in the text, as [^%s], or delete it' % (where, label, first + line, label))
    return lines


def check_image(image, where, line, images):
    """An image: a file beside the note, with a name that can end an address, and alternative text
    that is plain text. line: where it is, as spot() says it. Returns the file's name."""
    name = image.attrGet('src')
    what = '%s: image %s (%s)' % (where, name, line)
    if not IMAGE.fullmatch(name):
        raise ArticleError('%s: the address of an image is the name of a file beside the note, in lowercase letters, digits and hyphens, '
                           'ending in .png, .jpg, .jpeg or .webp, as in ![what it shows](figure-name.png)' % what)
    if name not in images:
        raise ArticleError('%s: there is no file with that name in src/articles/' % what)
    if image.attrGet('title') is not None:
        raise ArticleError('%s: an image with a title, the text in quotes after its address (%s); it would not be published: leave it out, '
                           'or say it in the text' % (what, image.attrGet('title')))
    if any(token.type not in ('text', 'softbreak') for token in image.children or []):
        raise ArticleError('%s: its alternative text (%s) has markup; it is plain text, read aloud in place of the image: no emphasis, '
                           'code, link or footnote in it' % (what, image.content))
    if not alt_text(image).strip():
        raise ArticleError('%s: an image without alternative text; say what it shows, as in ![what it shows](figure-name.png)' % what)
    left = left_as_text(image.meta['plain'])
    if left:
        raise ArticleError('%s: in its alternative text, %s; %s' % (what, left[1], left[2]))
    return name


def check_text(block, where, start, images):
    """A block of text of the body (a paragraph, a heading, an item of a list, a footnote): its links,
    its images, its marked passages, and the markup left in it as text. start: the line of the file
    on which the block starts; images: the names of the images in the articles' folder. Returns the
    names of the images the block shows."""
    breaks, links, shown = 0, 0, []
    for token in block.children:
        if token.type in BREAKS:
            breaks += 1
        if token.type == 'image':
            shown.append(check_image(token, where, spot(start, block, breaks), images))
        if token.type == 'link_open' and not str(token.attrGet('href') or '').startswith('https://'):
            raise ArticleError('%s: link %r in the body (%s); article links are https:// only' % (where, token.attrGet('href'), spot(start, block, breaks)))
        links += token.nesting if token.type in ('link_open', 'link_close') else 0
        if token.type == 'footnote_ref' and links:
            raise ArticleError('%s: a footnote inside the text of a link (%s); the page would have a link inside a link: put the footnote after the link'
                               % (where, spot(start, block, breaks)))
        if token.type == 'span_open' and marked_wrongly(token):
            raise ArticleError('%s: passage marked with %s (%s); in the articles, only the language of a passage is marked, as in '
                               '[Sapientis est ordinare]{lang=la}' % (where, dict(token.attrs), spot(start, block, breaks)))
    plain = block.meta['plain']
    left = left_as_text(plain)
    if left:
        raise ArticleError('%s: %s (%s); %s' % (where, left[1], spot(start, block, plain.count('\n', 0, left[0])), left[2]))
    return shown


def title_of(md, title, where):
    """The title as text and as HTML: only text and passages marked with their language."""
    block = md.parseInline(title, {})[0]
    tokens = block.children or []
    left = left_as_text(block.meta['plain'])
    if left:
        raise ArticleError('%s: title: %s: %s; %s' % (where, title, left[1], left[2]))
    for token in tokens:
        if token.type not in ('text', 'span_open', 'span_close'):
            raise ArticleError('%s: title: %s: in the title, only the markup for the language of a passage, '
                               'as in [Sapientis est ordinare]{lang=la}' % (where, title))
        if token.type == 'span_open' and marked_wrongly(token):
            raise ArticleError('%s: title: passage marked with %s; only the language of a passage is marked, as in '
                               '[Sapientis est ordinare]{lang=la}' % (where, dict(token.attrs)))
    text = ''.join(t.content for t in tokens if t.type == 'text')
    return text, Markup(md.renderer.render(tokens, md.options, {}))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)


def words(html):
    """The number of words in a piece of HTML: the text, without the tags."""
    return len(WORD.findall(unescape(re.sub(r'<[^>]+>', ' ', str(html)))))


def reading_minutes(count):
    return max(1, math.ceil(count / WORDS_PER_MINUTE))


def closing(tokens, start):
    """Index of the token that closes the block opened at tokens[start]."""
    depth = 0
    for i in range(start, len(tokens)):
        depth += tokens[i].nesting
        if depth == 0:
            return i
    raise ValueError('block without a closing token')


def epigraph(md, tokens, env):
    """Separates the epigraph, a quotation that opens the body, from the rest of the text. Returns
    (epigraph, rest): the epigraph in HTML (<figure class="epigraph">, with the source in
    <figcaption>, if the last paragraph starts with a dash), or None if the body does not start with
    a quotation; and the rest, in HTML. env: the addresses of the page (addresses)."""
    if tokens[0].type != 'blockquote_open':
        return None, Markup(md.renderer.render(tokens, md.options, env))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)
    end = closing(tokens, 0)
    inner, rest = tokens[1:end], tokens[end + 1:]
    caption = ''
    if len(inner) > 3 and inner[-3].type == 'paragraph_open' and inner[-2].content.startswith(DASH):
        caption = '<figcaption>%s</figcaption>\n' % md.renderer.renderInline(inner[-2].children, md.options, env)
        inner = inner[:-3]
    quote = md.renderer.render(inner, md.options, env)
    html = '<figure class="epigraph">\n<blockquote>\n%s</blockquote>\n%s</figure>\n' % (quote, caption)
    return Markup(html), Markup(md.renderer.render(rest, md.options, env))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)
