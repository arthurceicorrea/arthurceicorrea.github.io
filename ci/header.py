"""The header of an article or research note: read as YAML, each field checked.

Used by ci/articles.py. The file starts with a header in YAML between two --- lines, as Obsidian
writes it:

    ---
    # in quotes if it has a colon, or a space and a #, or starts with [
    title: "Title, in English"
    # the address: lowercase letters, digits and hyphens; one per article
    slug: from-purism-to-prudence
    # publication date, without quotes
    date: 2026-08-24
    # updated: 2026-…             (optional: date of the last revision)
    # article or research (what separates them: ADR 17)
    kind: article
    # one of the keys of [categories] in src/content/<language>.toml
    category: devops
    # tags: [one, two]            (optional: a list of texts; checked and kept, shown nowhere yet)
    # summary in the four languages: it is presentation
    summary:
      en: "…"
      pt: "…"
      es: "…"
      it: "…"
    # required: only a note that says so is published
    publish: true
    # cv: true                    (optional: the article goes in the CV; two at most)
    # linkedin: "https://www.linkedin.com/pulse/…"   (optional: where the text also came out)
    ---

The header is read with PyYAML's safe loader, and the type of each field is checked, since YAML
reads some values differently from what was meant: an unquoted no is false, 2026 is a number, a
day in quotes is a text. A day that does not exist (2026-02-30), a value of another type, an empty field, a YAML tag (!!str) and a field
written twice are refused, never repaired (ADR 16).

A text between double quotes takes escapes, and YAML reads "\\x1b", "\\e" and "\\0" as control
characters, which the body may not have either (CONTROL): a text of the header with one is refused.
So is one with "\\ud800", which is half of a character (SURROGATE): no page can be written with it.

YAML also ends a line at three characters that do not end one in the file, U+0085, U+2028 and U+2029
(BREAKS), which come with text pasted from elsewhere: a title would lose what comes after one, or
become two fields. They are refused wherever they are typed in the header, with the line of the file.

A comment goes on a line of its own, as in the header above. YAML starts one at a # outside a
text in quotes and drops the rest of the line, so title: The #1 mistake is read as The, while
title: C# and me is read whole. A comment that shares its line with anything else is refused, and
the message says to put the text in quotes. A second # in a comment is part of it.

A text without quotes may go on over the next lines, indented deeper than its field, and YAML drops
one of those lines too if it starts with a #: title: The and, under it, "  #1 mistake" is read as
The. Nothing tells that line from a comment indented as much, so both are refused, after a text or
between a field and the text that starts under it. A comment on a line of its own is level with the
name of the field, or with the - of the item of a list, as in the header above: YAML reads no line of
a text there. One indented deeper is accepted where it cuts no text: under a text in quotes, a day or
true, and above the first language of summary or the first item of tags.

The file is in UTF-8, as Obsidian writes it: text_of() turns its bytes into text, and refuses any other
encoding, with the line. ci/obsidian.py, which reads the same notes before they get here, calls it too.

The build stops, with a message that names the file and the field, or the line of the file, if:
the file is not in UTF-8; the header is missing or is not valid YAML; a comment shares its line with anything else, or is
indented where a text may go on; a day does not exist; a required field is missing; a field is empty or of another type, or a text with a control
character or half of one; one of those three is typed in it; the slug does not follow its rule; the
kind is neither article nor research; the category is not in the language files; publish is not true; the date is in the future; or there is
an unknown field.

ArticleError is defined here, in the module the others import, so that the header, the body
(ci/body.py) and the collection (ci/articles.py) raise one and the same error.
"""
import datetime
import re
import types

import yaml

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
# What neither a text of the header nor the body may have: a control character, but for the tab and
# the line break. It is not shown; the parser turns one of them, U+0000, into another character
# without a word; and with most of them the feed is no longer XML, which only a test of the built
# site would say, without the note or the line. The ones from U+0080 to U+009F are what is left of
# a text read in the wrong encoding. In the body it is the character itself (ci/body.py); in the
# header, one written as an escape in a text between double quotes ("\x1b", "\e", "\0"), which YAML
# reads as the character.
CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffe\uffff]')
# Half of a character: what UTF-16 writes in two halves, and what "\ud800" between double quotes puts in a
# text of the header. YAML does not join the two, so "\ud83d\ude00" is two halves, and not an emoji. No
# file in UTF-8 can have one, so it cannot be typed, and the page cannot be written with it.
SURROGATE = re.compile(r'[\ud800-\udfff]')
# The line breaks of YAML that the file does not count as lines: next line, line separator and
# paragraph separator. Typed in the header, and not written as an escape.
BREAKS = re.compile(r'[\x85\u2028\u2029]')
# linkedin field: only LinkedIn articles (the prefix is also in ALLOWED_EXTERNAL, in tests/helpers.py)
LINKEDIN = 'https://www.linkedin.com/pulse/'


class ArticleError(Exception):
    """An article with a problem; the message names the file and the field."""


def text_of(data, where):
    """The text of a note, from the bytes of its file, with each line break as one character, as Python
    reads a text file. Refuses what is not UTF-8: read as if it were, its accents would be other letters."""
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as error:
        raise ArticleError('%s: the file is not in UTF-8, in which Obsidian writes a note (line %d of the file, byte %02X): open it in an editor, '
                           'look at its accents and save it as UTF-8' % (where, data.count(b'\n', 0, error.start) + 1, data[error.start])) from None
    return text.replace('\r\n', '\n').replace('\r', '\n')


def split(text, where):
    """Separates the header (YAML between --- lines) from the body: (header, body, first), where first
    is the line of the file on which the body starts, for the messages about the body."""
    lines = text.split('\n')
    if not lines or lines[0].strip() != FENCE:
        raise ArticleError('%s: the file must start with the header, in YAML between two %s lines' % (where, FENCE))
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == FENCE:
            return '\n'.join(lines[1:i]), '\n'.join(lines[i + 1:]), i + 2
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


def existing(root, where):
    """Refuses a value that YAML takes for a day and that is none, such as 2026-02-30, with the field it is in:
    PyYAML stops there with a ValueError, which names neither the file nor the field."""
    loader = yaml.SafeLoader('')
    for key, value in root.value if isinstance(root, yaml.MappingNode) else []:
        try:
            loader.construct_object(value, deep=True)
        except ValueError as error:
            raise ArticleError('%s: %s has a value that does not exist (line %d of the file): %s; write a day of the calendar, without quotes, as in '
                               '2026-08-24, or, if it is a text, put it in quotes' % (where, key.value, key.start_mark.line + 2, error)) from None


def may_go_on(token):
    """Whether a line under this value could be more of it: a text without quotes, or one over lines, after
    | or >. YAML reads no text in true, in a number or in a day, so nothing is cut under one."""
    if not isinstance(token, yaml.ScalarToken):
        return False
    return token.style in ('|', '>') or (token.plain and yaml.SafeLoader('').resolve(yaml.ScalarNode, token.value, (True, False)).endswith(':str'))


def beside_texts(tokens):
    """Where a line that starts with a # may be one that YAML dropped from a text: (from, to, column), for
    what is between a text that may go on and what follows it, and between a field, or the - of an item,
    and such a text when it starts on a line below. A line of the text is indented deeper than that
    column, the one of the field or of the -; between brackets, where YAML counts no indentation, any
    line may be one."""
    found, column, brackets, last = [], 0, 0, None
    for token in tokens:
        if may_go_on(last) or (may_go_on(token) and token.plain and isinstance(last, (yaml.ValueToken, yaml.BlockEntryToken))):
            found.append((last.end_mark.index, token.start_mark.index, -1 if brackets else column))
        if isinstance(token, (yaml.KeyToken, yaml.BlockEntryToken)):
            column = token.start_mark.column
        brackets += isinstance(token, (yaml.FlowSequenceStartToken, yaml.FlowMappingStartToken))
        brackets -= isinstance(token, (yaml.FlowSequenceEndToken, yaml.FlowMappingEndToken))
        last = token
    return found


def comment(text, where):
    """Refuses a comment that shares its line with anything else: YAML drops it without a word, and a
    text with a space and a # in it is cut there. YAML gives no token for a comment, so one is found
    by what is left over: a # outside every text YAML read, the names of the fields and their values.
    A text over lines, after | or >, is counted from its second line, since the first may end in a
    comment. A comment on a line of its own is allowed, but where it may be a line of a text
    (beside_texts): there, YAML drops either without a word. A comment goes on to the end of its line,
    so another # in it starts nothing."""
    texts, tokens, ended = [], list(yaml.scan(text, Loader=yaml.SafeLoader)), 0
    beside = beside_texts(tokens)
    for token in tokens:
        if isinstance(token, yaml.ScalarToken):
            start = token.start_mark.index
            if token.style in ('|', '>'):
                start = text.find('\n', start) + 1 or len(text)
            texts.append((start, token.end_mark.index))
    for found in re.finditer('#', text):
        at = found.start()
        if at < ended or any(start <= at < end for start, end in texts):  # in the comment before it, or in a text
            continue
        line = text.rfind('\n', 0, at) + 1  # where the line of the # starts
        ended = at + len(text[at:].split('\n')[0])
        if text[line:at].strip():
            raise ArticleError('%s: a comment on the same line as something else, in the header (line %d of the file): %s; YAML drops it, '
                               'so a text with a space and a # in it is cut there: put the text in quotes, as in title: "The #1 mistake", '
                               'or the comment on a line of its own' % (where, text.count('\n', 0, at) + 2, text[at:].split('\n')[0].rstrip()))
        if not text[line:at].strip() and any(start <= at < end and at - line > column for start, end, column in beside):
            raise ArticleError('%s: a line that starts with a #, where a text without quotes may go on, in the header (line %d of the file): %s; YAML '
                               'drops it, so a text over lines is cut there: put the text in quotes, as in title: "The #1 mistake"; or, if it is a '
                               'comment, write it above the field or the item, level with its name or its -'
                               % (where, text.count('\n', 0, at) + 2, text[at:].split('\n')[0].rstrip()))


def read_header(text, where):
    """The header as YAML reads it, with the safe loader: a table of fields. A line break that does not
    look like one, a comment that shares its line or may be a line of a text, a YAML tag and a field written
    twice, which the loader would take in silence, are refused; and so is a day that does not exist, at which it stops. The header's first line is the file's second."""
    found = BREAKS.search(text)
    if found:
        raise ArticleError('%s: a character that is not shown, U+%04X, in the header (line %d of the file); YAML ends a line there, or reads it as '
                           'a space, so a text would be cut or changed: delete it' % (where, ord(found.group(0)), text.count('\n', 0, found.start()) + 2))
    try:
        comment(text, where)
        for event in yaml.parse(text, Loader=yaml.SafeLoader):
            if getattr(event, 'tag', None):
                raise ArticleError('%s: YAML tag %s in the header (line %d of the file); the header takes no tags, only values'
                                   % (where, event.tag, event.start_mark.line + 2))
        root = yaml.compose(text, Loader=yaml.SafeLoader)
        twice(root, where, set())
        existing(root, where)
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
    """A value of the type it must have (a name in TYPES). Refuses a text with a control character,
    or half of one, which an escape between double quotes puts there, before anything trims it; an empty value; and
    one that YAML read as another type: an unquoted no is false, 2026 is a number, a day in quotes
    is a text."""
    found = CONTROL.search(value) if isinstance(value, str) else None
    if found:
        raise ArticleError('%s: %s has a control character, U+%04X, written as an escape in a text between double quotes; it is not shown, '
                           'and it would break the feed: delete it' % (where, label, ord(found.group(0))))
    half = SURROGATE.search(value) if isinstance(value, str) else None
    if half:
        raise ArticleError('%s: %s has half of a character, U+%04X, written as an escape in a text between double quotes; no page can be written '
                           'with it: write the character itself' % (where, label, ord(half.group(0))))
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
