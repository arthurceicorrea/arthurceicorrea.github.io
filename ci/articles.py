"""Articles: reads the files in src/articles/ into one collection, and builds the feed.

Used by ci/build.py. Each article or research note is a Markdown file, one of a single collection
(ADR 17). Its address comes from the slug field of its header, /en/articles/<slug>/, and no longer
from the file's name, which is the note's title in Obsidian. Once published, the slug never
changes; the title and the file's name may.

Each file is a header and a body: this module reads the folder, hands the header to ci/header.py
and the body to ci/body.py, and keeps the rules that span the collection.

The build stops, with a message that names the file and the field, if two articles have the same
slug; if more than two articles have cv: true; or if the folder has no article, since the home page
shows the newest one. What the header and the body refuse is in their modules.
"""
import datetime
import os
import types
from xml.sax.saxutils import escape, quoteattr

from markupsafe import Markup

from body import check_body, epigraph, markdown, reading_minutes, title_of, words
from header import ArticleError, check_header, read_header, split

CV_MAX = 2  # articles in the CV, at most
FOLDER = 'en/articles/'  # address of the article pages, after the domain: /en/articles/<slug>/
# The feed's identifiers (RFC 4151): they do not depend on the site's address. The date is that of
# the domain's purchase, when it already belonged to the author.
TAG = 'tag:arthurceicorrea.dev,2026-11-25:'
# The articles' dates are days, without a time; in the feed, which asks for a date and a time, each
# becomes midnight in the author's time zone (São Paulo).
ZONE = datetime.timezone(datetime.timedelta(hours=-3))
AUTHOR = 'Arthur Cei Corrêa'


def load(folder, today, categories, base, back):
    """The articles in folder, newest to oldest. categories: the categories an article may have (the
    keys of [categories] in the language files, from ci/content.py); base: the site's address, which
    the body's addresses carry in the feed; back: the name of the link from a footnote back to the
    text (ci/body.py). Each article has slug (from the
    header, not the file's name), title (text), title_html (with the language of passages marked), date,
    updated (or None), modified (updated or date), kind (article or research), category, tags (a list,
    shown nowhere yet), linkedin (or None), cv (goes in the CV), summary (per language),
    path (/en/articles/<slug>/, without the leading slash), html, the already transformed body as the feed
    carries it (whole, with the article's address in front of what the page writes as #fn1),
    epigraph, the epigraph set apart (or None), text, the body without the epigraph, words, the number of
    words in the body, and minutes, the reading time."""
    md = markdown(back)
    found, files = [], {}
    for name in sorted(os.listdir(folder)):
        where = 'src/articles/' + name
        if not name.endswith('.md'):
            raise ArticleError('%s: src/articles/ holds only articles, one .md file each' % where)
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            text = f.read()
        header_text, body, first = split(text, where)
        header = check_header(read_header(header_text, where), where, today, categories)
        slug = header.slug
        if slug in files:
            raise ArticleError('%s: slug: %s is already the slug of %s; two articles cannot share an address' % (where, slug, files[slug]))
        files[slug] = where
        env = {}  # what the parser records while it reads this body: one of its own per article
        tokens = md.parse(body, env)
        if not tokens:
            raise ArticleError('%s: the article\'s body is empty' % where)
        check_body(tokens, env, where, first)
        html = md.renderer.render(tokens, md.options, {'page': base + FOLDER + slug + '/'})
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
