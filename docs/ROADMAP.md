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

In progress: H, opened on 2026-12-18.

Stages A to D come from the project review of 2026-12-01, which recommended reforming the current base rather than starting over, and follow Arthur's priorities: first what unblocks the ideas, then publishing from Obsidian, then projects from GitHub. Stage E gathers stages 16 to 20 of the previous plan and the aesthetic adjustments; it can be done after A, in any order, interleaved with the others. Stages G and H come from the triage of 2026-12-18.

### Small pull requests, before the code of stage H

With no stage, from the triage of 2026-12-18: one pull request each, in any order and one at a time.

- **The phone detector.** Two ways of writing a Brazilian phone number that `ci/personal_data.py` does not find: the area code with its zero, `(011) 3123-4567`, and an en dash or a non-breaking hyphen between the halves, where the separators are spaces, dots and `-` only. With their samples, and a range of years or pages written with an en dash among the samples that must not be found. Captured on 2026-12-17, from the small pull request "The phone detector".
- **The print of the project details.** The height of a project's details moves for 0.3 s when the visitor has not asked for less motion (`::details-content`, in `src/css/components.css`), and the print rules do not turn that off: a page switched to print after it loads, in Chrome or Edge, shows the details of the projects that were rendered with no height for about 0.15 s. The pull request first checks whether a real print, with `src/js/page.js` opening the details just before it, catches them on the way, and only if it does turns the movement off in print. Captured on 2026-12-17, from pull request 4 of stage D.
- **The skills text.** The skills do not name what this site's repository shows of Arthur's work: accessibility (WCAG 2.2 AA, checked with axe), web security (a strict Content Security Policy, the security headers, TLS 1.2 at least, no third-party resources) and Terraform, for Cloudflare. Arthur reviews the skills text with these, in the four languages; the links of this site's project stay those decided in pull request 5 of stage D, to the groups whose items its role names. Captured on 2026-12-18, from that pull request.
- **A checker of workflow files.** Validate never runs the workflows it checks, so a workflow file that GitHub refuses when it starts is found only by its first run on `main`, as `.github/workflows/pins.yml` was (#95). The test added with that fix checks the contexts of the places GitHub reads before a job starts, and nothing else GitHub checks in a workflow file. The pull request compares a checker of workflow files, pinned to an exact version, with that test, and keeps what finds what the other does not. Captured on 2026-12-18, from the fix of #92.

### H. CodeQL alerts that stop a merge

**Goal:** no CodeQL alert reaches `main` without someone deciding it, and the security settings kept outside the repository are written down, so that one turned off is noticed.

**What changes**
1. A decision record, the 20th, that amends [ADR 6](adr/0006-one-pull-request-per-change-with-required-pipeline.md): the `Protect main` ruleset also requires the results of code scanning, and says which alerts stop a merge and what a pull request with one does (the code fixed, or the alert dismissed on GitHub by Arthur, with its reason). It writes down the settings kept outside the repository, which no record has: code scanning in GitHub's default setup (Actions, JavaScript and Python, weekly and on every pull request), secret scanning, push protection and Dependabot's security updates; and how one turned off is noticed, comparing a check in a workflow with a list read at each triage.
2. The two alerts open on `main` since 2026-12-10, both at line 73 of `src/js/language.js`: `js/client-side-unvalidated-url-redirection` (#7) and `js/xss-through-dom` (#8), looked into and resolved.
3. The weekly run, which waits only for **Validate** before the App merges the list's pull request (`may-merge`, in `ci/weekly_pins.py`, and `.github/workflows/pins.yml`), waits for what the ruleset requires once this stage is done.
4. The rule turned on in the ruleset, by Arthur.

**Exit criterion**
- Alerts #7 and #8 are closed: fixed, or dismissed with a reason that Arthur wrote.
- A draft pull request that plants an alert cannot be merged, and is closed without merging.
- With the rule on, a run of the weekly workflow started by hand merges a list's pull request by itself, or, with no change of the pins, ends without failing.
- The settings kept outside the repository are in the record, with the way one turned off is noticed.

The details below were written when the stage was opened, on 2026-12-18. That day the ruleset required only **Validate**, and four alerts had reached `main` before stage 15 of [`PLAN.md`](PLAN.md) and two since.

**Out of scope**
- CodeQL's advanced setup, a workflow file of its own, unless the record finds that the default setup cannot serve.
- Other scanners, and Dependabot's alerts stopping a merge.
- Any GitHub setting changed by Claude: Arthur changes every one, the ruleset included.
- The drift detection for the Cloudflare configuration and signed commits ([On hold](#on-hold)).

**The pull requests, in order**, after the [small ones](#small-pull-requests-before-the-code-of-stage-h)
1. **The decision record**, the 20th, accepted before the code, with the ADR index and, if the rule becomes one of [`CLAUDE.md`](../CLAUDE.md)'s, its line there. Checked in GitHub's documentation and written in it: whether the ruleset's rule for code scanning works with the default setup; whether it stops only the alerts that a pull request adds, so that #7 and #8 need a pull request of their own; and whether CodeQL runs on a pull request opened by the App that changes only `src/pins.toml`.
2. **Alerts #7 and #8.** Whether either is real; the fix in `src/js/language.js`, or the reason for dismissing it, which Arthur writes on GitHub.
3. **The weekly run** waits for the result of code scanning as well as **Validate**, before the rule is turned on, so that Monday's run does not break.
4. **The round trip.** Arthur turns the rule on; the planted draft is stopped and closed; a run of the weekly workflow by hand; the stage moves to Done.

**The tests**
- Pull request 2: a case in `tests/test_browser.py` for the home page sending a visitor to their language with a fragment that carries markup, which stays a fragment and runs nothing, next to the cases of the language that are there.
- Pull request 3: cases in `tests/test_weekly_pins.py` with forged results of the checks, the one of code scanning missing, pending, failed and green.
- A new refusal of the build, if there is one, has its test and its row in `ci/defects.py`.

**What Arthur needs to understand**
- A rule for code scanning stops the alerts that a pull request adds, not those already on `main`: that is why #7 and #8 have a pull request of their own, if the documentation confirms it.
- Every pull request, Dependabot's and the App's included, waits for CodeQL as well as for **Validate**; how much longer is measured in pull request 3.
- Dismissing an alert as a false positive is Arthur's act, on GitHub, with its reason; Claude may propose the reason, never dismiss it.
- The settings are under Settings → Code security, outside git: no difference in a pull request shows one turned off, which is why the record says how it is noticed.
- Code scanning costs nothing on a public repository, and the stage adds no secret.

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

### G. The GitHub profile's README, generated by the build

**Goal:** the README of the GitHub profile, in the repository `arthurceicorrea/arthurceicorrea`, follows the site's texts and pins, as the CVs do ([ADR 8](adr/0008-cvs-printed-by-the-build-in-a-legible-typeface.md)), instead of being written by hand. LinkedIn stays by hand. On 2026-12-18 the README, written by hand, linked SellOut EasyTrack to an address that answers 404, described four projects where the profile pins two, and said "DevSecOps" where the site says "DevOps, applied AI and security".

**What changes**
1. A decision record, the 21st, accepted before the code: what is new is the site and another repository working together. The profile's repository fetching a file the site publishes needs no new secret here; the site writing there needs a credential that can write to another repository ([ADR 14](adr/0014-terraform-plan-with-credentials-only-on-main.md)). The record chooses one.
2. The build writes the README from the language files and `src/pins.toml`.
3. The profile's repository takes it with no file edited by hand there. How the README words the positioning follows stage 20, once Arthur decides the axis.

**Exit criterion:** a change of the pins, or of a project's text, reaches the profile's README with no file edited by hand in the profile's repository.

From the triage of 2026-12-18; captured that day, in a conversation about the README of the profile.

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
- **The tests organized by page type**, in a table, instead of copied families; and the person's data out of the shared frame, `src/layout.html`. Trigger: the next new kind of page. Both were in stage D for the projects page, which it no longer has. From the opening of stage D, on 2026-12-16.
- **Claude starting by itself** when a repository without texts is pinned, instead of Arthur pasting the request from the notice. Trigger: new pins so frequent that pasting it is a chore. From the opening of stage D, on 2026-12-16.
- **An inline footnote in an alternative text, with one `]` too few.** `![a chart ^[b](figure-one.png)` is published as text, `![a chart` and the number of the footnote, since the parser reads `^[b]` as the note and no image is left. If the file is beside the note, the build refuses it as an image that no article shows; if it is not, nothing says so. Trigger: a note that has one, seen in the difference the importer shows before the yes, or in the build's refusal of the image. From the triage of 2026-12-18; captured on 2026-12-16, from the small pull request "The header and the messages".
- **The notice of a pin closed before the list's pull request merges.** The weekly run closes a notice in the same run that opens the pull request of the list (`decide`, in `ci/weekly_pins.py`, and the order of the steps in `.github/workflows/pins.yml`): a pull request left open, red or behind `main`, has its notice already closed, and the project is still off the site. Trigger: a project waiting off the site with its notice closed; then the notice closes only after the merge. From the triage of 2026-12-18; captured that day, from pull request 7 of stage D.
- **AI at run time** (an assistant or search on the site). Triggers and conditions in [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
- **Minor pipeline, edge and test adjustments**, made when the file is touched for another reason: drift detection for the Cloudflare configuration; a lighter Lighthouse in the pipeline and a preview of the built site; versions pinned where they still are not (runner, Chrome, Python and Node series), hashes on the Python dependencies and a cooldown period in Dependabot; Dependabot also watching the runtime versions; the W3C validator without the installer that downloads Java; a CAA record, origin isolation and a narrower `connect-src`; small repetitions and naming drift in the tools; tests that compare markup as text; tests for the pipeline tools themselves.

## Dropped

Ideas turned down at triage, one per line: date, idea, reason.

- 2026-12-16: a page for Arthur's projects and contributions, which stage D had. GitHub already keeps them, and the home page links to the profile.
- 2026-12-16: axe, Lighthouse and the monitoring reading the list of pages from `sitemap.xml`, which stage D had. A page that left the sitemap would no longer be checked by any of them, and `404.html`, the `?lang=` addresses and the `/cv/` of stage 17 are not in it. The independent list is `PAGES`, in `tests/helpers.py`, written by hand.

## Done

- Stages 0 to 15: the site's redesign, from 2026-11-16 to 2026-11-30, recorded in [`PLAN.md`](PLAN.md).
- Stage A, a working base, on 2026-12-03: the Dependabot updates (#35, #36); development on Windows (`.gitattributes`, `make.ps1`, Lighthouse only in the pipeline, the sitemap test fixed); the pipeline on Python 3.14 and Node 26; tokens off the disk, separate concurrency groups, each secret in its own step, the Terraform plan with credentials only on `main` ([ADR 14](adr/0014-terraform-plan-with-credentials-only-on-main.md)) and a dependency audit; Ruff; and the licences, MIT for the code and CC BY 4.0 for the articles (#43). Exit criterion met: `make.ps1` setup, lint, build and test pass on Arthur's Windows machine, with Java 17 or later given by `-Java`.
- Stage F, English throughout the repository, on 2026-12-10 (#51): everything in the repository in English but the site's content in Portuguese, Spanish and Italian ([ADR 15](adr/0015-english-throughout-the-repository.md)), including the job and workflow names, the `content` and `top` ids, the Terraform names and `PLAN.md`; the ruleset now requires **Validate**. Exit criterion met: the search for Portuguese finds only content and proper names, `_site/` differs only in the comments that reach the assets and the renamed ids, and the tests pass.
- Stage B, a safety net for content not written by hand, on 2026-12-11 (#54, #55, #56, #57, #58): ADRs 16, 17 and 18 (content from outside as untrusted input, articles written in Obsidian, the build split into modules); `ci/content.py`, whose parity check refuses empty texts and wrong types, and which refuses two pages at one address and two sections with one anchor, each refusal tested; a phone detector with more formats over every published file, and `tests/published.txt` that may only grow compared with `main`'s; the portfolio, the dates written out per language, the "Skip to content" link and visible focus checked on the page and in the browser; the build taking its folders as arguments, and a site with four forged articles (`tests/test_forged.py`). Exit criterion met: the 17 planted defects written in the stage, kept as code in `ci/defects.py` (20 rows, defects 11 and 12 split by format and place), are all caught by the tests, as the run pasted in #58 shows; a test in every pull request checks that each can still be planted.
- Stage C, articles and research from Obsidian, on 2026-12-16 (#59, #62, #63, #64, #69, #70, #71, #72, #73, #75, #76, #78, #79, #80, #81; its pull requests 1 to 6, as [Capture](#capture) cites them, are #62, #63, #75, #76, #78 with #79, and #80 with #81, and the small ones, A to D, are #70, #71, #72 with #73, and #69): articles and research in one collection, with a YAML header and the address in its `slug`; footnotes, highlighted code, images and links between notes in the body, and the rest of Obsidian's syntax refused with the file and the line ([ADR 17](adr/0017-articles-and-research-written-in-obsidian.md), which also has what was checked in Obsidian); the look of the body and the labels of the kind and the category ([ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md)); the licence on each article's page and in the feed; the recipe of the fonts (`ci/fonts.py`); and the importer, `ci/obsidian.py`, whose use is in the [README](../README.md#publishing-an-article). Exit criterion met: read from the vault, the two published articles came out the same as the repository's, so the importer had nothing to change; a revision written in Obsidian went live through the command and #80, with no file created or edited by hand and no address changed; and `test_note_without_publish_true_stays_out`, in `tests/test_obsidian.py`, proves that a note without `publish: true`, in the same folder, stays out.
- Stage D, projects from GitHub, on 2026-12-18 (#86, #87, #89, #90, #91, #92, #93, #95, #96, #98, #99, #100, #101, #102; its pull requests 1 to 7 are #86, #87, #89, #90, #91, #92 with #93, #95 and #98, and #96 with #99 to #102, and the small ones before it, #83, #84 and #85): the home page follows the repositories pinned on the GitHub profile ([ADR 19](adr/0019-projects-from-github.md)). The list of the pins is `src/pins.toml`, written only by the weekly workflow, and the texts of each project are in the language files, under its repository's address; the home page shows the first three projects and opens the others in place, the CV carries the first four, and each group of skills links to the projects where Arthur's role names one of its items. `.github/workflows/pins.yml` reads the pins every Monday and by hand with a GitHub App whose key only `main` can use, `ci/weekly_pins.py` makes every decision, and the pull request it opens merges by itself when the workflow opened it, it changes only the list and **Validate** is green. Exit criterion met: [a run started by hand](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50355197529) followed a reorder and an unpin on the profile through #96, merged by the App, and the merge started the publishing by itself; VOLTZ, pinned without texts, stayed out with one notice, #97, opened by [one run](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50378080313) and not again by [the next](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50381940261); its texts, drafted by Claude from the repository and the role Arthur confirmed, went in #99, and [the run after it](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50392837106) let it in through #100, merged by itself; unpinned, it left through #101, and [that run](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50395887938) closed #97. The words "closes #97" in the description of #99 had closed the notice when it was merged, and it was reopened, with Arthur's approval, so that a run would close it. The control and the links are checked on the forged site (#90, #91), and the control showed on the live home page while VOLTZ was the fourth pin. #95 and #98 fixed the workflow after runs on `main`: a context GitHub refuses in a job's `env`, and the merge step running on the code of a verdict that was skipped.
