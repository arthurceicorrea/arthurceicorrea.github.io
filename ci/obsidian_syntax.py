"""Obsidian's own syntax in a note: the link between notes, which becomes a link, and the rest, which is refused.

Used by ci/parser.py and ci/body.py. The importer, ci/obsidian.py (ADR 17), does not import it: it runs
the build of main on the notes, which does, so that the syntax that stops an import and the syntax that
the build refuses are one list, kept here as code.

The articles are written in Obsidian, whose Markdown has marks that CommonMark does not have. One
is converted: a link between notes, [[note]] or [[note|text]], becomes a link to the article whose
file is note.md, at the address its slug gives. The name is that of the file, without .md, with
the same capitals and without a folder, and the note has to be one of the published ones, in
src/articles/. A link to a heading or to a block of a note ([[note#heading]], [[note#^id]]) is
refused: the site gives a heading no address.

The rest is refused (ADR 17): an embed (![[note]]), a callout (> [!note]), a highlight
(==text==), a comment (%%text%%, and <!-- text -->, which Obsidian hides as well), a block
reference (^id at the end of a line), a tag written in the body (#tag) and the size of an image
(![text|300](figure.png)). A comment is usually meant to stay private, and each of the others
would be published as the characters it is written with.

So is what Obsidian renders and the site does not (ADR 17, revised on 2026-12-15): a strikethrough
(~~text~~), a formula ($x^2$ and $$), an HTML tag, a table, a task (- [ ] text) and a reference link
([text][label], with [label]: address on a line of its own). CommonMark has the last one, and drops
without a word a definition that no link uses, such as [//]: # (a private comment): the site takes
only links written with their address.

The principle: where Obsidian reads a passage as its own syntax, or might, the build refuses it,
and the message says how to write the same characters as text: with a backslash before the mark
(\\#tag, \\%\\%, \\=\\=, \\^id, \\[\\[), or in code. So the patterns of REFUSED are not looked for
in the source, where a == inside code or a # in an address would be found: they run on the plain
text of a block (ci/parser.py), in which code, an address and a character written with a
backslash are each one HOLE. An address written as text, which is no link for the parser and is
one for Obsidian, keeps its # and its $ as well (in_prose).

What Obsidian was checked to read as text is text here as well (ADR 17, "What was checked in
Obsidian", has each reading with its date): a # right after one of the characters
of NO_TAG_AFTER; one ~ on each side of a word; a $ that opens or closes no formula, so that two
prices are two prices; brackets with a letter right after them, at the start of an item of a list;
a < and a name with no space, / or > after it, as in Map<String, Integer>; and a line with a bar
over a line of dashes with none, which is a heading. What was not checked is refused.

Two things are not found by a pattern of REFUSED alone, and ci/body.py looks for them where it
reads the blocks: a task (TASK), which is one only at the start of an item of a list, and a
definition (DEFINITION), of which the parser leaves no text but a token.

This module only recognises: it raises nothing and writes no HTML. ci/body.py writes the message,
with the file and the line.
"""
import re

# What stands, in a block's plain text, for everything in it that is not text: code, the marks of
# emphasis, a link, a character written with a backslash. It cannot be in a note: markdown-it
# replaces this character when it reads the source.
HOLE = '\x00'
# A link between notes, or an embed (with the !): between the double brackets, no bracket and no
# line break.
NOTE_LINK = re.compile(r'(!?)\[\[([^\[\]\n]*)\]\]')
# The mark that makes a quotation a callout, at its start: > [!note]
CALLOUT = re.compile(r'\[![^\[\]\n]*\]')
# One character of a tag, as Obsidian reads it: a letter, a digit, _, - or /. Written as what it
# is not: white space, HOLE, and the rest of the punctuation. And the same without the digits: a
# tag has at least one character that is not a digit, so #62 is not one.
OF_A_TAG = r'[^\s\x00!-,.:-@\[-\^`{-~ -⁯⸀-⹿]'
NOT_A_DIGIT = r'[^\s\x00\d!-,.:-@\[-\^`{-~ -⁯⸀-⹿]'
# The characters right after which a # starts no tag for Obsidian, though none of them is a
# character of one: (#tag), "#tag", key:#tag. Each was checked in Obsidian, in Reading view and in
# the Tags pane, and only those that were are here (ADR 17, "What was checked in Obsidian", on
# 2026-12-14): a character that looks like one of them and was not checked is not.
# The character is itself, in the text: written with a backslash or as an entity, it is a HOLE.
NO_TAG_AFTER = r'[("“—:=|]'
# An address written as text, which Obsidian makes a link: the # in it starts no tag, and the $ no
# formula. It goes on up to white space, or to a character that no address is written with.
ADDRESS = re.compile(r'https?://[^\s\x00"<>\\^`{|}\[\]]+')
# The size Obsidian lets an image have, at the end of its alternative text: ![text|300](figure.png)
# and ![text|100x145](figure.png).
IMAGE_SIZE = re.compile(r'\|\s*\d+(?:\s*x\s*\d+)?\s*$')
# The line of a table that has the dashes, |---|---| or --- | ---, and the line before it, which is
# the table's first; or a line with a bar and, under it, a single column's :--- or ---:. The number
# of cells is not compared: a table with a cell missing is refused too.
TABLE = ('a table', re.compile(r'^(?:[^\n]*\n)?[^\S\n]*(?=[^\n]*\|)\|?[^\S\n]*:?-+:?[^\S\n]*(?:\|[^\S\n]*:?-+:?[^\S\n]*)*\|?[^\S\n]*$'
                               r'|^[^\n]*\|[^\n]*\n[^\S\n]*(?::-+:?|-+:)[^\S\n]*$', flags=re.M),
         'the site has no tables: write a list, or sentences', '\\| for each bar')
# The mark that makes an item of a list a task, at its start: - [ ] text, - [x] text. Any character
# between the brackets, as in Obsidian, but not a HOLE: [`x`] is code in brackets. After them, white
# space, so that - [T]he author is text; or nothing, since - [ ] with a space after it is a task for
# Obsidian, and the parser drops the space at the end of a line.
TASK = ('a task', re.compile(r'\[[^\[\]\n\x00]\](?!\S)'), 'the site has no task lists: write a plain list', '\\[')
# What to do about a reference link, and how its brackets, and those of a link between notes, are
# written where they are the text: each of them, since in an alternative text a ] would close the text.
WITH_ITS_ADDRESS = 'the site has no reference links: write the address where the link is, as in [text](https://example.org/)'
BRACKETS = '\\[ and \\]'
# [label]: address, with a title or without, on one line. The parser reads it as a definition only
# where a paragraph could start, and drops it; right under a line of text it is text for the parser,
# and would be published. [Name]: and a sentence is no definition in either place.
DEFINITION = ('the definition of a reference link',
              re.compile(r'''^\[(?!\^)[^\[\]]+\]:[^\S\n]*\S+(?:[^\S\n]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?[^\S\n]*$''', flags=re.M),
              WITH_ITS_ADDRESS + ', and delete this line', BRACKETS)
# What is refused in a block's plain text: what it is, its pattern, what to do about it in the
# body, and how its characters are written where they are the text.
REFUSED = (
    ('a comment', re.compile(r'%%'), 'Obsidian hides what is between two %% and the site would publish it: delete the comment', '\\%\\%'),
    ('an HTML comment', re.compile(r'<!--'), 'Obsidian hides it and the site would publish it as text: delete the comment', '\\<!--'),
    # == and then something that is neither a space nor one more =, up to an == that follows
    # neither: a == b and a === b are comparisons, ==b== is a highlight
    ('a highlight', re.compile(r'={2,}(?=[^\s=])[\s\S]*?(?<=[^\s=])={2,}'), 'the site has no highlight: use emphasis, as in *text*', '\\=\\='),
    # ^id that ends a line, after white space or alone on the line: x^2 and "press ^C to stop" are text
    ('a block reference', re.compile(r'(?:^|(?<=\s))\^[A-Za-z0-9-]+(?=[^\S\n]*$)', flags=re.M),
     'it names a block for Obsidian and would be published as text: delete it', '\\^'),
    # a # that starts a word: C#, a#b and the # of an address do not, nor does one right after a character of NO_TAG_AFTER
    ('a tag', re.compile(r'(?<!%s)(?<!%s)(?<!#)#(?=\d*%s)%s+' % (OF_A_TAG, NO_TAG_AFTER, NOT_A_DIGIT, OF_A_TAG)), 'a tag goes in the header, under tags',
     '\\#'),
    ('a link between notes that could not be read', re.compile(r'\[\['),
     'write it on one line, as [[note]] or [[note|text]], with no bracket inside', BRACKETS),
    # ~~ anywhere, with a pair or without, since prose has no use for it
    ('a strikethrough', re.compile(r'~~'), 'the site has no strikethrough: delete the passage, or rewrite the sentence', '\\~\\~'),
    # $$ anywhere; or a $ with no space after it, up to the first $ with no space before it and no digit
    # after it, as Obsidian pairs them: $5 and then $10 is text, and $5 (about R$ 27) is a formula up to
    # the R$. A no-break space is no space here, since it is none there: with one, R$ 50 and R$ 60 is a formula
    ('a formula', re.compile(r'\$\$|\$(?![ \t\n])[\s\S]*?(?<![ \t\n])\$(?![0-9])'), 'the site has no formulas: write it in words, or in code', '\\$'),
    # a < and a name, with a space, a / or a > after it, up to a >: wider than CommonMark, for which <b c, d>
    # is no tag; one whose attribute has a < or a code span in it; one that a line starts with, closed or not
    ('an HTML tag', re.compile(r'''<(?:/?[A-Za-z][A-Za-z0-9-]*(?=[\s/>])[^<>]*(?:>|[\w:.\x00-]\s*=\s*["'])|\?|![A-Za-z\[])|^</?[A-Za-z][A-Za-z0-9-]*(?=\s|$)''', flags=re.M),
     'the site publishes no HTML: write it in Markdown, or take it out', '\\<'),
    TABLE,
    DEFINITION,
    # [text][label], [text][] and ![text][label]; not right after a letter, a digit, a ) or a ]: x[0][1] is text.
    # Neither bracket is that of a footnote, [^1]
    ('a reference link', re.compile(r'(?<![\w)\]])!?(?<![\w)\]]!)\[(?!\^)(?:[^\[\]]|\[[^\[\]]*\])*\]\[(?!\^)[^\[\]]*\]'),
     WITH_ITS_ADDRESS + ', or an image as ![what it shows](figure-name.png)', BRACKETS),
)


def in_prose(plain):
    """A block's plain text as the patterns of REFUSED read it: with the # of an address written as
    text, as in https://example.org/page_(one)#part, made a HOLE, since it starts no tag, and its $
    too, since it opens no formula. It can close one, opened before the address: with a $ before it
    in the block, the address keeps its own. Nothing else changes, and nothing moves."""
    def read(address):
        text = address.group(0).replace('#', HOLE)
        return text if '$' in plain[:address.start()] else text.replace('$', HOLE)
    return ADDRESS.sub(read, plain)


def note_link(state, silent):
    """A rule for the parser, tried before its own rule for links: recognises [[...]] and ![[...]]
    and keeps what is between the brackets, in a token of its own (notelink). It decides nothing:
    read_link does, when the body is checked."""
    found = NOTE_LINK.match(state.src, state.pos)
    if not found or found.end() > state.posMax:
        return False
    if not silent:
        token = state.push('notelink', 'a', 0)
        token.markup = found.group(0)
        token.meta = {'embed': bool(found.group(1)), 'inner': found.group(2)}
    state.pos = found.end()
    return True


def read_link(inner, notes):
    """What a link between notes leads to and says, from what is between its brackets: (address,
    text, None), or (None, None, the problem). notes: the address of each published note, by the name
    of its file without .md. The text is the name as written, or what follows the |, as it is:
    plain text, in which nothing is looked for and a backslash is a backslash."""
    name, bar, text = inner.partition('|')
    if '#' in name:
        return None, None, ('a link to a heading or to a block of a note; the site gives them no address: link the note itself, as [[note]] or '
                            '[[note|text]], and name the section in the sentence')
    if not name.strip() or (bar and not text.strip()):
        return None, None, 'a link between notes without the name of a note, or with nothing after the |; write [[note]] or [[note|text]]'
    if name.endswith('.md'):  # for Obsidian, [[note.md]] is the file note.md; here it could only be a file named note.md.md
        return None, None, 'a link between notes names the file of a note without its .md: write [[%s]]' % inner.replace(name, name[:-3], 1)
    if name not in notes:
        return None, None, ('there is no published note named %s in src/articles/; a link between notes names the file of a note, without '
                            '.md and without its folder, with the same capitals' % name)
    return notes[name], text if bar else name, None
