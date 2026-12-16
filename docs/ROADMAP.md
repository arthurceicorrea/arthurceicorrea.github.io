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

None right now.

## Queue

In progress: none. Next: D, chosen on 2026-12-16 and not opened yet.

Stages A to D come from the project review of 2026-12-01, which recommended reforming the current base rather than starting over, and follow Arthur's priorities: first what unblocks the ideas, then publishing from Obsidian, then projects from GitHub. Stage E gathers stages 16 to 20 of the previous plan and the aesthetic adjustments; it can be done after A, in any order, interleaved with the others.

### Small pull requests, before the code of stage D

With no stage, from the triage of 2026-12-16: one pull request each, in any order and one at a time, since they change the same test files. Each new refusal has its test and its row there, and each pull request that changes the tests reruns `python ci/defects.py` and puts its output in the description.

- **Tests.** Rows and cases that are missing, and cases that are weak:
  - a row in `ci/defects.py` for two refusals added in stage C, both in `ci/header.py`: a header that is not a table of fields, and the items of `tags` checked one by one;
  - a row for the HTML of an article, which comes out escaped (`'html': False`, in `ci/parser.py`): an escape and not a refusal, with a test and no row;
  - the case "no header" of `test_build_refuses_a_bad_article`, which asks the message only for the word "header"; the message of the next refusal has it too, so the case passes with the first refusal taken out;
  - `«#tag»` and `¿#tag?`, checked in Obsidian on 2026-12-14 and accepted by the build, with no case in `TEXT_NOT_SYNTAX`, in `tests/test_content.py`;
  - `test_message_about_a_mark_says_how_to_write_it_as_text_where_it_is`, which hands `refusal()` a file and a text that already has a header: the article is read with two, the second as text, and the line in the message is wrong without the test noticing;
  - a straight apostrophe in a summary (`dell'importatore`), which passes the build and fails `test_list_shows_each_article_with_the_summary_of_its_language`: the page writes `&#39;`, and the test escapes only the `&`.
- **The header and the messages.** What the build reads short, or explains badly:
  - a text of the header over two lines whose second line starts with `#` (`title: The` and, under it, `  #1 mistake`), published as "The". It becomes a refusal, so the sentence of [`CLAUDE.md`](../CLAUDE.md) on comments in the header changes with it;
  - the advice, in an alternative text, to write `\[^1]` for a footnote cited and not defined, and `\[\[` for a link between notes that could not be read: the build refuses the first, and the second when a `]` without a backslash comes after it, since that `]` closes the text of the image. The message asks for a backslash before each bracket;
  - a day that does not exist (`date: 2026-02-30`), which stops the build with a traceback (`ValueError`, from PyYAML) instead of a message with the file and the field;
  - the docstring of `ci/obsidian_syntax.py`, which says that the importer "is to use this same module": the importer exists, does not import it, and runs the build of `main`, which does.
- **The phone detector.** The comment over `SEP`, in `ci/personal_data.py`, says that the separators of a phone number may come several in a row, and the patterns take one, except after an area code in parentheses: `11 91234 - 5678` is not found. With its samples.

### D. Projects from GitHub

**Goal:** the home page shows the repositories pinned on the GitHub profile, and a new page lists Arthur's own projects and contributions, with no manual entry.

**What changes**
1. Before the new page: the tests organized by page type, in a table, instead of copied families; axe, Lighthouse and the monitoring reading the list of pages from `sitemap.xml`.
2. The project model: the data that does not change with the language, identified by the repository, and the translated texts, by the same identifier; the curation (Arthur's role, section, duplicates, what to hide); the person's data out of the shared frame.
3. A GitHub App and auto-merge, with the ADR on automations. The `main` ruleset stays as it is ([ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)).
4. A daily workflow writes a snapshot of the GitHub data to the repository and opens a pull request; the build still runs without network and without a token. The allowed links and the CV's projects come from the snapshot and the curation.
5. The projects page, with sections for own projects and for contributions, the compact variant of a project and the labels; the mobile table of contents revised.
6. Skills linked to their evidence: each group of skills says where it was used, with a link to the project, taken from the same project data. Added at the triage of 2026-12-03.
7. The ADR index says when a record is revised in place and marked "revised", as ADRs 2 and 18 are, and not only that a decision that changes gets a new record. With the first ADR the stage writes. Added at the triage of 2026-12-16.
8. The W3C validator also reads the forged site, since it reads only `_site/`, where no page has a figure, a footnote or a block of code; run by hand on the forged site on 2026-12-15, it found no error. Added at the triage of 2026-12-16.

**Exit criterion:** pinning or unpinning a repository on the profile reaches the site the next day, with no intervention; the projects page has the same test coverage as the others, through the page-type table; and every group of skills that was used in a project links to it, with no link made up for a group that has none.

### E. The previous plan and the aesthetics

**Goal:** finish what the previous plan left written but not done, and the aesthetic adjustments. Can be done after A, in any order.

**What changes**
1. Stage 16 of [`PLAN.md`](PLAN.md) (the privacy page text), as written, deciding along with it two Cloudflare settings outside Terraform that affect what the page promises: the 4-hour browser cache and Network Error Logging. And naming Creative Commons: the page says that the rules of LinkedIn and GitHub apply after a link to them (`closing`, in `[privacy]`), and each article's page now links to Creative Commons too. Added at the triage of 2026-12-16.
2. Stages 17 (the `/cv` shortcut) and 18 (format and size on download links), as written.
3. Stage 19 (preview images generated by the build), **rewritten before it is done**: previews in the style of ADR 9, and one per article.
4. Stage 20 (positioning in the site's text): **blocked**, see below.
5. The page hierarchy on mobile; the measure of the text pages (characters per line); the 404 page within the typographic rule, reusing the base; ADR 9 revised on these points. And, in print, a subheading kept with the paragraph under it: *From Purism to Prudence*, on A4 with margins of 15 mm, ends its third page with "Prudence, not enthusiasm or refusal" alone, since the stylesheet keeps a heading only with a block of code or an image. Added at the triage of 2026-12-16.

**Exit criterion:** for 16 to 18, each stage's own in `PLAN.md`; for 19 and 20, whatever is written when they are rewritten; for item 5, whatever is written when the stage is opened.

### Blocked: stage 20, the positioning

Stage 20 of [`PLAN.md`](PLAN.md), approved on 2026-11-30, presents Arthur along the axis "DevSecOps, application security and applied AI", in that order. On 2026-12-01, Arthur said they are looking for internships in data and AI. The two do not say the same thing, and the choice is Arthur's alone.

It is unblocked when Arthur decides the axis. If the axis changes, stage 20 is rewritten before it is done, and stage 19 generates the previews with the new text.

## On hold

Ideas accepted at triage, but with no trigger today. Each goes back to the queue when its trigger is met.

- **A private repository for drafts**, synced from Obsidian, with the same importer running in a workflow. Trigger: Arthur wanting to publish without the computer.
- **Formulas** (in MathML, generated by the build) **and diagrams.** Trigger: the first text that uses them. Diagrams with Mermaid only with an ADR, because of the weight they bring.
- **Tables** in the body of an article. Trigger: the first text that needs one. Then [ADR 17](adr/0017-articles-and-research-written-in-obsidian.md), which lists none among what the body has, is amended before the code; and a row with more cells than the header is refused, since the parser drops the excess without a word. From the triage of 2026-12-14.
- **A package for the build**, `ci/build/` with an `__init__.py`. Trigger: an import between the modules of `ci/`, or from the tests, that the flat folder cannot serve. [ADR 18](adr/0018-the-build-split-into-modules.md) said, among the alternatives it set aside, that a package is worth it "when there are more modules than this table", which lists five; the build has had six besides `build.py` since pull request 2 of stage C, and no problem came of it ([ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)). A count of modules says no more than the count of lines that ADR 18 replaced. That sentence of ADR 18 was reworded to this trigger on 2026-12-14, in a pull request of its own (#66), and the record is marked as revised on that date; its table needed no change, since the ADR says it is not a fixed list. From the triage of 2026-12-14.
- **An SSH key kept in 1Password** (its SSH agent), for git over SSH and for signing commits, instead of HTTPS with an OAuth token. Trigger: Arthur wanting signed commits.
- **Characters before a `#` that nobody checked in Obsidian.** The build takes for a character of a tag every character that is not white space, ASCII punctuation, U+2000 to U+206F or U+2E00 to U+2E7F (`OF_A_TAG`, in `ci/obsidian_syntax.py`), so a `#` right after `·`, `（`, `：` or `「` is accepted as text; and the seven of `NO_TAG_AFTER`, checked in the body, are accepted unchecked in the title and in an alternative text, as in `![a chart (#devops)](figure.png)`. Trigger: the next time something is checked in Obsidian, or a note that has one of them, seen in the difference the importer shows before the yes, since the build accepts them without a word. From the triage of 2026-12-16.
- **`ci/compare_screens.py` and a pixel that differs at random.** It rests on the same Chrome giving the same PNG; on `/en/articles/from-purism-to-prudence/` at 1440 px, which it does not open, two captures of one build sometimes differ in one pixel, by one level of 255. Trigger: the first comparison that reports it. From the triage of 2026-12-16.
- **The size of `ci/obsidian.py`**, a little over 500 lines, some 60 of them its docstring, where [ADR 18](adr/0018-the-build-split-into-modules.md) splits a module of the build at about 400, or when it does two things a reader would name separately. Trigger: the next change to the importer. Then the part that opens the pull request leaves it, or ADR 18 says that it is about the build alone. From the triage of 2026-12-16.
- **AI at run time** (an assistant or search on the site). Triggers and conditions in [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
- **Minor pipeline, edge and test adjustments**, made when the file is touched for another reason: drift detection for the Cloudflare configuration; a lighter Lighthouse in the pipeline and a preview of the built site; versions pinned where they still are not (runner, Chrome, Python and Node series), hashes on the Python dependencies and a cooldown period in Dependabot; Dependabot also watching the runtime versions; the W3C validator without the installer that downloads Java; a CAA record, origin isolation and a narrower `connect-src`; small repetitions and naming drift in the tools; tests that compare markup as text; tests for the pipeline tools themselves.

## Dropped

Ideas turned down at triage, one per line: date, idea, reason. None so far.

## Done

- Stages 0 to 15: the site's redesign, from 2026-11-16 to 2026-11-30, recorded in [`PLAN.md`](PLAN.md).
- Stage A, a working base, on 2026-12-03: the Dependabot updates (#35, #36); development on Windows (`.gitattributes`, `make.ps1`, Lighthouse only in the pipeline, the sitemap test fixed); the pipeline on Python 3.14 and Node 26; tokens off the disk, separate concurrency groups, each secret in its own step, the Terraform plan with credentials only on `main` ([ADR 14](adr/0014-terraform-plan-with-credentials-only-on-main.md)) and a dependency audit; Ruff; and the licences, MIT for the code and CC BY 4.0 for the articles (#43). Exit criterion met: `make.ps1` setup, lint, build and test pass on Arthur's Windows machine, with Java 17 or later given by `-Java`.
- Stage F, English throughout the repository, on 2026-12-10 (#51): everything in the repository in English but the site's content in Portuguese, Spanish and Italian ([ADR 15](adr/0015-english-throughout-the-repository.md)), including the job and workflow names, the `content` and `top` ids, the Terraform names and `PLAN.md`; the ruleset now requires **Validate**. Exit criterion met: the search for Portuguese finds only content and proper names, `_site/` differs only in the comments that reach the assets and the renamed ids, and the tests pass.
- Stage B, a safety net for content not written by hand, on 2026-12-11 (#54, #55, #56, #57, #58): ADRs 16, 17 and 18 (content from outside as untrusted input, articles written in Obsidian, the build split into modules); `ci/content.py`, whose parity check refuses empty texts and wrong types, and which refuses two pages at one address and two sections with one anchor, each refusal tested; a phone detector with more formats over every published file, and `tests/published.txt` that may only grow compared with `main`'s; the portfolio, the dates written out per language, the "Skip to content" link and visible focus checked on the page and in the browser; the build taking its folders as arguments, and a site with four forged articles (`tests/test_forged.py`). Exit criterion met: the 17 planted defects written in the stage, kept as code in `ci/defects.py` (20 rows, defects 11 and 12 split by format and place), are all caught by the tests, as the run pasted in #58 shows; a test in every pull request checks that each can still be planted.
- Stage C, articles and research from Obsidian, on 2026-12-16 (#59, #62, #63, #64, #69, #70, #71, #72, #73, #75, #76, #78, #79, #80, #81; its pull requests 1 to 6, as [Capture](#capture) cites them, are #62, #63, #75, #76, #78 with #79, and #80 with #81, and the small ones, A to D, are #70, #71, #72 with #73, and #69): articles and research in one collection, with a YAML header and the address in its `slug`; footnotes, highlighted code, images and links between notes in the body, and the rest of Obsidian's syntax refused with the file and the line ([ADR 17](adr/0017-articles-and-research-written-in-obsidian.md), which also has what was checked in Obsidian); the look of the body and the labels of the kind and the category ([ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md)); the licence on each article's page and in the feed; the recipe of the fonts (`ci/fonts.py`); and the importer, `ci/obsidian.py`, whose use is in the [README](../README.md#publishing-an-article). Exit criterion met: read from the vault, the two published articles came out the same as the repository's, so the importer had nothing to change; a revision written in Obsidian went live through the command and #80, with no file created or edited by hand and no address changed; and `test_note_without_publish_true_stays_out`, in `tests/test_obsidian.py`, proves that a note without `publish: true`, in the same folder, stays out.
