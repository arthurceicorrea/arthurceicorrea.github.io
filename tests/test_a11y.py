"""Automatic accessibility audit (axe-core) of the built site (formerly ci/a11y.py).

Opens each page in a headless Chrome, on a phone and on a wide screen, and runs axe with the
WCAG 2.0, 2.1 and 2.2 rules, levels A and AA. Any violation fails the test. axe's best-practice
recommendations do not fail: they appear in a summary at the end of the run.

axe audits the page at rest: first it waits for the entrance animations to finish. In the middle
of a fade the text is still semi-transparent, and the contrast measured there is not what the
visitor reads (the Gratiarum actio page's entrance takes a little over 2 seconds).

The published articles have no figure, footnote or code, so the forged article that has every component
(tests/forged/articles/, built in a temporary folder) is audited too, also with the colours of print. None is
a research note either: the forged one and one of the forged lists, the Italian, are audited as well. And the forged
home page in Portuguese, which has five projects, is audited with the control of the two after the third open, also
in print.

Usage: make build && python -m pytest tests/test_a11y.py
(axe.min.js comes from the axe-core npm package, installed by make setup; another path: --axe FILE)
"""
import pytest

from helpers import published

PAGES = ['?lang=pt', '?lang=en', '?lang=es', '?lang=it', 'pt/', 'en/', 'es/', 'it/', '404.html',
         'pt/gratiarum-actio/', 'en/gratiarum-actio/', 'es/gratiarum-actio/', 'it/gratiarum-actio/',
         'pt/privacidade/', 'en/privacy/', 'es/privacidad/', 'it/privacy/',
         # one article list and each published article
         'pt/artigos/'] + [address.lstrip('/') for address in published()]
WIDTHS = {360: 740, 1440: 900}
WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']


COMPLETE = 'en/articles/foxtrot-has-every-component/'


def audit(browser, address, axe, axe_advice, width, media='screen', before=None):
    """The violations of one page; before, a script run on it first. What is only advice goes to the summary at the end."""
    # bypass_csp only in this test: the site's policy would block the injected axe script
    ctx = browser.new_context(viewport={'width': width, 'height': WIDTHS[width]}, timezone_id='UTC', bypass_csp=True)
    page = ctx.new_page()
    page.emulate_media(media=media)
    page.goto(address)
    page.wait_for_load_state('networkidle')
    page.evaluate('document.fonts.ready')
    page.evaluate('Promise.all(document.getAnimations().map(a => a.finished))')  # the page at rest
    if before:
        page.evaluate(before)
    page.evaluate(axe)
    result = page.evaluate("""async () => {
      const run = await axe.run(document, { resultTypes: ['violations'] });
      return run.violations.map(v => ({ id: v.id, impact: v.impact, tags: v.tags, help: v.help,
                                        nodes: v.nodes.map(n => n.target.join(' ')).slice(0, 3) }));
    }""")
    ctx.close()
    violations = []
    for v in result:
        if set(v['tags']) & set(WCAG):
            violations.append('%s [%s] %s -> %s' % (v['id'], v['impact'], v['help'], v['nodes']))
        else:
            axe_advice.add('%s: %s' % (v['id'], v['help']))
    return violations


@pytest.mark.parametrize('path, width', [pytest.param(p, w, id='/%s-%dpx' % (p, w)) for p in PAGES for w in WIDTHS])
def test_no_wcag_a_or_aa_violation(browser, site_url, axe, axe_advice, path, width):
    violations = audit(browser, site_url + path, axe, axe_advice, width)
    assert not violations, '/%s at %d px: WCAG A/AA violations:\n  %s' % (path, width, '\n  '.join(violations))


@pytest.mark.parametrize('width, media', [(360, 'screen'), (1440, 'screen'), (1440, 'print')], ids=['360px', '1440px', 'print'])
def test_no_wcag_a_or_aa_violation_in_an_article_with_every_component(browser, forged_url, axe, axe_advice, width, media):
    violations = audit(browser, forged_url + COMPLETE, axe, axe_advice, width, media)
    assert not violations, '/%s at %d px (%s): WCAG A/AA violations:\n  %s' % (COMPLETE, width, media, '\n  '.join(violations))


NOTE, LIST = 'en/articles/echo-is-a-research-note/', 'it/articoli/'


@pytest.mark.parametrize('path, width, media', [pytest.param(p, w, m, id='/%s-%s' % (p.rstrip('/'), 'print' if m == 'print' else '%dpx' % w)) for p, w, m in [
    (NOTE, 360, 'screen'), (NOTE, 1440, 'screen'), (NOTE, 1440, 'print'), (LIST, 360, 'screen'), (LIST, 1440, 'screen')]])
def test_no_wcag_a_or_aa_violation_where_the_labels_are(browser, forged_url, axe, axe_advice, path, width, media):
    violations = audit(browser, forged_url + path, axe, axe_advice, width, media)
    assert not violations, '/%s at %d px (%s): WCAG A/AA violations:\n  %s' % (path, width, media, '\n  '.join(violations))


HOME, OPEN_CONTROL = 'pt/', "document.querySelector('#projetos .more').open = true"


@pytest.mark.parametrize('width, media', [(360, 'screen'), (1440, 'screen'), (1440, 'print')], ids=['360px', '1440px', 'print'])
def test_no_wcag_a_or_aa_violation_with_the_projects_control_open(browser, forged_url, axe, axe_advice, width, media):
    violations = audit(browser, forged_url + HOME, axe, axe_advice, width, media, before=OPEN_CONTROL)
    assert not violations, '/%s with the projects control open, at %d px (%s): WCAG A/AA violations:\n  %s' % (
        HOME, width, media, '\n  '.join(violations))
