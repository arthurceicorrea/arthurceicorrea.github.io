"""The body of an article or research note: checked, with its title, its epigraph and its reading time.

Used by ci/articles.py. The body is what follows the header (ci/header.py), in the Markdown that
ci/parser.py reads and writes in HTML. This module checks what the parser read, and refuses what
may not be published.

The title accepts only the markup for the language of a passage: title: "[Sapientis est ordinare]{lang=la}: A Personal…".
Where the title goes as text (<title>, preview, structured data, feed), the markup is removed.

A quotation (>) that opens the body is the article's epigraph: the page sets it apart, like the
one on the Gratiarum actio page, to the right and in italics. If the quotation's last paragraph
starts with a dash (— Saint Thomas Aquinas, …), it is the source, and goes under the quotation
(figcaption). In the feed, the quotation is still the first thing in the text.

The reading time, which the page shows under the date, comes from the number of words in the
already transformed body (the title is left out), at WORDS_PER_MINUTE words per minute, rounded
up, at least 1 minute.

An image's name is lowercase letters, digits and hyphens, since it ends an address, and ends in
.png, .jpg, .jpeg or .webp (not .svg, which can carry a script that the security policy, a tag of
the page, does not reach when the file is opened at its own address). Alternative text is
required, and is plain text. Its width and height are read from its file (ci/images.py), for the
page to write. Every highlighted block of code is checked: without its tags, it
must be the code as written.

The build stops, with a message that names the file and the line of the file, if the body has a
level-1 heading (the title comes from the header), a link that is not https, an image that is not
a file beside the note, or without alternative text, or with a title or with markup in that text,
or whose file is damaged, is not what its name says, is animated, is stored turned or carries more
than the image (metadata among it),
a passage or a link between notes followed by braces that are not exactly {lang=…}, or a block of
code in a language Pygments does not know, or with more than the language after its ```. And if
it has what would be published differently from what was written, or not at all (ADR 16): a
control character; a footnote that nothing cites, one defined twice, one with no text, one defined
inside a quotation or a list, one inside the text of a link; and markup left as text because the
parser could not read it (LEFT). And if its text opens with a footnote's number or with code, which
the page would set as the drop cap (ADR 9). And if it has what
Obsidian reads as its own and the site does not publish (ci/obsidian_syntax.py): a link to a note
that is not published, or to a heading; an embed, a callout, a highlight, a comment, a block
reference or a tag. And if it has what Obsidian renders and the site does not (the same module): a
strikethrough, a formula, an HTML tag, a table, a task or a reference link. The text of the title and the alternative text of an image are checked for
the same marks, and that text for the size Obsidian lets an image have. The title of a link and
the text of a link between notes are published as they are written: nothing is looked for in them.
"""
import math
import re
from html import unescape

from markdown_it.common.utils import MD_TRIM_RE, mdTrim, unescapeAll
from markupsafe import Markup

import images as files
from header import CONTROL, ArticleError
from obsidian_syntax import CALLOUT, DEFINITION, HOLE, IMAGE_SIZE, REFUSED, TASK, in_prose, read_link
from parser import BREAKS, alt_text, lexer_of, paint

# language tag (BCP 47) of a passage: la, grc-Latn, pt-BR...
LANG = re.compile(r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*')
# The address of a link the author writes: https, and a host.
HTTPS = re.compile(r'https://[^\s/]')
# What may be written in braces after a passage or a link between notes: the language of its text,
# exactly so. The braces are compared as they are written, and not as the attrs plugin reads them:
# it drops part of what it reads without a word (ci/parser.py).
BRACES = re.compile(r'\{lang=%s\}' % LANG.pattern)
# A block of code in the body's HTML, for the word count.
BLOCK = re.compile(r'<pre[^>]*><code[^>]*>.*?</code></pre>', flags=re.S)
# Reading: words per minute, for each article's reading time. A word is letters or digits, with
# apostrophes and hyphens inside it (it’s, Aristotelian-Thomistic: one word each).
WORDS_PER_MINUTE = 230
WORD = re.compile(r"\w+(?:[’'-]\w+)*")
# The name of an image, which ends its address: written as a slug is, and of a kind every browser
# shows. Also what ci/articles.py takes for an image among the files of the folder.
IMAGE = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*\.(png|jpg|jpeg|webp)')
# What may stand before the first letter of a paragraph without being text: the opening of a mark.
OPENINGS = ('em_open', 'strong_open', 'link_open', 'span_open')
# What cannot be the drop cap, the first letter of the text set as a large initial in Cinzel (ADR 9).
NO_INITIAL = {'footnote_ref': 'the number of a footnote', 'code_inline': 'code'}
# The dash that opens an epigraph's source.
DASH = '—'
# The only tags Pygments may write around the pieces of a block of code: a span with its classes
# (k, c1, and names such as "l l-Scalar" in some languages), and its end.
PAINT = re.compile(r'<span class="[A-Za-z0-9 -]+">|</span>')
# Markup the parser did not read, which would be published as it is written: what it is, its
# pattern in a block's plain text, what to do about it in the body, and how its characters are
# written where they are the text (as in REFUSED, in ci/obsidian_syntax.py): with a backslash before
# each bracket of a footnote, since in an alternative text a ] would close the text.
LEFT = (
    ('a footnote that is cited and not defined', re.compile(r'\[\^[^\]\n]*\]'),
     'define it on a line of its own, as [^1]: the note, with a label without spaces', '\\[^1\\]'),
    ('an inline footnote that is not closed', re.compile(r'\^\['), 'close it, as in ^[the note]', '\\^['),
    ('a link or an image that could not be read', re.compile(r'\]\('),
     'look at its address (a space in it?) and at its text (a footnote, a marked passage or another link inside it?)', ']\\('),
)


def check_characters(text, where, first):
    """Refuses a control character in the body as it is in the file, before the parser reads it.
    first: the line of the file on which the body starts."""
    found = CONTROL.search(text)
    if found:
        raise ArticleError('%s: a control character, U+%04X, in the body (line %d of the file); it is not shown, and it would break the '
                           'feed or be replaced without a word: delete it' % (where, ord(found.group(0)), first + text.count('\n', 0, found.start())))


def left_as_text(plain):
    """The first passage of a plain text that is markup nobody read (LEFT), or that Obsidian reads as
    its own (REFUSED, in ci/obsidian_syntax.py): (where it starts, what it is with the passage as
    written, what to do about it in the body, how to write its characters as text), or None. In
    the passage, … stands for what is not text."""
    read = in_prose(plain)
    found = [(match.start(), '%s: %s' % (what, plain[match.start():match.end()].replace(HOLE, '…').replace('\n', ' ')), instead, escaped)
             for what, pattern, instead, escaped in LEFT + REFUSED for match in [pattern.search(read)] if match]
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
    """A passage in brackets, or a link between notes, marked with anything but its language: the
    braces after it, as they are written, are not {lang=...} with a language tag, once."""
    braces = token.meta.get('braces', ())
    return len(braces) != 1 or not BRACES.fullmatch(braces[0])


def braces_of(token):
    """The braces after a passage or a link between notes, as they are written, for the messages."""
    return ''.join(token.meta.get('braces', ()))


def not_published(where, what, line, instead, escaped):
    """The error for a mark that the site does not publish, in the body. what: what it is, with the
    passage; line: where it is, as spot() says it; instead: what to do about it; escaped: how its
    characters are written where they are the text."""
    return ArticleError('%s: %s (%s); %s; or, if the characters are the text, write %s or put them in code' % (where, what, line, instead, escaped))


def check_blocks(tokens, i, where, first):
    """Refuses what only the blocks tell, and not the text of one (ci/obsidian_syntax.py): the
    definition of a reference link, and a task."""
    token = tokens[i]
    if token.type == 'definition':
        what, _pattern, instead, escaped = DEFINITION
        raise not_published(where, '%s: [%s]:' % (what, token.meta['label'].replace('\n', ' ')), 'line %d of the file' % (first + token.map[0]), instead, escaped)
    if token.type != 'inline' or not token.map:
        return
    what, pattern, instead, escaped = TASK
    task = pattern.match(token.meta['plain']) if opens(tokens, i, 'list_item_open') else None
    if task:
        raise not_published(where, '%s: %s' % (what, task.group(0)), 'line %d of the file' % (first + token.map[0]), instead, escaped)


def check_body(tokens, env, where, first, images, notes):
    """Refuses what the body may not have, with the file and the line, and returns the names of the
    images it shows. env: what the parser recorded while it read the body; first: the line of the
    file on which the body starts (split, in ci/header.py); images: the path of each image in the
    articles' folder, by its name; notes: the address of each published note, by the name of its file without
    .md."""
    lines = check_notes(env, where, first)
    check_opening(tokens, where, first)
    shown = set()
    note = None  # the number of the footnote whose text is being read, once the body's own text is over
    for i, token in enumerate(tokens):
        check_blocks(tokens, i, where, first)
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
        if token.type == 'inline' and opens(tokens, i, 'blockquote_open') and CALLOUT.match(token.meta['plain']):
            raise ArticleError('%s: a callout: %s (line %d of the file); the site has no callouts and would publish the mark as text: '
                               'write a quotation, or a paragraph; or, if the characters are the text, write \\[!'
                               % (where, CALLOUT.match(token.meta['plain']).group(0), first + token.map[0]))
        if token.type == 'inline':  # the text of an inline footnote has no line of its own: it counts from where the note is written
            shown.update(check_text(token, where, first + (token.map[0] if token.map else env['written'][note]), images, notes))
    return sorted(shown)


def check_opening(tokens, where, first):
    """The first paragraph of the text, outside an epigraph or a list, begins with a letter of a word:
    the page sets it as the drop cap. A footnote's number would be set as one, bracket included, and a
    letter of code would leave the code for Cinzel, which has capitals only. No style can tell either
    from a paragraph that has one further on."""
    for i, token in enumerate(tokens):
        if token.type == 'footnote_block_open':
            return
        if token.type == 'paragraph_open' and token.level == 0 and token.tag == 'p':
            begins = [child for child in tokens[i + 1].children if child.type not in OPENINGS and (child.type != 'text' or child.content.strip())]
            if begins and begins[0].type in NO_INITIAL:
                raise ArticleError('%s: the text opens with %s (line %d of the file); its first letter is set as a large initial, and that is '
                                   'not one: begin with a word' % (where, NO_INITIAL[begins[0].type], first + token.map[0]))
            return


def opens(tokens, i, container):
    """Whether the block of text tokens[i] is the first of a quotation (container: blockquote_open)
    or of an item of a list (list_item_open): its first paragraph, or that paragraph made a heading
    by a line of - under it, which a callout's title can have."""
    if i < 2 or tokens[i - 2].type != container:
        return False
    opened = tokens[i - 1]
    return opened.type == 'paragraph_open' or (opened.type == 'heading_open' and not opened.markup.startswith('#'))


def check_code(block, where, line):
    """A block of code between ``` lines: after them, a language Pygments knows, or nothing; and,
    highlighted, it is still the code as written, in spans with a class and nothing else."""
    info = mdTrim(unescapeAll(block.info))  # read as markdown-it reads it when it writes the block: the name
    named = MD_TRIM_RE.split(info, maxsplit=1) if info else []  # checked here is the name looked up there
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
    that is plain text. line: where it is, as spot() says it. Keeps the width and height of the file,
    for the render, and returns its name."""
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
    size = IMAGE_SIZE.search(image.meta['plain'])
    if size:
        raise ArticleError('%s: its alternative text ends with a size, as Obsidian writes one (%s); the site shows an image at the size '
                           'of its file, and this would be read aloud with the text: leave it out; or, if the characters are the text, write \\|' % (what, size.group(0)))
    left = left_as_text(image.meta['plain'])
    if left:
        raise ArticleError('%s: in its alternative text, %s; it would be read aloud as it is written: take it out; or, if the characters are '
                           'the text, write %s' % (what, left[1], left[3]))
    try:
        image.meta['size'] = files.size(images[name])
    except files.ImageError as error:
        raise ArticleError('%s: %s' % (what, error)) from None
    return name


def check_note_link(link, where, line, notes):
    """A link between notes, [[note]] or [[note|text]]: the note is a published one, and the link
    carries nothing but the language of its text. Keeps, for the render, where it leads and what
    it says. line: where it is, as spot() says it."""
    what = '%s: %s (%s)' % (where, link.markup, line)
    if link.meta['embed']:
        raise ArticleError('%s: an embed; the site does not embed a note or a file: for an image, write ![what it shows](figure-name.png); '
                           'for a note, link it, as [[note]]' % what)
    address, text, problem = read_link(link.meta['inner'], notes)
    if problem:
        raise ArticleError('%s: %s' % (what, problem))
    if link.meta.get('braces') and marked_wrongly(link):
        raise ArticleError('%s: a link between notes marked with %s; only the language of its text is marked, written as in '
                           '[[note|telos]]{lang=grc-Latn}' % (what, braces_of(link)))
    link.meta.update(href=address, text=text)


def check_text(block, where, start, images, notes):
    """A block of text of the body (a paragraph, a heading, an item of a list, a footnote): its links,
    its images, its marked passages, and the markup left in it as text. start: the line of the file
    on which the block starts; images and notes: as in check_body. Returns the names of the images
    the block shows."""
    breaks, links, shown = 0, 0, []
    for token in block.children:
        if token.type in BREAKS:
            breaks += 1
        if token.type == 'image':
            shown.append(check_image(token, where, spot(start, block, breaks), images))
        if token.type == 'notelink':
            check_note_link(token, where, spot(start, block, breaks), notes)
        if token.type == 'link_open' and not HTTPS.match(str(token.attrGet('href') or '')):
            raise ArticleError('%s: link %r in the body (%s); article links are https:// only' % (where, token.attrGet('href'), spot(start, block, breaks)))
        links += token.nesting if token.type in ('link_open', 'link_close') else 0
        if token.type == 'footnote_ref' and links:
            raise ArticleError('%s: a footnote inside the text of a link (%s); the page would have a link inside a link: put the footnote after the link'
                               % (where, spot(start, block, breaks)))
        if token.type == 'span_open' and marked_wrongly(token):
            raise ArticleError('%s: passage marked with %s (%s); in the articles, only the language of a passage is marked, written as in '
                               '[Sapientis est ordinare]{lang=la}' % (where, braces_of(token), spot(start, block, breaks)))
    plain = block.meta['plain']
    left = left_as_text(plain)
    if left:
        raise not_published(where, left[1], spot(start, block, plain.count('\n', 0, left[0])), left[2], left[3])
    return shown


def title_of(md, title, where):
    """The title as text and as HTML: only text and passages marked with their language."""
    block = md.parseInline(title, {})[0]
    tokens = block.children or []
    left = left_as_text(block.meta['plain'])
    if left:  # the title has no code, and between double quotes YAML takes a \ for its own
        raise ArticleError('%s: title: %s: %s; it would be published as it is written: take it out; or, if the characters are the text, '
                           'write %s, or %s in a title between double quotes' % (where, title, left[1], left[3], left[3].replace('\\', '\\\\')))
    for token in tokens:
        if token.type not in ('text', 'span_open', 'span_close'):
            raise ArticleError('%s: title: %s: in the title, only the markup for the language of a passage, '
                               'as in [Sapientis est ordinare]{lang=la}' % (where, title))
        if token.type == 'span_open' and marked_wrongly(token):
            raise ArticleError('%s: title: passage marked with %s; only the language of a passage is marked, written as in '
                               '[Sapientis est ordinare]{lang=la}' % (where, braces_of(token)))
    text = ''.join(t.content for t in tokens if t.type == 'text')
    return text, Markup(md.renderer.render(tokens, md.options, {}))  # noqa: S704 -- markdown-it escapes the text and refuses raw HTML ('html': False)


def words(html):
    """The number of words in a piece of HTML: the text, without the tags. A tag separates two words,
    except in a block of code, where the tags are the pieces of the highlighting and fall inside
    words: there they are taken out, so that a block counts the same with a language and without."""
    text = BLOCK.sub(lambda block: ' %s ' % re.sub(r'<[^>]+>', '', block.group(0)), str(html))
    return len(WORD.findall(unescape(re.sub(r'<[^>]+>', ' ', text))))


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
