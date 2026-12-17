# 16. Content that comes from outside

- Status: accepted
- Date: 2026-12-11
- Amended by: [ADR 19](0019-projects-from-github.md): the workflow of stage D runs weekly, not daily, and brings from GitHub only which repositories are pinned and in what order, with no description and no language. That change merges without the owner's reading, since it carries no text; the decision below holds for it
- Related: [ADR 2](0002-content-security-policy-in-a-meta-tag-with-self.md), [ADR 4](0004-no-third-party-resources-and-no-analytics.md), [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md), [ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md), [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)

## Context

Until now, every text and every piece of data on the site was typed by the owner into a file in the repository, and read again in the pull request's diff before it was published. The security model assumed that: the build trusts the content files, and what the tests do not catch, the owner's reading does.

Two stages in the [roadmap](../ROADMAP.md) end that assumption. In stage C, an importer copies notes from an Obsidian vault into the repository, and the owner no longer writes the files the site is built from. In stage D, a daily workflow writes a snapshot of data read from GitHub (repositories, descriptions, languages), which nobody types. In both, the pull request is still there, but its diff is long, machine-made, and easy to approve without reading. An Obsidian vault also holds private notes next to the ones meant for publishing.

What can go wrong is concrete:

- **Personal data** (a phone number, a postal address, health data) copied from a private note, which [`CLAUDE.md`](../../CLAUDE.md) forbids publishing. Today the tests look for three Brazilian phone formats, in the text of the pages only.
- **A published address that disappears**, because an import renamed or dropped an article. Today a line can leave `tests/published.txt` together with its article, and nothing fails.
- **Two things in one place**: two pages at the same address, two sections with the same anchor, two articles with the same slug. Today the build writes the second over the first.
- **Content missing in one language**: an empty text, or a list where a text was expected, passes the parity check, which only checks that the keys exist.
- **Rules that depend on the amount of content**, such as the three articles on the home page, which the tests cannot exercise while the site has only two.
- **Markup**: HTML, scripts or styles in the text. This is already closed: the articles' HTML is escaped ([ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md)), the templates escape everything, and the security policy ([ADR 2](0002-content-security-policy-in-a-meta-tag-with-self.md)) is tested on every page.

## Decision

**Content that is not typed into the repository by the owner is untrusted input**, and the site's tests and build are the gate it passes through, whatever its source. In practice:

1. **The build validates and refuses; it never repairs.** A problem in the content stops the build with a message that names the file and the field (or the key, or the address). The build does not drop, truncate or fix what it receives, so nothing is published differently from what the pull request shows.
2. **Everything published passes the personal-data detector**: the whole HTML of every page (head, attributes and structured data included), the feed, the CVs and the contact card. The detector knows phone numbers in the formats in use in Brazil and in the international format, and `tel:` links. The importers run it too, before they open a pull request, so a problem is found where it is easiest to fix. A detector is a net, not proof: it catches the formats it knows.
3. **Published addresses only grow.** `tests/published.txt` is compared with the one on `main`; a line that disappears fails the tests, whoever removed it.
4. **Addresses and identifiers are unique**, checked by the build itself: one page per address, one section per anchor, one article per slug.
5. **The parity check refuses empty texts and wrong types**, not only missing keys.
6. **Imports arrive only through a pull request and the Validate check** ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)), with their own credentials when they run in a workflow. No importer writes to `main` or to the published site.
7. **Each rule is proven by a planted defect.** Stage B of the roadmap keeps a list of defects, each a small edit that must make a test fail, and a script that plants them one by one, `ci/defects.py`. A rule whose defect is not caught is not a rule yet.

What the tests cannot judge, they do not pretend to: whether a text is true, fair to the people it names, or well written stays with the owner's reading of the pull request.

## Alternatives considered

- **Trust the importer: sanitize at import time.** Each importer would clean what it brings in. But there would be one gate per source, each written again, and content that changed later, by hand or by another tool, would skip it. The build sees everything, whatever its source.
- **Repair instead of refusing**: drop the phone number, fill the missing language with English. The page would then differ from the pull request, and a repair hides the problem from the person who could fix it at the source.
- **A hosted scanning service** for personal data. It would send the content to a third party before publication ([ADR 4](0004-no-third-party-resources-and-no-analytics.md)), and add a service and a credential ([ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)) for what a few regular expressions, tested against samples, do well enough.
- **Keep relying on review.** It worked while the owner wrote every line. A machine-made diff is precisely the one that is approved without being read.

## Consequences

- The tests grow: refusals tested one by one, the detector with tables of samples that it must and must not catch, the portfolio's content checked on the page, a test site with forged content. They still run in the pipeline's current steps.
- An import can be refused for a reason the owner did not foresee, such as a date that the detector takes for a phone number. The fix is in the content or in the detector's samples, in a pull request, never in an exception for one file.
- `ci/defects.py` runs by hand, not in the pipeline: each defect needs a full build. A fast test, in every pull request, checks that each defect can still be planted, so a template change that would make one silently inapplicable fails where it happens.
- Revisit this record if the site accepts content from people other than the owner, such as comments or contributions, which would need more than a detector.
