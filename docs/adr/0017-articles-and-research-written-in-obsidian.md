# 17. Articles and research written in Obsidian

- Status: accepted
- Date: 2026-12-11, revised 2026-12-15 and 2026-12-16
- Supersedes, in part: [ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md) (the TOML header, the file name as the address, and images refused)
- Related: [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md), [ADR 15](0015-english-throughout-the-repository.md), [ADR 16](0016-content-that-comes-from-outside.md)

## Context

[ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md) made each article a Markdown file in the repository, `src/articles/<slug>.md`, whose name is its address, with a TOML header between `+++` lines. The owner writes in Obsidian, which stores notes as Markdown with a YAML header between `---` lines (its "properties"), names each file after the note's title, and has syntax of its own: links between notes (`[[note]]`), embeds (`![[note]]`), callouts (`> [!note]`), highlights (`==text==`), comments (`%%text%%`) and block references (`^id`).

Stage C of the [roadmap](../ROADMAP.md) has the owner publish from Obsidian with one command and one pull request, without creating files in the repository by hand, and puts research in the same collection as the articles. That changes four things ADR 11 decided: the header's format, where the address comes from, what the body may contain, and how a text enters the repository. [ADR 16](0016-content-that-comes-from-outside.md) says how imported content is treated; this record says what an article is from now on.

## Decision

**The header is YAML, as Obsidian writes it**, between `---` lines, read with PyYAML's safe loader (pinned, added in stage C): no YAML tags, no objects, only text, numbers, dates, booleans, lists and tables. The build checks the type of each field, so YAML's surprises (an unquoted `no` read as false, a date read as a date) are refused with a message, not published. The fields, in English ([ADR 15](0015-english-throughout-the-repository.md)):

| Field | Required | What it is |
|---|---|---|
| `title` | yes | the title, in English, with the language of passages marked as before |
| `slug` | yes | the address, `/en/articles/<slug>/`; lowercase letters, digits and hyphens |
| `date`, `updated` | `date` yes | publication and revision dates, as before |
| `kind` | yes | `article` or `research` |
| `category` | yes | one category, from a list kept in the repository |
| `tags` | no | a list of tags |
| `summary` | yes | a table with the summary in `en`, `pt`, `es` and `it`, as before |
| `publish` | yes | `true` for the note to be imported; any note without it stays out |
| `cv`, `linkedin` | no | as before |

**What separates an article from research** (revised on 2026-12-15).

- An **article** tells of a work or argues a thesis. It may cite references, and they support what its author says.
- **Research** starts from a question and shows the investigation that answers it: the question, how the answer was looked for (what was read, measured or tried), what was found and what is left open, so that a reader can check it or do it again.

The subject, the length and the number of references do not decide. If the text still stands with the investigation taken out, it is an article.

By it, the two texts published before the field existed are articles, as decided on 2026-12-12: *A Personal Website Built Like a Production System*, whose category is DevOps, tells of a project; and *From Purism to Prudence*, in Philosophy of technology, argues a thesis, with references that support it.

**The slug is a field, no longer the file name.** The file in the vault keeps its title as its name. The name is written with each accent and its letter as one character (Unicode NFC): some systems write them as two, which look the same on the screen, and a link that names the note would not find the file; the build refuses such a name (revised on 2026-12-16). The slug must be unique across the collection, articles and research alike, which share one address space, `/en/articles/<slug>/`; the build refuses two notes with the same slug ([ADR 16](0016-content-that-comes-from-outside.md)). A published slug still never changes, and `tests/published.txt` only grows. The two current articles keep their addresses: their slug is their current file name.

**The body is CommonMark, as before, with what research needs**, each piece from a pinned plugin or library, rendered by the build, with no JavaScript on the page:

- footnotes, from the footnote plugin of mdit-py-plugins, already pinned;
- code highlighted at build time, with classes styled in the site's CSS (no `style=` attribute, [ADR 2](0002-content-security-policy-in-a-meta-tag-with-self.md)). A long line scrolls inside its block, which the keyboard reaches; the price is one stop of the Tab key for each block, even a short one;
- images, served by the site itself, with alternative text required; the build refuses an image without it, or one that is not in the repository ([ADR 4](0004-no-third-party-resources-and-no-analytics.md)). The build reads the image's width and height from the file, so that the text does not move while the image loads, and refuses a file whose size cannot be trusted: a damaged one, one whose content is not what its name says, and one stored turned, which the browser would turn back (revised on 2026-12-15). It also refuses an image that carries anything not needed to show it (revised on 2026-12-16): its metadata (EXIF, XMP, texts, a date, a thumbnail), which can say where, when and with what it was made and would be published unseen; a block the build does not know; and bytes after the end of the image. What is accepted is a list, in `ci/images.py`: the image itself, its transparency, its colours, the colour profile among them, and its density. And it refuses an animated PNG or WebP, which would play with no way to stop it (WCAG 2.2.2);
- links between notes, `[[note]]` and `[[note|text]]`, converted into links to the article with that note's slug. A link to a note that is not published is refused, since it would lead nowhere.

**The rest of Obsidian's syntax is refused, with the file and the line**: embeds, callouts, highlights, comments, block references and tags written in the body. Refusing is safer than passing it through as text: a comment (`%%…%%`) is usually something its author meant to keep private.

**What Obsidian renders and the site does not is refused as well** (revised on 2026-12-15): strikethrough, a task list, a table, a formula and an HTML tag, which would be published as the characters they are written with; and reference links, though CommonMark has them, since a definition that no link uses is dropped without a word and a link without its definition is published as it is written. A link is written with its address, `[text](https://…)`. Raw HTML is still escaped, behind the refusal.

**A note enters the repository only through the importer**, `ci/obsidian.py`, run on the owner's machine. It reads one publishing folder of the vault and nothing else, ignores every note without `publish: true`, runs the personal-data detector on what it copies, writes the files into `src/articles/` and opens a pull request. The pull request and the **Validate** check stay the only way to the site ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)).

**How the importer does it** (revised on 2026-12-16).

- **The folder.** Its path is in the local configuration of git, `obsidian.folder`, which is never committed; without it the importer stops. The folder is read without its subfolders, and a link in it is refused, not followed. An image comes only from that folder: Obsidian finds one anywhere in the vault, and the importer does not look for it there, since the rest of the vault is private.
- **All or nothing.** One note that is refused stops the whole import, since notes link to each other. A note without `publish: true` stops nothing, unless its header cannot be read: then nothing tells whether it is to be published.
- **The rules are the build's.** The files are written into a temporary git worktree of `main`, and `main`'s own build runs there. The importer has no second list of what a note may have, and the owner's working folder is neither read nor changed.
- **Nothing is sent without a yes.** The repository is public, so the push already publishes the text. Before it, the importer shows the files and the whole difference, and waits for the owner to type `yes` at the keyboard. No option skips this.
- **One branch, `obsidian-import`,** never forced. While its pull request is open, another import is one more commit on it, whose files are `main`'s and the vault's: a note taken back leaves the pull request too, though not the history of the branch. If the branch has a commit the importer did not make, it stops.
- **What only the repository has is not undone.** The importer compares the note with each version of the article on `main`. If the closest is not the latest, and a change after it did not come from an import, it stops and shows that change, to be copied into the note. A fix copied only in part may pass; the difference shown before the yes still has it.
- **The sync.** A file that is not on the disk yet, a folder that changes while it is read and a conflict copy with the same slug stop the import. A note cut in half by the sync looks like a shorter note, and only the difference shows it. Whether Google Drive marks a file it has not downloaded with the attributes the importer looks for was not checked; a folder kept available offline does not depend on it.
- **Two things beyond the notes and their images.** It adds the address of a new article to `tests/published.txt`, and it removes an image that no article shows any more, which the build would refuse. It never removes an article, and refuses an import in which a published address would disappear.

**The feed and the structured data** (decided on 2026-12-15). Each entry of the feed carries the licence, and neither the kind nor the category. The structured data of an article's page has no `license`, since a bare address has no room for the two exceptions, what is quoted from others and the images; and research is an `Article` there too, since `ScholarlyArticle` would suggest an academic publication.

**What ADR 11 decided and this record does not touch still holds:** Markdown rendered by markdown-it-py with raw HTML escaped, the language of passages as the only markup in the title, articles in English with their summaries in four languages, the article page and the lists, the Atom feed and its `tag:` identifiers.

## Alternatives considered

- **Keep TOML, and convert in the importer.** The build would not change, but the note in Obsidian and the file in the repository would be two formats of the same text, and fixing a typo in the repository would mean converting back.
- **A YAML subset parsed by hand.** No new package, but YAML is larger than it looks (quoting, multi-line text, lists in two styles), and a hand-written parser would fail where Obsidian writes something valid.
- **`publicar`, the name the roadmap first used.** Notes may already carry it, but every other name in the repository is in English ([ADR 15](0015-english-throughout-the-repository.md)); a note is renamed once.
- **Separate addresses for research**, such as `/en/research/<slug>/`. A second list, a second address space and its tests, for a distinction the `kind` field already shows on the page. It can come later, with its own record, if research grows apart from articles.
- **An ignored file in the repository for the folder's path** (2026-12-16). Each worktree would need its own copy, and one mistake in `.gitignore` would publish it; git's local configuration is shared by the worktrees and cannot be committed.
- **Searching the vault for an image**, as Obsidian does (2026-12-16). The importer would read the folders of the private notes, to save moving one file.
- **A record of each import**, to know what the repository changed since (2026-12-16). One more file to keep true; the history of `main` already has every version.
- **Obsidian Publish.** Already weighed in [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md): it would not keep the domain, the visual identity and the security policy together.

## Consequences

- Writing is done in Obsidian; the repository receives files only from the importer, and a note stays private until its header says `publish: true`.
- One package is added in stage C (PyYAML), and possibly one for highlighting, both pinned. The image processing that ADR 11 named as a reason to revisit the choice of a generator does not happen: images are copied as they are; the build checks their name, their alternative text and that the file is a whole, still PNG, JPEG or WebP with nothing in it but the image, and reads its size, and it neither decodes nor changes them: metadata is refused, and not taken out.
- The two current articles are migrated to the YAML header in stage C, without changing address; the tests in `tests/published.txt` prove it.
- A note that uses Obsidian syntax the site does not render is refused, and the owner rewrites that passage; the list of what is refused is in the build, which the importer runs, with a test for each.
- `gh` must be signed in on the machine that runs the importer, and the commits carry GitHub's noreply address; both are checked before anything is read.
- Revisit this record when a text is to be translated (ADR 11's condition still holds), or when research needs a page of its own.

## What was checked in Obsidian

The refusals follow what Obsidian does with a text. These are the readings they rest on, with what the build does about each; the code keeps the result, in `ci/obsidian_syntax.py`. They were in the roadmap until stage C was done (moved here on 2026-12-16).

**On 2026-12-14**, in Reading view and, for the tags, in the Tags pane as well, with the default settings:

- **Comments.** `%%…%%` on a line indented by four spaces is shown as a block of code, not hidden, and the build publishes it as one. One `%%` with no pair hides nothing; the build refuses it all the same, and the message says how to write it.
- **Footnotes.** The second paragraph of a footnote is in the body if it is indented by two spaces, and in the note if it is indented by four; and `^[the note]` works. The build reads all three the same way.
- **Tags.** `[#tag]`, `#c9a227` and `#_tag_` are tags, and the build refuses them. These are not, and the build accepts them: `word#tag`, `#62`, `«#tag»`, `¿#tag?`, `(#tag)`, `"#tag"`, `“#tag”`, `—#tag`, `key:#tag`, `x=#tag`, `a|#tag`, `-#tag`, `_#tag`, `/#tag`, `é#tag`, `»#tag` and `¡#tag`. The last six were checked later that day, with `x #tag`, which is a tag, as the control, in a vault that is not on the default settings (it has at least one community plugin, an editing toolbar); tags are read by Obsidian's core, so it should not matter.
- **Images.** An image written by its bare name is found anywhere in the vault, not only beside the note.

**On 2026-12-15**, in version 1.15.1, in Reading view, in a new vault with the default settings and no plugin:

- **One `~`** strikes nothing: `~single~`, `~two words~`, `a~b~c`.
- **A formula** opens at a `$` with no space after it and closes at the first `$` with no space before it and no digit after it, over a line break too, and passes over a `$` that cannot close it. So `$5 and then $10`, `$5-$10`, `R$ 50 and R$ 60` and `$HOME and $USER` are text, and `$5 (about R$ 27)`, `$5 and $6, then R$ 7` and `$HOME/$USER` are formulas. A no-break space is no space for it: written with one, `R$ 50 and R$ 60` is a formula, shown as an error. `$$` with no pair is text, and the build refuses it all the same. In an address written as text a `$` opens no formula, and closes one opened before it.
- **A task** is any one character in brackets at the start of an item and then a space or a tab, `[-]` and `[1]` too, and `- [ ]` with a space and nothing more. `[T]he`, `[x]` alone and `[x]` with a no-break space or a line break after it are text, and the build refuses the last three, since the parser drops the space at the end of a line and they cannot be told from a task.
- **An HTML tag** is what CommonMark reads as one: `<j k=l, m>` is hidden, and `Map<String, Integer>`, `<foo_bar>`, `<g.h>` and `<b c, d>` are text; the build refuses the last one.
- **A table** has a bar in its line of dashes: `| a`, `a |` and `| a |` over `---` are headings, and `a |` over `:---` is text, which the build refuses.
