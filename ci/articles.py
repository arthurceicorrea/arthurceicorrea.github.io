"""Articles: reads the files in src/articles/ into one collection, and builds the feed.

Used by ci/build.py. Each article or research note is a Markdown file, one of a single collection
(ADR 17). Its address comes from the slug field of its header, /en/articles/<slug>/, and no longer
from the file's name, which is the note's title in Obsidian. Once published, the slug never
changes; the title and the file's name may.

Each file is a header and a body: this module reads the folder, hands the header to ci/header.py
and the body to ci/parser.py, which reads it, and to ci/body.py, which checks it, and keeps the
rules that span the collection. It reads every header before any body, since a body may name
another note, whichever comes first in the folder: a link between notes, [[note]], names the file
of a note and leads to the address of its slug.

The images of the articles are in the same folder, beside the notes that show them, as they are in
the vault. Each is copied as it is to the address of every article that shows it,
/en/articles/<slug>/<file>.

The build stops, with a message that names the file and the field, if two articles have the same
slug; if more than two articles have cv: true; if the folder has no article, since the home page
shows the newest one; or if the folder holds anything that is neither an article nor an image (a
folder included, whatever its name), or an image that no article shows; or if it holds a symbolic
link, whatever it is named and wherever it points, since the build would follow it and publish a
file that is not in the folder; or if the name of a note has a letter and its accent as two
characters, which look like one, since a link that names the note would not find it. What the header
and the body refuse is in their modules.
"""
import datetime
import os
import shutil
import types
import unicodedata
from xml.sax.saxutils import escape, quoteattr

from markupsafe import Markup

from body import IMAGE, check_body, check_characters, epigraph, reading_minutes, title_of, words
from header import ArticleError, check_header, read_header, split, text_of
from parser import addresses, markdown

CV_MAX = 2  # articles in the CV, at most
FOLDER = 'en/articles/'  # address of the article pages, after the domain: /en/articles/<slug>/
# The feed's identifiers (RFC 4151): they do not depend on the site's address. The date is that of
# the domain's purchase, when it already belonged to the author.
TAG = 'tag:arthurceicorrea.dev,2026-11-25:'
# The articles' dates are days, without a time; in the feed, which asks for a date and a time, each
# becomes midnight in the author's time zone (São Paulo).
ZONE = datetime.timezone(datetime.timedelta(hours=-3))
AUTHOR = 'Arthur Cei Corrêa'
# The licence of the articles (the License section of README.md): its short name and its address, which the
# sentence of the licence carries on each article's page and in the feed ([articles] licence, in en.toml).
LICENCE = types.SimpleNamespace(name='CC BY 4.0', url='https://creativecommons.org/licenses/by/4.0/')


def load(folder, today, categories, base, back):
    """The articles in folder, newest to oldest. categories: the categories an article may have (the
    keys of [categories] in the language files, from ci/content.py); base: the site's address, which
    the body's addresses carry in the feed; back: the name of the link from a footnote back to the
    text (ci/parser.py). Each article has slug (from the header, not the file's name), title (text),
    title_html (with the language of passages marked), date, updated (or None), modified (updated or
    date), kind (article or research), category, tags (a list, shown nowhere yet), linkedin (or None),
    cv (goes in the CV), summary (per language), path (en/articles/<slug>/, without the leading slash),
    html, the already transformed body as the feed carries it (whole, with the article's address in
    front of what the page writes as #fn1 and before the name of an image), epigraph, the epigraph set
    apart (or None), text, the body without the epigraph, both as the page shows them, words, the
    number of words in the body, minutes, the reading time, and images, the names of the images it
    shows."""
    md = markdown(back)
    names = sorted(os.listdir(folder))
    images = {name: os.path.join(folder, name) for name in names if IMAGE.fullmatch(name)}
    notes, files, by_name = [], {}, {}
    for name in names:  # first every header: a body may name another note, whichever comes first
        where = 'src/articles/' + name
        if os.path.islink(os.path.join(folder, name)):
            raise ArticleError('%s: a symbolic link; the build would follow it and publish the file it points to: put the file itself '
                               'in src/articles/' % where)
        if not (name in images or name.endswith('.md')) or not os.path.isfile(os.path.join(folder, name)):
            raise ArticleError('%s: src/articles/ holds only the articles, one .md file each, and their images, with names in lowercase '
                               'letters, digits and hyphens that end in .png, .jpg, .jpeg or .webp; and no folder' % where)
        if name in images:
            continue
        composed = unicodedata.normalize('NFC', name)
        if name != composed:
            at = next(i for i, letter in enumerate(name) if composed[i:i + 1] != letter)
            raise ArticleError('%s: the name of the file has characters that look like one and are not (%s, where %s is expected), as some systems '
                               'write an accent; a link that names the note would not find it: rename the note, typing that letter again'
                               % (where, ' '.join('U+%04X' % ord(c) for c in name[at:at + 2]), 'U+%04X' % ord(composed[at])))
        with open(os.path.join(folder, name), 'rb') as f:
            text = text_of(f.read(), where)
        header_text, body, first = split(text, where)
        header = check_header(read_header(header_text, where), where, today, categories)
        slug = header.slug
        if slug in files:
            raise ArticleError('%s: slug: %s is already the slug of %s; two articles cannot share an address' % (where, slug, files[slug]))
        files[slug] = where
        by_name[name[:-3]] = base + FOLDER + slug + '/'  # a link between notes names the file, and leads to the slug
        notes.append(types.SimpleNamespace(where=where, header=header, path=FOLDER + slug + '/', body=body, first=first))
    found, shown = [], set()
    for note in notes:
        where, header, path = note.where, note.header, note.path
        check_characters(note.body, where, note.first)
        env = {}  # what the parser records while it reads this body: one of its own per article
        tokens = md.parse(note.body, env)
        if not tokens:
            raise ArticleError('%s: the article\'s body is empty' % where)
        pictures = check_body(tokens, env, where, note.first, images, by_name)
        shown.update(pictures)
        html = md.renderer.render(tokens, md.options, addresses(path, base))
        quote, text = epigraph(md, tokens, addresses(path))
        count = words(html)
        title, title_html = title_of(md, header.title, where)
        found.append(types.SimpleNamespace(  # the body, the epigraph and the rest come already escaped
            slug=header.slug, title=title, title_html=title_html, date=header.date, updated=header.updated,
            modified=header.updated or header.date, kind=header.kind, category=header.category, tags=header.tags,
            linkedin=header.linkedin, cv=header.cv, summary=header.summary, path=path, lang='en',
            html=Markup(html), epigraph=quote, text=text,  # noqa: S704 -- rendered by markdown-it, escaped
            words=count, minutes=reading_minutes(count), images=pictures))
    unused = sorted(set(images) - shown)
    if unused:
        raise ArticleError('src/articles/%s: an image that no article shows; show it in one, as in ![what it shows](%s), or delete it'
                           % (unused[0], unused[0]))
    if not found:
        raise ArticleError('src/articles/: no article; the home page shows the newest one')
    marked = [a.slug for a in found if a.cv]
    if len(marked) > CV_MAX:
        raise ArticleError('src/articles/: %d articles with cv: true (%s); the CV takes %d at most'
                           % (len(marked), ', '.join(sorted(marked)), CV_MAX))
    return sorted(found, key=lambda a: (a.date, a.slug), reverse=True)


def copy_images(articles, folder, out):
    """Copies each article's images, as they are, from the articles' folder to the article's own
    address in the site being written in out: /en/articles/<slug>/<file>. It never replaces a file."""
    for article in articles:
        for name in article.images:
            target = os.path.join(out, article.path, name)
            if os.path.exists(target):
                raise ArticleError('src/articles/%s: the site already has a file at /%s%s' % (name, article.path, name))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(os.path.join(folder, name), target)


def stamp(day):
    """The feed's date and time (RFC 3339): midnight of the day, in the author's time zone."""
    return datetime.datetime.combine(day, datetime.time(), ZONE).isoformat()


def feed(articles, base, title, licence):
    """A single Atom feed, in English: the summary and full text of each article, the author, the dates
    and the licence. licence is the sentence the article's page ends with, with {licence} where the name
    of the licence goes; here, as plain text, the licence's address comes after it. Each entry carries
    it in its own <rights>, so that an entry copied out of the feed keeps it."""
    updated = max(a.modified for a in articles)
    rights = licence.replace('{licence}', '%s, %s' % (LICENCE.name, LICENCE.url))
    entries = ''.join(
        '  <entry>\n'
        '    <id>%s</id>\n'
        '    <title>%s</title>\n'
        '    <link rel="alternate" type="text/html" href=%s/>\n'
        '    <published>%s</published>\n'
        '    <updated>%s</updated>\n'
        '    <rights>%s</rights>\n'
        '    <summary>%s</summary>\n'
        '    <content type="html">%s</content>\n'
        '  </entry>\n' % (TAG + a.slug, escape(a.title), quoteattr(base + a.path), stamp(a.date), stamp(a.modified), escape(rights),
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
