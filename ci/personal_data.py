"""The personal-data detector (ADR 16): phone numbers in a text.

A phone number never goes in this site (CLAUDE.md), and a text that comes from outside may carry one. The
tests run the detector on every file of the built site, the CVs included (tests/test_static.py), and
the importer (ci/obsidian.py) runs it on what it copies, before anything leaves the machine.

It knows the formats in use in Brazil, the international format and tel: links. It is a net, not
proof: it catches the formats it knows, and it may take another number for a phone number. The fix is
then in the text, or here, with a sample in tests/test_content.py (PHONES and NOT_PHONES), never in an
exception for one file.

This module only finds: it raises nothing, and whoever calls it writes the message.
"""
import re

# The shapes a number takes, each a candidate; phones() keeps those with as many digits as a phone
# number has. Separators are spaces, dots, hyphens, non-breaking hyphens (U+2011) or en dashes (U+2013), also
# several in a row: 11 91234 - 5678. A line break is one only by itself: with others, as in a blank line or an
# indented one, it parts the numbers of a list.
SEP = r'(?:\n|(?:[^\S\n]|[.\-\u2011\u2013])+)'
SPACED = r'(?:[^\S\n]|[.\-\u2011\u2013]){2,}'  # several in a row
AREA = r'\(0?\d{2}\)[\s.\-\u2011\u2013]*'  # an area code in parentheses, with its zero or not: (11), (011)
YEAR = r'(?:19|20)\d\d'
# Two years after a number, with several separators in a row, read as a range and not as a landline: the item
# of a list, 12. 2023 - 2024, or a month, 09.2023 - 2027. With one separator each, 11 2023-2027, they are found.
NOT_YEARS = r'(?!(?:%s|0?\d{1,2}%s)%s%s%s|0?\d{1,2}%s%s%s%s)' % (AREA, SEP, YEAR, SPACED, YEAR, SPACED, YEAR, SEP, YEAR)
# Where an en dash falls between a phone and a range (decided with Arthur on 2026-12-18). An en dash is how a range
# is written, so two years joined by one, with spaces around it or not, are a range, also after a number that could
# be an area code: 2019–2023, 12 2019–2023, (11) 2019 – 2023, 9 2019–2023. With only one half a year, 11 2023–4567,
# or a 9 glued to the first, 92019–2023 (a mobile), they are found. A range of pages, pp. 1234–5678, has neither an
# area code nor a 9 before it, so no shape takes it. A non-breaking hyphen is a hyphen: 11 2023‑2027 is found.
NOT_RANGE = r'(?!(?:%s|0?\d{1,2}%s)%s[^\S\n]*\u2013[^\S\n]*%s\b)' % (AREA, SEP, YEAR, YEAR)
NOT = NOT_YEARS + NOT_RANGE
PHONE = re.compile('|'.join([
    r'(?i)\btel:',                                                        # a tel: link, whatever follows
    r'\+\s?\d[\d\s().\-\u2011\u2013]{6,}\d',                              # international: +55 11 91234 5678, +1 (415) 555-0100
    r'%s%s\d{4,5}%s?\d{4}\b' % (NOT, AREA, SEP),                           # Brazil, area code in parentheses: (11) 3123-4567, (011) 3123-4567
    r'\b%s0?\d{2}%s\d{4,5}%s\d{4}\b' % (NOT, SEP, SEP),                    # Brazil, area code without them: 11 91234-5678, 011 3123-4567
    r'\b%s9%s?\d{4}%s?\d{4}\b' % (NOT, SEP, SEP),                          # Brazil, a mobile without the area code: 91234-5678
]))


def phones(text):
    """The phone numbers in a text: each shape PHONE knows, with 8 to 15 digits (a tel: link always counts)."""
    found = []
    for match in PHONE.finditer(text):
        digits = len(re.sub(r'\D', '', match.group(0)))
        if match.group(0).lower().startswith('tel:') or 8 <= digits <= 15:
            found.append(match.group(0))
    return found
