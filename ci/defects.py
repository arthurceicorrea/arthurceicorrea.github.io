"""The planted defects (ADR 16): each one planted alone, to see the tests catch it.

DEFECTS is the table written in stage B of docs/ROADMAP.md, kept here as code once the stage was done
(#58), and it grows: every new rule adds its row (rows 18 on are the rules of the articles' header and,
from 27 on, of their body, ADR 17; a row follows its line when the code moves to another module;
rows 67 to 72 are defects of the build planted to see the rules the tests apply to a built page catch
them on their own; rows 73 on are the rules that the reviews of the body found without a row, or added;
rows 113 to 132 are the refusals older than stage C that had a test and no row, and rows 133 to 137
prove the tests that came with them; rows 138 to 140 are the refusals that hardened the header and the
collection; rows 141 and 142 keep the # that Obsidian reads as no tag to the characters checked there;
rows 143 to 151 are what Obsidian renders and the site does not, refused, and rows 154 to 162 keep that to
what Obsidian was checked to render; 152 and 153 planted two refusals that the same check took out;
rows 163 on are the size of an image, read from its file, and the look of the body; rows 188 to 190, the
recipe of the fonts; rows 191 to 204, the labels of the kind and of the category, and the licence;
rows 205 and 206, what the browser tests excuse when the home page leads away; row 207, the detector of
phone numbers; rows 208 to 217, what an image's file may carry; rows 218 to 220, the characters of the
header and of a file's name that are not what they look like; row 221, the encoding of an article; and rows 222 and 223, the
tests and this script themselves).
Each row is one small, deliberate defect: the edits that plant it (a file, a text that must occur in it
exactly once, and what replaces it; or a file deleted), whether the site must be built before the tests
run, and the tests that must catch it. For each row, in turn, this script makes a temporary git worktree
of HEAD, plants the defect there, builds the site if the row asks for it (without the CVs), runs the
row's tests and reports:

  caught          at least one of the row's tests failed;
  missed          they all passed: the defect would reach production;
  could not plant an edit's text is not in its file exactly once, or the file is missing;
  error           the build or pytest stopped for another reason (the message says which).

Before the rows, it runs every row's tests once on HEAD as it is, with nothing planted: they must pass,
or a "caught" would mean nothing. It plants on HEAD, not on the working folder: commit first.

It runs by hand, not in the pipeline, since each row needs a worktree and most need a build (some
minutes in all). tests/test_content.py checks on every pull request that each row can still be planted,
so a change that would make a row silently inapplicable fails in the pull request that made it.

Usage: python ci/defects.py [NUMBER ...]   (from the repository root; with numbers, only those rows)
"""
import os
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AXE = os.path.join(ROOT, 'ci', 'node_modules', 'axe-core', 'axe.min.js')  # a worktree has no node_modules of its own
DELETE = None  # an edit whose old and new texts are DELETE deletes the file

# The tests, by file and function: every parameter of a function runs.
STATIC = 'tests/test_static.py::'
CONTENT = 'tests/test_content.py::'
BROWSER = 'tests/test_browser.py::'
A11Y = 'tests/test_a11y.py::'
FORGED = 'tests/test_forged.py::'
PORTFOLIO_PROJECTS = STATIC + 'test_portfolio_shows_every_project_with_every_field'
PHONE_TEST = STATIC + 'test_no_phone_number_in_published_file'
ARTICLE = 'src/articles/built-like-a-production-system.md'
ARTICLE_SENTENCE = 'The first version went live on November 16, 2026, hosted on GitHub Pages.'
ARTICLES = 'ci/articles.py'
HEADER = 'ci/header.py'
BODY = 'ci/body.py'
PARSER = 'ci/parser.py'
OBSIDIAN = 'ci/obsidian_syntax.py'
IMAGES = 'ci/images.py'
DETECTOR = 'ci/personal_data.py'
STYLES = 'src/css/components.css'
REFUSED_ARTICLE = CONTENT + 'test_build_refuses_a_bad_article'
REFUSED_IMAGE = CONTENT + 'test_build_refuses_a_bad_image'
ACCEPTED_FILE = CONTENT + 'test_image_carries_the_width_and_the_height_of_its_file'
REFUSED_FILE = CONTENT + 'test_build_refuses_an_image_whose_file_cannot_be_published'
AS_WRITTEN = CONTENT + 'test_text_that_only_looks_like_what_obsidian_renders_is_published_as_written'
PAGE_RULES = CONTENT + 'test_page_rules_accept_a_body_with_every_component'
FEED_TEXTS = CONTENT + 'test_feed_carries_a_title_and_a_summary_with_markup_characters_as_written'
LICENCE_TEST = STATIC + 'test_licence_is_the_last_thing_on_each_articles_page_and_on_no_other'
SKIP_LINK = ('<a class="skip" href="#content">\n{% for e in editions %}\n  <span class="t" lang="{{ e.tag }}">{{ e.ui.skip }}</span>\n'
             '{% endfor %}\n</a>\n')


def defect(number, title, edits, tests, build=True):
    return types.SimpleNamespace(number=number, title=title, edits=edits, tests=tests, build=build)


DEFECTS = [
    defect('1', 'The parity check never reports anything missing',
           [('ci/content.py', '    if kind(reference) != kind(other):\n', '    return []\n    if kind(reference) != kind(other):\n')],
           [CONTENT + 'test_parity_check_reports'], build=False),
    defect('2', 'The home page with two articles instead of three',
           [('ci/build.py', 'HOME_ARTICLES = 3\n', 'HOME_ARTICLES = 2\n')],
           ['tests/test_forged.py'], build=False),
    defect('3', 'A project without its summary',
           [('src/page.html', '        <p>{{ p.summary }}</p>\n', '')],
           [PORTFOLIO_PROJECTS]),
    defect('4', "A project without Arthur's role",
           [('src/page.html', '            <dt>{{ e.ui.role }}</dt>\n            <dd>{{ p.role }}</dd>\n', '')],
           [PORTFOLIO_PROJECTS]),
    defect('5', 'Italian dates in the English format',
           [('src/content/it.toml', 'format = "{day} {month} {year}"', 'format = "{month} {day}, {year}"')],
           [STATIC + 'test_every_date_is_written_out_in_the_page_language', STATIC + 'test_list_shows_a_known_date_in_its_language']),
    defect('6', 'The page without the "Skip to content" link',
           [('src/layout.html', SKIP_LINK, '')],
           [STATIC + 'test_skip_link_is_the_first_link_and_leads_to_the_content', BROWSER + 'test_first_tab_focuses_the_visible_skip_link',
            BROWSER + 'test_enter_on_the_skip_link_moves_focus_to_the_content']),
    defect('7', 'Focus without an outline',
           [('src/css/base.css', '    outline: 2px solid var(--gold-hi);\n    outline-offset: 3px;\n', '    outline: none;\n')],
           [BROWSER + 'test_every_focused_element_has_a_visible_outline']),
    defect('8', 'The portfolio showing only two projects',
           [('src/page.html', '{% for p in e.projects %}', '{% for p in e.projects[:2] %}')],
           [PORTFOLIO_PROJECTS]),
    defect('9', 'An empty text in one language',
           [('src/content/it.toml', 'text = "Tirocinio o posizione junior in DevOps, IA applicata e sicurezza"', 'text = ""')],
           [CONTENT + 'test_no_text_is_empty', CONTENT + 'test_build_accepts_the_texts'], build=False),
    defect('10', 'A wrong type in one language',
           [('src/content/it.toml', 'craft = ["DevOps", "IA applicata", "Sicurezza"]', 'craft = "DevOps"')],
           [CONTENT + 'test_texts_are_complete', CONTENT + 'test_build_accepts_the_texts'], build=False),
    defect('11a', 'A phone number in an article: international, separated by spaces',
           [(ARTICLE, ARTICLE_SENTENCE, ARTICLE_SENTENCE + ' Call +55 11 91234 5678.')],
           [PHONE_TEST]),
    defect('11b', 'A phone number in an article: a landline with the area code in parentheses',
           [(ARTICLE, ARTICLE_SENTENCE, ARTICLE_SENTENCE + ' Call (11) 3123-4567.')],
           [PHONE_TEST]),
    defect('11c', 'A phone number in an article: another country',
           [(ARTICLE, ARTICLE_SENTENCE, ARTICLE_SENTENCE + ' Call +1 415 555 0100.')],
           [PHONE_TEST]),
    defect('12a', "A phone number outside the page's text: in the description in the <head>",
           [('src/content/it.toml', 'Progetti, competenze e curriculum."', 'Progetti, competenze e curriculum. Tel. 11 91234-5678."')],
           [PHONE_TEST]),
    defect('12b', "A phone number outside the page's text: a tel: link",
           [('src/page.html', '<dd>{{ mail(e) }}</dd>', '<dd>{{ mail(e) }} <a href="tel:+551131234567">{{ e.contact.email }}</a></dd>')],
           [PHONE_TEST]),
    defect('13', 'A published address removed',
           [('src/articles/from-purism-to-prudence.md', DELETE, DELETE),
            ('tests/published.txt', '/en/articles/from-purism-to-prudence/\n', '')],
           [CONTENT + 'test_published_list_only_grows'], build=False),
    defect('14', 'Two pages at one address',
           [('src/content/it.toml', 'path = "privacy"', 'path = "articoli"')],
           [CONTENT + 'test_build_accepts_the_page_table'], build=False),
    defect('15', 'Two sections with one anchor',
           [('src/content/it.toml', '[sections.skills]\nid = "competenze"', '[sections.skills]\nid = "progetti"')],
           [CONTENT + 'test_build_accepts_the_texts'], build=False),
    defect('16', 'The "Skip to content" link to a target that does not exist',
           [('src/layout.html', '<a class="skip" href="#content">', '<a class="skip" href="#main">')],
           [STATIC + 'test_skip_link_is_the_first_link_and_leads_to_the_content']),
    defect('17', 'An education entry missing from the page',
           [('src/page.html', '{% for entry in e.education %}', '{% for entry in e.education[:1] %}')],
           [STATIC + 'test_portfolio_shows_every_education_entry']),
    # the articles' header (ADR 17): each row takes one check out of the build
    defect('18', 'Two articles with one slug accepted',
           [(ARTICLES, '        if slug in files:\n', '        if False:\n')],
           [CONTENT + 'test_build_refuses_two_articles_with_one_slug'], build=False),
    defect('19', "The address taken from the file's name again, not from the slug field",
           [(ARTICLES, '        slug = header.slug\n', '        slug = name[:-3]\n')],
           [CONTENT + 'test_address_comes_from_the_slug_field_not_the_file_name'], build=False),
    defect('20', 'A value YAML read as another type accepted (an unquoted no, a day in quotes)',
           [(HEADER, '    if type(value) is not TYPES[expected]:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('21', 'A YAML tag in the header accepted',
           [(HEADER, "            if getattr(event, 'tag', None):\n", '            if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('22', 'A field written twice in the header accepted',
           [(HEADER, '                if key.value in names:\n', '                if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('23', 'A kind that is neither article nor research accepted',
           [(HEADER, '    if kind not in KINDS:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('24', 'A category that is not in the language files accepted',
           [(HEADER, '    if category not in categories:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('25', 'An article without publish: true accepted',
           [(HEADER, "    if field(header, 'publish', where, 'true or false') is not True:\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('26', 'A category in one language only',
           [('src/content/en.toml', 'devops = "DevOps"\n', 'devops = "DevOps"\nsecurity = "Security"\n')],
           [CONTENT + 'test_build_accepts_the_texts', CONTENT + 'test_every_category_has_a_label_in_the_language'], build=False),
    # the articles' body (ADR 17): each row takes one check out of the build, or breaks one thing it writes
    defect('27', "The body's lines counted from the end of the header, not from the top of the file",
           [(HEADER, "            return '\\n'.join(lines[1:i]), '\\n'.join(lines[i + 1:]), i + 2\n",
             "            return '\\n'.join(lines[1:i]), '\\n'.join(lines[i + 1:]), 1\n")],
           [REFUSED_ARTICLE], build=False),
    defect('28', 'A footnote that nothing cites left out without a word',
           [(BODY, "        if cited[':' + label] < 0:\n", '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('29', 'A footnote defined twice accepted, and only the last one published',
           [(BODY, '        if label in lines:\n', '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('30', 'A footnote cited and never defined published as [^1]',
           [(BODY, "re.compile(r'\\[\\^[^\\]\\n]*\\]')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('31', 'A footnote with no text accepted',
           [(BODY, '            if empty:\n', '            if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('32', 'A footnote defined inside a quotation or a list taken out of it without a word',
           [(BODY, '        if nested:\n', '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('33', 'A footnote inside the text of a link accepted: a link inside a link',
           [(BODY, "        if token.type == 'footnote_ref' and links:\n", '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('34', 'A link the parser could not read published as it is written',
           [(BODY, "re.compile(r'\\]\\(')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('35', "The feed's body written as the page's: its footnote links lead nowhere",
           [(ARTICLES, 'addresses(path, base))', 'addresses(path))')],
           [CONTENT + 'test_footnote_links_carry_the_article_address_in_the_feed',
            CONTENT + 'test_image_is_served_from_the_article_address_with_its_alternative_text'], build=False),
    defect('36', 'The link from a footnote back to the text without a name',
           [(PARSER, "escapeHtml(back.replace('{n}', number)))", "'')")],
           [CONTENT + 'test_footnotes_are_numbered_and_linked_both_ways'], build=False),
    defect('37', 'A block of code in a language Pygments does not know published without highlighting',
           [(BODY, '    if lexer_of(named[0]) is None:\n', '    if lexer_of(named[0]) is None:\n        return\n    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('38', 'A block of code with more than its language after the ``` accepted, and the rest dropped',
           [(BODY, '    if len(named) > 1:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('39', 'Highlighted code with style= attributes, which the security policy forbids',
           [(PARSER, 'HtmlFormatter(nowrap=True)', 'HtmlFormatter(nowrap=True, noclasses=True)')],
           [CONTENT + 'test_code_is_highlighted_with_classes_and_nothing_else'], build=False),
    defect('40', 'Highlighting that drops the blank lines that open a block of code',
           [(PARSER, 'get_lexer_by_name(name, stripnl=False, ensurenl=False)', 'get_lexer_by_name(name, ensurenl=False)')],
           [CONTENT + 'test_highlighted_code_is_the_code_as_written'], build=False),
    defect('41', 'An image without alternative text accepted',
           [(BODY, '    if not alt_text(image).strip():\n', '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('42', 'An image that is not in the repository accepted',
           [(BODY, '    if name not in images:\n', '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('43', 'An image from another site, or with a name that cannot end an address, taken for a file of the folder',
           [(BODY, '    if not IMAGE.fullmatch(name):\n', '    if False:\n')],
           [REFUSED_IMAGE, REFUSED_ARTICLE], build=False),
    defect('44', 'The title of an image dropped without a word',
           [(BODY, "    if image.attrGet('title') is not None:\n", '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('45', 'Markup in the alternative text of an image dropped without a word',
           [(BODY, "    if any(token.type not in ('text', 'softbreak') for token in image.children or []):\n", '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('46', 'An image that no article shows left in the folder',
           [(ARTICLES, '    if unused:\n', '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('47', "An image copied to the site's root, not to the address of its article",
           [(ARTICLES, '            target = os.path.join(out, article.path, name)\n', '            target = os.path.join(out, name)\n')],
           [CONTENT + 'test_build_copies_each_image_to_the_address_of_its_article'], build=False),
    defect('48', 'An image on the page with the address it has in the feed, which the security policy blocks on a test server',
           [(PARSER, "{'page': '', 'files': '/' + path}", "{'page': '', 'files': 'https://arthurceicorrea.dev/' + path}")],
           [CONTENT + 'test_image_is_served_from_the_article_address_with_its_alternative_text'], build=False),
    defect('49', 'An embed taken for a link between notes',
           [(BODY, "    if link.meta['embed']:\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('50', 'A callout published as a quotation that starts with [!note]',
           [(BODY, "opens(tokens, i, 'blockquote_open') and CALLOUT.match(token.meta['plain']):", 'False:')],
           [REFUSED_ARTICLE], build=False),
    defect('51', 'A highlight published as ==text==',
           [(OBSIDIAN, "re.compile(r'={2,}(?=[^\\s=])[\\s\\S]*?(?<=[^\\s=])={2,}')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('52', 'A comment between %% published',
           [(OBSIDIAN, "re.compile(r'%%')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('53', 'An HTML comment published as text',
           [(OBSIDIAN, "re.compile(r'<!--')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('54', 'A block reference published as ^id',
           [(OBSIDIAN, "re.compile(r'(?:^|(?<=\\s))\\^[A-Za-z0-9-]+(?=[^\\S\\n]*$)', flags=re.M)", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('55', 'A tag written in the body published as #tag',
           [(OBSIDIAN, "re.compile(r'(?<!%s)(?<!%s)(?<!#)#(?=\\d*%s)%s+' % (OF_A_TAG, NO_TAG_AFTER, NOT_A_DIGIT, OF_A_TAG))", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('56', 'A tag found only after a space: [#tag] and *#tag* published',
           [(OBSIDIAN, "re.compile(r'(?<!%s)(?<!%s)(?<!#)#(?=\\d*%s)%s+' % (OF_A_TAG, NO_TAG_AFTER, NOT_A_DIGIT, OF_A_TAG))",
             "re.compile(r'(?:^|(?<=\\s))#(?=\\d*%s)%s+' % (NOT_A_DIGIT, OF_A_TAG))")],
           [REFUSED_ARTICLE], build=False),
    defect('57', 'A link between notes that was left open published as [[',
           [(OBSIDIAN, "re.compile(r'\\[\\[')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('58', 'A link to a heading of a note taken for a link to the note',
           [(OBSIDIAN, "    name, bar, text = inner.partition('|')\n    if '#' in name:\n",
             "    name, bar, text = inner.partition('|')\n    name = name.split('#')[0] or name\n    if False:\n")],
           [REFUSED_ARTICLE], build=False),
    defect('59', 'A link between notes with no text published as an empty link',
           [(OBSIDIAN, "    if not name.strip() or (bar and not text.strip()):\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('60', "A link between notes found by the note's slug, which Obsidian does not know",
           [(ARTICLES, "        by_name[name[:-3]] = base + FOLDER + slug + '/'", "        by_name[slug] = base + FOLDER + slug + '/'")],
           [CONTENT + 'test_link_between_notes_names_the_file_and_leads_to_the_slug', CONTENT + 'test_link_between_notes_does_not_find_a_note_by_its_slug'],
           build=False),
    defect('61', "A link between notes that leads to the name of the note's file, not to its slug",
           [(ARTICLES, "        by_name[name[:-3]] = base + FOLDER + slug + '/'", "        by_name[name[:-3]] = base + FOLDER + name[:-3] + '/'")],
           [CONTENT + 'test_link_between_notes_names_the_file_and_leads_to_the_slug',
            'tests/test_forged.py::test_link_between_forged_notes_leads_to_a_page_that_exists'], build=False),
    defect('62', 'A link between notes with a class, or any attribute besides the language of its text',
           [(BODY, "    if link.meta.get('braces') and marked_wrongly(link):\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('63', "The title not checked for Obsidian's syntax",
           [(BODY, "    left = left_as_text(block.meta['plain'])\n", '    left = None\n')],
           [REFUSED_ARTICLE], build=False),
    defect('64', "The alternative text of an image not checked for Obsidian's syntax",
           [(BODY, "    left = left_as_text(image.meta['plain'])\n", '    left = None\n')],
           [REFUSED_IMAGE], build=False),
    defect('65', "Obsidian's syntax looked for in the source, where code and addresses are",
           [(PARSER, "        parts.append(token.content if token.type == 'text' and not address else '\\n' if token.type in BREAKS else token.markup if of_a_tag else HOLE)",
             "        parts.append('\\n' if token.type in BREAKS else token.content or token.markup)")],
           [CONTENT + 'test_build_accepts_text_that_only_looks_like_obsidian_syntax'], build=False),
    defect('66', 'A mark written with a backslash refused as if it were the mark',
           [(PARSER, "    md.core.ruler.before('text_join', 'keep_plain', keep_plain)", "    md.core.ruler.after('text_join', 'keep_plain', keep_plain)")],
           [CONTENT + 'test_build_accepts_text_that_only_looks_like_obsidian_syntax'], build=False),
    # the rules the tests apply to a built page (tests/helpers.py): each row is a defect of the build that only they catch
    defect('67', 'The number that cites a footnote without its id, so that the way back from the note leads nowhere',
           [(PARSER, '<a href="%s#fn%s" id="fnref%s">%s</a></sup>', '<a href="%s#fn%s" data-n="%s">%s</a></sup>')],
           [PAGE_RULES], build=False),
    defect('68', 'A link between notes that opens in another tab',
           [(PARSER, """return '<a href="%s"%s>%s</a>' % (escapeHtml(token.meta['href'])""",
             """return '<a href="%s"%s target="_blank">%s</a>' % (escapeHtml(token.meta['href'])""")],
           ['tests/test_forged.py::test_body_of_each_forged_page_keeps_the_rules'], build=False),
    defect('69', "An image on the page at the address of the list of articles, where two articles would dispute its name",
           [(PARSER, "{'page': '', 'files': '/' + path}", "{'page': '', 'files': '/en/articles/'}")],
           [PAGE_RULES], build=False),
    defect('70', 'An image in the feed with the address it has on the page, which leads nowhere from there',
           [(PARSER, "{'page': base + path, 'files': base + path} if base", "{'page': base + path, 'files': '/' + path} if base")],
           [PAGE_RULES], build=False),
    defect('71', "Highlighted code with style= attributes, with the build's own check of it loosened as well",
           [(PARSER, 'HtmlFormatter(nowrap=True)', 'HtmlFormatter(nowrap=True, noclasses=True)'),
            (BODY, """PAINT = re.compile(r'<span class="[A-Za-z0-9 -]+">|</span>')""", """PAINT = re.compile(r'<span [^>]*>|</span>')""")],
           [PAGE_RULES], build=False),
    defect('72', "A link between notes that leads to the slug at the site's root, where there is no page",
           [(ARTICLES, "        by_name[name[:-3]] = base + FOLDER + slug + '/'", "        by_name[name[:-3]] = base + slug + '/'")],
           ['tests/test_forged.py::test_feed_addresses_of_each_forged_entry_are_whole_and_exist'], build=False),
    # what the review of the body found without a row, and the rules it added
    defect('73', 'What the attrs plugin drops without a word (a handler, a comment between two %) accepted: only what it kept is compared',
           [(BODY, '    return len(braces) != 1 or not BRACES.fullmatch(braces[0])\n',
             "    return bool(set(token.attrs) - {'lang'}) or not LANG.fullmatch(str(token.attrGet('lang') or ''))\n")],
           [REFUSED_ARTICLE], build=False),
    defect('74', 'Braces after a link, an image or code read as attributes: a class or a language of the author\'s choosing on them',
           [(PARSER, "after=('span_close', 'notelink')", "after=('image', 'code_inline', 'link_close', 'span_close', 'notelink')")],
           [CONTENT + 'test_braces_mark_only_a_passage_in_brackets_and_a_link_between_notes'], build=False),
    defect('75', 'Code that highlighting changes (a tab made a space, a first character lost) published as it changed it',
           [(BODY, "    if unescape(PAINT.sub('', html)) != block.content or '<' in PAINT.sub('', html):\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('76', 'A control character in the body published: the feed is no longer XML',
           [(BODY, '    found = CONTROL.search(text)\n', '    found = None\n')],
           [REFUSED_ARTICLE], build=False),
    defect('77', 'A folder named as an image is taken for one, and stops the build when it comes to be copied',
           [(ARTICLES, "        if not (name in images or name.endswith('.md')) or not os.path.isfile(os.path.join(folder, name)):\n",
             "        if not (name in images or name.endswith('.md')) or (name.endswith('.md') and not os.path.isfile(os.path.join(folder, name))):\n")],
           [CONTENT + 'test_build_refuses_a_folder_among_the_articles'], build=False),
    defect('78', 'An image copied over a file the site already has at its address',
           [(ARTICLES, '            if os.path.exists(target):\n', '            if False:\n')],
           [CONTENT + 'test_build_copies_each_image_to_the_address_of_its_article',
            CONTENT + 'test_build_reports_an_image_it_cannot_copy_as_a_problem_of_the_article'], build=False),
    defect('79', 'An image the build cannot copy stops it with a traceback, not with a message about the article',
           [('ci/build.py', "    try:\n        articles.copy_images(posts, options.articles, OUT)\n    except articles.ArticleError as error:  "
             "# an image at an address where the site already has a file\n        sys.exit('Article with a problem: %s' % error)\n",
             '    articles.copy_images(posts, options.articles, OUT)\n')],
           [CONTENT + 'test_build_reports_an_image_it_cannot_copy_as_a_problem_of_the_article'], build=False),
    defect('80', 'An inline footnote that was left open published as ^[',
           [(BODY, "re.compile(r'\\^\\[')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE], build=False),
    defect('81', 'A link to a note that is not published turned into a link all the same, to a page that does not exist',
           [(OBSIDIAN, '    if name not in notes:\n',
             "    if name not in notes:\n        return 'https://arthurceicorrea.dev/en/articles/%s/' % name, text if bar else name, None\n    if False:\n")],
           [REFUSED_ARTICLE, CONTENT + 'test_link_between_notes_does_not_find_a_note_by_its_slug'], build=False),
    defect('82', 'The pieces of highlighted code counted as words: a block of code is longer to read with a language than without',
           [(BODY, "    text = BLOCK.sub(lambda block: ' %s ' % re.sub(r'<[^>]+>', '', block.group(0)), str(html))\n", '    text = str(html)\n')],
           [CONTENT + 'test_reading_time_counts_a_block_of_code_the_same_with_a_language_and_without'], build=False),
    defect('83', 'The name of the link from a footnote back to the text written without escaping it',
           [(PARSER, "escapeHtml(back.replace('{n}', number))", "back.replace('{n}', number)")],
           [CONTENT + 'test_footnote_way_back_has_its_name_escaped'], build=False),
    defect('84', 'An image in the feed served from another site',
           [(PARSER, "{'page': base + path, 'files': base + path} if base", "{'page': base + path, 'files': 'https://example.org/' + path} if base")],
           [PAGE_RULES], build=False),
    defect('85', "The links of a footnote in the feed lead to another site's page",
           [(PARSER, "{'page': base + path, 'files': base + path} if base", "{'page': 'https://example.org/' + path, 'files': base + path} if base")],
           [PAGE_RULES], build=False),
    defect('86', 'A footnote written where it is cited named on the line its block starts on, not on its own',
           [(PARSER, "                written[token.meta['id']] = line + before[token.meta['id']]\n", "                written[token.meta['id']] = line\n")],
           [REFUSED_ARTICLE], build=False),
    defect('87', 'A passage named on the line its block starts on, whatever the line it is on',
           [(BODY, "        return 'line %d of the file' % (start + breaks)\n", "        return 'line %d of the file' % start\n")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('88', 'A callout with a line of --- under its title published as a heading that reads [!note]',
           [(BODY, "    return opened.type == 'paragraph_open' or (opened.type == 'heading_open' and not opened.markup.startswith('#'))\n",
             "    return opened.type == 'paragraph_open'\n")],
           [REFUSED_ARTICLE], build=False),
    defect('89', 'The size Obsidian lets an image have, ![text|300](figure.png), published in its alternative text and read aloud',
           [(BODY, '    if size:\n', '    if False:\n')],
           [REFUSED_IMAGE], build=False),
    defect('90', 'A tag written with underscores, #_tag_, taken for emphasis and published',
           [(PARSER, "        of_a_tag = token.type in EMPHASIS and token.markup.startswith('_') and parts[-1].endswith('#')\n", '        of_a_tag = False\n')],
           [REFUSED_ARTICLE], build=False),
    defect('91', 'A link written [[note.md]] leads to the note whose file is note.md.md',
           [(OBSIDIAN, "    if name.endswith('.md'):", '    if False:')],
           [REFUSED_ARTICLE, CONTENT + 'test_link_between_notes_written_with_md_never_finds_another_file'], build=False),
    defect('92', 'The # of an address written as text refused as a tag when a ) comes before it',
           [(OBSIDIAN, "        text = address.group(0).replace('#', HOLE)\n", '        text = address.group(0)\n')],
           [CONTENT + 'test_build_accepts_text_that_only_looks_like_obsidian_syntax'], build=False),
    defect('93', 'A block reference after a no-break space published as ^id',
           [(OBSIDIAN, "re.compile(r'(?:^|(?<=\\s))\\^[A-Za-z0-9-]+(?=[^\\S\\n]*$)', flags=re.M)",
             "re.compile(r'(?:^|(?<=[ \\t]))\\^[A-Za-z0-9-]+(?=[ \\t]*$)', flags=re.M)")],
           [REFUSED_ARTICLE], build=False),
    defect('94', 'Two comparisons written with === in one paragraph refused as a highlight',
           [(OBSIDIAN, "re.compile(r'={2,}(?=[^\\s=])[\\s\\S]*?(?<=[^\\s=])={2,}')", "re.compile(r'==(?=\\S)(?:(?!==)[\\s\\S])+==')")],
           [CONTENT + 'test_build_accepts_text_that_only_looks_like_obsidian_syntax'], build=False),
    defect('95', 'The feed carries the page\'s form of the body: the epigraph as a figure, footnotes and images that lead nowhere in a reader',
           [(ARTICLES, "escape(a.summary['en']), escape(str(a.html)))", "escape(a.summary['en']), escape(str(a.epigraph or '') + str(a.text)))")],
           [CONTENT + 'test_build_writes_each_form_of_the_body_where_it_belongs'], build=False),
    defect('96', 'The page of an article shows the whole body under its epigraph, so the quotation twice',
           [('src/article.html', '{{ post.text }}', '{{ post.html }}')],
           [CONTENT + 'test_build_writes_each_form_of_the_body_where_it_belongs'], build=False),
    defect('97', 'The way back from a footnote named by another text of the site',
           [('ci/build.py', "content[DEFAULT]['articles']['note_back'])", "content[DEFAULT]['articles']['others'])")],
           [CONTENT + 'test_build_writes_each_form_of_the_body_where_it_belongs'], build=False),
    defect('98', 'The images copied from another folder than the one the articles were read from',
           [('ci/build.py', '        articles.copy_images(posts, options.articles, OUT)', "        articles.copy_images(posts, os.path.join(SRC, 'articles'), OUT)")],
           [CONTENT + 'test_build_writes_each_form_of_the_body_where_it_belongs'], build=False),
    defect('99', 'One record of footnotes for every article: the second publishes the notes of the first',
           [(ARTICLES, '        env = {}  # what the parser records while it reads this body: one of its own per article\n', '        env = shown_notes\n'),
            (ARTICLES, '    found, shown = [], set()\n', '    found, shown, shown_notes = [], set(), {}\n')],
           [CONTENT + 'test_footnotes_of_one_article_are_not_those_of_another'], build=False),
    defect('100', 'The body\'s first line right only under a header of thirteen lines',
           [(HEADER, "'\\n'.join(lines[i + 1:]), i + 2", "'\\n'.join(lines[i + 1:]), 14")],
           [REFUSED_ARTICLE], build=False),
    defect('101', 'A line break written in the text not counted: a block reference before it published, the line after it wrong',
           [(PARSER, "BREAKS = ('softbreak', 'hardbreak')", "BREAKS = ('softbreak',)")],
           [REFUSED_ARTICLE], build=False),
    defect('102', 'Nothing looked for after an address written between < >: a comment there published',
           [(PARSER, "address = token.type == 'link_open' and token.markup == 'autolink'", "address = address or (token.type == 'link_open' and token.markup == 'autolink')")],
           [REFUSED_ARTICLE], build=False),
    defect('103', 'A link to https:// and no host accepted by the build, for the page rules to find',
           [(BODY, "HTTPS = re.compile(r'https://[^\\s/]')", "HTTPS = re.compile(r'https://')")],
           [REFUSED_ARTICLE], build=False),
    defect('104', 'An address that is not https accepted when written between < >',
           [(BODY, "        if token.type == 'link_open' and not HTTPS.match(", "        if token.type == 'link_open' and token.markup != 'autolink' and not HTTPS.match(")],
           [REFUSED_ARTICLE], build=False),
    defect('105', 'The alternative text of an image written into the page without escaping',
           [(PARSER, "escapeHtml(alt_text(tokens[idx])), ", "alt_text(tokens[idx]), ")],
           [CONTENT + 'test_image_is_served_from_the_article_address_with_its_alternative_text'], build=False),
    defect('106', 'The text of a link between notes written into the page without escaping',
           [(PARSER, "lang, escapeHtml(token.meta['text']))", "lang, token.meta['text'])")],
           [CONTENT + 'test_link_between_notes_names_the_file_and_leads_to_the_slug'], build=False),
    defect('107', 'The address of the site written into the feed\'s links without escaping',
           [(PARSER, "escapeHtml(env['files'] + tokens[idx].attrGet('src')), ", "env['files'] + tokens[idx].attrGet('src'), ")],
           [CONTENT + 'test_addresses_the_build_writes_are_escaped'], build=False),
    defect('108', 'The line of a problem inside a paragraph is the paragraph\'s first',
           [(BODY, '            breaks += 1\n', '            breaks += 0\n')],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('109', 'An image named in capitals taken for an image of the folder, where Linux would not find it',
           [(ARTICLES, 'if IMAGE.fullmatch(name)}', 'if IMAGE.fullmatch(name.lower())}')],
           [REFUSED_IMAGE], build=False),
    defect('110', 'A footnote cited in the source of the epigraph stops the build',
           [(BODY, 'md.renderer.renderInline(inner[-2].children, md.options, env)', 'md.renderer.renderInline(inner[-2].children, md.options, {})')],
           [CONTENT + 'test_footnote_cited_in_the_source_of_the_epigraph_is_numbered_like_the_others'], build=False),
    defect('111', 'A block of code with a language written out with no highlighting',
           [(PARSER, "if name and lexer_of(name) else ''", "if name == 'python' else ''")],
           [CONTENT + 'test_highlighted_code_is_the_code_as_written'], build=False),
    defect('112', 'An image named figure.png.svg accepted: the name only has to start like one',
           [(BODY, '    if not IMAGE.fullmatch(name):\n', '    if not IMAGE.match(name):\n'), (ARTICLES, 'if IMAGE.fullmatch(name)}', 'if IMAGE.match(name)}')],
           [REFUSED_IMAGE], build=False),
    # the refusals older than stage C of docs/ROADMAP.md that had a test and no row: each row takes one out of the build
    defect('113', 'A file that does not start with its header read all the same',
           [(HEADER, '    if not lines or lines[0].strip() != FENCE:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('114', 'A header that is never closed takes the whole file, body included',
           [(HEADER, "    raise ArticleError('%s: the %s line that closes the header is missing' % (where, FENCE))\n",
             "    return '\\n'.join(lines[1:]), '', len(lines) + 1\n")],
           [REFUSED_ARTICLE], build=False),
    defect('115', 'A header that is not valid YAML stops the build with a traceback, not with a message that names the file',
           [(HEADER, '    except yaml.YAMLError as error:\n', '    except KeyError as error:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('116', 'A field left empty accepted: an article with a title or a summary of spaces',
           [(HEADER, '    if value is None or (isinstance(value, str) and not value.strip()):\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('117', 'A required field that is missing not reported',
           [(HEADER, '    if required:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('118', 'A date in the future accepted',
           [(HEADER, '    if value and value > today:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('119', 'An unknown field in the header accepted, and dropped without a word',
           [(HEADER, '    if unknown:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('120', 'A slug with capitals, a space or an underscore accepted as an address',
           [(HEADER, '    if not SLUG.fullmatch(slug):\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('121', 'A revision dated before the publication accepted',
           [(HEADER, '    if updated and updated < date:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('122', 'A summary in a language the site does not have accepted, and dropped without a word',
           [(HEADER, '    if extra:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('123', 'A linkedin field that leads anywhere accepted',
           [(HEADER, '    if linkedin is not None and not linkedin.startswith(LINKEDIN):\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('124', 'A level-1 heading in the body accepted: a page with two',
           [(BODY, "        if token.type == 'heading_open' and token.tag == 'h1':\n", '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('125', 'A link that is not https accepted: http, relative, to a place in the page',
           [(BODY, "        if token.type == 'link_open' and not HTTPS.match(str(token.attrGet('href') or '')):\n", '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('126', 'A passage of the body marked with a class, a style or anything besides its language accepted',
           [(BODY, "        if token.type == 'span_open' and marked_wrongly(token):\n            raise ArticleError('%s: passage marked with %s (%s);",
             "        if False:\n            raise ArticleError('%s: passage marked with %s (%s);")],
           [REFUSED_ARTICLE], build=False),
    defect('127', 'Markup in the title accepted: a link, emphasis or code where the title goes as text',
           [(BODY, "        if token.type not in ('text', 'span_open', 'span_close'):\n", '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('128', 'A passage of the title marked with a class or anything besides its language accepted',
           [(BODY, "        if token.type == 'span_open' and marked_wrongly(token):\n            raise ArticleError('%s: title: passage marked with",
             "        if False:\n            raise ArticleError('%s: title: passage marked with")],
           [REFUSED_ARTICLE], build=False),
    defect('129', 'A file that is neither a note nor an image read as an article',
           [(ARTICLES, "        if not (name in images or name.endswith('.md')) or not os.path.isfile(os.path.join(folder, name)):\n",
             '        if not os.path.isfile(os.path.join(folder, name)):\n')],
           [REFUSED_ARTICLE], build=False),
    defect('130', 'An article with an empty body not reported as one',
           [(ARTICLES, '        if not tokens:\n', '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('131', 'A folder with no article accepted, for the home page to fail on',
           [(ARTICLES, '    if not found:\n', '    if False:\n')],
           [CONTENT + 'test_build_refuses_a_folder_without_articles'], build=False),
    defect('132', 'More than two articles with cv: true accepted',
           [(ARTICLES, '    if len(marked) > CV_MAX:\n', '    if False:\n')],
           [CONTENT + 'test_build_refuses_more_than_two_articles_in_the_cv'], build=False),
    # the two tests of the whole page that read the attributes, not the page's code: a real attribute is still found
    defect('133', 'A style= attribute on a tag of the page, which the security policy forbids',
           [('src/layout.html', '<a class="skip" href="#content">', '<a class="skip" href="#content" style="color: red">')],
           [STATIC + 'test_no_inline_style_attribute']),
    defect('134', 'A handler, onclick=, on a tag of the page, which the security policy forbids',
           [('src/layout.html', '<a class="skip" href="#content">', '<a class="skip" href="#content" onclick="go()">')],
           [STATIC + 'test_no_inline_event_handler']),
    # the tests added with those rows, each proven by its own defect
    defect('135', 'The title of an article written into the feed without escaping: with an & or a <, the feed is no longer XML',
           [(ARTICLES, "TAG + a.slug, escape(a.title), quoteattr(base + a.path)", "TAG + a.slug, a.title, quoteattr(base + a.path)")],
           [FEED_TEXTS], build=False),
    defect('136', 'The summary of an article written into the feed without escaping',
           [(ARTICLES, "escape(a.summary['en']), escape(str(a.html)))", "a.summary['en'], escape(str(a.html)))")],
           [FEED_TEXTS], build=False),
    defect('137', 'A test file left out of the test command of the Makefile: its tests never run there',
           [('Makefile', 'tests/test_content.py tests/test_static.py tests/test_forged.py', 'tests/test_content.py tests/test_static.py')],
           [CONTENT + 'test_every_test_file_is_in_the_test_command'], build=False),
    # the header and the collection, hardened (ADR 16, item 1): each row takes one refusal out of the build
    defect('138', 'A comment after a value in the header accepted: a title published cut at a space and a #',
           [(HEADER, '        if text[line:at].strip() and not any(start <= at < end for start, end in texts):\n', '        if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('139', 'A control character written as an escape in the header accepted: the feed is no longer XML',
           [(HEADER, '    found = CONTROL.search(value) if isinstance(value, str) else None\n', '    found = None\n')],
           [REFUSED_ARTICLE], build=False),
    defect('140', 'A symbolic link among the articles followed: the file it points to published',
           [(ARTICLES, '        if os.path.islink(os.path.join(folder, name)):\n', '        if False:\n')],
           [CONTENT + 'test_build_refuses_a_symbolic_link_among_the_articles'], build=False),
    # a tag only where Obsidian reads one: the characters after which a # is text, neither fewer nor more than those checked there
    defect('141', 'A # after (, ", “, —, :, = or |, where Obsidian reads no tag, refused as one',
           [(OBSIDIAN, '''NO_TAG_AFTER = r'[("“—:=|]'\n''', "NO_TAG_AFTER = r'(?!)'\n")],
           [CONTENT + 'test_hash_after_a_character_obsidian_reads_no_tag_after_is_published_as_written',
            CONTENT + 'test_title_and_alternative_text_take_a_hash_as_the_body_does'], build=False),
    defect('142', 'The characters after which a # is text widened to those that look like them: a tag after [, ”, ‘, –, {, ^, a backtick or ⸺ published',
           [(OBSIDIAN, '''NO_TAG_AFTER = r'[("“—:=|]'\n''', '''NO_TAG_AFTER = r'[("“—:=|\\[”‘–{^`⸺]'\n''')],
           [REFUSED_ARTICLE, CONTENT + 'test_tag_is_still_refused_on_a_line_with_a_character_that_starts_none'], build=False),
    # what Obsidian renders and the site does not (ADR 17, revised on 2026-12-15): one row for each refusal, and one for what is text
    defect('143', 'A strikethrough published as ~~text~~',
           [(OBSIDIAN, "re.compile(r'~~')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('144', 'A formula published as $x^2$',
           [(OBSIDIAN, "re.compile(r'\\$\\$|\\$(?![ \\t\\n])[\\s\\S]*?(?<![ \\t\\n])\\$(?![0-9])')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('145', 'An HTML tag published as text',
           [(OBSIDIAN, 're.compile(r\'\'\'<(?:/?[A-Za-z][A-Za-z0-9-]*(?=[\\s/>])[^<>]*(?:>|[\\w:.\\x00-]\\s*=\\s*["\'])|\\?|![A-Za-z\\[])|^</?[A-Za-z][A-Za-z0-9-]*(?=\\s|$)\'\'\', flags=re.M)',
             "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('146', 'A table published as lines of text with bars',
           [(OBSIDIAN, '    TABLE,\n', '')],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('147', 'A task published as an item that starts with [ ]',
           [(BODY, '    if task:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('148', 'The definition of a reference link left out of the page without a word',
           [(BODY, "    if token.type == 'definition':\n", '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('149', 'A definition right under a line of text published, the private comment in it too',
           [(OBSIDIAN, '    DEFINITION,\n', '')],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('150', 'A link by its label, with no definition, published as [text][label]',
           [(OBSIDIAN, "re.compile(r'(?<![\\w)\\]])!?(?<![\\w)\\]]!)\\[(?!\\^)(?:[^\\[\\]]|\\[[^\\[\\]]*\\])*\\]\\[(?!\\^)[^\\[\\]]*\\]')", "re.compile(r'(?!)')")],
           [REFUSED_ARTICLE, REFUSED_IMAGE], build=False),
    defect('151', 'Two numbers in brackets after a name, x[0][1], refused as a reference link',
           [(OBSIDIAN, '(?<![\\w)\\]])!?(?<![\\w)\\]]!)\\[(?!\\^)', '!?\\[(?!\\^)')],
           [AS_WRITTEN], build=False),
    # what Obsidian was checked to read as text, refused; and what it reads as a mark all the same, published
    defect('154', 'One ~ on each side of a word, where Obsidian strikes nothing, refused as a strikethrough',
           [(OBSIDIAN, "re.compile(r'~~')", "re.compile(r'~~|~\\S[^~]*~')")],
           [AS_WRITTEN], build=False),
    defect('155', 'Two prices refused as a formula: $5 and then $10',
           [(OBSIDIAN, '(?<![ \\t\\n])\\$(?![0-9])', '\\$')],
           [AS_WRITTEN], build=False),
    defect('156', 'Two prices in reais refused as a formula: R$ 50 to R$ 60',
           [(OBSIDIAN, '\\$(?![ \\t\\n])', '\\$')],
           [AS_WRITTEN], build=False),
    defect('157', 'A formula that Obsidian closes past a $ that cannot close it published: $5 and $6, then R$ 7',
           [(OBSIDIAN, '\\$(?![ \\t\\n])[\\s\\S]*?', '\\$(?![ \\t\\n])[^$]*')],
           [REFUSED_ARTICLE], build=False),
    defect('158', 'A no-break space taken for a space beside a $: R$ 50 to R$ 60, a formula for Obsidian with one, published',
           [(OBSIDIAN, '\\$(?![ \\t\\n])[\\s\\S]*?(?<![ \\t\\n])\\$', '\\$(?!\\s)[\\s\\S]*?(?<!\\s)\\$')],
           [REFUSED_ARTICLE], build=False),
    defect('159', 'The $ of an address written as text refused as a formula',
           [(OBSIDIAN, "text if '$' in plain[:address.start()] else text.replace('$', HOLE)", 'text')],
           [AS_WRITTEN], build=False),
    defect('160', 'A formula that Obsidian closes inside an address published',
           [(OBSIDIAN, "text if '$' in plain[:address.start()] else text.replace('$', HOLE)", "text.replace('$', HOLE)")],
           [REFUSED_ARTICLE], build=False),
    defect('161', 'Brackets with a letter right after them, - [T]he author, refused as a task',
           [(OBSIDIAN, '\\x00]\\](?!\\S)', '\\x00]\\]')],
           [AS_WRITTEN], build=False),
    defect('162', 'A type with a comma in it, Map<String, Integer>, refused as an HTML tag',
           [(OBSIDIAN, '[A-Za-z0-9-]*(?=[\\s/>])[^<>]*', '[^<>]*')],
           [AS_WRITTEN], build=False),
    # the size of an image, read from its file: each row takes one refusal out, or writes the size wrong
    defect('163', 'A damaged PNG accepted: a block that does not match its checksum',
           [(IMAGES, "        if struct.unpack_from('>I', data, at + 8 + length)[0] != zlib.crc32(name + content):\n", '        if False:\n')],
           [REFUSED_FILE], build=False),
    defect('164', 'A JPEG cut short accepted',
           [(IMAGES, "                raise damaged('the JPEG has no end')\n", '                break\n')],
           [REFUSED_FILE], build=False),
    defect('165', 'A WebP with no image in it accepted',
           [(IMAGES, "    if not pixels:\n        raise damaged('the WebP has no image in it')\n    return read(found, ", '    return read(found or (1, 1), ')],
           [REFUSED_FILE], build=False),
    defect('166', 'An image with no width or no height accepted',
           [(IMAGES, '    if not width or not height:\n', '    if False:\n')],
           [REFUSED_FILE], build=False),
    defect('167', 'A JPEG named as a PNG accepted',
           [(IMAGES, '    if found != named:\n', '    if found is None:\n')],
           [REFUSED_FILE], build=False),
    defect('168', 'An image stored turned accepted, with the width and the height of the image lying down',
           [(IMAGES, '    if turned != 1:\n', '    if False:\n')],
           [REFUSED_FILE], build=False),
    defect('169', 'An image without its width and height, so that the text moves when it loads',
           [(PARSER, '<img src="%s" alt="%s" width="%d" height="%d">\' % (', '<img src="%s" alt="%s">\' % ('), (PARSER, ", *tokens[idx].meta['size'])", ')')],
           [PAGE_RULES]),
    defect('170', 'The width and the height of an image changed for one another',
           [(PARSER, ", *tokens[idx].meta['size'])", ", *reversed(tokens[idx].meta['size']))")],
           [ACCEPTED_FILE], build=False),
    defect('171', 'An image alone in its paragraph taken for the first text, which loses its drop cap',
           [(PARSER, "state.tokens[i + 1].tag = 'figure'", "state.tokens[i + 1].tag = 'p'")],
           [CONTENT + 'test_paragraph_of_images_alone_is_a_figure'], build=False),
    defect('172', 'A block of code that the keyboard may not reach',
           [(PARSER, ".replace('<pre>', '<pre tabindex=\"0\">', 1)", '')],
           [PAGE_RULES], build=False),
    defect('173', "A text that opens with a footnote's number, or with code, accepted: the drop cap would take it",
           [(BODY, '    check_opening(tokens, where, first)\n', '')],
           [REFUSED_ARTICLE], build=False),
    defect('174', 'The way back from a footnote drawn with a character the fonts of the site do not have',
           [(PARSER, 'aria-label="%s">\\u2191</a>', 'aria-label="%s">\\u21a9\\ufe0e</a>')],
           [BROWSER + 'test_every_character_outside_code_is_in_the_sites_fonts'], build=False),
    defect('175', 'A long line of code that does not scroll inside its block, and makes the page wider than the screen',
           [(STYLES, '    overflow-x: auto;\n    padding: 1rem;\n', '    padding: 1rem;\n')],
           [BROWSER + 'test_body_has_no_horizontal_scroll', BROWSER + 'test_long_line_of_code_scrolls_with_the_arrow_keys'], build=False),
    defect('176', 'An image as wide as its file, wider than the column',
           [(STYLES, '    max-width: 100%;\n    height: auto;\n    vertical-align: middle;\n', '    vertical-align: middle;\n')],
           [BROWSER + 'test_body_has_no_horizontal_scroll', BROWSER + 'test_image_has_the_size_of_its_file_and_keeps_its_proportion'], build=False),
    defect('177', 'An image stretched: as narrow as the column and as tall as its file',
           [(STYLES, '    max-width: 100%;\n    height: auto;\n    vertical-align: middle;\n', '    max-width: 100%;\n    vertical-align: middle;\n')],
           [BROWSER + 'test_image_has_the_size_of_its_file_and_keeps_its_proportion'], build=False),
    defect('178', 'The stylesheet takes the place of an image away until it arrives, and the text moves',
           [(STYLES, '    height: auto;\n    vertical-align: middle;\n', '    height: auto;\n    aspect-ratio: auto;\n    vertical-align: middle;\n')],
           [BROWSER + 'test_text_does_not_move_when_an_image_arrives'], build=False),
    defect('179', 'A long line of code cut at the edge of the paper',
           [(STYLES, '      white-space: pre-wrap;\n', '')],
           [BROWSER + 'test_print_cuts_no_line_of_code'], build=False),
    defect('180', 'The comments of the code in a colour with too little contrast',
           [(STYLES, '.cs, .cpf) {\n    color: var(--muted);\n', '.cs, .cpf) {\n    color: var(--rule);\n')],
           [A11Y + 'test_no_wcag_a_or_aa_violation_in_an_article_with_every_component'], build=False),
    defect('181', 'A kind of comment the stylesheet forgets',
           [(STYLES, '.cs, .cpf) {', '.cs) {')],
           [CONTENT + 'test_stylesheet_colours_the_classes_pygments_writes'], build=False),
    defect('182', 'A block of code focused by the keyboard without an outline',
           [(STYLES, '    tab-size: 4;\n', '    tab-size: 4;\n    outline: none;\n')],
           [BROWSER + 'test_tab_reaches_code_and_footnotes_with_a_visible_outline'], build=False),
    defect('183', 'The arrow back from a footnote smaller than a finger needs',
           [(STYLES, '    min-width: 1.5rem;\n', '')],
           [BROWSER + 'test_way_back_from_a_footnote_is_large_enough_to_touch'], build=False),
    defect('184', 'A subheading that does not hang in the margin when code follows it',
           [(STYLES, '    tab-size: 4;\n', '    tab-size: 4;\n    clear: both;\n')],
           [BROWSER + 'test_subheading_is_beside_an_image_and_beside_code'], build=False),
    defect('185', 'The drop cap only where a paragraph comes first, and not after an image',
           [(STYLES, '  .post .prose > p:first-of-type::first-letter {\n    float: left;\n', '  .post .prose > p:first-child::first-letter {\n    float: left;\n'),
            (STYLES, '    .post .prose > p:first-of-type::first-letter {\n      float: none;\n', '    .post .prose > p:first-child::first-letter {\n      float: none;\n')],
           [BROWSER + 'test_drop_cap_is_the_first_letter_of_the_text'], build=False),
    defect('186', 'The articles forged for the tests copied into the site',
           [('ci/build.py', "    shutil.copytree(os.path.join(ROOT, 'static'), OUT, dirs_exist_ok=True)\n",
             "    shutil.copytree(os.path.join(ROOT, 'static'), OUT, dirs_exist_ok=True)\n"
             "    shutil.copytree(os.path.join(ROOT, 'tests', 'forged', 'articles'), os.path.join(OUT, 'forged'))\n")],
           [STATIC + 'test_no_forged_article_is_in_the_site']),
    defect('187', 'Text set in Cinzel in a footnote',
           [(STYLES, '    font-size: 0.9em;\n    line-height: 1.55;\n', '    font-family: var(--cinzel);\n    font-size: 0.9em;\n    line-height: 1.55;\n')],
           [BROWSER + 'test_every_character_outside_code_is_in_the_sites_fonts'], build=False),
    defect('188', 'A font in the repository without its row in the recipe',
           [('ci/fonts.py', "    copy('src/fonts/atkinson-hyperlegible-next-600.woff2', 'Atkinson Hyperlegible Next SemiBold',\n"
             "         '4ab00275cc496a478fce7baafe89ed44af875acf57655dfd1183ff22bd23829a'),\n", '')],
           [CONTENT + 'test_every_font_file_has_its_row_in_the_recipe'], build=False),
    defect('189', 'A font replaced by another, with the recipe of the old one',
           [('ci/fonts.py', "'2026-11-16T06:12:22Z',\n        '268d1f7a", "'2026-11-16T06:12:22Z',\n        '368d1f7a")],
           [CONTENT + 'test_every_font_file_has_its_row_in_the_recipe'], build=False),
    defect('190', 'An original of the fonts taken from a branch, which moves',
           [('ci/fonts.py', "GOOGLE + '45071f07c63e863a539442ef3562b71ab1f147a6/", "GOOGLE + 'main/")],
           [CONTENT + 'test_every_original_of_the_fonts_is_pinned'], build=False),
    defect('191', 'A kind without its label accepted, until a page that shows it breaks',
           [('ci/content.py', '    if absent:\n', '    if False:\n')],
           [CONTENT + 'test_build_refuses_a_kind_without_its_label', CONTENT + 'test_build_refuses_bad_kinds'], build=False),
    defect('192', 'A research note published under the word Article',
           [('src/article.html', '{{ e.kinds[post.kind] }}', '{{ e.kinds.article }}')],
           [FORGED + 'test_page_shows_the_kind_above_the_title_and_the_category_under_it'], build=False),
    defect('193', "An article's page with the key of its category, not the label",
           [('src/article.html', '{{ e.categories[post.category] }}', '{{ post.category }}')],
           [STATIC + 'test_article_frontispiece']),
    defect('194', 'The lists without the kind: nothing tells research from an article',
           [('src/articles.html', '{{ e.kinds[p.kind] }}; ', '')],
           [STATIC + 'test_list_shows_the_kind_and_the_category_in_its_language']),
    defect('195', 'The lists with their labels in English, whatever their language',
           [('src/articles.html', '{{ e.kinds[p.kind] }}; {{ e.categories[p.category] }}', '{{ all_editions[1].kinds[p.kind] }}; {{ all_editions[1].categories[p.category] }}')],
           [FORGED + 'test_list_shows_the_kind_and_the_category_of_each_in_its_language'], build=False),
    defect('196', 'Labels that do not wrap: a list scrolls sideways on a phone',
           [(STYLES, '  .list .meta {\n    text-wrap: wrap;\n', '  .list .meta {\n    text-wrap: nowrap;\n')],
           [BROWSER + 'test_labels_cause_no_horizontal_scroll'], build=False),
    defect('197', 'The labels set as inscriptions, in spaced capitals of Cinzel',
           [(STYLES, '    color: var(--muted);\n    font-style: italic;\n  }\n\n  .facts {',
             '    color: var(--muted);\n    font: 400 0.8rem/1.5 var(--cinzel);\n    letter-spacing: 0.16em;\n    text-transform: uppercase;\n  }\n\n  .facts {')],
           [BROWSER + 'test_only_the_kind_above_the_title_is_an_inscription'], build=False),
    defect('198', "An article's page without its licence",
           [('src/article.html', """      <p class="licence">{{ e.articles.licence | replace('{licence}', licence_link(e)) }}</p>\n""", '')],
           [LICENCE_TEST]),
    defect('199', 'The licence without its exceptions: it would cover the images and what is quoted from others',
           [('src/content/en.toml', ' Passages quoted from others keep their own terms, and any images are all rights reserved."', '"')],
           [LICENCE_TEST, STATIC + 'test_each_feed_entry_carries_the_licence']),
    defect('200', 'The licence of the articles on a page it does not cover',
           [('src/privacy.html', '{% block main %}\n', '{% block main %}\n<p class="licence">CC BY 4.0</p>\n')],
           [LICENCE_TEST]),
    defect('201', 'The licence in a colour with too little contrast',
           [(STYLES, '    margin: 1.5rem 0 0 auto;\n    color: var(--muted);\n', '    margin: 1.5rem 0 0 auto;\n    color: var(--rule);\n')],
           [A11Y + 'test_no_wcag_a_or_aa_violation_where_the_labels_are'], build=False),
    defect('202', 'The entries of the feed without their licence',
           [(ARTICLES, "        '    <rights>%s</rights>\\n'\n", "        '    <!-- %s -->\\n'\n")],
           [STATIC + 'test_each_feed_entry_carries_the_licence']),
    defect('203', 'The licence written into the feed without escaping',
           [(ARTICLES, 'escape(rights)', 'rights')],
           [FEED_TEXTS], build=False),
    defect('204', 'A date beside the labels split between two lines on a phone',
           [(STYLES, '  .list .meta time {\n    white-space: nowrap;\n', '  .list .meta time {\n    white-space: normal;\n')],
           [BROWSER + 'test_no_date_beside_a_label_is_split_between_two_lines'], build=False),
    defect('205', 'The home page cancelled by its own redirect taken for an error: the tests would fail at random',
           [('tests/test_browser.py', " or (r.is_navigation_request() and urlparse(r.url).path == '/')\n", '\n')],
           [BROWSER + 'test_home_page_that_leads_away_before_it_has_all_arrived_is_no_error']),
    defect('206', 'A download cancelled by a home page that leads nowhere, excused',
           [('tests/test_browser.py', '        errors.extend(left_home)  #', '        pass  #')],
           [BROWSER + 'test_download_the_home_page_cancels_without_leading_away_is_an_error']),
    defect('207', 'A detector of phone numbers that finds none',
           [(DETECTOR, '8 <= digits <= 15', 'False')],
           [CONTENT + 'test_detector_finds_the_phone_number'], build=False),
    # what an image's file may carry: the image, and nothing that is published unseen
    defect('208', 'An image published with its metadata: the place, the device, the date',
           [(IMAGES, '    if image.extra:\n', '    if False:\n')],
           [REFUSED_FILE], build=False),
    defect('209', 'A PNG with a block nobody knows accepted: only the known metadata refused',
           [(IMAGES, '        if name not in PNG_SHOWN:\n', '        if name in PNG_EXTRA:\n')],
           [REFUSED_FILE], build=False),
    defect('210', 'A JPEG with a block nobody knows accepted: only the known metadata refused',
           [(IMAGES, ".get(marker, 'the block FF %02X' % marker)", '.get(marker)')],
           [REFUSED_FILE], build=False),
    defect('211', 'A WebP with a block nobody knows accepted: only the known metadata refused',
           [(IMAGES, '        if name not in WEBP_SHOWN:\n', '        if name in WEBP_EXTRA:\n')],
           [REFUSED_FILE], build=False),
    defect('212', 'A video after the end of an image published with it',
           [(IMAGES, ' if after > 0 else []', ' if False else []')],
           [REFUSED_FILE], build=False),
    defect('213', 'A comment after the first part of a progressive JPEG published: only the blocks before the image read',
           [(IMAGES, '            at = following.start()\n', "            at = data.rindex(b'\\xff\\xd9')\n")],
           [REFUSED_FILE], build=False),
    defect('214', 'A thumbnail of a JPEG, which may show what was cropped, published',
           [(IMAGES, " if content[:5] == b'JFIF\\0' and content[12:] == b'\\0\\0' else 'a thumbnail'\n", '\n')],
           [REFUSED_FILE], build=False),
    defect('215', 'A colour profile taken for metadata, so that the image is published in other colours',
           [(IMAGES, "    if marker == 0xE2 and content.startswith(b'ICC_PROFILE\\0'):\n", '    if False:\n')],
           [ACCEPTED_FILE], build=False),
    defect('216', 'An animated PNG accepted, which plays with no way to stop it',
           [(IMAGES, "        animated = animated or name == b'acTL'\n", ''), (IMAGES, "b'bKGD', b'pHYs'}", "b'bKGD', b'pHYs', b'acTL', b'fcTL', b'fdAT'}")],
           [REFUSED_FILE], build=False),
    defect('217', 'An animated WebP accepted, which plays with no way to stop it',
           [(IMAGES, "        animated = animated or name in (b'ANIM', b'ANMF')\n", ''), (IMAGES, "b'ALPH', b'ICCP'}", "b'ALPH', b'ICCP', b'ANIM', b'ANMF'}")],
           [REFUSED_FILE], build=False),
    defect('218', 'Half of a character in the title, with which the build stops without saying where',
           [(HEADER, '    if half:\n', '    if False:\n')],
           [REFUSED_ARTICLE], build=False),
    defect('219', 'A line break for YAML that is none in the file accepted: one line read as two fields',
           [(HEADER, '    found = BREAKS.search(text)\n', '    found = None\n')],
           [REFUSED_ARTICLE], build=False),
    defect('220', 'A file name with an accent as a character of its own, which no link finds',
           [(ARTICLES, '        if name != composed:\n', '        if False:\n')],
           [CONTENT + 'test_build_refuses_a_file_name_with_an_accent_as_a_character_of_its_own'], build=False),
    defect('221', 'An article in another encoding published with its accents changed',
           [(HEADER, "data.decode('utf-8')", "data.decode('utf-8', 'replace')")],
           [CONTENT + 'test_build_refuses_an_article_that_is_not_in_utf_8'], build=False),
    defect('222', 'An image in src/articles/ counted as an article: the first note with one fails Validate',
           [('tests/test_content.py', "sorted(name for name in os.listdir(folder) if name.endswith('.md'))\n    headers", 'sorted(os.listdir(folder))\n    headers')],
           [CONTENT + 'test_every_article_file_has_a_header_with_its_slug'], build=False),
    defect('223', "This script stopped by a character of a row's title, with its output in a file on Windows",
           [('ci/defects.py', "        stream.reconfigure(encoding='utf-8', errors='backslashreplace')\n", '        pass\n')],
           [CONTENT + 'test_planted_defects_are_reported_with_their_output_in_a_file'], build=False),
]


def read(folder, name):
    with open(os.path.join(folder, name), encoding='utf-8', newline='') as f:
        return f.read()


def plant_problems(row, folder=ROOT):
    """Why a row cannot be planted in folder: each edit's file must exist and its old text occur there exactly once."""
    problems = []
    for name, old, _new in row.edits:
        if not os.path.isfile(os.path.join(folder, name)):
            problems.append('%s does not exist' % name)
        elif old is not DELETE and read(folder, name).count(old) != 1:
            problems.append('%s has the text %r %d times, not once' % (name, old[:60], read(folder, name).count(old)))
    return problems


def plant(row, folder):
    for name, old, new in row.edits:
        target = os.path.join(folder, name)
        if old is DELETE:
            os.remove(target)
            continue
        text = read(folder, name).replace(old, new)
        with open(target, 'w', encoding='utf-8', newline='') as f:
            f.write(text)


def run(command, folder):
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding='utf-8', errors='replace',  # noqa: S603 -- fixed commands
                          stdin=subprocess.DEVNULL, env={**os.environ, 'PYTHONUTF8': '1'})


def worktree():
    folder = tempfile.mkdtemp(prefix='defect-')
    os.rmdir(folder)  # git creates it
    made = run(['git', 'worktree', 'add', '--detach', '--quiet', folder, 'HEAD'], ROOT)
    if made.returncode:
        sys.exit('Could not make a git worktree: %s' % made.stderr.strip())
    return folder


def remove(folder):
    run(['git', 'worktree', 'remove', '--force', folder], ROOT)


def check(row, folder, build, tests):
    """Builds if asked and runs the tests: (status, detail)."""
    if build:
        built = run([sys.executable, 'ci/build.py', '--no-cv'], folder)
        if built.returncode:
            return 'error', 'the build stopped: %s' % (built.stderr.strip().splitlines() or ['?'])[-1]
    ran = run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--axe=' + AXE, *tests], folder)
    failed = [line.split(' ', 1)[1].split(' - ')[0] for line in ran.stdout.splitlines() if line.startswith(('FAILED ', 'ERROR '))]
    last = (ran.stdout.strip().splitlines() or ['?'])[-1]
    if ran.returncode == 0:
        return 'passed', last
    if ran.returncode == 1:
        return 'failed', '%d failed, e.g. %s' % (len(failed), failed[0] if failed else last)
    return 'error', 'pytest stopped (%d): %s' % (ran.returncode, last)


def main(argv):
    for stream in (sys.stdout, sys.stderr):  # on Windows, a file takes the system's encoding, which lacks characters a row's title may have
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    rows = [row for row in DEFECTS if not argv or row.number in argv]
    if run(['git', 'status', '--porcelain'], ROOT).stdout.strip():
        print('Note: the working folder has changes that are not committed; the defects are planted on HEAD without them.\n')
    folder = worktree()
    try:
        tests = list(dict.fromkeys(test for row in rows for test in row.tests))
        status, detail = check(None, folder, True, tests)
    finally:
        remove(folder)
    print('Nothing planted (HEAD as it is): the tests %s. %s\n' % (status, detail))
    if status != 'passed':
        sys.exit('The tests must pass with nothing planted before a defect can be said to be caught.')
    results = []
    for row in rows:
        problems = plant_problems(row)
        if problems:
            result, detail = 'could not plant', '; '.join(problems)
        else:
            folder = worktree()
            try:
                plant(row, folder)
                status, detail = check(row, folder, row.build, row.tests)
            finally:
                remove(folder)
            result = {'failed': 'caught', 'passed': 'missed'}.get(status, 'error')
        results.append(result)
        print('%-4s %-15s %s\n     %s' % (row.number, result, row.title, detail), flush=True)
    caught = results.count('caught')
    print('\n%d of %d defects caught.' % (caught, len(rows)))
    return 0 if caught == len(rows) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
