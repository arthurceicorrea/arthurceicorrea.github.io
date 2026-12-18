"""Builds the published folder (_site) from the repository.

- Reads the texts from src/content/<language>.toml (ci/content.py) and stops, with a message, if a
  text is missing, of another kind or empty, or if two pages or two sections would share an address
  or an anchor.
- Reads which projects show, and in what order, from src/pins.toml (ci/pins.py), and stops, with a
  message, if one of them has no texts in a language, or if the list has a problem. The page shows
  them all, and the CV, the first four. Each group of skills used in a project links, on the page, to
  the project's repository on GitHub, pinned or not (ci/content.py); the CV has no room for the links.
- Builds each page from a template (Jinja2) that extends src/layout.html, which holds the
  <head>, the language switcher and the footer, shared by all of them. The pages are in a
  single table, PAGES: each entry gives the template and the address of each language, and
  from it come the build, the canonical address, the language versions (hreflang) and the
  sitemap:
  - src/page.html, the portfolio: /pt/, /en/, /es/, /it/, only that language's edition, with
    the language fixed, and the title, description, canonical address and share preview (Open
    Graph) in that language; and the home page, the English edition, marked with data-home: the
    language script takes other visitors to the page in their language;
  - src/gratiarum.html, the Gratiarum actio page: /pt/gratiarum-actio/ and the other three, one
    edition each, with the language fixed, and addresses of its own per language (the default
    is the English edition);
  - src/privacy.html, the privacy page: /pt/privacidade/, /en/privacy/, /es/privacidad/ and
    /it/privacy/, with the address translated in each language file;
  - src/articles.html, the article lists: /pt/artigos/, /en/articles/, /es/articulos/ and
    /it/articoli/, with the address translated in each language file;
  - src/article.html, each article: /en/articles/<slug>/, in English only and with no versions
    in other languages (no hreflang); the language switcher leads to the lists in the other
    languages.
- Reads the articles from src/articles/ (ci/articles.py, with ci/header.py, ci/parser.py,
  ci/body.py, ci/images.py and ci/obsidian_syntax.py), each with its address in the slug field of its header,
  and stops, with a message that names the file and the field or the line, if one of them has a
  problem. Copies each article's images to its address, and writes the Atom feed, /feed.xml, with
  all the articles.
- Builds the 404 page from src/404.html, with the four editions: the language script shows
  the visitor's.
- Copies the files in static/ as they are: fonts, images, vCard and indexing files.
- Prints the four CVs to PDF (A4) from the template src/cv.html, with the same texts as the
  page: opens each one in Chrome (Playwright) and prints it into /cv/. The CV's HTML is not
  published, only the PDF.
- Builds /assets/: joins the files in src/css/ into site.css (and into 404.css, for the error
  page), in the order of the layers (@layer), and copies the scripts in src/js/.
- Writes sitemap.xml from the same table: each page, with its versions in the other languages
  (hreflang) and the default (x-default); the lists and the articles, with the date of the last
  change (lastmod), and the articles without versions, since they exist only in English.
- Fills in the footer the date of the last update (that of the last commit) and the year, and
  writes version.txt with the published commit, which the monitoring checks on the live site.

The build is split into modules, one per responsibility (ADR 18): ci/content.py (the texts, their
parity, the addresses, the anchors, the projects and the labels of the kinds and of the categories), ci/pins.py (the list of the
projects that show, and their texts in its order), ci/articles.py (the collection of articles,
their images and the feed), ci/header.py (the header of an article), ci/parser.py (the Markdown of
its body, read and written in HTML), ci/body.py (the checks of the body, the title, the epigraph and
the reading time), ci/images.py (the size of an image, and whether its file may be published),
ci/obsidian_syntax.py (the link between notes and the list of Obsidian's syntax
that is refused), and this script, which still holds the rest and calls them in order. A part leaves
this script when a stage changes it.

Usage: python ci/build.py [--content FOLDER] [--pins FILE] [--articles FOLDER] [--out FOLDER] [--no-cv]
  (from the repository root; creates or recreates the output folder, by default _site/). They default
  to the repository's: src/content/, src/pins.toml, src/articles/ and _site/. --no-cv skips printing the CVs,
  and with them Chrome; the tests use these to build a site with forged content (ADR 18).
"""
import argparse
import datetime
import functools
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import types

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

import articles
import content as texts
import pins

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '_site')
SRC = os.path.join(ROOT, 'src')
BASE = 'https://arthurceicorrea.dev/'
# Languages, in the switcher's order: code in the address, language tag, Open Graph locale,
# preview image and the language's name in itself.
TAGS = {'pt': 'pt-BR', 'en': 'en', 'es': 'es', 'it': 'it'}
LOCALES = {'pt': 'pt_BR', 'en': 'en_US', 'es': 'es_ES', 'it': 'it_IT'}
IMAGES = {'pt': 'og-pt.png', 'en': 'og.png', 'es': 'og-es.png', 'it': 'og-it.png'}
GRATIARUM_IMAGE = 'og-gratiarum.png'  # preview of the Gratiarum actio page: the same in all four languages, since it is all in Latin
NAMES = {'pt': 'Português', 'en': 'English', 'es': 'Español', 'it': 'Italiano'}
DEFAULT = 'en'  # language of the home page without JavaScript and of the 404 page
# Gratiarum actio page: the same address in all four languages, since it is Latin (/pt/gratiarum-actio/...).
GRATIARUM = 'gratiarum-actio/'
# Data that does not change with the language.
EMAIL = 'arthurceicorrea@gmail.com'
LINKEDIN = 'https://www.linkedin.com/in/arthurceicorrea/'
GITHUB = 'https://github.com/arthurceicorrea'
# Articles in the home page's section: the newest featured, and the earlier ones on a line each.
HOME_ARTICLES = 3
# Projects in the CV: the first of the list, as many as fit in its two pages (ADR 19).
CV_PROJECTS = 4
# Projects visible on the home page: the first of the list; the others open in place, under a control (ADR 19).
HOME_PROJECTS = 3
# Security policy of every page: styles and scripts only from the site's own files.
POLICY = ("default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' data:; "
          "connect-src 'self'; base-uri 'none'; form-action 'none'")
# Stylesheets published in /assets/: the order of the layers and the files in src/css/, in this order.
CSS = {
    'site.css': ('tokens, base, layout, components', ['tokens.css', 'base.css', 'layout.css', 'components.css']),
    '404.css': ('tokens, page', ['tokens.css', '404.css']),
}
# The CV's style: used only to print the PDF, not published.
CV_CSS = ('tokens, cv', ['tokens.css', 'cv.css'])


def git(*args):
    try:
        return subprocess.run(['git'] + list(args), cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()  # noqa: S603 -- git, with the build's own arguments
    except (OSError, subprocess.CalledProcessError):
        return ''


def namespace(value):
    """Dictionaries become simple objects: in the template, e.ui.copy is the text, not the copy method."""
    if isinstance(value, dict):
        return types.SimpleNamespace(**{k: namespace(v) for k, v in value.items()})
    if isinstance(value, list):
        return [namespace(v) for v in value]
    return value


def as_date(day):
    return datetime.date.fromisoformat(day) if isinstance(day, str) else day


def long_date(day, edition):
    """The date written out in the language's format, for example August 24, 2026."""
    day = as_date(day)
    return edition.date.format.format(day=day.day, month=edition.date.months[day.month - 1], year=day.year)


def time_tag(day, edition):
    day = as_date(day)
    return Markup('<time datetime="%s">%s</time>') % (day.isoformat(), long_date(day, edition))


def load_content(folder=None):
    """The texts of the four languages, checked by ci/content.py; by default, those in src/content/."""
    return texts.load(folder or os.path.join(SRC, 'content'))


def edition(code, content):
    return namespace(dict(content[code], code=code, tag=TAGS[code]))


def render(env, template, path, folder=None, **context):
    text = env.get_template(template).render(**context)
    target = os.path.join(folder or OUT, path)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def same_address(path):
    """The same address in all four languages, after /<language>/: for example, pt/gratiarum-actio/."""
    return {code: '%s/%s' % (code, path) for code in TAGS}


def page_table(content, posts):
    """The single table of the pages with content. Each entry is a page in the four languages, one
    edition per language, and gives:
      template  the template, in src/, that extends layout.html;
      paths     the address of each edition, after the domain (for example, pt/gratiarum-actio/),
                the same in all four languages or translated;
      text      the table in the language file with the description (description) and, if the page
                does not write the title in the template, the title (title);
      image     the preview image, the same in all four languages; None: each language's (IMAGES);
      alt       the table in the language file with the image's alternative text (image_alt);
      home      whether the entry also has the home page, the English edition published at /. The
                default version (x-default) is then the home page; for the others, the English edition.
    An article is an entry of its own, in English only (built), with no versions in other languages
    (versions=False): paths says, for the other languages, where the switcher leads (the language's
    list); text holds the article's own title and description, and post, the article.
    From it come the build, the canonical address, the language versions (hreflang) and the sitemap.
    Raises texts.ContentError if two pages would share an address."""
    page = functools.partial(types.SimpleNamespace, built=tuple(TAGS), versions=True, post=None)
    lists = texts.translated_address(content, 'articles')
    if lists[DEFAULT] != articles.FOLDER:
        raise texts.ContentError('src/content/%s.toml: [articles] path should lead to /%s, where ci/articles.py publishes the articles'
                                 % (DEFAULT, articles.FOLDER))
    table = {
        # the portfolio: the home page and /pt/, /en/, /es/, /it/
        'portfolio': page(template='page.html', paths=same_address(''), text='meta', image=None, alt='meta', home=True),
        # the Gratiarum actio page: the same address in all four languages, since it is Latin
        'gratiarum': page(template='gratiarum.html', paths=same_address(GRATIARUM), text='gratiarum',
                          image=GRATIARUM_IMAGE, alt='gratiarum', home=False),
        # the privacy page: the address translated, defined in each language file; the preview is the portfolio's
        'privacy': page(template='privacy.html', paths=texts.translated_address(content, 'privacy'), text='privacy',
                        image=None, alt='meta', home=False),
        # the article lists: the address translated; the preview is the portfolio's
        'articles': page(template='articles.html', paths=lists, text='articles', image=None, alt='meta', home=False),
    }
    for post in posts:
        # each article, in English only; in the other languages, the switcher leads to the list
        table['article:' + post.slug] = page(
            template='article.html', paths=dict(lists, **{DEFAULT: post.path}), built=(DEFAULT,), versions=False,
            text={'title': '%s — Arthur Cei Corrêa' % post.title, 'description': post.summary[DEFAULT]},
            image=None, alt='meta', home=False, post=post)
    texts.unique_addresses({name: [entry.paths[code] for code in entry.built] for name, entry in table.items()})
    return table


def x_default(entry):
    """The address of a page's default version, for visitors in none of the four languages."""
    return BASE if entry.home else BASE + entry.paths[DEFAULT]


def head(entry, code, content, home=False, og_description=None):
    """The <head> data of one edition of a page in the table. home: the home page, the English
    edition published at /, with no fixed language, so the language script takes other visitors
    to their page. A page that writes the title in the template (the Gratiarum actio page, in
    Latin) has no title in its text table; there, page has no title. An article holds its title
    and description in entry.text. A page with no versions in other languages (an article)
    declares none (neither hreflang nor x-default), nor the Open Graph locales of the other
    languages."""
    text = entry.text if isinstance(entry.text, dict) else content[code][entry.text]
    own = {'description': text['description'], 'image': entry.image or IMAGES[code],
           'image_alt': content[code][entry.alt]['image_alt']}
    if 'title' in text:
        own['title'] = text['title']
    versions = entry.versions
    return types.SimpleNamespace(
        html_lang=TAGS[code], data_lang=None if home else code, home=home, current=code, paths=entry.paths,
        alternates=[(TAGS[other], BASE + entry.paths[other]) for other in TAGS] if versions else [],
        x_default=x_default(entry) if versions else None,
        og_description=og_description or own['description'],
        locale=LOCALES[code], locale_alternates=[LOCALES[other] for other in TAGS if other != code] if versions else [],
        url=BASE if home else BASE + entry.paths[code], **own)


def environment():
    return Environment(loader=FileSystemLoader(SRC), autoescape=True, undefined=StrictUndefined,
                       trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)


def shared_context(content, day, table, posts):
    """Variables shared by every page built with src/layout.html (described there)."""
    return {
        'base': BASE, 'policy': Markup(POLICY),  # a build constant: goes in without escaping  # noqa: S704
        'email': EMAIL, 'linkedin': LINKEDIN, 'github': GITHUB,
        # the home page's article, the newest, and all of them, newest to oldest, for the lists
        'article': posts[0], 'posts': posts, 'home_posts': posts[:HOME_ARTICLES], 'updated': day, 'time_tag': time_tag,
        'home_projects': HOME_PROJECTS,  # projects visible on the home page; the others under the control
        'feed_title': content[DEFAULT]['articles']['feed_title'],  # there is one feed, in English
        'licence': articles.LICENCE,  # for the end of each article's page
        'languages': [types.SimpleNamespace(code=c, tag=t, name=NAMES[c]) for c, t in TAGS.items()],
        'all_editions': [edition(code, content) for code in TAGS],  # in an article, for the links at the end
        'addresses': {name: entry.paths for name, entry in table.items()},  # for the footer's links
    }


def pages(content, day, table, posts):
    env = environment()
    shared = shared_context(content, day, table, posts)
    for name, entry in table.items():
        if entry.home:
            # home page: the English edition; the language script takes other visitors to their page
            render(env, entry.template, 'index.html',
                   page=head(entry, DEFAULT, content, home=True, og_description=content[DEFAULT]['meta']['og_description_root']),
                   editions=[edition(DEFAULT, content)], current_page=name, post=None, **shared)
        for code in entry.built:
            render(env, entry.template, entry.paths[code] + 'index.html', page=head(entry, code, content),
                   editions=[edition(code, content)], current_page=name, post=entry.post, **shared)
    render(env, '404.html', '404.html', editions=[edition(code, content) for code in TAGS], default=edition(DEFAULT, content), **shared)


def sitemap(table, posts):
    """sitemap.xml: each page in the table, with its language versions and the default (x-default). The
    article lists and the articles also carry the date of the last change (lastmod): that of the most
    recently published or revised article, on the lists; the article's own, on it. The articles have
    no versions in other languages."""
    urls = ''
    for name, entry in table.items():
        if entry.post:
            urls += '  <url>\n    <loc>%s%s</loc>\n    <lastmod>%s</lastmod>\n  </url>\n' % (
                BASE, entry.paths[DEFAULT], entry.post.modified.isoformat())
            continue
        links = ''.join('    <xhtml:link rel="alternate" hreflang="%s" href="%s%s"/>\n' % (TAGS[code], BASE, path)
                        for code, path in entry.paths.items())
        links += '    <xhtml:link rel="alternate" hreflang="x-default" href="%s"/>\n' % x_default(entry)
        lastmod = '    <lastmod>%s</lastmod>\n' % max(p.modified for p in posts).isoformat() if name == 'articles' else ''
        locs = ([BASE] if entry.home else []) + [BASE + path for path in entry.paths.values()]
        urls += ''.join('  <url>\n    <loc>%s</loc>\n%s%s  </url>\n' % (loc, lastmod, links) for loc in locs)
    with open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
                '%s</urlset>\n' % urls)


def stylesheet(layers, parts):
    """Joins files in src/css/ into a single sheet, declaring the order of the layers first."""
    text = '/* Generated by ci/build.py from src/css/. Edit there, not here. */\n@layer %s;\n' % layers
    for part in parts:
        text += '\n' + open(os.path.join(SRC, 'css', part), encoding='utf-8').read()
    return text


def assets():
    """Builds /assets/ from src/: the stylesheets and the scripts."""
    folder = os.path.join(OUT, 'assets')
    os.makedirs(folder)
    for name, (layers, parts) in CSS.items():
        with open(os.path.join(folder, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(stylesheet(layers, parts))
    scripts = os.path.join(SRC, 'js')
    for name in sorted(os.listdir(scripts)):
        if name.endswith('.js'):
            shutil.copy2(os.path.join(scripts, name), os.path.join(folder, name))


def css_string(text):
    return '"%s"' % text.replace('\\', '\\\\').replace('"', '\\"')


def page_label(text):
    """The PDF's footer in CSS: "Page {page} of {total}" becomes "Page " counter(page) " of " counter(pages)."""
    counters = {'{page}': 'counter(page)', '{total}': 'counter(pages)'}
    parts = re.split(r'(\{page\}|\{total\})', text)
    return Markup(' '.join(counters.get(part) or css_string(part) for part in parts if part))  # noqa: S704 -- each text goes through css_string


def adds_nothing(role, summary):
    """The role in the project is already stated in the summary (ignoring case and the final period)."""
    return role.rstrip('.').lower() in summary.lower()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def cv_pages(folder, content, posts, table):
    """Writes the HTML of each CV, cv-<language>.html, in folder: it is printed, and not published."""
    env = environment()
    chosen = [p for p in posts if p.cv]  # those marked cv: true, two at most (ci/articles.py)
    for code in TAGS:
        e = edition(code, content)
        render(env, 'cv.html', 'cv-%s.html' % code, folder=folder, e=e, email=EMAIL, linkedin=LINKEDIN,
               github=GITHUB, site=BASE + code + '/', base=BASE, chosen=chosen, long_date=long_date,
               articles_url=BASE + table['articles'].paths[code], cv_projects=CV_PROJECTS,
               adds_nothing=adds_nothing, page_label=page_label(e.resume.page))


def cvs(content, posts, table):
    """Writes /cv/arthur-cei-correa-cv-<language>.pdf: builds src/cv.html in a temporary folder,
    with the fonts and the style, serves that folder on a local server and prints it in Chrome."""
    from playwright.sync_api import Error, sync_playwright
    target = os.path.join(OUT, 'cv')
    os.makedirs(target, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        # the site's fonts (Cinzel, in the name and the headings) and the CV's own (src/fonts/)
        shutil.copytree(os.path.join(ROOT, 'static', 'fonts'), os.path.join(folder, 'fonts'))
        shutil.copytree(os.path.join(SRC, 'fonts'), os.path.join(folder, 'fonts'), dirs_exist_ok=True)
        with open(os.path.join(folder, 'cv.css'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(stylesheet(*CV_CSS))
        cv_pages(folder, content, posts, table)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=folder))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = 'http://127.0.0.1:%d/' % server.server_address[1]
        try:
            with sync_playwright() as pw:
                chrome = os.environ.get('CHROME_PATH')
                try:
                    browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch(channel='chrome')
                except Error as error:
                    sys.exit('Could not open Chrome to print the CVs (install Google Chrome '
                             'or give its path in CHROME_PATH):\n%s' % error)
                page = browser.new_page()
                for code in TAGS:
                    page.goto(address + 'cv-%s.html' % code)
                    page.evaluate('document.fonts.ready.then(() => true)')
                    page.pdf(path=os.path.join(target, 'arthur-cei-correa-cv-%s.pdf' % code), prefer_css_page_size=True,
                             print_background=True, tagged=True, outline=True)
                browser.close()
        finally:
            server.shutdown()


def arguments(argv=None):
    parser = argparse.ArgumentParser(description='Builds the published folder from the repository.')
    parser.add_argument('--content', default=os.path.join(SRC, 'content'), help='the language files (default: src/content)')
    parser.add_argument('--pins', default=os.path.join(SRC, 'pins.toml'), help='the projects that show, in order (default: src/pins.toml)')
    parser.add_argument('--articles', default=os.path.join(SRC, 'articles'), help='the articles (default: src/articles)')
    parser.add_argument('--out', default=OUT, help='where the site is written (default: _site)')
    parser.add_argument('--no-cv', dest='cv', action='store_false', help='skip printing the CVs, and Chrome')
    return parser.parse_args(argv)


def main(argv=None):
    global OUT  # the output folder, read by the functions that write the site
    options = arguments(argv)
    OUT = os.path.abspath(options.out)
    try:
        # the links of the skills first: they may lead to a project that is not pinned, whose texts arrange leaves out
        content = pins.arrange(texts.linked(load_content(options.content)), pins.load(options.pins))
        # today in São Paulo's time zone: an article dated today in Brazil is not refused as future
        posts = articles.load(options.articles, datetime.datetime.now(articles.ZONE).date(), texts.categories(content), BASE,
                              content[DEFAULT]['articles']['note_back'])
        table = page_table(content, posts)
    except texts.ContentError as error:
        sys.exit(str(error))
    except articles.ArticleError as error:
        sys.exit('Article with a problem: %s' % error)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    # static files (fonts, images, vCard, robots.txt...), copied as they are
    shutil.copytree(os.path.join(ROOT, 'static'), OUT, dirs_exist_ok=True)
    assets()
    commit_date = git('log', '-1', '--format=%cs')
    day = datetime.date.fromisoformat(commit_date) if commit_date else datetime.date.today()
    version = os.environ.get('GITHUB_SHA') or git('rev-parse', 'HEAD') or 'local'
    with open(os.path.join(OUT, 'version.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(version + '\n')
    pages(content, day, table, posts)
    try:
        articles.copy_images(posts, options.articles, OUT)
    except articles.ArticleError as error:  # an image at an address where the site already has a file
        sys.exit('Article with a problem: %s' % error)
    if options.cv:
        cvs(content, posts, table)
    sitemap(table, posts)
    with open(os.path.join(OUT, 'feed.xml'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(articles.feed(posts, BASE, content[DEFAULT]['articles']['feed_title'], content[DEFAULT]['articles']['licence']))
    count = sum(len(files) for _, _, files in os.walk(OUT))
    print('Site built in %s: %d files, with the pages %s; version %s, updated on %s.' % (
        OUT, count, ', '.join('/' + entry.paths[code] for entry in table.values() for code in entry.built), version[:7], day.isoformat()))


if __name__ == '__main__':
    sys.exit(main())
