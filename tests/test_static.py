"""Static validation of the site built by ci/build.py (formerly ci/validate.py).

Checks, without a browser, on every page (home, 404 and one per language): the security policy
(CSP) exactly as defined, no embedded style or script (only the structured data), the nesting of
the HTML, unique ids, no style or on... attributes, safe external links, no third-party
resources, local paths that are absolute and exist, and the structured data. On the home page,
only the English edition, marked (data-home) for the script to take each visitor to the page in
their language; on the 404 page, the parity of the four editions; on the language pages, a single
edition, a fixed language, the canonical address and the share preview in the right language. On
the Gratiarum actio page (/pt/gratiarum-actio/ and the other three), the same, with addresses of
its own per language, the switcher leading to the same page in the other languages and the link
back to the home page. The footer's colophon: a link to the Gratiarum actio page in the page's
language (on the home page, English), no link on the Gratiarum actio page itself, and absent from
the 404 page. The privacy page (/pt/privacidade/, /en/privacy/, /es/privacidad/, /it/privacy/):
the same, with the translated address, the links to the two policies and the e-mail; the footer's
privacy sentence, a link to it in the page's language; and no script of the site that stores
something in the browser or sends something elsewhere. The articles: the published addresses
(tests/published.txt) exist; each article's page, in English only, without hreflang, without a
language switcher, with the trail at the top (Home / Articles), the links at the end to the other
lists, the kind, the category, the reading time, the licence (on no other page) and the structured data of
the article and of the trail; the four lists, with the trail in the list's language, each article, its kind,
its category and its summary in the list's language and the sentence about English; the feed, with whole
addresses in the body of each article and the licence in each entry; the body of the articles (links
that are https and open in the same tab, or the pair of links of a footnote; nothing loaded but the article's own
images, with alternative text; a <span> only for the language of a passage or, in a block of code, for highlighting),
with a table of bodies that break each of those rules, which the rule must report;
and, on the home page, the newest article. The Latin: every passage marked with lang="la" and
identical in the four languages. Every page in sitemap.xml is in the tests' list (PAGES). Finally,
robots.txt, sitemap.xml, the published version, the bold font (EB Garamond semibold), no phone number in any
published file (the whole HTML of the pages, the feed, the contact card and the other text files) or in the CVs (ADR 16), and the generated CVs: all four exist, carry the page's texts in their language
(summary, education and experience, projects, skills, languages and the essay's summary), fit in
two pages and number the pages in the CV's language. The portfolio's own content, read here again from
each language file: every field of each project of src/pins.toml, in its order, education entry, skill group, language and glance item on its
language's page, with the exact number of entries; every date written out in the page's language, with
the months and the order written in this file; and the "Skip to content" link, first on every page with
content, leading to <main id="content">.

Tests that apply to several pages, links or files run once for each; the item appears in brackets
in the test's name, for example test_local_file_exists[pt/index.html:142:/cv/...].

Usage: make build && python -m pytest tests/test_static.py
"""
import datetime
import functools
import html
import math
import os
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest

import helpers
from helpers import (ARTICLE_LISTS, ARTICLE_PAGES, CODES, GRATIARUM, GRATIARUM_PAGES, LANGUAGE_PAGES, LANGS,
                     LIST_PAGES, LOCALES, PAGES, POLICY, PRIVACY, PRIVACY_PAGES, RESOURCE_TAGS, VOID, page)

helpers.require_site()

on_every_page = pytest.mark.parametrize('name', list(PAGES))
on_pages_with_data = pytest.mark.parametrize('name', [n for n in PAGES if n != '404.html'])
on_language_pages = pytest.mark.parametrize('name', list(LANGUAGE_PAGES))


def article_day(header, field):
    """An article's date: date or, for "updated", the revision date if there is one, otherwise the publication date."""
    return header.get(field) or header['date']


def short(url, size=70):
    return url if len(url) <= size else url[:size - 1] + '…'


def links(kind):
    """(page, tag, attributes, line, address) of each external or local address, with the test's id.
    The links in the body of articles are left out: they have rules of their own (body links, further down)."""
    found = []
    for name in PAGES:
        for tag, a, line, url in page(name).links():
            external = url.startswith(('http://', 'https://'))
            local = not external and not url.startswith(('mailto:', '#', '?', 'data:'))
            if (kind == 'external' and external) or (kind == 'external-a' and external and tag == 'a') or (kind == 'local' and local):
                found.append(pytest.param(name, tag, a, line, url, id='%s:%d:%s' % (name, line, short(url))))
    return found


def font_urls():
    return [pytest.param(name, url, id='%s:%s' % (name, url))
            for name in PAGES for url in re.findall(r'url\("([^"]+)"\)', page(name).styles)]


def edition_attributes(name, tag):
    found = re.search(r'<div class="t" lang="%s"\s+data-title="([^"]+)"\s+data-desc="([^"]+)">' % re.escape(tag), page(name).raw)
    return (found.group(1), found.group(2)) if found else (None, None)


def image_exists(url):
    return bool(url) and url.startswith(helpers.base()) and os.path.isfile(helpers.path(url[len(helpers.base()):]))


def footer_dates():
    """The footer's dates (<time>) and years on each page with content."""
    stamps = {}
    for name in [n for n in PAGES if n != '404.html']:
        text = page(name).raw
        text = text[text.find('<footer'):]  # only the footer's date; other dates (the article's) are left out
        stamps[name] = (re.findall(r'<time datetime="([^"]+)">', text), re.findall(r'<span class="year">(\d{4})</span>', text))
    return stamps


# ---------- security policy (CSP) and embedded code ----------

@on_every_page
def test_line_endings_are_lf(name):
    assert '\r' not in page(name).raw, '%s: there are CRLF line endings; use LF' % name


@on_every_page
def test_no_inline_style_block(name):
    assert not re.search(r'<style[\s>]', page(name).code), '%s: there is an embedded <style> block; the CSS goes in src/css/' % name


@on_every_page
def test_no_inline_script_except_structured_data(name):
    inline = [attrs for attrs, content in re.findall(r'<script\b([^>]*)>(.*?)</script>', page(name).code, flags=re.S)
              if 'src=' not in attrs and attrs.strip() != 'type="application/ld+json"']
    assert not inline, '%s: there is an embedded script besides the JSON-LD (attributes: %s); the JavaScript goes in src/js/' % (name, inline)


@on_every_page
def test_csp_meta_is_present(name):
    assert page(name).csp is not None, '%s: the Content-Security-Policy meta tag is missing' % name


@on_every_page
def test_csp_is_exactly_the_policy(name):
    assert page(name).csp == POLICY, '%s: a policy different from the defined one.\n  on the page: %s\n  expected:    %s' % (name, page(name).csp, POLICY)


@on_every_page
def test_csp_is_restrictive(name):
    csp = page(name).csp or ''
    assert "default-src 'none'" in csp and 'unsafe-inline' not in csp and 'unsafe-eval' not in csp, \
        "%s: the policy needs default-src 'none' and cannot have unsafe-inline or unsafe-eval: %s" % (name, csp)


def inline_attributes(tags, wanted):
    """The attributes of a page's tags whose name is wanted (a pattern), each as '<tag name="value">, line N'. It reads
    the attributes the parser found, not the page's code: the text <p style="…"> shown in an article's code is no
    attribute, and style= or onclick= written in capitals, or with spaces around the =, is one."""
    return ['<%s %s="%s">, line %d' % (tag, key, a[key], line) for tag, a, line in tags for key in a if re.fullmatch(wanted, key)]


STYLE_ATTRIBUTE, HANDLER_ATTRIBUTE = 'style', 'on[a-z]+'


@on_every_page
def test_no_inline_style_attribute(name):
    found = inline_attributes(page(name).tags, STYLE_ATTRIBUTE)
    assert not found, '%s: an embedded style attribute (%s); use a class and the CSS' % (name, found[0])


@on_every_page
def test_no_inline_event_handler(name):
    found = inline_attributes(page(name).tags, HANDLER_ATTRIBUTE)
    assert not found, '%s: an embedded event handler (%s); use src/js/' % (name, found[0])


# (the HTML, the style attributes in it, the handlers in it)
INLINE = {
    'none': ('<p class="x" lang="la">Text.</p>', 0, 0),
    'the tag shown in code, escaped': ('<pre tabindex="0"><code>&lt;p style=&quot;color:red&quot; onclick=&quot;go()&quot;&gt;</code></pre>', 0, 0),
    'the tag shown in a code span': ('<p>Write <code>&lt;p style="color:red" onclick="go()"&gt;</code> and style="x" in prose.</p>', 0, 0),
    'the words in a text, with their = sign': ('<p>Never write style = "x" or onload = "y" in a page.</p>', 0, 0),
    'an attribute that only starts like one': ('<p data-style="x" styles="1" data-onclick="y" on="z">Text.</p>', 0, 0),
    'a style': ('<p style="color:red">Text.</p>', 1, 0),
    'a handler': ('<a href="/" onclick="go()">Text.</a>', 0, 1),
    'both, in capitals': ('<P STYLE="color:red" ONCLICK="go()">Text.</P>', 1, 1),
    'both, with spaces around the = and on a line of their own': ('<p\n  style = "color:red"\n  onmouseover = go()>Text.</p>', 1, 1),
    'a style with no value': ('<p style>Text.</p>', 1, 0),
    'a handler beside the tag shown in code': ('<body onload="go()"><code>&lt;p style="x"&gt;</code></body>', 0, 1),
}


@pytest.mark.parametrize('case', list(INLINE))
def test_inline_attributes_are_found_as_attributes_not_as_text(case):
    text, styles, handlers = INLINE[case]
    parser = helpers.Parser()
    parser.feed(text)
    found = (len(inline_attributes(parser.tags, STYLE_ATTRIBUTE)), len(inline_attributes(parser.tags, HANDLER_ATTRIBUTE)))
    assert found == (styles, handlers), '%s: found %d style attributes and %d handlers; expected %d and %d' % (text, *found, styles, handlers)


# ---------- HTML structure and editions ----------

@on_every_page
def test_html_tags_are_well_nested(name):
    p = page(name).parsed
    assert not p.errors and not p.stack, '%s: badly nested tags: %s' % (name, p.errors[:3] or ['not closed: %s' % p.stack[:3]])


@on_every_page
def test_ids_are_unique(name):
    ids = page(name).parsed.ids
    dups = sorted({i for i in ids if ids.count(i) > 1})
    assert not dups, '%s: repeated ids: %s' % (name, dups)


@pytest.mark.parametrize('name', [n for n, e in PAGES.items() if e])
def test_only_its_edition_is_present(name):
    p, edition = page(name), PAGES[name]
    others = sorted({a.get('lang') for tag, a, line in p.tags if a.get('class') == 't' and a.get('lang') != edition})
    assert p.parsed.counts[edition], '%s: the %s edition is not on the page' % (name, edition)
    assert not others, '%s: should have only the %s edition, but also has: %s' % (name, edition, others)


@pytest.mark.parametrize('name', [n for n, e in PAGES.items() if e is None])
def test_four_editions_have_the_same_structure(name):
    counts = page(name).parsed.counts
    shapes = [counts[lang] for lang in LANGS]
    assert all(shapes) and all(s == shapes[0] for s in shapes), \
        '%s: the editions have different structures (tags per edition: %s)' % (name, {lang: sum(counts[lang].values()) for lang in LANGS})


@on_every_page
def test_one_stylesheet_from_assets(name):
    sheets = page(name).stylesheets
    assert len(sheets) == 1 and sheets[0].startswith('/assets/'), '%s: expected one stylesheet in /assets/, found: %s' % (name, sheets)


@on_every_page
def test_local_paths_are_absolute(name):
    p = page(name)
    relative = [url for tag, a, line, url in p.links() if not url.startswith(('/', '#', 'data:', 'http://', 'https://', 'mailto:'))]
    relative += [u for u in re.findall(r'url\("([^"]+)"\)', p.raw + p.styles) if not u.startswith('/')]
    assert not relative, '%s: relative paths break in the /pt/ etc. folders and on the 404 page; use paths that start with /: %s' % (name, relative)


# ---------- links and resources ----------

@pytest.mark.parametrize('name, tag, attrs, line, url', links('external'))
def test_external_url_is_allowed(name, tag, attrs, line, url):
    assert helpers.allowed(url), \
        '%s, line %d: an external address not in the ALLOWED_EXTERNAL list (tests/helpers.py): %s' % (name, line, url)


@pytest.mark.parametrize('name, tag, attrs, line, url', links('external'))
def test_external_url_is_not_loaded_as_a_resource(name, tag, attrs, line, url):
    resource = tag in RESOURCE_TAGS or (tag == 'link' and attrs.get('rel') not in ('canonical', 'alternate'))
    assert not resource, '%s, line %d: <%s> loads a third-party resource: %s; serve it from the site itself' % (name, line, tag, url)


@pytest.mark.parametrize('name, tag, attrs, line, url', links('external-a'))
def test_external_link_has_safe_target_and_rel(name, tag, attrs, line, url):
    assert attrs.get('target') == '_blank' and attrs.get('rel') == 'noopener noreferrer', \
        '%s, line %d: an external link needs target="_blank" rel="noopener noreferrer" (it has target=%r, rel=%r): %s' % (
            name, line, attrs.get('target'), attrs.get('rel'), url)


@pytest.mark.parametrize('name, tag, attrs, line, url', links('local'))
def test_local_file_exists(name, tag, attrs, line, url):
    assert os.path.isfile(helpers.local_file(url)), '%s, line %d: the file for %s does not exist in the built site' % (name, line, url)


@pytest.mark.parametrize('name, url', font_urls())
def test_font_file_exists(name, url):
    assert os.path.isfile(helpers.local_file(url)), '%s: the stylesheet cites %s, which does not exist in the built site' % (name, url)


def test_semibold_font_is_declared_and_exists():
    """Bold is EB Garamond semibold, a file of its own (stage 14), and not a synthesized bold."""
    css = helpers.read('assets', 'site.css')
    face = re.search(r'@font-face\s*\{[^}]*font-family:\s*"EB Garamond";[^}]*font-weight:\s*600;[^}]*'
                     r'src:\s*url\("/fonts/eb-garamond-600\.woff2"\)[^}]*\}', css)
    strong = re.search(r'strong,\s*b\s*\{\s*font-weight:\s*600;', css)
    with open(helpers.local_file('/fonts/eb-garamond-600.woff2'), 'rb') as f:
        magic = f.read(4)
    assert face and strong and magic == b'wOF2', 'EB Garamond semibold is missing: @font-face %s, strong %s, file %r' % (bool(face), bool(strong), magic)


def published_text_files():
    """Every text file in the built site, by its path in the site: the pages, the feed, the sitemap, the contact card..."""
    found = []
    for folder, _, names in os.walk(helpers.ROOT):
        for n in names:
            if n.endswith(('.html', '.xml', '.txt', '.vcf', '.css', '.js', '.json')):
                found.append(os.path.relpath(os.path.join(folder, n), helpers.ROOT).replace(os.sep, '/'))
    return sorted(found)


@pytest.mark.parametrize('name', published_text_files())
def test_no_phone_number_in_published_file(name):
    """The whole file, head, attributes and structured data included; and its text without the tags, where a number
    split by markup comes together again (in the feed, the articles' HTML is escaped: it is unescaped first)."""
    raw = helpers.read(name)
    found = helpers.phones(raw) + helpers.phones(re.sub(r'<[^>]+>', ' ', html.unescape(raw)))
    assert not found, '%s: there seems to be a phone number: %s' % (name, found)


# ---------- structured data (JSON-LD) ----------

@on_pages_with_data
def test_one_structured_data_block(name):
    assert len(page(name).json_ld_blocks()) == 1, '%s: expected one application/ld+json block, found %d' % (name, len(page(name).json_ld_blocks()))


@on_pages_with_data
def test_structured_data_is_valid_json(name):
    assert page(name).structured_data() is not None, '%s: the structured data block is not valid JSON' % name


@on_pages_with_data
def test_structured_data_describes_the_person_and_the_site(name):
    nodes = page(name).structured_data() or []
    people = [n for n in nodes if n.get('@type') == 'Person']
    data = people[0] if people else {}
    assert len(people) == 1 and data.get('name') and data.get('url') == helpers.base(), \
        '%s: expected a Person node with a name and the url %s; types found: %s' % (name, helpers.base(), [n.get('@type') for n in nodes])


@on_pages_with_data
def test_listed_profiles_are_allowed(name):
    profiles = page(name).person().get('sameAs', [])
    assert all(helpers.allowed(u) for u in profiles), '%s: a profile not in the allowed list: %s' % (name, profiles)


@on_pages_with_data
def test_listed_articles_are_by_the_author(name):
    nodes = page(name).structured_data() or []
    person = page(name).person()
    works = [n for n in nodes if n.get('@type') == 'Article']
    assert all(helpers.allowed(w.get('url', '')) and w.get('author', {}).get('@id') == person.get('@id') for w in works), \
        '%s: an article without the right author or with an address not allowed: %s' % (name, [w.get('url') for w in works])


# ---------- home page ----------

def test_home_page_is_english_and_marked_to_redirect():
    assert '<html lang="en" data-home>' in page('index.html').raw, \
        'index.html: the home page must start with <html lang="en" data-home>, which the language script uses to redirect'


@pytest.mark.parametrize('code', list(CODES))
def test_home_links_to_cv(code):
    assert ('href="/cv/arthur-cei-correa-cv-%s.pdf"' % code) in page('index.html').body, 'index.html: the link to the CV in %s is missing' % code


@pytest.mark.parametrize('code', list(CODES))
def test_home_switcher_links_to_language_page(code):
    assert ('<a href="/%s/" data-lang="%s"' % (code, code)) in page('index.html').body, 'index.html: the switcher does not lead to /%s/' % code


def test_canonical_url_is_declared():
    assert page('index.html').canonical, 'index.html: <link rel="canonical"> is missing'


def test_home_alternates_point_to_language_pages():
    assert page('index.html').alternates == helpers.expected_alternates(), \
        'index.html: language versions (hreflang) different from the expected: %s' % page('index.html').alternates


def test_home_share_image_exists():
    image = page('index.html').meta('og:image')
    assert image_exists(image), 'index.html: the share image (og:image) does not exist: %s' % image


# ---------- language pages ----------

@on_language_pages
def test_language_page_was_built(name):
    assert os.path.isfile(helpers.path(name)), '%s was not generated by the build' % name


@on_language_pages
def test_html_element_has_fixed_language(name):
    code, tag = LANGUAGE_PAGES[name]
    assert ('<html lang="%s" data-lang="%s">' % (tag, code)) in page(name).raw, '%s: expected <html lang="%s" data-lang="%s">' % (name, tag, code)


@on_language_pages
def test_title_is_in_page_language(name):
    title, desc = edition_attributes(name, LANGUAGE_PAGES[name][1])
    found = re.search(r'<title>([^<]*)</title>', page(name).raw)
    got = found.group(1) if found else None
    assert got == title, '%s: <title> %r differs from the edition\'s title %r' % (name, got, title)


@on_language_pages
def test_description_and_preview_are_in_page_language(name):
    p = page(name)
    title, desc = edition_attributes(name, LANGUAGE_PAGES[name][1])
    got = (p.meta('description'), p.meta('og:description'), p.meta('og:title'))
    assert got == (desc, desc, title), '%s: description and preview (description, og:description, og:title) not in the page\'s language: %s' % (name, got)


@on_language_pages
def test_og_locale_matches_page(name):
    code = LANGUAGE_PAGES[name][0]
    assert page(name).meta('og:locale') == LOCALES[code], '%s: og:locale %r, expected %r' % (name, page(name).meta('og:locale'), LOCALES[code])


@on_language_pages
def test_canonical_url_is_the_page_itself(name):
    url = helpers.base() + LANGUAGE_PAGES[name][0] + '/'
    p = page(name)
    assert p.canonical == url and p.meta('og:url') == url, '%s: canonical %r and og:url %r, expected %r' % (name, p.canonical, p.meta('og:url'), url)


@on_language_pages
def test_same_alternates_as_home(name):
    assert page(name).alternates == helpers.expected_alternates(), '%s: different language versions (hreflang): %s' % (name, page(name).alternates)


@on_language_pages
def test_share_image_exists(name):
    p = page(name)
    assert image_exists(p.meta('og:image')) and p.meta('twitter:image') == p.meta('og:image'), \
        '%s: share image missing or different between og:image and twitter:image: %s' % (name, p.meta('og:image'))


@on_language_pages
def test_switcher_marks_page_language(name):
    code, tag = LANGUAGE_PAGES[name]
    raw = page(name).raw
    link = '<a href="/%s/" data-lang="%s" lang="%s" hreflang="%s" aria-current="true">' % (code, code, tag, tag)
    assert link in raw and raw.count('aria-current="true"') == 1, '%s: the switcher must mark only %s with aria-current' % (name, code.upper())


@on_language_pages
def test_page_has_its_cv_button(name):
    code = LANGUAGE_PAGES[name][0]
    assert ('href="/cv/arthur-cei-correa-cv-%s.pdf"' % code) in page(name).body, '%s: the CV button in %s is missing' % (name, code)


@on_language_pages
def test_same_structured_data_as_home(name):
    assert page(name).person() == page('index.html').person(), '%s: the person\'s structured data differs from the home page\'s' % name


# ---------- footer and version ----------

def test_same_update_date_on_every_page():
    stamps = footer_dates()
    dates = {d for found, _ in stamps.values() for d in found}
    assert len(dates) == 1 and len(stamps['index.html'][0]) == 1, 'different update dates across the pages: %s' % stamps


def test_update_date_is_not_in_the_future():
    dates = {d for found, _ in footer_dates().values() for d in found}
    assert len(dates) == 1, 'different update dates across the pages: %s' % dates
    day = datetime.date.fromisoformat(dates.pop())
    assert day <= datetime.date.today() + datetime.timedelta(days=1), 'update date in the future: %s' % day


def test_footer_year_is_the_update_year():
    stamps = footer_dates()
    dates = {d for found, _ in stamps.values() for d in found}
    years = {y for _, found in stamps.values() for y in found}
    assert len(dates) == 1 and years == {dates.pop()[:4]}, 'footer year %s different from the year of the update' % years


def test_version_file_names_the_published_commit():
    name = helpers.path('version.txt')
    version = open(name, encoding='utf-8').read().strip() if os.path.isfile(name) else ''
    assert re.fullmatch(r'[0-9a-f]{40}|local', version), 'version.txt should hold the published commit (40 hexadecimal characters): %r' % version


# ---------- error page ----------

def test_404_page_is_not_indexed():
    assert '<meta name="robots" content="noindex">' in page('404.html').raw, '404.html: <meta name="robots" content="noindex"> is missing'


# ---------- robots.txt and sitemap.xml ----------

SITEMAP = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9', 'x': 'http://www.w3.org/1999/xhtml'}


def sitemap_urls():
    return ET.parse(helpers.path('sitemap.xml')).findall('s:url', SITEMAP)  # noqa: S314 -- the site's own build output


def test_robots_points_to_the_sitemap():
    assert 'Sitemap: %ssitemap.xml' % helpers.base() in helpers.read('robots.txt'), 'robots.txt does not point to %ssitemap.xml' % helpers.base()


def test_sitemap_is_well_formed():
    try:
        sitemap_urls()
    except ET.ParseError as error:
        pytest.fail('sitemap.xml is not well-formed XML: %s' % error)


def test_sitemap_lists_home_language_thanksgiving_privacy_and_article_pages():
    locs = [u.find('s:loc', SITEMAP).text for u in sitemap_urls()]
    expected = ([helpers.base()] + [helpers.base() + code + '/' for code in CODES]
                + [helpers.base() + code + '/' + GRATIARUM for code in CODES]
                + [helpers.base() + code + '/' + PRIVACY[code] for code in CODES]
                + [helpers.base() + code + '/' + ARTICLE_LISTS[code] for code in CODES])
    articles = sorted(helpers.base() + address.lstrip('/') for address in helpers.published())
    assert locs[:len(expected)] == expected and sorted(locs[len(expected):]) == articles, \
        'sitemap.xml lists %s; expected %s and the articles %s' % (locs, expected, articles)


def test_every_page_in_the_sitemap_is_tested():
    """Every page published in the sitemap is in PAGES (tests/helpers.py), the list the checks for
    every page apply to. A new page without tests fails here."""
    untested = [loc for loc in (u.find('s:loc', SITEMAP).text for u in sitemap_urls())
                if not loc.startswith(helpers.base()) or os.path.relpath(helpers.local_file(loc[len(helpers.base()) - 1:]), helpers.ROOT).replace(os.sep, '/') not in PAGES]
    assert not untested, 'pages in sitemap.xml missing from PAGES, in tests/helpers.py (add them there): %s' % untested


@pytest.mark.parametrize('loc', [''] + ['%s/' % code for code in CODES], ids=lambda loc: '/' + loc)
def test_sitemap_declares_alternates(loc):
    url = helpers.base() + loc
    found = [u for u in sitemap_urls() if u.find('s:loc', SITEMAP).text == url]
    assert found, 'sitemap.xml does not list %s' % url
    alternates = {e.get('hreflang'): e.get('href') for e in found[0].findall('x:link', SITEMAP)}
    assert alternates == helpers.expected_alternates(), 'sitemap.xml: language versions of %s different from the expected: %s' % (url, alternates)


@pytest.mark.parametrize('code', list(CODES))
def test_sitemap_declares_thanksgiving_alternates(code):
    url = helpers.base() + code + '/' + GRATIARUM
    found = [u for u in sitemap_urls() if u.find('s:loc', SITEMAP).text == url]
    assert found, 'sitemap.xml does not list %s' % url
    alternates = {e.get('hreflang'): e.get('href') for e in found[0].findall('x:link', SITEMAP)}
    assert alternates == helpers.expected_alternates(GRATIARUM), 'sitemap.xml: language versions of %s different from the expected: %s' % (url, alternates)


@pytest.mark.parametrize('code', list(CODES))
def test_sitemap_declares_privacy_alternates(code):
    url = helpers.base() + code + '/' + PRIVACY[code]
    found = [u for u in sitemap_urls() if u.find('s:loc', SITEMAP).text == url]
    assert found, 'sitemap.xml does not list %s' % url
    alternates = {e.get('hreflang'): e.get('href') for e in found[0].findall('x:link', SITEMAP)}
    assert alternates == helpers.expected_alternates(PRIVACY), 'sitemap.xml: language versions of %s different from the expected: %s' % (url, alternates)


@pytest.mark.parametrize('code', list(CODES))
def test_sitemap_declares_article_list_alternates_and_lastmod(code):
    url = helpers.base() + code + '/' + ARTICLE_LISTS[code]
    found = [u for u in sitemap_urls() if u.find('s:loc', SITEMAP).text == url]
    assert found, 'sitemap.xml does not list %s' % url
    alternates = {e.get('hreflang'): e.get('href') for e in found[0].findall('x:link', SITEMAP)}
    newest = max(article_day(h, 'updated') for h in helpers.article_headers().values())
    lastmod = found[0].find('s:lastmod', SITEMAP)
    assert alternates == helpers.expected_alternates(ARTICLE_LISTS), 'sitemap.xml: language versions of %s: %s' % (url, alternates)
    assert lastmod is not None and lastmod.text == newest.isoformat(), \
        'sitemap.xml: the lastmod of %s should be %s, the date of the newest article: %s' % (url, newest, lastmod is not None and lastmod.text)


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_sitemap_lists_each_article_without_versions(slug):
    url = helpers.base() + 'en/articles/%s/' % slug
    found = [u for u in sitemap_urls() if u.find('s:loc', SITEMAP).text == url]
    assert found, 'sitemap.xml does not list %s' % url
    lastmod = found[0].find('s:lastmod', SITEMAP)
    expected = article_day(helpers.article_headers()[slug], 'updated').isoformat()
    assert not found[0].findall('x:link', SITEMAP) and lastmod is not None and lastmod.text == expected, \
        'sitemap.xml: %s should come without versions in other languages and with lastmod %s' % (url, expected)


def test_no_forged_article_is_in_the_site():
    """The articles of tests/forged/articles/ are for the tests alone, which build them into a temporary folder: no page
    of theirs, no image and no link to them is in the site that is published."""
    forged = os.listdir(os.path.join(helpers.REPO, 'tests', 'forged', 'articles'))
    ours = set(os.listdir(os.path.join(helpers.REPO, 'src', 'articles')))
    slugs = []
    for name in forged:
        if name.endswith('.md'):
            with open(os.path.join(helpers.REPO, 'tests', 'forged', 'articles', name), encoding='utf-8') as f:
                slugs.append(re.search(r'^slug: (\S+)$', f.read(), flags=re.M).group(1))
    marks = slugs + [name for name in forged if not name.endswith('.md') and name not in ours]
    assert slugs and len(marks) > len(slugs), 'no forged article or no forged image was found: %s' % forged
    found = []
    for folder, _, names in os.walk(helpers.ROOT):
        for name in names:
            path = os.path.relpath(os.path.join(folder, name), helpers.ROOT).replace(os.sep, '/')
            text = helpers.read(path) if name.endswith(('.html', '.xml', '.txt', '.json')) else ''
            found += ['%s: %s' % (path, mark) for mark in marks if mark in path or mark in text]
    assert not found, 'forged content in the site: %s' % found


# ---------- Gratiarum actio page ----------

on_thanksgiving_pages = pytest.mark.parametrize('name', list(GRATIARUM_PAGES))
# The page's title, the same in all four languages, since it is Latin. Written here again, and not read from the template.
THANKSGIVING_TITLE = 'Gratiarum actio — Arthur Cei Corrêa'


@on_thanksgiving_pages
def test_thanksgiving_page_was_built(name):
    assert os.path.isfile(helpers.path(name)), '%s was not generated by the build' % name


@on_thanksgiving_pages
def test_thanksgiving_page_has_fixed_language(name):
    code, tag = GRATIARUM_PAGES[name]
    assert ('<html lang="%s" data-lang="%s">' % (tag, code)) in page(name).raw, '%s: expected <html lang="%s" data-lang="%s">' % (name, tag, code)


@on_thanksgiving_pages
def test_thanksgiving_title_is_the_latin_title(name):
    title, desc = edition_attributes(name, GRATIARUM_PAGES[name][1])
    found = re.search(r'<title>([^<]*)</title>', page(name).raw)
    got = found.group(1) if found else None
    assert got == title == THANKSGIVING_TITLE, '%s: <title> %r and the edition\'s title %r; expected %r' % (name, got, title, THANKSGIVING_TITLE)


@on_thanksgiving_pages
def test_thanksgiving_description_and_preview_are_in_page_language(name):
    p = page(name)
    title, desc = edition_attributes(name, GRATIARUM_PAGES[name][1])
    got = (p.meta('description'), p.meta('og:description'), p.meta('og:title'))
    assert desc and got == (desc, desc, title), '%s: description and preview not in the page\'s language: %s' % (name, got)


@pytest.mark.parametrize('field', ['description', 'og:description'])
def test_thanksgiving_descriptions_differ_by_language(field):
    found = {page(name).meta(field) for name in GRATIARUM_PAGES}
    assert len(found) == 4, 'the %s of the Gratiarum actio pages should have one version per language: %s' % (field, found)


@on_thanksgiving_pages
def test_thanksgiving_og_locale_matches_page(name):
    code = GRATIARUM_PAGES[name][0]
    assert page(name).meta('og:locale') == LOCALES[code], '%s: og:locale %r, expected %r' % (name, page(name).meta('og:locale'), LOCALES[code])


@on_thanksgiving_pages
def test_thanksgiving_canonical_url_is_the_page_itself(name):
    url = helpers.base() + GRATIARUM_PAGES[name][0] + '/' + GRATIARUM
    p = page(name)
    assert p.canonical == url and p.meta('og:url') == url, '%s: canonical %r and og:url %r, expected %r' % (name, p.canonical, p.meta('og:url'), url)


@on_thanksgiving_pages
def test_thanksgiving_alternates_point_to_the_same_page_in_each_language(name):
    assert page(name).alternates == helpers.expected_alternates(GRATIARUM), \
        '%s: different language versions (hreflang): %s' % (name, page(name).alternates)


@on_thanksgiving_pages
def test_thanksgiving_switcher_leads_to_the_same_page_in_each_language(name):
    code, tag = GRATIARUM_PAGES[name]
    raw = page(name).raw
    missing = [other for other in CODES if ('<a href="/%s/%s" data-lang="%s"' % (other, GRATIARUM, other)) not in raw]
    current = '<a href="/%s/%s" data-lang="%s" lang="%s" hreflang="%s" aria-current="true">' % (code, GRATIARUM, code, tag, tag)
    assert not missing and current in raw and raw.count('aria-current="true"') == 1, \
        '%s: the switcher should lead to /<language>/%s in the four languages (missing: %s) and mark only %s' % (name, GRATIARUM, missing, code.upper())


@on_thanksgiving_pages
def test_thanksgiving_links_back_to_the_home_page_of_its_language(name):
    code = GRATIARUM_PAGES[name][0]
    top = page(name).body.split('<header class="wrap top"', 1)[1].split('</header>', 1)[0]
    assert ('<a class="home" href="/%s/">' % code) in top, '%s: the link back to /%s/, at the top, is missing' % (name, code)


@on_thanksgiving_pages
def test_thanksgiving_is_shared_as_an_article(name):
    p = page(name)
    assert p.meta('og:type') == 'article' and p.meta('profile:first_name') is None, \
        '%s: the preview should be an article\'s (og:type article, without the profile data): og:type %r' % (name, p.meta('og:type'))


@pytest.mark.parametrize('name', ['index.html'] + list(LANGUAGE_PAGES))
def test_portfolio_is_shared_as_a_profile(name):
    p = page(name)
    assert p.meta('og:type') == 'profile' and p.meta('profile:first_name') == 'Arthur', \
        '%s: the portfolio\'s preview should be a profile\'s: og:type %r' % (name, p.meta('og:type'))


@on_thanksgiving_pages
def test_thanksgiving_has_its_own_share_image(name):
    p = page(name)
    image = p.meta('og:image')
    assert image == helpers.base() + 'og-gratiarum.png' and image_exists(image) and p.meta('twitter:image') == image, \
        '%s: the preview image should be og-gratiarum.png, exist, and be the same in og:image and twitter:image: %s' % (name, image)


def test_thanksgiving_share_image_alt_differs_by_language():
    alts = {page(name).meta('og:image:alt') for name in GRATIARUM_PAGES}
    portfolio = {page(name).meta('og:image:alt') for name in LANGUAGE_PAGES}
    assert len(alts) == 4 and not alts & portfolio, \
        'the alternative text of the Gratiarum actio preview should have one version per language, different from the portfolio\'s: %s' % alts


@on_thanksgiving_pages
def test_thanksgiving_structured_data_describes_the_page(name):
    p = page(name)
    works = [n for n in p.structured_data() or [] if n.get('@type') == 'Article']
    assert len(works) == 1 and works[0].get('url') == p.canonical and works[0].get('headline') == 'Gratiarum actio' \
        and works[0].get('inLanguage') == GRATIARUM_PAGES[name][1], \
        '%s: the structured data should describe this page (an Article with its url, title and language): %s' % (name, works)


@on_thanksgiving_pages
def test_thanksgiving_has_no_unreplaced_marker(name):
    text = re.sub(r'<[^>]+>', ' ', page(name).body)
    found = re.search(r'\{[a-z_]+\}', text)
    assert not found, '%s: a marker left unreplaced in the text: %s' % (name, found.group(0) if found else '')


@on_thanksgiving_pages
def test_thanksgiving_has_the_same_person_as_home(name):
    assert page(name).person() == page('index.html').person(), '%s: the person\'s structured data differs from the home page\'s' % name


# ---------- privacy page ----------

on_privacy_pages = pytest.mark.parametrize('name', list(PRIVACY_PAGES))
# The links the page must have, in every edition: the two policies, in English, and the e-mail.
# Written here again, and not read from the template.
PRIVACY_LINKS = {
    'Cloudflare': 'https://www.cloudflare.com/privacypolicy/',
    'GitHub': 'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement',
    'e-mail': 'mailto:arthurceicorrea@gmail.com',
}


@on_privacy_pages
def test_privacy_page_was_built(name):
    assert os.path.isfile(helpers.path(name)), '%s was not generated by the build' % name


@on_privacy_pages
def test_privacy_page_has_fixed_language(name):
    code, tag = PRIVACY_PAGES[name]
    assert ('<html lang="%s" data-lang="%s">' % (tag, code)) in page(name).raw, '%s: expected <html lang="%s" data-lang="%s">' % (name, tag, code)


@on_privacy_pages
def test_privacy_title_is_in_page_language(name):
    title, desc = edition_attributes(name, PRIVACY_PAGES[name][1])
    found = re.search(r'<title>([^<]*)</title>', page(name).raw)
    got = found.group(1) if found else None
    assert title and got == title, '%s: <title> %r differs from the edition\'s title %r' % (name, got, title)


@on_privacy_pages
def test_privacy_description_and_preview_are_in_page_language(name):
    p = page(name)
    title, desc = edition_attributes(name, PRIVACY_PAGES[name][1])
    got = (p.meta('description'), p.meta('og:description'), p.meta('og:title'))
    assert desc and got == (desc, desc, title), '%s: description and preview not in the page\'s language: %s' % (name, got)


@pytest.mark.parametrize('field', ['description', 'og:description'])
def test_privacy_descriptions_differ_by_language(field):
    # the title is left out: "Privacy" is the same word in English and in Italian
    found = {page(name).meta(field) for name in PRIVACY_PAGES}
    assert len(found) == 4, 'the %s of the privacy page should have one version per language: %s' % (field, found)


@on_privacy_pages
def test_privacy_og_locale_matches_page(name):
    code = PRIVACY_PAGES[name][0]
    assert page(name).meta('og:locale') == LOCALES[code], '%s: og:locale %r, expected %r' % (name, page(name).meta('og:locale'), LOCALES[code])


@on_privacy_pages
def test_privacy_canonical_url_is_the_page_itself(name):
    code = PRIVACY_PAGES[name][0]
    url = helpers.base() + code + '/' + PRIVACY[code]
    p = page(name)
    assert p.canonical == url and p.meta('og:url') == url, '%s: canonical %r and og:url %r, expected %r' % (name, p.canonical, p.meta('og:url'), url)


@on_privacy_pages
def test_privacy_alternates_point_to_the_translated_addresses(name):
    assert page(name).alternates == helpers.expected_alternates(PRIVACY), \
        '%s: different language versions (hreflang): %s' % (name, page(name).alternates)


@on_privacy_pages
def test_privacy_switcher_leads_to_the_same_page_in_each_language(name):
    code, tag = PRIVACY_PAGES[name]
    raw = page(name).raw
    missing = [other for other in CODES if ('<a href="/%s/%s" data-lang="%s"' % (other, PRIVACY[other], other)) not in raw]
    current = '<a href="/%s/%s" data-lang="%s" lang="%s" hreflang="%s" aria-current="true">' % (code, PRIVACY[code], code, tag, tag)
    assert not missing and current in raw and raw.count('aria-current="true"') == 1, \
        '%s: the switcher should lead to the privacy page in the four languages (missing: %s) and mark only %s' % (name, missing, code.upper())


@on_privacy_pages
def test_privacy_links_back_to_the_home_page_of_its_language(name):
    code = PRIVACY_PAGES[name][0]
    top = page(name).body.split('<header class="wrap top"', 1)[1].split('</header>', 1)[0]
    assert ('<a class="home" href="/%s/">' % code) in top, '%s: the link back to /%s/, at the top, is missing' % (name, code)


@on_privacy_pages
def test_privacy_share_image_is_the_one_of_its_language(name):
    p = page(name)
    home = page('%s/index.html' % PRIVACY_PAGES[name][0])
    assert image_exists(p.meta('og:image')) and p.meta('og:image') == home.meta('og:image') == p.meta('twitter:image') \
        and p.meta('og:image:alt') == home.meta('og:image:alt'), \
        '%s: the preview should be that of the language\'s home page: %s' % (name, p.meta('og:image'))


@on_privacy_pages
def test_privacy_is_shared_as_a_website(name):
    p = page(name)
    assert p.meta('og:type') == 'website' and p.meta('profile:first_name') is None, \
        '%s: the preview should be a website\'s (og:type website, without the profile data): og:type %r' % (name, p.meta('og:type'))


@on_privacy_pages
def test_privacy_structured_data_describes_the_page(name):
    p = page(name)
    nodes = [n for n in p.structured_data() or [] if n.get('@type') != 'Person']
    assert len(nodes) == 1 and nodes[0].get('@type') == 'WebPage' and nodes[0].get('url') == p.canonical \
        and nodes[0].get('inLanguage') == PRIVACY_PAGES[name][1], \
        '%s: the structured data should describe this page (a WebPage with its url and language): %s' % (name, nodes)


@on_privacy_pages
def test_privacy_has_the_same_person_as_home(name):
    assert page(name).person() == page('index.html').person(), '%s: the person\'s structured data differs from the home page\'s' % name


@on_privacy_pages
def test_privacy_has_no_unreplaced_marker(name):
    text = re.sub(r'<[^>]+>', ' ', page(name).body)
    found = re.search(r'\{[a-z_]+\}', text)
    assert not found, '%s: a marker left unreplaced in the text: %s' % (name, found.group(0) if found else '')


@pytest.mark.parametrize('name, what', [(n, w) for n in PRIVACY_PAGES for w in PRIVACY_LINKS])
def test_privacy_page_links_to_the_policies_and_the_email(name, what):
    main = page(name).body.split('<main', 1)[1].split('</main>', 1)[0]
    assert ('<a href="%s"' % PRIVACY_LINKS[what]) in main, '%s: the %s link (%s) is missing from the text' % (name, what, PRIVACY_LINKS[what])


@pytest.mark.parametrize('name, what', [(n, w) for n in PRIVACY_PAGES for w in ('Cloudflare', 'GitHub')])
def test_privacy_policy_links_say_they_are_in_english(name, what):
    found = [a for tag, a, line in page(name).tags if tag == 'a' and a.get('href') == PRIVACY_LINKS[what]]
    assert found and all(a.get('hreflang') == 'en' for a in found), '%s: the link to the policy (%s) should carry hreflang="en"' % (name, what)


# ---------- the footer's privacy sentence: a link to the privacy page in the language ----------

# Pages with a footer, and where the sentence leads: on the home page, which is the English edition, the English privacy page.
FOOTER_PAGES = {name: lang for name, lang in PAGES.items() if lang}
TAG_CODES = {tag: code for code, tag in CODES.items()}


def privacy_line(name):
    """The footer's second paragraph, the one with the privacy sentence."""
    raw = page(name).raw
    footer = raw[raw.find('<footer'):] if '<footer' in raw else ''
    found = re.search(r'<p class="colophon">.*?</p>\s*<p>(.*?)</p>', footer, flags=re.S)
    return found.group(1) if found else ''


@pytest.mark.parametrize('name', list(FOOTER_PAGES))
def test_footer_privacy_sentence_links_to_the_privacy_page_of_its_language(name):
    code = TAG_CODES[FOOTER_PAGES[name]]
    links = re.findall(r'<a href="([^"]+)"', privacy_line(name))
    assert links == ['/%s/%s' % (code, PRIVACY[code])], '%s: the privacy sentence should be a link to /%s/%s; links: %s' % (
        name, code, PRIVACY[code], links)


@pytest.mark.parametrize('name', list(FOOTER_PAGES))
def test_footer_privacy_link_is_marked_current_only_on_the_privacy_page(name):
    marked = 'aria-current="page"' in privacy_line(name)
    assert marked == (name in PRIVACY_PAGES), '%s: aria-current="page" on the footer\'s privacy link only on the privacy page itself' % name


# ---------- the site's scripts: nothing stored in the browser, nothing sent ----------

STORAGE_OR_NETWORK = re.compile(r'\b(document\.cookie|localStorage|sessionStorage|indexedDB|fetch|XMLHttpRequest|sendBeacon)\b')
SCRIPTS = os.path.join(helpers.REPO, 'src', 'js')


@pytest.mark.parametrize('script', sorted(n for n in os.listdir(SCRIPTS) if n.endswith('.js')))
def test_script_stores_and_sends_nothing(script):
    """It is what backs, on the privacy page, "stores nothing in your browser" and the sending of nothing."""
    text = open(os.path.join(SCRIPTS, script), encoding='utf-8').read()
    found = sorted(set(STORAGE_OR_NETWORK.findall(text)))
    assert not found, 'src/js/%s uses %s; the privacy page says the site neither stores nor sends anything' % (script, found)


# ---------- colophon (the footer's first line) ----------

COLOPHON = 'Non nisi te, Domine'
# Pages whose colophon is a link, and where to: on the home page, which is the English edition, the English Gratiarum actio page.
COLOPHON_LINKS = {'index.html': '/en/' + GRATIARUM, **{name: '/%s/%s' % (code, GRATIARUM) for name, (code, tag) in LANGUAGE_PAGES.items()}}


def colophon(name):
    """The footer's first paragraph, if it is the colophon; None if it is not."""
    raw = page(name).raw
    footer = raw[raw.find('<footer'):] if '<footer' in raw else ''
    found = re.search(r'<div class="foot">\s*<p class="colophon">(.*?)</p>', footer, flags=re.S)
    return found.group(1) if found else None


@pytest.mark.parametrize('name', list(COLOPHON_LINKS) + list(GRATIARUM_PAGES))
def test_colophon_is_the_first_line_of_the_footer(name):
    text = colophon(name)
    assert text is not None and COLOPHON in text, '%s: the footer should start with the colophon (%s)' % (name, COLOPHON)


@pytest.mark.parametrize('name', list(COLOPHON_LINKS))
def test_colophon_links_to_the_thanksgiving_page_of_its_language(name):
    links = re.findall(r'<a href="([^"]+)"', colophon(name) or '')
    assert links == [COLOPHON_LINKS[name]], '%s: the colophon should be a link to %s; links: %s' % (name, COLOPHON_LINKS[name], links)


@pytest.mark.parametrize('name', list(COLOPHON_LINKS))
def test_colophon_link_says_where_it_leads(name):
    note = re.search(r'<span class="vh"> \(([^)]+)\)</span></a>', colophon(name) or '')
    assert note, '%s: the colophon\'s link must tell screen readers where it leads' % name


@on_thanksgiving_pages
def test_colophon_is_not_a_link_on_the_thanksgiving_page(name):
    assert '<a ' not in (colophon(name) or '<a '), '%s: on the Gratiarum actio page itself, the colophon is not a link' % name


def test_404_has_no_colophon():
    assert COLOPHON not in page('404.html').raw, '404.html: the error page has neither footer nor colophon'


# ---------- Latin marked with lang="la" and the same in the four languages ----------

# The site's Latin passages, written here again, and not read from the templates.
# The epigraph goes in three fixed lines, one per clause; each clause is a passage.
LATIN = ['Non nisi te, Domine', 'Gratiarum actio', 'Ingressum instruas,', 'progressum dirigas,', 'egressum compleas.',
         'Creator ineffabilis', 'Domus et divitiae dantur a parentibus; a Domino autem proprie uxor prudens',
         'maxima amicitia esse videtur', 'Laus Deo.']


class LatinParser(HTMLParser):
    """The texts in the page's body, each with the language in force (the lang of the nearest element),
    and the text of each element marked with lang="la"."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.texts, self.latin, self.open = [], [], [], []
        self.in_body = False

    def handle_starttag(self, tag, attrs):
        if tag == 'body':
            self.in_body = True
        if tag in VOID:
            return
        lang = dict(attrs).get('lang') or (self.stack[-1][1] if self.stack else None)
        self.stack.append((tag, lang))
        if dict(attrs).get('lang') == 'la':
            self.open.append([len(self.stack), ''])

    def handle_endtag(self, tag):
        if tag in VOID or not self.stack:
            return
        if self.open and self.open[-1][0] == len(self.stack):
            self.latin.append(self.open.pop()[1])
        self.stack.pop()

    def handle_data(self, data):
        if self.in_body and data.strip():
            self.texts.append((data, self.stack[-1][1] if self.stack else None))
        for item in self.open:
            item[1] += data


@functools.lru_cache(maxsize=None)
def latin_of(name):
    parser = LatinParser()
    parser.feed(page(name).raw)
    return parser


@pytest.mark.parametrize('name', [n for n in PAGES if n != '404.html'])
def test_latin_is_marked_as_latin(name):
    unmarked = [(text.strip(), lang) for text, lang in latin_of(name).texts for phrase in LATIN if phrase in text and lang != 'la']
    assert not unmarked, '%s: a Latin passage without lang="la" (text, language in force): %s' % (name, unmarked)


@on_thanksgiving_pages
def test_thanksgiving_page_has_all_its_latin(name):
    found = ' '.join(text for text, lang in latin_of(name).texts if lang == 'la')
    missing = [phrase for phrase in LATIN if phrase not in found]
    assert not missing, '%s: these passages are missing, marked as Latin: %s' % (name, missing)


@pytest.mark.parametrize('group', ['portfolio', 'gratiarum'])
def test_latin_is_identical_in_the_four_languages(group):
    names = list(LANGUAGE_PAGES) if group == 'portfolio' else list(GRATIARUM_PAGES)
    found = {name: latin_of(name).latin for name in names}
    first = found[names[0]]
    different = {name: latin for name, latin in found.items() if latin != first}
    assert first and not different, 'Latin passages differ between the languages (%s):\n  %s: %s\n  %s' % (
        group, names[0], first, '\n  '.join('%s: %s' % item for item in different.items()))


# ---------- the projects that show (ADR 19) ----------

@functools.lru_cache(maxsize=None)
def pinned():
    """The addresses in src/pins.toml, in its order, read here again and not by the build."""
    import tomllib
    with open(os.path.join(helpers.REPO, 'src', 'pins.toml'), 'rb') as f:
        return [pin['repository'] for pin in tomllib.load(f)['pins']]


def listed_projects(texts):
    """The projects of the list, in its order, with their texts in a language file: [(address, texts), ...]."""
    return [(address, texts['projects'][address]) for address in pinned()]


# ---------- CVs and contact card ----------

CV_NAMES = ['arthur-cei-correa-cv-%s.pdf' % code for code in CODES]
# Each language's article list, as the CV writes it (without https:// and without the final slash).
CV_LIST = {code: 'arthurceicorrea.dev/%s/%s' % (code, ARTICLE_LISTS[code].rstrip('/')) for code in CODES}


def cv_articles():
    """The articles the CV carries: those marked with cv: true in the header."""
    return {slug: h for slug, h in helpers.article_headers().items() if h.get('cv') is True}


def test_at_most_two_articles_go_in_the_cv():
    assert len(cv_articles()) <= 2, 'cv: true in %d articles (%s); the CV takes two at most' % (len(cv_articles()), sorted(cv_articles()))


@pytest.mark.parametrize('slug', [s for s in helpers.article_headers() if s not in cv_articles()])
def test_cv_leaves_out_unmarked_articles(slug):
    summaries = helpers.article_headers()[slug]['summary']
    found = [code for code in CODES if squeezed(summaries[code]) in squeezed(cv_text('arthur-cei-correa-cv-%s.pdf' % code))]
    assert not found, 'the article %s does not have cv: true, but its summary is in the CV in %s' % (slug, found)


@pytest.mark.parametrize('code', list(CODES))
def test_cv_ends_its_articles_with_the_list_of_its_language(code):
    if not cv_articles():
        pytest.skip('no article with cv: true')
    assert CV_LIST[code] in cv_text('arthur-cei-correa-cv-%s.pdf' % code), \
        'arthur-cei-correa-cv-%s.pdf: the address of the article list, %s, is missing' % (code, CV_LIST[code])
# The footer of each CV's first page, written here and not read from the content.
CV_FOOTERS = {'pt': 'Página 1 de 2', 'en': 'Page 1 of 2', 'es': 'Página 1 de 2', 'it': 'Pagina 1 di 2'}


@functools.lru_cache(maxsize=None)
def cv_reader(name):
    from pypdf import PdfReader
    return PdfReader(helpers.path('cv', name))


@functools.lru_cache(maxsize=None)
def cv_text(name):
    return ''.join(p.extract_text() or '' for p in cv_reader(name).pages)


def squeezed(text):
    """Text without spaces or line breaks: the PDF extraction breaks the lines where the page broke."""
    return re.sub(r'\s+', '', text)


CV_PROJECTS = 4  # the CV carries the first four projects of the list (ADR 19)


def site_texts():
    """The page's texts that the CV must also carry, per language: (language, where, text)."""
    import tomllib
    found = []
    for code in CODES:
        with open(os.path.join(helpers.REPO, 'src', 'content', code + '.toml'), 'rb') as f:
            c = tomllib.load(f)
        found.append((code, 'intro.summary', c['intro']['summary']))
        found += [(code, 'intro.glance[%d]' % i, g['text']) for i, g in enumerate(c['intro']['glance'], 1)]
        for i, e in enumerate(c['education'], 1):
            found += [(code, 'education[%d].%s' % (i, k), e[k]) for k in ('title', 'meta', 'text')]
        for i, (address, p) in enumerate(listed_projects(c)[:CV_PROJECTS], 1):
            found += [(code, 'projects[%d].%s' % (i, k), p[k]) for k in ('title', 'meta', 'summary', 'stack')]
            found.append((code, 'projects[%d].role' % i, p['role']))
            found.append((code, 'projects[%d].repo' % i, address.split('://', 1)[1]))
        for i, g in enumerate(c['skills']['groups'], 1):
            found += [(code, 'skills.groups[%d].%s' % (i, k), g[k]) for k in ('name', 'items')]
        found += [(code, 'languages.items[%d]' % i, '%s (%s)' % (lang['name'], lang['level'])) for i, lang in enumerate(c['languages']['items'], 1)]
        found += [(code, 'article %s: summary.%s' % (slug, code), header['summary'][code]) for slug, header in cv_articles().items()]
    return [pytest.param(code, where, text, id='%s:%s' % (code, where)) for code, where, text in found]


def test_all_four_cvs_are_built():
    assert helpers.cv_files() == sorted(CV_NAMES), 'cv/: expected %s; found %s' % (sorted(CV_NAMES), helpers.cv_files())


@pytest.mark.parametrize('code, where, text', site_texts())
def test_cv_has_the_site_text(code, where, text):
    name = 'arthur-cei-correa-cv-%s.pdf' % code
    expected, found = squeezed(text), squeezed(cv_text(name))
    if where.endswith('.role'):
        # when the project's summary already states the role (SellOut EasyTrack), the CV does not repeat it:
        # it is enough to be in the summary, where it may start in lowercase and not end there
        expected, found = expected.rstrip('.').lower(), found.lower()
    source = 'the article %s, in src/articles/' % where.split()[1].rstrip(':') if where.startswith('article ') else 'src/content/%s.toml' % code
    assert expected in found, '%s: the text of %s from %s is missing: %r' % (name, where, source, text)


@pytest.mark.parametrize('name', CV_NAMES)
def test_cv_has_at_most_two_pages(name):
    pages = len(cv_reader(name).pages)
    assert pages <= 2, '%s: %d pages; the CV must fit in two' % (name, pages)


@pytest.mark.parametrize('name', CV_NAMES)
def test_cv_title_is_the_name(name):
    title = (cv_reader(name).metadata or {}).get('/Title')
    assert title == 'Arthur Cei Corrêa', '%s: document title %r; expected Arthur Cei Corrêa' % (name, title)


@pytest.mark.parametrize('code', list(CODES))
def test_cv_footer_numbers_pages_in_its_language(code):
    name = 'arthur-cei-correa-cv-%s.pdf' % code
    assert CV_FOOTERS[code] in cv_text(name), '%s: the footer "%s" is missing' % (name, CV_FOOTERS[code])


def test_pypdf_is_available():
    try:
        import pypdf  # noqa: F401
    except ImportError:
        pytest.fail('pypdf is not installed: run make setup')


@pytest.mark.parametrize('name', helpers.cv_files())
def test_cv_is_readable(name):
    assert len(cv_text(name)) > 500, '%s: little extractable text; the PDF must have text, not only images' % name


@pytest.mark.parametrize('name', helpers.cv_files())
def test_no_phone_number_in_cv(name):
    found = helpers.phones(cv_text(name))
    assert not found, '%s: there seems to be a phone number: %s' % (name, found)


@pytest.mark.parametrize('name', [n for n in helpers.cv_files() if not n.endswith('-en.pdf')])
def test_cv_footer_is_in_its_language(name):
    assert 'Page 1 of' not in cv_text(name), '%s: the footer is in English ("Page 1 of"), and not in the CV\'s language' % name


def test_vcard_has_name_and_site():
    card = helpers.read('arthur-cei-correa.vcf')
    assert card.startswith('BEGIN:VCARD') and 'FN:Arthur Cei Corrêa' in card and 'URL:' + helpers.base() in card, \
        'arthur-cei-correa.vcf: expected BEGIN:VCARD, FN:Arthur Cei Corrêa and URL:%s' % helpers.base()


def test_no_phone_number_in_vcard():
    card = helpers.read('arthur-cei-correa.vcf')
    found = helpers.phones(card) + (['TEL'] if re.search(r'(?im)^TEL[;:]', card) else [])
    assert not found, 'arthur-cei-correa.vcf: there seems to be a phone number: %s' % found


# ---------- articles: published addresses ----------

@pytest.mark.parametrize('address', helpers.published())
def test_published_address_still_exists(address):
    """A published address never disappears: changing an article's slug, or deleting it, fails here."""
    assert os.path.isfile(helpers.local_file(address)), \
        '%s is in tests/published.txt, but does not exist in the built site; a published article\'s slug does not change' % address


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_every_article_is_in_published_list(slug):
    assert '/en/articles/%s/' % slug in helpers.published(), \
        'the article %s, in src/articles/: add /en/articles/%s/ to tests/published.txt (publishing an article includes that line)' % (slug, slug)


# ---------- articles: each article's page ----------

on_article_pages = pytest.mark.parametrize('name', list(ARTICLE_PAGES))


def slug_of(name):
    return name.split('/')[2]


def header_of(name):
    return helpers.article_headers()[slug_of(name)]


@on_article_pages
def test_article_page_is_english_with_fixed_language(name):
    assert '<html lang="en" data-lang="en">' in page(name).raw, '%s: expected <html lang="en" data-lang="en">' % name


@on_article_pages
def test_article_title_and_description(name):
    p, header = page(name), header_of(name)
    title = helpers.plain_title(header['title']) + ' — Arthur Cei Corrêa'
    found = re.search(r'<title>([^<]*)</title>', p.raw)
    got = (found.group(1) if found else None, p.meta('og:title'), p.meta('description'), p.meta('og:description'))
    assert got == (title, title, header['summary']['en'], header['summary']['en']), \
        '%s: the title and description should be the article\'s title and the English summary: %s' % (name, got)


@on_article_pages
def test_article_heading_is_its_title(name):
    found = re.search(r'<h1>(.*?)</h1>', page(name).body, flags=re.S)
    text = re.sub(r'<[^>]+>', '', found.group(1)) if found else None
    assert text == helpers.plain_title(header_of(name)['title']), '%s: the page\'s title (h1) should be the article\'s: %r' % (name, text)


@on_article_pages
def test_article_canonical_is_itself_and_no_alternates(name):
    p = page(name)
    url = helpers.base() + name[:-len('index.html')]
    assert p.canonical == url and p.meta('og:url') == url and p.alternates == {}, \
        '%s: canonical %r, og:url %r and versions %s; expected %s and no hreflang, since the article exists only in English' % (
            name, p.canonical, p.meta('og:url'), p.alternates, url)


@on_article_pages
def test_article_is_shared_as_an_article(name):
    p, header = page(name), header_of(name)
    published = header['date'].isoformat()
    modified = article_day(header, 'updated').isoformat()
    got = (p.meta('og:type'), p.meta('og:locale'), p.meta('article:published_time'), p.meta('article:modified_time'))
    assert got == ('article', 'en_US', published, modified) and 'og:locale:alternate' not in p.raw \
        and p.meta('profile:first_name') is None and image_exists(p.meta('og:image')), \
        '%s: the preview of an article in English, with the dates %s and %s, without other locales: %s' % (name, published, modified, got)


@on_article_pages
def test_article_structured_data(name):
    p, header = page(name), header_of(name)
    works = [n for n in p.structured_data() or [] if n.get('@type') == 'Article']
    expected = {'headline': helpers.plain_title(header['title']), 'url': p.canonical, 'inLanguage': 'en',
                'datePublished': header['date'].isoformat(), 'dateModified': article_day(header, 'updated').isoformat(),
                'description': header['summary']['en']}
    got = {k: works[0].get(k) for k in expected} if len(works) == 1 else works
    assert got == expected and p.person() == page('index.html').person(), \
        '%s: the article\'s structured data differs from the expected (or the person differs from the home page\'s): %s' % (name, got)


def top_of(name):
    return page(name).body.split('<header class="wrap top"', 1)[1].split('</header>', 1)[0]


@on_article_pages
def test_article_has_no_language_switcher(name):
    """Stage 14: nothing in the article is translated, and the switcher took the reader out of it."""
    raw = page(name).raw
    assert 'class="langs"' not in raw and 'aria-current="true"' not in raw, '%s: the article\'s page should have no language switcher' % name


@on_article_pages
def test_article_trail_leads_to_the_root_and_the_english_list(name):
    """The trail: Home leads to the root, where the language script picks the visitor's home page;
    Articles, to the English list. The slash between the steps is only visual (CSS)."""
    trail = re.search(r'<nav class="trail" aria-label="([^"]+)">(.*?)</nav>', top_of(name), flags=re.S)
    steps = re.findall(r'<li><a href="([^"]+)"([^>]*)>([^<]+)</a></li>', trail.group(2)) if trail else []
    assert trail and trail.group(1) == 'Breadcrumb' and steps == [('/', '', 'Home'), ('/en/articles/', '', 'Articles')], \
        '%s: at the top, the trail should be Home (/) / Articles (/en/articles/): %s' % (name, steps)


@on_article_pages
def test_article_ends_with_links_to_the_other_lists_in_their_languages(name):
    end = re.search(r'<nav class="others" aria-label="Summaries in other languages">(.*?)</nav>', page(name).body, flags=re.S)
    links = re.findall(r'<a href="([^"]+)" lang="([^"]+)" hreflang="([^"]+)">([^<]+)</a>', end.group(1)) if end else []
    expected = [('/pt/' + ARTICLE_LISTS['pt'], 'pt-BR', 'pt-BR', 'Resumos em português'),
                ('/es/' + ARTICLE_LISTS['es'], 'es', 'es', 'Resúmenes en español'),
                ('/it/' + ARTICLE_LISTS['it'], 'it', 'it', 'Riassunti in italiano')]
    assert links == expected, '%s: at the end, the links to the Portuguese, Spanish and Italian lists, each in its own language: %s' % (name, links)


@on_article_pages
def test_article_breadcrumb_in_structured_data(name):
    p, header = page(name), header_of(name)
    crumbs = [n for n in p.structured_data() or [] if n.get('@type') == 'BreadcrumbList']
    items = [(i.get('position'), i.get('name'), i.get('item')) for i in crumbs[0]['itemListElement']] if len(crumbs) == 1 else crumbs
    expected = [(1, 'Home', helpers.base()), (2, 'Articles', helpers.base() + 'en/articles/'),
                (3, helpers.plain_title(header['title']), p.canonical)]
    assert items == expected, '%s: BreadcrumbList different from the expected: %s' % (name, items)


# words per minute, written here again, and not read from ci/body.py
WORDS_PER_MINUTE = 230


@on_article_pages
def test_article_reading_time_matches_its_word_count(name):
    """The reading time, under the date, is the number of words in the body (epigraph included) divided
    by 230, rounded up. The count here reads the built page."""
    p = page(name)
    body = p.body.split('<div class="body prose">', 1)[1].split('<nav class="others"', 1)[0]
    text = html.unescape(re.sub(r'<[^>]+>', ' ', body))
    words = len(re.findall(r"\w+(?:[’'-]\w+)*", text))
    hero = p.body.split('<header class="hero">', 1)[1].split('</header>', 1)[0]
    found = re.search(r'(\d+) min read', hero)
    assert found and int(found.group(1)) == max(1, math.ceil(words / WORDS_PER_MINUTE)), \
        '%s: %d words; the reading time should be %d min: %s' % (name, words, math.ceil(words / WORDS_PER_MINUTE), found and found.group(0))


@on_article_pages
def test_article_frontispiece(name):
    """Above the title, the kind; under it, the category, the date and the reading time (ADR 9)."""
    hero, header = page(name).body.split('<header class="hero">', 1)[1].split('</header>', 1)[0], header_of(name)
    expected = (helpers.KIND_LABELS[header['kind']]['en'], helpers.CATEGORY_LABELS[header['category']]['en'] + '; ')
    assert helpers.frontispiece(hero) == expected and re.search(r'<time datetime="[^"]+">[^<]+</time>.*?; \d+ min read</p>', hero, flags=re.S), \
        '%s: the frontispiece should have %r, the title, and %r with the date and the reading time: %s' % (name, expected[0], expected[1], helpers.frontispiece(hero))


@on_every_page
def test_licence_is_the_last_thing_on_each_articles_page_and_on_no_other(name):
    """The sentence, with its two exceptions, and its link. It covers the articles only (README.md, License), so
    no other page has it, nor a link to the licence in its frame."""
    p = page(name)
    written = re.findall(r'<p class="licence">(.*?)</p>', p.body, flags=re.S)
    linked = [url for tag, a, line, url in p.links() if urlsplit(url).hostname in ('creativecommons.org', 'www.creativecommons.org')]
    if name not in ARTICLE_PAGES:
        assert not written and not linked, '%s: the licence is of the articles, and this page is not one: %s %s' % (name, written, linked)
        return
    assert written == [helpers.LICENCE_ON_THE_PAGE] and linked == [helpers.LICENCE_URL], '%s: the sentence of the licence should be:\n  %s\n  and is %s' % (
        name, helpers.LICENCE_ON_THE_PAGE, written)
    assert re.search(r'</nav>\s*<p class="licence">.*?</p>\s*</div>\s*</article>', p.body, flags=re.S), '%s: the licence should come after the links to the lists' % name


@on_article_pages
def test_article_shows_its_date_in_english(name):
    day = header_of(name)['date']
    expected = '<time datetime="%s">%s %d, %d</time>' % (day.isoformat(), day.strftime('%B'), day.day, day.year)
    hero = page(name).body.split('<header class="hero">', 1)[1].split('</header>', 1)[0]
    assert expected in hero, '%s: the publication date, in English, under the title, is missing: %s' % (name, expected)


@on_article_pages
def test_article_has_no_unreplaced_marker(name):
    text = re.sub(r'<[^>]+>', ' ', page(name).body.split('<div class="body prose">')[0])
    found = re.search(r'\{[a-z_]+\}', text)
    assert not found, '%s: a marker left unreplaced in the text: %s' % (name, found.group(0) if found else '')


# ---------- articles: links in the body ----------

def body_links():
    return [pytest.param(name, tag, a, url, id='%s:%d:%s' % (name, line, short(url)))
            for name in ARTICLE_PAGES for tag, a, line, url in page(name).links(prose=True)]


@pytest.mark.parametrize('name', list(ARTICLE_PAGES))
def test_article_body_is_found(name):
    assert page(name).prose_tags(), '%s: the article\'s body (class="body prose") was not found' % name


@pytest.mark.parametrize('name', list(ARTICLE_PAGES))
def test_body_link_is_https_in_the_same_tab(name):
    """Every link the author writes. The pair of links of a footnote, which the build writes, is the one
    exception (ADR 17): the rule is helpers.body_link_problems."""
    problems = helpers.body_link_problems(page(name).body_tags())
    assert not problems, '%s: links in the body:\n  %s' % (name, '\n  '.join(problems))


@pytest.mark.parametrize('name, tag, attrs, url', [p for p in body_links() if p.values[3].startswith(helpers.base())])
def test_body_link_to_the_site_exists(name, tag, attrs, url):
    assert os.path.isfile(helpers.local_file(url[len(helpers.base()) - 1:])), '%s: the link leads to a page that does not exist on the site: %s' % (name, url)


@pytest.mark.parametrize('name', list(ARTICLE_PAGES))
def test_body_loads_nothing(name):
    """Nothing from elsewhere, and nothing but images: an image of the article, served by the site at the
    article's own address, with alternative text (ADR 17). The rule is helpers.body_resource_problems."""
    problems = helpers.body_resource_problems(page(name).body_tags(), '/' + name[:-len('index.html')])
    missing = [a['src'] for tag, a, line in page(name).prose_tags() if tag == 'img' and not os.path.isfile(helpers.local_file(a.get('src') or ''))]
    assert not problems and not missing, '%s: the article\'s body:\n  %s\n  images that are not in the site: %s' % (name, '\n  '.join(problems), missing)


@pytest.mark.parametrize('name', list(ARTICLE_PAGES))
def test_body_marks_only_languages(name):
    """A <span> is the language of a passage (<span lang="...">); or, in a block of code, a piece of code
    highlighted when the site was built, with a class and never a style (ADR 17). And the body has no tag and
    no attribute but those the build writes there. The rule is helpers.body_markup_problems."""
    problems = helpers.body_markup_problems(page(name).body_tags())
    assert not problems, '%s: the markup of the body:\n  %s' % (name, '\n  '.join(problems))


# The body's rules can fail: each fragment breaks one, and that rule must report it. The two real articles have no
# footnote, no code and no image, so without these the rules above would pass whatever they said (ADR 16).
SITE, HERE = 'https://arthurceicorrea.dev/', '/en/articles/an-article/'
NOTE = '<sup class="footnote-ref"><a href="#fn1" id="fnref1">[1]</a></sup>'
NOTES = '<section class="footnotes"><ol class="footnotes-list"><li id="fn1" class="footnote-item"><p>A note. %s</p></li></ol></section>'
BACK = '<a href="#fnref1" class="footnote-backref" aria-label="Back to reference 1">\u2191</a>'
# what the build writes: a link, a marked passage, a link between notes with its language, an image, highlighted code,
# a footnote cited twice, a heading of each level, a line break and a link with a title
GOOD_BODY = ('<p>A <a href="https://example.org/">link</a>, <span lang="la">Deo gratias</span>, '
             '<a href="https://arthurceicorrea.dev/en/articles/other/" lang="grc-Latn">telos</a>.' + NOTE + '</p>\n'
             '<p><img src="/en/articles/an-article/figure-one.png" alt="A figure" width="40" height="30"> Again.<sup class="footnote-ref"><a href="#fn1" id="fnref1:1">[1:1]</a></sup></p>\n'
             '<pre tabindex="0"><code class="language-python"><span class="k">def</span> <span class="l l-Scalar">f</span>():\n</code></pre>\n<pre tabindex="0"><code>plain\n</code></pre>\n'
             '<h2>Two</h2>\n<h3>Three</h3>\n<h4>Four</h4>\n<h5>Five</h5>\n<h6>Six</h6>\n'
             '<p>A line<br>\nand another, with <a href="https://example.org/" title="A title">a link that has a title</a>.</p>\n'
             '<hr class="footnotes-sep">\n'
             + NOTES % (BACK + ' <a href="#fnref1:1" class="footnote-backref" aria-label="Back to reference 1:1">\u2191</a>'))
# (the rule, a body that breaks it, what the rule must say)
BAD_BODIES = {
    'an http link': ('link', '<p><a href="http://example.org/">x</a></p>', 'a link in the body is https'),
    'a link to a path of the site': ('link', '<p><a href="/en/">x</a></p>', 'a link in the body is https'),
    'a link that runs a script': ('link', '<p><a href="javascript:alert(1)">x</a></p>', 'a link in the body is https'),
    'a link to an e-mail': ('link', '<p><a href="mailto:someone@example.org">x</a></p>', 'a link in the body is https'),
    'a link without an address': ('link', '<p><a>x</a></p>', 'a link in the body is https'),
    'a link in another tab': ('link', '<p><a href="https://example.org/" target="_blank">x</a></p>', 'opens in the same tab'),
    'a link to the top of the page': ('link', '<p><a href="#top">x</a></p>', 'a link in the body is https'),
    'a link to a footnote written by hand': ('link', '<p>Text.' + NOTE + ' See <a href="#fn1">the note</a>.</p>' + NOTES % BACK, 'not the number of a footnote'),
    'the number of a footnote that is not there': ('link', '<p>Text.' + NOTE + '</p>', 'not the number of a footnote'),
    'the number of a footnote outside <sup>': ('link', '<p><a href="#fn1" id="fnref1">[1]</a></p>' + NOTES % BACK, 'not the number of a footnote'),
    'the number of a footnote with the id of another': ('link', '<p>Text.' + NOTE + '<sup><a href="#fn1" id="fnref2">[1]</a></sup></p>' + NOTES % BACK,
                                                        'not the number of a footnote'),
    'a way back that leads nowhere': ('link', NOTES % BACK, 'not the way back from a footnote'),
    'a way back outside its footnote': ('link', '<p>Text.' + NOTE + BACK + '</p>' + NOTES % '', 'not the way back from a footnote'),
    'a way back to the number of another footnote': (
        'link', '<p>Text.' + NOTE + '<sup><a href="#fn2" id="fnref2">[2]</a></sup></p><ol><li id="fn1"><p>One. ' + BACK.replace('fnref1', 'fnref2')
        + '</p></li><li id="fn2"><p>Two. ' + BACK.replace('fnref1', 'fnref2') + '</p></li></ol>', '<a href="#fnref2">: not the way back from a footnote'),
    'an id on a paragraph': ('link', '<p id="content">Text.</p>', 'only a footnote'),
    'an id on a heading': ('link', '<h2 id="fn1">Text.</h2>', 'only a footnote'),
    'an id that is not a footnote on a link': ('link', '<p><a href="https://example.org/" id="top">x</a></p>', 'only a footnote'),
    'an address on a tag that is not a link': ('link', '<p><area href="https://example.org/"></p>', 'only <a> has an address'),
    'a link to https and nothing': ('link', '<p><a href="https://">x</a></p>', 'a link in the body is https'),
    'a link that also reports where it was clicked': ('link', '<p><a href="https://example.org/" ping="https://example.org/p">x</a></p>',
                                                      'this one has ping="https://example.org/p"'),
    'a link that opens another window': ('link', '<p><a href="https://example.org/" rel="opener">x</a></p>', 'this one has rel="opener"'),
    'a link with a class': ('link', '<p><a href="https://example.org/" class="vh">x</a></p>', 'this one has class="vh"'),
    'a link with a language that is not one': ('link', '<p><a href="https://example.org/" lang="Latin!">x</a></p>', 'this one has lang="Latin!"'),
    'an https link with the id of the number of a footnote': ('link', '<p><sup><a href="https://example.org/#fn1" id="fnref1">[1]</a></sup></p>',
                                                               'this one has id="fnref1"'),
    'the number of a footnote with a class': ('link', '<p>Text.<sup><a href="#fn1" id="fnref1" class="vh">[1]</a></sup></p>' + NOTES % BACK,
                                              'not the number of a footnote'),
    'a way back without its name': ('link', '<p>Text.' + NOTE + '</p>' + NOTES % '<a href="#fnref1" class="footnote-backref">back</a>',
                                    'not the way back from a footnote'),
    'a way back with an empty name': ('link', '<p>Text.' + NOTE + '</p>' + NOTES % '<a href="#fnref1" class="footnote-backref" aria-label=" ">back</a>',
                                      'not the way back from a footnote'),
    'a way back with another class': ('link', '<p>Text.' + NOTE + '</p>' + NOTES % '<a href="#fnref1" class="vh" aria-label="Back">back</a>',
                                      'not the way back from a footnote'),
    'an id on two tags': ('link', '<p>Text.' + NOTE + ' More.' + NOTE + '</p>' + NOTES % BACK, 'the id fnref1 is on 2 tags of the body'),
    'an address written twice, the first to run a script': ('link', '<p><a href="javascript:alert(1)" href="https://example.org/">x</a></p>',
                                                            'a link in the body is https'),
    'an image from another site': ('resource', '<p><img src="https://example.org/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image of another article': ('resource', '<p><img src="/en/articles/other/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image from the site root': ('resource', '<p><img src="/og.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image written in its address': ('resource', '<p><img src="data:image/png;base64,iVBORw0KGgo=" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an svg': ('resource', '<p><img src="/en/articles/an-article/x.svg" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image in a folder': ('resource', '<p><img src="/en/articles/an-article/img/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image without alt': ('resource', '<p><img src="/en/articles/an-article/x.png" width="40" height="30"></p>', 'an image has src, alt, width and height'),
    'an image with an empty alt': ('resource', '<p><img src="/en/articles/an-article/x.png" alt=" " width="40" height="30"></p>', 'without alternative text'),
    'an image with a title': ('resource', '<p><img src="/en/articles/an-article/x.png" alt="x" title="t" width="40" height="30"></p>', 'an image has src, alt, width and height'),
    'an image without its size': ('resource', '<p><img src="/en/articles/an-article/x.png" alt="x"></p>', 'an image has src, alt, width and height'),
    'an image without its height': ('resource', '<p><img src="/en/articles/an-article/x.png" alt="x" width="40"></p>', 'an image has src, alt, width and height'),
    'an image with a width that is not a number of pixels': (
        'resource', '<p><img src="/en/articles/an-article/x.png" alt="x" width="100%" height="30"></p>', 'whole numbers of pixels'),
    'an image with no height': ('resource', '<p><img src="/en/articles/an-article/x.png" alt="x" width="40" height="0"></p>', 'whole numbers of pixels'),
    'an image that loads late by a mark of its own': (
        'resource', '<p><img src="/en/articles/an-article/x.png" alt="x" width="40" height="30" loading="lazy"></p>', 'an image has src, alt, width and height'),
    'code the keyboard may not reach': ('markup', '<pre><code>x</code></pre>', '<pre> without tabindex'),
    'code before everything else for the keyboard': ('markup', '<pre tabindex="1"><code>x</code></pre>', '<pre> with tabindex="1"'),
    'a paragraph the keyboard reaches': ('markup', '<p tabindex="0">x</p>', '<p> with tabindex="0"'),
    'an image without its size in the feed': (
        'feed', '<p><img src="https://arthurceicorrea.dev/en/articles/an-article/x.png" alt="x"></p>', 'an image has src, alt, width and height'),
    'an image with other sizes': ('resource', '<p><img src="/en/articles/an-article/x.png" alt="x" srcset="https://example.org/x.png 2x" width="40" height="30"></p>', 'an image has src, alt, width and height'),
    'an image with two addresses, the first from another site': (
        'resource', '<p><img src="https://example.org/x.png" src="/en/articles/an-article/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'a script': ('resource', '<script src="/assets/x.js"></script>', '<script>: the body loads nothing but its own images'),
    'a frame': ('resource', '<iframe src="https://example.org/"></iframe>', '<iframe>: the body loads nothing'),
    'a video': ('resource', '<video src="/x.mp4"></video>', '<video>: the body loads nothing'),
    'a stylesheet': ('resource', '<link rel="stylesheet" href="/x.css">', '<link>: the body loads nothing'),
    'a style block': ('resource', '<style>p { color: red }</style>', '<style>: the body loads nothing'),
    'a form': ('resource', '<form action="/x"></form>', '<form>: the body loads nothing'),
    'a style attribute': ('resource', '<p style="color: red">x</p>', '<p> with style'),
    'a click handler': ('resource', '<p onclick="x()">x</p>', '<p> with onclick'),
    'highlighted code with a style': ('resource', '<pre tabindex="0"><code><span style="color: #008000">def</span></code></pre>', '<span> with style'),
    'a span with a class outside code': ('markup', '<p><span class="k">x</span></p>', 'outside a block of code'),
    'a span with a class in code inside a sentence': ('markup', '<p><code><span class="k">x</span></code></p>', 'outside a block of code'),
    'a span with an empty language': ('markup', '<p><span lang="">x</span></p>', 'outside a block of code'),
    'a span with a language and a class': ('markup', '<p><span lang="la" class="x">x</span></p>', 'outside a block of code'),
    'a bare span': ('markup', '<p><span>x</span></p>', 'outside a block of code'),
    'highlighted code with a style and no class': ('markup', '<pre tabindex="0"><code><span style="color: #008000">def</span></code></pre>', 'highlighted code has a class'),
    'highlighted code with a class and an id': ('markup', '<pre tabindex="0"><code><span class="k" id="x">def</span></code></pre>', 'highlighted code has a class'),
    'highlighted code with a language': ('markup', '<pre tabindex="0"><code><span lang="la">def</span></code></pre>', 'highlighted code has a class'),
    'a span with a language that is not one': ('markup', '<p><span lang="not a language!!">x</span></p>', 'outside a block of code'),
    # a tag or an attribute that the build does not write, whatever it is: the rule lists what the body has
    'an image under the name browsers also read': ('markup', '<p><image src="https://example.org/x.png"></image></p>', '<image>: not a tag the build writes'),
    'a button that is an image': ('markup', '<p><input type="image" src="https://example.org/x.png" alt="x"></p>', '<input>: not a tag the build writes'),
    'a drawing': ('markup', '<svg></svg>', '<svg>: not a tag the build writes'),
    'a page that sends its reader elsewhere': ('markup', '<meta http-equiv="refresh" content="0;url=https://example.org/">', '<meta>: not a tag the build writes'),
    'every link in another tab': ('markup', '<base target="_blank">', '<base>: not a tag the build writes'),
    'a table': ('markup', '<table></table>', '<table>: not a tag the build writes'),
    'a link to another site without its scheme': ('link', '<p><a href="//example.org/x">x</a></p>', 'a link in the body is https'),
    'a link with its scheme in capitals': ('link', '<p><a href="HTTPS://example.org/x">x</a></p>', 'a link in the body is https'),
    'a way back that opens another tab': ('link', '<p>Text.' + NOTE + '</p>' + NOTES % BACK.replace(' class=', ' target="_blank" class='),
                                          'not the way back from a footnote'),
    'an image whose name goes on to another file': ('resource', '<p><img src="/en/articles/an-article/x.png/../../../../og.svg" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image with a question in its address': ('resource', '<p><img src="/en/articles/an-article/x.png?a=b" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image of an article whose address ends like this one': ('resource', '<p><img src="/en/articles/my-article/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an epigraph hidden by a class of the site': ('markup', '<figure class="vh"></figure>', '<figure> with class="vh"'),
    'an item hidden by a class of the site': ('markup', '<ul><li class="vh">One.</li></ul>', '<li> with class="vh"'),
    'a rule hidden by a class of the site': ('markup', '<hr class="vh">', '<hr> with class="vh"'),
    'a number above the line hidden by a class of the site': ('markup', '<p><sup class="vh">1</sup></p>', '<sup> with class="vh"'),
    'a section hidden by a class of the site': ('markup', '<section class="vh"></section>', '<section> with class="vh"'),
    'a list that starts at no number': ('markup', '<ol start="x"><li>One.</li></ol>', '<ol> with start="x"'),
    'a table in the feed': ('feed', '<table></table>', '<table>: not a tag the build writes'),
    'a paragraph hidden by a class of the site, in the feed': ('feed', '<p class="vh">Hidden.</p>', '<p> with class="vh"'),
    'a division': ('markup', '<div></div>', '<div>: not a tag the build writes'),
    'a level-1 heading': ('markup', '<h1>Text.</h1>', '<h1>: not a tag the build writes'),
    'a paragraph hidden by a class of the site': ('markup', '<p class="vh">Text.</p>', '<p> with class="vh"; in the body of an article, <p> has no attribute'),
    'a heading with a language': ('markup', '<h2 lang="la">Text.</h2>', '<h2> with lang="la"'),
    'a list with a class that is not the footnotes\'': ('markup', '<ol class="vh"><li>One.</li></ol>', '<ol> with class="vh"; in the body of an article, <ol> has class, start'),
    'code with a class that is not a language': ('markup', '<pre tabindex="0"><code class="t">x</code></pre>', '<code> with class="t"'),
    'an item with an id that is not a footnote\'s': ('markup', '<ul><li id="content">One.</li></ul>', '<li> with id="content"'),
    'a quotation with its source in an attribute': ('markup', '<blockquote cite="https://example.org/"><p>Text.</p></blockquote>', '<blockquote> with cite='),
    'a footnote link as the feed may not carry it': ('feed', '<p>Text.' + NOTE + '</p>', '<a href="#fn1">: not a whole https address'),
    'an image as the feed may not carry it': ('feed', '<p><img src="/en/articles/an-article/x.png" alt="x" width="40" height="30"></p>', '<img src="/en/articles/an-article/x.png">: not a whole'),
    'an http link in the feed': ('feed', '<p><a href="http://example.org/">x</a></p>', 'not a whole https address'),
    # whole, and still not the site's: the feed's body is the page's, and keeps its rules
    'an image from another site in the feed': ('feed', '<p><img src="https://example.org/x.png" alt="x" width="40" height="30"></p>', "an image comes from the article's own address"),
    'an image of another article in the feed': ('feed', '<p><img src="https://arthurceicorrea.dev/en/articles/other/x.png" alt="x" width="40" height="30"></p>',
                                                "an image comes from the article's own address"),
    'a way back to another site in the feed': (
        'feed', '<p>Text.' + NOTE.replace('"#', '"%s%s#' % (SITE, HERE[1:])) + '</p>'
        + NOTES % '<a href="https://example.org/#fnref1" class="footnote-backref" aria-label="Back to reference 1">back</a>', 'this one has aria-label='),
    'a link in another tab in the feed': ('feed', '<p><a href="https://example.org/" target="_blank">x</a></p>', 'opens in the same tab'),
}


def body_problems(rule, body):
    tags = helpers.body_tags('<div class="body prose">%s</div>' % body)
    return {'link': lambda: helpers.body_link_problems(tags), 'resource': lambda: helpers.body_resource_problems(tags, HERE),
            'markup': lambda: helpers.body_markup_problems(tags), 'feed': lambda: helpers.feed_body_problems(body, SITE, HERE[1:])}[rule]()


@pytest.mark.parametrize('case', list(BAD_BODIES))
def test_body_rule_reports(case):
    rule, body, expected = BAD_BODIES[case]
    problems = body_problems(rule, body)
    assert len(problems) == 1 and expected in problems[0], 'the %s rule should report one problem, with %r: %s' % (rule, expected, problems)


@pytest.mark.parametrize('rule', ['link', 'resource', 'markup'])
def test_body_rule_accepts_what_the_build_writes(rule):
    assert body_problems(rule, GOOD_BODY) == [], 'the %s rule refuses a body as the build writes it' % rule
    whole = GOOD_BODY.replace('"#fn', '"%s%s#fn' % (SITE, HERE[1:])).replace('"/en/', '"%sen/' % SITE)
    assert body_problems('feed', whole) == [] and len(body_problems('feed', GOOD_BODY)) == 5, 'the feed rule: %s' % body_problems('feed', GOOD_BODY)


# ---------- articles: the four lists ----------

on_list_pages = pytest.mark.parametrize('name', list(LIST_PAGES))
# The sentence at the top of the lists that are not in English; written here again, and not read from the language files.
WRITTEN_IN = {'pt': 'Os artigos são escritos em inglês.', 'es': 'Los artículos están escritos en inglés.',
              'it': 'Gli articoli sono scritti in inglese.'}


@on_list_pages
def test_list_has_fixed_language(name):
    code, tag = LIST_PAGES[name]
    assert ('<html lang="%s" data-lang="%s">' % (tag, code)) in page(name).raw, '%s: expected <html lang="%s" data-lang="%s">' % (name, tag, code)


@on_list_pages
def test_list_title_and_description_are_in_page_language(name):
    p = page(name)
    title, desc = edition_attributes(name, LIST_PAGES[name][1])
    found = re.search(r'<title>([^<]*)</title>', p.raw)
    got = (found.group(1) if found else None, p.meta('description'), p.meta('og:description'), p.meta('og:title'))
    assert title and desc and got == (title, desc, desc, title), '%s: title and description not in the page\'s language: %s' % (name, got)


@on_list_pages
def test_list_canonical_and_alternates(name):
    p = page(name)
    code = LIST_PAGES[name][0]
    url = helpers.base() + code + '/' + ARTICLE_LISTS[code]
    assert p.canonical == url and p.alternates == helpers.expected_alternates(ARTICLE_LISTS) and p.meta('og:locale') == LOCALES[code], \
        '%s: canonical %r, versions %s and og:locale %r' % (name, p.canonical, p.alternates, p.meta('og:locale'))


@on_list_pages
def test_list_switcher_leads_to_the_same_list_in_each_language(name):
    code, tag = LIST_PAGES[name]
    raw = page(name).raw
    missing = [other for other in CODES if ('<a href="/%s/%s" data-lang="%s"' % (other, ARTICLE_LISTS[other], other)) not in raw]
    current = '<a href="/%s/%s" data-lang="%s" lang="%s" hreflang="%s" aria-current="true">' % (code, ARTICLE_LISTS[code], code, tag, tag)
    assert not missing and current in raw and raw.count('aria-current="true"') == 1, \
        '%s: the switcher should lead to the list in the four languages (missing: %s) and mark only %s' % (name, missing, code.upper())


# The trail at the top of the lists, in the list's language; written here again, and not read from the language files.
TRAIL = {'pt': ('Trilha de navegação', 'Página inicial', 'Artigos'), 'en': ('Breadcrumb', 'Home', 'Articles'),
         'es': ('Ruta de navegación', 'Página de inicio', 'Artículos'), 'it': ('Percorso di navigazione', 'Pagina iniziale', 'Articoli')}


@on_list_pages
def test_list_trail_in_its_language_with_the_current_page(name):
    """The trail leads to the language's home page and marks the list itself as the current page."""
    code = LIST_PAGES[name][0]
    label, home, heading = TRAIL[code]
    trail = re.search(r'<nav class="trail" aria-label="([^"]+)">(.*?)</nav>', top_of(name), flags=re.S)
    steps = re.findall(r'<li><a href="([^"]+)"([^>]*)>([^<]+)</a></li>', trail.group(2)) if trail else []
    expected = [('/%s/' % code, '', home), ('/%s/%s' % (code, ARTICLE_LISTS[code]), ' aria-current="page"', heading)]
    assert trail and trail.group(1) == label and steps == expected, \
        '%s: at the top, the trail should be %s / %s, with the list marked as current: %s' % (name, home, heading, steps)


@pytest.mark.parametrize('name, slug', [(n, s) for n in LIST_PAGES for s in helpers.article_headers()])
def test_list_shows_each_article_with_the_summary_of_its_language(name, slug):
    code = LIST_PAGES[name][0]
    header = helpers.article_headers()[slug]
    assert helpers.list_shows(page(name).body, slug, header['summary'][code]), '%s: the article %s is missing, with the title in English (lang="en") and the summary in %s' % (name, slug, code)


@on_list_pages
def test_list_shows_the_kind_and_the_category_in_its_language(name):
    code = LIST_PAGES[name][0]
    expected = {slug: helpers.labels(h['kind'], h['category'], code) for slug, h in helpers.article_headers().items()}
    assert helpers.list_labels(page(name).body) == expected, '%s: before each date, the labels %s; expected %s' % (name, helpers.list_labels(page(name).body), expected)


@on_list_pages
def test_list_is_newest_first(name):
    slugs = re.findall(r'<h2 lang="en"><a href="/en/articles/([^/]+)/"', page(name).body)
    headers = helpers.article_headers()
    expected = sorted(headers, key=lambda s: (headers[s]['date'], s), reverse=True)
    assert slugs == expected, '%s: articles in the order %s; expected newest to oldest: %s' % (name, slugs, expected)


@on_list_pages
def test_list_says_articles_are_in_english(name):
    code = LIST_PAGES[name][0]
    text = re.sub(r'<[^>]+>', ' ', page(name).body)
    if code == 'en':
        assert not any(sentence in text for sentence in WRITTEN_IN.values()), '%s: the English list does not say the articles are in English' % name
    else:
        assert WRITTEN_IN[code] in text, '%s: the sentence "%s" is missing' % (name, WRITTEN_IN[code])


@on_list_pages
def test_list_links_to_the_feed(name):
    assert '<a href="/feed.xml" type="application/atom+xml">' in page(name).body, '%s: the link to the feed is missing' % name


@pytest.mark.parametrize('name', [n for n, e in PAGES.items() if e])
def test_page_announces_the_feed(name):
    assert '<link rel="alternate" type="application/atom+xml" href="/feed.xml"' in page(name).raw, '%s: the <head> does not announce the feed' % name


# ---------- articles: the feed ----------

ATOM = {'a': 'http://www.w3.org/2005/Atom'}
TAG = 'tag:arthurceicorrea.dev,2026-11-25:'


@functools.lru_cache(maxsize=None)
def feed():
    return ET.parse(helpers.path('feed.xml')).getroot()  # noqa: S314 -- the site's own build output


def feed_day(text):
    """The day of a feed date (RFC 3339), in the time zone it declares itself."""
    return datetime.datetime.fromisoformat(text).date()


def test_feed_is_well_formed_and_in_english():
    try:
        root = feed()
    except (ET.ParseError, OSError) as error:
        pytest.fail('feed.xml is not well-formed XML: %s' % error)
    assert root.tag == '{%s}feed' % ATOM['a'] and root.get('{http://www.w3.org/XML/1998/namespace}lang') == 'en', \
        'feed.xml should be an Atom feed with xml:lang="en"'


def test_feed_identifiers_are_unique_tag_uris():
    ids = [feed().find('a:id', ATOM).text] + [e.find('a:id', ATOM).text for e in feed().findall('a:entry', ATOM)]
    expected = [TAG + 'articles'] + [TAG + slug for slug in sorted(helpers.article_headers(), key=lambda s: (helpers.article_headers()[s]['date'], s), reverse=True)]
    assert ids == expected and len(set(ids)) == len(ids), 'feed.xml: identifiers %s; expected %s' % (ids, expected)


def test_feed_links_exist():
    links = [link.get('href') for link in feed().iter('{%s}link' % ATOM['a'])]
    missing = [href for href in links if not href.startswith(helpers.base()) or not os.path.isfile(helpers.local_file(href[len(helpers.base()) - 1:]))]
    assert links and not missing, 'feed.xml: links that do not exist in the built site: %s' % missing


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_feed_entry_matches_the_article_header(slug):
    header = helpers.article_headers()[slug]
    entries = [e for e in feed().findall('a:entry', ATOM) if e.find('a:id', ATOM).text == TAG + slug]
    assert len(entries) == 1, 'feed.xml: the article %s should have one entry' % slug
    e = entries[0]
    got = (e.find('a:title', ATOM).text, feed_day(e.find('a:published', ATOM).text), feed_day(e.find('a:updated', ATOM).text),
           e.find('a:summary', ATOM).text, e.find('a:link', ATOM).get('href'))
    expected = (helpers.plain_title(header['title']), header['date'], article_day(header, 'updated'), header['summary']['en'],
                helpers.base() + 'en/articles/%s/' % slug)
    assert got == expected, 'feed.xml: the entry for %s differs from the article\'s header:\n  %s\n  expected %s' % (slug, got, expected)
    assert e.find('a:content', ATOM).get('type') == 'html' and len(e.find('a:content', ATOM).text or '') > 500, \
        'feed.xml: the entry for %s should carry the full text (content type="html")' % slug


@pytest.mark.parametrize('slug', list(helpers.article_headers()))
def test_feed_addresses_are_whole_and_those_of_the_site_exist(slug):
    """Whoever reads the feed is not on the article's page: an image and the links of a footnote carry the whole
    address there (ADR 17), and with it the body keeps the rules of the page's (helpers.feed_body_problems); and
    each address of the site leads to a file of the site."""
    entry = [e for e in feed().findall('a:entry', ATOM) if e.find('a:id', ATOM).text == TAG + slug][0]
    body = entry.find('a:content', ATOM).text
    problems = helpers.feed_body_problems(body, helpers.base(), 'en/articles/%s/' % slug)
    parser = helpers.Parser()
    parser.feed(body)
    ours = [a[key] for tag, a, line in parser.tags for key in ('href', 'src') if (a.get(key) or '').startswith(helpers.base())]
    missing = [url for url in ours if not os.path.isfile(helpers.local_file(url[len(helpers.base()) - 1:]))]
    assert not problems and not missing, 'feed.xml: the entry for %s: %s; addresses of the site that do not exist: %s' % (slug, problems, missing)


def test_each_feed_entry_carries_the_licence():
    """In <rights>, as plain text, the sentence of the article's page, with the licence's address written out. Each
    entry has its own, and the feed none: an entry copied out of the feed keeps it (RFC 4287, 4.2.10)."""
    rights = [[(r.text, r.attrib) for r in e.findall('a:rights', ATOM)] for e in feed().findall('a:entry', ATOM)]
    assert rights and all(r == [(helpers.LICENCE_IN_THE_FEED, {})] for r in rights), 'feed.xml: each entry should have one <rights>, with:\n  %s\n  and they have %s' % (
        helpers.LICENCE_IN_THE_FEED, rights)
    assert feed().find('a:rights', ATOM) is None, 'feed.xml: the licence is of each entry, and not of the whole feed'


def test_feed_updated_is_the_newest_change():
    newest = max(article_day(h, 'updated') for h in helpers.article_headers().values())
    assert feed_day(feed().find('a:updated', ATOM).text) == newest, 'feed.xml: updated should be %s' % newest


# ---------- home page: the articles section ----------

# The section's anchor in each language, written here again; and the singular one, which ceased to exist in stage 13.
ARTICLES_ANCHOR = {'pt': 'artigos', 'en': 'articles', 'es': 'articulos', 'it': 'articoli'}
OLD_ANCHOR = {'pt': 'artigo', 'en': 'article', 'es': 'articulo', 'it': 'articolo'}
HOME_MAX = 3


def newest_first():
    headers = helpers.article_headers()
    return sorted(headers, key=lambda s: (headers[s]['date'], s), reverse=True)


def articles_section(name):
    """The HTML of the articles section of a portfolio page ('' if there is none)."""
    code = TAG_CODES[PAGES[name]]
    found = re.search(r'<section class="sec" id="%s">(.*?)</section>' % ARTICLES_ANCHOR[code], page(name).body, flags=re.S)
    return found.group(1) if found else ''


on_portfolio_pages = pytest.mark.parametrize('name', ['index.html'] + list(LANGUAGE_PAGES))


@on_portfolio_pages
def test_home_articles_section_has_the_new_anchor(name):
    code = TAG_CODES[PAGES[name]]
    body = page(name).body
    assert articles_section(name) and ('href="#%s"' % ARTICLES_ANCHOR[code]) in body and ('id="%s"' % OLD_ANCHOR[code]) not in body, \
        '%s: the section should have the anchor #%s, cited in the table of contents, and no longer #%s' % (name, ARTICLES_ANCHOR[code], OLD_ANCHOR[code])


@on_portfolio_pages
def test_home_shows_at_most_three_articles_newest_first(name):
    slugs = re.findall(r'<a href="/en/articles/([^/]+)/"', articles_section(name))
    expected = newest_first()[:HOME_MAX]
    assert slugs == expected, '%s: the section shows %s; expected the %d newest, newest to oldest: %s' % (name, slugs, HOME_MAX, expected)


@on_portfolio_pages
def test_home_features_the_newest_article_with_its_summary(name):
    code = TAG_CODES[PAGES[name]]
    slug = newest_first()[0]
    header = helpers.article_headers()[slug]
    section = articles_section(name)
    featured = section.split('<article class="entry">', 1)[1].split('</article>', 1)[0] if '<article class="entry">' in section else ''
    day = header['date'].isoformat()
    assert ('<a href="/en/articles/%s/" hreflang="en">' % slug) in featured and ('<time datetime="%s">' % day) in featured \
        and ('<p>%s</p>' % header['summary'][code]) in featured, \
        '%s: the featured article should be the newest (%s), with the date and the summary in %s' % (name, slug, code)


@on_portfolio_pages
def test_home_earlier_articles_have_title_and_date_only(name):
    section = articles_section(name)
    lines = re.findall(r'<li>(.*?)</li>', section, flags=re.S)
    headers = helpers.article_headers()
    earlier = newest_first()[1:HOME_MAX]
    problems = [slug for slug, line in zip(earlier, lines, strict=False)  # the assert below compares the lengths
                if ('<a href="/en/articles/%s/"' % slug) not in line or ('<time datetime="%s">' % headers[slug]['date'].isoformat()) not in line
                or any(summary in line for summary in headers[slug]['summary'].values())]
    assert len(lines) == len(earlier) and not problems, \
        '%s: the ones before the featured article should come on a line each, with only title and date (%d lines; with a problem: %s)' % (name, len(lines), problems)


@on_portfolio_pages
def test_home_section_links_to_the_list_of_its_language(name):
    code = TAG_CODES[PAGES[name]]
    assert ('<p class="all"><a href="/%s/%s">' % (code, ARTICLE_LISTS[code])) in articles_section(name), \
        '%s: the link to /%s/%s, at the end of the section, is missing' % (name, code, ARTICLE_LISTS[code])


@on_portfolio_pages
def test_home_section_says_articles_are_in_english(name):
    code = TAG_CODES[PAGES[name]]
    text = re.sub(r'<[^>]+>', ' ', articles_section(name))
    if code == 'en':
        assert not any(sentence in text for sentence in WRITTEN_IN.values()), '%s: the English section does not say the articles are in English' % name
    else:
        assert WRITTEN_IN[code] in text, '%s: the sentence "%s" is missing from the section' % (name, WRITTEN_IN[code])


# ---------- the portfolio on the page (ADR 16) ----------
# Each language file, read here again and not by the build, must be on the portfolio page of its
# language (of the projects, those of src/pins.toml, in its order) entry by entry, field by field and with the exact number of entries. A template that
# drops a field or cuts a loop short fails here, not only in the CV.

PORTFOLIO_PAGES = {'index.html': 'en', **{name: code for name, (code, tag) in LANGUAGE_PAGES.items()}}
on_each_portfolio = pytest.mark.parametrize('name, code', list(PORTFOLIO_PAGES.items()))


@functools.lru_cache(maxsize=None)
def language_file(code):
    import tomllib
    with open(os.path.join(helpers.REPO, 'src', 'content', code + '.toml'), 'rb') as f:
        return tomllib.load(f)


@functools.lru_cache(maxsize=None)
def unescaped_body(name):
    return html.unescape(page(name).body)


def portfolio_section(name, code, key):
    """The HTML of a section of the portfolio, found by its id in the language file, or by its title
    for the one that has no id (the languages); '' if it is not there."""
    section = language_file(code)['sections'][key]
    if 'id' in section:
        pattern = r'<section class="sec" id="%s">(.*?)</section>' % re.escape(section['id'])
    else:
        pattern = r'<section class="sec">\s*<h2>%s</h2>(.*?)</section>' % re.escape(section['title'])
    found = re.search(pattern, unescaped_body(name), flags=re.S)
    return found.group(1) if found else ''


def entries(section):
    return re.findall(r'<article class="entry">(.*?)</article>', section, flags=re.S)


def pairs(html_text):
    """The (term, description) pairs of the description lists in a piece of HTML, in order."""
    return [(dt.strip(), dd.strip()) for dt, dd in re.findall(r'<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', html_text, flags=re.S)]


def link_or_text(dd):
    """A description that is a link stands for its address; any other, for its text."""
    found = re.match(r'<a href="([^"]+)"', dd)
    return found.group(1) if found else dd


@on_each_portfolio
def test_portfolio_shows_every_project_with_every_field(name, code):
    c = language_file(code)
    listed = listed_projects(c)
    found = entries(portfolio_section(name, code, 'projects'))
    assert len(found) == len(listed), '%s: the page shows %d projects; src/pins.toml has %d' % (name, len(found), len(listed))
    ui = c['ui']
    problems = []
    for i, ((address, p), entry) in enumerate(zip(listed, found, strict=True), 1):
        for field, piece in (('title', '<h3>%s</h3>' % p['title']), ('meta', '<p class="meta">%s</p>' % p['meta']),
                             ('summary', '<p>%s</p>' % p['summary'])):
            if piece not in entry:
                problems.append('projects[%d].%s' % (i, field))
        expected = [(ui['stack'], p['stack']), (ui['repository'], address),
                    (ui['problem'], p['problem']), (ui['role'], p['role'])]
        shown = [(dt, link_or_text(dd)) for dt, dd in pairs(entry)]
        if shown != expected:
            problems.append('projects[%d]: stack, repository, problem and role %s, expected %s' % (i, shown, expected))
    assert not problems, '%s: missing or wrong on the page: %s' % (name, problems)


@on_each_portfolio
def test_portfolio_shows_every_education_entry(name, code):
    education = language_file(code)['education']
    found = entries(portfolio_section(name, code, 'education'))
    assert len(found) == len(education), \
        '%s: the page shows %d education entries; %s.toml has %d' % (name, len(found), code, len(education))
    problems = ['education[%d].%s' % (i, field) for i, (e, entry) in enumerate(zip(education, found, strict=True), 1)
                for field, piece in (('title', '<h3>%s</h3>' % e['title']), ('meta', '<p class="meta">%s</p>' % e['meta']),
                                     ('text', '<p>%s</p>' % e['text']))
                if piece not in entry]
    assert not problems, '%s: missing or wrong on the page: %s' % (name, problems)


@on_each_portfolio
def test_portfolio_shows_every_skill_group(name, code):
    """Each group with its items and, where it was used in a project, the link to each repository, in the order of the file
    (roadmap, stage D, item 6); a group with no projects in the file links to none."""
    expected = [(g['name'], g['items'], g.get('projects', [])) for g in language_file(code)['skills']['groups']]
    shown = [(dt, dd.split(' <span class="used">', 1)[0], re.findall(r'<a href="([^"]+)"', dd)) for dt, dd in pairs(portfolio_section(name, code, 'skills'))]
    assert shown == expected, '%s: the skill groups on the page are %s; %s.toml has %s' % (name, shown, code, expected)


@on_each_portfolio
def test_portfolio_shows_every_language(name, code):
    expected = [(item['name'], item['level']) for item in language_file(code)['languages']['items']]
    shown = pairs(portfolio_section(name, code, 'languages'))
    assert shown == expected, '%s: the languages on the page are %s; %s.toml has %s' % (name, shown, code, expected)


@on_each_portfolio
def test_portfolio_shows_every_glance_item(name, code):
    expected = [(g['term'], g['text']) for g in language_file(code)['intro']['glance']]
    found = re.search(r'<dl class="facts pair glance">(.*?)</dl>', unescaped_body(name), flags=re.S)
    shown = pairs(found.group(1)) if found else []
    assert shown == expected, '%s: the glance on the page is %s; %s.toml has %s' % (name, shown, code, expected)


# ---------- dates written out ----------
# The months and the order of each language are written here, not read from the language files, so a
# wrong format in one file (an Italian date in the English order) fails.

MONTHS = {
    'pt': ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'],
    'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    'es': ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'],
    'it': ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'],
}
DATE_ORDER = {'pt': '{day} de {month} de {year}', 'en': '{month} {day}, {year}', 'es': '{day} de {month} de {year}', 'it': '{day} {month} {year}'}
# The publication date of "From Purism to Prudence", 2026-08-24, as each list must show it.
AUGUST_24 = {'pt': '24 de agosto de 2026', 'en': 'August 24, 2026', 'es': '24 de agosto de 2026', 'it': '24 agosto 2026'}


def written_out(day, code):
    return DATE_ORDER[code].format(day=day.day, month=MONTHS[code][day.month - 1], year=day.year)


@pytest.mark.parametrize('code', list(CODES))
def test_written_out_matches_the_samples(code):
    assert written_out(datetime.date(2026, 8, 24), code) == AUGUST_24[code]


@pytest.mark.parametrize('name', [n for n, tag in PAGES.items() if tag])
def test_every_date_is_written_out_in_the_page_language(name):
    code = TAG_CODES[PAGES[name]]
    stamps = re.findall(r'<time datetime="(\d{4}-\d{2}-\d{2})">([^<]*)</time>', page(name).raw)
    wrong = [(day, text) for day, text in stamps if text != written_out(datetime.date.fromisoformat(day), code)]
    assert stamps and not wrong, '%s: dates not written out in %s: %s' % (name, code, wrong or 'no <time> at all')


@pytest.mark.parametrize('name', list(LIST_PAGES))
def test_list_shows_a_known_date_in_its_language(name):
    code = TAG_CODES[PAGES[name]]
    expected = '<time datetime="2026-08-24">%s</time>' % AUGUST_24[code]
    assert expected in page(name).raw, '%s: %s is missing' % (name, expected)


# ---------- the "Skip to content" link ----------


@pytest.mark.parametrize('name', [n for n, tag in PAGES.items() if tag])
def test_skip_link_is_the_first_link_and_leads_to_the_content(name):
    links = [a for tag, a, line in page(name).tags if tag == 'a']
    first = links[0] if links else {}
    assert first.get('class') == 'skip' and first.get('href') == '#content', \
        '%s: the first link should be the "Skip to content" link, <a class="skip" href="#content">; it is %s' % (name, first)
    targets = [tag for tag, a, line in page(name).tags if a.get('id') == 'content']
    assert targets == ['main'], '%s: the link should lead to the <main id="content">; elements with that id: %s' % (name, targets)
