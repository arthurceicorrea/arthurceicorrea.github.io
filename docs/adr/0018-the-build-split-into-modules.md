# 18. The build split into modules

- Status: accepted
- Date: 2026-12-11, revised 2026-12-14
- Supersedes, in part: [ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md) (the trigger of about 800 lines)
- Related: [ADR 5](0005-jinja2-and-toml-instead-of-a-site-generator.md), [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)

## Context

[ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md) said to revisit the build, and the choice of a site generator, "when the build code passes about 800 lines in all". On 2026-12-11 it has about 730: `ci/build.py` with some 430 lines and `ci/articles.py` with some 300. Stages B, C and D of the [roadmap](../ROADMAP.md) add to it: the content checks and the collisions ([ADR 16](0016-content-that-comes-from-outside.md)), the YAML header, footnotes, images and links between notes ([ADR 17](0017-articles-and-research-written-in-obsidian.md)), and the project data read from GitHub. The 800 lines will be passed within a stage or two.

Passing them would reopen the question of a generator, which [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md) already answers with better triggers: giving up the parity of four languages or the CVs printed from the same content, or the extension pattern failing in practice. A count of lines says nothing about either. What it did point at is real: one file that does everything grows hard to read and to test in parts.

## Decision

**The build is a set of modules in `ci/`, one per responsibility**, and `ci/build.py` is what calls them in order. The responsibilities, as they are today:

| Module | Responsibility |
|---|---|
| `content.py` | reading the language files, the parity check between languages, and the checks of addresses and identifiers |
| `articles.py` | reading and checking the articles, their body, and the feed (already a module, [ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md)) |
| `pages.py` | the page table, the `<head>` data, rendering the pages and the sitemap |
| `cvs.py` | printing the CVs |
| `assets.py` | the stylesheets and scripts in `/assets/` |

**A module is split when it is touched for a new reason, not all at once.** Stage B extracts `content.py`, since that is where its new checks go; the others leave `build.py` when a stage changes them. A test that needs one part of the build imports that module, not the whole script.

**The build takes its folders as arguments**: where the content and the articles are, and where the site is written, with the repository's as the default, and it can skip the CVs. The tests use this to build a site with forged content, without Chrome and without touching `_site/`.

**The line-count trigger goes; two others take its place.** A module that passes about 400 lines, or that does two things a reader would name separately, is split. And the question of a generator is reopened only by the triggers in [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md), not by the total size of the build.

## Alternatives considered

- **Keep ADR 11's trigger** and reopen the question at 800 lines. The answer is known in advance (ADR 12), so the trigger would only cost a record that says so.
- **Split everything now.** Moving code that no stage needs to change is churn without a reader to benefit, and a large diff in which a real change hides.
- **A package**, `ci/build/` with an `__init__.py`. Cleaner imports, but the scripts in `ci/` already import each other by name, and the tests put `ci/` on the path; a package is worth it when an import between the modules of `ci/`, or from the tests, is one the flat folder cannot serve. Revised on 2026-12-14: this sentence said "when there are more modules than this table"; the build has since had six modules besides `build.py`, one more than the table's five, and no problem came of it, and a count of modules says no more than the count of lines this record replaces.

## Consequences

- `build.py` shrinks with each stage instead of growing; each new rule has an obvious home.
- The tests can import `content.py` without the page rendering or Playwright, and build the forged-content site in a temporary folder.
- The table above is how the split starts, not a fixed list: `ci/build.py`'s docstring keeps the current one, and adding or splitting a module needs no new record.
- ADR 11's other reasons to revisit the choice of a generator (categories, pagination or search, image processing, a translated article) still stand; only the count of lines is replaced.
