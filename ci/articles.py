"""Articles: reads the files in src/articles/, checks the header, transforms the body and builds the feed.

Used by ci/build.py. Each article or research note is a Markdown file, one of a single collection
(ADR 17). Its address comes from the slug field of its header, /en/articles/<slug>/, and no longer
from the file's name, which is the note's title in Obsidian. Once published, the slug never
changes; the title and the file's name may.

The file starts with a header in YAML between two --- lines, as Obsidian writes it:

    ---
    title: "Title, in English"     # in quotes if it has a colon or starts with [
    slug: from-purism-to-prudence  # the address: lowercase letters, digits and hyphens; one per article
    date: 2026-08-24               # publication date, without quotes
    # updated: 2026-…             (optional: date of the last revision)
    kind: article                  # article or research
    category: devops               # one of the keys of [categories] in src/content/<language>.toml
    # tags: [one, two]            (optional: a list of texts; checked and kept, shown nowhere yet)
    summary:                       # summary in the four languages: it is presentation
      en: "…"
      pt: "…"
      es: "…"
      it: "…"
    publish: true                  # required: only a note that says so is published
    # cv: true                    (optional: the article goes in the CV; two at most)
    # linkedin: "https://www.linkedin.com/pulse/…"   (optional: where the text also came out)
    ---

The header is read with PyYAML's safe loader, and the type of each field is checked, since YAML
reads some values differently from what was meant: an unquoted no is false, 2026 is a number, a
day in quotes is a text. A value of another type, an empty field, a YAML tag (!!str) and a field
written twice are refused, never repaired (ADR 16).

Then comes the body, in Markdown (CommonMark), written as prose, with typographic quotes and
dashes written directly. HTML written in the text comes out escaped: no article brings in
<script>, style= or on…=, and the security policy holds with no exception.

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

The build stops, with a message that names the file and the field, if: the header is missing or
is not valid YAML; a required field is missing; a field is empty or of another type; the slug does
not follow its rule, or two articles have the same one; the kind is neither article nor research;
the category is not in the language files; publish is not true; the date is in the future; there
is an unknown field; the body has a level-1 heading (the title comes from the header), an image
(not accepted yet), a link that is not https, or a passage marked with any attribute besides lang;
if more than two articles have cv: true; or if the folder has no article, since the home page shows
the newest one.
"""
import datetime
import math
import os
import re
import types
from html import unescape
from xml.sax.saxutils import escape, quoteattr

import yaml
from markdown_it import MarkdownIt
from markupsafe import Markup
from mdit_py_plugins.attrs import attrs_plugin

# the slug field: lowercase letters without accents and digits, words separated by hyphens
SLUG = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
FENCE = '---'
SUMMARY_CODES = ('en', 'pt', 'es', 'it')
# The header's fields (ADR 17), and what each required one is, for the message that says it is missing.
REQUIRED = {
    'title': 'the title, in English, as in title: "A title"',
    'slug': 'the address, as in slug: from-purism-to-prudence',
    'date': 'the day of publication, as in date: 2026-08-24, without quotes',
    'kind': 'kind: article or kind: research',
    'category': 'one of the categories in src/content/',
    'summary': 'the summary in en, pt, es and it',
    'publish': 'publish: true, which only a note meant to be published has',
}
FIELDS = (*REQUIRED, 'updated', 'tags', 'cv', 'linkedin')
KINDS = ('article', 'research')
# The types a field may have, by the name the messages give them (a day is a date without a time),
# and how to write each, for the message that refuses a value YAML read as another type.
TYPES = {'a text': str, 'a day': datetime.date, 'true or false': bool, 'a list': list, 'a table': dict}
HOW = {'a text': 'put it in quotes (without them, YAML reads no, yes, on and off as true or false, and 2026 as a number)', 'a day': 'write only the day, without quotes, as 2026-08-24',
       'true or false': 'write true or false, without quotes', 'a list': 'write it as [one, two]',
       'a table': 'write each of its fields on a line of its own, indented'}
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
    """Separates the header (YAML between --- lines) from the body."""
    lines = text.split('\n')
    if not lines or lines[0].strip() != FENCE:
        raise ArticleError('%s: the file must start with the header, in YAML between two %s lines' % (where, FENCE))
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == FENCE:
            return '\n'.join(lines[1:i]), '\n'.join(lines[i + 1:])
    raise ArticleError('%s: the %s line that closes the header is missing' % (where, FENCE))


def twice(node, where, seen):
    """Refuses a field written twice, in the header or in a table inside it: YAML would keep the last."""
    if id(node) in seen:  # a node reached again through an alias
        return
    seen.add(id(node))
    if isinstance(node, yaml.MappingNode):
        names = set()
        for key, value in node.value:
            if isinstance(key, yaml.ScalarNode):
                if key.value in names:
                    raise ArticleError('%s: %s is written twice in the header (line %d of the file); YAML would keep only the last'
                                       % (where, key.value, key.start_mark.line + 2))
                names.add(key.value)
            twice(value, where, seen)
    elif isinstance(node, yaml.SequenceNode):
        for item in node.value:
            twice(item, where, seen)


def read_header(text, where):
    """The header as YAML reads it, with the safe loader: a table of fields. A YAML tag and a field
    written twice, which the loader would take in silence, are refused. The header's first line is
    the file's second."""
    try:
        for event in yaml.parse(text, Loader=yaml.SafeLoader):
            if getattr(event, 'tag', None):
                raise ArticleError('%s: YAML tag %s in the header (line %d of the file); the header takes no tags, only values'
                                   % (where, event.tag, event.start_mark.line + 2))
        twice(yaml.compose(text, Loader=yaml.SafeLoader), where, set())
        header = yaml.safe_load(text)
    except yaml.YAMLError as error:
        mark = getattr(error, 'problem_mark', None)
        raise ArticleError('%s: the header is not valid YAML%s: %s; a text with a colon, or one that starts with [ or {, goes in quotes'
                           % (where, ' (line %d of the file)' % (mark.line + 2) if mark else '', getattr(error, 'problem', None) or error)) from None
    if not isinstance(header, dict):
        raise ArticleError('%s: the header should be a table of fields, as in title: "A title", and is %s' % (where, read_as(header)))
    return header


def read_as(value):
    """What YAML read a value as, as the messages name it."""
    if value is None:
        return 'empty'
    if isinstance(value, datetime.datetime):  # before date: a date with a time is also a date
        return 'a date with a time'
    if isinstance(value, bool):  # before int: in Python, a bool is also an int
        return 'true or false'
    for name, kind in TYPES.items():
        if isinstance(value, kind):
            return name
    return 'a number'


def checked(value, label, where, expected, required=True):
    """A value of the type it must have (a name in TYPES). Refuses an empty one, and one that YAML
    read as another type: an unquoted no is false, 2026 is a number, a day in quotes is a text."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ArticleError('%s: %s is empty; write its value%s' % (where, label, '' if required else ' or delete the line'))
    if type(value) is not TYPES[expected]:
        shown = str(value).lower() if isinstance(value, (bool, datetime.date)) else repr(value)  # false, 2026-08-24 10:00:00
        raise ArticleError('%s: %s should be %s, and YAML read it as %s: %s; %s' % (where, label, expected, read_as(value), shown, HOW[expected]))
    return value


def field(table, name, where, expected, required=True, label=None):
    """The value of a field of the header, or of a table in it, checked; None if it is optional and absent."""
    if name in table:
        return checked(table[name], label or name, where, expected, required)
    if required:
        raise ArticleError('%s: the field %s is missing%s' % (where, label or name, ' (%s)' % REQUIRED[name] if name in REQUIRED else ''))
    return None


def day(header, name, where, today, required=True):
    value = field(header, name, where, 'a day', required)
    if value and value > today:
        raise ArticleError('%s: %s: %s is in the future' % (where, name, value.isoformat()))
    return value


def check_header(header, where, today, categories):
    """The header's fields, checked: a namespace with title, slug, date, updated, kind, category, tags,
    summary, cv and linkedin. categories: the categories an article may have (ci/content.py)."""
    unknown = sorted(str(name) for name in header if name not in FIELDS)
    if unknown:
        raise ArticleError('%s: unknown field in the header: %s (the fields are %s)' % (where, ', '.join(unknown), ', '.join(FIELDS)))
    title = field(header, 'title', where, 'a text').strip()
    slug = field(header, 'slug', where, 'a text')
    if not SLUG.fullmatch(slug):
        raise ArticleError('%s: slug: %s is the article\'s address; use only lowercase letters without accents, digits and '
                           'hyphens between the words, as in from-purism-to-prudence' % (where, slug))
    date = day(header, 'date', where, today)
    updated = day(header, 'updated', where, today, required=False)
    if updated and updated < date:
        raise ArticleError('%s: updated: %s is earlier than date: %s' % (where, updated, date))
    kind = field(header, 'kind', where, 'a text')
    if kind not in KINDS:
        raise ArticleError('%s: kind: %s should be one of: %s' % (where, kind, ', '.join(KINDS)))
    category = field(header, 'category', where, 'a text')
    if category not in categories:
        raise ArticleError('%s: category: %s is not a category; those in [categories], in src/content/<language>.toml, are: %s'
                           % (where, category, ', '.join(categories)))
    tags = field(header, 'tags', where, 'a list', required=False) or []
    for i, tag in enumerate(tags, 1):
        checked(tag, 'tags[%d]' % i, where, 'a text')
    summary = field(header, 'summary', where, 'a table')
    extra = sorted(str(code) for code in summary if code not in SUMMARY_CODES)
    if extra:
        raise ArticleError('%s: summary in an unknown language: summary.%s' % (where, ', summary.'.join(extra)))
    summary = {code: field(summary, code, where, 'a text', label='summary.' + code).strip() for code in SUMMARY_CODES}
    if field(header, 'publish', where, 'true or false') is not True:
        raise ArticleError('%s: publish: false; only a note with publish: true is published, and one without it stays out of src/articles/' % where)
    cv = field(header, 'cv', where, 'true or false', required=False) or False
    linkedin = field(header, 'linkedin', where, 'a text', required=False)
    if linkedin is not None and not linkedin.startswith(LINKEDIN):
        raise ArticleError('%s: linkedin: %s should be a LinkedIn article, %s…' % (where, linkedin, LINKEDIN))
    return types.SimpleNamespace(title=title, slug=slug, date=date, updated=updated, kind=kind, category=category, tags=tags,
                                 summary=summary, cv=cv, linkedin=linkedin)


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
            raise ArticleError('%s: title: %s: in the title, only the markup for the language of a passage, '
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


def load(folder, today, categories):
    """The articles in folder, newest to oldest. categories: the categories an article may have (the
    keys of [categories] in the language files, from ci/content.py). Each article has slug (from the
    header, not the file's name), title (text), title_html (with the language of passages marked), date,
    updated (or None), modified (updated or date), kind (article or research), category, tags (a list,
    shown nowhere yet), linkedin (or None), cv (goes in the CV), summary (per language),
    path (/en/articles/<slug>/, without the leading slash), html, the already transformed body (the feed's),
    epigraph, the epigraph set apart (or None), text, the body without the epigraph, words, the number of
    words in the body, and minutes, the reading time."""
    md = markdown()
    found, files = [], {}
    for name in sorted(os.listdir(folder)):
        where = 'src/articles/' + name
        if not name.endswith('.md'):
            raise ArticleError('%s: src/articles/ holds only articles, one .md file each' % where)
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            text = f.read()
        header_text, body = split(text, where)
        header = check_header(read_header(header_text, where), where, today, categories)
        slug = header.slug
        if slug in files:
            raise ArticleError('%s: slug: %s is already the slug of %s; two articles cannot share an address' % (where, slug, files[slug]))
        files[slug] = where
        tokens = md.parse(body)
        if not tokens:
            raise ArticleError('%s: the article\'s body is empty' % where)
        check_body(tokens, where)
        html = md.renderer.render(tokens, md.options, {})
        quote, text = epigraph(md, tokens)
        count = words(html)
        title, title_html = title_of(md, header.title, where)
        found.append(types.SimpleNamespace(  # the body, the epigraph and the rest come already escaped
            slug=slug, title=title, title_html=title_html, date=header.date, updated=header.updated,
            modified=header.updated or header.date, kind=header.kind, category=header.category, tags=header.tags,
            linkedin=header.linkedin, cv=header.cv, summary=header.summary, path=FOLDER + slug + '/', lang='en',
            html=Markup(html), epigraph=quote, text=text,  # noqa: S704 -- rendered by markdown-it, escaped
            words=count, minutes=reading_minutes(count)))
    if not found:
        raise ArticleError('src/articles/: no article; the home page shows the newest one')
    marked = [a.slug for a in found if a.cv]
    if len(marked) > CV_MAX:
        raise ArticleError('src/articles/: %d articles with cv: true (%s); the CV takes %d at most'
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
