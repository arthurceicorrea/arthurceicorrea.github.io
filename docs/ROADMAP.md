# Roadmap

This site is a continuous project, with no final stage. All work comes in through this roadmap: an idea is written down, goes through triage and, if accepted, becomes a stage with an exit criterion, carried out in pull requests. Small fixes that change no rule and no architecture (a typo, a broken link, a Dependabot update) go straight to a pull request. The reasoning is in [ADR 13](adr/0013-an-open-roadmap-instead-of-a-finite-plan.md); the history of stages 0 to 15, done under the previous plan, is in [`PLAN.md`](PLAN.md).

## How an idea becomes work

1. **Capture.** The idea goes in as one line in the [Capture](#capture) section: the date, the idea in one sentence, and where it came from (a conversation, a pull request, something noticed in the middle of a task). Nothing is discussed or built there; writing it down only makes sure the idea is not lost and the task at hand does not change scope. If the idea comes up in the middle of a task, the line goes in a commit of its own on that task's branch, and the pull request description says so.
2. **Triage.** Arthur decides what happens to each captured idea, preferably when choosing the next stage. There are four outcomes:
   - **dropped**: it moves to [Dropped](#dropped), with the reason;
   - **on hold**: it moves to [On hold](#on-hold), with the trigger that would bring it back;
   - **added to a stage** already in the queue;
   - **a new stage** in the queue.

   Triage applies the proportionality test of [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md): there is a concrete trigger today, the idea fits the current base, its cost and upkeep are within what one person can carry, the site's rules still hold, the site keeps working if the new piece fails, and a smaller alternative was compared.
3. **Decision record (ADR).** If the idea touches the architecture or a rule (those in [`CLAUDE.md`](../CLAUDE.md) or in an ADR), the ADR is written and accepted before the code, in a pull request of its own or in the stage's first one. The ADR is what explains why the rule changed.
4. **Stage.** In the [Queue](#queue), each stage has a goal, what changes, and an **exit criterion** that can be checked. The details (what is out of scope, the tests, what Arthur needs to understand) are written here when the stage is opened, not before, because what is learned in one stage changes the next.
5. **Pull requests.** A stage ships in one or more pull requests, one per change, with the **Validate** check green ([ADR 6](adr/0006-one-pull-request-per-change-with-required-pipeline.md), [ADR 15](adr/0015-english-throughout-the-repository.md)). The pull request that meets the exit criterion moves the stage to [Done](#done), with the pull request numbers.

One stage is in progress at a time. The order of the queue is Arthur's, and changes at triage.

## Capture

Ideas not yet triaged, one per line: date, idea, origin.

- 2026-12-03: say on each article page and in the feed (Atom `<rights>`) that the article is under CC BY 4.0, since the licence now covers the articles. From stage A, item 6.
- 2026-12-03: drop the W3C validator's filter for `interpolate-size` and `allow-discrete` from the pipeline, the `Makefile` and `make.ps1`; vnu 26.11.28 no longer reports them. From stage A, noticed while running the validator on Windows.
- 2026-12-10: in `infra/README.md`, load the credentials for `terraform plan` and `apply` with `op read` from 1Password instead of pasting them into `Read-Host`. From the credential rotation, where the local checks already did so.
- 2026-12-11: an SSH key kept in 1Password (its SSH agent) for git over SSH and for signing commits, instead of HTTPS with an OAuth token. From the credential rotation, suggested by 1Password when adding a key on GitHub.
- 2026-12-11: a stage that changes the tests reruns `python ci/defects.py` and puts its output in the pull request, so a test weakened along the way shows up as a missed defect. From stage B, PR 5, where the run is done by hand once.

## Queue

In progress: B.

Stages A to D come from the project review of 2026-12-01, which recommended reforming the current base rather than starting over, and follow Arthur's priorities: first what unblocks the ideas, then publishing from Obsidian, then projects from GitHub. Stage E gathers stages 16 to 20 of the previous plan and the aesthetic adjustments; it can be done after A, in any order, interleaved with the others.

### B. A safety net for content not written by hand

**Goal:** before the site takes in texts and data by import, the tests catch what today only human review catches.

**What changes**
1. Build and content rules: a broader personal-data detector (phone numbers in more formats), applied to the whole HTML and to the feed; `tests/published.txt` may only grow relative to the one on `main`; a test for each build refusal that has none today; address and identifier collisions refused by the build itself; the parity check between languages refuses empty text and a wrong type.
2. Tests: negative cases for the parity check (an item that disappears in one language must be caught); the portfolio content (projects, education, skills, dates written out) checked on the page, not only in the CV; visible focus and the "Skip to content" link tested; a test site with forged content, to exercise the rules that depend on the amount of content, such as the limit of three articles on the home page.
3. The ADRs before the code: content that comes from outside (the security model stops assuming that Arthur writes everything); the revision of [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md) for the Obsidian workflow; the build split into modules, in place of ADR 11's 800-line trigger.

**Exit criterion:** a list of deliberately planted defects, written in the stage itself, is caught in full by the tests. At a minimum it includes: a parity check that never reports anything missing; the home page with two articles instead of three; a project without its summary; a project without Arthur's role; Italian dates in the English format; the page without the "Skip to content" link; focus without an outline; the portfolio showing only two projects.

**The planted defects**, written when the stage was opened, on 2026-12-11 ([ADR 16](adr/0016-content-that-comes-from-outside.md)). Each is one small edit that must make at least one test fail. The first eight are the minimum above; the other nine prove the rules this stage adds.

| # | Defect | The edit |
|---|---|---|
| 1 | The parity check never reports anything missing | `missing()` returns an empty list |
| 2 | The home page with two articles instead of three | `HOME_ARTICLES = 2` |
| 3 | A project without its summary | the summary taken out of `src/page.html` |
| 4 | A project without Arthur's role | the role taken out of `src/page.html` |
| 5 | Italian dates in the English format | `format = "{month} {day}, {year}"` in `it.toml` |
| 6 | The page without the "Skip to content" link | the link taken out of `src/layout.html` |
| 7 | Focus without an outline | `outline: none` in `:focus-visible` |
| 8 | The portfolio showing only two projects | the projects' loop cut at two |
| 9 | An empty text in one language | a text set to `""` in `it.toml` |
| 10 | A wrong type in one language | a list written as text in `it.toml` |
| 11 | A phone number in an article, in a format the old check missed | international, landline, separated by spaces |
| 12 | A phone number outside the page's text | in a description in the `<head>`, and a `tel:` link |
| 13 | A published address removed | an article and its line in `tests/published.txt` deleted together |
| 14 | Two pages at one address | `[privacy] path = "articoli"` in `it.toml` |
| 15 | Two sections with one anchor | the skills section's `id` set to the projects' |
| 16 | The "Skip to content" link to a target that does not exist | `href="#main"` |
| 17 | An education entry missing from the page | the education loop cut at one |

`ci/defects.py` keeps this table as code and plants the defects one at a time, in a temporary copy, reporting each as caught or missed. It runs by hand, not in the pipeline, since each defect needs a full build; a fast test in every pull request checks that each defect can still be planted, so a template change that would make one silently inapplicable fails in the pull request that made it.

### C. Articles and research from Obsidian

**Goal:** Arthur writes in Obsidian and publishes with one command and one pull request, without creating files in the repository by hand. Research goes into the same collection as the articles, under the same rules.

**What changes**
1. Articles as a collection: a YAML header, the way Obsidian writes it; `slug` as a field, no longer the file name; the fields `kind` (article or research), `category`, `tags` and `publish` ([ADR 17](adr/0017-articles-and-research-written-in-obsidian.md)); the build split by responsibility as it grows.
2. The body: footnotes, code highlighting and images with mandatory alternative text; *wikilinks* converted into links, and the rest of Obsidian's own syntax refused with file and line; the body tests adjusted for this; the two current articles migrated without changing address.
3. The body components (tables, figures, notes, code) and the category label, within the tokens and the typographic rule of [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md); the recipe for the fonts, which today are subsets with no record of how they were made.
4. The importer, `ci/obsidian.py`, which reads only one publishing folder, ignores every note without `publish: true`, runs the text through the personal-data detector and opens the pull request; in `CLAUDE.md`, a section on the summaries and translations done while writing.

**Exit criterion:** a text written in Obsidian goes live only through the command and the pull request, with no file created by hand; and a test proves that a note without `publish: true`, in the same folder, stays out.

### D. Projects from GitHub

**Goal:** the home page shows the repositories pinned on the GitHub profile, and a new page lists Arthur's own projects and contributions, with no manual entry.

**What changes**
1. Before the new page: the tests organized by page type, in a table, instead of copied families; axe, Lighthouse and the monitoring reading the list of pages from `sitemap.xml`.
2. The project model: the data that does not change with the language, identified by the repository, and the translated texts, by the same identifier; the curation (Arthur's role, section, duplicates, what to hide); the person's data out of the shared frame.
3. A GitHub App and auto-merge, with the ADR on automations. The `main` ruleset stays as it is ([ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)).
4. A daily workflow writes a snapshot of the GitHub data to the repository and opens a pull request; the build still runs without network and without a token. The allowed links and the CV's projects come from the snapshot and the curation.
5. The projects page, with sections for own projects and for contributions, the compact variant of a project and the labels; the mobile table of contents revised.
6. Skills linked to their evidence: each group of skills says where it was used, with a link to the project, taken from the same project data. Added at the triage of 2026-12-03.

**Exit criterion:** pinning or unpinning a repository on the profile reaches the site the next day, with no intervention; the projects page has the same test coverage as the others, through the page-type table; and every group of skills that was used in a project links to it, with no link made up for a group that has none.

### E. The previous plan and the aesthetics

**Goal:** finish what the previous plan left written but not done, and the aesthetic adjustments. Can be done after A, in any order.

**What changes**
1. Stage 16 of [`PLAN.md`](PLAN.md) (the privacy page text), as written, deciding along with it two Cloudflare settings outside Terraform that affect what the page promises: the 4-hour browser cache and Network Error Logging.
2. Stages 17 (the `/cv` shortcut) and 18 (format and size on download links), as written.
3. Stage 19 (preview images generated by the build), **rewritten before it is done**: previews in the style of ADR 9, and one per article.
4. Stage 20 (positioning in the site's text): **blocked**, see below.
5. The page hierarchy on mobile; the measure of the text pages (characters per line); the 404 page within the typographic rule, reusing the base; ADR 9 revised on these points.

**Exit criterion:** for 16 to 18, each stage's own in `PLAN.md`; for 19 and 20, whatever is written when they are rewritten; for item 5, whatever is written when the stage is opened.

### Blocked: stage 20, the positioning

Stage 20 of [`PLAN.md`](PLAN.md), approved on 2026-11-30, presents Arthur along the axis "DevSecOps, application security and applied AI", in that order. On 2026-12-01, Arthur said they are looking for internships in data and AI. The two do not say the same thing, and the choice is Arthur's alone.

It is unblocked when Arthur decides the axis. If the axis changes, stage 20 is rewritten before it is done, and stage 19 generates the previews with the new text.

## On hold

Ideas accepted at triage, but with no trigger today. Each goes back to the queue when its trigger is met.

- **A private repository for drafts**, synced from Obsidian, with the same importer running in a workflow. Trigger: Arthur wanting to publish without the computer.
- **Formulas** (in MathML, generated by the build) **and diagrams.** Trigger: the first text that uses them. Diagrams with Mermaid only with an ADR, because of the weight they bring.
- **AI at run time** (an assistant or search on the site). Triggers and conditions in [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
- **Minor pipeline, edge and test adjustments**, made when the file is touched for another reason: drift detection for the Cloudflare configuration; a lighter Lighthouse in the pipeline and a preview of the built site; versions pinned where they still are not (runner, Chrome, Python and Node series), hashes on the Python dependencies and a cooldown period in Dependabot; Dependabot also watching the runtime versions; the W3C validator without the installer that downloads Java; a CAA record, origin isolation and a narrower `connect-src`; small repetitions and naming drift in the tools; tests that compare markup as text; tests for the pipeline tools themselves.

## Dropped

Ideas turned down at triage, one per line: date, idea, reason. None so far.

## Done

- Stages 0 to 15: the site's redesign, from 2026-11-16 to 2026-11-30, recorded in [`PLAN.md`](PLAN.md).
- Stage A, a working base, on 2026-12-03: the Dependabot updates (#35, #36); development on Windows (`.gitattributes`, `make.ps1`, Lighthouse only in the pipeline, the sitemap test fixed); the pipeline on Python 3.14 and Node 26; tokens off the disk, separate concurrency groups, each secret in its own step, the Terraform plan with credentials only on `main` ([ADR 14](adr/0014-terraform-plan-with-credentials-only-on-main.md)) and a dependency audit; Ruff; and the licences, MIT for the code and CC BY 4.0 for the articles (#43). Exit criterion met: `make.ps1` setup, lint, build and test pass on Arthur's Windows machine, with Java 17 or later given by `-Java`.
- Stage F, English throughout the repository, on 2026-12-10 (#51): everything in the repository in English but the site's content in Portuguese, Spanish and Italian ([ADR 15](adr/0015-english-throughout-the-repository.md)), including the job and workflow names, the `content` and `top` ids, the Terraform names and `PLAN.md`; the ruleset now requires **Validate**. Exit criterion met: the search for Portuguese finds only content and proper names, `_site/` differs only in the comments that reach the assets and the renamed ids, and the tests pass.
