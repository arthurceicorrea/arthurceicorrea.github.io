"""Test of the built site in a headless Chrome (formerly ci/smoke.py).

Serves the site's folder locally and checks:
- the home page with ?lang= in the four languages, on a phone and on a wide screen: it leads to
  the language's page (it stays on the home page, in English, with ?lang=en); the right edition,
  the switcher, the table of contents, the CV buttons, the fonts, no horizontal scroll, no error
  in the console (including CSP blocks); the same on the pages /pt/, /en/, /es/, /it/;
- the language pages: the language fixed even with another country's time zone, the title
  translated, and working without JavaScript;
- the home page without JavaScript: it stays in English; and the Back button does not return to it
  after taking the visitor to the page in their language;
- the language switcher, which leads from one page to another;
- the choice of language by country (simulated time zone): the home page leads to the language's
  page, and the 404 page shows the edition;
- the home page that leads away before it has all arrived, served slowly: what is cancelled then is no
  error, and what is cancelled without leading away is one;
- the back-to-top button, the current section in the table of contents, copying the e-mail and the
  project details;
- the projects after the third, on the forged site (five pins, two under the control), on a phone and on a
  wide screen: without JavaScript the first three show, the control opens with a click and shows the
  others, says how many it hides, with an arrow after the text, in EB Garamond and sentence case, leaves
  the details of its projects closed and causes no horizontal scroll; Tab reaches it with a visible
  outline, and Enter or Space opens it; and printed without JavaScript, every project shows, with its
  details;
- the skills, on the forged site, on a phone and on a wide screen: the line that says where a group was used is
  under its items, in EB Garamond and sentence case, as its links;
- the Gratiarum actio page (/pt/gratiarum-actio/ and the other three), on a phone and on a wide
  screen: the right edition, the Latin title, the switcher, the fonts, no horizontal scroll, no
  error in the console; the language fixed even with another country's time zone, and working
  without JavaScript;
- the footer's colophon: from the home page and from /pt/ it leads to the Gratiarum actio page in
  the page's language; there, the switcher leads to the same page in another language, and the link
  back, to the language's home page;
- the privacy page (/pt/privacidade/, /en/privacy/, /es/privacidad/, /it/privacy/), on a phone and
  on a wide screen: the right edition, the switcher, the fonts, no horizontal scroll, no error in
  the console; the language fixed even with another country's time zone, and working without
  JavaScript; the footer's privacy sentence leads to it in the page's language, and the switcher,
  to the translated address;
- the article lists (/pt/artigos/ and the other three) and the article pages, on a phone and on a
  wide screen: the right edition, the trail, the switcher on the lists and none on the article, the
  fonts (bold in EB Garamond semibold), no horizontal scroll, no error in the console; the article
  stays in English with Brazil's time zone and without JavaScript; the subheadings hang in the
  margin without horizontal scroll; the links at the end of the article lead to the lists, the list
  leads to the article, the article's trail leads to the English list and, through Home, to the
  visitor's home page, the list's trail leads to the language's home page, and the home page leads
  to the newest article; an old link to the singular anchor of the articles section (#artigo) leads
  to the top of the page, without error;
- after visiting every page, the browser holds no cookie from the site, and localStorage is empty:
  what the privacy page states;
- the 404 page in the browser's language.
- the keyboard, on the portfolio in the four languages, a list, the privacy page and an article: the
  first Tab focuses the "Skip to content" link, visible on the screen, Enter on it moves focus to the
  <main id="content">, and every element Tab reaches after it has an outline of at least 2px.
- the body of an article, on the forged one that has every component (tests/forged/articles/, built in
  a temporary folder: the published ones have no figure, footnote or code), on a phone, at the width
  where the subheadings move into the margin and on a wide screen: no horizontal scroll and no error in
  the console; a subheading beside an image and beside code; images with the size of their files, which
  keep their place while they load; a long line of code that scrolls inside its block with the arrow
  keys; a visible outline on the blocks of code and on the links of the footnotes; the drop cap on the
  first letter of the text, whatever the text opens with; every character outside code in the site's
  own fonts, and no Cinzel but the drop cap; and in print, the light palette and no line cut;
- the labels, on the forged research note and the four forged lists, on a phone and on a wide screen: no
  horizontal scroll, whatever the language, no error in the console, the fonts, and which is an
  inscription (the kind above the title, in Cinzel) and which is not (the others, in EB Garamond).

Each scenario (page, width, time zone, browser language) is opened only once; the tests check, one
by one, what was read from it. The scenario appears in brackets in the test's name.

Usage: make build && python -m pytest tests/test_browser.py
"""
import contextlib
import os
import time
import unicodedata
from urllib.parse import urlparse

import pytest

import helpers
import pictures
from conftest import Quiet, build_site, serving
from helpers import ARTICLE_LISTS, CODES, GRATIARUM, PRIVACY, published

STATE = """() => ({
  lang: document.documentElement.lang,
  editions: [...document.querySelectorAll('main > .t')].map(e => e.lang),
  visible: [...document.querySelectorAll('main > .t')].filter(e => getComputedStyle(e).display !== 'none').map(e => e.lang),
  title: document.title,
  path: location.pathname,
  current: [...document.querySelectorAll('.langs a[aria-current]')].map(a => a.dataset.lang),
  navVisible: !!document.querySelector('.langs') && getComputedStyle(document.querySelector('.langs')).display !== 'none',
  cv: [...document.querySelectorAll('a.btn')].filter(e => e.offsetParent !== null).map(a => a.getAttribute('href')),
  jumps: [...document.querySelectorAll('.jump a[href^="#"]')].filter(a => a.offsetParent !== null).map(a => { const t = document.getElementById(a.hash.slice(1)); return !!t && t.offsetParent !== null; }),
  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  fonts: [...document.fonts].filter(f => f.status !== 'unloaded').map(f => f.status),
  trail: !!document.querySelector('.trail') && getComputedStyle(document.querySelector('.trail')).display !== 'none',
  strong: [...document.querySelectorAll('main strong')].map(e => getComputedStyle(e).fontWeight),
  semibold: [...document.fonts].filter(f => f.family.includes('Garamond') && f.weight === '600').map(f => f.status)
})"""
WIDTHS = {360: 740, 1440: 900}


def plain(text):
    """A scenario's name without accents, so the test's id is readable and easy to filter with -k."""
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()


def landing(code):
    """The address the home page takes a visitor in this language to."""
    return '/' if code == 'en' else '/%s/' % code


def open_page(browser, site_url, path, errors=None, **options):
    options.setdefault('timezone_id', 'UTC')  # UTC: a time zone that points to no country
    options.setdefault('locale', 'en-US')
    ctx = browser.new_context(**options)
    page = ctx.new_page()
    # What is cancelled (net::ERR_ABORTED) when the home page takes the visitor to the page in their language is
    # not an error: the downloads it started, since the next page downloads what it needs, and the home page
    # itself, when it leads away before it has all arrived. Any other failure is.
    left_home = []

    def cancelled_by_the_home_page(r):
        home = urlparse(started.get(r, '')).path == '/' or (r.is_navigation_request() and urlparse(r.url).path == '/')
        return r.failure == 'net::ERR_ABORTED' and home

    if errors is not None:
        started = {}
        page.on('request', lambda r: started.__setitem__(r, page.main_frame.url))
        page.on('console', lambda m: errors.append(m.text) if m.type in ('error', 'warning') else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('requestfailed', lambda r: (left_home if cancelled_by_the_home_page(r) else errors).append('failed: ' + r.url))
    page.goto(site_url + path)
    page.wait_for_load_state('networkidle')
    if errors is not None and urlparse(page.url).path == '/':
        errors.extend(left_home)  # it did not leave the home page: the cancellation has no explanation, so it is an error
    return ctx, page


@pytest.fixture(scope='module')
def once():
    """Runs each scenario once and keeps the result: once(function, arguments...)."""
    results = {}

    def run(function, *args):
        key = (function.__name__,) + args
        if key not in results:
            results[key] = function(*args)
        return results[key]
    return run


# ---------- pages: the home page with ?lang= and the language pages, on a phone and on a wide screen ----------

def visit(browser, site_url, path, width):
    errors = []
    ctx, page = open_page(browser, site_url, path, errors, viewport={'width': width, 'height': WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    state = page.evaluate(STATE)
    ctx.close()
    return state, errors


PAGES = [pytest.param(code, path, width, id='/%s-%dpx' % (path, width))
         for code in CODES for path in ('?lang=' + code, code + '/') for width in WIDTHS]
on_every_page = pytest.mark.parametrize('code, path, width', PAGES)


@pytest.fixture
def state(once, browser, site_url, code, path, width):
    return once(visit, browser, site_url, path, width)


@pytest.mark.parametrize('code, path, width', [p for p in PAGES if p.values[1].startswith('?')])
def test_home_sends_visitor_to_language_page(state, code, path, width):
    s, errors = state
    assert s['path'] == landing(code), '/%s led to %s; expected %s' % (path, s['path'], landing(code))


@on_every_page
def test_right_edition_is_visible(state, code, path, width):
    s, errors = state
    assert s['lang'] == CODES[code] and s['visible'] == [CODES[code]], \
        '/%s: language %r and visible edition %s; expected %s' % (path, s['lang'], s['visible'], CODES[code])


@on_every_page
def test_page_has_only_one_edition(state, code, path, width):
    s, errors = state
    assert s['editions'] == [CODES[code]], '/%s: editions on the page %s; expected only %s' % (path, s['editions'], CODES[code])


@on_every_page
def test_switcher_is_visible_and_marks_active_language(state, code, path, width):
    s, errors = state
    assert s['current'] == [code] and s['navVisible'], '/%s: switcher visible=%s, marked %s; expected %s' % (path, s['navVisible'], s['current'], code)


@on_every_page
def test_jump_menu_leads_to_five_visible_sections(state, code, path, width):
    s, errors = state
    assert len(s['jumps']) == 5 and all(s['jumps']), '/%s: the table of contents should lead to 5 visible sections: %s' % (path, s['jumps'])


@on_every_page
def test_cv_buttons_are_in_active_language(state, code, path, width):
    s, errors = state
    expected = '/cv/arthur-cei-correa-cv-%s.pdf' % code
    assert len(s['cv']) == 2 and all(h == expected for h in s['cv']), '/%s: CV buttons %s; expected 2 for %s' % (path, s['cv'], expected)


@on_every_page
def test_fonts_are_loaded(state, code, path, width):
    s, errors = state
    assert s['fonts'] and all(f == 'loaded' for f in s['fonts']), '/%s: fonts not loaded: %s' % (path, s['fonts'])


@on_every_page
def test_no_horizontal_scroll(state, code, path, width):
    s, errors = state
    assert s['overflow'] <= 0, '/%s at %d px: the page scrolls %d px horizontally' % (path, width, s['overflow'])


@on_every_page
def test_console_has_no_errors_or_csp_blocks(state, code, path, width):
    s, errors = state
    assert not errors, '/%s: console errors or failed resources: %s' % (path, errors[:3])


# ---------- language pages: fixed language and no JavaScript ----------

def fixed_language(browser, site_url, code):
    ctx, page = open_page(browser, site_url, code + '/', timezone_id='Europe/Rome' if code != 'it' else 'America/Sao_Paulo')
    state = page.evaluate(STATE)
    ctx.close()
    return state


def without_javascript(browser, site_url, path):
    ctx, page = open_page(browser, site_url, path, java_script_enabled=False, timezone_id='America/Sao_Paulo', locale='pt-BR')
    state = page.evaluate(STATE)
    ctx.close()
    return state


@pytest.mark.parametrize('code', list(CODES))
def test_language_is_fixed_with_time_zone_of_another_country(once, browser, site_url, code):
    s = once(fixed_language, browser, site_url, code)
    assert s['lang'] == CODES[code], '/%s/ with another country\'s time zone showed %r' % (code, s['lang'])


@pytest.mark.parametrize('code', list(CODES))
def test_language_page_works_without_javascript(once, browser, site_url, code):
    s = once(without_javascript, browser, site_url, code + '/')
    tag = CODES[code]
    assert s['lang'] == tag and s['visible'] == [tag] and s['current'] == [code] and s['navVisible'], \
        '/%s/ without JavaScript: language %r, visible edition %s, switcher %s' % (code, s['lang'], s['visible'], s['current'])


def test_title_is_translated_on_four_pages(once, browser, site_url):
    titles = {once(fixed_language, browser, site_url, code)['title'] for code in CODES}
    assert len(titles) == 4, 'there should be four titles, one per language: %s' % titles


# ---------- home page: without JavaScript, and the Back button ----------

def test_home_without_javascript_stays_in_english(once, browser, site_url):
    s = once(without_javascript, browser, site_url, '')
    assert s['lang'] == 'en' and s['visible'] == ['en'] and s['current'] == ['en'] and s['path'] == '/', \
        'home page without JavaScript: language %r, visible edition %s, switcher %s, address %s' % (s['lang'], s['visible'], s['current'], s['path'])


def test_back_does_not_return_to_home_after_redirect(browser, site_url):
    ctx, page = open_page(browser, site_url, '', timezone_id='Europe/Rome')
    page.go_back()
    url = page.url
    ctx.close()
    assert not url.startswith(site_url), 'the Back button returned to the site (%s): the home page stayed in the history' % url


@pytest.mark.parametrize('anchor, expected', [('#projetos', 'pt/#projetos'), ('', 'pt/')], ids=['with-anchor', 'without-anchor'])
def test_home_redirect_keeps_the_anchor(browser, site_url, anchor, expected):
    # The home page leads to the language's page with the URL's anchor, if there is one, and without a trailing "#" if there is not.
    ctx, page = open_page(browser, site_url, anchor, timezone_id='America/Sao_Paulo')
    href = page.evaluate('location.href')
    ctx.close()
    assert href == site_url + expected, 'Brazil\'s time zone, /%s: the home page led to %s; expected /%s' % (anchor, href, expected)


@pytest.mark.parametrize('anchor', ['#//evil.example/', '#javascript:alert(1)', '#"><img src=x onerror=alert(1)>', '#<script>alert(1)</script>'],
                         ids=['other-domain', 'javascript', 'html', 'script'])
def test_home_redirect_ignores_hostile_anchors(browser, site_url, anchor):
    # The anchor comes after the path: it changes neither the domain nor the path, and never becomes HTML or code.
    # It was the reason for dismissing CodeQL's alerts 3 and 4 as false positives, before the address came from a
    # closed table (ADR 20).
    ctx = browser.new_context(timezone_id='America/Sao_Paulo', locale='en-US')
    page = ctx.new_page()
    dialogs, errors = [], []
    page.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
    page.on('pageerror', lambda e: errors.append(str(e)))
    # A block by the security policy (for example, of an injected onerror) shows as an error in the console.
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.goto(site_url + anchor)
    page.wait_for_load_state('networkidle')
    origin, path, kept, injected = page.evaluate(
        '[location.origin, location.pathname, decodeURIComponent(location.hash), !!document.querySelector("[onerror], script:not([src]):not([type])")]')
    ctx.close()
    assert origin + '/' == site_url and path == '/pt/', \
        'anchor %r: the home page led to %s%s; expected %spt/' % (anchor, origin, path, site_url)
    assert kept == anchor, 'anchor %r: the address carries the anchor %r; it did not stay an anchor' % (anchor, kept)
    assert not injected, 'anchor %r: the page gained an element with onerror, or a script: the anchor became HTML' % anchor
    assert not dialogs and not errors, 'anchor %r: dialog %s, errors %s' % (anchor, dialogs, errors[:2])


@pytest.mark.parametrize('value', ['//evil.example', 'javascript:alert(1)', 'pt/../../x', 'constructor', '__proto__',
                                   '%3Cimg%20src=x%20onerror=alert(1)%3E'],
                         ids=['other-domain', 'javascript', 'path', 'constructor', 'proto', 'html'])
def test_home_ignores_a_language_that_is_not_one_of_the_four(browser, site_url, value):
    # ?lang= chooses among the four languages and nothing else: any other value is dropped, and the home page stays
    # where it is, in English. It is the path CodeQL's alerts 7 and 8 followed, from the URL to the language (ADR 20).
    ctx = browser.new_context(timezone_id='UTC', locale='en-US')
    page = ctx.new_page()
    dialogs, errors = [], []
    page.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.goto(site_url + '?lang=' + value)
    page.wait_for_load_state('networkidle')
    origin, path, lang, injected = page.evaluate(
        '[location.origin, location.pathname, document.documentElement.lang, !!document.querySelector("[onerror]")]')
    ctx.close()
    assert origin + '/' == site_url and path == '/' and lang == 'en', \
        '?lang=%s: the home page led to %s%s, in %r; expected %s, in English' % (value, origin, path, lang, site_url)
    assert not injected, '?lang=%s: the page gained an element with onerror: the value became HTML' % value
    assert not dialogs and not errors, '?lang=%s: dialog %s, errors %s' % (value, dialogs, errors[:2])


# ---------- switcher: leads from one page to another ----------

def switcher_tour(browser, site_url):
    errors, steps = [], {}
    ctx, page = open_page(browser, site_url, '', errors, locale='pt-BR')
    start = page.evaluate(STATE)
    for code in ('it', 'es', 'en', 'pt'):
        with page.expect_navigation():
            page.click('.langs a[data-lang="%s"]' % code)
        page.wait_for_load_state('networkidle')
        steps[code] = page.evaluate(STATE)
    ctx.close()
    return start, steps, errors


def test_home_follows_browser_language(once, browser, site_url):
    start, steps, errors = once(switcher_tour, browser, site_url)
    assert start['lang'] == 'pt-BR' and start['path'] == '/pt/', \
        'browser in Portuguese, time zone without a country: the home page led to %s (%r); expected /pt/' % (start['path'], start['lang'])


@pytest.mark.parametrize('code', ['it', 'es', 'en', 'pt'])
def test_switcher_leads_to_language_page(once, browser, site_url, code):
    start, steps, errors = once(switcher_tour, browser, site_url)
    s = steps[code]
    assert s['lang'] == CODES[code] and s['editions'] == [CODES[code]] and s['path'] == '/%s/' % code, \
        'the %s switcher led to %s (language %r)' % (code.upper(), s['path'], s['lang'])


def test_console_has_no_errors_while_switching(once, browser, site_url):
    start, steps, errors = once(switcher_tour, browser, site_url)
    assert not errors, 'console errors while navigating with the switcher: %s' % errors[:3]


# ---------- language by country (the device's time zone), with the browser in another language ----------

COUNTRIES = [
    ('America/Sao_Paulo', 'en-US', '', 'pt', 'Brazil'),
    ('America/Manaus', 'en-US', '', 'pt', 'Brazil (Manaus)'),
    ('Europe/Lisbon', 'en-GB', '', 'pt', 'Portugal'),
    ('Europe/Rome', 'en-US', '', 'it', 'Italy'),
    ('Europe/Madrid', 'en-US', '', 'es', 'Spain'),
    ('America/Argentina/Buenos_Aires', 'en-US', '', 'es', 'Argentina'),
    ('America/Mexico_City', 'en-US', '', 'es', 'Mexico'),
    ('America/New_York', 'en-US', '', 'en', 'USA'),
    ('Europe/Warsaw', 'pl-PL', '', 'en', 'Poland'),
    ('Europe/Warsaw', 'es-ES', '', 'es', 'Poland, Spanish browser'),
    ('America/Sao_Paulo', 'pt-BR', '?lang=it', 'it', 'Brazil with ?lang=it'),
]


@pytest.mark.parametrize('zone, locale, query, code, target', [
    pytest.param(zone, locale, query, code, target, id=plain('%s-%s-/%s' % (label, code, target)))
    for zone, locale, query, code, label in COUNTRIES for target in ('', '404.html')])
def test_language_by_country(browser, site_url, zone, locale, query, code, target):
    errors = []
    ctx, page = open_page(browser, site_url, target + query, errors, locale=locale, timezone_id=zone)
    got, landed = page.evaluate('document.documentElement.lang'), page.evaluate('location.pathname')
    ctx.close()
    assert got == CODES[code], 'time zone %s, browser %s, /%s%s: language %r; expected %r' % (zone, locale, target, query, got, CODES[code])
    if not target:
        assert landed == landing(code), 'time zone %s: the home page led to %s; expected %s' % (zone, landed, landing(code))
    assert not errors, 'time zone %s, /%s%s: console errors: %s' % (zone, target, query, errors[:2])


# ---------- the back-to-top button and the current section in the table of contents ----------

def top_button(browser, site_url, width):
    ctx, page = open_page(browser, site_url, 'pt/', viewport={'width': width, 'height': 800})
    shown = lambda: page.evaluate("getComputedStyle(document.querySelector('.totop')).visibility")  # noqa: E731
    seen = {'at_top': shown()}
    page.evaluate('window.scrollTo({top: document.body.scrollHeight, behavior: "instant"})')
    page.wait_for_timeout(1200)  # tucked away while scrolling down; it returns 0.7 s after stopping
    seen['after_scroll'] = shown()
    # a section far from the introduction: 100 px above it, below, the introduction is off the screen at both widths,
    # and the button may show (it stays hidden while the introduction's end is on the screen)
    page.click('.jump a[href="#competencias"]')
    for _ in range(30):
        if page.evaluate("document.querySelector('.jump a[href=\"#competencias\"]').getAttribute('aria-current')") == 'location':
            break
        page.wait_for_timeout(100)
    seen['marked'] = page.evaluate("[...document.querySelectorAll('.jump a[aria-current]')].map(a => a.hash)")
    page.evaluate('window.scrollBy({top: -300, behavior: "instant"})')
    page.wait_for_timeout(50)
    page.evaluate('window.scrollBy({top: 200, behavior: "instant"})')
    page.wait_for_timeout(400)  # tucking away takes 0.25 s
    seen['scrolling_down'] = shown()
    page.wait_for_timeout(1200)
    seen['stopped'] = shown()
    page.click('.totop')
    for _ in range(50):  # the site's CSP blocks wait_for_function; poll the position until it reaches the top
        if page.evaluate('window.scrollY') == 0:
            break
        page.wait_for_timeout(100)
    page.wait_for_timeout(600)
    seen['back_at_top'] = shown()
    ctx.close()
    return seen


on_both_widths = pytest.mark.parametrize('width', list(WIDTHS), ids=lambda w: '%dpx' % w)


@on_both_widths
def test_back_to_top_button_is_hidden_at_the_top(once, browser, site_url, width):
    assert once(top_button, browser, site_url, width)['at_top'] == 'hidden', 'the back-to-top button shows at the top of the page'


@on_both_widths
def test_back_to_top_button_appears_after_scrolling(once, browser, site_url, width):
    assert once(top_button, browser, site_url, width)['after_scroll'] == 'visible', 'the back-to-top button does not show after scrolling'


@on_both_widths
def test_jump_menu_marks_the_section_being_read(once, browser, site_url, width):
    marked = once(top_button, browser, site_url, width)['marked']
    assert marked == ['#competencias'], 'the table of contents should mark #competencias; it marked %s' % marked


@on_both_widths
def test_back_to_top_button_hides_while_scrolling_down(once, browser, site_url, width):
    assert once(top_button, browser, site_url, width)['scrolling_down'] == 'hidden', 'the button does not tuck away while scrolling down'


@on_both_widths
def test_back_to_top_button_returns_when_scrolling_stops(once, browser, site_url, width):
    assert once(top_button, browser, site_url, width)['stopped'] == 'visible', 'the button does not return when scrolling stops'


@on_both_widths
def test_back_to_top_button_leads_to_top_and_hides(once, browser, site_url, width):
    assert once(top_button, browser, site_url, width)['back_at_top'] == 'hidden', 'the button does not lead to the top or does not hide afterwards'


# ---------- copying the e-mail and the project details ----------

def copy_and_details(browser, site_url):
    ctx, page = open_page(browser, site_url, 'pt/', permissions=['clipboard-read', 'clipboard-write'])
    copy = page.locator('.intro .copy')
    seen = {'copy_visible': copy.is_visible()}
    copy.click()
    page.wait_for_timeout(200)
    seen['clipboard'] = page.evaluate('navigator.clipboard.readText()')
    seen['status'] = page.locator('.intro .copy + [role=status]').inner_text()
    summary = page.locator('#projetos summary').first
    seen['closed'] = summary.inner_text().strip()
    summary.click()
    page.wait_for_timeout(100)
    seen['open'] = summary.inner_text().strip()
    ctx.close()
    return seen


def test_copy_email_button_appears(once, browser, site_url):
    assert once(copy_and_details, browser, site_url)['copy_visible'], 'the copy e-mail button does not show on /pt/'


def test_copy_email_button_copies_the_address(once, browser, site_url):
    got = once(copy_and_details, browser, site_url)['clipboard']
    assert got == 'arthurceicorrea@gmail.com', 'the clipboard held %r' % got


def test_screen_reader_is_told_about_the_copy(once, browser, site_url):
    got = once(copy_and_details, browser, site_url)['status']
    assert got == 'E-mail copiado.', 'the notice for screen readers was %r; expected "E-mail copiado."' % got


def test_closed_details_say_see_details(once, browser, site_url):
    got = once(copy_and_details, browser, site_url)['closed']
    assert got.lower() == 'ver detalhes', 'closed details say %r; expected "Ver detalhes"' % got


def test_open_details_say_hide_details(once, browser, site_url):
    got = once(copy_and_details, browser, site_url)['open']
    assert got.lower() == 'ocultar detalhes', 'open details say %r; expected "Ocultar detalhes"' % got


# ---------- the projects after the third: one control, on the forged site (five pins, two under the control) ----------

PROJECT_STATE = """() => {
  const shown = a => a.checkVisibility() && a.getBoundingClientRect().height > 0;
  const summary = document.querySelector('#projetos .more > summary');
  const s = summary && getComputedStyle(summary), after = summary && getComputedStyle(summary, '::after');
  return {
    visible: [...document.querySelectorAll('#projetos .body > .entry')].map(shown),
    hidden: [...document.querySelectorAll('#projetos .more > .entry')].map(shown),
    details: [...document.querySelectorAll('#projetos .entry details > .facts')].map(shown),
    open: !!document.querySelector('#projetos .more[open]'),
    summary: summary ? {shown: shown(summary), text: summary.innerText.trim(), family: s.fontFamily, transform: s.textTransform,
                        caps: s.fontVariantCaps, arrow: after.content} : null,
    inner: [...document.querySelectorAll('#projetos .more .entry summary')].map(e => e.innerText.trim()),
    profile: !!document.querySelector('#projetos .profile a') && shown(document.querySelector('#projetos .profile a')),
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""
on_project_widths = pytest.mark.parametrize('width', list(WIDTHS), ids=lambda w: '%dpx' % w)


def projects_control(browser, forged_url, width):
    """Without JavaScript: the page as it arrives, then with the control clicked open; and the page printed."""
    ctx, page = open_page(browser, forged_url, 'pt/', java_script_enabled=False, viewport={'width': width, 'height': WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    seen = {'closed': page.evaluate(PROJECT_STATE)}
    page.click('#projetos .more > summary')
    page.wait_for_timeout(100)
    seen['clicked'] = page.evaluate(PROJECT_STATE)
    ctx.close()
    # loaded as print, as a page is printed: switched to print after it loads, the project details would still be
    # opening, since their height moves for 0.3 s when the visitor has not asked for less motion
    ctx = browser.new_context(java_script_enabled=False, viewport={'width': width, 'height': WIDTHS[width]}, timezone_id='UTC', locale='en-US')
    page = ctx.new_page()
    page.emulate_media(media='print')
    page.goto(forged_url + 'pt/')
    page.wait_for_load_state('networkidle')
    seen['printed'] = page.evaluate(PROJECT_STATE)
    ctx.close()
    return seen


def projects_keyboard(browser, forged_url, width, key):
    """Focus on the third project's details, Tab to the control, and the key pressed there."""
    ctx, page = open_page(browser, forged_url, 'pt/', viewport={'width': width, 'height': WIDTHS[width]})
    page.focus('#projetos .body > article:nth-of-type(3) summary')
    page.keyboard.press('Tab')
    # the page scrolls smoothly: brought to the middle at once, so its place is read where it ends
    page.evaluate("document.activeElement.scrollIntoView({block: 'center', behavior: 'instant'})")
    page.wait_for_timeout(100)
    seen = {'focused': page.evaluate(FOCUSED), 'on_control': page.evaluate("document.activeElement.matches('#projetos .more > summary')")}
    page.keyboard.press(key)
    page.wait_for_timeout(100)
    seen['after'] = page.evaluate(PROJECT_STATE)
    ctx.close()
    return seen


@on_project_widths
def test_first_three_projects_show_and_the_others_wait_under_the_control(once, browser, forged_url, width):
    s = once(projects_control, browser, forged_url, width)['closed']
    assert s['visible'] == [True] * 3 and s['hidden'] == [False] * 2 and s['summary']['shown'] and not s['open'], \
        'without JavaScript, at %dpx: visible %s, under the control %s, control %s' % (width, s['visible'], s['hidden'], s['summary'])


@on_project_widths
def test_control_opens_without_javascript_and_shows_the_others(once, browser, forged_url, width):
    s = once(projects_control, browser, forged_url, width)['clicked']
    assert s['open'] and s['visible'] == [True] * 3 and s['hidden'] == [True] * 2 and s['summary']['text'] == 'Mostrar menos projetos', \
        'without JavaScript, at %dpx, after a click on the control: open %s, under the control %s, it says %r' % (
            width, s['open'], s['hidden'], s['summary']['text'])


@on_project_widths
def test_control_says_how_many_it_hides_with_an_arrow_after_the_text(once, browser, forged_url, width):
    seen = once(projects_control, browser, forged_url, width)
    closed, opened = seen['closed']['summary'], seen['clicked']['summary']
    assert closed['text'] == 'Mostrar mais 2 projetos' and '\u2193' in closed['arrow'] and '\u2191' in opened['arrow'], \
        'at %dpx, the control says %r, with %r after it, and %r once open' % (width, closed['text'], closed['arrow'], opened['arrow'])


@on_project_widths
def test_control_is_set_as_what_the_visitor_uses(once, browser, forged_url, width):
    """ADR 9: EB Garamond, in sentence case, as the details of a project; Cinzel only where the page is an inscription."""
    s = once(projects_control, browser, forged_url, width)['closed']['summary']
    assert 'EB Garamond' in s['family'].split(',')[0] and s['transform'] == 'none' and s['caps'] == 'normal', \
        'at %dpx, the control is set in %s, text-transform %s, font-variant-caps %s' % (width, s['family'], s['transform'], s['caps'])


@on_project_widths
def test_opening_the_control_leaves_the_details_of_its_projects_closed(once, browser, forged_url, width):
    s = once(projects_control, browser, forged_url, width)['clicked']
    assert s['inner'] == ['Ver detalhes'] * 2 and s['details'] == [False] * 5, \
        'at %dpx, with the control open, its projects say %s, and the details shown are %s' % (width, s['inner'], s['details'])


@on_project_widths
def test_control_open_causes_no_horizontal_scroll(once, browser, forged_url, width):
    s = once(projects_control, browser, forged_url, width)['clicked']
    assert s['overflow'] <= 0 and s['profile'], 'at %dpx, with the control open: %dpx of horizontal scroll, profile link visible: %s' % (
        width, s['overflow'], s['profile'])


@on_project_widths
def test_every_project_and_its_details_print_without_javascript(once, browser, forged_url, width):
    s = once(projects_control, browser, forged_url, width)['printed']
    assert s['visible'] == [True] * 3 and s['hidden'] == [True] * 2 and s['details'] == [True] * 5 and not s['summary']['shown'], \
        'printed without JavaScript, at %dpx: visible %s, under the control %s, details %s, control shown %s' % (
            width, s['visible'], s['hidden'], s['details'], s['summary']['shown'])


@on_project_widths
@pytest.mark.parametrize('key', ['Enter', 'Space'])
def test_tab_reaches_the_control_with_a_visible_outline_and_the_key_opens_it(once, browser, forged_url, width, key):
    s = once(projects_keyboard, browser, forged_url, width, key)
    f = s['focused']
    assert s['on_control'] and f['visible'] and f['outline'] != 'none' and f['width'] >= 2, \
        'at %dpx, Tab after the third project focused %s (outline %s %spx), not the control with a visible outline' % (
            width, f['text'] or f['tag'], f['outline'], f['width'])
    assert s['after']['open'] and s['after']['hidden'] == [True] * 2, \
        'at %dpx, %s on the control: open %s, under it %s' % (width, key, s['after']['open'], s['after']['hidden'])


# ---------- the skills: where a group was used (roadmap, stage D, item 6) ----------

# Each line that says where a group of skills was used, and each of its links: its font, its capitals, and whether it starts below
# the last line of the items, and not on it.
SKILL_LINES = """() => [...document.querySelectorAll('#competencias .facts .used')].map(line => {
  const set = el => { const s = getComputedStyle(el); return {family: s.fontFamily, transform: s.textTransform, caps: s.fontVariantCaps}; };
  const items = document.createRange();
  items.selectNodeContents(line.parentElement.firstChild);  // the text of the items, before the line
  return {text: line.textContent, line: set(line), links: [...line.querySelectorAll('a')].map(set),
          below: line.getBoundingClientRect().top >= items.getBoundingClientRect().bottom - 1};
})"""


@on_project_widths
def test_where_a_group_of_skills_was_used_is_set_as_what_the_visitor_uses(browser, forged_url, width):
    """ADR 9: EB Garamond, in sentence case, on a line of its own under the items; on the forged site, whose groups link to forged projects."""
    ctx, page = open_page(browser, forged_url, 'pt/', viewport={'width': width, 'height': WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    lines = page.evaluate(SKILL_LINES)
    ctx.close()
    wrong = [(s['text'][:40], s) for s in lines
             if not s['below'] or not s['links'] or any('EB Garamond' not in style['family'].split(',')[0] or style['transform'] != 'none' or style['caps'] != 'normal'
                                                        for style in [s['line'], *s['links']])]
    assert lines and not wrong, 'at %dpx, lines of the skills not set as what the visitor uses, or not under the items: %s' % (width, wrong)


# ---------- Gratiarum actio page ----------

THANKSGIVING_TITLE = 'Gratiarum actio — Arthur Cei Corrêa'
THANKS = [pytest.param(code, width, id='/%s/%s-%dpx' % (code, GRATIARUM.rstrip('/'), width)) for code in CODES for width in WIDTHS]
on_thanksgiving_pages = pytest.mark.parametrize('code, width', THANKS)


def thanksgiving(browser, site_url, code, width):
    return visit(browser, site_url, code + '/' + GRATIARUM, width)


@on_thanksgiving_pages
def test_thanksgiving_shows_its_edition_only(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert s['lang'] == CODES[code] and s['editions'] == [CODES[code]] and s['visible'] == [CODES[code]], \
        '/%s/%s: language %r, editions %s, visible %s' % (code, GRATIARUM, s['lang'], s['editions'], s['visible'])


@on_thanksgiving_pages
def test_thanksgiving_title_is_the_latin_title(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert s['title'] == THANKSGIVING_TITLE, '/%s/%s: title %r; expected %r' % (code, GRATIARUM, s['title'], THANKSGIVING_TITLE)


@on_thanksgiving_pages
def test_thanksgiving_switcher_is_visible_and_marks_active_language(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert s['current'] == [code] and s['navVisible'], '/%s/%s: switcher visible=%s, marked %s' % (code, GRATIARUM, s['navVisible'], s['current'])


@on_thanksgiving_pages
def test_thanksgiving_fonts_are_loaded(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert s['fonts'] and all(f == 'loaded' for f in s['fonts']), '/%s/%s: fonts not loaded: %s' % (code, GRATIARUM, s['fonts'])


@on_thanksgiving_pages
def test_thanksgiving_has_no_horizontal_scroll(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert s['overflow'] <= 0, '/%s/%s at %d px: the page scrolls %d px horizontally' % (code, GRATIARUM, width, s['overflow'])


@on_thanksgiving_pages
def test_thanksgiving_console_has_no_errors_or_csp_blocks(once, browser, site_url, code, width):
    s, errors = once(thanksgiving, browser, site_url, code, width)
    assert not errors, '/%s/%s: console errors or failed resources: %s' % (code, GRATIARUM, errors[:3])


def thanksgiving_fixed_language(browser, site_url, code):
    ctx, page = open_page(browser, site_url, code + '/' + GRATIARUM, timezone_id='Europe/Rome' if code != 'it' else 'America/Sao_Paulo')
    state = page.evaluate(STATE)
    ctx.close()
    return state


@pytest.mark.parametrize('code', list(CODES))
def test_thanksgiving_language_is_fixed_with_time_zone_of_another_country(once, browser, site_url, code):
    s = once(thanksgiving_fixed_language, browser, site_url, code)
    assert s['lang'] == CODES[code] and s['path'] == '/%s/%s' % (code, GRATIARUM), \
        '/%s/%s with another country\'s time zone showed %r at %s' % (code, GRATIARUM, s['lang'], s['path'])


@pytest.mark.parametrize('code', list(CODES))
def test_thanksgiving_works_without_javascript(once, browser, site_url, code):
    s = once(without_javascript, browser, site_url, code + '/' + GRATIARUM)
    tag = CODES[code]
    assert s['lang'] == tag and s['visible'] == [tag] and s['current'] == [code] and s['navVisible'], \
        '/%s/%s without JavaScript: language %r, visible edition %s, switcher %s' % (code, GRATIARUM, s['lang'], s['visible'], s['current'])


# ---------- colophon: leads to the Gratiarum actio page; from there, the switcher and the link back ----------

def colophon_tour(browser, site_url):
    """From the home page (in English) through the colophon; from there to Italian through the switcher
    and back to the Italian home page through the link back. Then, from /pt/ through the colophon."""
    errors, steps = [], {}
    ctx, page = open_page(browser, site_url, '', errors)
    steps['home'] = page.evaluate(STATE)['path']
    for name, selector in (('colophon', '.foot .colophon a'), ('switcher', '.langs a[data-lang="it"]'), ('back', '.top .home')):
        with page.expect_navigation():
            page.click(selector)
        page.wait_for_load_state('networkidle')
        steps[name] = page.evaluate(STATE)
    page.goto(site_url + 'pt/')
    page.wait_for_load_state('networkidle')
    with page.expect_navigation():
        page.click('.foot .colophon a')
    page.wait_for_load_state('networkidle')
    steps['from_pt'] = page.evaluate(STATE)
    ctx.close()
    return steps, errors


def test_colophon_on_home_leads_to_english_thanksgiving(once, browser, site_url):
    steps, errors = once(colophon_tour, browser, site_url)
    s = steps['colophon']
    assert steps['home'] == '/' and s['path'] == '/en/' + GRATIARUM and s['lang'] == 'en', \
        'the home page\'s colophon (%s) led to %s (%r); expected /en/%s' % (steps['home'], s['path'], s['lang'], GRATIARUM)


def test_colophon_on_language_page_leads_to_its_thanksgiving(once, browser, site_url):
    steps, errors = once(colophon_tour, browser, site_url)
    s = steps['from_pt']
    assert s['path'] == '/pt/' + GRATIARUM and s['lang'] == 'pt-BR', 'the colophon of /pt/ led to %s (%r)' % (s['path'], s['lang'])


def test_thanksgiving_switcher_leads_to_the_same_page_in_another_language(once, browser, site_url):
    steps, errors = once(colophon_tour, browser, site_url)
    s = steps['switcher']
    assert s['path'] == '/it/' + GRATIARUM and s['lang'] == 'it', 'the IT switcher led to %s (%r)' % (s['path'], s['lang'])


def test_thanksgiving_back_link_leads_to_home_page_of_its_language(once, browser, site_url):
    steps, errors = once(colophon_tour, browser, site_url)
    s = steps['back']
    assert s['path'] == '/it/' and s['lang'] == 'it', 'the link back led to %s (%r); expected /it/' % (s['path'], s['lang'])


def test_console_has_no_errors_along_the_colophon(once, browser, site_url):
    steps, errors = once(colophon_tour, browser, site_url)
    assert not errors, 'console errors along the way through the colophon: %s' % errors[:3]


# ---------- privacy page ----------

PRIVATE = [pytest.param(code, width, id='/%s/%s-%dpx' % (code, PRIVACY[code].rstrip('/'), width)) for code in CODES for width in WIDTHS]
on_privacy_pages = pytest.mark.parametrize('code, width', PRIVATE)


def privacy(browser, site_url, code, width):
    return visit(browser, site_url, code + '/' + PRIVACY[code], width)


@on_privacy_pages
def test_privacy_shows_its_edition_only(once, browser, site_url, code, width):
    s, errors = once(privacy, browser, site_url, code, width)
    assert s['lang'] == CODES[code] and s['editions'] == [CODES[code]] and s['visible'] == [CODES[code]], \
        '/%s/%s: language %r, editions %s, visible %s' % (code, PRIVACY[code], s['lang'], s['editions'], s['visible'])


@on_privacy_pages
def test_privacy_switcher_is_visible_and_marks_active_language(once, browser, site_url, code, width):
    s, errors = once(privacy, browser, site_url, code, width)
    assert s['current'] == [code] and s['navVisible'], '/%s/%s: switcher visible=%s, marked %s' % (code, PRIVACY[code], s['navVisible'], s['current'])


@on_privacy_pages
def test_privacy_fonts_are_loaded(once, browser, site_url, code, width):
    s, errors = once(privacy, browser, site_url, code, width)
    assert s['fonts'] and all(f == 'loaded' for f in s['fonts']), '/%s/%s: fonts not loaded: %s' % (code, PRIVACY[code], s['fonts'])


@on_privacy_pages
def test_privacy_has_no_horizontal_scroll(once, browser, site_url, code, width):
    s, errors = once(privacy, browser, site_url, code, width)
    assert s['overflow'] <= 0, '/%s/%s at %d px: the page scrolls %d px horizontally' % (code, PRIVACY[code], width, s['overflow'])


@on_privacy_pages
def test_privacy_console_has_no_errors_or_csp_blocks(once, browser, site_url, code, width):
    s, errors = once(privacy, browser, site_url, code, width)
    assert not errors, '/%s/%s: console errors or failed resources: %s' % (code, PRIVACY[code], errors[:3])


def privacy_fixed_language(browser, site_url, code):
    ctx, page = open_page(browser, site_url, code + '/' + PRIVACY[code], timezone_id='Europe/Rome' if code != 'it' else 'America/Sao_Paulo')
    state = page.evaluate(STATE)
    ctx.close()
    return state


@pytest.mark.parametrize('code', list(CODES))
def test_privacy_language_is_fixed_with_time_zone_of_another_country(once, browser, site_url, code):
    s = once(privacy_fixed_language, browser, site_url, code)
    assert s['lang'] == CODES[code] and s['path'] == '/%s/%s' % (code, PRIVACY[code]), \
        '/%s/%s with another country\'s time zone showed %r at %s' % (code, PRIVACY[code], s['lang'], s['path'])


@pytest.mark.parametrize('code', list(CODES))
def test_privacy_works_without_javascript(once, browser, site_url, code):
    s = once(without_javascript, browser, site_url, code + '/' + PRIVACY[code])
    tag = CODES[code]
    assert s['lang'] == tag and s['visible'] == [tag] and s['current'] == [code] and s['navVisible'], \
        '/%s/%s without JavaScript: language %r, visible edition %s, switcher %s' % (code, PRIVACY[code], s['lang'], s['visible'], s['current'])


def privacy_tour(browser, site_url):
    """From the home page (in English) through the footer's privacy sentence; from there to Spanish
    through the switcher and back to the Spanish home page through the link back. Then, from /pt/
    through the same sentence."""
    errors, steps = [], {}
    ctx, page = open_page(browser, site_url, '', errors)
    for name, selector in (('footer', '.foot p:nth-child(2) a'), ('switcher', '.langs a[data-lang="es"]'), ('back', '.top .home')):
        with page.expect_navigation():
            page.click(selector)
        page.wait_for_load_state('networkidle')
        steps[name] = page.evaluate(STATE)
    page.goto(site_url + 'pt/')
    page.wait_for_load_state('networkidle')
    with page.expect_navigation():
        page.click('.foot p:nth-child(2) a')
    page.wait_for_load_state('networkidle')
    steps['from_pt'] = page.evaluate(STATE)
    ctx.close()
    return steps, errors


def test_footer_on_home_leads_to_english_privacy(once, browser, site_url):
    steps, errors = once(privacy_tour, browser, site_url)
    s = steps['footer']
    assert s['path'] == '/en/' + PRIVACY['en'] and s['lang'] == 'en', 'the home page\'s privacy sentence led to %s (%r)' % (s['path'], s['lang'])


def test_footer_on_language_page_leads_to_its_privacy(once, browser, site_url):
    steps, errors = once(privacy_tour, browser, site_url)
    s = steps['from_pt']
    assert s['path'] == '/pt/' + PRIVACY['pt'] and s['lang'] == 'pt-BR', 'the privacy sentence of /pt/ led to %s (%r)' % (s['path'], s['lang'])


def test_privacy_switcher_leads_to_the_translated_address(once, browser, site_url):
    steps, errors = once(privacy_tour, browser, site_url)
    s = steps['switcher']
    assert s['path'] == '/es/' + PRIVACY['es'] and s['lang'] == 'es', 'the ES switcher led to %s (%r)' % (s['path'], s['lang'])


def test_privacy_back_link_leads_to_home_page_of_its_language(once, browser, site_url):
    steps, errors = once(privacy_tour, browser, site_url)
    s = steps['back']
    assert s['path'] == '/es/' and s['lang'] == 'es', 'the link back led to %s (%r); expected /es/' % (s['path'], s['lang'])


def test_console_has_no_errors_along_the_privacy_link(once, browser, site_url):
    steps, errors = once(privacy_tour, browser, site_url)
    assert not errors, 'console errors along the way through the privacy sentence: %s' % errors[:3]


# ---------- articles: the lists and each article's page ----------

ARTICLE_VIEWS = ([pytest.param(code, '%s/%s' % (code, ARTICLE_LISTS[code]), width, id='/%s/%s-%dpx' % (code, ARTICLE_LISTS[code].rstrip('/'), width))
                  for code in CODES for width in WIDTHS]
                 + [pytest.param('en', address.lstrip('/'), width, id='%s-%dpx' % (address.rstrip('/'), width))
                    for address in published() for width in WIDTHS])
on_article_views = pytest.mark.parametrize('code, path, width', ARTICLE_VIEWS)


@on_article_views
def test_article_view_shows_its_edition_only(once, browser, site_url, code, path, width):
    s, errors = once(visit, browser, site_url, path, width)
    assert s['lang'] == CODES[code] and s['editions'] == [CODES[code]] and s['visible'] == [CODES[code]], \
        '/%s: language %r, editions %s, visible %s' % (path, s['lang'], s['editions'], s['visible'])


def is_article(path):
    return path.startswith('en/articles/') and path != 'en/' + ARTICLE_LISTS['en']


@on_article_views
def test_article_view_has_the_trail_and_the_right_switcher(once, browser, site_url, code, path, width):
    """On the lists, the switcher, with the language marked; on the article, no switcher. On both, the trail."""
    s, errors = once(visit, browser, site_url, path, width)
    switcher = ([], False) if is_article(path) else ([code], True)
    assert (s['current'], s['navVisible']) == switcher and s['trail'], \
        '/%s: switcher visible=%s, marked %s, trail visible=%s' % (path, s['navVisible'], s['current'], s['trail'])


@on_article_views
def test_article_view_bold_is_the_semibold_font(once, browser, site_url, code, path, width):
    """Where there is bold, it is EB Garamond semibold (600), downloaded and loaded; where there is none,
    the font is declared but not downloaded."""
    s, errors = once(visit, browser, site_url, path, width)
    expected = ['loaded'] if s['strong'] else ['unloaded']  # always declared; downloaded only where there is bold
    assert all(w == '600' for w in s['strong']) and s['semibold'] == expected, \
        '/%s: bold with weight %s; semibold font %s, expected %s' % (path, s['strong'], s['semibold'], expected)


@on_article_views
def test_article_view_fonts_are_loaded(once, browser, site_url, code, path, width):
    s, errors = once(visit, browser, site_url, path, width)
    assert s['fonts'] and all(f == 'loaded' for f in s['fonts']), '/%s: fonts not loaded: %s' % (path, s['fonts'])


@on_article_views
def test_article_view_has_no_horizontal_scroll(once, browser, site_url, code, path, width):
    s, errors = once(visit, browser, site_url, path, width)
    assert s['overflow'] <= 0, '/%s at %d px: the page scrolls %d px horizontally' % (path, width, s['overflow'])


@on_article_views
def test_article_view_console_has_no_errors_or_csp_blocks(once, browser, site_url, code, path, width):
    s, errors = once(visit, browser, site_url, path, width)
    assert not errors, '/%s: console errors or failed resources: %s' % (path, errors[:3])


def article_in_brazil(browser, site_url, address):
    ctx, page = open_page(browser, site_url, address.lstrip('/'), timezone_id='America/Sao_Paulo', locale='pt-BR')
    state = page.evaluate(STATE)
    ctx.close()
    return state


@pytest.mark.parametrize('address', published())
def test_article_stays_in_english_with_the_time_zone_of_brazil(once, browser, site_url, address):
    s = once(article_in_brazil, browser, site_url, address)
    assert s['lang'] == 'en' and s['path'] == address and s['visible'] == ['en'], \
        '%s with Brazil\'s time zone and browser showed %r at %s' % (address, s['lang'], s['path'])


@pytest.mark.parametrize('address', published())
def test_article_works_without_javascript(once, browser, site_url, address):
    s = once(without_javascript, browser, site_url, address.lstrip('/'))
    assert s['lang'] == 'en' and s['visible'] == ['en'] and s['trail'] and not s['navVisible'], \
        '%s without JavaScript: language %r, visible edition %s, trail %s, switcher %s' % (address, s['lang'], s['visible'], s['trail'], s['navVisible'])


def article_layout(browser, site_url, address, width):
    """At the width where the subheadings move into the margin (62rem, 992 px), the tightest one: nothing leaves the screen."""
    ctx, page = open_page(browser, site_url, address.lstrip('/'), viewport={'width': width, 'height': 900})
    page.evaluate('document.fonts.ready')
    state = page.evaluate("""() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      headings: [...document.querySelectorAll('.prose h2')].map(h => { const r = h.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; }),
      float: [...document.querySelectorAll('.prose h2')].map(h => getComputedStyle(h).float)
    })""")
    ctx.close()
    return state


@pytest.mark.parametrize('address, width', [pytest.param(a, w, id='%s-%dpx' % (a.rstrip('/'), w))
                                             for a in published() for w in (992, 1440)])
def test_article_headings_hang_in_the_margin_without_scroll(once, browser, site_url, address, width):
    s = once(article_layout, browser, site_url, address, width)
    assert s['overflow'] <= 0 and all(left >= 0 for left, right in s['headings']) and set(s['float']) <= {'left'}, \
        '%s at %d px: scroll %d px, subheadings at %s (float %s)' % (address, width, s['overflow'], s['headings'], s['float'])


def article_tour(browser, site_url):
    """With Brazil's time zone and browser: from the Portuguese home page to the newest article; from
    there, through the link at the end, to the Spanish list; from the list, through the title, to the
    article; through the trail, to the English list; and, through the list's trail, to the English home
    page. Then, on the article again, through the trail, to Home: the root, from where the language
    script leads to the visitor's home page (/pt/)."""
    errors, steps = [], {}
    ctx, page = open_page(browser, site_url, 'pt/', errors, timezone_id='America/Sao_Paulo', locale='pt-BR')
    for name, selector in (('home', 'main .t[lang="pt-BR"] a[href^="/en/articles/"]'), ('others', '.others a[lang="es"]'),
                           ('list', 'main .entry h2 a'), ('articles', '.trail a[href="/en/articles/"]'),
                           ('list_home', '.trail li:first-child a')):
        with page.expect_navigation():
            page.click(selector)
        page.wait_for_load_state('networkidle')
        steps[name] = page.evaluate(STATE)
    page.goto(site_url + published_newest().lstrip('/'))
    page.wait_for_load_state('networkidle')
    with page.expect_navigation(url=lambda url: urlparse(url).path != '/', timeout=5000):
        page.click('.trail a[href="/"]')
    page.wait_for_load_state('networkidle')
    steps['trail_home'] = page.evaluate(STATE)
    ctx.close()
    return steps, errors


def test_home_leads_to_the_newest_article(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    s = steps['home']
    assert s['path'] == published_newest() and s['lang'] == 'en', 'the link in the article section of /pt/ led to %s (%r)' % (s['path'], s['lang'])


def test_article_end_link_leads_to_the_list(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    s = steps['others']
    assert s['path'] == '/es/' + ARTICLE_LISTS['es'] and s['lang'] == 'es', 'the link at the end of the article led to %s (%r)' % (s['path'], s['lang'])


def test_list_leads_to_the_article(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    s = steps['list']
    assert s['path'] == published_newest() and s['lang'] == 'en', 'the title in the list led to %s (%r)' % (s['path'], s['lang'])


def test_article_trail_leads_to_the_english_list(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    s = steps['articles']
    assert s['path'] == '/en/' + ARTICLE_LISTS['en'] and s['lang'] == 'en', 'Articles, in the trail, led to %s (%r)' % (s['path'], s['lang'])


def test_list_trail_leads_to_the_home_page_of_its_language(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    s = steps['list_home']
    assert s['path'] == '/en/' and s['lang'] == 'en', 'the first step of the trail of /en/%s led to %s (%r)' % (ARTICLE_LISTS['en'], s['path'], s['lang'])


def test_article_trail_home_leads_to_the_visitors_home_page(once, browser, site_url):
    """Home leads to the root, and not to /en/: the visitor lands on the home page in their language."""
    steps, errors = once(article_tour, browser, site_url)
    s = steps['trail_home']
    assert s['path'] == '/pt/' and s['lang'] == 'pt-BR', 'Home, in the article\'s trail, with Brazil\'s time zone, led to %s (%r)' % (s['path'], s['lang'])


def test_console_has_no_errors_along_the_articles(once, browser, site_url):
    steps, errors = once(article_tour, browser, site_url)
    assert not errors, 'console errors along the way through the articles: %s' % errors[:3]


# ---------- the home page that leads away before it has all arrived ----------

# A download that the home page starts and cancels, without leading away.
CANCEL = b"""var c = new AbortController();
fetch("/slow", { signal: c.signal }).catch(function () {});
setTimeout(function () { c.abort(); }, 200);"""


class SlowHome(Quiet):
    """Serves the site, and the home page in two parts: the head, with the script that chooses the language, and,
    seconds later, the rest. With ?cancel, it comes whole, with the script CANCEL."""

    def do_GET(self):
        address = urlparse(self.path)
        if address.path == '/cancel.js':
            self.answer(CANCEL, b'', 'text/javascript')
        elif address.path == '/slow':
            self.answer(b'-', b'-', 'text/plain')
        elif address.path == '/':
            with open(os.path.join(self.directory, 'index.html'), 'rb') as f:
                head, rest = f.read().split(b'</head>', 1)
            if 'cancel' in address.query:
                head, rest = head + b'<script src="/cancel.js"></script></head>' + rest, b''
            else:
                head += b'</head>'
            self.answer(head, rest, 'text/html; charset=utf-8')
        else:
            super().do_GET()

    def answer(self, first, rest, kind):
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(first + rest)))
        self.end_headers()
        self.wfile.write(first)
        if rest:
            self.wfile.flush()
            time.sleep(5)
            with contextlib.suppress(OSError):  # the browser no longer wants the rest
                self.wfile.write(rest)


@pytest.fixture(scope='module')
def slow_url():
    helpers.require_site()
    with serving(helpers.ROOT, SlowHome) as address:
        yield address


def test_home_page_that_leads_away_before_it_has_all_arrived_is_no_error(browser, slow_url):
    """Through the trail of an article, and opened directly: the rest of the home page is cancelled, as it should
    be, and the visitor is in the page in their language."""
    steps, errors = article_tour(browser, slow_url)
    assert steps['trail_home']['path'] == '/pt/' and not errors, 'through the trail: at %s, with %s' % (steps['trail_home']['path'], errors)
    ctx, page = open_page(browser, slow_url, '', errors, locale='pt-BR')
    path = urlparse(page.url).path
    ctx.close()
    assert path == '/pt/' and not errors, 'opened directly: at %s, with %s' % (path, errors)


def test_download_the_home_page_cancels_without_leading_away_is_an_error(browser, slow_url):
    errors = []
    ctx, page = open_page(browser, slow_url, '?lang=en&cancel', errors)
    path = urlparse(page.url).path
    ctx.close()
    assert path == '/' and errors == ['failed: %sslow' % slow_url], 'at %s, with %s' % (path, errors)


# The old anchor of the articles section (singular, until stage 13): the link leads to the top, without error.
OLD_ANCHOR = {'pt': 'artigo', 'en': 'article', 'es': 'articulo', 'it': 'articolo'}


def old_anchor(browser, site_url, code):
    errors = []
    ctx, page = open_page(browser, site_url, '%s/#%s' % (code, OLD_ANCHOR[code]), errors)
    page.evaluate('document.fonts.ready')
    state = {'path': page.evaluate('location.pathname'), 'y': page.evaluate('window.scrollY')}
    ctx.close()
    return state, errors


@pytest.mark.parametrize('code', list(CODES))
def test_old_article_anchor_leads_to_the_top(once, browser, site_url, code):
    s, errors = once(old_anchor, browser, site_url, code)
    assert s['path'] == '/%s/' % code and s['y'] == 0 and not errors, \
        '/%s/#%s: expected the top of the page, without errors; scroll %s, errors %s' % (code, OLD_ANCHOR[code], s['y'], errors[:3])


def published_newest():
    """The address of the newest article, by the date in its header."""
    from helpers import article_headers
    headers = article_headers()
    slug = max(headers, key=lambda s: (headers[s]['date'], s))
    return '/en/articles/%s/' % slug


# ---------- nothing stored in the browser: no cookie and an empty localStorage ----------

def storage_after_visiting_every_page(browser, site_url):
    """Visits, in the same browser, every page, with JavaScript and Brazil's time zone (the home page
    leads to /pt/), and returns the cookies the browser kept and the largest size localStorage
    reached."""
    ctx = browser.new_context(timezone_id='America/Sao_Paulo', locale='pt-BR')
    page = ctx.new_page()
    paths = ['', '404.html'] + ['%s/' % code for code in CODES] + ['%s/%s' % (code, GRATIARUM) for code in CODES] \
        + ['%s/%s' % (code, PRIVACY[code]) for code in CODES] + ['%s/%s' % (code, ARTICLE_LISTS[code]) for code in CODES] \
        + [address.lstrip('/') for address in published()]
    stored = 0
    for path in paths:
        page.goto(site_url + path)
        page.wait_for_load_state('networkidle')
        stored = max(stored, page.evaluate('localStorage.length'))
    cookies = ctx.cookies()
    ctx.close()
    return cookies, stored


def test_no_cookie_is_set(once, browser, site_url):
    cookies, stored = once(storage_after_visiting_every_page, browser, site_url)
    assert not cookies, 'the site set cookies in the browser, but the privacy page says it uses no cookies: %s' % [c['name'] for c in cookies]


def test_local_storage_stays_empty(once, browser, site_url):
    cookies, stored = once(storage_after_visiting_every_page, browser, site_url)
    assert stored == 0, 'the site kept %d items in localStorage, but the privacy page says it stores nothing' % stored


# ---------- error page: the browser's language, fonts by absolute path, no console errors ----------

ERROR_STATE = """() => ({
  lang: document.documentElement.lang,
  visible: [...document.querySelectorAll('main > .t')].filter(e => getComputedStyle(e).display !== 'none').map(e => e.lang),
  home: [...document.querySelectorAll('a.btn')].filter(e => e.offsetParent !== null).map(a => a.getAttribute('href')),
  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  fonts: [...document.fonts].filter(f => f.status !== 'unloaded').map(f => f.status),
  trail: !!document.querySelector('.trail') && getComputedStyle(document.querySelector('.trail')).display !== 'none',
  strong: [...document.querySelectorAll('main strong')].map(e => getComputedStyle(e).fontWeight),
  semibold: [...document.fonts].filter(f => f.family.includes('Garamond') && f.weight === '600').map(f => f.status)
})"""


def error_page(browser, site_url, locale):
    errors = []
    ctx, page = open_page(browser, site_url, '404.html', errors, locale=locale, viewport={'width': 360, 'height': 740})
    page.evaluate('document.fonts.ready')
    state = page.evaluate(ERROR_STATE)
    ctx.close()
    return state, errors


on_error_page = pytest.mark.parametrize('locale, tag', [('pt-BR', 'pt-BR'), ('en-US', 'en'), ('es-MX', 'es'), ('it-IT', 'it'), ('de-DE', 'en')],
                                        ids=lambda v: v if '-' in v else None)


@on_error_page
def test_error_page_shows_browser_language(once, browser, site_url, locale, tag):
    s, errors = once(error_page, browser, site_url, locale)
    assert s['lang'] == tag and s['visible'] == [tag], '404 with browser %s: language %r, visible edition %s; expected %s' % (locale, s['lang'], s['visible'], tag)


@on_error_page
def test_error_page_button_leads_home(once, browser, site_url, locale, tag):
    s, errors = once(error_page, browser, site_url, locale)
    assert s['home'] == ['/'], '404 with browser %s: the button leads to %s; expected /' % (locale, s['home'])


@on_error_page
def test_error_page_fonts_are_loaded(once, browser, site_url, locale, tag):
    s, errors = once(error_page, browser, site_url, locale)
    assert s['fonts'] and all(f == 'loaded' for f in s['fonts']), '404 with browser %s: fonts not loaded: %s' % (locale, s['fonts'])


@on_error_page
def test_error_page_has_no_scroll_or_console_errors(once, browser, site_url, locale, tag):
    s, errors = once(error_page, browser, site_url, locale)
    assert s['overflow'] <= 0 and not errors, '404 with browser %s: horizontal scroll %d px, errors: %s' % (locale, s['overflow'], errors[:3])


# ---------- the keyboard: the "Skip to content" link and visible focus ----------

FOCUSED = """() => {
  const e = document.activeElement, r = e.getBoundingClientRect(), s = getComputedStyle(e);
  return {tag: e.tagName.toLowerCase(), id: e.id, cls: e.className, href: e.getAttribute('href'),
          text: (e.innerText || '').trim().slice(0, 40),
          visible: r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight && s.visibility === 'visible',
          outline: s.outlineStyle, width: parseFloat(s.outlineWidth)};
}"""
KEYBOARD_PAGES = [code + '/' for code in CODES] + ['en/' + PRIVACY['en'], 'it/' + ARTICLE_LISTS['it'], published()[0].lstrip('/')]
on_keyboard_pages = pytest.mark.parametrize('path', KEYBOARD_PAGES)
TABS = 80  # at most this many elements are visited after the skip link; the portfolio has fewer than that


def keyboard(browser, site_url, path):
    """Tab from the top of the page: the first element focused, where Enter on it leads, and the
    outline of each element focused after it, until focus leaves the page or comes back to the start."""
    ctx, page = open_page(browser, site_url, path, viewport={'width': 1440, 'height': 900})
    page.keyboard.press('Tab')
    seen = {'first': page.evaluate(FOCUSED)}
    page.keyboard.press('Enter')
    page.wait_for_timeout(200)
    seen['after_enter'] = page.evaluate(FOCUSED)
    seen['focused'] = []
    for _ in range(TABS):
        page.keyboard.press('Tab')
        now = page.evaluate(FOCUSED)
        if now['tag'] == 'body' or now['cls'] == 'skip':
            break
        seen['focused'].append(now)
    ctx.close()
    return seen


@on_keyboard_pages
def test_first_tab_focuses_the_visible_skip_link(once, browser, site_url, path):
    first = once(keyboard, browser, site_url, path)['first']
    assert first['cls'] == 'skip' and first['href'] == '#content' and first['visible'], \
        '/%s: the first Tab should focus the "Skip to content" link, visible on the screen; it focused %s' % (path, first)


@on_keyboard_pages
def test_enter_on_the_skip_link_moves_focus_to_the_content(once, browser, site_url, path):
    after = once(keyboard, browser, site_url, path)['after_enter']
    assert after['tag'] == 'main' and after['id'] == 'content', \
        '/%s: Enter on the skip link should move focus to <main id="content">; it is on %s' % (path, after)


@on_keyboard_pages
def test_every_focused_element_has_a_visible_outline(once, browser, site_url, path):
    focused = once(keyboard, browser, site_url, path)['focused']
    without = ['%s %r: outline %s %spx' % (f['tag'], f['text'] or f['href'], f['outline'], f['width'])
               for f in focused if f['outline'] == 'none' or f['width'] < 2]
    assert focused and not without, '/%s: elements focused by Tab without an outline of at least 2px: %s' % (path, without or 'none focused')


# ---------- the labels: the kind and the category, on the forged research note and the forged lists ----------

NOTE = 'en/articles/echo-is-a-research-note/'
on_labelled_pages = pytest.mark.parametrize('path, width', [pytest.param(p, w, id='/%s-%dpx' % (p.rstrip('/'), w))
                                                            for p in [NOTE] + ['%s/%s' % (c, ARTICLE_LISTS[c]) for c in CODES] for w in WIDTHS])
LABELS = """() => [...document.querySelectorAll('.kicker, .entry .meta, .hero .meta, .licence')].map(e => {
  const s = getComputedStyle(e);
  return [e.className, s.fontFamily.split(',')[0].replaceAll('"', ''), s.textTransform, s.letterSpacing === 'normal'];
})"""


# the dates beside the labels, and the link to the licence, that start on one line and end on another
SPLIT = """() => [...document.querySelectorAll('.entry .meta time, .hero .meta time, .licence a')].filter(e => {
  const r = document.createRange();
  r.selectNodeContents(e.firstChild);
  return new Set([...r.getClientRects()].map(b => Math.round(b.top))).size !== 1;
}).map(e => e.textContent)"""


def labelled(browser, forged_url, path, width):
    errors = []
    ctx, page = open_page(browser, forged_url, path, errors, viewport={'width': width, 'height': WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    state = dict(page.evaluate(STATE), labels=page.evaluate(LABELS), split=page.evaluate(SPLIT))
    ctx.close()
    return state, errors


@on_labelled_pages
def test_labels_cause_no_horizontal_scroll(once, browser, forged_url, path, width):
    s, errors = once(labelled, browser, forged_url, path, width)
    assert s['overflow'] <= 0, '/%s at %d px: the page scrolls %d px horizontally' % (path, width, s['overflow'])


@on_labelled_pages
def test_labelled_page_has_its_fonts_and_no_errors_or_csp_blocks(once, browser, forged_url, path, width):
    s, errors = once(labelled, browser, forged_url, path, width)
    assert not errors and s['fonts'] and all(f == 'loaded' for f in s['fonts']), '/%s: errors %s; fonts %s' % (path, errors[:3], s['fonts'])


@on_labelled_pages
def test_no_date_beside_a_label_is_split_between_two_lines(once, browser, forged_url, path, width):
    s, errors = once(labelled, browser, forged_url, path, width)
    assert s['split'] == [], '/%s at %d px: split between two lines: %s' % (path, width, s['split'])


@on_labelled_pages
def test_only_the_kind_above_the_title_is_an_inscription(once, browser, forged_url, path, width):
    """ADR 9: the kind above the title is in Cinzel, like a section title; every other label, in EB Garamond, in
    sentence case and not spaced out."""
    s, errors = once(labelled, browser, forged_url, path, width)
    expected = [['kicker', 'Cinzel', 'uppercase', False], ['meta', 'EB Garamond', 'none', True], ['licence', 'EB Garamond', 'none', True]]
    expected = expected if path == NOTE else [['meta', 'EB Garamond', 'none', True]] * 6
    assert s['labels'] == expected, '/%s: the labels are set as %s; expected %s' % (path, s['labels'], expected)


# ---------- the body of an article: figures, footnotes and code, on the forged article with every component ----------

COMPLETE = 'en/articles/foxtrot-has-every-component/'
BODY_WIDTHS = {360: 740, 992: 900, 1440: 900}
on_body_widths = pytest.mark.parametrize('width', list(BODY_WIDTHS), ids=['%dpx' % w for w in BODY_WIDTHS])
BODY = """() => {
  const prose = document.querySelector('.prose'), box = e => { const r = e.getBoundingClientRect(); return {left: r.left, right: r.right, top: r.top + scrollY, bottom: r.bottom + scrollY, width: r.width, height: r.height}; };
  const column = box(prose);
  return {
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    column,
    outside: [...prose.querySelectorAll('img, pre, p, li')].filter(e => box(e).right > column.right + 0.5).map(e => e.outerHTML.slice(0, 80)),
    beside: [...prose.querySelectorAll('h2')].map(h => ({next: h.nextElementSibling.tagName.toLowerCase(), heading: box(h), block: box(h.nextElementSibling), left: box(prose.querySelector(':scope > p')).left})),
    images: [...prose.querySelectorAll('img')].map(i => ({src: i.getAttribute('src'), written: [i.getAttribute('width'), i.getAttribute('height')].map(Number), file: [i.naturalWidth, i.naturalHeight], shown: box(i)})),
    code: [...prose.querySelectorAll('pre')].map(e => ({text: e.innerText.slice(0, 40), hidden: e.scrollWidth - e.clientWidth, color: getComputedStyle(e.firstElementChild).color})),
    back: [...prose.querySelectorAll('.footnote-backref')].map(box),
    background: getComputedStyle(document.body).backgroundColor,
    color: getComputedStyle(prose).color
  };
}"""


def complete_body(browser, forged_url, width):
    errors = []
    ctx, page = open_page(browser, forged_url, COMPLETE, errors, viewport={'width': width, 'height': BODY_WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    state = page.evaluate(BODY)
    ctx.close()
    return state, errors


@on_body_widths
def test_body_has_no_horizontal_scroll(once, browser, forged_url, width):
    s, errors = once(complete_body, browser, forged_url, width)
    assert s['overflow'] <= 0 and not s['outside'], '/%s at %d px: the page scrolls %d px horizontally; wider than the column: %s' % (
        COMPLETE, width, s['overflow'], s['outside'])


@on_body_widths
def test_body_console_has_no_errors_or_csp_blocks(once, browser, forged_url, width):
    s, errors = once(complete_body, browser, forged_url, width)
    assert not errors, '/%s: console errors or failed resources: %s' % (COMPLETE, errors[:3])


@on_body_widths
def test_subheading_is_beside_an_image_and_beside_code(once, browser, forged_url, width):
    """From 992 px, the subheading hangs in the margin, level with what follows it; on a phone, it is above."""
    s, errors = once(complete_body, browser, forged_url, width)
    assert {'pre', 'figure'} <= {h['next'] for h in s['beside']}, 'the forged article should have code and an image right after a subheading'
    for h in s['beside']:
        heading, block = h['heading'], h['block']
        if width >= 992:
            fits = 0 <= heading['left'] and heading['right'] < block['left'] and abs(heading['top'] - block['top']) < 48
        else:
            fits = heading['bottom'] <= block['top']
        assert fits and abs(block['left'] - h['left']) < 1, '%d px: the subheading before <%s> is at %s, and the block at %s (the text starts at %s)' % (
            width, h['next'], heading, block, h['left'])


@on_body_widths
def test_image_has_the_size_of_its_file_and_keeps_its_proportion(once, browser, forged_url, width):
    """The width and the height written on the page are the ones Chrome reads in the file; and the image is never wider than
    the column, nor larger than its file, nor stretched."""
    s, errors = once(complete_body, browser, forged_url, width)
    assert {i['src'].rsplit('.', 1)[1] for i in s['images']} == {'png', 'jpg', 'webp'}, 'an image in each format: %s' % s['images']
    for i in s['images']:
        w, h = i['file']
        shown = i['shown']
        assert i['written'] == [w, h], '%s: written %s; the file has %s' % (i['src'], i['written'], i['file'])
        assert shown['width'] <= min(w, s['column']['width']) + 0.5 and abs(shown['width'] / shown['height'] - w / h) < 0.02 * w / h, \
            '%s: shown %s; the file is %d x %d' % (i['src'], shown, w, h)


@on_body_widths
def test_way_back_from_a_footnote_is_large_enough_to_touch(once, browser, forged_url, width):
    s, errors = once(complete_body, browser, forged_url, width)
    assert s['back'] and all(b['width'] >= 24 and b['height'] >= 24 for b in s['back']), 'the arrows back measure less than 24 x 24 px: %s' % s['back']


PLACES = """() => [...document.querySelectorAll('.prose > *, .prose li, footer')].map(e => { const r = e.getBoundingClientRect(); return [e.tagName, Math.round(r.top + scrollY), Math.round(r.height)]; })"""


def slow_images(browser, forged_url, width):
    """Where each block is while the images are still on their way, and once they have arrived."""
    ctx = browser.new_context(viewport={'width': width, 'height': BODY_WIDTHS[width]}, timezone_id='UTC', locale='en-US')
    page = ctx.new_page()
    waiting = []
    page.route('**/%s*' % COMPLETE, lambda route: waiting.append(route) if route.request.resource_type == 'image' else route.continue_())
    page.goto(forged_url + COMPLETE, wait_until='domcontentloaded')
    page.evaluate('document.fonts.ready')
    page.wait_for_timeout(200)
    arrived = page.evaluate("[...document.querySelectorAll('.prose img')].filter(i => i.naturalWidth).length")
    before = page.evaluate(PLACES)
    held = len(waiting)
    for route in waiting:
        route.continue_()
    page.wait_for_load_state('load')
    page.wait_for_function("[...document.querySelectorAll('.prose img')].every(i => i.complete && i.naturalWidth)")
    after = page.evaluate(PLACES)
    ctx.close()
    return held, arrived, before, after


@on_body_widths
def test_text_does_not_move_when_an_image_arrives(once, browser, forged_url, width):
    held, arrived, before, after = once(slow_images, browser, forged_url, width)
    assert held and not arrived, 'the images should not have arrived yet: %d held, %d arrived' % (held, arrived)
    moved = ['%s: %s, then %s' % (a[0], a[1:], b[1:]) for a, b in zip(before, after, strict=True) if a != b]
    assert not moved, '%d px: what moved when the images arrived (top, height): %s' % (width, moved[:5])


def body_keyboard(browser, forged_url, width):
    """Tab from the top of the article to its end: what it focuses in the body; and the arrow key on the longest line."""
    ctx, page = open_page(browser, forged_url, COMPLETE, viewport={'width': width, 'height': BODY_WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    focused, scrolled = [], None
    for _ in range(TABS):
        page.keyboard.press('Tab')
        now = page.evaluate(FOCUSED)
        if now['tag'] == 'body':
            break
        if not page.evaluate("!!document.activeElement.closest('.prose')"):
            continue
        focused.append(now)
        if now['tag'] == 'pre' and scrolled is None:
            for _ in range(5):
                page.keyboard.press('ArrowRight')
            page.wait_for_timeout(400)
            scrolled = page.evaluate('[document.activeElement.scrollLeft, scrollX, document.activeElement.scrollWidth - document.activeElement.clientWidth]')
    blocks = page.evaluate("document.querySelectorAll('.prose pre').length")
    links = page.evaluate("document.querySelectorAll('.prose a').length")
    ctx.close()
    return {'focused': focused, 'scrolled': scrolled, 'blocks': blocks, 'links': links}


@on_body_widths
def test_long_line_of_code_scrolls_with_the_arrow_keys(once, browser, forged_url, width):
    s = once(body_keyboard, browser, forged_url, width)
    block, page, hidden = s['scrolled']
    assert hidden > 100 and block > 0 and page == 0, 'the arrow key moved the block %s px and the page %s px, with %s px of the line out of sight' % (
        block, page, hidden)


@on_body_widths
def test_tab_reaches_code_and_footnotes_with_a_visible_outline(once, browser, forged_url, width):
    s = once(body_keyboard, browser, forged_url, width)
    tags = [f['tag'] for f in s['focused']]
    assert (tags.count('pre'), tags.count('a')) == (s['blocks'], s['links']) and s['blocks'] and s['links'], \
        'Tab reached %d of %d blocks of code and %d of %d links' % (tags.count('pre'), s['blocks'], tags.count('a'), s['links'])
    without = ['%s %r: outline %s %spx' % (f['tag'], f['text'], f['outline'], f['width']) for f in s['focused'] if f['outline'] == 'none' or f['width'] < 2]
    assert not without, 'focused by Tab without an outline of at least 2px: %s' % without


def body_fonts(browser, forged_url):
    """The fonts Chrome draws each piece of text of the body with; each one is put in a <span> of its own, to be asked about."""
    ctx, page = open_page(browser, forged_url, COMPLETE, viewport={'width': 1440, 'height': 900})
    page.evaluate('document.fonts.ready')
    texts = page.evaluate("""() => {
      const walk = document.createTreeWalker(document.querySelector('.prose'), NodeFilter.SHOW_TEXT), nodes = [];
      for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.data.trim()) nodes.push(n);
      return nodes.map((n, i) => {
        const span = document.createElement('span');
        span.setAttribute('data-text', i);
        n.replaceWith(span);
        span.append(n);
        return {code: !!span.closest('code'), text: n.data.trim().slice(0, 40)};
      });
    }""")
    cdp = ctx.new_cdp_session(page)
    cdp.send('DOM.enable')
    cdp.send('CSS.enable')
    root = cdp.send('DOM.getDocument')['root']['nodeId']
    for i, text in enumerate(texts):
        node = cdp.send('DOM.querySelector', {'nodeId': root, 'selector': '[data-text="%d"]' % i})['nodeId']
        text['fonts'] = [(f['familyName'], f['isCustomFont']) for f in cdp.send('CSS.getPlatformFontsForNode', {'nodeId': node})['fonts']]
    ctx.close()
    return texts


def test_every_character_outside_code_is_in_the_sites_fonts(once, browser, forged_url):
    """A character that the site's fonts do not have is drawn with a font of each system, or not at all: the arrow back from
    a footnote was one (U+21A9). Cinzel is for inscriptions, and the body has none but the drop cap (ADR 9)."""
    drawn = [t for t in once(body_fonts, browser, forged_url) if not t['code']]
    assert any('\u2191' in t['text'] for t in drawn), 'the arrow back from a footnote was not read'
    cinzel = [t['text'] for t in drawn if any(name == 'Cinzel' for name, ours in t['fonts'])]
    strange = ['%r: %s' % (t['text'], t['fonts']) for t in drawn if not t['fonts'] or any(not ours or name not in ('EB Garamond', 'EB Garamond SemiBold', 'Cinzel') for name, ours in t['fonts'])]
    assert not strange, 'text of the body that is not in EB Garamond: %s' % strange
    assert len(cinzel) == 1 and cinzel[0].startswith('This article is forged'), 'only the drop cap is in Cinzel; it is in: %s' % cinzel


def test_code_is_not_in_the_fonts_of_the_text(once, browser, forged_url):
    code = [t for t in once(body_fonts, browser, forged_url) if t['code']]
    assert code and not [t for t in code if any('Cinzel' in name or 'Garamond' in name for name, _ in t['fonts'])], \
        'code should be in a monospaced font: %s' % [t for t in code if any('Cinzel' in n or 'Garamond' in n for n, _ in t['fonts'])]


# What a text may open with before, or with, its first word: the drop cap goes on the first letter of the text.
WORDS = ('Some words follow, as many as it takes for the paragraph to have more than four lines on the widest screen, since the large initial '
         'takes three of them and the fourth has to start at the edge of the column, under it. These are a few more, so that there is no doubt, '
         'and then a few more still, because the column of the wide screen holds about seventy characters on each of its lines.\n')
OPENINGS = {
    'a-word': WORDS,
    'an-image': '![A grey square](square.png)\n\n' + WORDS,
    'a-block-of-code': '```python\nimport os\n```\n\n' + WORDS,
    'a-quotation': '> A quotation.\n>\n> Its author\n\n' + WORDS,
    'a-heading': '## A heading\n\n' + WORDS,
    'a-cited-word': 'Some[^1] ' + WORDS.split(' ', 1)[1] + '\n[^1]: A note.\n',
    'a-link': '[Some words](https://example.org/) ' + WORDS.split(' ', 2)[2],
    'emphasis': '*Some words* ' + WORDS.split(' ', 2)[2],
}
HEADER = """---
title: "It Opens with {name}"
slug: {name}
date: 2026-01-0{day}
kind: article
category: devops
summary:
  en: "Forged."
  pt: "Forjado."
  es: "Falso."
  it: "Falso."
publish: true
---

"""


@pytest.fixture(scope='module')
def openings_url(tmp_path_factory):
    folder = tmp_path_factory.mktemp('openings')
    (folder / 'articles').mkdir()
    (folder / 'articles' / 'square.png').write_bytes(pictures.png(40, 40))
    for day, (name, text) in enumerate(OPENINGS.items(), 1):
        (folder / 'articles' / (name + '.md')).write_text(HEADER.format(name=name, day=day) + text, encoding='utf-8', newline='\n')
    with serving(str(build_site(folder / 'articles', folder / '_site'))) as address:
        yield address


def opening(browser, openings_url, name, width):
    ctx, page = open_page(browser, openings_url, 'en/articles/%s/' % name, viewport={'width': width, 'height': WIDTHS[width]})
    page.evaluate('document.fonts.ready')
    state = page.evaluate("""() => {
      const p = [...document.querySelectorAll('.prose > p')].find(e => /^Some/.test(e.textContent));
      const lines = [];
      let first = true;
      const walk = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        if (n.parentElement.closest('sup')) continue;
        for (let i = 0; i < n.data.length; i++) {
          const range = document.createRange();
          range.setStart(n, i); range.setEnd(n, i + 1);
          const r = range.getBoundingClientRect();
          if (first) { first = false; continue; }
          if (!r.width || !n.data[i].trim()) continue;
          const last = lines[lines.length - 1];
          if (!last || r.top > last.top + 10) lines.push({top: r.top, left: r.left - p.getBoundingClientRect().left});
        }
      }
      return {family: getComputedStyle(p, '::first-letter').fontFamily, lines: lines.map(l => l.left),
              others: [...document.querySelectorAll('.prose > *')].filter(e => e !== p && getComputedStyle(e, '::first-letter').fontFamily.includes('Cinzel')).map(e => e.outerHTML.slice(0, 60))};
    }""")
    ctx.close()
    return state


@pytest.mark.parametrize('name, width', [pytest.param(n, w, id='%s-%dpx' % (n, w)) for n in OPENINGS for w in WIDTHS])
def test_drop_cap_is_the_first_letter_of_the_text(once, browser, openings_url, name, width):
    """Whatever the text opens with: the first letter is in Cinzel and takes three lines, which start after it, and the
    fourth starts at the edge of the column. An opening that CSS could not treat this way is refused by the build."""
    s = once(opening, browser, openings_url, name, width)
    assert 'Cinzel' in s['family'] and not s['others'], 'the first letter is in %s; also with a first letter in Cinzel: %s' % (s['family'], s['others'])
    assert len(s['lines']) > 4 and all(left > 20 for left in s['lines'][:3]) and abs(s['lines'][3]) < 5, 'where each line starts: %s' % s['lines'][:5]


def printed_body(browser, forged_url):
    """The page with the print styles, as wide as the text of an A4 page with 2 cm margins."""
    ctx, page = open_page(browser, forged_url, COMPLETE, viewport={'width': 643, 'height': 972})
    page.emulate_media(media='print')
    page.evaluate('document.fonts.ready')
    state = page.evaluate(BODY)
    ctx.close()
    return state


def test_print_cuts_no_line_of_code(once, browser, forged_url):
    s = once(printed_body, browser, forged_url)
    cut = [c for c in s['code'] if c['hidden'] > 0]
    assert s['code'] and not cut and s['overflow'] <= 0 and not s['outside'], 'in print, lines of code cut: %s; wider than the page: %s' % (cut, s['outside'])


def test_print_has_dark_text_on_white_also_in_code(once, browser, forged_url):
    s = once(printed_body, browser, forged_url)
    colours = {c['color'] for c in s['code']} | {s['color']}
    light = [c for c in colours if max(int(n) for n in c[4:-1].split(', ')) > 80]
    assert s['background'] == 'rgb(255, 255, 255)' and not light, 'in print: background %s, text %s' % (s['background'], sorted(colours))
