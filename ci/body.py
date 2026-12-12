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

The build stops, with a message that names the file and the line of the file, if the body has a
level-1 heading (the title comes from the header), an image (not accepted yet), a link that is not
https, or a passage marked with any attribute besides lang.
"""
import math
import re
from html import unescape

from markdown_it import MarkdownIt
from markupsafe import Markup
from mdit_py_plugins.attrs import attrs_plugin

from header import ArticleError

# language tag (BCP 47) of a passage: la, grc-Latn, pt-BR...
LANG = re.compile(r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*')
# Reading: words per minute, for each article's reading time. A word is letters or digits, with
# apostrophes and hyphens inside it (it’s, Aristotelian-Thomistic: one word each).
WORDS_PER_MINUTE = 230
WORD = re.compile(r"\w+(?:[’'-]\w+)*")
# The dash that opens an epigraph's source.
DASH = '—'
# A line break inside a block of text, as the parser keeps it.
BREAKS = ('softbreak', 'hardbreak')


def markdown():
    """CommonMark, with the text's HTML escaped and no automatic typographic conversion. Attributes
    in braces only after a passage in brackets ([...]{lang=la}); after links, images and code, they
    stay as text."""
    md = MarkdownIt('commonmark', {'html': False, 'xhtmlOut': False, 'typographer': False})
    return md.use(attrs_plugin, after=('span_close',), spans=True)


def spot(first, block, breaks):
    """Where in the file a passage of a block of text is, for the messages: 'line 21 of the file'.
    first: the line of the file on which the body starts; block: the block's inline token; breaks: the
    line breaks of the block before the passage, as the parser kept them. The parser keeps no line
    break that falls inside a code span or inside a link's address: in a block that has one, the
    line cannot be told, and the message names the block's lines."""
    start, written = first + block.map[0], block.content.count('\n')
    if written == sum(1 for child in block.children if child.type in BREAKS):
        return 'line %d of the file' % (start + breaks)
    return 'lines %d to %d of the file' % (start, start + written)


def marked_wrongly(token):
    """A passage in brackets marked with anything besides its language, or with a language that is not a tag."""
    return bool(set(token.attrs) - {'lang'}) or not LANG.fullmatch(str(token.attrGet('lang') or ''))


def check_body(tokens, where, first):
    """Refuses what the body may not have, with the file and the line. first: the line of the file on
    which the body starts (split, in ci/header.py)."""
    for token in tokens:
        if token.type == 'heading_open' and token.tag == 'h1':
            raise ArticleError('%s: level-1 heading in the body (line %d of the file): a line that starts with a single #, or a line of = under the text; '
                               'the article\'s title comes from the header, and the subheadings start at ##' % (where, first + token.map[0]))
        if token.type == 'inline':
            check_text(token, where, first)


def check_text(block, where, first):
    """A block of text of the body (a paragraph, a heading, an item of a list): its links and its marked passages."""
    breaks = 0
    for token in block.children:
        if token.type in BREAKS:
            breaks += 1
        if token.type == 'image':
            raise ArticleError('%s: image in the body (%s, %s); images in articles are not accepted yet' % (where, token.attrGet('src'), spot(first, block, breaks)))
        if token.type == 'link_open' and not str(token.attrGet('href') or '').startswith('https://'):
            raise ArticleError('%s: link %r in the body (%s); article links are https:// only' % (where, token.attrGet('href'), spot(first, block, breaks)))
        if token.type == 'span_open' and marked_wrongly(token):
            raise ArticleError('%s: passage marked with %s (%s); in the articles, only the language of a passage is marked, as in '
                               '[Sapientis est ordinare]{lang=la}' % (where, dict(token.attrs), spot(first, block, breaks)))


def title_of(md, title, where):
    """The title as text and as HTML: only text and passages marked with their language."""
    tokens = md.parseInline(title)[0].children or []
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


def epigraph(md, tokens):
    """Separates the epigraph, a quotation that opens the body, from the rest of the text. Returns
    (epigraph, rest): the epigraph in HTML (<figure class="epigraph">, with the source in
    <figcaption>, if the last paragraph starts with a dash), or None if the body does not start with
    a quotation; and the rest, in HTML."""
    if tokens[0].type != 'blockquote_open':
        return None, Markup(md.renderer.render(tokens, md.options, {}))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)
    end = closing(tokens, 0)
    inner, rest = tokens[1:end], tokens[end + 1:]
    caption = ''
    if len(inner) > 3 and inner[-3].type == 'paragraph_open' and inner[-2].content.startswith(DASH):
        caption = '<figcaption>%s</figcaption>\n' % md.renderer.renderInline(inner[-2].children, md.options, {})
        inner = inner[:-3]
    quote = md.renderer.render(inner, md.options, {})
    html = '<figure class="epigraph">\n<blockquote>\n%s</blockquote>\n%s</figure>\n' % (quote, caption)
    return Markup(html), Markup(md.renderer.render(rest, md.options, {}))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)
