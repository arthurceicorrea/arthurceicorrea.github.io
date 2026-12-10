# Plan for reworking the site

> **Closed on 2026-12-02.** This plan stays as a record: stages 0 to 15 were done. Stages 16 to 20 moved to stage E of the [roadmap](ROADMAP.md); their text here is still the specification, except for 19, which will be rewritten before it is done, and 20, blocked until Arthur decides how the site presents him. New work comes in through the roadmap ([ADR 13](adr/0013-an-open-roadmap-instead-of-a-finite-plan.md)).
>
> Translated into English on 2026-12-10 ([ADR 15](adr/0015-english-throughout-the-repository.md)). Names that have since changed, such as the **Validar** check and the **Proteger main** ruleset, are kept as they were at the time.

Reorganize the site, today concentrated in an `index.html` of about 1,400 lines with four editions of the same content, into files separated by function, following good practice. The visitor should notice no difference: the same look, the same content, the same Lighthouse scores.

Each stage is a branch and a pull request. A stage only starts after the previous one has been merged into `main`.

## Rules that apply to every stage

- **Identical look and content**, except where the stage says otherwise. For any change that might alter the look, attach before-and-after screenshots, at 390 px and 1440 px, of the `/pt/` and `/en/` pages.
- **The current tests are the safety net.** A test is only adjusted when the stage deliberately changes what it checks, and the pull request explains each adjustment.
- **Nothing from third parties:** fonts, scripts, images and services come from the site itself. No trackers.
- **A restrictive Content Security Policy.** Never `'unsafe-inline'` or `'unsafe-eval'`.
- **WCAG 2.2 AA accessibility**, checked by axe and by Lighthouse (accessibility ≥ 95).
- **No framework running in the browser.** Build and test tools may be used.
- **No phone number, address or health data** on the pages and CVs.
- **Interface and presentation, in all four languages:** change a text in one language, change it in all four. **Articles, in English only** (from stage 12): the text and the title are in English, and each article's summary, which is presentation, in all four languages.
- **The final report of each stage** explains, in plain Portuguese, what changed and why.

## Target structure

```
src/
  page.html          the page's template (Jinja2), written once
  404.html           the error page's template
  content/
    pt.toml          each language's texts
    en.toml
    es.toml
    it.toml
  css/
    tokens.css       colours, fonts, measures
    base.css         typography and elements
    layout.css       top, table of contents, sections
    components.css   card, projects, buttons
  js/
    language.js      choice of language (runs early, in the <head>)
    page.js          copy e-mail, back to top, current section, printing
static/              fonts, CVs, images, vCard, robots.txt
ci/                  the build and the pipeline's tools
tests/               tests in pytest
docs/
  PLAN.md            this file
  adr/               decision records
```

The structure is the destination. Each stage reaches a part of it.

---

## Stage 0: preparation

**Goal:** get the repository ready for the next stages, without changing the site.

**What changes**
- `CLAUDE.md` at the root and this `docs/PLAN.md`.
- `LICENSE` with the MIT licence for the code. In the README, a note saying that the texts, CVs and images belong to Arthur Cei Corrêa, all rights reserved.
- `.editorconfig`: UTF-8, LF, 2-space indentation, 4 in Python, final newline.
- A `Makefile` with:
  - `make setup`: installs the dependencies in `ci/requirements.txt` and `ci/package.json`;
  - `make build`: runs `python ci/build.py`;
  - `make test`: runs validation, the browser test and accessibility, in the workflow's order;
  - `make serve`: runs `python -m http.server 8000 -d _site`.
- README: a "How to run locally" section using `make`.

**Out of scope:** any change to `index.html`, CSS, JS or tests.

**Done when:** `make build && make test` passes, the `_site/` generated is byte-for-byte identical to the one before (except `version.txt` and the date in the footer), and the pull request's pipeline is green.

**What Arthur needs to understand:** what each new file is for and what each `make` target runs.

---

## Stage 1: the pull request flow (done by Arthur on GitHub)

**Goal:** nothing reaches `main` without a green pipeline.

This stage is configuration, not code. Arthur does it on GitHub:

1. Settings → Rules → Rulesets → **Proteger main** → edit.
2. Check **Require a pull request before merging**, with 0 required approvals, because the project has only one person.
3. Check **Require status checks to pass** and add the **Validar** check.
4. Keep **Restrict deletions** and **Block force pushes**. Add no one to the bypass list.
5. Save and confirm with the passkey.

**Done when:** a test pull request shows the **Validar** check as required, and a direct push to `main` is refused.

**What Arthur needs to understand:** the difference between protecting the deploy (which already existed) and protecting `main` itself.

---

## Stage 2: CSS and JavaScript in files of their own

**Goal:** take the inline `<style>` and `<script>` out of `index.html` and `404.html`.

**What changes**
- The CSS goes to `src/css/` (tokens, base, layout, components), organized with `@layer`. The build joins it all into a single `/assets/site.css`.
- The JavaScript goes to `src/js/`:
  - `language.js` decides the language. It is still loaded in the `<head>` without `defer`, because it must act before the page's first paint, so the visitor does not see the wrong language flash.
  - `page.js` takes care of the rest and is loaded as a module (`type="module"`).
- The security policy becomes `style-src 'self'; script-src 'self'`, without hashes. The JSON-LD block (`application/ld+json`) stays inline, because it is data and not executed code.
- `ci/csp_hash.py` goes. In `ci/validate.py`, the hash check becomes another: no inline `<style>` or `<script>` besides the JSON-LD, no `style=` or `on...=` attribute, and the policy exactly as defined.

**Out of scope:** the template, texts by language, the root.

**Done when:**
- the before-and-after screenshots are pixel-for-pixel identical, checked with a Playwright comparison script, on the four language pages and the root, at 390 px and 1440 px;
- every test passes;
- Lighthouse keeps its scores.

**What Arthur needs to understand:** why `'self'` is as safe as the hashes here, and why `language.js` cannot be deferred.

---

## Stage 3: a single template and texts by language

**Goal:** end the four copies of the page.

**What changes**
- `src/page.html`, a Jinja2 template with the page's structure written once, and `src/404.html`.
- `src/content/{pt,en,es,it}.toml` with all the texts. The projects become a list of data: adding a project is adding a block.
- `ci/build.py` builds each page from the template and the language's file, instead of cutting editions out of one large HTML file. It generates the title, description, Open Graph, `canonical`, `hreflang`, sitemap and `version.txt`, as today.
- **The root changes on purpose.** It no longer loads the four languages and becomes the English edition (`x-default`). `language.js`, at the root, takes the visitor to `/pt/`, `/es/` or `/it/` in the same order as today: `?lang=`, then the device's time zone, then the browser's language. Without JavaScript, the root stays in English.
- The static files (fonts, CVs, images, vCard, robots) go to `static/`, copied as they are.
- A new test: every key in `pt.toml` exists in the other three. If a text is missing, the build fails.
- Jinja2 goes into `ci/requirements.txt`, at an exact version.

**Out of scope:** changing texts. This stage moves content; it does not rewrite it.

**Done when:**
- `/pt/`, `/en/`, `/es/` and `/it/` stay pixel-for-pixel the same as before;
- the root redirects as described;
- the language tests in `ci/smoke.py`, and also the root checks in `ci/validate.py` and `ci/monitor.py` (which required the four editions at the root), were adjusted only as far as the root is concerned, each adjustment explained in the pull request;
- everything else passes unchanged.

If the pull request gets too large to review, split it in two: first the language pages, then the root.

**What Arthur needs to understand:** how one template and four text files generate five pages, and why the root changed.

---

## Stage 4: tests in pytest

**Goal:** replace the scripts with their home-made `check()` function with the industry standard.

**What changes**
- `tests/` with pytest: `test_static.py` (what is in `validate.py` today), `test_browser.py` (`smoke.py`), `test_a11y.py` (`a11y.py`). The same checks, one per test, with descriptive names.
- `make test` and the workflow run `pytest`.
- pytest goes into `ci/requirements.txt`, at an exact version.

**Out of scope:** new checks, unless an old one cannot be reproduced the same way.

**Done when:** the number of checks is the same as before or greater, and breaking a page on purpose (for example, deleting a text in `it.toml`) makes the right test fail with a clear message.

**What Arthur needs to understand:** how to run a single test (`pytest -k name`) and how to read a failure.

---

## Stage 5: code style checkers and caching in the pipeline

**What changes**
- Stylelint (standard configuration) for `src/css/`, ESLint (recommended) for `src/js/` and Prettier for CSS and JS, as development dependencies in `ci/package.json`, at exact versions. A new `make lint`, and a step in the workflow before the tests.
- Caching of the pip and npm dependencies in the pipeline, with actions pinned by commit hash, like the others.

**Out of scope:** changing rules to silence errors. A real error gets fixed; a rule that does not apply to the project is turned off with a comment explaining why.

**Done when:** `make lint` passes, and the time of the **Validar** job before and after appears in the pull request.

---

## Stage 6: documentation

**What changes**
- The README rewritten: what the site is, how to run it, the folder structure, the pipeline (what each step checks) and the weekly monitoring.
- `docs/adr/` with a short record per decision (context, decision, consequences):
  1. GitHub Pages, published only by GitHub Actions
  2. A security policy in a meta tag, with `'self'`
  3. Language by time zone, and not by IP address
  4. No third-party resources and no analytics
  5. Jinja2 and TOML instead of a site generator or framework
  6. One pull request per change, with the required pipeline
  7. GitHub Actions pinned by commit hash

**Done when:** Arthur has read each record and confirmed that it describes what he decided.

---

## Stage 7: CVs generated from the content

**Goal:** the site and the CVs never fall out of step again.

**What changes**
- `src/cv.html`, the CV's template, and the data only the CV uses in the content files.
- The build generates the four A4 PDFs with Playwright (`page.pdf`), in place of the hand-made PDFs.
- The current CV checks still apply: no phone number, a footer in the CV's language.

**Done when:** the four PDFs are generated in the pipeline, the text matches the site, and Arthur has approved the look by comparing it with the current PDFs.

---

## Stage 8: typographic refinement

**Goal:** give the motto the place of the page's only high note, and rid the interface of the habits of machine-generated pages. It is the only stage of the rework that changes the look on purpose; the content stays the same.

**What changes**
- The motto becomes an inscription: Cinzel at a large size, on two fixed lines, with the Roman point (interpunct) between the words of the first, decorative and silent for screen readers.
- Cinzel stays only where there is an inscription: the motto, the attribution and the section titles. The menu, the language switcher, the buttons, "Ver detalhes", "Copiar" and the skip link move to EB Garamond, in normal case; the languages in small caps.
- The name moves to EB Garamond, in normal case and a little larger, like the author under the epigraph. The name's own animation, which closed up the letter spacing, goes: it appears like the rest of the introduction.
- The middle dots go from the language switcher and from the line of trades, which becomes a sentence in italics, with commas.
- The colours, contrasts, texts, the 404 page and the CVs do not change. On the CV the name stays in Cinzel: there is no motto there to compete with, and the name is the page's only title.
- A decision record (ADR 9) explains the choice.

**Done when:** the tests and `make lint` pass, Lighthouse keeps its scores, the 404 page stays pixel-for-pixel the same, and Arthur has approved the before-and-after screenshots of the language pages and the root, at 390 px and 1440 px.

**What Arthur needs to understand:** why spend the boldness in one place only, why the Roman point belongs to the motto and not to the menu, and why the name changes on the site and not on the CV.

---

## Stage 9: a domain of its own

Domain: `arthurceicorrea.dev`, bought from Cloudflare on 2026-11-25. The stage comes out in three pull requests, so that each merge reaches `main` with a green pipeline: the infrastructure; once the domain answers with a certificate, the proxy; once the proxy is applied, the change of address and the check of the headers on the live site.

**Done by Arthur, before the code**
- Buying the domain, with DNSSEC on.
- An R2 bucket, `arthurceicorrea-tfstate`, for the Terraform state.
- Two credentials of each kind, all restricted to this domain or this bucket: a read-only Cloudflare token and R2 key, kept as repository secrets for the pipeline's `plan`; a write token and key, only in Arthur's password manager, for `apply`. Never in a file.

**Pull request A: infrastructure** (the site does not change)
- `infra/` with Terraform (the Cloudflare provider), exact versions and the state in R2:
  - DNS pointing to GitHub Pages, `www` and the TXT record that verifies the domain on GitHub;
  - records that declare the domain has no e-mail (null MX, SPF and DMARC), against forged e-mail in its name;
  - the `www` redirect and security headers: a security policy with `frame-ancestors 'none'`, HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`;
  - SSL Full (strict), and everything that rewrites the HTML or injects scripts turned off.
- Cloudflare's proxy starts off, because GitHub only issues the certificate when the DNS points straight to it.
- `terraform plan` runs on the pull request (the `infra.yml` workflow). `terraform apply` is done by Arthur, as `infra/README.md` describes.
- After the `apply`, Arthur verifies the domain on GitHub, enters it in Settings → Pages, waits for the certificate and checks "Enforce HTTPS". The `CNAME` file is not needed: with publishing by GitHub Actions, GitHub ignores it and uses that setting.
- Decision record: ADR 10.

**Pull request B1: proxy**
- The proxy is turned on, and with it the headers and the redirect. Before the `apply`, Cloudflare's Universal certificate must be active.
- It stays apart from the change of address because the merge publishes the site and checks what is live at that moment: the headers only exist after the `apply`, which comes after the merge.

**Pull request B2: change of address**
- The site's address changes everywhere: `ci/build.py`, `static/` (vCard, robots), the sitemap, `canonical`, tests, workflows and the README. The old address, `arthurceicorrea.github.io`, starts redirecting on its own.
- The monitoring also checks the security headers on the live site.
- Outside the repository, done by Arthur: the profile README and LinkedIn.

---

## Stage 10: thanksgiving (the colophon and the Gratiarum actio page)

**Goal:** add to the site a Catholic, Thomist thanksgiving, in the site's visual tone (a dark background, gold, Cinzel and EB Garamond, the motto "Sapientis est ordinare"). The text thanks God first and then Arthur's wife, in that order, on purpose: it is the order of charity in Saint Thomas, and it echoes the motto. The wife is not named: the text always says "my wife". This stage changes the content and the look on purpose, only as described below.

**What changes**
- **Colophon.** The footer's first line, discreet, with the Latin formula *Non nisi te, Domine*, on the root and on the language pages. The motto stays at the top, as the page's only high note (stage 8): the page opens with the motto and closes with the colophon. The Latin is the same in all four languages and is not translated.
  - It is a link to the Gratiarum actio page in the current language. On the root, which is the English edition, it leads to `/en/gratiarum-actio/`.
  - On the Gratiarum actio page itself, the colophon appears without a link.
  - The 404 page gets no colophon: it has no footer and shows the four languages at once.
- **The Gratiarum actio page**, at `/pt/gratiarum-actio/`, `/en/gratiarum-actio/`, `/es/gratiarum-actio/` and `/it/gratiarum-actio/`. The address is the same in all four languages, because it is Latin.
  - A template of its own in `src/` (for example, `src/gratiarum.html`), with the same `<head>`, the same security policy, the same style sheets and the same footer as the main page.
  - The prose and the translations of the quotations go in a new table, `[gratiarum]`, in each `src/content/{pt,en,es,it}.toml`. The Latin is written only once, in the template, as the motto is today in `src/page.html`: so it is identical in all four languages by construction.
  - `ci/build.py` generates the four pages, each with its own title, description, Open Graph, `canonical` and `hreflang` (the `x-default` points to the English edition), and adds them to the sitemap.
  - The language switcher leads to the same page in the other languages, and there is a link back to the language's home page.
- **Latin marked.** Every Latin passage, in the colophon and on the page, including those in the middle of the prose, carries `lang="la"`, for accessibility.
- **Tests**
  - The four new pages go into `PAGES`, in `tests/helpers.py` and in `ci/monitor.py`, and into the `url` entries of `ci/lighthouserc.json`, so the checks that already exist apply to them: security policy, phone numbers, links, the W3C validator, axe and Lighthouse.
  - New tests: every page with a colophon has it as a link to the Gratiarum actio page in its own language (on the root, the English one); on the Gratiarum actio page, the colophon is not a link; every Latin passage has `lang="la"`; the Latin passages are identical in the four editions.
  - `tests/test_content.py` covers the `[gratiarum]` table without change: every key in `pt.toml` must exist in the other three.

**The page's text**

The Portuguese version is below, kept in Portuguese: it is the page's content. The English, Spanish and Italian versions are faithful translations of it, in the same elevated register. The Latin does not change: each Latin quotation stays in Latin in all four languages, followed by the translation in the page's language. Only the prose and the translations are translated.

- Title: *Gratiarum actio*
- Epigraph:
  > *Ingressum instruas, progressum dirigas, egressum compleas.*
  > Instruí o começo, dirigi o progresso, completai o fim.
  > — Santo Tomás de Aquino, oração *Creator ineffabilis*
- Paragraph 1:
  > A Deus, ótimo e máximo, princípio e fim de todas as coisas, rendo graças em primeiro lugar, como é de justiça. Se é próprio do sábio ordenar, e se, como ensina Santo Tomás, o nome de sábio pertence propriamente àquele que considera o fim do universo, que é também o seu princípio (Suma contra os Gentios I, 1), então ordenar o meu trabalho é ordená-lo a Ele. Tudo o que aqui se mostra d'Ele procede, pois toda dádiva perfeita desce do Pai das luzes (Tg 1, 17).
- Paragraph 2:
  > Depois, à minha esposa. "*Domus et divitiae dantur a parentibus; a Domino autem proprie uxor prudens*": a casa e as riquezas vêm dos pais, mas a esposa prudente vem propriamente do Senhor (Pr 19, 14). E entre marido e mulher, diz Santo Tomás, "*maxima amicitia esse videtur*", parece haver a maior das amizades (Suma contra os Gentios III, 123). Por ela, companheira dos trabalhos e consolo da vida, rendo graças a Deus, e a ela agradeço de todo o coração.
- Closing, in Latin and without translation: *Laus Deo.*

A short dedication in Latin, kept for future use (for example, on the CVs). It does not go on the page in this stage: the epigraph already opens the page, the dedication would repeat the two paragraphs, and it does not yet have a translation approved by Arthur.

> *Deo Optimo Maximo, principio et fini omnium, a quo omne datum optimum descendit, primas gratias ago; deinde uxori meae, praecipuo eius dono, laborum sociae et vitae solacio.*

**Out of scope:** structural changes unrelated to the stage; the dedication on the page; the 404 page and the CVs.

**Done when:**
- the colophon is visible and works on the root and on the four language pages, leading to the Gratiarum actio page in the right language;
- the page exists in all four languages, with the Latin identical in all of them and marked with `lang="la"`;
- the wife's name appears nowhere: texts, metadata, commits and pull request;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores, on the new pages too;
- the pull request has before-and-after screenshots, at 390 px and 1440 px, of the footer of `/pt/` and `/en/`, and screenshots of the new page at the same sizes (it has no "before");
- the final report explains each change in plain Portuguese, as if for an interview.

**What Arthur needs to understand:** how a new page enters the build (template, table of texts, addresses, sitemap) without copying the main page's structure; why the Latin is written only once, in the template, and the prose in the language files; and what `lang="la"` is for: screen readers and machine translators know the passage is Latin and do not read it as if it were Portuguese or English.

---

## Stages 11 to 13: privacy and articles

The next three stages come from a discussion from 2026-11-25 to 2026-11-27, recorded in ADR 11. Arthur starts publishing articles regularly: on the site first and, later, on LinkedIn, with a summary and the link. The articles are written only in English; the rest of the site stays in the four languages. Privacy comes first because it is small, describes a situation that already exists (Cloudflare has been in front of the site since stage 9) and creates in the build the piece the article lists will use: a page in the four languages, with a translated address, registered in a single table of pages.

---

## Stage 11: privacy notice

**Goal:** say exactly, on a short page in the four languages, what the site does not do and what happens outside it; and make sure, with tests, that the page, the footer and the site never contradict each other.

**What changes**
- **Privacy page** at `/pt/privacidade/`, `/en/privacy/`, `/es/privacidad/` and `/it/privacy/`. The address is translated, unlike Gratiarum actio, which is Latin.
  - A template of its own, `src/privacy.html`, which extends `src/layout.html`: the same `<head>`, the same security policy, the same footer. At the top (the `top` block), the link back to the language's home page, as on Gratiarum actio.
  - The texts and each language's address in a new table, `[privacy]`, in each `src/content/{pt,en,es,it}.toml`.
  - The language switcher leads to the same page in the other languages.
- **Footer.** The sentence "Página sem cookies, sem rastreadores e sem recursos de terceiros." (and its equivalents) becomes a link to the privacy page in the page's language, on every page with a footer. The sentence's text does not change.
- **A single table of pages** in `ci/build.py`. Each entry gives the template, the address in each language (translated or the same) and the alternate versions; from it come the build, `canonical`, `hreflang` (the `x-default` points to the English edition) and the sitemap, which today are written case by case. Gratiarum actio starts using the table, with no change to what is published.
- **Infrastructure, only a comment.** In `infra/settings.tf`, next to the `cloudflare_bot_management` block: turning on any of those features makes Cloudflare set cookies (for example, `__cf_bm`) and requires changing the privacy page and the footer. The `terraform plan` does not change.
- **Tests**
  - The four pages go into `PAGES` (`tests/helpers.py`), into `ci/monitor.py` and into the `url` entries of `ci/lighthouserc.json`, so the checks that already exist apply to them.
  - New: every page listed in `sitemap.xml` is in `PAGES`. That way no new page escapes the tests, and the tests' list is still written separately, without agreeing with the build by construction.
  - New: on every page with a footer, the privacy sentence is a link to the privacy page in its own language.
  - New: the four editions of the privacy page have the link to Cloudflare's policy, the one to GitHub's statement (both in `ALLOWED_EXTERNAL`) and the e-mail.
  - New: no file in `src/js/` uses `document.cookie`, `localStorage`, `sessionStorage`, `indexedDB`, `fetch`, `XMLHttpRequest` or `sendBeacon`. That is what backs "nothing stored, nothing sent".
  - New, in the browser: after visiting the pages, the browser has no cookie at all from the site, and `localStorage` is empty.
  - New, on the live site (`ci/monitor.py`, on every publication and every week): no response from the site carries `Set-Cookie`. It is the test that notices if someone turns on Bot Fight Mode in Cloudflare's dashboard, outside Terraform.

**The page's text**

The Portuguese version is below, kept in Portuguese: it is the page's content. The English, Spanish and Italian versions are faithful translations of it. The links to the two policies lead to the pages in English and say so (`hreflang="en"` and the words "in English" in the text).

- Title: Privacidade
- Paragraph 1:
  > Este site não usa cookies, não guarda nada no seu navegador, não mede visitas e não carrega nada de outros sites: fontes, estilos, scripts e imagens vêm dele mesmo. O idioma é escolhido no seu aparelho, pelo fuso horário, sem consultar serviço algum, e o endereço desta página não é enviado aos sites para onde os links levam.
- Paragraph 2, with the list:
  > Fora do site, dois serviços recebem a sua visita, como acontece com qualquer site publicado neles:
  > - a Cloudflare, que responde pelo domínio `arthurceicorrea.dev` e entrega as páginas, processa o seu endereço IP e dados da conexão (política de privacidade da Cloudflare, em inglês);
  > - o GitHub Pages, que hospeda o site, registra o endereço IP de quem visita, por segurança, e o recebe da Cloudflare a cada página buscada (declaração de privacidade do GitHub, em inglês).
- Paragraph 3:
  > Nenhuma das duas políticas fixa um prazo de guarda desses registros. Ao seguir um link para o LinkedIn ou o GitHub, você passa às regras desses sites. Dúvidas: (o e-mail, como link).

The facts behind the text, checked on 2026-11-27:
- GitHub, [What is GitHub Pages?](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), the "Data collection" section: the visitor's IP address is logged and kept for security, whether or not they are signed in to GitHub. The [privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) gives no retention period.
- Cloudflare, [HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/): `CF-Connecting-IP` and `X-Forwarded-For` are added by default and carry the visitor's IP to the origin server. That is why GitHub receives the IP even with the proxy on; whoever uses the old address on `github.io` talks straight to GitHub before the redirect.
- Cloudflare, [privacy policy](https://www.cloudflare.com/privacypolicy/): it processes visitors' IP addresses and routing data, is the processor of the logs and refers visitors to the site's owner; it sets no retention period for those logs. Hence the contact e-mail on the page.
- Cloudflare, [cookies](https://developers.cloudflare.com/fundamentals/reference/policies-compliances/cloudflare-cookies/): the cookies it sets come from features that are turned on (Bot Management, Bot Fight Mode, rate limiting rules, challenges); Terraform keeps them off ([ADR 10](adr/0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md)).

**Out of scope:** claiming compliance with any law (the page only describes verifiable facts); changing the footer sentence's text; changing Cloudflare settings; the articles.

**Done when:**
- the page exists in all four languages, with the text approved by Arthur;
- the footer sentence is a link on every page with a footer, and Gratiarum actio is published as before;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores, on the new page too;
- after the merge, the live check passes, including the one for `Set-Cookie`;
- the pull request has before-and-after screenshots, at 390 px and 1440 px, of the footer of `/pt/` and `/en/`, and screenshots of the new page at the same sizes.

**What Arthur needs to understand:** why the "no cookies" sentence depends on a Cloudflare setting, and how the live check guarantees it; why GitHub receives the visitor's IP even with Cloudflare in front; why the page describes facts and does not claim compliance with a law; and how the single table of pages avoids writing addresses, `hreflang` and the sitemap case by case.

---

## Stage 12: articles

**Goal:** publish articles on the site itself, in English, presented in the four languages. The debut is an article introducing the site and the project; along with it, the essay already on LinkedIn moves to the site.

**Done by Arthur, before the code**
- Provide the final text of the introductory article, written in the Communication session, already updated to the stage the project has reached (the draft is from 2026-11-25, when the plan went up to stage 8), the title and the summary in the four languages.
- Provide the full text of "From Purism to Prudence: Artificial Intelligence and the Right Order of Means", published on LinkedIn on 2026-08-24.
- Confirm the essay's summary in the four languages (they are those in `[article]`, today in the content files).

**What changes**
- **One file per article**, `src/articles/<slug>.md`. The file name is the slug: lower case without accents, words separated by hyphens, short. **Once published, the slug never changes**; the title may change. The first two are the introduction, whose slug comes from the final title, and `src/articles/from-purism-to-prudence.md`.
  - A TOML header between `+++` lines, read by `tomllib` (the example is the essay's):
    ```toml
    +++
    title = "From Purism to Prudence: Artificial Intelligence and the Right Order of Means"
    date = 2026-08-24
    # updated = 2026-…   (optional)
    linkedin = "https://www.linkedin.com/pulse/…"   # optional: where the text also came out

    [summary]
    en = "…"
    pt = "…"
    es = "…"
    it = "…"
    +++
    ```
  - The body in Markdown (CommonMark), written as prose. Typographic quotes and dashes are written directly, as in the TOML files.
  - The build stops, with a message that names the file and the field, if `title`, `date` or one of the four summaries is missing, if a summary is empty, if the date is invalid or in the future, or if the file name does not follow the slug rule.
- **Markdown with `markdown-it-py==4.3.0` and `mdurl==0.1.2`**, exact versions in `ci/requirements.txt`. The `commonmark` preset, with `html` off: any HTML written in the text comes out escaped, so no article introduces `<script>`, `style=` or `on…=`, and the security policy and the tests still apply without exception. No automatic typographic conversion and no footnotes (if a text needs them, `mdit-py-plugins` comes in, at an exact version).
- **A passage's language** (an adjustment of 2026-11-27, during the stage). The site marks Latin with `lang="la"`, and WCAG 3.1.2 (language of parts, level AA) asks that each passage's language be programmatically determinable; the first two articles have Latin and Greek in the body. `mdit-py-plugins==0.7.0` comes in, with only the `attrs` plugin: `[Sapientis est ordinare]{lang=la}` becomes `<span lang="la">…</span>`, in the title too. The build accepts only the `lang` attribute and stops at any other. Latin as `la`; transliterated Greek as `grc-Latn`.
- **New code in a module of its own**, `ci/articles.py`, imported by `ci/build.py`: it reads and validates the articles, transforms the Markdown and builds the feed. The articles, the lists and the feed go into stage 11's single table of pages.
- **Each article's page**, in English only, at `/en/articles/<slug>/`, with the template `src/article.html`, which extends `src/layout.html`.
  - The whole page is in English, including the top, the footer and the dates: `<html lang="en" data-lang="en">`. With the language fixed, the language script sends no one to another page, whatever the time zone.
  - The title, the date and, when there is a `linkedin`, the line "Originally published on LinkedIn on {date}", with the link.
  - `canonical` to the page itself and **no `hreflang`**: there is no version in another language. The language switcher marks EN as current, and PT, ES and IT lead to the article list in that language.
  - Structured data: the same `Person` node as on the home page (the same `@id`) and an `Article` node with `headline`, `description` (the English summary), `url`, `inLanguage` (`en`), `datePublished`, `dateModified`, `author` and, when there is one, `sameAs` with the LinkedIn address.
  - Sharing preview: `og:type` `article`, `article:published_time`, `article:modified_time`, `og:locale` `en_US` and the `og.png` image. A preview image for each article is left for later.
  - Typography, following [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md): the article's title and the subheadings in EB Garamond, the title larger; the body in EB Garamond, at about 65 to 70 characters per line. Cinzel stays in the section titles, like the list's "Artigos". The detail is decided with the screenshots.
- **Article lists in the four languages**, at `/pt/artigos/`, `/en/articles/`, `/es/articulos/` and `/it/articoli/`, with the template `src/articles.html`.
  - The interface (title, dates written out, labels) in the list's language. The same articles on all four, from newest to oldest, without pagination.
  - Each item: the title in English, with `lang="en"` on the title and `hreflang="en"` on the link; the date in the language's format; the summary in the list's language.
  - At the top of the Portuguese, Spanish and Italian lists, a sentence: "Os artigos são escritos em inglês." (and its equivalents). Not on the English one.
  - All four declare the versions in the other languages (`hreflang`), and the switcher leads to the same list in the other languages.
  - A link to the feed.
- **A single Atom feed**, `/feed.xml`, with `xml:lang="en"`: each article's summary and full text, author and dates. The identifier of the feed and of each entry is a `tag:` URI (RFC 4151), which does not depend on the site's address: `tag:arthurceicorrea.dev,2026-11-25:articles` for the feed and `tag:arthurceicorrea.dev,2026-11-25:<slug>` for each entry (the date is the day the domain was bought, when it already belonged to Arthur). A `<link rel="alternate" type="application/atom+xml">` in `src/layout.html` announces the feed on every page that uses the frame.
- **Sitemap**: the four lists, with the versions by language, and each article, with no alternate versions; all of them with `lastmod`.
- **Links in the body of the articles**: `https` only, opening in the same tab (no `target`), and nothing loaded as a resource. `ALLOWED_EXTERNAL` still applies to the links in the interface and the templates. Images inside articles are out of this stage.
- **The debut: the introductory article.** The text is Arthur's, and the date is the day it is published. It has no `linkedin` field, because it comes out on the site first; the LinkedIn post comes later, with the summary and the link. As the newest, it appears at the top of the lists and the feed.
- **The LinkedIn essay becomes an article file**, with the original date, 2026-08-24. Being older, it comes after the introduction in the lists and the feed. An adjustment of 2026-11-27: Arthur took the essay off LinkedIn, so it goes without the `linkedin` field and without the "Originally published on LinkedIn" line; the field is still accepted, for a text that is also there.
- **The data leaves the build and the language files.** The `ARTICLE` constant in `ci/build.py` and the `summary` keys of `[article]` go; the home page's section, the structured data's `work` block and the CV read the article files instead.
  - The home page's section keeps its current form in this stage, with a single article, the newest (the introduction). The link leads to the article's page on the site, and the labels that mention LinkedIn mention the site instead. The section's new form comes in stage 13.
  - The CV keeps the essay, now read from its file. The choice of the CV's articles comes in stage 13.
- **Decision record:** [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md). ADR 5 now says it was extended by it.
- **Tests**
  - Of the content, without the built site: each article's header has `title`, `date` and the four summaries, none empty; the date is not in the future; the file name follows the slug rule.
  - **Published addresses do not disappear:** a file, `tests/published.txt`, lists the address of each article already published, and the test fails if any of them does not exist in the built site. Adding the line is part of publishing an article.
  - The article's page: `lang="en"` and `data-lang="en"`; `canonical` to itself and no `hreflang`; structured data with the article and the person; the switcher leads to the four lists.
  - Lists: the page's language and the four versions declared; each title with `lang="en"`; the sentence about English on the three lists that are not English; each article in `src/articles/` appears on each list, with the language's summary.
  - Feed: well-formed XML, unique identifiers in the `tag:` format, each link exists on the site, dates consistent with the headers.
  - Links in the body: `https` only, without `target`, nothing loaded as a resource.
  - In the browser: with Brazil's time zone, the article's page stays in English; the switcher leads to the lists; no error in the console. axe now covers a list and the article.
  - Adjustments to existing tests, each explained in the pull request: "the same versions as the home page" now applies only to the home pages; `ALLOWED_EXTERNAL` no longer applies to the links in the body of the articles; the CV and structured data tests read the summary from the article's file; the lists and the article go into `PAGES`, into `ci/monitor.py` and into Lighthouse.

**Out of scope:** translations of articles (if there are ever any, they get an address of their own, and only then do `hreflang` and `workTranslation` come in); images and footnotes in the articles; categories, pagination and search; a preview image per article; the new form of the home page's section and the choice of the CV's articles (stage 13); a database and a site generator (ruled out in ADR 11).

**Done when:**
- the introductory article is published at `/en/articles/<slug>/`, with the text Arthur provided and the publication date, at the top of the lists and the feed;
- the essay is published at `/en/articles/from-purism-to-prudence/`, with the text Arthur provided and the date 2026-08-24 (without the mention of LinkedIn, where it came from);
- `tests/published.txt` lists both addresses;
- the four lists and the feed exist, and the sitemap lists them;
- the CVs still have two pages and the essay's summary in their language;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores, on the new pages too;
- the pull request has screenshots of the article's page and of the `/pt/artigos/` and `/en/articles/` lists, at 390 px and 1440 px, and before and after of the home page's section.

**What Arthur needs to understand:** how a Markdown file becomes a page (header, body, template, table of pages); why HTML inside the Markdown stays off; why the slug never changes and how `tests/published.txt` keeps it so; why the feed uses `tag:` identifiers and not addresses; why the article's page has no `hreflang` and the switcher leads to the lists; and why the articles stay in the repository, and not in a database or a site generator.

---

## Stage 13: articles on the home page and on the CV

**Goal:** show the newest articles on the home page without the section growing with every publication, and take to the CV only the articles Arthur chooses.

**What changes**
- **The "Artigo" (Article) section becomes "Artigos" (Articles)**, in the title and in the table of contents, in the four languages. The anchor changes with it: `#artigos`, `#articles`, `#articulos`, `#articoli`. An old link to `#artigo` leads to the top of the page, without error.
- **Up to three articles, one featured and two on a line each:**
  - the newest, featured: the title in English (`lang="en"`), the date in the language's format and the summary in the page's language;
  - the two before it, a line each: title and date;
  - on the Portuguese, Spanish and Italian pages, the sentence "Os artigos são escritos em inglês." (and its equivalents) above the items;
  - at the end, the "Todos os artigos" (All articles) link, to the language's list, present even with a single article.
- **No carousel and no movement.** Everything visible, without JavaScript. A carousel was considered and ruled out: two of the three articles would be hidden; advancing on its own would be a second movement on the page, against [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), which keeps the gold thread under the motto as the only one; and WCAG 2.2.2 would require a pause button and stopping on focus and on hover.
- **CV: two articles at most, chosen by Arthur**, with `cv = true` in the article's header. Each goes in with the title, the date and the summary in the CV's language, and a last line gives the address of the article list in that language. The build stops if more than two are marked. The essay starts marked; the introductory article does not, because it interests whoever visits the site, and matters little to whoever reads a CV.
- **Tests**
  - The home page shows three articles at most, the newest featured with the language's summary, the others with title and date only, and the link to the language's list; the sentence about English in the three languages that are not English.
  - The table of contents still leads to five visible sections.
  - The CV has the summary of each marked article, in its language; two marked at most; the "two pages at most" test still applies.

**Out of scope:** changing the home page's other sections; a carousel or any automatic rotation; changing the CV's design beyond the articles section.

**Done when:**
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores;
- Arthur has approved the before-and-after screenshots of the section, on `/pt/` and `/en/`, at 390 px and 1440 px, and the four CVs.

**What Arthur needs to understand:** why one featured article and two on a line, and not a carousel; why the CV takes the chosen articles, and not the newest; and why changing the anchor is acceptable here, unlike an article's slug.

---

## Stage 14: reading the articles

**Goal:** make an article's page pleasant to read, give it the site's look, and stop offering a language switcher that leads away from it. It comes from a conversation on 2026-11-27, after stage 13 was merged: on the article's page, the switcher led to the lists, as if it translated something; the top only went back to the list, and not to the home page; and the reading felt like Markdown without an identity.

**Decided by Arthur, before the code**
- Bold is EB Garamond semibold (600): a new file of the same family and the same licence (OFL), served by the site itself and downloaded only on the pages that use bold. Today the browser thickens the letters on its own. The alternative, highlighting with colour, in light gold, was ruled out.

**What changes**
- **Navigation on the article's page.**
  - The language switcher goes: nothing is translated there, and it took the reader away from the article.
  - At the top, a trail, "Home / Articles". Home leads to the root, where the language script picks the visitor's home page; Articles leads to the English list. The trail is a `<nav>` with an accessible name and a separator that is only visual, and the structured data gain a `BreadcrumbList`.
  - At the end of the article, links to the lists in the other languages, each written in its own language and marked with it: *Resumos em português*, *Resúmenes en español*, *Riassunti in italiano*.
- **Article lists.** At the top, the same trail, in the list's language ("Página inicial / Artigos"), with "Artigos" marked as the current page. The switcher stays, because the lists exist in all four languages.
- **The article page's identity**, with only elements the site already has:
  - **Frontispiece.** Above the title, "Article" in small Cinzel, like the section titles; the title in EB Garamond, on the right; below it, the motto's gold rule; under the rule, the date and the reading time, computed by the build from the number of words (for example, "9 min read").
  - **Epigraph.** A quotation that opens the text is set like the epigraph of *Gratiarum actio*: on the right, in italics, with the rule below.
  - **Drop cap.** The text's first letter, a three-line initial in gold Cinzel: inscription type, following [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), which gains that line.
  - **Subheadings.** On a wide screen, they hang in the left margin, aligned right, with the short rule above, like the section titles on the home page, but in EB Garamond; on a phone, above the text.
  - **Body.** Slightly larger type and looser leading, keeping 65 to 70 characters per line.
  - **Closing.** The gold rule on the right, followed by the links to the lists.
  - **Bold** in EB Garamond semibold.
- **Decision records:** [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md) now says the article has no language switcher, but the trail and the links at the end; ADR 9 gains the drop cap.
- **Tests**
  - The article's page: there is no switcher; the trail leads to `/` and to `/en/articles/`; the links at the end lead to the three lists, each with its own language's `lang`; `BreadcrumbList` in the structured data; the reading time matches the word count.
  - Lists: the trail in the list's language, with the current page marked.
  - The new font exists and is declared in the style sheet; the monitoring checks it on the live site.
  - In the browser: the path article → Home lands on the home page in the visitor's language (with Brazil's time zone, `/pt/`); no error in the console; no horizontal scroll with the drop cap and the subheadings in the margin.
  - Adjustments, explained in the pull request: the switcher tests on the article's page require its absence; those of the link back check the trail.

**Out of scope:** images in the articles and a preview image per article; an article table of contents; previous and next article; changing the other pages beyond the top of the lists.

**Done when:**
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores;
- Arthur has approved the before-and-after screenshots of the two articles and of the `/pt/artigos/` and `/en/articles/` lists, at 390 px and 1440 px.

**What Arthur needs to understand:** why the switcher leaves the article and stays on the lists; what a trail is and why "Home" leads to the root, and not to `/en/`; why the drop cap fits ADR 9; and how the build computes the reading time.

---

## Stage 15: CodeQL alerts and the security policy

**Goal:** resolve the four alerts CodeQL opened on `main` and publish the repository's security policy, which GitHub shows as off. The visitor notices no difference. Decided on 2026-11-27, postponed by Arthur on the same day and brought back into the plan on 2026-11-30, when GitHub's security tab showed four CodeQL alerts and the security policy off.

**The alerts, examined one by one on 2026-11-27 and checked again on 2026-11-30**

| # | CodeQL alert | Where | Decision |
|---|---|---|---|
| 1 | Use of insecure SSL/TLS version (high) | `ci/monitor.py`, the certificate check | Fix: the minimum TLS version becomes explicit. |
| 3 | Client-side URL redirect (medium) | `src/js/language.js`, the home page's redirect | There is no exploitable flaw: the language can only be `pt`, `en`, `es` or `it`, and the anchor comes after the slash, so it changes neither the domain nor the path. The code stays as it is; Arthur dismisses the alert as *False positive* (decided on 2026-11-30; see "Review of 2026-11-30"). |
| 4 | DOM text reinterpreted as HTML (high) | the same line | The same as #3. |
| 2 | Bad HTML filtering regexp (high, marked as test) | `tests/test_static.py`, the inline scripts test | There is no flaw: the expression looks for `<script>` in the HTML the build itself generates and filters no one's content. The code stays as it is; Arthur dismisses the alert. |

**Done by Arthur, on GitHub**
- Dismiss alert #2 as *Used in tests*, with the comment: "Test code: the regex looks for inline scripts in the site's own build output; it does not filter untrusted input."
- Dismiss alerts #3 and #4 as *False positive*, with the comment: "The language comes from a closed list (pt, es, it) and the hash is appended after the path, so it cannot change the host or the path, and it is never written as HTML. Covered by tests/test_browser.py::test_home_redirect_keeps_the_anchor and test_home_redirect_ignores_hostile_anchors."
- After the merge, check in Security and quality that the analysis of `main` closed alert #1, that #3 and #4 are listed as dismissed, and that the security policy shows as active.

**What changes**
- **`ci/monitor.py`:** a single function creates the monitor's TLS context, with `minimum_version = ssl.TLSVersion.TLSv1_2`, and the three HTTPS connections use it (the pages read with `urlopen`, the redirects and the certificate). In current versions of Python the minimum is already TLS 1.2, but implicitly; it is now written down, the same as what Cloudflare enforces (`min_tls_version = "1.2"` in `infra/settings.tf`).
- **`src/js/language.js`:** no change. The planned rewrite was tried and undone (see "Review of 2026-11-30").
- **`SECURITY.md`**, at the root, in English like the README:
  - what it covers: the site at `arthurceicorrea.dev`, the code, the workflows and the infrastructure of this repository;
  - how to report: only through GitHub's private vulnerability reporting (a link to `/security/advisories/new`), never in a public issue; no e-mail, because the domain has no e-mail;
  - the version covered: only the one live, published from `main`;
  - what is left out: flaws in GitHub itself, in GitHub Pages or in Cloudflare, which are reported to them;
  - no response time, because Arthur has not set one.
- **README:** `SECURITY.md` goes into the folder structure and gets a line beside the security items, in "What the site does".
- **Tests:** a new browser test, with Brazil's time zone: the home page with `#projetos` leads to `/pt/#projetos`, and without an anchor leads to `/pt/`, with no `#` at the end. It guards the redirect's behaviour against future changes. A second test tries hostile anchors (`#//evil.example/`, `#javascript:alert(1)` and `#"><img src=x onerror=alert(1)>`) and requires the visitor to stay on the site itself, at `/pt/`, with no dialog, no error in the console and no injected element: it is the proof behind dismissing #3 and #4.

**Out of scope:** changing GitHub settings (code scanning, private reporting, branch rules); a CodeQL workflow of its own instead of the default setup; suppression comments in the code; any other change to the monitor or to the choice of language.

**Done when:**
- the CodeQL analysis on the pull request flags neither alert #1 nor a new alert in the changed code; #3 and #4 are left for Arthur to dismiss;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and the monitor passes against the live site (in the session, if it can reach the site; otherwise, in the pipeline after the merge);
- the pull request says there is no visual change and so has no screenshots.

**Review of 2026-11-30, on the stage's pull request (#30).** The planned rewrite for #3 and #4, with the `#` written in the code, was not enough: the pull request's analysis flagged the same two rules on the new line, because the anchor's text, read from the URL, still reaches `location.replace`. The other possible rewrite, comparing the anchor with a fixed list of the sections, would change the behaviour (an anchor outside the list would be lost) and create a list to maintain, only to satisfy the tool, with no certainty that it would. Arthur decided: the original line comes back, the redirect test stays, and #3 and #4 are dismissed as *False positive*, with the justification above. Undoing the rewrite keeps `main` from recording as fixed alerts that were not fixed, and from opening others on the new line.

**What Arthur needs to understand:** how CodeQL follows data from a "source" (the URL) to a "sink" (`location.replace`) and why it does not see the guarantees along the way, such as the closed list of languages; when the code is fixed and when an alert is dismissed, and why dismissing requires a justification; what `SECURITY.md` and private reporting are for (coordinated disclosure: the flaw reaches the owner first, and not the public); and why write down the minimum TLS, even when it is already the default.

---

## Stages 16 to 18: adjustments after the rework

> Since 2026-12-02, these three stages are in stage E of the [roadmap](ROADMAP.md#e-the-previous-plan-and-the-aesthetics) and are done through it, with the text below. Stage 16 also settles two Cloudflare settings (browser caching and Network Error Logging).

The next three stages come from the "After the rework" list, at the end of this plan, and were decided by Arthur on 2026-11-30: one stage per item, in this order of importance. The first fixes a sentence that today does not tell the whole truth; the second gives the CV a short address, for cards, e-mails and conversations; the third says, before the click, the format and size of what is about to be downloaded. "Skills linked to the evidence" stays on the list, postponed.

The facts below were checked on `main` on 2026-11-30 (commit `d930424`).

---

## Stage 16: the privacy page's text

**Goal:** have the privacy page say exactly how the language is chosen, in the four languages, without lengthening the paragraph more than necessary; and have a test keep the text from leaving out a criterion again.

**The problem.** The first paragraph (`[privacy].intro` in `src/content/{pt,en,es,it}.toml`) says: "O idioma é escolhido no seu aparelho, pelo fuso horário, sem consultar serviço algum" (the language is chosen on your device, by time zone, without consulting any service). But `src/js/language.js` follows this order: the page's fixed language (`data-lang`, on each language's pages), the URL's `?lang=` parameter, the time zone, the browser's language and, last, English. The README and [ADR 3](adr/0003-language-by-time-zone-not-ip-address.md) already describe the right order; only the privacy page shortens it. Noted in stage 12.

**What changes**
- **Text**, in the `intro` field of `[privacy]`, in the four languages. The sentence about the language becomes a sentence of its own, and the rest of the paragraph does not change. A proposal in Portuguese, kept in Portuguese because it is the page's content, to be approved by Arthur in the pull request; the other three are faithful translations:
  > O idioma é escolhido no seu aparelho, sem consultar serviço algum: pelo endereço, se ele o indicar; senão, pelo fuso horário ou, se este não bastar, pelo idioma do navegador; em último caso, inglês. O endereço desta página não é enviado aos sites para onde os links levam.

  "Pelo endereço" (by the address) covers the two cases in which the URL decides: the folders `/pt/`, `/en/`, `/es/` and `/it/`, which the build marks with `data-lang`, and the `?lang=` parameter.
- **A new test**, in `tests/test_content.py`, without a browser:
  - it reads in `src/js/language.js` the chain that chooses the language, assigned to `current` and written over several lines (`pick(root.getAttribute("data-lang")) || fromUrl() || fromZone() || fromBrowser() || "en"`), and takes the list of criteria from it, without depending on the line breaks;
  - a table in the test itself links each criterion in the chain to the term that names it. There are five criteria and four terms, because `data-lang` and `fromUrl()` are the two cases of the address: `data-lang` and `fromUrl()`, *endereço*; `fromZone()`, *fuso horário*; `fromBrowser()`, *idioma do navegador*; `"en"`, *inglês*. In the other languages: *address*, *time zone*, *browser language*, *English*; *dirección*, *zona horaria*, *idioma del navegador*, *inglés*; *indirizzo*, *fuso orario*, *lingua del browser*, *inglese*. The comparison ignores case;
  - it looks, in each language's `intro`, for the sentence about the language (the one that starts with "O idioma", "The language", "El idioma" or "La lingua") and requires in it the term for each criterion. In the new text, looking only in that sentence keeps the *endereço* of the following sentence from making the test pass by mistake. In the current text, this page's address is in the same sentence as the language; so, against `main`, the address criterion passes by chance, and the test fails on the other two that are missing (the browser's language and English);
  - if the chain gains a criterion the table does not know, the test fails, saying which: whoever changes the script is obliged to change the text and the test too.

  The terms are written in the test, and not read from the text files, so that the test does not agree with the text by construction.

**Out of scope:** changing `language.js` or the order of the criteria; changing the page's other paragraphs, the footer sentence or the README.

**Done when:**
- the text is in the four languages, approved by Arthur;
- the new test fails with the current text on `main`, in the four languages, because the browser's language and English are missing (checked in the session and stated in the pull request), and passes with the new text;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request;
- as the paragraph grows, the pull request has before-and-after screenshots of `/pt/privacidade/` and `/en/privacy/`, at 390 px and 1440 px.

**What Arthur needs to understand:** why a text about privacy must be exact, and not only friendly (whoever reads "only by time zone" may conclude the browser is not consulted); why the test takes the list of criteria from the code itself, and the terms from a table written separately; why two criteria in the code (`data-lang` and `?lang=`) are expressed with a single word, *endereço*; and why the sentence about the language became a separate sentence, which the test can isolate.

**Review of 2026-11-30, before opening the stage.** Checked again on `main` (commit `7b98a02`): `language.js` and the four `intro` fields have not changed since `d930424`. Two inaccuracies in this text were fixed above. The chain quoted left out the first criterion, `data-lang`, which the paragraph "The problem" already named, and appeared on a single line, when the code writes it over six. And the table did not say how five criteria fit into four terms. It is also now stated why the test fails today: it fails on the browser's language and on English, not on the address.

---

## Stage 17: the `/cv` shortcut

**Goal:** a short address, `arthurceicorrea.dev/cv`, that opens the PDF CV in the visitor's language, by the same criterion as the rest of the site, and that also works without JavaScript.

**How, and what was ruled out**
- GitHub Pages does not redirect on the server. The way is a static page at `/cv/index.html`, in the folder where the PDFs already are. GitHub Pages itself takes `/cv` without a slash to `/cv/`, as it does with any folder.
- A redirect rule at Cloudflare was ruled out: it could only choose by the `Accept-Language` header, that is, by the browser's language, and not by time zone, which goes against the site's criterion ([ADR 3](adr/0003-language-by-time-zone-not-ip-address.md)). And it would put the site's logic outside the repository.

**What changes**
- **A new template**, `src/cv-shortcut.html`, built by `ci/build.py` into `_site/cv/index.html`:
  - the same security `<head>` as the other pages: the same security policy, `<meta name="referrer" content="no-referrer">` and no inline script or style;
  - `<meta name="robots" content="noindex">`: the shortcut is not a page to index, and search engines already find the PDFs through the site's pages;
  - `<html lang="en" data-cv>`, without `data-lang`, so the automatic choice of language applies;
  - without JavaScript, it shows the four links to the PDFs, each in its own language, with `lang` and `hreflang`, like the "Também em..." (Also in...) sentence on the home page;
  - the style is the 404 page's (`/assets/404.css`), if that is enough; a new style sheet only if needed, and explained in the pull request.
- **`src/js/language.js`**, extended without changing what it does on the other pages:
  - with `data-cv` on the root element, once the language is chosen in the usual order (`?lang=`, time zone, browser, English), it takes the visitor to the PDF with `location.replace`, before the body is read, and the Back button does not fall into a loop;
  - the destination comes from a table with the four addresses written in the code, indexed by language. No part of the URL (anchor, parameter or path) is copied into the destination. It is the lesson of stage 15: CodeQL does not see the guarantee of the closed list, but it does see that the destination is a fixed text;
  - the security policy stays without `'unsafe-inline'`: the script is the same file, `/assets/language.js`.
- **Out of the sitemap.** The page does not go into the table of pages that generates the sitemap, and `robots.txt` does not change: a `Disallow` would keep the search engine from reading the `noindex`.
- **Tests**
  - Without a browser: `/cv/index.html` exists, has `noindex`, the exact security policy, no inline script or style and the four links to PDFs that exist; it is not in `sitemap.xml`. The page goes into the general page checks of `tests/test_static.py` that apply to it.
  - In the browser, with several time zones (Brazil, Portugal, Italy, Spain, Mexico, the USA, Poland with a Spanish browser and Poland with a Polish browser) and with `?lang=it` coming from Brazil: the browser asks for the PDF in the expected language. The test checks the address requested, and not the display, because headless Chrome may download the PDF instead of showing it.
  - In the browser, without JavaScript: the page shows the four links and stays put.
  - No error in the console and no block by the security policy.
  - A hostile anchor or parameter on `/cv/` does not change the destination: the visitor lands on one of the four PDFs.
- **`ci/monitor.py`:** `/cv/` answers 200, in HTML, with the security policy and the `noindex`; `/cv` redirects to `/cv/`.
- **README:** the shortcut in "What the site does", beside the item on languages; the new template in the folder structure; and a line about the shortcut's tests.

**Out of scope:** redirect rules at Cloudflare; changing the names or the content of the PDFs; putting `/cv` in the links on the page itself (they still point to each language's PDF); Lighthouse on the shortcut, because the page leaves for a PDF as soon as the script runs.

**Done when:**
- `/cv` and `/cv/` open the right PDF in the time zones tested, and the page without JavaScript shows the four links;
- the CodeQL analysis on the pull request flags no new alert. If it does, the stage stops and the case goes to Arthur: no dismissing on its own;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps the other pages' scores;
- after the merge, the live check passes, including the one for `/cv`;
- the pull request has screenshots of the page without JavaScript, at 390 px and 1440 px, and says the other pages do not change.

**What Arthur needs to understand:** why a static site does not redirect on the server and how a page with a script plays that role; why the Cloudflare rule was ruled out, although it was simpler; why the destination comes from a table in the code, and not from the URL; and the difference between `noindex` and `Disallow` in `robots.txt`.

---

## Stage 18: format and size in the download links

**Goal:** say, in each download link, the file's format and size, for example "PDF, 67 KB", in the four languages, with each one's decimal separator; the size computed by the build, never written by hand.

**The build's problem.** In `ci/build.py`, `main()` builds the pages before printing the PDFs (`pages()` before `cvs()`). When the links are written, the PDFs do not exist yet and there is no size to measure. The vCard does not have that problem: it is a static file, copied at the start.

**The choice: reorder the build, and not build in two passes.** `cvs()` depends only on the content, the articles and the table of pages, and not on the HTML that `pages()` generates; nothing prevents it from running first. With the new order, copying the static files, the PDFs, the pages and the sitemap, each file is measured once it is ready and the pages are built only once. Building in two passes (pages with a provisional size, then the PDFs, then the pages again or a patch to the HTML) would do the same work twice and leave a moment in which the built site states a false size; a patch to the HTML would be fragile. A PDF's size may vary a little between machines, with the Chrome version; that is why the size from the build that publishes is the one that counts, and never a number copied into the text.

**What changes**
- **`ci/build.py`**
  - `main()` calls `cvs()` before `pages()`;
  - a function gives the label of a published file: it reads the size in `_site/` and writes the format and the size in the requested language;
  - the rule: 1 KB = 1,024 bytes; from 10 KB up, a whole number (the CV, at about 67 KB, becomes "PDF, 67 KB"); below 10 KB, and in MB, one decimal place (the vCard, at 294 bytes, becomes "vCard, 0,3 KB" in Portuguese and "vCard, 0.3 KB" in English). Ordinary rounding, to the nearest number;
  - if the file does not exist, the build stops with a clear message, instead of publishing an empty size.
- **Texts**, in `src/content/{pt,en,es,it}.toml`: each language's decimal separator in a key of its own (a comma in Portuguese, Spanish and Italian; a point in English). The "(PDF)" written today in the buttons' texts goes, because the format comes from the build along with the size.
- **`src/page.html`**, the five links:
  - the "Currículo" (CV) link in the table of contents (line 36): the label is short and sits at the top; the format and the size go in the part only for screen readers, which today says "(PDF)", so as not to widen the table of contents at 390 px. If Arthur prefers the size visible there too, he decides from the screenshots;
  - the CV button in the introduction (line 59) and the one in the CV section (line 190): "Baixar currículo (PDF, 67 KB)" (Download CV);
  - the sentence with the other three languages (line 194): each link gains its size ("English (PDF, 66 KB)"), and the "(PDF)." at the end goes;
  - the vCard, in the Contact section (line 183): "Salvar nos contatos (vCard, 0,3 KB)" (Save to contacts), visible.
- **A new test**, in `tests/test_static.py`: on each language page, for each download link, it reads the number shown, converts it back to bytes by the language's unit and separator, and checks that the real file in `_site/` has that size, within the rounding margin. The conversion is written in the test, and not imported from the build, so the two do not agree by construction. It also checks the format ("PDF" or "vCard") and that no download link was left without a size.

**Out of scope:** sizes on links to outside the site or on the article pages; changing the PDFs; the `/cv/` shortcut of stage 17 (if it is already live, its four links gain the size through the same function, and the pull request says so).

**Done when:**
- the five links show format and size in the four languages, with the right separator;
- the new test passes, and fails if the size is written by hand or if the build measures the file before it exists;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores;
- the pull request has before-and-after screenshots of the Introduction, Contact and CV sections, and of the table of contents, on `/pt/` and `/en/`, at 390 px and 1440 px.

**What Arthur needs to understand:** why state the size before the download (whoever is on a phone, with limited data, decides before clicking, and whoever uses a screen reader knows the link downloads a file, and does not open a page); why the build's order matters and why reordering is better than building twice; why KB of 1,024 bytes and why the decimal separator changes with the language; and why the test converts the number back, instead of comparing with the result of the same function.

---

## Stages 19 and 20: professional positioning

> Since 2026-12-02, these two stages are in stage E of the [roadmap](ROADMAP.md#e-the-previous-plan-and-the-aesthetics). Stage 19 will be rewritten before it is done (previews in the style of [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), and one per article). Stage 20 is [blocked](ROADMAP.md#blocked-stage-20-the-positioning) until Arthur decides how the site presents him.

Decided by Arthur on 2026-11-30, in a Decision session, from a report on the software engineering and AI job market from 2027 to 2036. The site presents Arthur along one axis: **DevSecOps first, application security as the specialty and applied AI as the third term**, instead of three areas of equal weight. The reasons, in short:
- at entry level, companies ask for evidence;
- Arthur's professional evidence is DevOps, with sixteen months at Vivo;
- the security evidence is the Frio Solidário project and this site, which already applies DevSecOps practices the page does not name;
- applied AI appears in the skills, but still without a project that shows it.

The introduction's line ("DevOps · IA aplicada · Segurança") is also drawn into the four preview images (`static/og.png` and `static/og-{pt,es,it}.png`), made outside the repository, with no record of how. If only the text changed, the previews on LinkedIn and WhatsApp would still say the old line. That is why there are two stages, in this order:
- stage 19 generates the images in the build, **with today's text**, and the result should look the same as the current one;
- stage 20 changes the text, and the images change with it.

First the mechanism is changed without changing the result; then the result is changed. That way, each pull request is reviewed by a single question.

Both come after stage 18, because they touch the same text files and change the CV, whose size stage 18 starts showing.

The facts below were checked on `main` on 2026-11-30 (commit `75c9c3b`).

---

## Stage 19: preview images generated by the build

**Goal:** the home page's four preview images (1200 × 630 px) are generated by the build, from the page's own texts, at the same addresses as today, and look the same as the current ones.

**How.** The build already opens Chrome through Playwright to print the CVs (`cvs()` in `ci/build.py`): it builds an HTML file in a temporary folder, with the fonts, serves that folder on a local server and prints it. The preview image follows the same path, with a screenshot in place of the printing.

**What changes**
- **A new template**, `src/preview.html`, with the composition of the current images:
  - the motto *Sapientis est ordinare* in gold Cinzel, written once in the template, as on the page;
  - the translation (`hero.translation`) in EB Garamond italic, and the attribution (`hero.author`);
  - the rule, the name and the areas (`intro.craft`, joined by " · ") in gold Cinzel;
  - the colours from `src/css/tokens.css` and the fonts from `static/fonts/`. Nothing from outside the site.

  The template is not published: it serves only to generate the image.
- **`ci/build.py`:**
  - a function generates `og.png` (English) and `og-pt.png`, `og-es.png` and `og-it.png`, the same names as today, so as not to break previews already stored by LinkedIn and other sites. The `IMAGES` table does not change;
  - opening Chrome, today inside `cvs()`, moves to a function shared by both tasks, without repeating code. Chrome opens only once, if that is possible without complication;
  - the screenshot waits for the fonts (`document.fonts.ready`), like the CV, and is exactly 1200 × 630 px.
- **`static/`:** `og.png` and `og-{pt,es,it}.png` go. `og-gratiarum.png` stays, which is all in Latin and does not change with the positioning.
- **Tests,** in `tests/test_static.py`:
  - the four images exist, are 1200 × 630 px PNGs and are the ones each language's page points to in `og:image`. The current `og:image` tests still apply;
  - the HTML the build assembles for each language contains that language's translation, attribution and each item of `intro.craft`. That way the image cannot go back to having a text written by hand;
  - the `image_alt` of `[meta]` names each item of `intro.craft`, so the alternative text does not fall behind when the areas change.
- **README:** in the folder structure, the new template; in "What the site does", a line saying the previews are generated by the build.

**Out of scope:**
- the *Gratiarum actio* image;
- an image of its own for each article, which keep using the home page's;
- changing the images' design or text (the text is stage 20);
- `ci/monitor.py`, which already checks `og.png` and `og-pt.png`.

**Done when:**
- the generated images, set side by side with the current ones, look the same, in a comparison approved by Arthur. Pixel equality is not required, because font rendering changes between machines;
- in the session, checked without a commit, stage 20's longer line ("DevSecOps · Segurança de aplicações · IA aplicada") fits in the image in all four languages;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores;
- after the merge, the live check passes.

**What Arthur needs to understand:**
- why a generated file is better than a hand-made one when it repeats a text that exists elsewhere: a single source of truth;
- why the build reuses the CV's Chrome instead of using a drawing library;
- why first change the mechanism while keeping the result, and only then change the result;
- why the file names do not change.

---

## Stage 20: the positioning in the site's text

**Goal:** the home page, the CV and the preview images present Arthur along the axis decided on: DevSecOps, application security and applied AI, in that order. All of it in the four languages, without claiming anything that the repository and his experience do not prove.

**What changes.** The texts below are in Portuguese, approved by Arthur on 2026-11-30, and kept in Portuguese because they are the page's content. The other three languages are faithful translations, to be approved in the pull request. The keys are those in `src/content/{pt,en,es,it}.toml`.
- **`intro.craft`:** `["DevSecOps", "Segurança de aplicações", "IA aplicada"]`. The introduction's line changes with it, as do the CV's and, through stage 19, the preview images'.
- **`[meta]`:**
  - `title`: "Arthur Cei Corrêa — DevSecOps, segurança de aplicações e IA aplicada";
  - `description`: "Portfólio de Arthur Cei Corrêa, estudante de Engenharia de Software na FIAP, com foco em DevSecOps, segurança de aplicações e IA aplicada. Projetos, competências e currículo.";
  - `image_alt`: "Sapientis est ordinare — Arthur Cei Corrêa: DevSecOps, segurança de aplicações, IA aplicada".
- **`intro.summary`:** "Estudante de Engenharia de Software na FIAP, com foco em DevSecOps: entrega automatizada, com a segurança verificada desde o pipeline. Estudo IA aplicada com o mesmo cuidado. Estagiei em DevOps na Vivo de agosto de 2024 a dezembro de 2025: observei, estudei e contribuí sob supervisão."
- **"Busco"** (Looking for, `intro.glance`): "Estágio ou vaga júnior em DevSecOps, segurança de aplicações ou engenharia de plataforma; também IA aplicada".
- **Skills**, in the new order:
  1. **"DevSecOps e nuvem"** (before, "DevOps e nuvem"): "Azure DevOps, CI/CD (Jenkins, GitHub Actions), Docker, Docker Compose, Git; neste site: análise estática (CodeQL), atualização de dependências (Dependabot), ações presas por hash de commit, política de segurança de conteúdo e cabeçalhos de segurança na Cloudflare, geridos por Terraform; noções de Terraform e Kubernetes (estágio); AWS e Azure (laboratórios)."
  2. **"Segurança e redes"**, with today's text, including the caveat "Área de estudo, com aplicação prática em projeto acadêmico".
  3. **"Testes e verificação"** (before, "Testes"): "JUnit, xUnit e Cucumber (BDD); testes manuais, com plano e evidências, e testes automatizados; neste site: pytest, Playwright, axe-core e Lighthouse no pipeline."
  4. "IA aplicada e dados", "Sistemas operacionais", "Linguagens" and "Bancos de dados", with today's texts.
- **Projects,** in the new order: Frio Solidário (the API's security), This site (DevSecOps), Vinheria Agnello and SellOut EasyTrack. In the "This site" project:
  - `summary`: "Portfólio em quatro idiomas, publicado só depois de passar por testes automáticos e verificações de segurança. Concebi e conduzi o projeto.";
  - `stack`: "HTML e CSS, GitHub Pages, GitHub Actions, Python, Playwright, axe-core, Lighthouse, CodeQL, Dependabot, Terraform, Cloudflare.";
  - `problem`: "Um portfólio em quatro idiomas, acessível, sem recursos de terceiros e com a segurança verificada no pipeline, que só é publicado depois de passar por testes automáticos.";
  - `role`: today's text, with an addition before the last sentence: "Defini também as defesas: política de segurança de conteúdo restritiva, ações presas por hash de commit, alertas do CodeQL tratados um a um e cabeçalhos de segurança definidos em Terraform." The sentence "Usei IA como ferramenta para escrever o código." stays.
- **`src/layout.html`,** structured data (`knowsAbout`): `["DevSecOps", "Application Security", "Applied AI", "CI/CD", "Docker", "Kubernetes", "Terraform", "Azure DevOps", "CodeQL", "Java", "Python", "C#"]`.
- **README,** line 5: "Personal portfolio of Arthur Cei Corrêa — DevSecOps, application security and applied AI."
- **Tests:** only if a current test checks a text or an order that changes; the pull request explains each adjustment. Stage 19's tests already make sure the image and the alternative text follow `intro.craft`.

**What does not go in:**
- "AI engineer" or "AI security" as a title, as long as no project backs them;
- certifications, metrics or tools that are not in the repository or in Arthur's experience, as `CLAUDE.md` requires.

**Out of scope:**
- the articles;
- the privacy and thanksgiving pages;
- the design of the preview images (stage 19);
- changing the profile's title and summary on LinkedIn and GitHub, which is up to Arthur, outside the repository.

**Done when:**
- the texts are in the four languages, with the translations approved by Arthur;
- `make build`, `make lint` and `make test` pass, with the summary lines pasted into the pull request, and Lighthouse keeps its scores;
- the pull request has:
  - before-and-after screenshots of the introduction, the skills and the projects, on `/pt/` and `/en/`, at 390 px and 1440 px;
  - the four new preview images;
  - the first page of the Portuguese CV, before and after.

**What Arthur needs to understand:**
- why one axis convinces more than three areas of equal weight;
- why each new skill points to where it was applied ("neste site" (on this site), "estágio" (internship), "laboratórios" (labs));
- why applied AI stayed, but in third place;
- why the CV and the images changed without anyone editing them.

---

## After the rework (content)

- Skills linked to the evidence: each group says where it was used, with a link to the project (postponed by Arthur on 2026-11-30).

The other three ideas on this list became stages 16, 17 and 18. The one left moved, on 2026-12-02, to the Capture section of the [roadmap](ROADMAP.md#capture), where it awaits triage.
