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
# number has. Separators are spaces, dots or hyphens, also several in a row: 11 91234 - 5678. A line break
# is one only by itself: with others, as in a blank line or an indented one, it parts the numbers of a list.
SEP = r'(?:\n|(?:[^\S\n]|[.\-])+)'
SPACED = r'(?:[^\S\n]|[.\-]){2,}'  # several in a row
YEAR = r'(?:19|20)\d\d'
# Two years after a number, with several separators in a row, read as a range and not as a landline: the item
# of a list, 12. 2023 - 2024, or a month, 09.2023 - 2027. With one separator each, 11 2023-2027, they are found.
NOT_YEARS = r'(?!(?:\(\d{2}\)[\s.\-]*|\d{1,2}%s)%s%s%s|\d{1,2}%s%s%s%s)' % (SEP, YEAR, SPACED, YEAR, SPACED, YEAR, SEP, YEAR)
PHONE = re.compile('|'.join([
    r'(?i)\btel:',                                                        # a tel: link, whatever follows
    r'\+\s?\d[\d\s().\-]{6,}\d',                                          # international: +55 11 91234 5678, +1 (415) 555-0100
    r'%s\(\d{2}\)[\s.\-]*\d{4,5}%s?\d{4}\b' % (NOT_YEARS, SEP),            # Brazil, area code in parentheses: (11) 3123-4567
    r'\b%s\d{2}%s\d{4,5}%s\d{4}\b' % (NOT_YEARS, SEP, SEP),                 # Brazil, area code without them: 11 91234-5678
    r'\b%s9%s?\d{4}%s?\d{4}\b' % (NOT_YEARS, SEP, SEP),                      # Brazil, a mobile without the area code: 91234-5678
]))


def phones(text):
    """The phone numbers in a text: each shape PHONE knows, with 8 to 15 digits (a tel: link always counts)."""
    found = []
    for match in PHONE.finditer(text):
        digits = len(re.sub(r'\D', '', match.group(0)))
        if match.group(0).lower().startswith('tel:') or 8 <= digits <= 15:
            found.append(match.group(0))
    return found
