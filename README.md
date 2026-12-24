# arthurceicorrea.github.io

[![Site](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/workflows/site.yml/badge.svg)](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/workflows/site.yml)

Personal portfolio of Arthur Cei Corrêa — DevOps, applied AI and security.
One static page in Portuguese, English, Spanish and Italian, published at <https://arthurceicorrea.dev/>, with a page per language at `/pt/`, `/en/`, `/es/` and `/it/`, and articles, written in English and presented in the four languages. It is only published after a pipeline of checks passes.

## What the site does

- **Four languages.** The home page is the English edition. It sends other visitors to their language page, choosing with `?lang=pt`, `?lang=en`, `?lang=es` or `?lang=it`; otherwise the visitor's country, inferred from the device time zone with no external lookup (Brazil and Portugal: PT; Italy: IT; Spain and Spanish-speaking America: ES), then the browser language, then English. Without JavaScript, it stays in English. ([ADR 3](docs/adr/0003-language-by-time-zone-not-ip-address.md))
- **Nothing from third parties.** No frameworks, no third-party scripts, fonts or images, no analytics, no cookies. The fonts, Cinzel and EB Garamond, are self-hosted as WOFF2 under the SIL Open Font License; where each file comes from and how to make it again is in [`ci/fonts.py`](ci/fonts.py). ([ADR 4](docs/adr/0004-no-third-party-resources-and-no-analytics.md))
- **A restrictive Content Security Policy**, in a meta tag: `style-src 'self'; script-src 'self'`, so no inline styles or scripts run, only files served by the site. ([ADR 2](docs/adr/0002-content-security-policy-in-a-meta-tag-with-self.md))
- **Security headers from Cloudflare**, which sits in front of GitHub Pages: `frame-ancestors 'none'` (which a meta tag cannot carry), HSTS, `X-Content-Type-Options`, `Referrer-Policy` and `Permissions-Policy`. The domain, its records and these rules are Terraform in [`infra/`](infra/). ([ADR 10](docs/adr/0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md))
- **A security policy**, [`SECURITY.md`](SECURITY.md): vulnerabilities are reported privately, through GitHub's private vulnerability reporting, and never in a public issue.
- **Accessible**: WCAG 2.2 AA, checked on every page by axe and Lighthouse.
- **Articles** in Markdown, one file each in `src/articles/`, with a YAML header as Obsidian writes it, footnotes, code highlighted when the site is built, images served by the site and links between notes, built by the same script into a page at `/en/articles/<slug>/`, four lists (`/pt/artigos/`, `/en/articles/`, `/es/articulos/`, `/it/articoli/`) and an Atom feed, `/feed.xml` ([ADR 11](docs/adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md), [ADR 17](docs/adr/0017-articles-and-research-written-in-obsidian.md)).
- **CVs from the same content.** The four PDF CVs are printed by the build from the same texts as the page, so the site and the CVs always say the same.
- **No phone number, address or health data** in the pages or the CVs; the tests look for phone numbers.

## Running locally

Requirements: Python 3.14, Node 26, Java 17 or later (for the W3C validator; the pipeline uses 21), Google Chrome, and `make` or, on Windows, PowerShell.
The build, which prints the CVs, and the browser tests use the system Chrome, or the path in `CHROME_PATH`.

```sh
make setup   # install the tools, at the exact versions in ci/requirements.txt and ci/package-lock.json
make lint    # check the code: Ruff on ci/ and tests/; actionlint on .github/workflows/; Stylelint, ESLint and Prettier on src/css/ and src/js/
make build   # build the site into _site/ (python ci/build.py)
make test    # same checks as the pipeline, in the same order: static tests, W3C HTML validation, browser tests, accessibility tests
make serve   # serve _site/ at http://localhost:8000/
make import  # bring the marked notes from Obsidian and open the pull request (see Publishing an article)
```

- Run `make build` before `make test`: the tests check the site already built in `_site/`.
- To fix the formatting that `make lint` reports, run `ci/node_modules/.bin/prettier --write "src/css/**/*.css" "src/js/**/*.js"`.
- Lighthouse runs only in the pipeline.
- To compare two builds pixel by pixel, for example `main` and a branch, run `python ci/compare_screens.py OLD_SITE NEW_SITE CAPTURES`: it captures the home page, the page of each language and the 404 page at 390 and 1440 px, and fails if any capture differs.
- If your system has `python3` but no `python`, add `PYTHON=python3` to any command, for example `make build PYTHON=python3`.
- The W3C validator needs Java 17 or later. If `java` on the `PATH` is older, give the path to a newer one: `make test JAVA=/path/to/java`.

On Windows, where `make` is usually missing, [`make.ps1`](make.ps1) runs the same targets with the same commands, in PowerShell:

```powershell
.\make.ps1 setup
.\make.ps1 lint
.\make.ps1 build
.\make.ps1 test -Java 'C:\Program Files\Java\jdk-26\bin\java.exe'   # -Java only if java on the PATH is older than 17
.\make.ps1 serve
.\make.ps1 import
```

`-Python` (or `$env:PYTHON`) picks the Python, for example `-Python .venv\Scripts\python` for a virtual environment, and `-Java` (or `$env:JAVA`) the Java. Git stores and checks out text files with LF line endings on every system (`.gitattributes`), so Prettier and the tests see the same files as the pipeline.

## Folder structure

```
src/                    source of the pages
  layout.html           what every page with content shares: <head>, language switcher, footer (Jinja2 template)
  page.html             the portfolio page, written once (extends layout.html)
  gratiarum.html        the thanksgiving page, Gratiarum actio, linked from the footer's colophon (extends layout.html)
  privacy.html          the privacy page, linked from the footer's "no cookies" sentence (extends layout.html)
  articles.html         the article lists, one per language (extends layout.html)
  article.html          the page of each article, in English (extends layout.html)
  articles/             the articles, one Markdown file each, with its address in the header, and their images (see Publishing an article)
  cv.html               the CV, printed to PDF in each language (Jinja2 template; not published)
  404.html              the error page (Jinja2 template)
  content/              every text, one file per language: pt.toml, en.toml, es.toml, it.toml
  pins.toml             which projects show, and in what order: the address and the number of each repository, and no text (ADR 19)
  css/                  styles, one @layer per file: tokens, base, layout, components, plus 404.css and cv.css
  js/                   language.js (picks the language, before the first paint) and page.js (the rest)
  fonts/                the CV's typeface, Atkinson Hyperlegible Next (not published), with its licence
static/                 files served as they are: fonts/, images, vCard, robots.txt
ci/                     build and pipeline tools
  build.py              builds _site/ from src/ and static/
  content.py            reads and checks the texts in src/content/, and the addresses and anchors of the pages built from them (used by build.py)
  pins.py               reads and checks the list of the projects that show, src/pins.toml, and finds their texts (used by build.py)
  weekly_pins.py        the weekly run of the pins: reads them from GitHub, decides the list, the notices and whether its pull request merges by itself (used by workflows/pins.yml)
  articles.py           reads the articles into one collection and writes the feed (used by build.py)
  header.py             reads and checks the header of an article (used by articles.py)
  parser.py             reads the Markdown of an article's body and writes it in HTML (used by articles.py and body.py)
  body.py               checks the body of an article: what it may not have, its title, epigraph and reading time (used by articles.py)
  images.py             reads the width and the height of an article's image from its file, and refuses a damaged one (used by body.py)
  obsidian_syntax.py    Obsidian's own syntax: the link between notes, and the list of what is refused (used by parser.py and body.py)
  obsidian.py           the importer: brings the marked notes from Obsidian and opens the pull request (make import)
  personal_data.py      the detector of phone numbers (used by obsidian.py and the tests)
  monitor.py            checks the live site (after each deploy and weekly), and weekly the repositories the skills link to
  compare_screens.py    compares two builds pixel by pixel
  defects.py            plants each defect of its table alone, to see the tests catch it (run by hand; tests/test_content.py checks that each can still be planted)
  fonts.py              the recipe of the fonts: where each file comes from, and the steps that make it again (run by hand; tests/test_content.py checks that each has its row)
  lighthouserc.json     Lighthouse settings; lighthouse_summary.py writes the scores to the run summary
  lighthouse/           Lighthouse CI, exact version and lockfile, installed only in the pipeline
  requirements.txt      Python tools, exact versions
  audit-requirements.txt  the dependency audit (pip-audit), exact versions, installed only in the pipeline
  package.json          Node tools, exact versions; package-lock.json pins every npm package
  ruff.toml             Ruff rules for the Python: likely bugs and security
  actionlint.py         runs actionlint, from requirements.txt, on the workflows (make lint)
  stylelint.config.js   Stylelint rules, with the two adjustments explained
  eslint.config.js      ESLint rules
tests/                  pytest tests (see Tests); published.txt lists the address of every published article; forged_site.py
                        builds the forged site, for the tests and the W3C validator
infra/                  Terraform for the domain at Cloudflare: DNS, redirect, security headers (see its README)
docs/
  ROADMAP.md            how new work comes in: ideas captured, triaged and queued as stages
  PLAN.md               the plan this structure came from, stages 0 to 15, kept as history
  adr/                  architecture decision records (see Decisions)
.github/
  workflows/site.yml    the pipeline: check, audit the dependencies, publish, check the live site
  workflows/monitor.yml the weekly live check
  workflows/infra.yml   the Terraform check on pull requests that touch infra/, and the plan on main
  workflows/pins.yml    the weekly run: follows the repositories pinned on the GitHub profile in src/pins.toml
  dependabot.yml        weekly updates of actions and tools
Makefile                setup, lint, build, test, serve, import
make.ps1                the same targets in PowerShell, for Windows without make
SECURITY.md             security policy: what it covers and how to report a vulnerability privately
CLAUDE.md               instructions for the AI assistant used on this repository
```

`_site/`, the built site, is not versioned: the pipeline builds it from scratch on every run.

## Pipeline

Every pull request and every push to `main` runs [`.github/workflows/site.yml`](.github/workflows/site.yml). Nothing reaches `main` without a pull request whose **Validate** job passed ([ADR 6](docs/adr/0006-one-pull-request-per-change-with-required-pipeline.md)), and nothing is published without it ([ADR 1](docs/adr/0001-github-pages-published-by-github-actions.md)).

The **Validate** job:

1. **Code style** (`make lint`): Ruff on the Python in `ci/` and `tests/`, with the bug and security rules chosen in `ci/ruff.toml`; actionlint on the workflows in `.github/workflows/` (`ci/actionlint.py`), which Validate never runs: what GitHub would refuse when a workflow starts, such as a context a place does not allow (#95), is found before the merge; Stylelint (standard config) on `src/css/`, ESLint (recommended rules) on `src/js/` and Prettier on both. The two adjusted Stylelint rules are explained in `ci/stylelint.config.js`.
2. **Build** (`ci/build.py`):
   - stops if a text of `pt.toml` is missing from another language, if a kind or a category of the articles has no label in one, if a project of `src/pins.toml` does not have its texts in all four, naming the repository and the language file, if a group of skills links to a repository without texts, or not in the form GitHub writes, or twice, or not to the same projects in all four languages, naming the group and the address, if that list is missing, empty or has anything but the address and the number of each repository, in the form GitHub writes them and each one once ([ADR 19](docs/adr/0019-projects-from-github.md)), or if an article has a problem (a header field that is missing, empty or of another type than YAML was meant to read, a slug that two articles share, a date, a heading, a link, an image, a footnote, a block of code or markup it may not have, Obsidian's own syntax among it), naming the file and the field or the line;
   - renders the templates into `_site/` from a single page table: the home page in English, one page per language, the thanksgiving page in each language (`/pt/gratiarum-actio/` and so on) the privacy page and the article lists, whose addresses are translated (`/pt/privacidade/`, `/en/privacy/`, `/es/privacidad/`, `/it/privacy/`; `/pt/artigos/` and so on), and each article, in English only and with no language alternates; each with only its own edition and with title, description, canonical URL, language alternates and sharing preview in that language;
   - copies `static/`;
   - joins the styles of `src/css/` into `/assets/site.css` (one `@layer` per file) and copies the scripts of `src/js/` to `/assets/`;
   - prints the four CVs from `src/cv.html` to `/cv/`, with Playwright in Chrome: A4, tagged PDF with an outline, the page texts in each language, and the page numbers in the CV's language; the CV text uses Atkinson Hyperlegible Next, a typeface made for legibility ([ADR 8](docs/adr/0008-cvs-printed-by-the-build-in-a-legible-typeface.md));
   - writes `sitemap.xml` from the same page table, the Atom feed `feed.xml`, and `version.txt`, and fills in the footer date and year from the last commit.
3. **Static validation** (`tests/test_content.py`, `tests/test_static.py`, `tests/test_forged.py`, `tests/test_obsidian.py` and `tests/test_weekly_pins.py`): every text in all four languages, the exact Content Security Policy, no inline styles or scripts, HTML nesting, unique ids, absolute local paths, safe external links, no third-party resources, structured data, language pages, the portfolio's own content on its page (every field of each project of `src/pins.toml`, in its order, and every education entry, skill group with the repositories it links to, language and glance item, with exact counts), every date written out in its page's language, the "Skip to content" link first on every page, `robots.txt`, `sitemap.xml`, no phone number in the pages, the CVs or the vCard, and the CVs themselves: all four built, each with its page's texts, at most two pages, page numbers in its language. A second site, built into a temporary folder with forged content (`tests/forged/articles/`: five articles and a research note, two of which link each other, and one with every component a body may have; and six projects, five of them in a forged list of the pins), checks the rules that depend on the content: exactly the three newest on the home page, all of them in the lists and the feed, the kind and the category of each, on its page and in the language of each list, a link between notes that leads to the page of the other's slug, the rules of the body on every page, the size of each image, the projects of the list in its order and no other, the first four in the CV, and the groups of skills, each linking to the repositories of the projects where it was used, an unpinned one included, and the one used in none to nothing. Nothing of it is in the site that is published. And the importer runs on a forged vault (`tests/forged/vault/`), with a local repository in the place of GitHub: what stays out, what is refused, and that nothing of a private note is in what it would push. The weekly run of the pins runs on forged answers of GitHub (see The pins, below).
4. **W3C HTML validation**: the official Nu Html Checker on every generated page, and on every page of the forged site, built into `_forged/` by `tests/forged_site.py` and never published: `_site/` has no figure, footnote or block of code, nor, with three pins or fewer, the control of the projects.
5. **Browser test** (`tests/test_browser.py`): headless Chrome on mobile and desktop widths. Checks the right language shown, the home page sending each visitor to their language page, fonts loaded, no console errors or CSP violations, the language switch, pages without JavaScript, the language chosen by country (simulated time zones), the buttons, the keyboard (the first Tab on the visible "Skip to content" link, Enter moving to the content, an outline of at least 2px on everything Tab reaches) and the 404 page; and, on the forged article with every component, the look of figures, footnotes and code: no sideways scroll, images that keep their place while they load, long lines of code reached and scrolled with the keyboard, the drop cap, the fonts, and print; and, on the forged research note and the forged lists, labels that fit a phone in every language; and, on the forged home page, the control of the projects after the third, which opens without JavaScript and with the keyboard, with a visible outline, is set in EB Garamond, and lets every project print.
6. **Accessibility audit** (`tests/test_a11y.py`): axe-core on every page, mobile and desktop, and on the forged article with every component and the forged research note, also with the colours of print, on a forged list, and on the forged home page with the control of the projects open, also in print. Any WCAG 2.2 A or AA violation fails the run.
7. **Lighthouse** (`ci/lighthouserc.json`): performance, accessibility, best practices and SEO for each page.
   - Accessibility below 95 or best practices below 90 fail the run.
   - The scores, and the audits that lose points, appear in the run summary, with the full reports kept as an artifact.

Then, on `main` only:

8. **Publish**: `_site/` is published to GitHub Pages.
9. **Verify live** (`ci/monitor.py`): the live site must serve the commit just deployed (`version.txt`), with every page and file, the custom 404, the HTTP→HTTPS redirect, the security headers, the redirects from `www` and from the old `arthurceicorrea.github.io`, and a valid certificate.

**Infrastructure.** A pull request that touches `infra/` also runs [`.github/workflows/infra.yml`](.github/workflows/infra.yml): `terraform fmt` and `terraform validate`, with no credentials. After the merge, the same workflow runs `terraform plan` on `main` with read-only credentials, the plan shown in the run summary; no pull request code runs with them ([ADR 14](docs/adr/0014-terraform-plan-with-credentials-only-on-main.md)). Changes are applied by hand after the merge, as described in [`infra/README.md`](infra/README.md) ([ADR 10](docs/adr/0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md)).

**Monitoring.** [`.github/workflows/monitor.yml`](.github/workflows/monitor.yml) runs the same live check every Monday, and with it (`--repositories`) asks GitHub for each repository the skills link to: one that moved, was deleted or made private, or does not answer fails the check. The check after a deploy does not ask, since another repository does not concern it. If it fails, it opens an issue labelled `monitoring`; when the site passes again, it closes the issue. GitHub disables scheduled workflows in repositories with no commits for 60 days.

**The pins.** [`.github/workflows/pins.yml`](.github/workflows/pins.yml) reads every Monday the repositories pinned on the GitHub profile, with a GitHub App's token, in the environment `github-pins`, which only `main` can use, and does what [ADR 19](docs/adr/0019-projects-from-github.md) decides with each answer; every decision is made by `ci/weekly_pins.py`, without the network, and the workflow only runs `gh` with what it wrote. The same pins: nothing changes, and nothing is sent. A change among the projects with texts: a pull request that changes only `src/pins.toml`, its commit with the owner's name, opened by the App with the owner assigned; the workflow waits for **Validate** and for the result of code scanning, and merges it when the workflow opened it, `src/pins.toml` is the only file it changes, and **Validate**, from GitHub Actions, and the `CodeQL` check, from GitHub's code scanning ([ADR 20](docs/adr/0020-codeql-alerts-that-stop-a-merge.md)), are green on the commit it pushed. Otherwise it stays open, the workflow says why on it and the run fails, as it does when GitHub refuses the merge; a branch that fell behind `main` waits for the next run, which makes it again. The repository's auto-merge setting stays off, and the `main` ruleset does not change. After the merge, if no publishing started, the workflow starts `site.yml` itself. A pin without texts stays out, and a repository renamed stays under the address its texts have; each has one issue labelled `pins`, never two, with a request ready to paste into Claude Code, closed by the workflow when its case is over. A private repository or a gist is ignored, and named nowhere. When GitHub does not answer, says there are no pins, or none has texts, the list stays as it is: it is never written empty. The App may write the contents and the pull requests, and nothing else; the workflow's own token opens the issues, reads the checks and starts the publishing.

**Dependencies.**
- Workflow actions are pinned to exact commits ([ADR 7](docs/adr/0007-github-actions-pinned-by-commit-hash.md)).
- The build, test and lint tools are pinned to exact versions in `ci/requirements.txt` and `ci/package.json`, and `ci/package-lock.json` pins every npm package, installed with `npm ci`. Lighthouse CI has its own `ci/lighthouse/package.json` and lockfile, installed only in the pipeline. Its `overrides` give Lighthouse CI the same `chrome-launcher` as Lighthouse itself, 1.2.3: the 0.13 that `@lhci/cli` 0.16.1 asks for still uses `rimraf` 3 and `glob` 7, flagged by GHSA-c6wh-w8c3-cv3g. Drop the override when `@lhci/cli` moves to `chrome-launcher` 1.
- The pipeline caches pip and npm downloads, keyed on those files.
- The **Audit dependencies** job, in the same workflow, looks for known vulnerabilities in those tools on every run: `npm audit` on both lockfiles and [pip-audit](https://pypi.org/project/pip-audit/) on `ci/requirements.txt`. pip-audit and its dependencies are pinned in `ci/audit-requirements.txt` and installed only there. The job is not part of **Validate**, so an advisory shows up on every run but does not hold back publishing.
- Dependabot ([`.github/dependabot.yml`](.github/dependabot.yml)) opens a weekly pull request when any of them has a new version, and the pipeline checks it before merging.

## Tests

The tests are in `tests/` and run with [pytest](https://docs.pytest.org/). Each check is a test with a descriptive name. A check that applies to several pages, links or files runs once for each, and the item is shown in brackets, for example `test_local_file_exists[pt/index.html:103:/cv/arthur-cei-correa-cv-pt.pdf]` (page, line, address).

| File | What it checks | Needs |
|---|---|---|
| `tests/test_content.py` | every key of `pt.toml` exists in the other three languages; every article header is complete; the build refuses bad projects, and a list of them with anything but addresses and numbers, or with a project without its texts; it refuses bad articles, among them what YAML reads differently from what was meant, or drops as a comment, a symbolic link in the folder, and what the body may not have (a bad footnote, block of code or link between notes, an image that is animated or carries metadata, and the rest of Obsidian's syntax); what it writes for each of those; the detector of phone numbers; the recipe of the fonts | nothing |
| `tests/test_forged.py` | a site built with the forged articles in `tests/forged/articles/`, without the CVs: the home page's three newest, the lists and the feed, the kind and the category of each, the links between notes, the rules of the body and the size of the images; and, with forged projects (`tests/projects.py`), the projects of the list in its order, the first four in the CV, and, on sites with one, three, four and six pins, the first three on the home page, the others under one control that says how many in each language, and the link to the GitHub profile below them | nothing |
| `tests/test_obsidian.py` | the importer, on the forged vault in `tests/forged/vault/`, without the network: the notes that stay out, each refusal, the files written, the question before the push, the branch and its pull request | nothing |
| `tests/test_weekly_pins.py` | the weekly run of the pins (`ci/weekly_pins.py`), against forged answers of GitHub, without the network: the same pins, a change among projects with texts, a pin without texts and a repository renamed, each in a first week and a second with one notice only, a private repository and a gist named nowhere, no answer and no pins leaving the list as it is, and what merges by itself, one condition at a time; and the workflow, `.github/workflows/pins.yml`: its schedule, its environment, what each token may do | nothing |
| `tests/test_static.py` | the built HTML and CVs, without a browser: security policy, links, languages, structured data, sitemap, the labels and the licence of the articles, the portfolio matching each language file, dates, the skip link, CVs matching the page | `make build` |
| `tests/test_browser.py` | the site in headless Chrome: languages, redirects, switcher, buttons, keyboard and focus, 404; the look of an article's body, on the forged one, the labels, and the control of the projects | `make build` |
| `tests/test_a11y.py` | axe-core accessibility audit, WCAG 2.2 A and AA | `make build`, `make setup` |

```sh
python -m pytest                                  # every test (the W3C validator runs only in make test)
python -m pytest tests/test_static.py             # one file
python -m pytest -k csp                           # tests whose name contains "csp"
python -m pytest -k "test_right_edition_is_visible and pt"   # combine words with and, or, not
python -m pytest --collect-only -q                # list the tests without running them
python -m pytest --site OTHER_FOLDER              # test another build instead of _site/
```

**The planted defects.** `python ci/defects.py` plants each defect of its table (written in stage B of the [roadmap](docs/ROADMAP.md), now kept in the script itself, where every new rule adds a row), alone, in a temporary git worktree of `HEAD`, builds the site if needed, runs the tests that must catch it and reports each as caught, missed or could not plant. It runs by hand, since it takes some minutes; `tests/test_content.py` checks on every pull request that each defect can still be planted.

When a test fails, pytest prints a block per failure, starting with the test name, and at the end a `short test summary info` with one line per failure: `FAILED <file>::<test>[<item>] - <message>`. The message says what is wrong and where, for example `pt/index.html, line 130: an external link needs target="_blank" rel="noopener noreferrer" (...)`. To run only that test again, copy its name after `python -m pytest`.

External links in the pages and templates must be in `ALLOWED_EXTERNAL`, in `tests/helpers.py`. Links in the body of an article may lead anywhere over `https` and open in the same tab; the body loads nothing but the article's own images, served by the site.

## Publishing an article

An article is written in Obsidian and comes in through one command, which opens the pull request; no file is created in the repository by hand ([ADR 17](docs/adr/0017-articles-and-research-written-in-obsidian.md)).

Once, on the machine that runs it: sign in to GitHub with `gh auth login`, and say which folder of the vault is the publishing folder, the only one that is read. Its path stays in git's configuration on that machine, which is never committed:

```powershell
git config obsidian.folder "<the path of the publishing folder>"
```

Then, for each article:

1. Write the note in the publishing folder, with its images beside it and `publish: true` in its header. What a note has is below.
2. Run the command, with every change of the vault already synced:

   ```powershell
   .\make.ps1 import   # or: make import
   ```

   It copies the notes marked `publish: true`, as they are, and the images they show; runs the build of `main` on them, in a temporary folder; looks for phone numbers; and shows the files and the whole difference. **Read it: the next step makes the text public.** To go on, type `yes`; any other answer sends nothing.
3. Read the pull request, which opens as a draft, and merge it once **Validate** passes. To change something before that, change the note and run the command again: it adds a commit to the same pull request. A note that loses its `publish: true` leaves the pull request too, but not what was already pushed, which stays in the history of the branch.

A revision of a published article is the same: change the note, with the day in `updated`, and run the command. The note may be renamed, and the address does not change.

The command stops, says why and sends nothing if one of the marked notes is refused, if it cannot tell whether a note is marked, or if the folder is still syncing. What it names in the terminal is only what it refuses; of the notes that stay out, it gives the number. Two refusals ask for something in the repository or in the vault:

- **The article was changed in the repository, and the note does not have the change.** The command shows it: copy it into the note. It does not notice a change that was copied only in part, one made only of spaces, or one made to an image; those are in the difference, before the `yes`.
- **The branch `obsidian-import` has a commit made by hand.** Copy the change into the note, merge the pull request, and run the command again.

It never removes an article: a published address does not disappear, and setting `publish` back to `false` removes nothing that is on the site. A note that a sync cut in half looks like a shorter note, and only the difference shows it.

What a note has:

1. Its file is the note itself, in the publishing folder and not in a subfolder, in UTF-8, as Obsidian writes it; a link to a file kept elsewhere is refused. Its name is free: it is the note's title in Obsidian, with each accent and its letter as one character (Unicode NFC), since the build refuses a name that has them as two. The address comes from the `slug` field of the header, `/en/articles/<slug>/`: lowercase letters without accents, digits and hyphens, one per article. Once published, the slug never changes; the title and the file's name may.
2. It starts with the header, in YAML between two `---` lines, as Obsidian writes it ([ADR 17](docs/adr/0017-articles-and-research-written-in-obsidian.md)): `title`, `slug`, `date` (the day of publication, without quotes), `kind` (`article` or `research`; what separates them is in [ADR 17](docs/adr/0017-articles-and-research-written-in-obsidian.md)), `category` (a key of `[categories]` in the language files, where each category has its label in the four languages, as each kind has in `[kinds]`; the lists show both labels in their language, and the article's page, in English), the summary in `summary`, a table with `en`, `pt`, `es` and `it`, which Obsidian's property editor does not edit, so it is written in source mode, and `publish: true`; optionally `updated`, `tags` (a list, checked and shown nowhere yet), `linkedin` and `cv: true` (the article goes in the CV; two at most). A text with a colon, or one that starts with `[`, goes in quotes; so does one with a space and a `#` in it, where YAML starts a comment and reads no further: a comment goes on a line of its own, level with the name of the field, and the build refuses one that shares its line, or that is indented where a text without quotes may go on, since a line of that text that starts with a `#` is dropped just the same. It also refuses a value that YAML reads as another type (an unquoted `no`, a day in quotes), a day that does not exist, an empty field, a YAML tag, a field written twice, a control character written as an escape (`"\x1b"`), half of a character written as one (`"\ud800"`: an emoji is written as itself), and three characters that YAML takes for line breaks and the file does not (U+0085, U+2028 and U+2029, which come with pasted text), and names the file and the field, or the line; a complete header is at the top of `ci/header.py`. Then the text, in Markdown (CommonMark), with typographic quotes and dashes written as they are.
3. Mark a passage in another language as `[Sapientis est ordinare]{lang=la}` (inside the asterisks if it is italic). The braces are written exactly so, `{lang=` and a language tag and `}`: the build compares them as they are written and refuses anything else in them. After a link, an image or code, braces are text. An HTML tag written in the text is refused (step 5).
4. Beyond CommonMark, the body takes four things, written as Obsidian writes them ([ADR 17](docs/adr/0017-articles-and-research-written-in-obsidian.md)):
   - **A footnote**: `[^1]` in the text and `[^1]: the note` on a line of its own, or `^[the note]` where it is cited. Each note is defined once, outside quotations and lists, and cited at least once.
   - **Code**: a block between ` ``` ` lines that names its language, as in ` ```python `, is highlighted when the site is built, by Pygments, with classes and no inline style. Only the language goes after the ` ``` `, and it must be one Pygments knows (`python -m pygments -L lexers`); a block that names none stays plain. A long line scrolls inside its block, and goes on below in print.
   - **An image**: a file beside the note, in the publishing folder and then in `src/articles/`, written by its name with its alternative text, `![what it shows](figure-name.png)`. The name is lowercase letters, digits and hyphens and ends in `.png`, `.jpg`, `.jpeg` or `.webp`; the alternative text is required and is plain text, without the size Obsidian lets it end with (`|300`), since the site shows an image at the size of its file, or as wide as the column if it is wider. One that Obsidian finds elsewhere in the vault is refused, since only the publishing folder is read. The site serves it at `/en/articles/<slug>/figure-name.png`, copied as it is. The build reads its width and height from the file and writes them on the page, so the text does not move when it loads; and it refuses a file that is damaged, that is not what its name says (a JPEG named `.png`), that is animated, since it would play with no way to stop it, or that is stored turned, with the orientation in its metadata, as phones store photographs: export it upright. It also refuses a file that carries more than the image, since it would be published unseen: metadata (EXIF, XMP, a text, a date, a thumbnail), which may say where, when and with what the image was made, a block the build does not know, or bytes after the end of the image; export the image again without it. A colour profile stays, since without one the colours change; what an image may have is the list in `ci/images.py`. An image alone in its paragraph is a figure; among words, it stays on the line.
   - **A link between notes**: `[[note]]` or `[[note|text]]`, where `note` is the name of the other note's file, without `.md` and with the same capitals. It leads to the address of that note's slug, and the note must be published. The text after the `|` is published as it is written. `{lang=la}` right after the link marks the language of its text.
5. The rest of Obsidian's own syntax is refused, with the file and the line: an embed, a callout, a highlight, a comment (`%%…%%` or `<!-- … -->`), a block reference, a tag written in the body and a link to a heading of a note. So is what Obsidian renders and the site does not: a strikethrough, a formula, an HTML tag, a table, a task, and a reference link, since a link is written with its address, `[text](https://…)`. Each message says what to write instead. Where one of the marks is the text itself (`#c9a227`, `100%%`), write a backslash before it (`\#c9a227`, `100\%\%`, `\=\=`, `\^id`, `\~\~`, `\<b>`, and `\$5` where Obsidian would read a formula: `$5 and then $10` is text, `$5 (about R$ 27)` is not) or put it in code, where nothing is looked for; in the title and in an alternative text, which have no code, the backslash, and two of them in a title between double quotes (`\\#`). Nothing is looked for in the address of a link, in an address between `<` and `>`, nor in the title of a link. In an address written as text, only its `#` and, where no other `$` comes before it, its `$` are left alone: `https://example.org/100%%` is refused as a comment, and `https://example.org/?a==b==` as a highlight, so such an address is written between `<` and `>`. A `#` is refused as a tag only where Obsidian reads one, or might: right after one of the characters checked in Obsidian, where it reads none, the `#` is text and needs no backslash. The list is kept as code, in `ci/obsidian_syntax.py` (`REFUSED`, and `NO_TAG_AFTER` for those characters), and what else the body may not have is at the top of `ci/body.py`: among it, a control character, which is not shown and comes with text pasted from a terminal or read in the wrong encoding.
6. To open the text with an epigraph, start it with a quotation (`>`); if its last paragraph starts with an em dash (`> — Saint Thomas Aquinas, …`), it is set as the source, under the quotation. The first letter of the text is a drop cap: a text may open with an image, a heading or a block of code, but its first paragraph begins with a word, and the build refuses one that begins with a footnote's number or with code. Bold (`**…**`) is set in EB Garamond semibold. The reading time under the date is computed by the build.

The command also adds the address of a new article to `tests/published.txt`, and removes from `src/articles/` an image that no article shows any more, which the build refuses.

## Decisions

The main decisions behind the site are recorded in [`docs/adr/`](docs/adr/), each with its context, the decision and its consequences. Its [index](docs/adr/README.md) lists them all, with the date of each and which record supersedes which.

New work comes in through the [roadmap](docs/ROADMAP.md): an idea is captured, triaged, recorded in a decision when it changes the architecture or a rule, and queued as a stage with an exit criterion, done in pull requests.

## License

Three parts of the repository have three different terms:

- **The code** is released under the [MIT License](LICENSE-CODE): the templates' HTML structure, the CSS, the JavaScript, the scripts in `ci/`, the tests, the workflows and the Terraform in `infra/`.
- **The articles** are released under the [Creative Commons Attribution 4.0 International licence](LICENSE-ARTICLES) (CC BY 4.0): the Markdown files in `src/articles/`, with their titles and summaries, and the pages built from them. You may share and adapt them, commercial use included, as long as you credit Arthur Cei Corrêa, link to the licence and say whether you changed them. A passage by someone else quoted in an article keeps its own terms. Each article's page and its entry in the feed say so, in one sentence (`licence`, in `src/content/en.toml`).
- **Everything else is by Arthur Cei Corrêa, all rights reserved**, and covered by neither licence: the other texts of the site (`src/content/`), the CVs and the images, those shown in the articles included.

The fonts in `static/fonts/` and `src/fonts/` are not by Arthur Cei Corrêa and keep their own SIL Open Font License.
