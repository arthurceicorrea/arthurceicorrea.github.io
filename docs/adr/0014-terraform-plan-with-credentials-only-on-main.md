# 14. Terraform plan with credentials only on main

- Status: accepted
- Date: 2026-12-03
- Supersedes: the part of [ADR 10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md) that runs `terraform plan` on every pull request that touches `infra/`

## Context

[ADR 10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md) has every pull request that touches `infra/` run `terraform fmt`, `validate` and `plan`, the plan with the pipeline's read-only credentials: a Cloudflare token that reads this zone, and an R2 key that reads the state bucket.

A plan is not a passive read of the code it plans. It downloads the providers the lockfile names and runs their code, and it evaluates data sources, some of which (`external`, `http`) run a program or call an address chosen by whoever wrote the code. A pull request that changes `infra/` can therefore run what it wants with those credentials in its environment, and send them anywhere. Forks and Dependabot get no secrets, so today that means a pull request opened from a branch of this repository.

Until now only Arthur opened such branches. Stage A of the [roadmap](../ROADMAP.md) prepares the pipeline for automations: assistant sessions already open pull requests, and stage D adds a GitHub App that will. Both write code that Arthur reviews after it is written, and a branch opened by either gets the secrets. The credentials only read, so a leak could change nothing at Cloudflare ([ADR 10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md)), but it would still expose the zone's settings and the state, and nothing in the pipeline should depend on every pull request being harmless.

## Decision

**The plan with credentials runs only on `main`**, after the merge: on a push to `main` that touches `infra/` or the workflow, and on a manual run from `main`. A pull request still runs `terraform fmt` and `terraform validate`, without the state and without any secret.

**Each secret reaches only the step that uses it**: the R2 key, the steps that read the state (`init` and `plan`); the Cloudflare token, the `plan` step. The job only learns whether they exist.

Before merging a change to `infra/`, Arthur can see its plan by running `terraform plan` on the branch, on his machine ([`infra/README.md`](../../infra/README.md)). After the merge, the plan on `main` is in the run summary, and it must match the plan Arthur makes before applying.

## Alternatives considered

- **Keep the plan on pull requests, behind an approval**: the secrets in a GitHub environment with Arthur as required reviewer, the plan job waiting for him on each pull request. The plan would stay in the pull request, but the pull request's code would still run with the credentials, after a click; in a project of one person that click soon becomes a reflex. It would also depend on a repository setting that no file records.
- **A credential-free plan on pull requests** (`-refresh=false` without the state): it would show every resource as new, which says nothing about the change.
- **Leave it as it is**: the credentials only read. Accepted until now, but it makes the pipeline's safety depend on who opens the branch, which stops being only Arthur.

## Consequences

- No pull request code runs with the pipeline's credentials.
- The plan no longer appears in the pull request: before the merge, it is made on Arthur's machine; after, it is in the run on `main`.
- A change to `infra/` is still applied by hand, by Arthur, after the merge, as [ADR 10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md) says. A bad change that reaches `main` changes nothing at Cloudflare until it is applied.
- Changes to `infra/` are rare (five commits since stage 9 of [`PLAN.md`](../PLAN.md), the last on 2026-11-27), so the extra local plan costs little.
