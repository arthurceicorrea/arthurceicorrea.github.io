"""Checks the live site: used after each deploy and, once a week, by the monitoring.

It checks:
- (with --expect-version) that the live site already serves the commit just deployed,
  trying for up to 10 minutes while the deploy propagates;
- the home page, the pages /pt/, /en/, /es/, /it/, the Gratiarum actio pages (/pt/gratiarum-actio/
  and the other three), the privacy pages (/pt/privacidade/, /en/privacy/, /es/privacidad/,
  /it/privacy/), the article lists (/pt/artigos/, /en/articles/, /es/articulos/, /it/articoli/) and
  each published article (tests/published.txt): a 200 response, HTML, the right language and the
  security policy present;
- the custom 404 page for addresses that do not exist;
- robots.txt, sitemap.xml, the articles' feed (feed.xml), the PDF CVs, fonts, stylesheets and scripts in /assets/
  and preview images;
- the redirect from http to https;
- the security headers set by Cloudflare (infra/rules.tf);
- the redirect from www and from the old address (arthurceicorrea.github.io) to the domain;
- no response from the site carries Set-Cookie: the privacy page says the site uses no cookies, and
  Cloudflare only sets them if someone turns on the bot protection (Bot Fight Mode and the like) in the
  dashboard, outside Terraform (infra/settings.tf);
- an HTTPS certificate valid for at least 14 days. With the proxy, it is Cloudflare's certificate; if
  GitHub Pages' certificate, behind it, expires, Cloudflare answers with an error and the pages above fail;
- (with --repositories, only in the weekly monitoring) that each repository the skills link to still
  answers on GitHub (src/content/pt.toml; the build checks that the four languages link to the same).
  A repository moved or renamed fails with its new address, which the texts follow; one deleted or made
  private, as one that no longer answers. Not after a deploy, which another repository does not concern.

Usage: python ci/monitor.py https://arthurceicorrea.dev/ [--expect-version SHA] [--repositories]
Uses only Python's standard library.
"""
import datetime
import http.client
import os
import socket
import ssl
import sys
import time
import tomllib
import urllib.error
import urllib.request
import uuid
from urllib.parse import urljoin, urlparse

BASE = sys.argv[1].rstrip('/') + '/'
EXPECT = sys.argv[sys.argv.index('--expect-version') + 1] if '--expect-version' in sys.argv else None
REPOSITORIES = '--repositories' in sys.argv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = urlparse(BASE).hostname
AGENT = 'portfolio-monitor (+%s)' % BASE
results = []
cookies = []  # (address, Set-Cookie header) of every response from the site that carries one
responses = []  # address of each response received, to say how many were checked


def tls_context():
    """The TLS context of every HTTPS connection the monitor makes: it checks the certificate and the name, and accepts only TLS 1.2 or later.
    Current Python already has TLS 1.2 as the minimum, but implicitly; here it is written down, the same as what Cloudflare
    enforces on the site (min_tls_version = "1.2", in infra/settings.tf)."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def note(url, headers):
    """Records the response's address and any Set-Cookie it carries."""
    responses.append(url)
    cookies.extend((url, value) for value in headers.get_all('Set-Cookie') or [])


def check(ok, label, detail=''):
    print(('ok    ' if ok else 'FAIL  ') + label + (' :: %s' % (detail,) if detail and not ok else ''))
    results.append((ok, label, '' if ok else str(detail)))


def fetch(path, fresh=False):
    """Returns (status, content type, body). fresh=True bypasses the CDN's cache."""
    url = urljoin(BASE, path)
    if fresh:
        url += ('&' if '?' in url else '?') + 'nocache=' + uuid.uuid4().hex
    request = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Cache-Control': 'no-cache'})  # noqa: S310 -- the site's https address
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30, context=tls_context()) as response:  # noqa: S310 -- the site's https address
                note(url, response.headers)
                return response.status, response.headers.get('Content-Type', ''), response.read()
        except urllib.error.HTTPError as error:
            note(url, error.headers)
            return error.code, error.headers.get('Content-Type', ''), error.read()
        except (urllib.error.URLError, socket.timeout, ConnectionError) as error:
            if attempt == 2:
                return 0, '', str(error).encode()
            time.sleep(5)


# ---------- published version ----------
if EXPECT:
    deadline, served = time.time() + 600, ''
    while True:
        status, _, body = fetch('version.txt', fresh=True)
        served = body.decode('utf-8', 'replace').strip() if status == 200 else 'HTTP %d' % status
        if served == EXPECT or time.time() > deadline:
            break
        time.sleep(20)
    check(served == EXPECT, 'the live site serves the deployed commit (%s)' % EXPECT[:7], 'serves: %s' % served[:40])

# ---------- pages ----------
PAGES = {'': None, 'pt/': 'pt-BR', 'en/': 'en', 'es/': 'es', 'it/': 'it',
         'pt/gratiarum-actio/': 'pt-BR', 'en/gratiarum-actio/': 'en', 'es/gratiarum-actio/': 'es', 'it/gratiarum-actio/': 'it',
         'pt/privacidade/': 'pt-BR', 'en/privacy/': 'en', 'es/privacidad/': 'es', 'it/privacy/': 'it',
         'pt/artigos/': 'pt-BR', 'en/articles/': 'en', 'es/articulos/': 'es', 'it/articoli/': 'it'}
# the published articles, in English only: the same list the tests check in the built site
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tests', 'published.txt'), encoding='utf-8') as f:
    PAGES.update({line.strip().lstrip('/'): 'en' for line in f if line.strip() and not line.startswith('#')})
for path, tag in PAGES.items():
    status, kind, body = fetch(path, fresh=True)
    html = body.decode('utf-8', 'replace')
    where = '/' + path
    check(status == 200 and kind.startswith('text/html'), 'page responds (%s)' % where, '%s %s' % (status, kind))
    check('http-equiv="Content-Security-Policy"' in html, 'security policy present (%s)' % where)
    if tag:
        check('<html lang="%s" data-lang="%s">' % (tag, path[:2]) in html, 'right language (%s)' % where)
    else:
        check('Sapientis est ordinare' in html and '<html lang="en" data-home>' in html, 'home page in English, marked to lead to the visitor\'s language')

status, kind, body = fetch('this-page-does-not-exist-' + uuid.uuid4().hex[:8])
check(status == 404 and b'Page not found' in body, 'an address that does not exist shows the site\'s 404 page', status)

# ---------- files ----------
FILES = {
    'robots.txt': ('text/plain', b'Sitemap:'),
    'sitemap.xml': ('xml', b'<urlset'),
    'feed.xml': ('xml', b'<feed'),
    'cv/arthur-cei-correa-cv-pt.pdf': ('application/pdf', b'%PDF'),
    'cv/arthur-cei-correa-cv-en.pdf': ('application/pdf', b'%PDF'),
    'cv/arthur-cei-correa-cv-es.pdf': ('application/pdf', b'%PDF'),
    'cv/arthur-cei-correa-cv-it.pdf': ('application/pdf', b'%PDF'),
    'assets/site.css': ('text/css', b'@layer'),
    'assets/404.css': ('text/css', b'@layer'),
    'assets/language.js': ('javascript', b'//'),
    'assets/page.js': ('javascript', b'//'),
    'fonts/cinzel-400.woff2': ('font/woff2', b'wOF2'),
    'fonts/eb-garamond-400.woff2': ('font/woff2', b'wOF2'),
    'fonts/eb-garamond-600.woff2': ('font/woff2', b'wOF2'),
    'og.png': ('image/png', b'\x89PNG'),
    'og-pt.png': ('image/png', b'\x89PNG'),
    'og-gratiarum.png': ('image/png', b'\x89PNG'),
    'apple-touch-icon.png': ('image/png', b'\x89PNG'),
    'arthur-cei-correa.vcf': ('vcard', b'BEGIN:VCARD'),
}
for path, (kind_expected, magic) in FILES.items():
    status, kind, body = fetch(path)
    found = magic in body[:2000] if kind_expected.startswith(('text', 'xml')) else body.startswith(magic)
    check(status == 200 and kind_expected in kind and found, 'file available: /%s' % path, '%s %s' % (status, kind))

# ---------- http -> https ----------
try:
    connection = http.client.HTTPConnection(HOST, 80, timeout=20)
    connection.request('GET', '/', headers={'User-Agent': AGENT})
    response = connection.getresponse()
    note('http://%s/' % HOST, response.headers)
    location = response.getheader('Location', '')
    check(response.status in (301, 308) and location.startswith('https://'), 'http redirects to https',
          '%s %s' % (response.status, location))
except OSError as error:
    check(False, 'http redirects to https', error)


def raw(host, path):
    """An HTTPS request that does not follow redirects: returns (status, headers)."""
    connection = http.client.HTTPSConnection(host, 443, timeout=20, context=tls_context())
    try:
        connection.request('GET', path, headers={'User-Agent': AGENT})
        response = connection.getresponse()
        response.read()
        note('https://%s%s' % (host, path), response.headers)
        return response.status, response.headers
    finally:
        connection.close()


# ---------- security headers ----------
# Set by Cloudflare (infra/rules.tf), because GitHub Pages does not let the site define them.
# Written here again, and not read from the Terraform, so the check does not agree by construction.
SECURITY_HEADERS = {
    'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
    'Content-Security-Policy': "frame-ancestors 'none'",
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': ('camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), hid=(), '
                           'midi=(), bluetooth=(), browsing-topics=()'),
}
for path in ('/', '/pt/'):
    try:
        status, headers = raw(HOST, path)
        for name, expected in SECURITY_HEADERS.items():
            check(headers.get(name) == expected, 'header %s (%s)' % (name, path), headers.get(name))
    except (OSError, ssl.SSLError) as error:
        check(False, 'security headers (%s)' % path, error)

# ---------- redirects to the domain ----------
OLD_HOST = 'arthurceicorrea.github.io'
REDIRECTS = [] if HOST == OLD_HOST else [
    ('www.' + HOST, '/en/?x=1', 'https://%s/en/?x=1' % HOST, 'www leads to the domain, with path and parameters'),
    (OLD_HOST, '/pt/', urljoin(BASE, 'pt/'), 'the old address leads to the domain'),
]
for host, path, target, label in REDIRECTS:
    try:
        status, headers = raw(host, path)
        check(status in (301, 308) and headers.get('Location') == target, label,
              '%s %s' % (status, headers.get('Location')))
    except (OSError, ssl.SSLError) as error:
        check(False, label, error)

# ---------- no cookie ----------
# Every response above: pages, 404, files, headers and redirects.
check(bool(responses) and not cookies, 'no response from the site carries Set-Cookie (%d responses checked)' % len(responses),
      '; '.join('%s: %s' % (url, value.split(';', 1)[0].split('=', 1)[0]) for url, value in cookies[:5]))

# ---------- certificate ----------
try:
    context = tls_context()
    with socket.create_connection((HOST, 443), timeout=20) as raw:
        with context.wrap_socket(raw, server_hostname=HOST) as tls:
            expires = datetime.datetime.fromtimestamp(ssl.cert_time_to_seconds(tls.getpeercert()['notAfter']), datetime.timezone.utc)
    days = (expires - datetime.datetime.now(datetime.timezone.utc)).days
    check(days >= 14, 'HTTPS certificate valid for %d more days' % days, 'expires on %s' % expires.date())
except (OSError, ssl.SSLError, KeyError, ValueError) as error:
    check(False, 'HTTPS certificate valid', error)


# ---------- the repositories the skills link to ----------
def linked_repositories(root):
    """The repositories the skills link to, once each, in the order of the page: the projects of the groups in
    src/content/pt.toml, which the build checks are the same in the other three languages."""
    with open(os.path.join(root, 'src', 'content', 'pt.toml'), 'rb') as f:
        groups = tomllib.load(f)['skills']['groups']
    return list(dict.fromkeys(address for group in groups for address in group.get('projects', [])))


def judged(status, location):
    """What GitHub's answer says of a repository: '' if it answers, or the problem. location: where a redirect
    leads, or why no answer came (status 0)."""
    if status == 200:
        return ''
    if status in (301, 302, 307, 308):
        return 'moved to %s: its address changes in the four language files' % location
    if status == 404:
        return 'no longer answers (404): deleted, made private or renamed'
    return 'could not be reached: %s' % location if status == 0 else 'answered %d' % status


def answer(address):
    """GitHub's answer for a repository's page, (status, Location), without following redirects, and trying again
    when GitHub is busy. It is not recorded by note(): github.com sets cookies, and their check is about the site."""
    parts = urlparse(address)
    for attempt in range(3):
        try:
            connection = http.client.HTTPSConnection(parts.hostname, 443, timeout=20, context=tls_context())
            try:
                connection.request('GET', parts.path, headers={'User-Agent': AGENT})
                response = connection.getresponse()
                response.read()
                if (response.status != 429 and response.status < 500) or attempt == 2:
                    return response.status, response.getheader('Location', '')
            finally:
                connection.close()
        except (OSError, ssl.SSLError) as error:
            if attempt == 2:
                return 0, str(error)
        time.sleep(5)
    return 0, 'no answer'


if REPOSITORIES:
    for address in linked_repositories(ROOT):
        problem = judged(*answer(address))
        check(not problem, 'repository linked from the skills answers: %s' % address, problem)

# ---------- summary ----------
failed = [r for r in results if not r[0]]
summary = ['### Live site check', '', '%s: %d checks, %d failure(s).' % (BASE, len(results), len(failed))]
if failed:
    summary += ['', '| Failed | Detail |', '|---|---|'] + ['| %s | %s |' % (label, detail.replace('|', '/')) for _, label, detail in failed]
target = os.environ.get('GITHUB_STEP_SUMMARY')
if target:
    open(target, 'a', encoding='utf-8').write('\n'.join(summary) + '\n')
print('\n' + ('Live site: all good.' if not failed else 'Live site: %d failure(s).' % len(failed)))
sys.exit(1 if failed else 0)
