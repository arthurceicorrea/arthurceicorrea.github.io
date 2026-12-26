# Architecture decision records

Each record explains one decision about how this site is built and published: the **context** that called for it, the **decision** itself and its **consequences**, good and bad. They follow Michael Nygard's format, [Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions).

| No. | Decision | Date |
|---|---|---|
| [1](0001-github-pages-published-by-github-actions.md) | GitHub Pages, published only by GitHub Actions | 2026-11-16 |
| [2](0002-content-security-policy-in-a-meta-tag-with-self.md) | Content Security Policy in a meta tag, with `'self'` | 2026-11-16, revised 2026-11-24 |
| [3](0003-language-by-time-zone-not-ip-address.md) | Language by time zone, not by IP address | 2026-11-17 |
| [4](0004-no-third-party-resources-and-no-analytics.md) | No third-party resources and no analytics | 2026-11-16 |
| [5](0005-jinja2-and-toml-instead-of-a-site-generator.md) | Jinja2 and TOML instead of a site generator or framework (extended by 11; how a project is added amended by 19) | 2026-11-24 |
| [6](0006-one-pull-request-per-change-with-required-pipeline.md) | One pull request per change, with the pipeline required (the check's name amended by 15; what the ruleset requires amended by 20) | 2026-11-23 |
| [7](0007-github-actions-pinned-by-commit-hash.md) | GitHub Actions pinned by commit hash | 2026-11-20 |
| [8](0008-cvs-printed-by-the-build-in-a-legible-typeface.md) | CVs printed by the build, in a legible typeface | 2026-11-24 |
| [9](0009-cinzel-only-where-the-page-is-an-inscription.md) | Cinzel only where the page is an inscription | 2026-11-25, amended 2026-12-15 and 2026-12-16 |
| [10](0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md) | Cloudflare in front of GitHub Pages, managed by Terraform (the plan on pull requests superseded by 14) | 2026-11-25 |
| [11](0011-articles-in-markdown-in-english-built-by-the-same-script.md) | Articles in Markdown, in English, built by the same script (superseded in part by 17 and 18) | 2026-11-27 |
| [12](0012-proportionality-nothing-heavier-without-a-concrete-trigger.md) | Proportionality: nothing heavier without a concrete trigger (what merges by itself amended by 19) | 2026-12-02 |
| [13](0013-an-open-roadmap-instead-of-a-finite-plan.md) | An open roadmap instead of a finite plan | 2026-12-02 |
| [14](0014-terraform-plan-with-credentials-only-on-main.md) | Terraform plan with credentials only on `main` | 2026-12-03 |
| [15](0015-english-throughout-the-repository.md) | English throughout the repository | 2026-12-10 |
| [16](0016-content-that-comes-from-outside.md) | Content that comes from outside (what comes from GitHub amended by 19) | 2026-12-11 |
| [17](0017-articles-and-research-written-in-obsidian.md) | Articles and research written in Obsidian (supersedes part of 11) | 2026-12-11, revised 2026-12-15 and 2026-12-16 |
| [18](0018-the-build-split-into-modules.md) | The build split into modules (supersedes 11's size trigger) | 2026-12-11, revised 2026-12-14 |
| [19](0019-projects-from-github.md) | Projects chosen on GitHub, with texts written by hand (amends 5, 12 and 16) | 2026-12-17, revised 2026-12-17 and 2026-12-18 |
| [20](0020-codeql-alerts-that-stop-a-merge.md) | CodeQL alerts that stop a merge, and the settings kept outside the repository (amends 6) | 2026-12-21, revised 2026-12-26 |

A decision that changes gets a new record that supersedes the old one, or amends it when only a part changes; the old one stays, marked with the number of the new, so the history of the reasoning is kept.

A record is revised in place when its decision stands and only its detail changes: a point it left open, something learned while carrying it out, a sentence that was wrong. It is then marked "revised", with the date, as 2, 17, 18 and 19 are (9 and 11 say "amended").
