# 12. Proportionality: nothing heavier without a concrete trigger

- Status: accepted
- Date: 2026-12-02
- Amended by: [ADR 19](0019-projects-from-github.md): an automation does not merge by itself just because the check passed. Only a change of the list of the pins does, merged by the workflow that opened it, with GitHub's auto-merge setting off; every other automation waits for the owner

## Context

This is a personal site, kept by one person at almost no cost: a domain, the free Cloudflare plan, GitHub Pages and GitHub Actions. A Python script builds it from Jinja2 templates and TOML content ([ADR 5](0005-jinja2-and-toml-instead-of-a-site-generator.md), extended by [ADR 11](0011-articles-in-markdown-in-english-built-by-the-same-script.md)). Its pages load nothing from third parties ([ADR 4](0004-no-third-party-resources-and-no-analytics.md)), under a strict Content Security Policy ([ADR 2](0002-content-security-policy-in-a-meta-tag-with-self.md)), and nothing reaches `main` without a pull request that passed the **Validar** check ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)).

New ideas keep arriving: projects read from the GitHub profile, articles and research written in Obsidian, an AI assistant, another host. Each comes with a heavier option at hand: a site generator, a framework with server functions, a headless CMS, Obsidian Publish, an AI service called while the visitor waits, or a looser `main` ruleset so that a bot can merge on its own.

On 2026-12-01 a review of the whole project, kept outside this repository, compared reforming the current base with starting over on one of those options. It found that the base takes the ideas with a pattern it has already used once, for the articles: a module that loads the data, a data file, an entry in the page table of `ci/build.py`, and a template that extends `src/layout.html`. The hard parts of the ideas (four languages, addresses that never change, the security policy, deciding what comes in from outside) would have to be solved again on any base.

Without a written rule, every idea reopens the same question with the same arguments. This record writes the rule down.

## Decision

**Nothing heavier than the current base is adopted without a concrete trigger.** The heavier options already weighed are named here, each with the trigger that would reopen it:

| Not adopted | What would reopen it |
|---|---|
| A site generator or a framework in place of the build | The owner gives up the parity of the interface in four languages, or the CVs printed from the same content as the pages: most of what the script does that a generator does not. Or the extension pattern fails in practice: a new kind of page needs more than half of the existing templates changed, or a large part of the tests rewritten. |
| A server function, such as a Cloudflare Worker | A runtime AI trigger (next row), or another feature that cannot be built ahead of time and that the owner wants on this domain rather than in a project of its own. |
| AI at run time: an assistant or semantic search on the site | The site holds more than about 20 texts, so that reading is no longer the quickest way to find something; or an AI project of the owner's needs a live showcase. Even then: a spending cap without automatic top-up, a route that fails closed, pages that work without it, and [ADR 4](0004-no-third-party-resources-and-no-analytics.md) revised for that route alone. |
| A headless CMS, Obsidian Publish or a similar hosted publishing service | None foreseen. None of them keeps the domain, the visual identity and the security policy together, and publishing from Obsidian needs only a small importer that opens a pull request. |
| Giving up the `main` ruleset to make automation easier | None. An automation goes through a pull request and the **Validar** check like any other change, with its own credentials (a GitHub App) and auto-merge after the check. Changing that means superseding [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md), not working around it. |

AI where it is cheap, predictable and reviewed is outside this table: drafting and translating texts with an assistant, while writing, through a pull request that the owner reads. That is already the practice, and it adds nothing to the site.

**The test a new idea passes at triage** ([ADR 13](0013-an-open-roadmap-instead-of-a-finite-plan.md)), whenever it adds a tool, a service, something running while the visitor waits, or a recurring cost:

1. **Trigger.** Is there a concrete need today (content that exists, a problem visitors have, a limit that was measured), and not one only expected?
2. **Fit.** Does it fit the base's extension pattern, or is it clear why it cannot?
3. **Cost.** Is the recurring cost zero, or within a ceiling the owner set beforehand, and is the upkeep something one person sustains?
4. **Rules.** Does it keep ADRs 2, 4 and 6, the interface in four languages and the rule that the content is true? If not, the record that revises the rule comes first, accepted before the code.
5. **Failure.** If the new piece fails, does the site keep working and keep its promises (no cookies, nothing sent anywhere)?
6. **Something smaller.** Was a smaller way to the same result compared, and why is it not enough?

An idea that fails a question goes on hold, with the trigger that would bring it back written next to it in the roadmap, or is dropped, with the reason.

## Alternatives considered

- **No rule: each idea judged as it comes.** That is how the plan went from stage 8 to stage 20 in less than a week, and how each heavier option had to be weighed again with the same arguments.
- **Moving now to a generator, or to a framework with server functions,** to be ready for whatever comes. It would rebuild what already works, and the review found it about twice the effort for the same ideas, without making any of them cheaper.
- **A list of banned technologies, with no triggers.** Shorter, but a ban without a reason ages badly; a trigger also says when to look again.

## Consequences

- What a generator gives for free keeps being written by hand, in the build script and its modules (about 720 lines in `ci/build.py` and `ci/articles.py` when this was decided). The articles showed that cost to be small.
- The pieces the current ideas need are not heavier in the sense of this record: a GitHub App, import scripts that run in a workflow or on the owner's machine and open a pull request, a private repository for drafts. They add no server, no recurring cost and nothing that runs while the visitor waits.
- Every idea on hold in the roadmap carries its trigger. Reaching a trigger reopens the question in a new record; it does not decide it.
- Revisit this record if the constraints behind it change: more people working on the site, a budget for hosting, or a site whose purpose becomes an interactive feature rather than its content.
