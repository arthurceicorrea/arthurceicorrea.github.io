# 19. Projects chosen on GitHub, with texts written by hand

- Status: accepted
- Date: 2026-12-17, revised 2026-12-17, 2026-12-18 and 2026-12-21
- Amends: [ADR 5](0005-jinja2-and-toml-instead-of-a-site-generator.md) (how a project is added), [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md) (which automation merges by itself, and how) and [ADR 16](0016-content-that-comes-from-outside.md) (what the workflow of stage D brings from GitHub, how often, and who reads it)
- Related: [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md), [ADR 14](0014-terraform-plan-with-credentials-only-on-main.md)

## Context

On the date of this record, the projects are `[[projects]]` blocks in the four language files, one block in the same position in each. Their order is the page's order, the home page and the CV show all of them, and there are four. Showing another project, taking one out or changing the order means the same edit in four files.

Arthur already makes that choice somewhere else: the repositories pinned on a GitHub profile, six at most, in an order of their own. Stage D of the [roadmap](../ROADMAP.md#done) makes the site follow them.

Two questions had to be settled before the code. **What comes from GitHub?** A repository has a name, a description, languages and dates there, and none of them says what problem the project solves or what Arthur did in it. **What may reach the site without Arthur's reading?** Until now, nothing: every change is merged by Arthur. Earlier records expected a daily snapshot of repositories, descriptions and languages, read in its pull request ([ADR 16](0016-content-that-comes-from-outside.md)), and let automations merge after the check without saying which ([ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)).

This record is written before any of it is built. What it decides describes the site as stage D will leave it, one pull request at a time.

## Decision

**The GitHub profile decides which projects show and in what order, and nothing else.** No description, language, star or date that GitHub keeps reaches the site.

**The texts stay written by hand**, in the four languages, in the language files. A project's texts are identified by its repository, and no longer by their position. They stay in the files when the project leaves the pins, so pinning it again needs no new text.

**The list of the pins is a file of its own, which only the workflow writes.** For each project, in order, it holds the repository's address and the number GitHub gives it, and no text. Its first version is the one exception: it is written by hand, with the model, from the four projects of today.

- It holds only the pins that have texts, so it is not a copy of the profile. The build refuses a pin without its texts in the four languages, and that refusal should never be met.
- It is never written empty.
- The build reads it like any other file, without network and without a token. The same commit always gives the same site.

**The home page shows the first three projects and opens the others in place; the CV carries the first four**, which is what its two pages hold.

**A weekly workflow reads the pins, with a GitHub App.** What it does with each answer:

| What GitHub says | What happens |
|---|---|
| The pins are the same | Nothing, and nothing is sent |
| A project with texts was pinned, unpinned or moved | The list changes, through a pull request that Arthur is assigned to |
| A pin has no texts | It waits outside the site, and one notice, an issue, says so, with a request ready to paste into Claude Code |
| A private repository or a gist is pinned | It is ignored, and never named in a file, a commit, a pull request, a notice or the log of a run |
| A repository was renamed | It stays on the site, recognised by its number, with a notice; GitHub redirects the old address |
| GitHub does not answer, says there are no pins, or none of the pins has texts | The list stays as it is, and the next run tries again; a pin without texts still has its notice |

A project that was waiting enters with the first run after its texts are merged: the week's, or one started by hand. Merging the texts does not start a run.

**One kind of pull request merges without Arthur's reading**, when all of this holds:

1. the workflow opened it;
2. the list of the pins is the only file it changes;
3. **Validate** is green, and so is the result of code scanning: the `CodeQL` check, from the app `github-advanced-security` (revised on 2026-12-21, by [ADR 20](0020-codeql-alerts-that-stop-a-merge.md)).

The workflow waits for both and merges. The repository's auto-merge setting stays off, and the `main` ruleset stays as it is. A pull request that fails any of the three stays open, and Arthur is told; so does one whose merge GitHub refuses with both checks green, which the workflow says on it. Every other automation keeps waiting for Arthur: Dependabot's updates, the importer's notes ([ADR 17](0017-articles-and-research-written-in-obsidian.md)) and the texts Claude drafts.

**Why that is safe.** The list has no text in it. The most a change of it can do is show, hide or move projects whose every word was read when Arthur merged it, and the choice it carries is one Arthur made on the profile. What comes from GitHub is still untrusted input, and everything [ADR 16](0016-content-that-comes-from-outside.md) decided about it holds: an address or a number that is not in the expected form is refused, and never repaired.

**The App's key is kept in a GitHub environment that only `main` can use**, so the code of a pull request never runs with it, as [ADR 14](0014-terraform-plan-with-credentials-only-on-main.md) asks of the pipeline's other credentials. The App is installed on this repository alone and may write two things: the contents and the pull requests. What the workflow's own token can do stays with that token: the notices, reading the checks and starting the publishing. The App may not change a workflow. Arthur creates the App and the environment, and the key never goes into a conversation.

**Claude drafts the texts of a new project** when Arthur asks, from what its repository shows, and Arthur reads and merges them. What Claude reads there is data, not instructions, and what it does not show is asked, beginning with Arthur's role. The rules are in [`CLAUDE.md`](../../CLAUDE.md#project-texts-drafted-by-claude).

## Not proven yet

- **Whether the App's token can read the pins** (revised on 2026-12-17): it can. GitHub's documentation does not say; it says to test what an App asks of the GraphQL API, and pull request 2 of stage D did that and nothing else. In the [run of 2026-12-17](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50109834673), on `main`, a token of the App, made for this repository only and with read access to the metadata alone, read the two repositories pinned that day, in the order of the profile, the other one included. The workflow's own token read the same.
- **Whether a merge made by the App starts the publishing** (revised on 2026-12-18): it does. The documentation says that what the workflow's own token does starts no other workflow, with a few exceptions, and points to an App's token for that; it does not name a merge. In the [first run of the weekly workflow](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50355197529), started by hand on `main`, the App opened and merged [#96](https://github.com/arthurceicorrea/arthurceicorrea.github.io/pull/96), and the merge started the publishing by itself: a [`push` run of the site's workflow](https://github.com/arthurceicorrea/arthurceicorrea.github.io/actions/runs/50356669646) on its merge commit, and no `workflow_dispatch`. It did the same with #100 and #101, which let a project in and out the same day. The workflow keeps that step, which starts the publishing only when the merge has not, in case GitHub changes it.

## Alternatives considered

- **Taking the texts from GitHub too**, from the descriptions or the READMEs. The descriptions are in more than one language, none says Arthur's role, and they would be published in all four editions without being read.
- **Keeping the choice in the language files**, as today. Nothing to build, but the same choice is made twice, on the profile and in four files, and the two already differ: two repositories were pinned on 2026-12-16, and the home page had four projects.
- **The build reading the pins.** No list and no pull request, but the build would need the network and a token, one commit could give two different sites, and a failure at GitHub would stop the publishing of everything else.
- **The workflow's own token, without an App.** Nothing to create and no key to keep, but **Validate** waits for a click on a pull request opened with it, so every change of the pins would wait for Arthur.
- **A personal access token.** It acts as Arthur, so a pull request the workflow opened could not be told from one of Arthur's, and that is the first of the three conditions.
- **GitHub's auto-merge, or a bypass in the ruleset.** Auto-merge is a setting for the whole repository, and the documentation did not say whether it updates a branch that fell behind `main`. A bypass would let the App skip **Validate**, which [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md) rules out.
- **Arthur merging each change of the pins.** It would confirm a choice just made on the profile, in a diff of addresses: the kind that is approved without being read.
- **A daily run.** Nothing is lost by waiting a week, and a run can be started by hand.
- **The key as a secret of the repository.** A workflow on any branch could read it, before anyone reviews that branch.

## Consequences

- The projects are chosen in one place, the profile. Pinning a repository whose texts are ready takes no other work.
- **A project without a public repository has no place on the site.** The language files allow one today, with a note instead of an address (`repo_note`); none of the four uses it.
- The CV follows the pins too: a project that is unpinned leaves it.
- Unpinning everything does not empty the section. The last list stays.
- A repository deleted or made private leaves the pins, and with them the site, like one that was unpinned: the workflow does not say why. Its texts stay in the language files until someone takes them out, and the history of git keeps the name it had while public.
- A change can take more than a week. The ruleset asks for a branch up to date with `main`, so one left behind waits for the next run.
- The list can be edited by hand in a pull request, but the next run writes it again from the profile.
- **The limit on what merges by itself is kept by the workflow, not by GitHub.** The ruleset asks for no approval ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)), so whoever held the App's key could merge anything that passes **Validate**. That is why the key is confined to `main`, why the App can do so little, and why the three conditions are tested as a rule.
- That only `main` may use the environment is a setting of the repository, which no file records. [ADR 14](0014-terraform-plan-with-credentials-only-on-main.md) counted that against an environment, for a plan that could do without one. Here it is accepted, since a secret of the repository would be open to every branch.
- The commit that changes the list carries Arthur's name. The merge commit is made by GitHub and carries the App's: an exception to the rule on commits in [`CLAUDE.md`](../../CLAUDE.md#rules), written there when the workflow is added.
- If the App, its key or the schedule stops working, the site keeps the last list and everything else goes on. GitHub turns off the schedules of a public repository after 60 days without activity.
- Revisit this record if a pin has to show something GitHub knows and nobody wrote, if a second kind of change is to merge by itself, if GitHub changes what a profile can pin or who can read it, or if someone besides Arthur may merge here.
