# 13. An open roadmap instead of a finite plan

- Status: accepted
- Date: 2026-12-02
- Related: [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md), [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)

## Context

The site was redesigned by following [`docs/PLAN.md`](../PLAN.md), a plan of stages from a beginning to an end: split a single page of some 1,400 lines into templates, content files and tests, with no difference a visitor would notice (stages 0 to 7). The instructions for the AI assistant that works on the repository said: do the requested stage, nothing beyond it. That rule worked while the plan had an end.

The work kept bringing what the plan had not foreseen: the typography (stage 8), the domain and Cloudflare (9), the thanksgiving page (10), privacy (11), articles (12 to 14), the CodeQL alerts (15), and five more stages written and not yet done (16 to 20). Each was appended to a plan written as finite, so each new idea arrived as an exception to it. The ideas now on the table, projects read from GitHub and articles and research published from Obsidian, are not stages with an end but lines of work that will keep going.

On 2026-12-01 a review of the whole project, kept outside this repository, found the code sound and every extension so far cheap, and recommended reforming the current base rather than starting over. What no longer fits is how the work is conceived.

## Decision

**The project is continuous, and work enters through [`docs/ROADMAP.md`](../ROADMAP.md).** The roadmap holds the ideas waiting for triage (Capture), the stages to do (Queue), the ideas accepted but waiting for a trigger (On hold), the ideas turned down (Dropped) and the work done (Done).

**An idea follows one cycle:**

1. **Capture.** One line in the roadmap: the date, the idea in a sentence and where it came from. Nothing is discussed or built there.
2. **Triage.** The owner decides: dropped, with the reason; on hold, with the trigger that would bring it back; part of a stage already in the queue; or a new stage. Triage applies the test of [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
3. **A decision record**, when the idea changes the architecture or a rule (those in `CLAUDE.md` or in a record): accepted before the code.
4. **A stage** in the queue, with a goal, what changes and an exit criterion that can be checked. Its detail is written when the stage is opened, not before.
5. **Pull requests**, one per change, through the required check ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)). The pull request that meets the exit criterion moves the stage to Done, with the pull request numbers.

**An idea that comes up in the middle of a task is captured, not built.** It is written in the roadmap's Capture section, in a commit of its own on the task's branch, and the pull request says so. The task keeps its scope.

**Small fixes skip the cycle.** A fix that changes no rule and no architecture, such as a typo, a broken link or a dependency update from Dependabot, needs no stage: it goes straight to a pull request, through the same required check.

**The plan stays where it is, as history.** `docs/PLAN.md` keeps its path and its stage numbers. Stages 0 to 15 are done. Stages 16 to 20 move to the roadmap's queue, as stage E; their text in the plan remains their specification, except stage 19, to be rewritten before it is done, and stage 20, blocked until the owner decides how the site presents the owner's profile. "Stage N" in records, comments and tests keeps meaning a stage of the plan.

## Alternatives considered

- **Keep appending stages to the plan.** No new document, but the plan keeps a beginning and an end that the project no longer has, and each new idea stays an exception.
- **GitHub issues for capture.** An idea could be written from a phone, without a commit. But issues live outside git, where the assistant working on the repository does not see them unless it asks; they would need a label set up in the repository's settings; and each idea the assistant captured would be an action outside the repository, to be approved one by one.
- **A capture file of its own.** Fewer conflicts between branches that touch the roadmap, but two documents to read. With one person and one stage at a time, conflicts are rare.
- **Renaming the plan**, for example into a history folder. Clearer that it is past, but a published article links to `docs/PLAN.md` on GitHub, and several records, comments and tests cite its stages.
- **A new repository with a new plan.** It would lose the public history, which is part of what the portfolio shows, and the repository's settings, for a problem that is in the documents, not in the code.

## Consequences

- An idea costs one line and one commit, and nothing more until triage.
- A pull request may carry, besides its task, a captured idea in its own commit, named in the description.
- The roadmap changes in most pull requests that finish a stage; it is the one place that says what comes next.
- Triage belongs to the owner. The assistant may propose a destination, never decide it.
- Code comments and tests written from now on cite the decision record or the pull request, which outlive the queue, rather than a stage letter.
- [`CLAUDE.md`](../../CLAUDE.md) says how work comes in and what to do with an idea in the middle of a task; its commands and rules did not change.
