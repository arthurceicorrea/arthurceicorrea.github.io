# Site-portfólio de Arthur Cei Corrêa

Site estático em quatro idiomas (pt-BR, en, es, it), publicado no GitHub Pages apenas pelo GitHub Actions (`.github/workflows/site.yml`). É um projeto contínuo, sem etapa final: o trabalho entra pelo roteiro, `docs/ROADMAP.md`, e o histórico das Etapas 0 a 15 está em `docs/PLAN.md`.

## Como o trabalho entra

- Toda tarefa é uma etapa da fila do roteiro, ou parte dela, com o seu critério de saída. Faça o que a etapa pede, e só isso.
- Uma ideia que surja no meio da tarefa, sua ou de Arthur, não se implementa na hora: anote-a numa linha na Captura do roteiro (data, a ideia, de onde veio), num commit à parte no ramo da tarefa, diga isso na descrição do pull request e siga. A triagem é de Arthur; você pode propor um destino, não decidir.
- Uma mudança na arquitetura ou numa regra (as abaixo ou as de um ADR) precisa de um ADR aceito antes do código (`docs/adr/0013-an-open-roadmap-instead-of-a-finite-plan.md`). Nada de gerador de sites, framework, função de servidor, CMS, IA em tempo de execução ou serviço novo sem o gatilho que `docs/adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md` exige.
- Cumprido o critério de saída, a etapa passa a Feitas no roteiro, no mesmo pull request que a conclui.
- "Etapa N", em comentários, testes e ADRs antigos, é a de `docs/PLAN.md`. Em código e testes novos, cite o ADR ou o pull request.

## Comandos

- Instalar: `make setup` (as dependências de `ci/requirements.txt` e, com `npm ci`, de `ci/package-lock.json`)
- Verificar o estilo do código: `make lint` (Stylelint, ESLint e Prettier em `src/css/` e `src/js/`). Para corrigir a formatação: `ci/node_modules/.bin/prettier --write "src/css/**/*.css" "src/js/**/*.js"`.
- Montar: `make build` (roda `python ci/build.py` e gera `_site/`)
- Testar: `make test`, depois de `make build`. Roda, na ordem do workflow, o pytest com `tests/test_content.py` e `tests/test_static.py`, o validador do W3C (precisa de Java), e o pytest com `tests/test_browser.py` e `tests/test_a11y.py`. O Lighthouse só roda no pipeline.
- Um teste só: `python -m pytest -k nome` (por exemplo, `-k csp`).
- Ver o site: `make serve` (em http://localhost:8000/)
- Onde só existir `python3`, acrescente `PYTHON=python3` ao comando.
- Os testes com navegador usam o Chrome do sistema, ou o caminho em `CHROME_PATH`.

## Regras

- Nenhum recurso de terceiros (fontes, scripts, imagens, analytics): tudo é servido pelo próprio site.
- Política de segurança de conteúdo restritiva: nunca `'unsafe-inline'` nem `'unsafe-eval'`.
- WCAG 2.2 AA: contraste mínimo 4,5:1, foco visível, `lang` em cada bloco de idioma.
- Link externo da interface e dos modelos, com `target="_blank"`, leva `rel="noopener noreferrer"` e precisa constar em `ALLOWED_EXTERNAL`, em `tests/helpers.py`. Os links no corpo dos artigos são só `https`, abrem na mesma aba e não carregam nada.
- Nunca publicar telefone, endereço ou dados de saúde. Os testes procuram telefones.
- Conteúdo verdadeiro: não inventar fatos, métricas, certificações ou competências.
- Interface e apresentação, nos quatro idiomas: mudou um texto num idioma, mude nos quatro. Os textos ficam em `src/content/{pt,en,es,it}.toml`, e um teste exige as mesmas chaves nos quatro; os modelos ficam em `src/`, com a moldura comum em `src/layout.html`.
- Artigos, só em inglês (a partir da Etapa 12 de `docs/PLAN.md`): o texto e o título de cada artigo ficam em inglês, em `src/articles/<slug>.md`, junto com o resumo, que é apresentação e vai nos quatro idiomas. As listas e a página inicial apresentam os artigos nos quatro idiomas, com o título marcado `lang="en"`. Um artigo publicado nunca muda de slug, e o seu endereço fica em `tests/published.txt`. Trecho em outra língua, no corpo ou no título: `[Sapientis est ordinare]{lang=la}`; é a única marcação além do CommonMark (`ci/articles.py`). A página inicial mostra os três artigos mais recentes; o currículo, os marcados com `cv = true` (no máximo dois).
- Ações do GitHub ficam presas por hash de commit, com a versão num comentário. Ferramentas de teste ficam com versões exatas.
- Mensagens de commit em inglês, no imperativo.
- Commits saem com autor e committer Arthur Cei Corrêa <126187274+arthurceicorrea@users.noreply.github.com>, sem o trailer `Co-Authored-By` do Claude (decisão de 02/12/2026; os commits anteriores o mantêm, sem reescrita do histórico). O `.claude/settings.json` desliga essa atribuição (`"attribution": {"commit": ""}`). O hook `SessionStart` de `.claude/settings.json` configura o git assim no início de cada sessão; confira com `git config user.name` antes do primeiro commit.
