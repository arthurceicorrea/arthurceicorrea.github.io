"""The Markdown of the articles: the parser as they use it, and how the body is written in HTML.

Used by ci/body.py, which checks what was read, and by ci/articles.py. The body is Markdown
(CommonMark), written as prose, with typographic quotes and dashes written directly. HTML written
in the text is refused by ci/body.py, and behind that refusal it comes out escaped: no article
brings in <script>, style= or on…=, and the security policy holds with no exception.

Beyond CommonMark, the body has five things. The first is the language of a passage that is not in
English, required by WCAG (3.1.2, language of parts): [Sapientis est ordinare]{lang=la} becomes
<span lang="la">Sapientis est ordinare</span>, and *[telos]{lang=grc-Latn}*, the same in italics.
It comes from the attrs plugin of mdit-py-plugins, which reads more than the site accepts, and
drops part of what it reads without a word: an on…= attribute, a comment between two %, the first
of two lang=. So its two rules are made to keep the braces as they are written (keep_braces), and
ci/body.py accepts them only if they are exactly {lang=…}.

A block of code that names its language (```python) is highlighted when the site is built, by
Pygments: each piece of the code goes inside <span class="k">, with a class and nothing else, since
the security policy forbids style= (ADR 2); the colours of those classes are the stylesheet's. A
block that names no language, an indented one and code inside a sentence come out as they always
did.

An image is a file beside the note, written by its name: ![what it shows](figure-name.png). The
site serves it at the article's own address, /en/articles/<slug>/figure-name.png, so nothing comes
from elsewhere. It carries its width and height, which ci/body.py reads from the file (ci/images.py),
so that the browser keeps its place while it loads. A paragraph with nothing but images is a
<figure>, not a <p>: the page's drop cap goes on the first letter of the first <p>, and an article
may open with an image. It has no caption: nothing in the Markdown would say one.

A block of code can be focused with the keyboard (tabindex="0"): a long line scrolls inside the
block, and not every browser lets the keyboard into a block that scrolls.

A link between notes, [[note]] or [[note|text]], is Obsidian's (ci/obsidian_syntax.py): it becomes
a link to the article whose file is note.md, with the site's whole address, as the links written
by hand have. {lang=la} right after it marks the language of its text.

A footnote is written as in Obsidian: [^1] in the text and, on a line of its own, [^1]: the note;
or ^[the note] where it is cited. The footnote plugin of mdit-py-plugins numbers them and puts them
at the end of the body, each with a link back to every place that cites it. The page writes those
links as #fn1 and #fnref1; in the feed, whose reader is not on the article's page, they carry the
article's address in front, and so does an image. So the body is read once and written twice
(ADR 17), each time with the addresses that addresses() gives.

Two rules added to the parser only record, for the checks of ci/body.py: where each footnote is
defined, before the plugin moves or drops it; and the plain text of each block, before the
characters written with a backslash are merged into it. And the plugin's rule for ^[the note] is
made to keep the line the note is written on (keep_lines), which no token says. The definition of a
reference link, [label]: address, which the parser takes out of the text without a word, leaves a
token with its line: an option of the parser (inline_definitions), also for those checks.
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

from obsidian_syntax import HOLE, note_link

# A line break inside a block of text, as the parser keeps it.
BREAKS = ('softbreak', 'hardbreak')
# The marks of emphasis, as the parser keeps them: * or _, one or two.
EMPHASIS = ('em_open', 'em_close', 'strong_open', 'strong_close')


def markdown(back):
    """CommonMark, with the text's HTML escaped and no automatic typographic conversion. Attributes
    in braces only after a passage in brackets ([...]{lang=la}); after links, images and code, they
    stay as text; and after a link between notes, which is recognised before the parser's own
    links. Code that names its language, highlighted. Footnotes, from the footnote plugin. back:
    the name of the link that leads from a note back to the text, with {n} for the note's number."""
    md = MarkdownIt('commonmark', {'html': False, 'xhtmlOut': False, 'typographer': False, 'highlight': highlight,
                                   'inline_definitions': True})
    md.inline.ruler.before('link', 'note_link', note_link)
    md.use(attrs_plugin, after=('span_close', 'notelink'), spans=True).use(footnote_plugin)
    keep_braces(md)
    keep_lines(md)
    md.core.ruler.after('inline', 'figures', figures)
    md.core.ruler.before('footnote_tail', 'record_notes', record_notes)
    md.core.ruler.before('text_join', 'keep_plain', keep_plain)
    for name in ('fence', 'code_block'):
        md.add_render_rule(name, focusable(md.renderer.rules[name]))
    md.add_render_rule('image', picture)
    md.add_render_rule('notelink', link_to_note)
    md.add_render_rule('footnote_ref', note_reference)
    md.add_render_rule('footnote_anchor', note_way_back(back))
    return md


def keep_braces(md):
    """Has the two inline rules of the attrs plugin (span: [text]{...}; attr: braces right after a
    passage or a link between notes) keep the braces as they are written, in meta['braces'] of the
    token they mark: one text for each pair of braces. The rules themselves run as they are."""
    for name, marked in (('span', passage_marked), ('attr', token_marked)):
        around(md, name, recording, marked)


def around(md, name, wrapper, *more):
    """Puts wrapper around the inline rule that a plugin registered as name: the rule itself runs
    as it is, called by wrapper(rule, *more, state, silent)."""
    rules = md.inline.ruler
    rules.at(name, functools.partial(wrapper, rules.__rules__[rules.__find__(name)].fn, *more))


def recording(rule, marked, state, silent):
    """An inline rule of the attrs plugin, and then, if it read braces, their text kept on the
    token that marked() says they mark."""
    start, count = state.pos, len(state.tokens)
    if not rule(state, silent):
        return False
    if not silent:
        token, braces = marked(state, start, count)
        token.meta = {**token.meta, 'braces': (*token.meta.get('braces', ()), braces)}
    return True


def passage_marked(state, start, count):
    """The passage that the plugin's rule has just read at start, [text]{...}, and its braces as
    written: what follows the bracket that closes the text."""
    opened = next(token for token in state.tokens[count:] if token.type == 'span_open')
    return opened, state.src[state.md.helpers.parseLinkLabel(state, start, False) + 1:state.pos]


def token_marked(state, start, count):
    """The token that the braces just read at start mark, and the braces as written: the link
    between notes right before them, or the passage that ends right before them, found by its
    opening token."""
    depth = 0
    for token in reversed(state.tokens):
        depth += token.nesting
        if depth == 0:
            return token, state.src[start:state.pos]
    raise ValueError('braces that mark no token')


def keep_lines(md):
    """Has the footnote plugin's rule for a note written where it is cited, ^[the note], keep how
    many line breaks of its source come before it, in env['before'], by the note's number. The
    tokens cannot say it: the parser keeps none for a line break inside a code span, a link's
    address or an earlier note. The source is the text of the block or, for a note inside another,
    of that other: record_notes adds them up."""
    around(md, 'footnote_inline', counting)


def counting(rule, state, silent):
    """The plugin's rule for ^[the note], and then, if it read one, the line breaks before it."""
    start = state.pos
    if not rule(state, silent):
        return False
    if not silent:
        state.env.setdefault('before', {})[state.tokens[-1].meta['id']] = state.src.count('\n', 0, start)
    return True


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
    one the parser kept, and HOLE for everything else. An address between < and > is a link whose
    text is the address: it is not prose either. A mark of emphasis written with _ right after a #
    stays as it is written: for Obsidian the _ is a character of a tag, and #_tag_ is one."""
    parts, address = [''], False
    for token in tokens or []:
        if token.type in ('link_open', 'link_close'):
            address = token.type == 'link_open' and token.markup == 'autolink'
        of_a_tag = token.type in EMPHASIS and token.markup.startswith('_') and parts[-1].endswith('#')
        parts.append(token.content if token.type == 'text' and not address else '\n' if token.type in BREAKS else token.markup if of_a_tag else HOLE)
    return ''.join(parts)


def keep_plain(state):
    """Parser rule that only records: each block's plain text, in meta['plain'], and that of each
    image's alternative text. It runs before the rule that merges the characters written with a
    backslash into the text (text_join): after it, \\[^1], which is text, could not be told from
    [^1], which is a footnote left undefined."""
    for token in state.tokens:
        if token.type == 'inline':
            token.meta = {**token.meta, 'plain': plain_text(token.children)}
            for child in token.children:
                if child.type == 'image':  # its alternative text is a block of text of its own
                    child.meta = {**child.meta, 'plain': plain_text(child.children)}


def record_notes(state):
    """Parser rule that only records, for check_notes: where each footnote is defined, in
    env['defined'] (label, line, inside a quotation or a list), and where each inline one is written,
    in env['written'] (by its number), since its text has no line of its own: the line on which
    its block starts, or the note it is inside, and the line breaks before it (keep_lines). Lines
    count from the body's first, which is 0. It runs before the plugin moves the notes to the end of
    the body (footnote_tail), which is also where it drops, without a word, a note that nothing
    cites."""
    defined, written = state.env.setdefault('defined', []), state.env.setdefault('written', {})
    notes, before = state.env.get('footnotes', {}).get('list', {}), state.env.get('before', {})

    def inline_notes(tokens, line):
        for token in tokens or []:
            if token.type == 'footnote_ref' and 'label' not in token.meta:
                written[token.meta['id']] = line + before[token.meta['id']]
                inline_notes(notes[token.meta['id']]['tokens'], written[token.meta['id']])

    for token in state.tokens:
        if token.type == 'footnote_reference_open':
            defined.append((token.meta['label'], token.map[0], token.level > 0))
        if token.type == 'inline':
            inline_notes(token.children, token.map[0])


def figures(state):
    """Parser rule: a paragraph with nothing but images, each in a link or not, is a <figure>. The type of
    its tokens does not change: for every check it is still a paragraph."""
    for i, token in enumerate(state.tokens):
        kinds = {child.type for child in token.children or []}
        if token.type == 'inline' and 'image' in kinds and kinds <= {'image', 'link_open', 'link_close', *BREAKS} \
                and state.tokens[i - 1].type == 'paragraph_open':
            state.tokens[i - 1].tag = state.tokens[i + 1].tag = 'figure'


def focusable(written):
    """The render rule of a block of code (written: the parser's own), with tabindex="0" on its <pre>."""
    def rule(self, tokens, idx, options, env):
        return written(tokens, idx, options, env).replace('<pre>', '<pre tabindex="0">', 1)
    return rule


def alt_text(image):
    """The alternative text of an image: the text between its brackets, a line break included."""
    return ''.join('\n' if token.type == 'softbreak' else token.content for token in image.children or [])


def picture(self, tokens, idx, options, env):
    """Render rule: an image, at the article's own address, with its alternative text and the width and
    height that the check read from its file (ci/body.py)."""
    return '<img src="%s" alt="%s" width="%d" height="%d">' % (
        escapeHtml(env['files'] + tokens[idx].attrGet('src')), escapeHtml(alt_text(tokens[idx])), *tokens[idx].meta['size'])


def link_to_note(self, tokens, idx, options, env):
    """Render rule: a link between notes, to the address and with the text that the check found
    for it (ci/body.py), and the language of that text, if it is marked."""
    token = tokens[idx]
    lang = ' lang="%s"' % escapeHtml(token.attrGet('lang')) if token.attrGet('lang') else ''
    return '<a href="%s"%s>%s</a>' % (escapeHtml(token.meta['href']), lang, escapeHtml(token.meta['text']))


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
    it, with a name, since the arrow alone says nothing to whoever does not see the page; and with
    another arrow: EB Garamond has ↑ (U+2191) and not the plugin's U+21A9, which each system would draw with a
    font of its own, or not at all."""
    def rule(self, tokens, idx, options, env):
        number = note_number(tokens[idx])
        return ' <a href="%s#fnref%s" class="footnote-backref" aria-label="%s">\u2191</a>' % (
            escapeHtml(env['page']), number, escapeHtml(back.replace('{n}', number)))
    return rule
