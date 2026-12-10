# 15. English throughout the repository

- Status: accepted
- Date: 2026-12-10
- Amends: [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md), the name of the required status check

## Context

The documentation, the ADRs and the commit messages are in English. The code was not: the comments, docstrings and error messages in `ci/` and `tests/`, the comments in `src/`, the workflows' job and step names, the Terraform record comments and rule names, and [`PLAN.md`](../PLAN.md) were in Portuguese. Someone reading the repository had to switch languages from one file to the next, and the tests that stage B of the [roadmap](../ROADMAP.md) rewrites would have been written in Portuguese too.

Stage F of the roadmap first proposed translating the code but leaving four things as they were: the job names, because the `main` ruleset requires **Validar** by name ([ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md)); anything that would change the Terraform plan; identifiers tied to state on GitHub; and `PLAN.md`, as history. On 2026-12-10 Arthur decided against those exceptions.

## Decision

**Everything in the repository is in English, except the site's content in Portuguese, Spanish and Italian.** That content is the texts in `src/content/{pt,es,it}.toml` (their comments, notes for whoever edits them, are in English), the summaries of the articles in those languages, the translated page addresses (which never change once published), and the strings in the tests that are compared against it. Proper names and Latin stay as they are.

This includes what the first version of stage F left out:

| Where | Before | After |
|---|---|---|
| `site.yml` jobs | Validar, Publicar, Conferir no ar | **Validate**, Publish, Verify live |
| `monitor.yml` | workflow Monitoramento, job Verificar o site no ar, label `monitoramento` | Monitoring, Check the live site, label `monitoring` |
| `infra.yml` | workflow Infraestrutura | Infrastructure |
| `dependabot.yml` | group `auditoria` | `audit` |
| Page markup | `id="conteudo"`, `id="topo"` | `id="content"`, `id="top"` |
| `infra/` | record comments and rule names and descriptions | the same, in English |
| GitHub | ruleset **Proteger main**, requiring **Validar** | **Protect main**, requiring **Validate** |
| `docs/PLAN.md` | in Portuguese | in English, still the record of stages 0 to 15 |

**The required check is now Validate.** The rest of [ADR 6](0006-one-pull-request-per-change-with-required-pipeline.md) stands: a pull request for every change, the check required, no force pushes, no bypass list.

## Consequences

- The pull request that renames the job cannot pass the old ruleset, because **Validar** never reports on it. The switch happens once, in this order: the pull request runs green as **Validate**; the ruleset is changed to require **Validate**, and renamed **Protect main**; then the pull request is merged. Any other open pull request has to run again after that, so the new check reports on it.
- The Terraform plan on `main` after the merge shows in-place updates to the DNS records' comments and to the two rulesets' names and descriptions. As always, Arthur applies them by hand ([ADR 10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md), [ADR 14](0014-terraform-plan-with-credentials-only-on-main.md)). A plan that replaces a resource instead stops the apply.
- The `monitoring` label replaces `monitoramento`. The old one never existed on GitHub, because the monitoring had never failed; the workflow creates the new one the first time it does.
- The skip link and the back-to-top button now point to `#content` and `#top`. Nothing outside the site links to those fragments.
- The earlier ADRs keep their wording, and so do the job names they cite; this record maps them to the new ones.
- A new file, comment or message is written in English from the start. A test string stays in another language only when it is compared against the content.
