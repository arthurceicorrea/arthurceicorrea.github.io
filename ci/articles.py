"""Articles: reads src/articles/<slug>.md, checks the header, transforms the body and builds the feed.

Used by ci/build.py. Each article is a Markdown file whose name is its address (the slug):
/en/articles/<slug>/. Once published, the slug never changes; the title may.

The file starts with a header in TOML between two +++ lines:

    +++
    title = "Title, in English"
    date = 2026-08-24              # publication date, without quotes
    # updated = 2026-…            (optional: date of the last revision)
    # linkedin = "https://www.linkedin.com/pulse/…"   (optional: where the text also came out)
    # cv = true                    (optional: the article goes in the CV; two at most)

    [summary]                      # summary in the four languages: it is presentation
    en = "…"
    pt = "…"
    es = "…"
    it = "…"
    +++

Then comes the body, in Markdown (CommonMark), written as prose, with typographic quotes and
dashes written directly. HTML written in the text comes out escaped: no article brings in
<script>, style= or on…=, and the security policy holds with no exception.

The only markup beyond CommonMark is the language of a passage that is not in English, required
by WCAG (3.1.2, language of parts): [Sapientis est ordinare]{lang=la} becomes
<span lang="la">Sapientis est ordinare</span>, and *[telos]{lang=grc-Latn}*, the same in italics.
It comes from the attrs plugin of mdit-py-plugins, which would accept any attribute; here only
lang is accepted. The title accepts only that markup: title = "[Sapientis est ordinare]{lang=la}: A Personal…".
Where the title goes as text (<title>, preview, structured data, feed), the markup is removed.

A quotation (>) that opens the body is the article's epigraph: the page sets it apart, like the
one on the Gratiarum actio page, to the right and in italics. If the quotation's last paragraph
starts with a dash (— Saint Thomas Aquinas, …), it is the source, and goes under the quotation
(figcaption). In the feed, the quotation is still the first thing in the text.

The reading time, which the page shows under the date, comes from the number of words in the
already transformed body (the title is left out), at WORDS_PER_MINUTE words per minute, rounded
up, at least 1 minute.

The build stops, with a message that names the file and the field, if: the file name does not
follow the slug rule; title, date or one of the four summaries is missing; a summary is empty;
the date is invalid or in the future; there is an unknown field; the body has a level-1 heading
(the title comes from the header), an image (outside this stage), a link that is not https, or a
passage marked with any attribute besides lang; if more than two articles have cv = true; or if the
folder has no article, since the home page shows the newest one.
"""
import datetime
import math
import os
import re
import tomllib
import types
from html import unescape
from xml.sax.saxutils import escape, quoteattr

from markdown_it import MarkdownIt
from markupsafe import Markup
from mdit_py_plugins.attrs import attrs_plugin

# file name without .md: lowercase letters without accents and digits, words separated by hyphens
SLUG = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
FENCE = '+++'
SUMMARY_CODES = ('en', 'pt', 'es', 'it')
FIELDS = {'title', 'date', 'updated', 'linkedin', 'summary', 'cv'}
CV_MAX = 2  # articles in the CV, at most
# language tag (BCP 47) of a passage: la, grc-Latn, pt-BR...
LANG = re.compile(r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*')
FOLDER = 'en/articles/'  # address of the article pages, after the domain: /en/articles/<slug>/
# The feed's identifiers (RFC 4151): they do not depend on the site's address. The date is that of
# the domain's purchase, when it already belonged to the author.
TAG = 'tag:arthurceicorrea.dev,2026-11-25:'
# The articles' dates are days, without a time; in the feed, which asks for a date and a time, each
# becomes midnight in the author's time zone (São Paulo).
ZONE = datetime.timezone(datetime.timedelta(hours=-3))
AUTHOR = 'Arthur Cei Corrêa'
# Reading: words per minute, for each article's reading time. A word is letters or digits, with
# apostrophes and hyphens inside it (it’s, Aristotelian-Thomistic: one word each).
WORDS_PER_MINUTE = 230
WORD = re.compile(r"\w+(?:[’'-]\w+)*")
# The dash that opens an epigraph's source.
DASH = '—'
# linkedin field: only LinkedIn articles (the prefix is also in ALLOWED_EXTERNAL, in tests/helpers.py)
LINKEDIN = 'https://www.linkedin.com/pulse/'


class ArticleError(Exception):
    """An article with a problem; the message names the file and the field."""


def markdown():
    """CommonMark, with the text's HTML escaped and no automatic typographic conversion. Attributes
    in braces only after a passage in brackets ([...]{lang=la}); after links, images and code, they
    stay as text."""
    md = MarkdownIt('commonmark', {'html': False, 'xhtmlOut': False, 'typographer': False})
    return md.use(attrs_plugin, after=('span_close',), spans=True)


def split(text, where):
    """Separates the header (TOML between +++ lines) from the body."""
    lines = text.split('\n')
    if not lines or lines[0].strip() != FENCE:
        raise ArticleError('%s: the file must start with the header, between two %s lines' % (where, FENCE))
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == FENCE:
            return '\n'.join(lines[1:i]), '\n'.join(lines[i + 1:])
    raise ArticleError('%s: the %s line that closes the header is missing' % (where, FENCE))


def day(header, field, where, today, required=True):
    value = header.get(field)
    if value is None:
        if required:
            raise ArticleError('%s: the field %s is missing (for example, %s = 2026-08-24, without quotes)' % (where, field, field))
        return None
    if type(value) is not datetime.date:
        raise ArticleError('%s: %s = %r is not a date; write only the day, without quotes, as %s = 2026-08-24' % (where, field, value, field))
    if value > today:
        raise ArticleError('%s: %s = %s is in the future' % (where, field, value.isoformat()))
    return value


def check_header(header, where, today):
    unknown = sorted(set(header) - FIELDS)
    if unknown:
        raise ArticleError('%s: unknown field in the header: %s (the fields are %s)' % (where, ', '.join(unknown), ', '.join(sorted(FIELDS))))
    title = header.get('title')
    if not isinstance(title, str) or not title.strip():
        raise ArticleError('%s: the field title, the article\'s title in English, is missing' % where)
    date = day(header, 'date', where, today)
    updated = day(header, 'updated', where, today, required=False)
    if updated and updated < date:
        raise ArticleError('%s: updated = %s is earlier than date = %s' % (where, updated, date))
    linkedin = header.get('linkedin')
    if linkedin is not None and not (isinstance(linkedin, str) and linkedin.startswith(LINKEDIN)):
        raise ArticleError('%s: linkedin = %r should be a LinkedIn article, %s…' % (where, linkedin, LINKEDIN))
    summary = header.get('summary')
    if not isinstance(summary, dict):
        raise ArticleError('%s: the table [summary] is missing, with the summary in %s' % (where, ', '.join(SUMMARY_CODES)))
    for code in SUMMARY_CODES:
        text = summary.get(code)
        if not isinstance(text, str) or not text.strip():
            raise ArticleError('%s: the summary summary.%s is missing or empty' % (where, code))
    cv = header.get('cv', False)
    if type(cv) is not bool:
        raise ArticleError('%s: cv = %r; write cv = true (the article goes in the CV) or delete the line' % (where, cv))
    extra = sorted(set(summary) - set(SUMMARY_CODES))
    if extra:
        raise ArticleError('%s: summary in an unknown language: summary.%s' % (where, ', summary.'.join(extra)))
    return title.strip(), date, updated, linkedin, cv, {code: summary[code].strip() for code in SUMMARY_CODES}


def tokens_of(tokens):
    for token in tokens:
        yield token
        yield from tokens_of(token.children or [])


def check_body(tokens, where):
    for token in tokens_of(tokens):
        line = ' (line %d of the body)' % (token.map[0] + 1) if token.map else ''
        if token.type == 'heading_open' and token.tag == 'h1':
            raise ArticleError('%s: level-1 heading (#) in the body%s; the article\'s title comes from the header, '
                               'and the subheadings start at ##' % (where, line))
        if token.type == 'image':
            raise ArticleError('%s: image in the body (%s); images in articles are not accepted yet' % (where, token.attrGet('src')))
        if token.type == 'link_open' and not str(token.attrGet('href') or '').startswith('https://'):
            raise ArticleError('%s: link %r in the body; article links are https:// only' % (where, token.attrGet('href')))
        if token.type == 'span_open':
            extra = sorted(set(token.attrs) - {'lang'})
            lang = str(token.attrGet('lang') or '')
            if extra or not LANG.fullmatch(lang):
                raise ArticleError('%s: passage marked with %s; in the articles, only the language of a passage is marked, as in '
                                   '[Sapientis est ordinare]{lang=la}' % (where, dict(token.attrs)))


def title_of(md, title, where):
    """The title as text and as HTML: only text and passages marked with their language."""
    tokens = md.parseInline(title)[0].children or []
    for token in tokens:
        if token.type not in ('text', 'span_open', 'span_close'):
            raise ArticleError('%s: title = %r: in the title, only the markup for the language of a passage, '
                               'as in [Sapientis est ordinare]{lang=la}' % (where, title))
    check_body(tokens, where)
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


def load(folder, today):
    """The articles in folder, newest to oldest. Each has slug, title (text),
    title_html (with the language of passages marked), date,
    updated (or None), modified (updated or date), linkedin (or None), cv (goes in the CV), summary (per language),
    path (/en/articles/<slug>/, without the leading slash), html, the already transformed body (the feed's),
    epigraph, the epigraph set apart (or None), text, the body without the epigraph, words, the number of
    words in the body, and minutes, the reading time."""
    md = markdown()
    found = []
    for name in sorted(os.listdir(folder)):
        where = 'src/articles/' + name
        if not name.endswith('.md'):
            raise ArticleError('%s: src/articles/ holds only articles, one .md file each' % where)
        slug = name[:-3]
        if not SLUG.fullmatch(slug):
            raise ArticleError('%s: the file name is the article\'s address; use only lowercase letters without accents, '
                               'digits and hyphens between the words, as in from-purism-to-prudence.md' % where)
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            text = f.read()
        header_text, body = split(text, where)
        try:
            header = tomllib.loads(header_text)
        except tomllib.TOMLDecodeError as error:
            raise ArticleError('%s: the header is not valid TOML: %s' % (where, error)) from None
        title, date, updated, linkedin, cv, summary = check_header(header, where, today)
        tokens = md.parse(body)
        if not tokens:
            raise ArticleError('%s: the article\'s body is empty' % where)
        check_body(tokens, where)
        html = md.renderer.render(tokens, md.options, {})
        quote, text = epigraph(md, tokens)
        count = words(html)
        title, title_html = title_of(md, title, where)
        found.append(types.SimpleNamespace(  # the body, the epigraph and the rest come already escaped
            slug=slug, title=title, title_html=title_html, date=date, updated=updated, modified=updated or date, linkedin=linkedin, cv=cv,
            summary=summary, path=FOLDER + slug + '/', lang='en', html=Markup(html), epigraph=quote, text=text,  # noqa: S704 -- rendered by markdown-it, escaped
            words=count, minutes=reading_minutes(count)))
    if not found:
        raise ArticleError('src/articles/: no article; the home page shows the newest one')
    marked = [a.slug for a in found if a.cv]
    if len(marked) > CV_MAX:
        raise ArticleError('src/articles/: %d articles with cv = true (%s); the CV takes %d at most'
                           % (len(marked), ', '.join(sorted(marked)), CV_MAX))
    return sorted(found, key=lambda a: (a.date, a.slug), reverse=True)


def stamp(day):
    """The feed's date and time (RFC 3339): midnight of the day, in the author's time zone."""
    return datetime.datetime.combine(day, datetime.time(), ZONE).isoformat()


def feed(articles, base, title):
    """A single Atom feed, in English: the summary and full text of each article, the author and the dates."""
    updated = max(a.modified for a in articles)
    entries = ''.join(
        '  <entry>\n'
        '    <id>%s</id>\n'
        '    <title>%s</title>\n'
        '    <link rel="alternate" type="text/html" href=%s/>\n'
        '    <published>%s</published>\n'
        '    <updated>%s</updated>\n'
        '    <summary>%s</summary>\n'
        '    <content type="html">%s</content>\n'
        '  </entry>\n' % (TAG + a.slug, escape(a.title), quoteattr(base + a.path), stamp(a.date), stamp(a.modified),
                          escape(a.summary['en']), escape(str(a.html)))
        for a in articles)
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">\n'
            '  <id>%sarticles</id>\n'
            '  <title>%s</title>\n'
            '  <link rel="self" type="application/atom+xml" href=%s/>\n'
            '  <link rel="alternate" type="text/html" href=%s/>\n'
            '  <updated>%s</updated>\n'
            '  <author>\n    <name>%s</name>\n    <uri>%s</uri>\n  </author>\n'
            '%s</feed>\n') % (TAG, escape(title), quoteattr(base + 'feed.xml'), quoteattr(base + FOLDER),
                              stamp(updated), escape(AUTHOR), escape(base), entries)
