# 20. CodeQL alerts that stop a merge, and the settings kept outside the repository

- Status: accepted
- Date: 2026-12-21, revised 2026-12-21
- Amends: [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md) (what the `Protect main` ruleset requires)
- Related: [ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md), [ADR 14](0014-terraform-plan-with-credentials-only-on-main.md), [ADR 19](0019-projects-from-github.md)

## Context

GitHub's code scanning has run CodeQL on this repository since 2026-11-25, in its default setup: there is no workflow file for it, and it was turned on under Settings → Code security. It has opened six alerts on `main`, for four distinct findings. Four were there when it was turned on. The other two were opened on 2026-12-10, both at line 73 of `src/js/language.js`, and are open on the date of this record: `js/client-side-unvalidated-url-redirection` (#7, of medium security severity) and `js/xss-through-dom` (#8, high). They are two of the first four found again: #3 and #4, the same rules at the same line, had been dismissed as false positives on 2026-11-30. CodeQL names an alert by a hash of its line and of the text after it, and a pull request that changed only comments near that line changed the hash: #3 and #4 were marked fixed, and #7 and #8 were opened in the same second (found in pull request 2 of the stage, which fixed the code).

Nothing stopped them. The `Protect main` ruleset requires a pull request and the **Validate** check ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)), and CodeQL's result is shown on a pull request without being asked for: a pull request with a new alert merges like any other, and so does the one the weekly workflow merges by itself ([ADR 19](0019-projects-from-github.md)).

Code scanning is also one of several security settings that are kept on GitHub and in no file. No record names them, and no difference in a pull request shows one turned off.

Stage H of the [roadmap](../ROADMAP.md) answers both. This record is its first pull request, written before the code, and three questions were put to GitHub's documentation for it. The answers are below, with what the documentation does not say.

## What GitHub's documentation says

The pages were read on 2026-12-21.

**1. Does the ruleset's rule for code scanning results work with CodeQL's default setup?** Yes, by every condition the documentation gives; no page says "default setup" by name.

- The rule can be used "if your repositories are configured with code scanning", and asks for a tool, chosen by name, with "CodeQL" as the example ([Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets), [Set code scanning merge protection](https://docs.github.com/en/code-security/code-scanning/managing-your-code-scanning-configuration/set-code-scanning-merge-protection)).
- The API's description of the rule adds one condition: code scanning "must be enabled and have results for both the commit and the reference being updated" ([REST API, rules](https://docs.github.com/en/rest/repos/rules)).
- Here the default setup reports its alerts and analyses under the tool `CodeQL`, and every push to `main` and every recent pull request has its three analyses (Actions, JavaScript and TypeScript, Python), as the API shows.

**2. Does the rule stop only the alerts that a pull request adds?** The documentation does not settle it.

- The rule's pages say that a merge is stopped when "a required tool finds a code scanning alert of a severity that is defined in the ruleset", when "a required tool's analysis is still in progress", or when "a required tool is not configured for the repository". None says whether an alert already open on `main` counts.
- What the documentation says about new alerts is about what a pull request shows, not about the rule: an alert appears there only if all its lines are in the pull request's difference ([Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts), [Triaging code scanning alerts in pull requests](https://docs.github.com/en/code-security/code-scanning/managing-code-scanning-alerts/triaging-code-scanning-alerts-in-pull-requests)).
- The stage does not need the answer: alerts #7 and #8 are closed in pull request 2, before the rule is turned on in pull request 4, so no alert is open on `main` when the rule starts. See [Not proven yet](#not-proven-yet).

**3. Does CodeQL run on a pull request opened by the GitHub App that changes only `src/pins.toml`?** Yes, by this repository's own record; the documentation says nothing against it, and nothing about Apps.

- The default setup scans "on each push to the repository's default branch", "when creating or committing to a pull request based against the repository's default branch, or any protected branch, excluding pull requests from forks", and on a weekly schedule ([About setup types for code scanning](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types)). It names no exception for who opens the pull request or for which files it changes. The weekly workflow's branch is in this repository, not in a fork.
- The three pull requests the App has opened, #96, #100 and #101, changed only `src/pins.toml`. Each has the three analyses and a `CodeQL` check, from the app `github-advanced-security`, green about a minute after the pull request was opened; **Validate** took about seven.

## Decision

**The `Protect main` ruleset also requires the results of code scanning, from CodeQL.** What [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md) decided stands: a pull request for every change, **Validate** green, no force push, no deletion and no bypass list.

**Every alert stops a merge.** The rule has two thresholds, and both are set to **All**: the one for security alerts, which have a security severity (critical, high, medium or low), and the one for the other alerts, which have only a level (error, warning or note). No alert is too small to be decided.

**A pull request with an alert does one of two things:**

- the code is fixed, and the alert closes by itself with the next analysis; or
- Arthur dismisses the alert on GitHub, with one of GitHub's reasons (false positive, used in tests, won't fix) and a comment that says why.

Claude may propose the reason and the comment, and never dismisses an alert. The rule is the same for every pull request: Arthur's, Dependabot's, and the one the weekly workflow opens, which waits for the result of code scanning as well as for **Validate** before the App merges it (pull request 3 of the stage, which amends the three conditions of [ADR 19](0019-projects-from-github.md) in its code and its tests).

**The settings kept outside the repository** are these, as they are on the date of this record:

| Setting | State | Where |
|---|---|---|
| Code scanning | CodeQL in the default setup: Actions, JavaScript and TypeScript, and Python; the default query suite; on every push to `main`, on every pull request to it and weekly | Settings → Code security |
| Secret scanning | On | Settings → Code security |
| Push protection | On | Settings → Code security |
| Dependabot alerts | On | Settings → Code security |
| Dependabot security updates | On | Settings → Code security |
| Private vulnerability reporting | On | Settings → Code security |
| The `Protect main` ruleset | Active on the default branch, with no bypass list: a pull request, **Validate**, no force push, no deletion; and the results of code scanning, once Arthur turns the rule on | Settings → Rules → Rulesets |
| The `github-pins` environment | Only `main` can use it ([ADR 19](0019-projects-from-github.md)) | Settings → Environments |
| Auto-merge | Off ([ADR 19](0019-projects-from-github.md)) | Settings → General |

Every one of them is Arthur's to change, the ruleset included. Claude changes no setting on GitHub.

**A setting turned off is noticed at triage.** At each triage ([ADR 13](0013-an-open-roadmap-instead-of-a-finite-plan.md)), Claude reads the settings with `gh api`, which only reads, and compares them with the table above. A difference is told to Arthur before the next stage is chosen: either the setting goes back, or this table changes, in a pull request. What is read:

- `repos/{owner}/{repo}/code-scanning/default-setup`: the state, the languages, the query suite and the schedule;
- `repos/{owner}/{repo}`: `security_and_analysis` (secret scanning, push protection and Dependabot security updates) and `allow_auto_merge`;
- `repos/{owner}/{repo}/vulnerability-alerts` and `repos/{owner}/{repo}/private-vulnerability-reporting`;
- `repos/{owner}/{repo}/rulesets`, and the ruleset it lists;
- `repos/{owner}/{repo}/environments/github-pins/deployment-branch-policies`.

One of them needs no reading: with the rule on, code scanning turned off stops every merge, since "a required tool is not configured for the repository" is one of the rule's three conditions.

## Not proven yet

- **Whether the rule passes with the default setup.** The documentation's conditions are met, and it does not name the default setup. Pull request 4 of the stage proves it both ways: a draft pull request that plants an alert cannot be merged, and a pull request without one can.
- **Whether an alert already open on `main` stops a pull request that does not touch it.** The documentation does not say. No alert is open on `main` when the rule is turned on, so the stage does not find out. If one appears later, from the weekly scan or from a new query, the first pull request after it shows which it is, and this record is revised with the result. Either way that alert is decided like any other: fixed, or dismissed by Arthur.
- **Which check the weekly workflow waits for** (revised on 2026-12-21, in pull request 3): the `CodeQL` check, from the app `github-advanced-security`. It is the one the documentation calls "Code scanning results"; the API names it after its tool. The `Analyze` jobs beside it, from GitHub Actions, only say that the analyses ran. On the head of every pull request of this repository, #1 to #109, that check ended in one of two ways: `success`, "No new alerts in code changed by this pull request", 89 times, the App's three pull requests included; and `neutral`, "3 configurations not found", five times, on pull requests of Dependabot's where the analyses did not run. The workflow merges only on `success`, and a check missing, unfinished, `neutral` or failed leaves the pull request open with its reason.
- **What that check looks like with an alert, and whether it is the whole of the rule.** No pull request here has had the check fail, so nothing in this repository shows it. The documentation says that the check fails for an alert of severity `error`, `critical` or `high`, and succeeds when every alert is lower; the rule here stops all of them, and no page says that the rule has a check of its own. So the check can be green and the merge refused. The workflow does not read the alerts, which would widen its token: when GitHub refuses the merge, it says so on the pull request, and the run fails. The planted alert of pull request 4 shows what the check and the rule do with one. The pull request that brought #7 and #8 to `main` had the check green: their line was not in its difference.

## Alternatives considered

- **Only the alerts of medium security severity or higher, and the errors.** Fewer stops, but a low alert, a warning or a note would reach `main` with nobody deciding it, which is what the stage is against. A higher threshold, high or more, would not have stopped #7.
- **CodeQL's check as a required status check**, beside **Validate**. It would say that the analysis ran, not that it found nothing: the `CodeQL` check of the pull requests that brought #7 and #8 was not asked for, and the rule for code scanning results exists to ask for the alerts themselves.
- **CodeQL's advanced setup**, a workflow file in the repository. The file would record the configuration in git, but it is one more workflow to pin and keep up to date ([ADR 7](0007-github-actions-pinned-by-commit-hash.md)), and the documentation gives no reason why the default setup cannot serve the rule ([ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)). Reopened if pull request 4 shows that it cannot.
- **A check in the weekly monitoring**, that reads the settings and opens a notice. It would notice within a week instead of at the next triage. But the documentation says that the `security_and_analysis` block is seen only with admin permissions, and without a token every one of these addresses but the ruleset's answers 401: the workflow's own token cannot be given the repository's administration, so the check would need a new credential that can read it, the App widened against [ADR 19](0019-projects-from-github.md), which keeps it to two permissions, or a personal token. The stage adds no secret, and a credential that reads the administration of the repository is heavier than what it would watch ([ADR 12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)).
- **Leave it as it is**, and read the alerts on the Security tab. That is how four findings reached `main` in a month, and how two of them, once dismissed, came back with nobody deciding them again.

## Consequences

- No CodeQL alert reaches `main` without a fix or a decision of Arthur's, with its reason kept on GitHub.
- Every pull request waits for CodeQL as well as for **Validate**. On the pull requests seen, CodeQL ends about a minute after the pull request is opened and **Validate** about seven, so the wait does not grow. Pull request 3 measured it on #96, #100, #101 and #109: the `CodeQL` check was complete 31 to 51 seconds after the pull request was opened or pushed, and **Validate** 404 to 452 seconds after.
- A false positive costs Arthur a dismissal, on GitHub, before the merge. A pull request of Dependabot's or of the weekly workflow with an alert stays open until then, and the weekly workflow says so on it.
- A dismissal lasts only while the text near the alert's line stays as it is. A pull request that changes that text, even a comment, has the alert opened again under a new number, and is stopped until the code is fixed or Arthur dismisses it once more. That is why a fix is preferred to a dismissal where a small and honest one exists. One dismissed alert is open to this on the date of this record: #2, `py/bad-tag-filter`, in `tests/test_static.py`.
- CodeQL's queries change with GitHub, not with this repository: a pull request can be stopped by a query that did not exist the day before. That is the price of the default setup, which pins nothing.
- If code scanning stops answering, at GitHub or because it was turned off, nothing merges until it is back or Arthur takes the rule out of the ruleset. The site keeps what it has published.
- A setting turned off can go unnoticed until the next triage. Between two triages, what protects `main` is the ruleset, which anyone can read and which no one can bypass, and the rule itself, which notices code scanning turned off.
- The table above is a second copy of what GitHub holds, and can go stale. The reading at triage is what keeps the two the same.
- Revisit this record if a triage finds a setting off that mattered in the meantime, if a credential that can read the settings exists for another reason, if GitHub lets a file in the repository hold them, or if the alerts become so many that deciding each one is a chore.
