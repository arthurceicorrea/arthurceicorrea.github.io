"""The Markdown of the articles: the parser as they use it, and how the body is written in HTML.

Used by ci/body.py, which checks what was read, and by ci/articles.py. The body is Markdown
(CommonMark), written as prose, with typographic quotes and dashes written directly. HTML written
in the text comes out escaped: no article brings in <script>, style= or on…=, and the security
policy holds with no exception.

The only markup beyond CommonMark is the language of a passage that is not in English, required
by WCAG (3.1.2, language of parts): [Sapientis est ordinare]{lang=la} becomes
<span lang="la">Sapientis est ordinare</span>, and *[telos]{lang=grc-Latn}*, the same in italics.
It comes from the attrs plugin of mdit-py-plugins, which would accept any attribute; ci/body.py
accepts only lang.

A block of code that names its language (```python) is highlighted when the site is built, by
Pygments: each piece of the code goes inside <span class="k">, with a class and nothing else, since
the security policy forbids style= (ADR 2); the colours of those classes are the stylesheet's. A
block that names no language, an indented one and code inside a sentence come out as they always
did.

An image is a file beside the note, written by its name: ![what it shows](figure-name.png). The
site serves it at the article's own address, /en/articles/<slug>/figure-name.png, so nothing comes
from elsewhere.

A footnote is written as in Obsidian: [^1] in the text and, on a line of its own, [^1]: the note;
or ^[the note] where it is cited. The footnote plugin of mdit-py-plugins numbers them and puts them
at the end of the body, each with a link back to every place that cites it. The page writes those
links as #fn1 and #fnref1; in the feed, whose reader is not on the article's page, they carry the
article's address in front, and so does an image. So the body is read once and written twice
(ADR 17), each time with the addresses that addresses() gives.

Two rules added to the parser only record, for the checks of ci/body.py: where each footnote is
defined, before the plugin moves or drops it; and the plain text of each block, before the
characters written with a backslash are merged into it.
"""
import functools

import pygments
from markdown_it import MarkdownIt
from markdown_it.common.utils import escapeHtml
from mdit_py_plugins.attrs import attrs_plugin
from mdit_py_plugins.footnote import footnote_plugin
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

# A line break inside a block of text, as the parser keeps it.
BREAKS = ('softbreak', 'hardbreak')
# What stands, in a block's plain text, for everything in it that is not text: code, the marks of
# emphasis, a link, a character written with a backslash. It cannot be in a note: markdown-it
# replaces this character when it reads the source.
HOLE = '\x00'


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
