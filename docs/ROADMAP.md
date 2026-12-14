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

- 2026-12-12: an image's metadata (EXIF: the place, the device, the date) is published unseen, since the image is copied as it is; refuse it in the build, or strip it in the importer. From pull request 2 of stage C.
- 2026-12-12: Markdown that is not CommonMark is published as the characters it is written with, and nothing refuses it: `~~strike~~`, a task list, a pipe table, `$math$`, an HTML tag. From pull request 2 of stage C.
- 2026-12-12: when pull request 3 of stage C turns tables on, refuse a row with more cells than the header: the parser drops the excess without a word. From pull request 2 of stage C.
- 2026-12-12: an image on the page has no width and height, so the text moves when it loads; the build could read them from the file. For pull request 3 of stage C, from pull request 2.
- 2026-12-12: the phone detector lives in `tests/helpers.py`; the importer (pull request 5 of stage C) needs it in `ci/`. From pull request 2 of stage C.
- 2026-12-12: ADR 18 says a package is worth it "when there are more modules than this table", which lists five; the build now has six besides `build.py`. From pull request 2 of stage C.
- 2026-12-12: nothing checks that every test file in `tests/` is named in the test command of the `Makefile`, of `make.ps1` and of the workflow: a new one would run here and not in the pipeline. From pull request 2 of stage C.
- 2026-12-12: the README's Decisions list stops at ADR 14 of 18, and its listing of `ci/` lacks `content.py` and `defects.py`. From pull request 2 of stage C.
- 2026-12-13: a control character written as a YAML escape in a field of the header (`title: "a\x1bb"`) is accepted, and the feed is not XML with it; the body refuses one, and the header's text fields do not. From the review of pull request 2 of stage C.
- 2026-12-13: a symbolic link in `src/articles/`, named as a note or an image, would be followed, and the file it points to published; refuse a link among the articles. From the review of pull request 2 of stage C, where it could not be run on Windows.
- 2026-12-13: the two tests of the whole page for inline styles and handlers read the page's code, text included: an article that writes `<p style="…">` in code inside a sentence fails them; read the attributes, as the body's rules do. From the review of pull request 2 of stage C.
- 2026-12-13: twenty refusals older than stage C, in the header, the body and the collection, have a test and no row in `ci/defects.py`, and no test gives the feed a title or a summary with `&`, `<` or a quotation mark. From the review of pull request 2 of stage C.
- 2026-12-13: a title or a summary with a space and then a `#`, written without quotes (`title: The #1 mistake`), is cut there by YAML, which starts a comment, and published short ("The"); refuse a header line that YAML cut, or compare what was read with what is written. It is the header's, from pull request 1; worth a small pull request of its own before the importer. From the review of pull request 2 of stage C.
- 2026-12-13: reference links, older than stage C: a definition that no link uses (`[label]: https://…`) is dropped without a word, and `[text][label]` without its definition is published as it is written; refuse both, or refuse reference links. From the review of pull request 2 of stage C.
- 2026-12-13: three readings of Obsidian that nobody ran, each a matter of seconds in Obsidian: whether `%%` indented by a tab or four spaces is still a comment (the build takes it for code and publishes it), whether `#tag` right after `«` or `¿` is a tag (the build refuses it), and whether the second paragraph of a footnote indented by two spaces belongs to the note (here it needs four). From the review of pull request 2 of stage C.
- 2026-12-13: the name in a link between notes is compared with the file's name character by character: a name typed with a precomposed accent does not find a file whose name has the accent as a separate character (macOS writes them so); normalise both in the importer, or refuse a file name that is not NFC. From the review of pull request 2 of stage C.
- 2026-12-14: Obsidian finds an image written by its bare name, `![A figure](figure-one.png)`, anywhere in the vault, not only beside the note, so an image can show in Obsidian and still be missing for the build; in the importer (pull request 5 of stage C), search the vault as Obsidian does, or accept only an image beside the note and say where the other was found, and decide what to do when two files in the vault share a name. From a check in Obsidian, run by Arthur.

## Queue

In progress: C, opened on 2026-12-12.

Stages A to D come from the project review of 2026-12-01, which recommended reforming the current base rather than starting over, and follow Arthur's priorities: first what unblocks the ideas, then publishing from Obsidian, then projects from GitHub. Stage E gathers stages 16 to 20 of the previous plan and the aesthetic adjustments; it can be done after A, in any order, interleaved with the others.

### C. Articles and research from Obsidian

**Goal:** Arthur writes in Obsidian and publishes with one command and one pull request, without creating files in the repository by hand. Research goes into the same collection as the articles, under the same rules.

**What changes**
1. Articles as a collection: a YAML header, the way Obsidian writes it; `slug` as a field, no longer the file name; the fields `kind` (article or research), `category`, `tags` and `publish` ([ADR 17](adr/0017-articles-and-research-written-in-obsidian.md)); the build split by responsibility as it grows.
2. The body: footnotes, code highlighting and images with mandatory alternative text; *wikilinks* converted into links, and the rest of Obsidian's own syntax refused with file and line; the body tests adjusted for this; the two current articles migrated without changing address.
3. The body components (tables, figures, notes, code) and the category label, within the tokens and the typographic rule of [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md); the recipe for the fonts, which today are subsets with no record of how they were made.
4. The importer, `ci/obsidian.py`, which reads only one publishing folder, ignores every note without `publish: true`, runs the text through the personal-data detector and opens the pull request; in `CLAUDE.md`, a section on the summaries and translations done while writing.
5. The licence on the page: each article page and the feed (Atom `<rights>`) say that the article is under CC BY 4.0. Added at the triage of 2026-12-12.

**Exit criterion:** a text written in Obsidian goes live only through the command and the pull request, with no file created by hand; and a test proves that a note without `publish: true`, in the same folder, stays out.

The details below were written when the stage was opened, on 2026-12-12, with [ADR 16](adr/0016-content-that-comes-from-outside.md), [ADR 17](adr/0017-articles-and-research-written-in-obsidian.md) and [ADR 18](adr/0018-the-build-split-into-modules.md) already accepted.

**How the exit criterion is met.** Arthur puts the two current articles in the vault's publishing folder; the importer reproduces them with the same content and the same addresses; and a revision made in Obsidian goes live through the command and the pull request. The first new text comes when it is ready, with the stage already done.

**Out of scope**
- Pages per category or tag, filters, pagination and search, which [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md) names as reasons to revisit the choice of a generator. `tags` are checked and kept, and shown nowhere yet.
- An address or a page of its own for research (ADR 17).
- Rendering the rest of Obsidian's syntax (embeds, callouts, highlights, comments, block references, tags in the body): it is refused.
- Image processing: images are copied as they are.
- Removing or renaming a published article: the importer only adds and updates.
- The importer in a workflow, the private repository for drafts, formulas and diagrams ([On hold](#on-hold)); a translated article (ADR 11); a preview image per article (stage 19, in E).

**The pull requests, in order**
1. **The header and the collection.** PyYAML, pinned; the YAML header read with the safe loader, and the type of each field checked; `slug` as a field, unique across the collection; `kind`, `category`, `tags` and `publish`; the list of categories in the language files, since each category has a label in four languages. The two current articles, the four forged ones, the headers the tests write and the rows of `ci/defects.py` that touch the articles move in this same pull request, since ADR 17 rejected keeping two formats. Proof: `_site/` is identical before and after.
2. **The body.** Footnotes; code highlighted at build time with Pygments, already pinned as a dependency of pytest; images with alternative text, served by the site; `[[note]]` converted into links, resolved by the name of the note's file; the rest of Obsidian's syntax refused with file and line. `ci/articles.py` split as ADR 18 says. Proof: the pages of the two articles do not change.
3. **The look of the body.** Tables, figures, footnotes and code, within the tokens and [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md); the recipe for the font subsets. A forged article that uses every component, checked in the browser and by axe.
4. **The labels.** The kind and the category on the article page and on the lists, in four languages; CC BY 4.0 on the article page and in the feed, with its link among the allowed external addresses.
5. **The importer.** `ci/obsidian.py` and its command in the `Makefile` and in `make.ps1`; a forged vault in `tests/`; the test the exit criterion asks for; the section in `CLAUDE.md` on the summaries and translations.
6. **The round trip.** The two current articles imported from the vault, then a revision made in Obsidian; the stage moves to Done.

**The tests**
- Every new refusal has a test, and its message names the file and the field or the line (ADR 16, item 1): what YAML reads differently from what was meant (an unquoted `no`, a date written as text, a tag or an object), a missing or unknown field, a bad or repeated slug, an unknown category, a kind that is neither of the two, `publish` missing or not `true`, an image without alternative text or not in the repository, a link to a note that is not published, and each piece of Obsidian syntax that is refused.
- The addresses: `tests/published.txt` proves that the two articles keep theirs, and pull requests 1 and 2 compare `_site/` before and after.
- The body tests change on purpose, and each change is explained in its pull request: an image is allowed only from the site itself and with alternative text; a `<span>` may carry a highlighting class.
- The forged content grows: a research note, a link between notes, an article with every component. The browser and axe tests run on that page.
- The importer runs against a forged vault, without the network: a private note outside the publishing folder, a note without `publish: true` inside it, and a note with a phone number. Writing the files is tested apart from opening the pull request.
- The planted defects: every pull request of this stage that changes the tests reruns `python ci/defects.py` and puts its output in the description, so a test weakened along the way shows up as a missed defect; every new rule adds a row (ADR 16, item 7). From the triage of 2026-12-12.

**What Arthur needs to understand**
- The categories, decided on 2026-12-12, since both fields are required from pull request 1 on (ADR 17): DevOps for *A Personal Website Built Like a Production System*, and Philosophy of technology for *From Purism to Prudence*. A category is added when a text needs it; no address depends on one.
- The kind of both current articles is `article`, decided on 2026-12-12: the first tells of a project, and the second is an essay that argues a thesis, with references that support it. What separates an article from research is written down before the first research note, in the pull request that shows the kind on the page.
- Before pull request 5, Arthur says which folder of the vault is the publishing folder. `gh` must be signed in on the machine that runs the command.
- `publish: true` is the only thing that makes a note public. The importer reads one folder and ignores every note without it.
- Publishing goes one way: a published address never disappears, and setting `publish` back to `false` removes nothing.
- The slug is chosen once and never changes; the note's title and its file name may.
- A note's file keeps in the repository the name it has in the vault, decided on 2026-12-12: the importer copies it as it is, a `[[note]]` link names that file, and a typo fixed in the repository can be copied back. When a note is renamed, the importer finds the old file by its slug and renames it. The two current articles keep today's file names until they arrive from the vault under another.
- YAML asks for quotes where TOML always had them: a title with a colon, or one that starts with `[`, must be quoted. The build refuses what it cannot read as the type it expects, and names the field.
- `summary` is a table inside the header, which Obsidian's property editor does not edit: it is written in source mode.
- An image is written as a Markdown image with its alternative text, `![text](file.png)`; the embed `![[file.png]]` is refused. So are callouts, highlights, comments and block references: the passage is rewritten.
- An image lives beside the notes, in `src/articles/`, with no folder of its own, as in the vault, and is published under its article's address, `/en/articles/<slug>/<file>`, copied as it is; decided on 2026-12-12, in pull request 2. Its name is lowercase letters, digits and hyphens and ends in `.png`, `.jpg`, `.jpeg` or `.webp`: an image pasted into Obsidian (`Pasted image ….png`) is renamed in the vault before it is published, and an image shown by two notes is copied under each. SVG is refused, since the security policy is a tag of the page and does not reach a file opened at its own address. A title after the address and markup in the alternative text are refused, since neither would be published. This checks more than ADR 17's "only their presence and alternative text": the name, and the type by the file's extension. The file's content is not read.
- An article's image is all rights reserved, like the site's other images, decided on 2026-12-12: CC BY 4.0 covers the Markdown files, and the README says so.
- The feed carries whole addresses, decided on 2026-12-12: the body is read once and written twice, for the page (`/en/articles/<slug>/<file>`, `#fn1`) and for the feed, with the site's address in front. A link between notes has the whole address in both, as the links written by hand have.
- A link between notes names the file of the note exactly: without `.md`, without a folder, with the same capitals. `[[note|text]]` gives it another text, and `{lang=la}` right after it marks the language of that text. A link to a heading or to a block of a note, `[[note#heading]]`, is refused, decided on 2026-12-12: the site gives a heading no address.
- What looks like Obsidian's syntax and is meant as text is refused as well, decided on 2026-12-12, and the message says how to write it: with a backslash before the mark, or in code. A colour written `#c9a227`, a hashtag, `100%%` and a `^C` that ends a line become `\#c9a227`, `100\%\%` and `\^C`. Nothing is looked for in code, in an address or after a backslash, and `C#`, `#62`, `x^2` and `a == b` pass. An HTML comment, `<!-- … -->`, is refused like `%%…%%`: Obsidian hides both. The list is `REFUSED`, in `ci/obsidian_syntax.py`, which the importer is to use as well.
- A footnote is written as in Obsidian, `[^1]` with `[^1]: the note`, or `^[the note]`. The build refuses what the plugin would drop or change without a word, decided on 2026-12-12: a note that nothing cites, a label defined twice, a citation without its note, a note defined inside a quotation or a list, a note with no text and a note inside the text of a link. The link back from a note has a name, "Back to reference 1", in English like the article.
- A block of code names a language Pygments knows and nothing else after the ` ``` `, or names none and stays plain, decided on 2026-12-12. Its colours come with pull request 3: until then, highlighted code looks like plain code.
- A link or an image that the parser cannot read (a space in the address, a footnote inside the text of a link) used to be published as it was written; it is refused, decided on 2026-12-12 (ADR 16, item 1).
- The braces that mark a language are written exactly `{lang=la}`, in pull request 2, after its review (2026-12-13): the plugin that reads them drops part of what it reads without a word (a handler, a comment between two `%`, the first of two languages), so the build compares the braces as they are written and refuses any other spelling, `{lang="la"}` included. After a link, an image or code, braces are text.
- A control character in the body is refused, with its line, in pull request 2, after its review (2026-12-13): it is not shown, the parser replaces one of them without a word, and the feed is not XML with most of them. It comes with text pasted from a terminal, or read in the wrong encoding.
- What the review of the refusals changed, in pull request 2 (2026-12-13). Refused as well: the size Obsidian lets an image have, `![text|300](file.png)`; a callout whose title has a line of `---` under it, which the parser reads as a heading; a tag written `#_tag_`, in which the parser reads emphasis; `^id` after a no-break space; and `[[note.md]]`, before any note is looked for. No longer refused: two comparisons written `===` in one paragraph, and the `#` of an address written as text, whatever comes before it. In the title and in an alternative text, which have no code, the message says to write the backslash, and two of them in a title between double quotes. The title of a link and the text after the `|` of a link between notes are published as they are written: nothing is looked for in them, and a backslash there is a backslash.
- What the review of the tests changed, in pull request 2 (2026-12-13). One rule: a link to `https://` with no host after it is refused by the build, with its line; before, the build accepted it and the tests of the built page reported it, with the page and not the file. The rest is proof: the review changed the code one line at a time and listed the changes no test noticed, and each now has a test and, where it is a rule, a row in `ci/defects.py`: which form of the body reaches the page and the feed, through the whole build; the name of the way back from a footnote; the footnotes of two articles kept apart; the first line of the body under a header of any length; a line break written in the text; what follows an address between `<` and `>`; each part of the patterns of the refused syntax and of the name of an image.
- The detector is a net, not proof (ADR 16). Whether a text is true, and fair to the people it names, stays with Arthur's reading of the pull request.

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
- **An SSH key kept in 1Password** (its SSH agent), for git over SSH and for signing commits, instead of HTTPS with an OAuth token. Trigger: Arthur wanting signed commits.
- **AI at run time** (an assistant or search on the site). Triggers and conditions in [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
- **Minor pipeline, edge and test adjustments**, made when the file is touched for another reason: drift detection for the Cloudflare configuration; a lighter Lighthouse in the pipeline and a preview of the built site; versions pinned where they still are not (runner, Chrome, Python and Node series), hashes on the Python dependencies and a cooldown period in Dependabot; Dependabot also watching the runtime versions; the W3C validator without the installer that downloads Java; a CAA record, origin isolation and a narrower `connect-src`; small repetitions and naming drift in the tools; tests that compare markup as text; tests for the pipeline tools themselves.

## Dropped

Ideas turned down at triage, one per line: date, idea, reason. None so far.

## Done

- Stages 0 to 15: the site's redesign, from 2026-11-16 to 2026-11-30, recorded in [`PLAN.md`](PLAN.md).
- Stage A, a working base, on 2026-12-03: the Dependabot updates (#35, #36); development on Windows (`.gitattributes`, `make.ps1`, Lighthouse only in the pipeline, the sitemap test fixed); the pipeline on Python 3.14 and Node 26; tokens off the disk, separate concurrency groups, each secret in its own step, the Terraform plan with credentials only on `main` ([ADR 14](adr/0014-terraform-plan-with-credentials-only-on-main.md)) and a dependency audit; Ruff; and the licences, MIT for the code and CC BY 4.0 for the articles (#43). Exit criterion met: `make.ps1` setup, lint, build and test pass on Arthur's Windows machine, with Java 17 or later given by `-Java`.
- Stage F, English throughout the repository, on 2026-12-10 (#51): everything in the repository in English but the site's content in Portuguese, Spanish and Italian ([ADR 15](adr/0015-english-throughout-the-repository.md)), including the job and workflow names, the `content` and `top` ids, the Terraform names and `PLAN.md`; the ruleset now requires **Validate**. Exit criterion met: the search for Portuguese finds only content and proper names, `_site/` differs only in the comments that reach the assets and the renamed ids, and the tests pass.
- Stage B, a safety net for content not written by hand, on 2026-12-11 (#54, #55, #56, #57, #58): ADRs 16, 17 and 18 (content from outside as untrusted input, articles written in Obsidian, the build split into modules); `ci/content.py`, whose parity check refuses empty texts and wrong types, and which refuses two pages at one address and two sections with one anchor, each refusal tested; a phone detector with more formats over every published file, and `tests/published.txt` that may only grow compared with `main`'s; the portfolio, the dates written out per language, the "Skip to content" link and visible focus checked on the page and in the browser; the build taking its folders as arguments, and a site with four forged articles (`tests/test_forged.py`). Exit criterion met: the 17 planted defects written in the stage, kept as code in `ci/defects.py` (20 rows, defects 11 and 12 split by format and place), are all caught by the tests, as the run pasted in #58 shows; a test in every pull request checks that each can still be planted.
